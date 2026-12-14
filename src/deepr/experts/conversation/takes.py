"""Durable expert-conversation takes (#386): propose, admit, settle, return, absorb.

A take lets a conversation hand off bounded research as a separately admitted
job with its own reservation under the conversation's parent budget, whose
result returns idempotently to the thread as ``ready_for_review`` without
mutating the conversation's frozen snapshot until an explicit host absorb.
"""

from __future__ import annotations

import json
import math
import sqlite3
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, cast

from deepr.experts.conversation.context import build_frozen_snapshot
from deepr.experts.conversation.models import (
    ConversationError,
    ErrorCode,
    ExpertSnapshotInput,
    canonical_json,
    invalid_request,
    owner_binding_sha256,
    sha256_json,
)
from deepr.experts.conversation.store import ExpertConversationStore

TAKE_SCHEMA_VERSION = "deepr-conversation-take-v1"
RETURN_POST_SCHEMA_VERSION = "deepr-conversation-take-return-v1"
SNAPSHOT_FORK_SCHEMA_VERSION = "deepr-conversation-snapshot-fork-v1"

MIN_PLAN_STEPS = 3
MAX_PLAN_STEPS = 7
MAX_RETURN_POINTS = 3
ALLOWED_TAKE_ROUTES: frozenset[str] = frozenset({"local", "plan", "metered"})

_TAKES_DDL = """
CREATE TABLE IF NOT EXISTS conversation_takes (
    take_id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL,
    owner_hash TEXT NOT NULL,
    source_turn_id TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    state TEXT NOT NULL,
    proposal_json TEXT NOT NULL,
    edited_proposal_json TEXT,
    job_id TEXT,
    reservation_id TEXT,
    effective_ceiling_usd REAL NOT NULL DEFAULT 0.0 CHECK (effective_ceiling_usd >= 0),
    actual_cost_usd REAL CHECK (actual_cost_usd IS NULL OR actual_cost_usd >= 0),
    stop_reason TEXT NOT NULL DEFAULT '',
    return_post_id TEXT,
    absorbed_snapshot_id TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (conversation_id) REFERENCES conversations(conversation_id) ON DELETE RESTRICT,
    FOREIGN KEY (source_turn_id) REFERENCES conversation_turns(turn_id) ON DELETE RESTRICT
);
CREATE INDEX IF NOT EXISTS idx_conversation_takes_conversation
    ON conversation_takes(conversation_id, created_at);

CREATE TABLE IF NOT EXISTS conversation_return_posts (
    return_post_id TEXT PRIMARY KEY,
    take_id TEXT NOT NULL UNIQUE,
    conversation_id TEXT NOT NULL,
    owner_hash TEXT NOT NULL,
    status TEXT NOT NULL,
    summary_json TEXT NOT NULL,
    summary_sha256 TEXT NOT NULL,
    settled_cost_usd REAL NOT NULL CHECK (settled_cost_usd >= 0),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (take_id) REFERENCES conversation_takes(take_id) ON DELETE RESTRICT,
    FOREIGN KEY (conversation_id) REFERENCES conversations(conversation_id) ON DELETE RESTRICT
);
CREATE INDEX IF NOT EXISTS idx_conversation_return_posts_conversation
    ON conversation_return_posts(conversation_id, created_at);

CREATE TABLE IF NOT EXISTS conversation_snapshot_forks (
    fork_id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL,
    take_id TEXT NOT NULL UNIQUE,
    owner_hash TEXT NOT NULL,
    parent_snapshot_id TEXT NOT NULL,
    new_snapshot_id TEXT NOT NULL UNIQUE,
    snapshot_json TEXT NOT NULL,
    snapshot_sha256 TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (conversation_id) REFERENCES conversations(conversation_id) ON DELETE RESTRICT,
    FOREIGN KEY (take_id) REFERENCES conversation_takes(take_id) ON DELETE RESTRICT
);
CREATE INDEX IF NOT EXISTS idx_conversation_snapshot_forks_conversation
    ON conversation_snapshot_forks(conversation_id, created_at);
"""


