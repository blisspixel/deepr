"""Persistent storage for research findings.

Offloads findings to persistent storage to manage memory during
long research sessions, with efficient retrieval by relevance.

Usage:
    from deepr.storage.findings_store import FindingsStore

    store = FindingsStore()

    # Store a finding
    stored = await store.store_finding(
        job_id="job123",
        phase=1,
        text="Key finding about topic X",
        metadata={"source": "https://example.com", "confidence": 0.85}
    )

    # Retrieve relevant findings
    findings = await store.retrieve_relevant(
        job_id="job123",
        query="topic X applications",
        top_k=5
    )
"""

import hashlib
import json
import math
import re
import sqlite3
import threading
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def _utc_now() -> datetime:
    """Return current UTC time (timezone-aware)."""
    return datetime.now(UTC)


# Default database path
DEFAULT_DB_PATH = Path("data/findings.db")


@dataclass
class StoredFinding:
    """A finding stored in persistent storage."""

    id: str
    job_id: str
    phase: int
    text: str
    confidence: float
    source: str | None
    finding_type: str
    timestamp: datetime
    metadata: dict[str, Any] = field(default_factory=dict)
    tokens: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.tokens:
            self.tokens = self._tokenize(self.text)

    @staticmethod
    def _tokenize(text: str) -> list[str]:
        """Tokenize text for search."""
        text = text.lower()
        text = re.sub(r"[^\w\s]", " ", text)
        return [t for t in text.split() if len(t) > 2]

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "job_id": self.job_id,
            "phase": self.phase,
            "text": self.text,
            "confidence": self.confidence,
            "source": self.source,
            "finding_type": self.finding_type,
            "timestamp": self.timestamp.isoformat(),
            "metadata": self.metadata,
        }

    @classmethod
    def from_row(cls, row: tuple[Any, ...]) -> "StoredFinding":
        """Create from database row."""
        (id, job_id, phase, text, confidence, source, finding_type, timestamp_str, metadata_json) = row

        return cls(
            id=id,
            job_id=job_id,
            phase=phase,
            text=text,
            confidence=confidence,
            source=source,
            finding_type=finding_type,
            timestamp=datetime.fromisoformat(timestamp_str),
            metadata=json.loads(metadata_json) if metadata_json else {},
        )


