"""Pi-style durable conversation branching with immutable parent lineage ($0).

Forks an owned conversation at any completed turn ordinal (defaulting to the
latest completed turn) into a new independent conversation handle:
- Copies the frozen snapshot, roster, backend, bounds, and completed turn
  prefix up to ``at_turn_ordinal`` without mutating the parent conversation.
- Inherits the parent's consumed turn/token/call/cost usage up to the fork
  point so branching can never reset or widen ``ConversationBounds``.
- Preserves append-only event/projection consistency (passes
  ``verify_projection``) and records immutable lineage in
  ``conversation_branches``.
- Makes zero model calls and incurs $0.00 spend.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from deepr.experts.conversation.models import (
    ConversationError,
    ConversationState,
    ErrorCode,
    TurnState,
    invalid_request,
    owner_binding_sha256,
    sha256_json,
)
from deepr.experts.conversation.store import ExpertConversationStore

BRANCH_SCHEMA_VERSION = "deepr-conversation-branch-v1"
BRANCH_KIND = "deepr.expert.conversation_branch"

_COMPLETED_FORK_STATES = frozenset({TurnState.COMPLETED.value, TurnState.INPUT_REQUIRED.value})

_BRANCHES_DDL_STATEMENTS: tuple[str, ...] = (
    """CREATE TABLE IF NOT EXISTS conversation_branches (
        branch_id TEXT PRIMARY KEY,
        child_conversation_id TEXT NOT NULL UNIQUE,
        parent_conversation_id TEXT NOT NULL,
        owner_hash TEXT NOT NULL,
        forked_at_turn_ordinal INTEGER NOT NULL CHECK (forked_at_turn_ordinal >= 0),
        parent_snapshot_id TEXT NOT NULL,
        idempotency_key_sha256 TEXT,
        reason TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        FOREIGN KEY (child_conversation_id) REFERENCES conversations(conversation_id) ON DELETE RESTRICT,
        FOREIGN KEY (parent_conversation_id) REFERENCES conversations(conversation_id) ON DELETE RESTRICT
    )""",
    """CREATE INDEX IF NOT EXISTS idx_conversation_branches_parent
       ON conversation_branches(parent_conversation_id, created_at)""",
    """CREATE UNIQUE INDEX IF NOT EXISTS idx_conversation_branches_idem
       ON conversation_branches(owner_hash, parent_conversation_id, idempotency_key_sha256)
       WHERE idempotency_key_sha256 IS NOT NULL""",
)


@dataclass(frozen=True)
class ConversationBranchRecord:
    """Immutable parent-to-child fork lineage record."""

    branch_id: str
    child_conversation_id: str
    parent_conversation_id: str
    forked_at_turn_ordinal: int
    parent_snapshot_id: str
    reason: str
    created_at: str
    replayed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": BRANCH_SCHEMA_VERSION,
            "kind": BRANCH_KIND,
            "branch_id": self.branch_id,
            "child_conversation_id": self.child_conversation_id,
            "parent_conversation_id": self.parent_conversation_id,
            "forked_at_turn_ordinal": self.forked_at_turn_ordinal,
            "parent_snapshot_id": self.parent_snapshot_id,
            "reason": self.reason,
            "created_at": self.created_at,
            "replayed": self.replayed,
            "cost_usd": 0.0,
            "writes_canonical_state": False,
        }


def _row_to_branch(row: sqlite3.Row, *, replayed: bool = False) -> ConversationBranchRecord:
    return ConversationBranchRecord(
        branch_id=str(row["branch_id"]),
        child_conversation_id=str(row["child_conversation_id"]),
        parent_conversation_id=str(row["parent_conversation_id"]),
        forked_at_turn_ordinal=int(row["forked_at_turn_ordinal"]),
        parent_snapshot_id=str(row["parent_snapshot_id"]),
        reason=str(row["reason"] or ""),
        created_at=str(row["created_at"]),
        replayed=replayed,
    )


def _select_parent_turns(
    connection: sqlite3.Connection,
    parent_conversation_id: str,
    at_turn_ordinal: int | None,
) -> tuple[list[sqlite3.Row], int]:
    all_completed = connection.execute(
        """SELECT * FROM conversation_turns
           WHERE conversation_id = ? AND state IN ('completed', 'input_required')
           ORDER BY ordinal""",
        (parent_conversation_id,),
    ).fetchall()
    if at_turn_ordinal is None:
        if not all_completed:
            return [], 0
        return list(all_completed), int(all_completed[-1]["ordinal"])
    if not isinstance(at_turn_ordinal, int) or isinstance(at_turn_ordinal, bool) or at_turn_ordinal < 0:
        raise invalid_request("at_turn_ordinal must be a non-negative integer.")
    if at_turn_ordinal == 0:
        return [], 0
    selected = [row for row in all_completed if int(row["ordinal"]) <= at_turn_ordinal]
    if not selected or int(selected[-1]["ordinal"]) != at_turn_ordinal:
        raise invalid_request(f"Completed turn ordinal {at_turn_ordinal} not found in parent conversation.")
    return selected, at_turn_ordinal


def _accumulate_turn_usage(store: ExpertConversationStore, turns: list[sqlite3.Row]) -> dict[str, int | float]:
    usage: dict[str, int | float] = {
        "turns_started": len(turns),
        "turns_completed": sum(str(t["state"]) in _COMPLETED_FORK_STATES for t in turns),
        "model_calls": 0,
        "input_tokens": 0,
        "output_tokens": 0,
        "elapsed_ms": 0,
        "cost_usd": 0.0,
    }
    for turn in turns:
        turn_usage = store._loads(str(turn["capacity_json"]))["turn"]
        for key in ("model_calls", "input_tokens", "output_tokens", "elapsed_ms", "cost_usd"):
            usage[key] = usage[key] + turn_usage[key]
    return usage


def _copy_turns_to_child(
    store: ExpertConversationStore,
    connection: sqlite3.Connection,
    *,
    child_id: str,
    turns: list[sqlite3.Row],
    now: datetime,
) -> tuple[str | None, str | None]:
    latest_turn_id: str | None = None
    pending_input_id: str | None = None
    for idx, turn in enumerate(turns, start=1):
        new_turn_id = store._new_id("turn")
        req_val = store._content_value(connection, str(turn["request_content_id"]))
        if req_val is None:
            raise ConversationError(ErrorCode.CONTENT_DELETED, "Parent turn content has been deleted.")
        req_cid, req_sha = store._insert_content(
            connection,
            conversation_id=child_id,
            turn_id=new_turn_id,
            kind="turn_request",
            value=req_val,
            now=now,
        )
        art_cid: str | None = None
        art_sha: str | None = None
        if turn["artifact_content_id"] is not None:
            art_val = store._content_value(connection, str(turn["artifact_content_id"]))
            if art_val is not None:
                art_cid, art_sha = store._insert_content(
                    connection,
                    conversation_id=child_id,
                    turn_id=new_turn_id,
                    kind="turn_artifact",
                    value=art_val,
                    now=now,
                )
        connection.execute(
            """INSERT INTO conversation_turns
               (turn_id, conversation_id, ordinal, state, request_content_id, request_sha256,
                input_request_id, next_input_request_id, context_json, artifact_content_id,
                artifact_sha256, stop_reason, retryable, capacity_json, trace_json,
                attempt_count, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                new_turn_id,
                child_id,
                idx,
                str(turn["state"]),
                req_cid,
                req_sha,
                turn["input_request_id"],
                turn["next_input_request_id"],
                str(turn["context_json"]),
                art_cid,
                art_sha,
                str(turn["stop_reason"]),
                int(turn["retryable"]),
                str(turn["capacity_json"]),
                str(turn["trace_json"]),
                int(turn["attempt_count"]),
                now.isoformat(),
                now.isoformat(),
            ),
        )
        latest_turn_id = new_turn_id
        pending_input_id = (
            str(turn["next_input_request_id"])
            if str(turn["state"]) == TurnState.INPUT_REQUIRED.value and turn["next_input_request_id"] is not None
            else None
        )
    return latest_turn_id, pending_input_id