class TakeState(StrEnum):
    PROPOSED = "proposed"
    ADMITTED = "admitted"
    RUNNING = "running"
    READY_FOR_REVIEW = "ready_for_review"
    ABSORBED = "absorbed"
    DECLINED = "declined"
    BUDGET_EXHAUSTED = "budget_exhausted"
    FAILED = "failed"


_ACTIVE_BUDGET_STATES: frozenset[str] = frozenset({TakeState.ADMITTED.value, TakeState.RUNNING.value})
_SETTLED_BUDGET_STATES: frozenset[str] = frozenset(
    {
        TakeState.READY_FOR_REVIEW.value,
        TakeState.ABSORBED.value,
        TakeState.BUDGET_EXHAUSTED.value,
        TakeState.FAILED.value,
    }
)


def _finite_non_negative(value: float, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise invalid_request(f"{field_name} must be a non-negative finite number.", field_name=field_name)
    numeric = float(value)
    if not math.isfinite(numeric) or numeric < 0.0:
        raise invalid_request(f"{field_name} must be a non-negative finite number.", field_name=field_name)
    return numeric


def _clean_text(value: str, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise invalid_request(f"{field_name} must be non-empty text.", field_name=field_name)
    return value.strip()


@dataclass(frozen=True)
class ResearchProposal:
    """Turn-emitted proposal for a separately admitted research take."""

    question: str
    gap_reason: str
    plan_steps: tuple[str, ...]
    route: str
    cost_ceiling_usd: float
    stop_rule: str

    def __post_init__(self) -> None:
        question = _clean_text(self.question, "question")
        gap_reason = _clean_text(self.gap_reason, "gap_reason")
        stop_rule = _clean_text(self.stop_rule, "stop_rule")
        route = _clean_text(self.route, "route").lower()
        if route not in ALLOWED_TAKE_ROUTES:
            raise invalid_request(
                f"route must be one of {', '.join(sorted(ALLOWED_TAKE_ROUTES))}.",
                field_name="route",
            )
        steps = tuple(_clean_text(step, "plan_steps") for step in self.plan_steps)
        if not MIN_PLAN_STEPS <= len(steps) <= MAX_PLAN_STEPS:
            raise invalid_request(
                f"plan_steps must contain between {MIN_PLAN_STEPS} and {MAX_PLAN_STEPS} steps.",
                field_name="plan_steps",
            )
        ceiling = _finite_non_negative(self.cost_ceiling_usd, "cost_ceiling_usd")
        object.__setattr__(self, "question", question)
        object.__setattr__(self, "gap_reason", gap_reason)
        object.__setattr__(self, "plan_steps", steps)
        object.__setattr__(self, "route", route)
        object.__setattr__(self, "cost_ceiling_usd", ceiling)
        object.__setattr__(self, "stop_rule", stop_rule)

    def to_dict(self) -> dict[str, Any]:
        return {
            "question": self.question,
            "gap_reason": self.gap_reason,
            "plan_steps": list(self.plan_steps),
            "route": self.route,
            "cost_ceiling_usd": self.cost_ceiling_usd,
            "stop_rule": self.stop_rule,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ResearchProposal:
        return cls(
            question=str(data.get("question", "")),
            gap_reason=str(data.get("gap_reason", "")),
            plan_steps=tuple(str(step) for step in (data.get("plan_steps") or ())),
            route=str(data.get("route", "")),
            cost_ceiling_usd=float(data.get("cost_ceiling_usd", 0.0)),
            stop_rule=str(data.get("stop_rule", "")),
        )


@dataclass(frozen=True)
class TakeJobReceipt:
    """Job and reservation handles returned by the host-side job submitter."""

    job_id: str
    reservation_id: str
    reserved_ceiling_usd: float
    initial_state: TakeState = TakeState.ADMITTED

    def __post_init__(self) -> None:
        job_id = _clean_text(self.job_id, "job_id")
        reservation_id = _clean_text(self.reservation_id, "reservation_id")
        ceiling = _finite_non_negative(self.reserved_ceiling_usd, "reserved_ceiling_usd")
        if self.initial_state not in {TakeState.ADMITTED, TakeState.RUNNING}:
            raise invalid_request("initial_state must be admitted or running.", field_name="initial_state")
        object.__setattr__(self, "job_id", job_id)
        object.__setattr__(self, "reservation_id", reservation_id)
        object.__setattr__(self, "reserved_ceiling_usd", ceiling)


@dataclass(frozen=True)
class TakeReturnSummary:
    """Compact system return post posted back into the originating conversation."""

    headline: str
    key_points: tuple[str, ...]
    unverified_notes: tuple[str, ...]
    actual_cost_usd: float
    cost_ceiling_usd: float
    report_ref: str

    def __post_init__(self) -> None:
        headline = _clean_text(self.headline, "headline")
        report_ref = _clean_text(self.report_ref, "report_ref")
        points = tuple(_clean_text(point, "key_points") for point in self.key_points)
        if len(points) > MAX_RETURN_POINTS:
            raise invalid_request(
                f"key_points may contain at most {MAX_RETURN_POINTS} points.",
                field_name="key_points",
            )
        unverified = tuple(str(note).strip() for note in self.unverified_notes if str(note).strip())
        actual = _finite_non_negative(self.actual_cost_usd, "actual_cost_usd")
        ceiling = _finite_non_negative(self.cost_ceiling_usd, "cost_ceiling_usd")
        object.__setattr__(self, "headline", headline)
        object.__setattr__(self, "key_points", points)
        object.__setattr__(self, "unverified_notes", unverified)
        object.__setattr__(self, "actual_cost_usd", actual)
        object.__setattr__(self, "cost_ceiling_usd", ceiling)
        object.__setattr__(self, "report_ref", report_ref)

    def to_dict(self) -> dict[str, Any]:
        return {
            "headline": self.headline,
            "key_points": list(self.key_points),
            "unverified_notes": list(self.unverified_notes),
            "actual_cost_usd": self.actual_cost_usd,
            "cost_ceiling_usd": self.cost_ceiling_usd,
            "spend_line": f"${self.actual_cost_usd:.4f} / ${self.cost_ceiling_usd:.4f}",
            "report_ref": self.report_ref,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TakeReturnSummary:
        return cls(
            headline=str(data.get("headline", "")),
            key_points=tuple(str(p) for p in (data.get("key_points") or ())),
            unverified_notes=tuple(str(n) for n in (data.get("unverified_notes") or ())),
            actual_cost_usd=float(data.get("actual_cost_usd", 0.0)),
            cost_ceiling_usd=float(data.get("cost_ceiling_usd", 0.0)),
            report_ref=str(data.get("report_ref", "")),
        )


@dataclass(frozen=True)
class ConversationTakeRecord:
    """Durable take status line and lineage."""

    take_id: str
    conversation_id: str
    source_turn_id: str
    source_snapshot_id: str
    state: TakeState
    proposal: ResearchProposal
    edited_proposal: ResearchProposal | None = None
    job_id: str | None = None
    reservation_id: str | None = None
    effective_ceiling_usd: float = 0.0
    actual_cost_usd: float | None = None
    stop_reason: str = ""
    return_post_id: str | None = None
    absorbed_snapshot_id: str | None = None
    created_at: str = ""
    updated_at: str = ""

    @property
    def active_proposal(self) -> ResearchProposal:
        return self.edited_proposal or self.proposal

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": TAKE_SCHEMA_VERSION,
            "take_id": self.take_id,
            "conversation_id": self.conversation_id,
            "source_turn_id": self.source_turn_id,
            "source_snapshot_id": self.source_snapshot_id,
            "state": self.state.value,
            "proposal": self.proposal.to_dict(),
            "edited_proposal": self.edited_proposal.to_dict() if self.edited_proposal else None,
            "active_proposal": self.active_proposal.to_dict(),
            "job_id": self.job_id,
            "reservation_id": self.reservation_id,
            "effective_ceiling_usd": self.effective_ceiling_usd,
            "actual_cost_usd": self.actual_cost_usd,
            "stop_reason": self.stop_reason,
            "return_post_id": self.return_post_id,
            "absorbed_snapshot_id": self.absorbed_snapshot_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass(frozen=True)
class ReturnPostRecord:
    """Durable system turn posted back into a conversation when a take settles."""

    return_post_id: str
    take_id: str
    conversation_id: str
    status: str
    summary: TakeReturnSummary
    summary_sha256: str
    settled_cost_usd: float
    created_at: str
    updated_at: str
    replayed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": RETURN_POST_SCHEMA_VERSION,
            "return_post_id": self.return_post_id,
            "take_id": self.take_id,
            "conversation_id": self.conversation_id,
            "status": self.status,
            "summary": self.summary.to_dict(),
            "summary_sha256": self.summary_sha256,
            "settled_cost_usd": self.settled_cost_usd,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "replayed": self.replayed,
        }


@dataclass(frozen=True)
class SnapshotForkRecord:
    """Explicit snapshot fork recorded only when the host absorbs a take."""

    fork_id: str
    conversation_id: str
    take_id: str
    parent_snapshot_id: str
    new_snapshot_id: str
    snapshot_sha256: str
    created_at: str
    snapshot: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": SNAPSHOT_FORK_SCHEMA_VERSION,
            "fork_id": self.fork_id,
            "conversation_id": self.conversation_id,
            "take_id": self.take_id,
            "parent_snapshot_id": self.parent_snapshot_id,
            "new_snapshot_id": self.new_snapshot_id,
            "snapshot_sha256": self.snapshot_sha256,
            "created_at": self.created_at,
        }


TakeJobSubmitter = Callable[[ResearchProposal, float, dict[str, str]], TakeJobReceipt]


def initialize_takes_schema(store: ExpertConversationStore) -> None:
    """Idempotently create additive take tables alongside the v1 conversation DB."""
    statements = [stmt.strip() for stmt in _TAKES_DDL.split(";") if stmt.strip()]
    with store._transaction() as connection:
        for statement in statements:
            connection.execute(statement)


def _row_to_take(row: sqlite3.Row) -> ConversationTakeRecord:
    proposal = ResearchProposal.from_dict(json.loads(str(row["proposal_json"])))
    raw_edited = row["edited_proposal_json"]
    edited = ResearchProposal.from_dict(json.loads(str(raw_edited))) if raw_edited else None
    actual = float(row["actual_cost_usd"]) if row["actual_cost_usd"] is not None else None
    return ConversationTakeRecord(
        take_id=str(row["take_id"]),
        conversation_id=str(row["conversation_id"]),
        source_turn_id=str(row["source_turn_id"]),
        source_snapshot_id=str(row["source_snapshot_id"]),
        state=TakeState(str(row["state"])),
        proposal=proposal,
        edited_proposal=edited,
        job_id=str(row["job_id"]) if row["job_id"] else None,
        reservation_id=str(row["reservation_id"]) if row["reservation_id"] else None,
        effective_ceiling_usd=float(row["effective_ceiling_usd"]),
        actual_cost_usd=actual,
        stop_reason=str(row["stop_reason"] or ""),
        return_post_id=str(row["return_post_id"]) if row["return_post_id"] else None,
        absorbed_snapshot_id=str(row["absorbed_snapshot_id"]) if row["absorbed_snapshot_id"] else None,
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
    )


def _row_to_return_post(row: sqlite3.Row, *, replayed: bool = False) -> ReturnPostRecord:
    return ReturnPostRecord(
        return_post_id=str(row["return_post_id"]),
        take_id=str(row["take_id"]),
        conversation_id=str(row["conversation_id"]),
        status=str(row["status"]),
        summary=TakeReturnSummary.from_dict(json.loads(str(row["summary_json"]))),
        summary_sha256=str(row["summary_sha256"]),
        settled_cost_usd=float(row["settled_cost_usd"]),
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
        replayed=replayed,
    )


def _committed_parent_spend(connection: sqlite3.Connection, conversation_id: str, exclude_take_id: str) -> float:
    rows = connection.execute(
        """SELECT state, effective_ceiling_usd, actual_cost_usd
           FROM conversation_takes
           WHERE conversation_id = ? AND take_id != ?""",
        (conversation_id, exclude_take_id),
    ).fetchall()
    total = 0.0
    for row in rows:
        state = str(row["state"])
        if state in _ACTIVE_BUDGET_STATES:
            total += float(row["effective_ceiling_usd"])
        elif state in _SETTLED_BUDGET_STATES:
            actual = row["actual_cost_usd"]
            total += float(actual) if actual is not None else float(row["effective_ceiling_usd"])
    return total


class ConversationTakeManager:
    """Protocol-neutral durable manager for conversation research takes."""

    def __init__(self, store: ExpertConversationStore) -> None:
        self.store = store
        initialize_takes_schema(store)

    def _owned_take(self, connection: sqlite3.Connection, owner_id: str, take_id: str) -> sqlite3.Row:
        row = connection.execute(
            "SELECT * FROM conversation_takes WHERE take_id = ? AND owner_hash = ?",
            (take_id, owner_binding_sha256(owner_id)),
        ).fetchone()
        if row is None:
            raise ConversationError(ErrorCode.NOT_FOUND, "Conversation take not found.")
        return cast(sqlite3.Row, row)

    def propose_take(
        self,
        *,
        owner_id: str,
        conversation_id: str,
        source_turn_id: str,
        proposal: ResearchProposal,
    ) -> ConversationTakeRecord:
        """Record a proposed take without creating any job, reservation, or provider call."""
        owner_hash = owner_binding_sha256(owner_id)
        now = self.store._now().isoformat()
        take_id = self.store._new_id("take")
        with self.store._transaction() as connection:
            conv = self.store._owned_row(connection, conversation_id, owner_hash)
            turn = connection.execute(
                "SELECT turn_id FROM conversation_turns WHERE turn_id = ? AND conversation_id = ?",
                (source_turn_id, conversation_id),
            ).fetchone()
            if turn is None:
                raise ConversationError(ErrorCode.NOT_FOUND, "Source conversation turn not found.")
            connection.execute(
                """INSERT INTO conversation_takes
                   (take_id, conversation_id, owner_hash, source_turn_id, source_snapshot_id,
                    state, proposal_json, edited_proposal_json, job_id, reservation_id,
                    effective_ceiling_usd, actual_cost_usd, stop_reason, return_post_id,
                    absorbed_snapshot_id, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, NULL, NULL, NULL, 0.0, NULL, '', NULL, NULL, ?, ?)""",
                (
                    take_id,
                    conversation_id,
                    owner_hash,
                    source_turn_id,
                    str(conv["snapshot_id"]),
                    TakeState.PROPOSED.value,
                    canonical_json(proposal.to_dict()),
                    now,
                    now,
                ),
            )
            row = self._owned_take(connection, owner_id, take_id)
            return _row_to_take(row)

    def decline_take(self, *, owner_id: str, take_id: str, reason: str = "host_declined") -> ConversationTakeRecord:
        """Decline a proposed take without creating any job or reservation."""
        now = self.store._now().isoformat()
        with self.store._transaction() as connection:
            row = self._owned_take(connection, owner_id, take_id)
            if str(row["state"]) != TakeState.PROPOSED.value:
                raise ConversationError(ErrorCode.INVALID_STATE, "Only proposed takes may be declined.")
            connection.execute(
                "UPDATE conversation_takes SET state = ?, stop_reason = ?, updated_at = ? WHERE take_id = ?",
                (TakeState.DECLINED.value, reason.strip() or "host_declined", now, take_id),
            )
            return _row_to_take(self._owned_take(connection, owner_id, take_id))

    def admit_take(
        self,
        *,
        owner_id: str,
        take_id: str,
        parent_budget_usd: float,
        job_submitter: TakeJobSubmitter,
        edited_proposal: ResearchProposal | None = None,
    ) -> ConversationTakeRecord:
        """Admit a proposed take (or host-edited replacement) bounded by parent budget."""
        parent_budget = _finite_non_negative(parent_budget_usd, "parent_budget_usd")
        with self.store._reader() as connection:
            row = self._owned_take(connection, owner_id, take_id)
            if str(row["state"]) != TakeState.PROPOSED.value:
                raise ConversationError(ErrorCode.INVALID_STATE, "Only proposed takes may be admitted.")
            existing = _row_to_take(row)
            active = edited_proposal or existing.proposal
            committed = _committed_parent_spend(connection, existing.conversation_id, take_id)
            remaining_parent = max(0.0, parent_budget - committed)
            effective_ceiling = min(active.cost_ceiling_usd, remaining_parent)
            if active.cost_ceiling_usd > 0.0 and effective_ceiling <= 0.0:
                raise ConversationError(
                    ErrorCode.CAPACITY_EXHAUSTED,
                    "Session parent budget has no remaining capacity for this take.",
                    conversation_id=existing.conversation_id,
                )
            lineage = {
                "conversation_id": existing.conversation_id,
                "source_turn_id": existing.source_turn_id,
                "source_snapshot_id": existing.source_snapshot_id,
                "take_id": existing.take_id,
            }

        receipt = job_submitter(active, effective_ceiling, lineage)
        if receipt.reserved_ceiling_usd > effective_ceiling + 1e-9:
            raise ConversationError(
                ErrorCode.CAPACITY_EXHAUSTED,
                "Submitted take reservation exceeds the bounded ceiling.",
                conversation_id=existing.conversation_id,
            )

        now = self.store._now().isoformat()
        with self.store._transaction() as connection:
            row = self._owned_take(connection, owner_id, take_id)
            if str(row["state"]) != TakeState.PROPOSED.value:
                raise ConversationError(ErrorCode.INVALID_STATE, "Take state changed before admission commit.")
            connection.execute(
                """UPDATE conversation_takes
                   SET state = ?, edited_proposal_json = ?, job_id = ?, reservation_id = ?,
                       effective_ceiling_usd = ?, updated_at = ?
                   WHERE take_id = ?""",
                (
                    receipt.initial_state.value,
                    canonical_json(edited_proposal.to_dict()) if edited_proposal is not None else None,
                    receipt.job_id,
                    receipt.reservation_id,
                    receipt.reserved_ceiling_usd,
                    now,
                    take_id,
                ),
            )
            return _row_to_take(self._owned_take(connection, owner_id, take_id))

    def mark_running(self, *, owner_id: str, take_id: str) -> ConversationTakeRecord:
        """Transition an admitted take into running state."""
        now = self.store._now().isoformat()
        with self.store._transaction() as connection:
            row = self._owned_take(connection, owner_id, take_id)
            if str(row["state"]) not in {TakeState.ADMITTED.value, TakeState.RUNNING.value}:
                raise ConversationError(ErrorCode.INVALID_STATE, "Only admitted takes may enter running state.")
            connection.execute(
                "UPDATE conversation_takes SET state = ?, updated_at = ? WHERE take_id = ?",
                (TakeState.RUNNING.value, now, take_id),
            )
            return _row_to_take(self._owned_take(connection, owner_id, take_id))

    def record_budget_exhausted(
        self,
        *,
        owner_id: str,
        take_id: str,
        actual_cost_usd: float,
        reason: str = "take_budget_exhausted",
    ) -> ConversationTakeRecord:
        """Stop an admitted/running take on budget exhaustion without stopping the conversation."""
        actual = _finite_non_negative(actual_cost_usd, "actual_cost_usd")
        now = self.store._now().isoformat()
        with self.store._transaction() as connection:
            row = self._owned_take(connection, owner_id, take_id)
            if str(row["state"]) not in _ACTIVE_BUDGET_STATES:
                raise ConversationError(ErrorCode.INVALID_STATE, "Only active takes may exhaust budget.")
            connection.execute(
                """UPDATE conversation_takes
                   SET state = ?, actual_cost_usd = ?, stop_reason = ?, updated_at = ?
                   WHERE take_id = ?""",
                (TakeState.BUDGET_EXHAUSTED.value, actual, reason.strip() or "take_budget_exhausted", now, take_id),
            )
            return _row_to_take(self._owned_take(connection, owner_id, take_id))

    def settle_and_post_return(
        self,
        *,
        owner_id: str,
        take_id: str,
        summary: TakeReturnSummary,
        settled_cost_usd: float,
    ) -> ReturnPostRecord:
        """Idempotently settle a take and post a ``ready_for_review`` summary to its thread."""
        settled = _finite_non_negative(settled_cost_usd, "settled_cost_usd")
        if abs(summary.actual_cost_usd - settled) > 1e-9:
            raise invalid_request(
                "Return summary actual_cost_usd must match settled_cost_usd.",
                field_name="actual_cost_usd",
            )
        summary_dict = summary.to_dict()
        summary_sha = sha256_json(summary_dict)
        now = self.store._now().isoformat()
        owner_hash = owner_binding_sha256(owner_id)
        with self.store._transaction() as connection:
            row = self._owned_take(connection, owner_id, take_id)
            existing_post = connection.execute(
                "SELECT * FROM conversation_return_posts WHERE take_id = ?",
                (take_id,),
            ).fetchone()
            if existing_post is not None:
                if (
                    str(existing_post["summary_sha256"]) != summary_sha
                    or abs(float(existing_post["settled_cost_usd"]) - settled) > 1e-9
                ):
                    raise ConversationError(
                        ErrorCode.IDEMPOTENCY_CONFLICT,
                        "Return post for this take already exists with different settlement data.",
                    )
                return _row_to_return_post(existing_post, replayed=True)

            if str(row["state"]) not in _ACTIVE_BUDGET_STATES:
                raise ConversationError(ErrorCode.INVALID_STATE, "Only admitted or running takes may settle.")
            ceiling = float(row["effective_ceiling_usd"])
            if abs(summary.cost_ceiling_usd - ceiling) > 1e-9:
                raise invalid_request(
                    "Return summary cost_ceiling_usd must match the admitted take ceiling.",
                    field_name="cost_ceiling_usd",
                )
            return_post_id = self.store._new_id("retpost")
            connection.execute(
                """INSERT INTO conversation_return_posts
                   (return_post_id, take_id, conversation_id, owner_hash, status,
                    summary_json, summary_sha256, settled_cost_usd, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    return_post_id,
                    take_id,
                    str(row["conversation_id"]),
                    owner_hash,
                    TakeState.READY_FOR_REVIEW.value,
                    canonical_json(summary_dict),
                    summary_sha,
                    settled,
                    now,
                    now,
                ),
            )
            connection.execute(
                """UPDATE conversation_takes
                   SET state = ?, actual_cost_usd = ?, return_post_id = ?, updated_at = ?
                   WHERE take_id = ?""",
                (TakeState.READY_FOR_REVIEW.value, settled, return_post_id, now, take_id),
            )
            created = connection.execute(
                "SELECT * FROM conversation_return_posts WHERE return_post_id = ?",
                (return_post_id,),
            ).fetchone()
            return _row_to_return_post(created, replayed=False)

    def absorb_take(
        self,
        *,
        owner_id: str,
        take_id: str,
        new_expert_snapshots: Sequence[ExpertSnapshotInput],
        absorb_fn: Callable[[ConversationTakeRecord], None] | None = None,
    ) -> SnapshotForkRecord:
        """Explicitly absorb a settled take and record an immutable snapshot fork."""
        if not new_expert_snapshots:
            raise invalid_request("new_expert_snapshots must contain at least one expert snapshot.")
        with self.store._reader() as connection:
            take = _row_to_take(self._owned_take(connection, owner_id, take_id))
            if take.state is not TakeState.READY_FOR_REVIEW:
                raise ConversationError(
                    ErrorCode.INVALID_STATE,
                    "Only ready_for_review takes may be absorbed.",
                )
        if absorb_fn is not None:
            absorb_fn(take)

        now_dt = self.store._now()
        now = now_dt.isoformat()
        fork_id = self.store._new_id("fork")
        new_snapshot_id = self.store._new_id("snap")
        snapshot_payload = build_frozen_snapshot(
            conversation_id=take.conversation_id,
            snapshot_id=new_snapshot_id,
            expert_snapshots=new_expert_snapshots,
            created_at=now_dt,
        )
        owner_hash = owner_binding_sha256(owner_id)
        with self.store._transaction() as connection:
            row = self._owned_take(connection, owner_id, take_id)
            if str(row["state"]) != TakeState.READY_FOR_REVIEW.value:
                raise ConversationError(ErrorCode.INVALID_STATE, "Take is no longer ready_for_review.")
            parent_snapshot_id = str(row["source_snapshot_id"])
            connection.execute(
                """INSERT INTO conversation_snapshot_forks
                   (fork_id, conversation_id, take_id, owner_hash, parent_snapshot_id,
                    new_snapshot_id, snapshot_json, snapshot_sha256, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    fork_id,
                    take.conversation_id,
                    take_id,
                    owner_hash,
                    parent_snapshot_id,
                    new_snapshot_id,
                    canonical_json(snapshot_payload),
                    str(snapshot_payload["snapshot_sha256"]),
                    now,
                ),
            )
            connection.execute(
                """UPDATE conversation_takes
                   SET state = ?, absorbed_snapshot_id = ?, updated_at = ?
                   WHERE take_id = ?""",
                (TakeState.ABSORBED.value, new_snapshot_id, now, take_id),
            )
            connection.execute(
                "UPDATE conversation_return_posts SET status = ?, updated_at = ? WHERE take_id = ?",
                (TakeState.ABSORBED.value, now, take_id),
            )
        return SnapshotForkRecord(
            fork_id=fork_id,
            conversation_id=take.conversation_id,
            take_id=take_id,
            parent_snapshot_id=parent_snapshot_id,
            new_snapshot_id=new_snapshot_id,
            snapshot_sha256=str(snapshot_payload["snapshot_sha256"]),
            created_at=now,
            snapshot=snapshot_payload,
        )

    def get_take(self, *, owner_id: str, take_id: str) -> ConversationTakeRecord:
        with self.store._reader() as connection:
            return _row_to_take(self._owned_take(connection, owner_id, take_id))

    def list_takes(self, *, owner_id: str, conversation_id: str) -> list[ConversationTakeRecord]:
        owner_hash = owner_binding_sha256(owner_id)
        with self.store._reader() as connection:
            self.store._owned_row(connection, conversation_id, owner_hash)
            rows = connection.execute(
                """SELECT * FROM conversation_takes
                   WHERE conversation_id = ? AND owner_hash = ?
                   ORDER BY created_at ASC, take_id ASC""",
                (conversation_id, owner_hash),
            ).fetchall()
            return [_row_to_take(row) for row in rows]

    def list_return_posts(self, *, owner_id: str, conversation_id: str) -> list[ReturnPostRecord]:
        owner_hash = owner_binding_sha256(owner_id)
        with self.store._reader() as connection:
            self.store._owned_row(connection, conversation_id, owner_hash)
            rows = connection.execute(
                """SELECT * FROM conversation_return_posts
                   WHERE conversation_id = ? AND owner_hash = ?
                   ORDER BY created_at ASC, return_post_id ASC""",
                (conversation_id, owner_hash),
            ).fetchall()
            return [_row_to_return_post(row) for row in rows]

    def list_snapshot_forks(self, *, owner_id: str, conversation_id: str) -> list[SnapshotForkRecord]:
        owner_hash = owner_binding_sha256(owner_id)
        with self.store._reader() as connection:
            self.store._owned_row(connection, conversation_id, owner_hash)
            rows = connection.execute(
                """SELECT * FROM conversation_snapshot_forks
                   WHERE conversation_id = ? AND owner_hash = ?
                   ORDER BY created_at ASC, fork_id ASC""",
                (conversation_id, owner_hash),
            ).fetchall()
            return [
                SnapshotForkRecord(
                    fork_id=str(row["fork_id"]),
                    conversation_id=str(row["conversation_id"]),
                    take_id=str(row["take_id"]),
                    parent_snapshot_id=str(row["parent_snapshot_id"]),
                    new_snapshot_id=str(row["new_snapshot_id"]),
                    snapshot_sha256=str(row["snapshot_sha256"]),
                    created_at=str(row["created_at"]),
                    snapshot=json.loads(str(row["snapshot_json"])),
                )
                for row in rows
            ]


__all__ = [
    "ALLOWED_TAKE_ROUTES",
    "MAX_PLAN_STEPS",
    "MAX_RETURN_POINTS",
    "MIN_PLAN_STEPS",
    "RETURN_POST_SCHEMA_VERSION",
    "SNAPSHOT_FORK_SCHEMA_VERSION",
    "TAKE_SCHEMA_VERSION",
    "ConversationTakeManager",
    "ConversationTakeRecord",
    "ResearchProposal",
    "ReturnPostRecord",
    "SnapshotForkRecord",
    "TakeJobReceipt",
    "TakeJobSubmitter",
    "TakeReturnSummary",
    "TakeState",
    "initialize_takes_schema",
]