class FindingsStore:
    """Persistent storage for research findings.

    Uses SQLite for storage with simple TF-IDF-like retrieval
    for finding relevant findings.

    Attributes:
        db_path: Path to SQLite database
    """

    def __init__(self, db_path: Path | None = None) -> None:
        """Initialize the findings store.

        Args:
            db_path: Path to database file (default: data/findings.db)
        """
        if db_path is not None:
            self._db_path = db_path
        else:
            from deepr.config import runtime_data_path

            self._db_path = runtime_data_path("findings.db")
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(
            str(self._db_path),
            check_same_thread=False,
        )
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._create_tables()

        # Lock guarding the in-memory index. The connection accepts
        # cross-thread access (``check_same_thread=False``); without
        # this lock two concurrent ``store_finding`` calls would race
        # on the dict mutations below.
        self._lock = threading.RLock()

        # In-memory token index for fast retrieval
        self._token_index: dict[str, dict[str, int]] = {}  # token -> {finding_id: count}
        self._doc_lengths: dict[str, int] = {}  # finding_id -> token count
        self._load_index()

    def _create_tables(self) -> None:
        """Create database tables."""
        self._conn.executescript("""
            CREATE TABLE IF NOT EXISTS findings (
                id TEXT PRIMARY KEY,
                job_id TEXT NOT NULL,
                phase INTEGER NOT NULL,
                text TEXT NOT NULL,
                confidence REAL NOT NULL DEFAULT 0.5,
                source TEXT,
                finding_type TEXT NOT NULL DEFAULT 'fact',
                timestamp TEXT NOT NULL,
                metadata_json TEXT NOT NULL DEFAULT '{}'
            );

            CREATE INDEX IF NOT EXISTS idx_findings_job ON findings(job_id);
            CREATE INDEX IF NOT EXISTS idx_findings_phase ON findings(job_id, phase);

            CREATE TABLE IF NOT EXISTS finding_tokens (
                finding_id TEXT NOT NULL,
                token TEXT NOT NULL,
                count INTEGER NOT NULL DEFAULT 1,
                PRIMARY KEY (finding_id, token),
                FOREIGN KEY (finding_id) REFERENCES findings(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_tokens_token ON finding_tokens(token);
        """)
        self._conn.commit()

    def _load_index(self) -> None:
        """Load token index from database."""
        rows = self._conn.execute("SELECT finding_id, token, count FROM finding_tokens").fetchall()

        for finding_id, token, count in rows:
            if token not in self._token_index:
                self._token_index[token] = {}
            self._token_index[token][finding_id] = count
            self._doc_lengths[finding_id] = self._doc_lengths.get(finding_id, 0) + count

    async def store_finding(
        self,
        job_id: str,
        phase: int,
        text: str,
        metadata: dict[str, Any] | None = None,
        confidence: float = 0.5,
        source: str | None = None,
        finding_type: str = "fact",
    ) -> StoredFinding:
        """Store a finding in persistent storage.

        Args:
            job_id: Job identifier
            phase: Research phase number
            text: Finding text
            metadata: Optional additional metadata
            confidence: Confidence score (0-1)
            source: Source URL or reference
            finding_type: Type of finding

        Returns:
            StoredFinding object
        """
        # Generate ID from content hash
        content_hash = hashlib.sha256(f"{job_id}:{text}".encode()).hexdigest()[:16]
        finding_id = f"f_{content_hash}"

        timestamp = _utc_now()
        metadata = metadata or {}

        # Create finding object
        finding = StoredFinding(
            id=finding_id,
            job_id=job_id,
            phase=phase,
            text=text,
            confidence=confidence,
            source=source,
            finding_type=finding_type,
            timestamp=timestamp,
            metadata=metadata,
        )

        # Guard the full SQLite write + in-memory index mutation. The
        # shared connection is check_same_thread=False; concurrent
        # store_finding calls must not interleave statements/commits.
        token_counts = Counter(finding.tokens)
        with self._lock:
            self._conn.execute(
                """INSERT OR REPLACE INTO findings
                   (id, job_id, phase, text, confidence, source, finding_type, timestamp, metadata_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    finding.id,
                    finding.job_id,
                    finding.phase,
                    finding.text,
                    finding.confidence,
                    finding.source,
                    finding.finding_type,
                    finding.timestamp.isoformat(),
                    json.dumps(finding.metadata),
                ),
            )

            for token, count in token_counts.items():
                self._conn.execute(
                    """INSERT OR REPLACE INTO finding_tokens
                       (finding_id, token, count)
                       VALUES (?, ?, ?)""",
                    (finding.id, token, count),
                )

                # Update in-memory index
                if token not in self._token_index:
                    self._token_index[token] = {}
                self._token_index[token][finding.id] = count

            self._doc_lengths[finding.id] = sum(token_counts.values())
            self._conn.commit()

        return finding

    async def retrieve_relevant(
        self,
        job_id: str,
        query: str,
        top_k: int = 10,
        phase: int | None = None,
        min_confidence: float = 0.0,
    ) -> list[StoredFinding]:
        """Retrieve findings relevant to a query.

        Uses TF-IDF-like scoring for relevance ranking.

        Args:
            job_id: Job to search within
            query: Search query
            top_k: Maximum findings to return
            phase: Optional phase filter
            min_confidence: Minimum confidence filter

        Returns:
            List of relevant StoredFinding objects
        """
        # Tokenize query
        query_tokens = StoredFinding._tokenize(query)

        if not query_tokens:
            return []

        # Get candidate findings
        candidates = await self._get_candidates(job_id, query_tokens, phase)

        if not candidates:
            return []

        # Score candidates using TF-IDF-like scoring
        with self._lock:
            scored = []
            total_docs = len(self._doc_lengths)

            for finding_id in candidates:
                score = self._calculate_relevance_score(finding_id, query_tokens, total_docs)
                scored.append((finding_id, score))

        # Sort by score
        scored.sort(key=lambda x: x[1], reverse=True)

        # Retrieve top findings that meet min_confidence
        result: list[StoredFinding] = []
        for finding_id, _score in scored:
            finding = await self._get_finding(finding_id)
            if finding and finding.confidence >= min_confidence:
                result.append(finding)
                if len(result) >= top_k:
                    break

        return result

    async def get_findings_by_phase(
        self,
        job_id: str,
        phase: int,
    ) -> list[StoredFinding]:
        """Get all findings for a specific phase.

        Args:
            job_id: Job identifier
            phase: Phase number

        Returns:
            List of findings
        """
        with self._lock:
            rows = self._conn.execute(
                """SELECT id, job_id, phase, text, confidence, source,
                          finding_type, timestamp, metadata_json
                   FROM findings
                   WHERE job_id = ? AND phase = ?
                   ORDER BY timestamp""",
                (job_id, phase),
            ).fetchall()

        return [StoredFinding.from_row(row) for row in rows]

    async def get_all_findings(
        self,
        job_id: str,
    ) -> list[StoredFinding]:
        """Get all findings for a job.

        Args:
            job_id: Job identifier

        Returns:
            List of all findings
        """
        with self._lock:
            rows = self._conn.execute(
                """SELECT id, job_id, phase, text, confidence, source,
                          finding_type, timestamp, metadata_json
                   FROM findings
                   WHERE job_id = ?
                   ORDER BY phase, timestamp""",
                (job_id,),
            ).fetchall()

        return [StoredFinding.from_row(row) for row in rows]

    async def delete_job_findings(
        self,
        job_id: str,
    ) -> int:
        """Delete all findings for a job.

        Args:
            job_id: Job identifier

        Returns:
            Number of findings deleted
        """
        with self._lock:
            rows = self._conn.execute("SELECT id FROM findings WHERE job_id = ?", (job_id,)).fetchall()
            finding_ids = {row[0] for row in rows}

            try:
                self._conn.executemany(
                    "DELETE FROM finding_tokens WHERE finding_id = ?",
                    ((finding_id,) for finding_id in finding_ids),
                )
                cursor = self._conn.execute("DELETE FROM findings WHERE job_id = ?", (job_id,))
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise

            for token in list(self._token_index):
                token_findings = self._token_index[token]
                for finding_id in finding_ids:
                    token_findings.pop(finding_id, None)
                if not token_findings:
                    del self._token_index[token]
            for finding_id in finding_ids:
                self._doc_lengths.pop(finding_id, None)

            return cursor.rowcount

    async def get_stats(self, job_id: str | None = None) -> dict[str, Any]:
        """Get storage statistics.

        Args:
            job_id: Optional job to filter to

        Returns:
            Statistics dictionary
        """
        with self._lock:
            if job_id:
                row = self._conn.execute(
                    """SELECT COUNT(*), AVG(confidence), COUNT(DISTINCT phase)
                       FROM findings WHERE job_id = ?""",
                    (job_id,),
                ).fetchone()
            else:
                row = self._conn.execute(
                    """SELECT COUNT(*), AVG(confidence), COUNT(DISTINCT job_id)
                       FROM findings"""
                ).fetchone()

            count, avg_conf, distinct = row

            return {
                "total_findings": count or 0,
                "average_confidence": avg_conf or 0.0,
                "distinct_jobs_or_phases": distinct or 0,
                "unique_tokens": len(self._token_index),
                "indexed_documents": len(self._doc_lengths),
            }

    async def _get_candidates(
        self,
        job_id: str,
        query_tokens: list[str],
        phase: int | None,
    ) -> set[str]:
        """Get candidate finding IDs for a query.

        Args:
            job_id: Job identifier
            query_tokens: Query tokens
            phase: Optional phase filter

        Returns:
            Set of candidate finding IDs
        """
        with self._lock:
            candidates: set[str] = set()

            for token in query_tokens:
                if token in self._token_index:
                    candidates.update(self._token_index[token].keys())

            # Filter to job and phase
            if phase is not None:
                rows = self._conn.execute(
                    "SELECT id FROM findings WHERE job_id = ? AND phase = ?", (job_id, phase)
                ).fetchall()
            else:
                rows = self._conn.execute("SELECT id FROM findings WHERE job_id = ?", (job_id,)).fetchall()

            valid_ids = {row[0] for row in rows}
            return candidates & valid_ids

    def _calculate_relevance_score(
        self,
        finding_id: str,
        query_tokens: list[str],
        total_docs: int,
    ) -> float:
        """Calculate TF-IDF-like relevance score.

        Args:
            finding_id: Finding to score
            query_tokens: Query tokens
            total_docs: Total number of documents

        Returns:
            Relevance score
        """
        score = 0.0
        doc_length = self._doc_lengths.get(finding_id, 1)

        for token in query_tokens:
            if token not in self._token_index:
                continue

            token_findings = self._token_index[token]
            if finding_id not in token_findings:
                continue

            # Term frequency
            tf = token_findings[finding_id] / doc_length

            # Inverse document frequency
            doc_freq = len(token_findings)
            idf = math.log((total_docs + 1) / (doc_freq + 1))

            score += tf * idf

        return score

    async def _get_finding(self, finding_id: str) -> StoredFinding | None:
        """Get a finding by ID.

        Args:
            finding_id: Finding identifier

        Returns:
            StoredFinding or None
        """
        with self._lock:
            row = self._conn.execute(
                """SELECT id, job_id, phase, text, confidence, source,
                          finding_type, timestamp, metadata_json
                   FROM findings WHERE id = ?""",
                (finding_id,),
            ).fetchone()

        if not row:
            return None

        return StoredFinding.from_row(row)

    def close(self) -> None:
        """Close database connection."""
        with self._lock:
            self._conn.close()