class ConversationBranchManager:
    """Durable Pi-style branching over ``ExpertConversationStore`` ($0)."""

    def __init__(self, store: ExpertConversationStore) -> None:
        self.store = store
        with self.store._transaction() as connection:
            for stmt in _BRANCHES_DDL_STATEMENTS:
                connection.execute(stmt)

    def fork_conversation(
        self,
        *,
        owner_id: str,
        parent_conversation_id: str,
        at_turn_ordinal: int | None = None,
        decision_brief: str | None = None,
        reason: str = "",
        idempotency_key: str | None = None,
    ) -> ConversationBranchRecord:
        """Atomically fork an owned conversation at a completed turn prefix ($0)."""
        owner_hash = owner_binding_sha256(owner_id)
        idem_hash = sha256_json({"k": idempotency_key.strip()}) if idempotency_key and idempotency_key.strip() else None
        clean_reason = str(reason or "").strip()[:512]
        now = self.store._now()

        with self.store._transaction() as connection:
            parent = self.store._owned_row(connection, parent_conversation_id, owner_hash)
            if idem_hash is not None:
                existing = connection.execute(
                    """SELECT * FROM conversation_branches
                       WHERE owner_hash = ? AND parent_conversation_id = ? AND idempotency_key_sha256 = ?""",
                    (owner_hash, parent_conversation_id, idem_hash),
                ).fetchone()
                if existing is not None:
                    return _row_to_branch(existing, replayed=True)

            self.store._check_expired(parent, now)
            if parent["content_deleted_at"] is not None:
                raise ConversationError(ErrorCode.CONTENT_DELETED, "Parent conversation content has been deleted.")

            snap_row = connection.execute(
                "SELECT * FROM conversation_snapshots WHERE conversation_id = ?",
                (parent_conversation_id,),
            ).fetchone()
            if snap_row is None:
                raise ConversationError(ErrorCode.STORAGE_FAILED, "Parent conversation snapshot is missing.")
            snap_payload = self.store._content_value(connection, str(snap_row["content_id"]))
            if snap_payload is None:
                raise ConversationError(ErrorCode.CONTENT_DELETED, "Parent conversation snapshot content is deleted.")

            selected_turns, fork_ordinal = _select_parent_turns(connection, parent_conversation_id, at_turn_ordinal)
            usage = _accumulate_turn_usage(self.store, selected_turns)

            child_id = self.store._new_id("conv")
            child_snap_id = self.store._new_id("snap")
            branch_id = self.store._new_id("branch")
            retention_days = int(parent["retention_days"])
            expires_at = now + timedelta(days=retention_days)

            connection.execute(
                """INSERT INTO conversations
                   (conversation_id, owner_hash, state, version, mode, expert_names_json,
                    snapshot_id, decision_brief_content_id, backend_json, bounds_json,
                    turns_started, turns_completed, model_calls, input_tokens,
                    output_tokens, elapsed_ms, cost_usd, retention_days, expires_at,
                    content_deleted_at, current_turn_id, latest_turn_id,
                    pending_input_request_id, created_at, updated_at)
                   VALUES (?, ?, ?, 1, ?, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL, NULL, NULL, ?, ?)""",
                (
                    child_id,
                    owner_hash,
                    ConversationState.OPEN.value,
                    str(parent["mode"]),
                    str(parent["expert_names_json"]),
                    child_snap_id,
                    str(parent["backend_json"]),
                    str(parent["bounds_json"]),
                    int(usage["turns_started"]),
                    int(usage["turns_completed"]),
                    int(usage["model_calls"]),
                    int(usage["input_tokens"]),
                    int(usage["output_tokens"]),
                    int(usage["elapsed_ms"]),
                    float(usage["cost_usd"]),
                    retention_days,
                    expires_at.isoformat(),
                    now.isoformat(),
                    now.isoformat(),
                ),
            )

            brief_value = (
                decision_brief.strip()
                if isinstance(decision_brief, str) and decision_brief.strip()
                else self.store._decision_brief(connection, parent)
            )
            if brief_value is not None:
                brief_cid, _ = self.store._insert_content(
                    connection,
                    conversation_id=child_id,
                    turn_id=None,
                    kind="decision_brief",
                    value=brief_value,
                    now=now,
                )
                connection.execute(
                    "UPDATE conversations SET decision_brief_content_id = ? WHERE conversation_id = ?",
                    (brief_cid, child_id),
                )

            child_snapshot = dict(snap_payload)
            child_snapshot["conversation_id"] = child_id
            child_snapshot["snapshot_id"] = child_snap_id
            child_snap_cid, _ = self.store._insert_content(
                connection,
                conversation_id=child_id,
                turn_id=None,
                kind="context_snapshot",
                value=child_snapshot,
                now=now,
            )
            connection.execute(
                """INSERT INTO conversation_snapshots
                   (snapshot_id, conversation_id, content_id, context_builder_version,
                    roster_hash, snapshot_sha256, total_bytes, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    child_snap_id,
                    child_id,
                    child_snap_cid,
                    str(snap_row["context_builder_version"]),
                    str(snap_row["roster_hash"]),
                    str(snap_row["snapshot_sha256"]),
                    int(snap_row["total_bytes"]),
                    now.isoformat(),
                ),
            )

            latest_turn_id, pending_input_id = _copy_turns_to_child(
                self.store, connection, child_id=child_id, turns=selected_turns, now=now
            )
            child_state = (
                ConversationState.INPUT_REQUIRED.value if pending_input_id is not None else ConversationState.OPEN.value
            )
            connection.execute(
                """UPDATE conversations
                   SET state = ?, latest_turn_id = ?, pending_input_request_id = ?
                   WHERE conversation_id = ?""",
                (child_state, latest_turn_id, pending_input_id, child_id),
            )

            event_id = self.store._new_id("evt")
            connection.execute(
                """INSERT INTO conversation_events
                   (event_id, conversation_id, sequence, projection_version, event_type,
                    turn_id, attempt_id, previous_state, current_state, reason_code,
                    request_sha256, artifact_sha256, owner_binding_sha256, content_retained, created_at)
                   VALUES (?, ?, 1, 1, 'conversation_forked', ?, NULL, NULL, ?, ?, NULL, NULL, ?, 1, ?)""",
                (
                    event_id,
                    child_id,
                    latest_turn_id,
                    child_state,
                    f"forked_from:{parent_conversation_id}:turn:{fork_ordinal}",
                    owner_hash,
                    now.isoformat(),
                ),
            )
            connection.execute(
                """INSERT INTO conversation_branches
                   (branch_id, child_conversation_id, parent_conversation_id, owner_hash,
                    forked_at_turn_ordinal, parent_snapshot_id, idempotency_key_sha256, reason, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    branch_id,
                    child_id,
                    parent_conversation_id,
                    owner_hash,
                    fork_ordinal,
                    str(parent["snapshot_id"]),
                    idem_hash,
                    clean_reason,
                    now.isoformat(),
                ),
            )

        return ConversationBranchRecord(
            branch_id=branch_id,
            child_conversation_id=child_id,
            parent_conversation_id=parent_conversation_id,
            forked_at_turn_ordinal=fork_ordinal,
            parent_snapshot_id=str(parent["snapshot_id"]),
            reason=clean_reason,
            created_at=now.isoformat(),
            replayed=False,
        )

    def list_branches(self, *, owner_id: str, conversation_id: str) -> dict[str, Any]:
        """Return immutable parent lineage and child forks for an owned conversation."""
        owner_hash = owner_binding_sha256(owner_id)
        with self.store._reader() as connection:
            self.store._owned_row(connection, conversation_id, owner_hash)
            parent_row = connection.execute(
                """SELECT * FROM conversation_branches
                   WHERE owner_hash = ? AND child_conversation_id = ?""",
                (owner_hash, conversation_id),
            ).fetchone()
            child_rows = connection.execute(
                """SELECT * FROM conversation_branches
                   WHERE owner_hash = ? AND parent_conversation_id = ?
                   ORDER BY created_at""",
                (owner_hash, conversation_id),
            ).fetchall()
        return {
            "conversation_id": conversation_id,
            "parent_branch": _row_to_branch(parent_row).to_dict() if parent_row is not None else None,
            "child_branches": [_row_to_branch(row).to_dict() for row in child_rows],
            "cost_usd": 0.0,
            "writes_canonical_state": False,
        }


__all__ = [
    "BRANCH_KIND",
    "BRANCH_SCHEMA_VERSION",
    "ConversationBranchManager",
    "ConversationBranchRecord",
]
