"""Durable SQLite store and state machine for MCP Tasks (2026-07-28).

Server-side persistence and authorization boundary for ``io.modelcontextprotocol/tasks``
and ``docs/design/mcp-research-task-lifecycle.md``. Tasks commit durably before returning
handles, reauthorize on every read/update/cancel/replay/notify, preserve pending inputs
across restarts, and use atomic single-winner terminal transitions.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import secrets
import sqlite3
import threading
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal

from deepr.mcp.request_context import MCPRequestIdentity

MCPTaskStatus = Literal["working", "input_required", "completed", "failed", "cancelled"]
MCPInputStatus = Literal["pending", "accepted", "declined", "cancelled"]

TERMINAL_TASK_STATUSES: frozenset[str] = frozenset({"completed", "failed", "cancelled"})
VALID_INPUT_ACTIONS: frozenset[str] = frozenset({"accept", "decline", "cancel"})

DEFAULT_TASK_TTL_MS = 3_600_000
DEFAULT_POLL_INTERVAL_MS = 2_000
MAX_TASK_ID_LENGTH = 128
MAX_INPUT_RESPONSES_PER_UPDATE = 32
MAX_INPUT_RESPONSE_JSON_BYTES = 64_000

TaskNotificationCallback = Callable[[dict[str, Any]], Awaitable[None]]


class MCPTaskError(Exception):
    """Base error for MCP Tasks store invariants."""


class TaskAccessDeniedError(MCPTaskError):
    """Task does not exist or caller is not authorized to observe it."""


class TaskExpiredError(MCPTaskError):
    """Task TTL elapsed; handle no longer conveys authority."""


class TaskConflictError(MCPTaskError):
    """Conflicting replay or invalid state transition for a task."""


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _format_iso_utc(dt: datetime) -> str:
    utc_dt = dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)
    return utc_dt.isoformat().replace("+00:00", "Z")


def _parse_iso_utc(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)


def _canonical_request_digest(tool_name: str, arguments: dict[str, Any]) -> str:
    payload = json.dumps(
        {"tool": tool_name, "arguments": arguments}, sort_keys=True, default=str, separators=(",", ":")
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _effective_identity(identity: MCPRequestIdentity | None) -> MCPRequestIdentity:
    return identity if identity is not None else MCPRequestIdentity.local_stdio()


def _safe_rollback(conn: sqlite3.Connection) -> None:
    if conn.in_transaction:
        conn.execute("ROLLBACK")


def _default_mcp_tasks_db() -> Path:
    from deepr.config import runtime_data_path

    return runtime_data_path("mcp_tasks.db")


@dataclass(frozen=True)
class MCPTaskRecord:
    """Durable server-side record for one MCP Task."""

    task_id: str
    job_id: str
    tool_name: str
    owner_id: str
    authentication: str
    scoped_key_id: str | None
    expert_scope: tuple[str, ...]
    request_key: str | None
    request_digest: str
    status: MCPTaskStatus
    status_message: str | None
    bounds: dict[str, Any]
    consumed: dict[str, Any]
    trace_id: str
    artifact_refs: dict[str, Any]
    result: dict[str, Any] | None
    error: dict[str, Any] | None
    cancel_requested_at: str | None
    created_at: str
    last_updated_at: str
    ttl_ms: int | None
    poll_interval_ms: int | None

    @property
    def is_terminal(self) -> bool:
        return self.status in TERMINAL_TASK_STATUSES

    def is_expired(self, *, now: datetime | None = None) -> bool:
        if self.ttl_ms is None:
            return False
        current = now or _utc_now()
        created = _parse_iso_utc(self.created_at)
        return current > created + timedelta(milliseconds=self.ttl_ms)

    def to_task_fields(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "taskId": self.task_id,
            "status": self.status,
            "createdAt": self.created_at,
            "lastUpdatedAt": self.last_updated_at,
            "ttlMs": self.ttl_ms,
        }
        if self.status_message is not None:
            payload["statusMessage"] = self.status_message
        if self.poll_interval_ms is not None:
            payload["pollIntervalMs"] = self.poll_interval_ms
        return payload

    def to_create_task_result(self) -> dict[str, Any]:
        return {"resultType": "task", **self.to_task_fields()}

    def to_detailed_task(self, pending_inputs: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
        detail = self.to_task_fields()
        if self.status == "input_required":
            detail["inputRequests"] = dict(pending_inputs or {})
        elif self.status == "completed" and self.result is not None:
            detail["result"] = self.result
        elif self.status == "failed" and self.error is not None:
            detail["error"] = self.error
        return detail


@dataclass(frozen=True)
class MCPTaskInputRecord:
    """One durable elicitation/input request attached to an MCP Task."""

    task_id: str
    input_key: str
    request_payload: dict[str, Any]
    bounds: dict[str, Any]
    consumed: dict[str, Any]
    status: MCPInputStatus
    response_payload: dict[str, Any] | None
    created_at: str
    responded_at: str | None


@dataclass(frozen=True)
class TaskUpdateOutcome:
    """Result of applying ``tasks/update`` input responses."""

    task: MCPTaskRecord
    accepted_keys: tuple[str, ...] = field(default_factory=tuple)
    declined_keys: tuple[str, ...] = field(default_factory=tuple)
    ignored_keys: tuple[str, ...] = field(default_factory=tuple)
    resumed_working: bool = False


def _row_to_task(row: tuple[Any, ...]) -> MCPTaskRecord:
    return MCPTaskRecord(
        task_id=str(row[0]),
        job_id=str(row[1]),
        tool_name=str(row[2]),
        owner_id=str(row[3]),
        authentication=str(row[4]),
        scoped_key_id=str(row[5]) if row[5] is not None else None,
        expert_scope=tuple(json.loads(row[6] or "[]")),
        request_key=str(row[7]) if row[7] is not None else None,
        request_digest=str(row[8]),
        status=row[9],
        status_message=str(row[10]) if row[10] is not None else None,
        bounds=json.loads(row[11] or "{}"),
        consumed=json.loads(row[12] or "{}"),
        trace_id=str(row[13] or ""),
        artifact_refs=json.loads(row[14] or "{}"),
        result=json.loads(row[15]) if row[15] is not None else None,
        error=json.loads(row[16]) if row[16] is not None else None,
        cancel_requested_at=str(row[17]) if row[17] is not None else None,
        created_at=str(row[18]),
        last_updated_at=str(row[19]),
        ttl_ms=int(row[20]) if row[20] is not None else None,
        poll_interval_ms=int(row[21]) if row[21] is not None else None,
    )


def _row_to_input(row: tuple[Any, ...]) -> MCPTaskInputRecord:
    return MCPTaskInputRecord(
        task_id=str(row[0]),
        input_key=str(row[1]),
        request_payload=json.loads(row[2]),
        bounds=json.loads(row[3] or "{}"),
        consumed=json.loads(row[4] or "{}"),
        status=row[5],
        response_payload=json.loads(row[6]) if row[6] is not None else None,
        created_at=str(row[7]),
        responded_at=str(row[8]) if row[8] is not None else None,
    )


def _identity_can_access(task: MCPTaskRecord, identity: MCPRequestIdentity) -> bool:
    if task.owner_id != identity.owner_id:
        return False
    if task.authentication != identity.authentication:
        return False
    if identity.authentication == "scoped_key":
        if task.scoped_key_id != identity.scoped_key_id:
            return False
        if identity.expert_allowlist:
            if not task.expert_scope:
                return False
            allowed = set(identity.expert_allowlist)
            if not all(expert in allowed for expert in task.expert_scope):
                return False
    return True


def _validate_input_response_entry(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise TaskConflictError("Each inputResponses entry must be an object")
    action = value.get("action")
    if not isinstance(action, str) or action not in VALID_INPUT_ACTIONS:
        raise TaskConflictError(f"Invalid input response action: {action!r}")
    normalized: dict[str, Any] = {"action": action}
    if "content" in value:
        content = value["content"]
        if content is not None and not isinstance(content, dict):
            raise TaskConflictError("inputResponses content must be an object when present")
        if content is not None:
            normalized["content"] = dict(content)
    encoded = json.dumps(normalized, sort_keys=True, default=str)
    if len(encoded.encode("utf-8")) > MAX_INPUT_RESPONSE_JSON_BYTES:
        raise TaskConflictError("inputResponses entry exceeds maximum size limit")
    return normalized


_SQL_SELECT_TASK_BY_ID = (
    "SELECT task_id, job_id, tool_name, owner_id, authentication, scoped_key_id, "
    "expert_scope_json, request_key, request_digest, status, status_message, "
    "bounds_json, consumed_json, trace_id, artifact_refs_json, result_json, "
    "error_json, cancel_requested_at, created_at, last_updated_at, ttl_ms, "
    "poll_interval_ms "
    "FROM mcp_tasks WHERE task_id = ?"
)

_SQL_SELECT_TASK_BY_KEY = (
    "SELECT task_id, job_id, tool_name, owner_id, authentication, scoped_key_id, "
    "expert_scope_json, request_key, request_digest, status, status_message, "
    "bounds_json, consumed_json, trace_id, artifact_refs_json, result_json, "
    "error_json, cancel_requested_at, created_at, last_updated_at, ttl_ms, "
    "poll_interval_ms "
    "FROM mcp_tasks WHERE owner_id = ? AND tool_name = ? AND request_key = ?"
)


class MCPTaskStore:
    """SQLite-backed durable store for MCP Tasks and pending input requests."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self._db_target: Path | str | None = db_path
        self._lock = threading.RLock()
        self._conn: sqlite3.Connection | None = None
        self._subscribers: dict[
            str, dict[str, tuple[TaskNotificationCallback, MCPRequestIdentity | None, Callable[[], bool] | None]]
        ] = {}

    @property
    def db_path(self) -> Path | str:
        if self._db_target is None:
            self._db_target = _default_mcp_tasks_db()
        return self._db_target

    def _connect(self) -> sqlite3.Connection:
        if self._conn is not None:
            return self._conn
        db_target = self.db_path
        target = str(db_target)
        if target != ":memory:":
            Path(target).parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(target, check_same_thread=False, isolation_level=None, timeout=5.0)
        if target != ":memory:":
            conn.execute("PRAGMA busy_timeout=5000")
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA foreign_keys=ON")
        self._create_tables(conn)
        self._conn = conn
        return conn

    @staticmethod
    def _create_tables(conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS mcp_tasks (
                task_id TEXT PRIMARY KEY, job_id TEXT NOT NULL, tool_name TEXT NOT NULL,
                owner_id TEXT NOT NULL, authentication TEXT NOT NULL, scoped_key_id TEXT,
                expert_scope_json TEXT NOT NULL DEFAULT '[]', request_key TEXT,
                request_digest TEXT NOT NULL, status TEXT NOT NULL, status_message TEXT,
                bounds_json TEXT NOT NULL DEFAULT '{}', consumed_json TEXT NOT NULL DEFAULT '{}',
                trace_id TEXT NOT NULL DEFAULT '', artifact_refs_json TEXT NOT NULL DEFAULT '{}',
                result_json TEXT, error_json TEXT, cancel_requested_at TEXT,
                created_at TEXT NOT NULL, last_updated_at TEXT NOT NULL,
                ttl_ms INTEGER, poll_interval_ms INTEGER
            );
            CREATE UNIQUE INDEX IF NOT EXISTS idx_mcp_tasks_owner_req_key
                ON mcp_tasks (owner_id, tool_name, request_key) WHERE request_key IS NOT NULL;
            CREATE INDEX IF NOT EXISTS idx_mcp_tasks_job_id ON mcp_tasks (job_id);
            CREATE TABLE IF NOT EXISTS mcp_task_inputs (
                task_id TEXT NOT NULL, input_key TEXT NOT NULL, request_json TEXT NOT NULL,
                bounds_json TEXT NOT NULL DEFAULT '{}', consumed_json TEXT NOT NULL DEFAULT '{}',
                status TEXT NOT NULL, response_json TEXT, created_at TEXT NOT NULL,
                responded_at TEXT, PRIMARY KEY (task_id, input_key),
                FOREIGN KEY (task_id) REFERENCES mcp_tasks(task_id) ON DELETE CASCADE
            );
            """
        )

    def close(self) -> None:
        with self._lock:
            if self._conn is not None:
                self._conn.close()
                self._conn = None

    def _fetch_task_unlocked(self, conn: sqlite3.Connection, task_id: str) -> MCPTaskRecord | None:
        cur = conn.execute(_SQL_SELECT_TASK_BY_ID, (task_id,))
        row = cur.fetchone()
        return _row_to_task(row) if row is not None else None

    def _require_task_unlocked(self, conn: sqlite3.Connection, task_id: str) -> MCPTaskRecord:
        record = self._fetch_task_unlocked(conn, task_id)
        if record is None:
            raise MCPTaskError(f"Committed task row disappeared: {task_id}")
        return record

    def _fetch_inputs_unlocked(self, conn: sqlite3.Connection, task_id: str) -> list[MCPTaskInputRecord]:
        cur = conn.execute(
            """
            SELECT task_id, input_key, request_json, bounds_json, consumed_json,
                   status, response_json, created_at, responded_at
            FROM mcp_task_inputs
            WHERE task_id = ?
            ORDER BY created_at ASC, input_key ASC
            """,
            (task_id,),
        )
        return [_row_to_input(row) for row in cur.fetchall()]

    def _pending_inputs_map_unlocked(self, conn: sqlite3.Connection, task_id: str) -> dict[str, dict[str, Any]]:
        return {
            item.input_key: item.request_payload
            for item in self._fetch_inputs_unlocked(conn, task_id)
            if item.status == "pending"
        }

    def create_or_reconcile_task(
        self,
        *,
        job_id: str,
        tool_name: str,
        arguments: dict[str, Any],
        identity: MCPRequestIdentity | None,
        bounds: dict[str, Any],
        trace_id: str = "",
        artifact_refs: dict[str, Any] | None = None,
        expert_scope: tuple[str, ...] = (),
        request_key: str | None = None,
        status_message: str | None = None,
        ttl_ms: int | None = DEFAULT_TASK_TTL_MS,
        poll_interval_ms: int | None = DEFAULT_POLL_INTERVAL_MS,
        now: datetime | None = None,
    ) -> tuple[MCPTaskRecord, bool]:
        """Durably bind a task before returning ``CreateTaskResult``.

        Returns ``(record, created)``. When ``request_key`` matches an existing
        unexpired task for the same principal and tool with the same canonical
        request digest, returns ``(existing, False)`` instead of dispatching
        duplicate work. Conflicting request digests fail closed.
        """
        principal = _effective_identity(identity)
        digest = _canonical_request_digest(tool_name, arguments)
        current_dt = now or _utc_now()
        stamp = _format_iso_utc(current_dt)
        clean_key = request_key.strip() if isinstance(request_key, str) and request_key.strip() else None

        with self._lock:
            conn = self._connect()
            conn.execute("BEGIN IMMEDIATE")
            try:
                if clean_key is not None:
                    existing_cur = conn.execute(
                        _SQL_SELECT_TASK_BY_KEY,
                        (principal.owner_id, tool_name, clean_key),
                    )
                    existing_row = existing_cur.fetchone()
                    if existing_row is not None:
                        existing = _row_to_task(existing_row)
                        if not _identity_can_access(existing, principal):
                            raise TaskAccessDeniedError("Task not found")
                        if existing.request_digest != digest:
                            raise TaskConflictError("Idempotency key already bound to different request arguments")
                        if not existing.is_expired(now=current_dt):
                            conn.execute("COMMIT")
                            return existing, False
                        # Expired replay key cannot be reused to revive authority.
                        raise TaskExpiredError("Previous task for this request key has expired")

                task_id = f"task_{secrets.token_urlsafe(24)}"
                conn.execute(
                    """
                    INSERT INTO mcp_tasks (
                        task_id, job_id, tool_name, owner_id, authentication, scoped_key_id,
                        expert_scope_json, request_key, request_digest, status, status_message,
                        bounds_json, consumed_json, trace_id, artifact_refs_json, result_json,
                        error_json, cancel_requested_at, created_at, last_updated_at, ttl_ms,
                        poll_interval_ms
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        task_id,
                        job_id,
                        tool_name,
                        principal.owner_id,
                        principal.authentication,
                        principal.scoped_key_id,
                        json.dumps(list(expert_scope)),
                        clean_key,
                        digest,
                        "working",
                        status_message,
                        json.dumps(bounds, sort_keys=True, default=str),
                        json.dumps({"cost_usd": 0.0}, sort_keys=True),
                        trace_id,
                        json.dumps(artifact_refs or {}, sort_keys=True, default=str),
                        None,
                        None,
                        None,
                        stamp,
                        stamp,
                        ttl_ms,
                        poll_interval_ms,
                    ),
                )
                created = self._require_task_unlocked(conn, task_id)
                conn.execute("COMMIT")
                return created, True
            except BaseException:
                _safe_rollback(conn)
                raise

    def get_task_authorized(
        self,
        task_id: str,
        identity: MCPRequestIdentity | None,
        *,
        now: datetime | None = None,
    ) -> tuple[MCPTaskRecord, dict[str, dict[str, Any]]]:
        """Reauthorize caller identity/scopes and return task + pending inputs."""
        principal = _effective_identity(identity)
        current_dt = now or _utc_now()
        with self._lock:
            conn = self._connect()
            task = self._fetch_task_unlocked(conn, task_id)
            if task is None or not _identity_can_access(task, principal):
                raise TaskAccessDeniedError("Failed to retrieve task: Task not found")
            if task.is_expired(now=current_dt):
                raise TaskExpiredError("Failed to retrieve task: Task has expired")
            pending = self._pending_inputs_map_unlocked(conn, task_id) if task.status == "input_required" else {}
            return task, pending

    def get_task_internal(self, task_id: str) -> MCPTaskRecord | None:
        """Internal worker/lifecycle lookup without client authorization."""
        with self._lock:
            return self._fetch_task_unlocked(self._connect(), task_id)

    def list_task_inputs(self, task_id: str) -> list[MCPTaskInputRecord]:
        """Return all input records for a task (ordered by creation)."""
        with self._lock:
            return self._fetch_inputs_unlocked(self._connect(), task_id)

    def request_input(
        self,
        task_id: str,
        *,
        input_key: str,
        request_payload: dict[str, Any],
        status_message: str | None = None,
        consumed: dict[str, Any] | None = None,
        now: datetime | None = None,
    ) -> MCPTaskRecord:
        """Persist a pending input request and move the task to ``input_required``."""
        key = input_key.strip()
        if not key:
            raise TaskConflictError("input_key must be non-empty")
        stamp = _format_iso_utc(now or _utc_now())
        with self._lock:
            conn = self._connect()
            conn.execute("BEGIN IMMEDIATE")
            try:
                task = self._fetch_task_unlocked(conn, task_id)
                if task is None:
                    raise TaskAccessDeniedError("Task not found")
                if task.is_terminal:
                    raise TaskConflictError(f"Cannot request input on terminal task ({task.status})")
                merged_consumed = dict(task.consumed)
                if consumed:
                    merged_consumed.update(consumed)
                try:
                    conn.execute(
                        """
                        INSERT INTO mcp_task_inputs (
                            task_id, input_key, request_json, bounds_json, consumed_json,
                            status, response_json, created_at, responded_at
                        ) VALUES (?, ?, ?, ?, ?, 'pending', NULL, ?, NULL)
                        """,
                        (
                            task_id,
                            key,
                            json.dumps(request_payload, sort_keys=True, default=str),
                            json.dumps(task.bounds, sort_keys=True, default=str),
                            json.dumps(merged_consumed, sort_keys=True, default=str),
                            stamp,
                        ),
                    )
                except sqlite3.IntegrityError as exc:
                    raise TaskConflictError(f"Input key {key!r} has already been used for this task") from exc
                conn.execute(
                    """
                    UPDATE mcp_tasks
                    SET status = 'input_required',
                        status_message = COALESCE(?, status_message),
                        consumed_json = ?,
                        last_updated_at = ?
                    WHERE task_id = ?
                    """,
                    (status_message, json.dumps(merged_consumed, sort_keys=True, default=str), stamp, task_id),
                )
                updated = self._require_task_unlocked(conn, task_id)
                conn.execute("COMMIT")
                return updated
            except BaseException:
                _safe_rollback(conn)
                raise

    def _apply_input_entry_unlocked(
        self,
        conn: sqlite3.Connection,
        task: MCPTaskRecord,
        existing_inputs: dict[str, MCPTaskInputRecord],
        key: str,
        response: dict[str, Any],
        stamp: str,
    ) -> Literal["accepted", "declined", "ignored"]:
        record = existing_inputs.get(key)
        if record is None:
            return "ignored"
        if record.status != "pending":
            if record.response_payload == response:
                return "ignored"
            raise TaskConflictError(
                f"Conflicting response for already-answered input key {key!r} (status={record.status})"
            )
        if task.is_terminal:
            return "ignored"
        action = response["action"]
        new_status: MCPInputStatus = (
            "accepted" if action == "accept" else ("declined" if action == "decline" else "cancelled")
        )
        conn.execute(
            """
            UPDATE mcp_task_inputs
            SET status = ?, response_json = ?, responded_at = ?
            WHERE task_id = ? AND input_key = ?
            """,
            (new_status, json.dumps(response, sort_keys=True, default=str), stamp, task.task_id, key),
        )
        return "accepted" if new_status == "accepted" else "declined"

    @staticmethod
    def _cancel_pending_inputs_unlocked(conn: sqlite3.Connection, task_id: str, stamp: str) -> None:
        conn.execute(
            "UPDATE mcp_task_inputs SET status = 'cancelled', responded_at = COALESCE(responded_at, ?) "
            "WHERE task_id = ? AND status = 'pending'",
            (stamp, task_id),
        )

    def _transition_after_inputs_unlocked(
        self, conn: sqlite3.Connection, task: MCPTaskRecord, *, has_accepted: bool, has_declined: bool, stamp: str
    ) -> bool:
        if task.is_terminal:
            return False
        if has_declined:
            conn.execute(
                "UPDATE mcp_tasks SET status = 'cancelled', status_message = ?, last_updated_at = ? "
                "WHERE task_id = ? AND status NOT IN ('completed', 'failed', 'cancelled')",
                ("Client declined required input; task cancelled with no further spend.", stamp, task.task_id),
            )
            self._cancel_pending_inputs_unlocked(conn, task.task_id, stamp)
            return False
        if not has_accepted or self._pending_inputs_map_unlocked(conn, task.task_id):
            return False
        next_status: MCPTaskStatus = "cancelled" if task.cancel_requested_at else "working"
        next_message = (
            "Cancellation requested before input resumption."
            if next_status == "cancelled"
            else "Required input accepted; resuming task."
        )
        conn.execute(
            "UPDATE mcp_tasks SET status = ?, status_message = ?, last_updated_at = ? "
            "WHERE task_id = ? AND status NOT IN ('completed', 'failed', 'cancelled')",
            (next_status, next_message, stamp, task.task_id),
        )
        if next_status == "cancelled":
            self._cancel_pending_inputs_unlocked(conn, task.task_id, stamp)
        return next_status == "working"

    def apply_input_responses(
        self,
        task_id: str,
        identity: MCPRequestIdentity | None,
        input_responses: dict[str, Any],
        *,
        now: datetime | None = None,
    ) -> TaskUpdateOutcome:
        """Apply client ``inputResponses`` atomically and idempotently.

        Enforces one-time acceptance, rejects conflicting replays against
        already-answered keys, preserves declines across restarts, and resumes
        to ``working`` only when every pending input is accepted.
        """
        if not isinstance(input_responses, dict):
            raise TaskConflictError("inputResponses must be an object")
        if len(input_responses) > MAX_INPUT_RESPONSES_PER_UPDATE:
            raise TaskConflictError(
                f"inputResponses exceeds maximum of {MAX_INPUT_RESPONSES_PER_UPDATE} entries per update"
            )
        normalized = {str(key): _validate_input_response_entry(val) for key, val in input_responses.items()}
        principal = _effective_identity(identity)
        current_dt = now or _utc_now()
        stamp = _format_iso_utc(current_dt)

        with self._lock:
            conn = self._connect()
            conn.execute("BEGIN IMMEDIATE")
            try:
                task = self._fetch_task_unlocked(conn, task_id)
                if task is None or not _identity_can_access(task, principal):
                    raise TaskAccessDeniedError("Failed to update task: Task not found")
                if task.is_expired(now=current_dt):
                    raise TaskExpiredError("Failed to update task: Task has expired")

                existing_inputs = {item.input_key: item for item in self._fetch_inputs_unlocked(conn, task_id)}
                batch_has_decline = not task.is_terminal and any(
                    key in existing_inputs
                    and existing_inputs[key].status == "pending"
                    and response["action"] != "accept"
                    for key, response in normalized.items()
                )
                buckets: dict[str, list[str]] = {"accepted": [], "declined": [], "ignored": []}
                for key, response in normalized.items():
                    if (
                        batch_has_decline
                        and key in existing_inputs
                        and existing_inputs[key].status == "pending"
                        and response["action"] == "accept"
                    ):
                        buckets["ignored"].append(key)
                        continue
                    disposition = self._apply_input_entry_unlocked(conn, task, existing_inputs, key, response, stamp)
                    buckets[disposition].append(key)

                resumed_working = self._transition_after_inputs_unlocked(
                    conn,
                    task,
                    has_accepted=bool(buckets["accepted"]),
                    has_declined=bool(buckets["declined"]),
                    stamp=stamp,
                )
                updated = self._require_task_unlocked(conn, task_id)
                conn.execute("COMMIT")
                return TaskUpdateOutcome(
                    task=updated,
                    accepted_keys=tuple(buckets["accepted"]),
                    declined_keys=tuple(buckets["declined"]),
                    ignored_keys=tuple(buckets["ignored"]),
                    resumed_working=resumed_working,
                )
            except BaseException:
                _safe_rollback(conn)
                raise

    def request_cancel(
        self,
        task_id: str,
        identity: MCPRequestIdentity | None,
        *,
        now: datetime | None = None,
    ) -> tuple[MCPTaskRecord, bool]:
        """Record durable cancellation intent without overwriting a terminal win."""
        principal = _effective_identity(identity)
        current_dt = now or _utc_now()
        stamp = _format_iso_utc(current_dt)
        with self._lock:
            conn = self._connect()
            conn.execute("BEGIN IMMEDIATE")
            try:
                task = self._fetch_task_unlocked(conn, task_id)
                if task is None or not _identity_can_access(task, principal):
                    raise TaskAccessDeniedError("Failed to cancel task: Task not found")
                if task.is_expired(now=current_dt):
                    raise TaskExpiredError("Failed to cancel task: Task has expired")
                if task.is_terminal:
                    conn.execute("COMMIT")
                    return task, False
                if task.cancel_requested_at is None:
                    conn.execute(
                        """
                        UPDATE mcp_tasks
                        SET cancel_requested_at = ?, last_updated_at = ?
                        WHERE task_id = ? AND status NOT IN ('completed', 'failed', 'cancelled')
                        """,
                        (stamp, stamp, task_id),
                    )
                updated = self._require_task_unlocked(conn, task_id)
                conn.execute("COMMIT")
                return updated, not updated.is_terminal
            except BaseException:
                _safe_rollback(conn)
                raise

    def finalize_cancelled(
        self,
        task_id: str,
        *,
        status_message: str | None = None,
        consumed: dict[str, Any] | None = None,
        now: datetime | None = None,
    ) -> MCPTaskRecord:
        """Transition a non-terminal task to ``cancelled`` (preserves terminal wins)."""
        stamp = _format_iso_utc(now or _utc_now())
        with self._lock:
            conn = self._connect()
            conn.execute("BEGIN IMMEDIATE")
            try:
                task = self._fetch_task_unlocked(conn, task_id)
                if task is None:
                    raise TaskAccessDeniedError("Task not found")
                if task.is_terminal:
                    conn.execute("COMMIT")
                    return task
                merged_consumed = dict(task.consumed)
                if consumed:
                    merged_consumed.update(consumed)
                conn.execute(
                    """
                    UPDATE mcp_tasks
                    SET status = 'cancelled',
                        status_message = ?,
                        consumed_json = ?,
                        cancel_requested_at = COALESCE(cancel_requested_at, ?),
                        last_updated_at = ?
                    WHERE task_id = ? AND status NOT IN ('completed', 'failed', 'cancelled')
                    """,
                    (
                        status_message or "Task cancelled.",
                        json.dumps(merged_consumed, sort_keys=True, default=str),
                        stamp,
                        stamp,
                        task_id,
                    ),
                )
                self._cancel_pending_inputs_unlocked(conn, task_id, stamp)
                updated = self._require_task_unlocked(conn, task_id)
                conn.execute("COMMIT")
                return updated
            except BaseException:
                _safe_rollback(conn)
                raise

    def complete_task(
        self,
        task_id: str,
        *,
        result: dict[str, Any],
        status_message: str | None = None,
        consumed: dict[str, Any] | None = None,
        artifact_refs: dict[str, Any] | None = None,
        now: datetime | None = None,
    ) -> MCPTaskRecord:
        """Atomically complete a non-terminal task with its final ``CallToolResult``."""
        stamp = _format_iso_utc(now or _utc_now())
        with self._lock:
            conn = self._connect()
            conn.execute("BEGIN IMMEDIATE")
            try:
                task = self._fetch_task_unlocked(conn, task_id)
                if task is None:
                    raise TaskAccessDeniedError("Task not found")
                if task.is_terminal:
                    conn.execute("COMMIT")
                    return task
                merged_consumed = dict(task.consumed)
                if consumed:
                    merged_consumed.update(consumed)
                merged_artifacts = dict(task.artifact_refs)
                if artifact_refs:
                    merged_artifacts.update(artifact_refs)
                conn.execute(
                    """
                    UPDATE mcp_tasks
                    SET status = 'completed',
                        status_message = ?,
                        consumed_json = ?,
                        artifact_refs_json = ?,
                        result_json = ?,
                        last_updated_at = ?
                    WHERE task_id = ? AND status NOT IN ('completed', 'failed', 'cancelled')
                    """,
                    (
                        status_message,
                        json.dumps(merged_consumed, sort_keys=True, default=str),
                        json.dumps(merged_artifacts, sort_keys=True, default=str),
                        json.dumps(result, sort_keys=True, default=str),
                        stamp,
                        task_id,
                    ),
                )
                self._cancel_pending_inputs_unlocked(conn, task_id, stamp)
                updated = self._require_task_unlocked(conn, task_id)
                conn.execute("COMMIT")
                return updated
            except BaseException:
                _safe_rollback(conn)
                raise

    def fail_task(
        self,
        task_id: str,
        *,
        error: dict[str, Any],
        status_message: str | None = None,
        consumed: dict[str, Any] | None = None,
        now: datetime | None = None,
    ) -> MCPTaskRecord:
        """Atomically fail a non-terminal task with a JSON-RPC error object."""
        if (
            not isinstance(error, dict)
            or not isinstance(error.get("code"), int)
            or not isinstance(error.get("message"), str)
        ):
            raise TaskConflictError(
                "Task failure error must be a JSON-RPC error object with integer code and string message"
            )
        stamp = _format_iso_utc(now or _utc_now())
        with self._lock:
            conn = self._connect()
            conn.execute("BEGIN IMMEDIATE")
            try:
                task = self._fetch_task_unlocked(conn, task_id)
                if task is None:
                    raise TaskAccessDeniedError("Task not found")
                if task.is_terminal:
                    conn.execute("COMMIT")
                    return task
                merged_consumed = dict(task.consumed)
                if consumed:
                    merged_consumed.update(consumed)
                conn.execute(
                    """
                    UPDATE mcp_tasks
                    SET status = 'failed',
                        status_message = ?,
                        consumed_json = ?,
                        error_json = ?,
                        last_updated_at = ?
                    WHERE task_id = ? AND status NOT IN ('completed', 'failed', 'cancelled')
                    """,
                    (
                        status_message,
                        json.dumps(merged_consumed, sort_keys=True, default=str),
                        json.dumps(error, sort_keys=True, default=str),
                        stamp,
                        task_id,
                    ),
                )
                self._cancel_pending_inputs_unlocked(conn, task_id, stamp)
                updated = self._require_task_unlocked(conn, task_id)
                conn.execute("COMMIT")
                return updated
            except BaseException:
                _safe_rollback(conn)
                raise

    def subscribe_task(
        self,
        task_id: str,
        callback: TaskNotificationCallback,
        *,
        identity: MCPRequestIdentity | None = None,
        is_authorized: Callable[[], bool] | None = None,
    ) -> str:
        """Register an in-process listener for ``notifications/tasks`` updates."""
        sub_id = f"tasksub_{secrets.token_hex(8)}"
        with self._lock:
            self._subscribers.setdefault(task_id, {})[sub_id] = (callback, identity, is_authorized)
        return sub_id

    def unsubscribe_task(self, task_id: str, subscription_id: str) -> None:
        with self._lock:
            bucket = self._subscribers.get(task_id)
            if bucket is not None:
                bucket.pop(subscription_id, None)
                if not bucket:
                    self._subscribers.pop(task_id, None)

    async def notify_task(self, task_id: str) -> None:
        """Push a ``notifications/tasks`` event carrying the current ``DetailedTask``."""
        with self._lock:
            conn = self._connect()
            task = self._fetch_task_unlocked(conn, task_id)
            if task is None or task.is_expired():
                self._subscribers.pop(task_id, None)
                return
            pending = self._pending_inputs_map_unlocked(conn, task_id) if task.status == "input_required" else {}
            bucket = self._subscribers.get(task_id, {})
            callbacks: list[TaskNotificationCallback] = []
            revoked_subs: list[str] = []
            for sub_id, (cb, sub_identity, check_fn) in list(bucket.items()):
                if sub_identity is not None and not _identity_can_access(task, sub_identity):
                    revoked_subs.append(sub_id)
                    continue
                if check_fn is not None and not check_fn():
                    revoked_subs.append(sub_id)
                    continue
                callbacks.append(cb)
            for sub_id in revoked_subs:
                bucket.pop(sub_id, None)
            if not bucket:
                self._subscribers.pop(task_id, None)
        if not callbacks:
            return
        notification = {
            "jsonrpc": "2.0",
            "method": "notifications/tasks",
            "params": task.to_detailed_task(pending),
        }
        await asyncio.gather(*(cb(notification) for cb in callbacks), return_exceptions=True)


__all__ = [
    "DEFAULT_POLL_INTERVAL_MS",
    "DEFAULT_TASK_TTL_MS",
    "TERMINAL_TASK_STATUSES",
    "MCPInputStatus",
    "MCPTaskError",
    "MCPTaskInputRecord",
    "MCPTaskRecord",
    "MCPTaskStatus",
    "MCPTaskStore",
    "TaskAccessDeniedError",
    "TaskConflictError",
    "TaskExpiredError",
    "TaskNotificationCallback",
    "TaskUpdateOutcome",
]
