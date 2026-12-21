"""Durable steering and follow-up message queue for expert conversations ($0)."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from deepr.experts.conversation.models import (
    ConversationError,
    ConversationNotFound,
    ConversationState,
    ErrorCode,
    IdempotencyConflict,
    idempotency_key_sha256,
    owner_binding_sha256,
    sha256_json,
    sha256_text,
    validate_message,
)
from deepr.experts.conversation.store import ExpertConversationStore

QUEUE_SCHEMA_VERSION = "deepr-expert-conversation-queue-v1"
QUEUE_KIND = "deepr.expert.conversation_queue"

MAX_PENDING_QUEUE_ITEMS = 10
MAX_QUEUED_MESSAGE_CHARS = 4_000

_QUEUE_DDL_STATEMENTS: tuple[str, ...] = (
    """CREATE TABLE IF NOT EXISTS conversation_queue (
        item_id TEXT PRIMARY KEY,
        conversation_id TEXT NOT NULL,
        owner_hash TEXT NOT NULL,
        sequence INTEGER NOT NULL CHECK (sequence >= 1),
        kind TEXT NOT NULL CHECK (kind IN ('steer', 'follow_up')),
        message TEXT NOT NULL,
        message_sha256 TEXT NOT NULL,
        state TEXT NOT NULL CHECK (state IN ('pending', 'dispatching', 'completed', 'cancelled')),
        idempotency_key_sha256 TEXT NOT NULL,
        request_sha256 TEXT NOT NULL,
        dispatched_turn_id TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        UNIQUE (conversation_id, sequence),
        UNIQUE (owner_hash, conversation_id, idempotency_key_sha256),
        FOREIGN KEY (conversation_id) REFERENCES conversations(conversation_id) ON DELETE RESTRICT
    )""",
    """CREATE INDEX IF NOT EXISTS idx_conversation_queue_dispatch
       ON conversation_queue(conversation_id, state, kind, sequence)""",
)

_TERMINAL_CONVERSATION_STATES = frozenset(
    {
        ConversationState.CLOSED.value,
        ConversationState.EXPIRED.value,
        ConversationState.CANCELLED.value,
        ConversationState.FAILED.value,
    }
)


class QueueMessageKind(StrEnum):
    """Priority class for queued conversation messages."""

    STEER = "steer"
    FOLLOW_UP = "follow_up"


class QueueItemState(StrEnum):
    """Lifecycle states of one queued conversation message."""

    PENDING = "pending"
    DISPATCHING = "dispatching"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class QueuedConversationMessage:
    """One durable queued steering or follow-up message."""

    item_id: str
    conversation_id: str
    sequence: int
    kind: QueueMessageKind
    message: str
    message_sha256: str
    state: QueueItemState
    dispatched_turn_id: str | None
    created_at: str
    updated_at: str
    replayed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "item_id": self.item_id,
            "conversation_id": self.conversation_id,
            "sequence": self.sequence,
            "kind": self.kind.value,
            "message": self.message,
            "message_sha256": self.message_sha256,
            "state": self.state.value,
            "dispatched_turn_id": self.dispatched_turn_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "replayed": self.replayed,
        }


def _coerce_kind(kind: str | QueueMessageKind) -> QueueMessageKind:
    if isinstance(kind, QueueMessageKind):
        return kind
    try:
        return QueueMessageKind(str(kind))
    except ValueError as exc:
        raise ConversationError(
            ErrorCode.INVALID_REQUEST,
            "kind must be steer or follow_up.",
            field_name="kind",
        ) from exc


def _validate_queued_message(message: str) -> str:
    validate_message(message, field_name="message")
    cleaned = message.strip()
    if len(cleaned) > MAX_QUEUED_MESSAGE_CHARS:
        raise ConversationError(
            ErrorCode.INVALID_REQUEST,
            f"Queued message exceeds {MAX_QUEUED_MESSAGE_CHARS} characters.",
            field_name="message",
        )
    return cleaned


def _row_to_item(row: sqlite3.Row, *, replayed: bool = False) -> QueuedConversationMessage:
    return QueuedConversationMessage(
        item_id=str(row["item_id"]),
        conversation_id=str(row["conversation_id"]),
        sequence=int(row["sequence"]),
        kind=QueueMessageKind(str(row["kind"])),
        message=str(row["message"]),
        message_sha256=str(row["message_sha256"]),
        state=QueueItemState(str(row["state"])),
        dispatched_turn_id=str(row["dispatched_turn_id"]) if row["dispatched_turn_id"] else None,
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
        replayed=replayed,
    )


def _require_queueable_conversation(store: ExpertConversationStore, row: sqlite3.Row) -> None:
    store._check_expired(row, store._now())
    if row["content_deleted_at"] is not None:
        raise ConversationError(
            ErrorCode.CONTENT_DELETED,
            "Conversation content has been deleted.",
            conversation_id=str(row["conversation_id"]),
        )
    state = str(row["state"])
    if state in _TERMINAL_CONVERSATION_STATES:
        raise ConversationError(
            ErrorCode.INVALID_STATE,
            f"Cannot queue messages for conversation in state {state}.",
            conversation_id=str(row["conversation_id"]),
            current_version=int(row["version"]),
            state=ConversationState(state),
        )


class ConversationSteeringQueue:
    """Durable SQLite FIFO/priority queue for steer and follow_up messages ($0)."""

    def __init__(self, store: ExpertConversationStore) -> None:
        self.store = store
        with self.store._transaction() as connection:
            for statement in _QUEUE_DDL_STATEMENTS:
                connection.execute(statement)

    def enqueue(
        self,
        *,
        owner_id: str,
        conversation_id: str,
        message: str,
        kind: str | QueueMessageKind = QueueMessageKind.FOLLOW_UP,
        idempotency_key: str,
    ) -> QueuedConversationMessage:
        """Persist a steering or follow-up message with idempotency and depth limits ($0)."""
        resolved_kind = _coerce_kind(kind)
        cleaned_message = _validate_queued_message(message)
        idem_hash = idempotency_key_sha256(idempotency_key)
        owner_hash = owner_binding_sha256(owner_id)
        request_hash = sha256_json({"kind": resolved_kind.value, "message": cleaned_message})
        message_hash = sha256_text(cleaned_message)

        with self.store._transaction() as connection:
            conv_row = self.store._owned_row(connection, conversation_id, owner_hash)
            _require_queueable_conversation(self.store, conv_row)

            existing = connection.execute(
                """SELECT * FROM conversation_queue
                   WHERE owner_hash = ? AND conversation_id = ? AND idempotency_key_sha256 = ?""",
                (owner_hash, conversation_id, idem_hash),
            ).fetchone()
            if existing is not None:
                if str(existing["request_sha256"]) != request_hash:
                    raise IdempotencyConflict(conversation_id)
                return _row_to_item(existing, replayed=True)

            active_count = int(
                connection.execute(
                    """SELECT COUNT(*) FROM conversation_queue
                       WHERE conversation_id = ? AND state IN ('pending', 'dispatching')""",
                    (conversation_id,),
                ).fetchone()[0]
            )
            if active_count >= MAX_PENDING_QUEUE_ITEMS:
                raise ConversationError(
                    ErrorCode.INVALID_REQUEST,
                    f"Conversation queue is full (max {MAX_PENDING_QUEUE_ITEMS} pending items).",
                    conversation_id=conversation_id,
                    field_name="conversation_id",
                )

            next_seq = int(
                connection.execute(
                    "SELECT COALESCE(MAX(sequence), 0) + 1 FROM conversation_queue WHERE conversation_id = ?",
                    (conversation_id,),
                ).fetchone()[0]
            )
            item_id = self.store._new_id("qmsg")
            now_iso = self.store._now().isoformat()
            connection.execute(
                """INSERT INTO conversation_queue
                   (item_id, conversation_id, owner_hash, sequence, kind, message,
                    message_sha256, state, idempotency_key_sha256, request_sha256,
                    dispatched_turn_id, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?)""",
                (
                    item_id,
                    conversation_id,
                    owner_hash,
                    next_seq,
                    resolved_kind.value,
                    cleaned_message,
                    message_hash,
                    QueueItemState.PENDING.value,
                    idem_hash,
                    request_hash,
                    now_iso,
                    now_iso,
                ),
            )
            created = connection.execute(
                "SELECT * FROM conversation_queue WHERE item_id = ?",
                (item_id,),
            ).fetchone()
            if created is None:
                raise ConversationError(ErrorCode.STORAGE_FAILED, "Queued message could not be loaded.")
            return _row_to_item(created, replayed=False)

    def list_queue(
        self,
        *,
        owner_id: str,
        conversation_id: str,
        include_terminal: bool = False,
    ) -> list[QueuedConversationMessage]:
        """List queued messages in dispatch order (steer before follow_up, FIFO within kind)."""
        owner_hash = owner_binding_sha256(owner_id)
        with self.store._reader() as connection:
            self.store._owned_row(connection, conversation_id, owner_hash)
            if include_terminal:
                rows = connection.execute(
                    """SELECT * FROM conversation_queue
                       WHERE conversation_id = ? AND owner_hash = ?
                       ORDER BY CASE WHEN state IN ('pending', 'dispatching') THEN 0 ELSE 1 END,
                                CASE WHEN kind = 'steer' THEN 0 ELSE 1 END,
                                sequence ASC""",
                    (conversation_id, owner_hash),
                ).fetchall()
            else:
                rows = connection.execute(
                    """SELECT * FROM conversation_queue
                       WHERE conversation_id = ? AND owner_hash = ?
                         AND state IN ('pending', 'dispatching')
                       ORDER BY CASE WHEN kind = 'steer' THEN 0 ELSE 1 END,
                                sequence ASC""",
                    (conversation_id, owner_hash),
                ).fetchall()
        return [_row_to_item(row) for row in rows]

    def cancel(
        self,
        *,
        owner_id: str,
        conversation_id: str,
        item_id: str,
    ) -> QueuedConversationMessage:
        """Cancel a pending queued message."""
        owner_hash = owner_binding_sha256(owner_id)
        with self.store._transaction() as connection:
            self.store._owned_row(connection, conversation_id, owner_hash)
            row = connection.execute(
                """SELECT * FROM conversation_queue
                   WHERE item_id = ? AND conversation_id = ? AND owner_hash = ?""",
                (item_id, conversation_id, owner_hash),
            ).fetchone()
            if row is None:
                raise ConversationNotFound()
            state = QueueItemState(str(row["state"]))
            if state is QueueItemState.CANCELLED:
                return _row_to_item(row, replayed=True)
            if state is not QueueItemState.PENDING:
                raise ConversationError(
                    ErrorCode.INVALID_STATE,
                    f"Cannot cancel queued message in state {state.value}.",
                    conversation_id=conversation_id,
                )
            now_iso = self.store._now().isoformat()
            connection.execute(
                "UPDATE conversation_queue SET state = ?, updated_at = ? WHERE item_id = ?",
                (QueueItemState.CANCELLED.value, now_iso, item_id),
            )
            updated = connection.execute("SELECT * FROM conversation_queue WHERE item_id = ?", (item_id,)).fetchone()
            if updated is None:
                raise ConversationError(ErrorCode.STORAGE_FAILED, "Cancelled queue item disappeared.")
            return _row_to_item(updated)

    def claim_next(self, *, owner_id: str, conversation_id: str) -> QueuedConversationMessage | None:
        """Atomically claim the next pending message (steer ahead of follow_up)."""
        owner_hash = owner_binding_sha256(owner_id)
        with self.store._transaction() as connection:
            conv_row = self.store._owned_row(connection, conversation_id, owner_hash)
            _require_queueable_conversation(self.store, conv_row)
            row = connection.execute(
                """SELECT * FROM conversation_queue
                   WHERE conversation_id = ? AND owner_hash = ? AND state = 'pending'
                   ORDER BY CASE WHEN kind = 'steer' THEN 0 ELSE 1 END,
                            sequence ASC
                   LIMIT 1""",
                (conversation_id, owner_hash),
            ).fetchone()
            if row is None:
                return None
            now_iso = self.store._now().isoformat()
            connection.execute(
                "UPDATE conversation_queue SET state = ?, updated_at = ? WHERE item_id = ?",
                (QueueItemState.DISPATCHING.value, now_iso, str(row["item_id"])),
            )
            claimed = connection.execute(
                "SELECT * FROM conversation_queue WHERE item_id = ?",
                (str(row["item_id"]),),
            ).fetchone()
            if claimed is None:
                raise ConversationError(ErrorCode.STORAGE_FAILED, "Claimed queue item disappeared.")
            return _row_to_item(claimed)

    def mark_completed(
        self,
        *,
        owner_id: str,
        conversation_id: str,
        item_id: str,
        dispatched_turn_id: str | None,
    ) -> QueuedConversationMessage:
        """Mark a claimed queue item completed after dispatch."""
        owner_hash = owner_binding_sha256(owner_id)
        with self.store._transaction() as connection:
            self.store._owned_row(connection, conversation_id, owner_hash)
            now_iso = self.store._now().isoformat()
            connection.execute(
                """UPDATE conversation_queue
                   SET state = ?, dispatched_turn_id = ?, updated_at = ?
                   WHERE item_id = ? AND conversation_id = ? AND owner_hash = ? AND state = 'dispatching'""",
                (QueueItemState.COMPLETED.value, dispatched_turn_id, now_iso, item_id, conversation_id, owner_hash),
            )
            row = connection.execute("SELECT * FROM conversation_queue WHERE item_id = ?", (item_id,)).fetchone()
            if row is None:
                raise ConversationNotFound()
            return _row_to_item(row)

    def release_claim(self, *, owner_id: str, conversation_id: str, item_id: str) -> None:
        """Return a claimed item to pending if dispatch could not proceed."""
        owner_hash = owner_binding_sha256(owner_id)
        with self.store._transaction() as connection:
            now_iso = self.store._now().isoformat()
            connection.execute(
                """UPDATE conversation_queue
                   SET state = ?, updated_at = ?
                   WHERE item_id = ? AND conversation_id = ? AND owner_hash = ? AND state = 'dispatching'""",
                (QueueItemState.PENDING.value, now_iso, item_id, conversation_id, owner_hash),
            )


__all__ = [
    "MAX_PENDING_QUEUE_ITEMS",
    "MAX_QUEUED_MESSAGE_CHARS",
    "QUEUE_KIND",
    "QUEUE_SCHEMA_VERSION",
    "ConversationSteeringQueue",
    "QueueItemState",
    "QueueMessageKind",
    "QueuedConversationMessage",
]
