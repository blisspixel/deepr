"""SQLite-based queue for local development."""

import asyncio
import contextlib
import json
import logging
import math
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, TypeVar, cast

from deepr.observability.costs import CostDashboard

from .base import JobStatus, QueueBackend, ResearchJob

logger = logging.getLogger(__name__)

T = TypeVar("T")


def _safe_json_loads(data: str | None, default: T, context: str = "") -> T:
    """Safely parse JSON with fallback to default value."""
    if not data:
        return default
    try:
        return cast("T", json.loads(data))
    except json.JSONDecodeError as e:
        logger.warning("Failed to parse JSON%s: %s", f" for {context}" if context else "", e)
        return default


def _validate_result_usage(cost: float | None, tokens_used: int | None) -> None:
    """Reject malformed provider usage before touching the queue or ledger."""
    if cost is not None and (
        isinstance(cost, bool) or not isinstance(cost, (int, float)) or not math.isfinite(cost) or cost < 0
    ):
        raise ValueError("cost must be a finite, non-negative number or None")
    if tokens_used is not None and (
        isinstance(tokens_used, bool) or not isinstance(tokens_used, int) or tokens_used < 0
    ):
        raise ValueError("tokens_used must be a non-negative integer or None")


class SQLiteQueue(QueueBackend):
    """SQLite-based queue implementation for local development."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        """
        Initialize SQLite queue.

        Args:
            db_path: Explicit SQLite database file. When omitted, resolve the
                environment-aware queue path from ``deepr.config``.
        """
        if db_path is None:
            from deepr.config import queue_db_path

            db_path = queue_db_path()
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._cost_dashboard: CostDashboard | None = None
        self._init_db()

    def _get_cost_dashboard(self) -> CostDashboard:
        """Get or create lazily initialized cost dashboard instance."""
        if self._cost_dashboard is None:
            self._cost_dashboard = CostDashboard()
        return self._cost_dashboard

    def _record_result_cost(
        self,
        *,
        job_id: str,
        provider: str | None,
        model: str | None,
        previous_cost: float | None,
        cost: float | None,
        tokens_used: int | None,
    ) -> bool | None:
        """Record a positive result-cost delta.

        ``None`` means the ledger could not prove the write and the queue
        update must fail closed. ``False`` means no write was needed.
        """
        if cost is None or cost <= 0:
            return False

        prior = float(previous_cost) if previous_cost is not None else 0.0
        delta = float(cost) - prior
        completion_key = f"job:{job_id}:completion"
        try:
            from deepr.observability.cost_ledger import CostLedger

            completion_recorded = CostLedger().has_idempotency_key(completion_key)
        except Exception as e:
            logger.warning("Failed to check cost ledger for job %s: %s", job_id, e)
            return None

        if completion_recorded:
            if prior == 0:
                return True
            if delta == 0:
                return False
            if delta < 0:
                logger.warning("Refusing to reduce queue cost without an append-only correction for job %s", job_id)
                return None
            amount = delta
            idempotency_key = f"job:{job_id}:correction:{float(cost):.6f}"
        else:
            # The mutable queue row may have survived an earlier failed append.
            # Reconstruct the full completion event instead of treating a zero
            # delta as proof that no canonical write is needed.
            amount = float(cost)
            idempotency_key = completion_key

        try:
            metadata = {
                "source": "queue.update_results",
                "idempotency_key": idempotency_key,
            }
            event, _ = CostLedger().record_event(
                operation="research_job",
                provider=provider or "unknown",
                model=model or "",
                cost_usd=amount,
                tokens_output=int(tokens_used or 0),
                task_id=job_id,
                source="queue.update_results",
                metadata=metadata,
                idempotency_key=idempotency_key,
                require_fsync=True,
            )
            if event.idempotency_key != idempotency_key or event.cost_usd != amount:
                logger.warning("Canonical cost receipt did not match queue update for job %s", job_id)
                return None
        except Exception as e:
            logger.warning("Failed to persist cost event for job %s: %s", job_id, e)
            return None
        try:
            self._get_cost_dashboard().record(
                operation="research_job",
                provider=provider or "unknown",
                model=model or "",
                cost=amount,
                tokens_output=int(tokens_used or 0),
                task_id=job_id,
                metadata=metadata,
            )
        except Exception as e:
            logger.warning("Failed to update legacy cost dashboard for job %s: %s", job_id, e)
        return True

    def _open_conn(self) -> sqlite3.Connection:
        """Open a SQLite connection with consistent busy timeout and PRAGMAs."""
        conn = sqlite3.connect(self.db_path, timeout=5.0)
        try:
            conn.execute("PRAGMA busy_timeout=5000")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute("PRAGMA foreign_keys=ON")
        except sqlite3.DatabaseError:
            pass
        return conn

    def _init_db(self) -> None:
        """Initialize database schema."""
        with contextlib.closing(self._open_conn()) as conn:
            # Concurrent reader/writer protection. The web app's request
            # handlers and the background poller hit this DB from different
            # threads; without WAL the default rollback-journal mode blocks
            # readers during every write, producing visible UI stalls and
            # "database is locked" errors. ``synchronous=NORMAL`` keeps WAL
            # crash-safe within a power-loss window while halving fsync
            # overhead. PRAGMAs apply per-connection so they're also set in
            # ``_open_conn`` below.
            try:
                conn.execute("PRAGMA journal_mode=WAL")
                conn.execute("PRAGMA synchronous=NORMAL")
                conn.execute("PRAGMA foreign_keys=ON")
            except sqlite3.DatabaseError:
                pass
            cursor = conn.cursor()

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS research_queue (
                    id TEXT PRIMARY KEY,
                    prompt TEXT NOT NULL,
                    model TEXT NOT NULL,
                    provider TEXT DEFAULT 'openai',
                    status TEXT NOT NULL,
                    priority INTEGER DEFAULT 5,

                    submitted_at DATETIME NOT NULL,
                    started_at DATETIME,
                    completed_at DATETIME,

                    documents TEXT,  -- JSON array
                    enable_web_search INTEGER DEFAULT 1,
                    enable_code_interpreter INTEGER DEFAULT 1,
                    cost_limit REAL,

                    provider_job_id TEXT,
                    worker_id TEXT,
                    attempts INTEGER DEFAULT 0,
                    last_error TEXT,

                    report_paths TEXT,  -- JSON object
                    cost REAL,
                    tokens_used INTEGER,

                    tenant_id TEXT,
                    workspace_id TEXT,
                    submitted_by TEXT,
                    tags TEXT,  -- JSON array
                    callback_url TEXT,
                    metadata TEXT,  -- JSON object
                    auto_routed INTEGER DEFAULT 0,
                    routing_decision TEXT,  -- JSON object
                    batch_id TEXT
                )
            """)

            # Indexes for performance
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_status_priority
                ON research_queue(status, priority DESC, submitted_at ASC)
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_tenant
                ON research_queue(tenant_id, status)
            """)

            # Partial unique index on provider_job_id. A retry / resubmit
            # race previously allowed two distinct queue rows to point at
            # the same provider job, double-billing the user when the
            # completion poll landed twice.
            try:
                cursor.execute("""
                    CREATE UNIQUE INDEX IF NOT EXISTS uniq_provider_job_id
                    ON research_queue(provider_job_id)
                    WHERE provider_job_id IS NOT NULL
                """)
            except sqlite3.OperationalError:
                # Older SQLite without partial-index support; degrade gracefully.
                pass

            # Migrations: Add columns that may not exist in older databases
            _migrations = [
                ("provider", "ALTER TABLE research_queue ADD COLUMN provider TEXT DEFAULT 'openai'"),
                ("auto_routed", "ALTER TABLE research_queue ADD COLUMN auto_routed INTEGER DEFAULT 0"),
                ("routing_decision", "ALTER TABLE research_queue ADD COLUMN routing_decision TEXT"),
                ("batch_id", "ALTER TABLE research_queue ADD COLUMN batch_id TEXT"),
            ]
            cursor.execute("PRAGMA table_info(research_queue)")
            existing_cols = {row[1] for row in cursor.fetchall()}
            for col_name, alter_sql in _migrations:
                if col_name not in existing_cols:
                    cursor.execute(alter_sql)
                    conn.commit()

            conn.commit()

    def _job_to_dict(self, job: ResearchJob) -> dict[str, Any]:
        """Convert job to dictionary for storage."""
        return {
            "id": job.id,
            "prompt": job.prompt,
            "model": job.model,
            "provider": job.provider,
            "status": job.status.value,
            "priority": job.priority,
            "submitted_at": job.submitted_at.isoformat(),
            "started_at": job.started_at.isoformat() if job.started_at else None,
            "completed_at": job.completed_at.isoformat() if job.completed_at else None,
            "documents": json.dumps(job.documents),
            "enable_web_search": 1 if job.enable_web_search else 0,
            "enable_code_interpreter": 1 if job.enable_code_interpreter else 0,
            "cost_limit": job.cost_limit,
            "provider_job_id": job.provider_job_id,
            "worker_id": job.worker_id,
            "attempts": job.attempts,
            "last_error": job.last_error,
            "report_paths": json.dumps(job.report_paths),
            "cost": job.cost,
            "tokens_used": job.tokens_used,
            "tenant_id": job.tenant_id,
            "workspace_id": job.workspace_id,
            "submitted_by": job.submitted_by,
            "tags": json.dumps(job.tags),
            "callback_url": job.callback_url,
            "metadata": json.dumps(job.metadata),
            "auto_routed": 1 if job.auto_routed else 0,
            "routing_decision": json.dumps(job.routing_decision) if job.routing_decision else None,
            "batch_id": job.batch_id,
        }

    def _dict_to_job(self, row: dict[str, Any]) -> ResearchJob:
        """Convert database row to job object."""
        job_id = row["id"]
        return ResearchJob(
            id=job_id,
            prompt=row["prompt"],
            model=row["model"],
            provider=row.get("provider", "openai"),  # Default to openai for backwards compatibility
            status=JobStatus(row["status"]),
            priority=row["priority"],
            submitted_at=datetime.fromisoformat(row["submitted_at"]),
            started_at=datetime.fromisoformat(row["started_at"]) if row["started_at"] else None,
            completed_at=datetime.fromisoformat(row["completed_at"]) if row["completed_at"] else None,
            documents=_safe_json_loads(row["documents"], [], f"job {job_id} documents"),
            enable_web_search=bool(row["enable_web_search"]),
            enable_code_interpreter=bool(row["enable_code_interpreter"]),
            cost_limit=row["cost_limit"],
            provider_job_id=row["provider_job_id"],
            worker_id=row["worker_id"],
            attempts=row["attempts"],
            last_error=row["last_error"],
            report_paths=_safe_json_loads(row["report_paths"], {}, f"job {job_id} report_paths"),
            cost=row["cost"],
            tokens_used=row["tokens_used"],
            tenant_id=row["tenant_id"],
            workspace_id=row["workspace_id"],
            submitted_by=row["submitted_by"],
            tags=_safe_json_loads(row["tags"], [], f"job {job_id} tags"),
            callback_url=row["callback_url"],
            metadata=_safe_json_loads(row["metadata"], {}, f"job {job_id} metadata"),
            auto_routed=bool(row.get("auto_routed", 0)),
            routing_decision=_safe_json_loads(row.get("routing_decision"), None, f"job {job_id} routing_decision"),
            batch_id=row.get("batch_id"),
        )

    async def enqueue(self, job: ResearchJob) -> str:
        """Add job to SQLite queue."""
        await asyncio.to_thread(self._enqueue_sync, job)
        return job.id

    def _enqueue_sync(self, job: ResearchJob) -> None:
        """Synchronous enqueue operation."""
        conn = self._open_conn()
        try:
            cursor = conn.cursor()

            job_dict = self._job_to_dict(job)

            # Keep both SQL identifiers and value binding explicitly fixed to
            # the storage schema. Unknown fields must not become identifiers.
            values = (
                job_dict["id"],
                job_dict["prompt"],
                job_dict["model"],
                job_dict["provider"],
                job_dict["status"],
                job_dict["priority"],
                job_dict["submitted_at"],
                job_dict["started_at"],
                job_dict["completed_at"],
                job_dict["documents"],
                job_dict["enable_web_search"],
                job_dict["enable_code_interpreter"],
                job_dict["cost_limit"],
                job_dict["provider_job_id"],
                job_dict["worker_id"],
                job_dict["attempts"],
                job_dict["last_error"],
                job_dict["report_paths"],
                job_dict["cost"],
                job_dict["tokens_used"],
                job_dict["tenant_id"],
                job_dict["workspace_id"],
                job_dict["submitted_by"],
                job_dict["tags"],
                job_dict["callback_url"],
                job_dict["metadata"],
                job_dict["auto_routed"],
                job_dict["routing_decision"],
                job_dict["batch_id"],
            )
            if len(job_dict) != len(values):
                raise ValueError("Queue storage fields do not match the insert schema")
            cursor.execute(
                """
                INSERT INTO research_queue (
                    id, prompt, model, provider, status, priority,
                    submitted_at, started_at, completed_at,
                    documents, enable_web_search, enable_code_interpreter, cost_limit,
                    provider_job_id, worker_id, attempts, last_error,
                    report_paths, cost, tokens_used,
                    tenant_id, workspace_id, submitted_by, tags, callback_url, metadata,
                    auto_routed, routing_decision, batch_id
                ) VALUES (
                    ?, ?, ?, ?, ?, ?,
                    ?, ?, ?,
                    ?, ?, ?, ?,
                    ?, ?, ?, ?,
                    ?, ?, ?,
                    ?, ?, ?, ?, ?, ?,
                    ?, ?, ?
                )
                """,
                values,
            )

            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    async def dequeue(self, worker_id: str) -> ResearchJob | None:
        """Get next job from queue (highest priority, oldest first)."""
        return await asyncio.to_thread(self._dequeue_sync, worker_id)

    def _dequeue_sync(self, worker_id: str) -> ResearchJob | None:
        """Synchronous dequeue operation."""
        conn = self._open_conn()
        try:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            conn.execute("BEGIN IMMEDIATE")

            # Select job with highest priority
            cursor.execute("""
                SELECT * FROM research_queue
                WHERE status = 'queued'
                ORDER BY priority DESC, submitted_at ASC
                LIMIT 1
            """)

            row = cursor.fetchone()

            if not row:
                conn.rollback()
                return None

            job_id = row["id"]

            # Claim the job (atomic update)
            cursor.execute(
                """
                UPDATE research_queue
                SET status = 'processing',
                    worker_id = ?,
                    started_at = ?,
                    attempts = attempts + 1
                WHERE id = ? AND status = 'queued'
            """,
                (worker_id, datetime.now(UTC).isoformat(), job_id),
            )

            if cursor.rowcount == 0:
                conn.rollback()
                return None

            conn.commit()

            # Fetch updated job
            cursor.execute("SELECT * FROM research_queue WHERE id = ?", (job_id,))
            row = cursor.fetchone()

            return self._dict_to_job(dict(row))
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    async def get_job(self, job_id: str) -> ResearchJob | None:
        """Get job by ID."""
        return await asyncio.to_thread(self._get_job_sync, job_id)

    def _get_job_sync(self, job_id: str) -> ResearchJob | None:
        """Synchronous get job operation. Supports partial ID matching."""
        with contextlib.closing(self._open_conn()) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            # Try exact match first
            cursor.execute("SELECT * FROM research_queue WHERE id = ?", (job_id,))
            row = cursor.fetchone()

            # If no exact match and ID is short (< 36 chars), try prefix match
            if not row and len(job_id) < 36:
                # Escape SQL escape char and wildcards in user input before using in LIKE
                escaped_id = job_id.replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_")
                cursor.execute(
                    "SELECT * FROM research_queue WHERE id LIKE ? ESCAPE '\\'",
                    (f"{escaped_id}%",),
                )
                rows = cursor.fetchall()

                if len(rows) == 1:
                    row = rows[0]
                elif len(rows) > 1:
                    # Ambiguous prefix - raise so callers can distinguish
                    # "doesn't exist" from "refusing to guess". The previous
                    # ``return None`` silently looked identical to a missing
                    # job; cancel / status flows treated it as no-op.
                    matched_ids = [r["id"] for r in rows[:5]]
                    raise ValueError(
                        f"Ambiguous job-id prefix {job_id!r} matches {len(rows)} jobs "
                        f"(e.g., {matched_ids}); supply more characters."
                    )

            if not row:
                return None

            return self._dict_to_job(dict(row))

    async def update_status(
        self,
        job_id: str,
        status: JobStatus,
        error: str | None = None,
        provider_job_id: str | None = None,
    ) -> bool:
        """Update job status."""
        return await asyncio.to_thread(self._update_status_sync, job_id, status, error, provider_job_id)

    async def claim_submission(self, job_id: str) -> bool:
        """Atomically claim one queued job before any provider POST."""
        return await asyncio.to_thread(self._claim_submission_sync, job_id)

    def _claim_submission_sync(self, job_id: str) -> bool:
        connection = self._open_conn()
        try:
            cursor = connection.execute(
                """
                UPDATE research_queue
                SET status = ?, started_at = COALESCE(started_at, ?)
                WHERE id = ? AND status = ?
                """,
                (
                    JobStatus.PROCESSING.value,
                    datetime.now(UTC).isoformat(),
                    job_id,
                    JobStatus.QUEUED.value,
                ),
            )
            connection.commit()
            return cursor.rowcount == 1
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    async def cancel_queued_submission(self, job_id: str) -> bool:
        """Atomically cancel a job only while provider submission is unclaimed."""
        return await asyncio.to_thread(self._cancel_queued_submission_sync, job_id)

    def _cancel_queued_submission_sync(self, job_id: str) -> bool:
        connection = self._open_conn()
        try:
            cursor = connection.execute(
                """
                UPDATE research_queue
                SET status = ?, completed_at = COALESCE(completed_at, ?)
                WHERE id = ? AND status = ?
                """,
                (
                    JobStatus.CANCELLED.value,
                    datetime.now(UTC).isoformat(),
                    job_id,
                    JobStatus.QUEUED.value,
                ),
            )
            connection.commit()
            return cursor.rowcount == 1
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _update_status_sync(
        self, job_id: str, status: JobStatus, error: str | None, provider_job_id: str | None
    ) -> bool:
        """Synchronous status update. Terminal rows are left unchanged."""
        conn = self._open_conn()
        try:
            cursor = conn.cursor()

            updates = ["status = ?"]
            values: list[Any] = [status.value]

            if error:
                updates.append("last_error = ?")
                values.append(error)

            if provider_job_id:
                updates.append("provider_job_id = ?")
                values.append(provider_job_id)

            if status == JobStatus.PROCESSING:
                # Set started_at if not already set (e.g. web submit bypasses dequeue)
                updates.append("started_at = COALESCE(started_at, ?)")
                values.append(datetime.now(UTC).isoformat())

            if status in (JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED):
                updates.append("completed_at = COALESCE(completed_at, ?)")
                values.append(datetime.now(UTC).isoformat())

            values.append(job_id)
            values.extend(
                (
                    JobStatus.COMPLETED.value,
                    JobStatus.FAILED.value,
                    JobStatus.CANCELLED.value,
                )
            )

            # `updates` is built from trusted internal status flags; all values are parameterized (including job_id).
            # Terminal rows stay immutable so a late cancel, failure, or retry cannot rewrite history.
            cursor.execute(
                f"UPDATE research_queue SET {', '.join(updates)} WHERE id = ? AND status NOT IN (?, ?, ?)",
                values,
            )

            success = cursor.rowcount > 0
            conn.commit()

            return success
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    async def update_results(
        self,
        job_id: str,
        report_paths: dict[str, str],
        cost: float | None = None,
        tokens_used: int | None = None,
    ) -> bool:
        """Update job results."""
        _validate_result_usage(cost, tokens_used)
        return await asyncio.to_thread(self._update_results_sync, job_id, report_paths, cost, tokens_used)

    def _update_results_sync(
        self, job_id: str, report_paths: dict[str, str], cost: float | None, tokens_used: int | None
    ) -> bool:
        """Synchronous results update.

        Writes the cost-ledger event **before** committing the SQLite
        row. The previous order (commit then ledger.record) could lose
        the billing row if the process crashed between the two writes:
        the queue showed the job completed with cost recorded in the
        row, but the canonical cost_ledger.jsonl had no entry. With the
        ledger appended (and fsync'd) first, the ledger may briefly hold
        an entry for a row that didn't land - far less harmful than the
        inverse, and idempotency_key prevents a retry from double-billing.
        """
        conn = self._open_conn()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT provider, model, cost FROM research_queue WHERE id = ?", (job_id,))
            existing_row = cursor.fetchone()
            if existing_row is None:
                return False
            provider, model, previous_cost = existing_row

            # Stage the ledger event first. If the ledger cannot prove the
            # write, do not commit queue.cost because a retry would see no
            # delta and could permanently omit the canonical spend row.
            ledger_recorded = self._record_result_cost(
                job_id=job_id,
                provider=provider,
                model=model,
                previous_cost=previous_cost,
                cost=cost,
                tokens_used=tokens_used,
            )
            if ledger_recorded is None:
                return False

            cursor.execute(
                """
                UPDATE research_queue
                SET report_paths = ?, cost = ?, tokens_used = ?
                WHERE id = ?
            """,
                (json.dumps(report_paths), cost, tokens_used, job_id),
            )

            success = cursor.rowcount > 0
            conn.commit()

            if not success and ledger_recorded:
                logger.warning(
                    "Cost ledger event recorded but queue update failed for job %s; ledger has the expense, queue row is stale",
                    job_id,
                )

            return success
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    async def list_jobs(
        self,
        status: JobStatus | None = None,
        tenant_id: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[ResearchJob]:
        """List jobs with filtering."""
        return await asyncio.to_thread(self._list_jobs_sync, status, tenant_id, limit, offset)

    def _list_jobs_sync(
        self, status: JobStatus | None, tenant_id: str | None, limit: int, offset: int
    ) -> list[ResearchJob]:
        """Synchronous list jobs."""
        conn = self._open_conn()
        try:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            query = "SELECT * FROM research_queue WHERE 1=1"
            params: list[Any] = []

            if status:
                query += " AND status = ?"
                params.append(status.value)

            if tenant_id:
                query += " AND tenant_id = ?"
                params.append(tenant_id)

            query += " ORDER BY submitted_at DESC LIMIT ? OFFSET ?"
            params.extend([limit, offset])

            cursor.execute(query, params)
            rows = cursor.fetchall()

            return [self._dict_to_job(dict(row)) for row in rows]
        finally:
            conn.close()

    async def cancel_job(self, job_id: str) -> bool:
        """Cancel a job."""
        return await self.update_status(job_id, JobStatus.CANCELLED)

    async def cancel_active_job(self, job_id: str) -> bool:
        """Atomically cancel a job only while it remains active."""
        return await asyncio.to_thread(self._cancel_active_job_sync, job_id)

    def _cancel_active_job_sync(self, job_id: str) -> bool:
        connection = self._open_conn()
        try:
            cursor = connection.execute(
                """
                UPDATE research_queue
                SET status = ?, completed_at = COALESCE(completed_at, ?)
                WHERE id = ? AND status IN (?, ?)
                """,
                (
                    JobStatus.CANCELLED.value,
                    datetime.now(UTC).isoformat(),
                    job_id,
                    JobStatus.QUEUED.value,
                    JobStatus.PROCESSING.value,
                ),
            )
            connection.commit()
            return cursor.rowcount == 1
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    async def clear_cleanup_metadata(self, job_id: str) -> bool:
        """Atomically clear provider resource IDs after confirmed cleanup."""
        return await asyncio.to_thread(self._clear_cleanup_metadata_sync, job_id)

    def _clear_cleanup_metadata_sync(self, job_id: str) -> bool:
        connection = self._open_conn()
        try:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute("SELECT metadata FROM research_queue WHERE id = ?", (job_id,)).fetchone()
            if row is None:
                connection.rollback()
                return False
            metadata: dict[str, Any] = _safe_json_loads(row[0], {}, f"job {job_id} metadata")
            for key in ("cleanup_vector_store", "provider_file_ids", "uploaded_files", "vector_store_id"):
                metadata.pop(key, None)
            cursor = connection.execute(
                "UPDATE research_queue SET metadata = ? WHERE id = ?",
                (json.dumps(metadata), job_id),
            )
            connection.commit()
            return cursor.rowcount == 1
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    async def get_queue_stats(self) -> dict[str, Any]:
        """Get queue statistics."""
        return await asyncio.to_thread(self._get_stats_sync)

    def _get_stats_sync(self) -> dict[str, Any]:
        """Synchronous stats calculation."""
        conn = self._open_conn()
        try:
            cursor = conn.cursor()

            cursor.execute("""
                SELECT status, COUNT(*) as count
                FROM research_queue
                GROUP BY status
            """)

            stats = {row[0]: row[1] for row in cursor.fetchall()}

            cursor.execute("SELECT COUNT(*) FROM research_queue")
            total = cursor.fetchone()[0]

            return {
                "total": total,
                "by_status": stats,
                "queued": stats.get("queued", 0),
                "processing": stats.get("processing", 0),
                "completed": stats.get("completed", 0),
                "failed": stats.get("failed", 0),
            }
        finally:
            conn.close()

    async def cleanup_old_jobs(self, days: int = 30) -> int:
        """Remove old completed/failed jobs."""
        return await asyncio.to_thread(self._cleanup_sync, days)

    def _cleanup_sync(self, days: int) -> int:
        """Synchronous cleanup."""
        conn = self._open_conn()
        try:
            cursor = conn.cursor()

            cutoff = (datetime.now(UTC) - timedelta(days=days)).isoformat()

            # Inclusive boundary: with days=0 the cutoff is "now", and a job
            # completed in the same clock tick must still be cleaned up.
            # A strict `<` left a timing race (job completed_at == cutoff on a
            # coarse clock), which intermittently deleted nothing.
            cursor.execute(
                """
                DELETE FROM research_queue
                WHERE status IN ('completed', 'failed', 'cancelled')
                AND completed_at <= ?
            """,
                (cutoff,),
            )

            deleted = cursor.rowcount
            conn.commit()

            return deleted
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
