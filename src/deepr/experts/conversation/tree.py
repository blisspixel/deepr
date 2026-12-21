"""Pi-style conversation tree projection and revision-bound branch handoff ($0)."""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping
from typing import Any

from deepr.experts.conversation.branching import ConversationBranchManager
from deepr.experts.conversation.compaction import build_episode_compaction_card
from deepr.experts.conversation.models import (
    ConversationError,
    ErrorCode,
    owner_binding_sha256,
    utf8_size,
)
from deepr.experts.conversation.store import ExpertConversationStore
from deepr.experts.conversation.takes import ConversationTakeManager

TREE_SCHEMA_VERSION = "deepr-expert-conversation-tree-v1"
TREE_KIND = "deepr.expert.conversation_tree"
BRANCH_HANDOFF_SCHEMA_VERSION = "deepr-expert-branch-handoff-v1"
BRANCH_HANDOFF_KIND = "deepr.expert.branch_handoff"

MAX_TREE_DEPTH = 32
MAX_TREE_NODES = 128
DEFAULT_BRANCH_HANDOFF_BYTES = 8_192
MIN_BRANCH_HANDOFF_BYTES = 512
MAX_BRANCH_HANDOFF_BYTES = 32_768
_PROMPT_PREVIEW_CHARS = 120


def _validate_positive_bound(value: int, *, minimum: int, maximum: int, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum or value > maximum:
        raise ConversationError(
            ErrorCode.INVALID_REQUEST,
            f"{name} must be an integer between {minimum} and {maximum}.",
            field_name=name,
        )
    return value


def _compact_preview(text: str | None, limit: int = _PROMPT_PREVIEW_CHARS) -> str | None:
    if not isinstance(text, str):
        return None
    normalized = " ".join(text.split()).strip()
    if not normalized:
        return None
    if len(normalized) <= limit:
        return normalized
    return normalized[: max(1, limit - 3)].rstrip() + "..."


def _bound_utf8(text: str, max_bytes: int) -> str:
    if utf8_size(text) <= max_bytes:
        return text
    suffix = "\n...[truncated]"
    suffix_bytes = utf8_size(suffix)
    budget = max(0, max_bytes - suffix_bytes)
    encoded = text.encode("utf-8")[:budget]
    while encoded:
        try:
            return encoded.decode("utf-8").rstrip() + suffix
        except UnicodeDecodeError:
            encoded = encoded[:-1]
    return suffix[:max_bytes]


def _load_turn_nodes(
    store: ExpertConversationStore,
    connection: sqlite3.Connection,
    conversation_id: str,
    *,
    content_deleted: bool,
) -> list[dict[str, Any]]:
    rows = connection.execute(
        """SELECT turn_id, ordinal, state, stop_reason, request_content_id,
                  request_sha256, artifact_sha256, created_at
           FROM conversation_turns
           WHERE conversation_id = ?
           ORDER BY ordinal ASC""",
        (conversation_id,),
    ).fetchall()
    turns: list[dict[str, Any]] = []
    for item in rows:
        preview: str | None = None
        if not content_deleted:
            raw_request = store._content_value(connection, str(item["request_content_id"]))
            if isinstance(raw_request, str):
                preview = _compact_preview(raw_request)
        turns.append(
            {
                "turn_id": str(item["turn_id"]),
                "ordinal": int(item["ordinal"]),
                "state": str(item["state"]),
                "stop_reason": str(item["stop_reason"]),
                "request_sha256": str(item["request_sha256"]),
                "artifact_sha256": str(item["artifact_sha256"]) if item["artifact_sha256"] else None,
                "prompt_preview": preview,
                "created_at": str(item["created_at"]),
            }
        )
    return turns


def _load_node_summary(
    store: ExpertConversationStore,
    connection: sqlite3.Connection,
    *,
    owner_hash: str,
    conversation_id: str,
    focus_conversation_id: str,
    depth: int,
    parent_edge: Mapping[str, Any] | None,
) -> dict[str, Any]:
    row = store._owned_row(connection, conversation_id, owner_hash)
    content_deleted = row["content_deleted_at"] is not None
    expert_names = list(store._loads(str(row["expert_names_json"])))
    node: dict[str, Any] = {
        "conversation_id": str(row["conversation_id"]),
        "depth": depth,
        "is_focus": str(row["conversation_id"]) == focus_conversation_id,
        "state": str(row["state"]),
        "version": int(row["version"]),
        "mode": str(row["mode"]),
        "expert_names": expert_names,
        "turns_started": int(row["turns_started"]),
        "turns_completed": int(row["turns_completed"]),
        "latest_turn_id": str(row["latest_turn_id"]) if row["latest_turn_id"] else None,
        "content_deleted": content_deleted,
        "created_at": str(row["created_at"]),
        "updated_at": str(row["updated_at"]),
        "parent_edge": dict(parent_edge) if parent_edge is not None else None,
        "turns": _load_turn_nodes(store, connection, conversation_id, content_deleted=content_deleted),
        "children": [],
    }
    return node


def _resolve_root_path(
    branch_manager: ConversationBranchManager,
    *,
    owner_id: str,
    conversation_id: str,
    max_depth: int,
) -> tuple[list[str], bool]:
    reverse_path: list[str] = [conversation_id]
    seen: set[str] = {conversation_id}
    current = conversation_id
    truncated = False
    for _ in range(max_depth):
        lineage = branch_manager.list_branches(owner_id=owner_id, conversation_id=current)
        parent = lineage.get("parent_branch")
        if not isinstance(parent, Mapping):
            break
        parent_id = str(parent.get("parent_conversation_id") or "")
        if not parent_id or parent_id in seen:
            break
        seen.add(parent_id)
        reverse_path.append(parent_id)
        current = parent_id
    else:
        lineage = branch_manager.list_branches(owner_id=owner_id, conversation_id=current)
        if isinstance(lineage.get("parent_branch"), Mapping):
            truncated = True
    reverse_path.reverse()
    return reverse_path, truncated


def _child_edges(
    branch_manager: ConversationBranchManager,
    *,
    owner_id: str,
    node_id: str,
) -> list[dict[str, Any]]:
    lineage = branch_manager.list_branches(owner_id=owner_id, conversation_id=node_id)
    children = lineage.get("child_branches", [])
    if not isinstance(children, list):
        return []
    edges: list[dict[str, Any]] = []
    for child_edge in children:
        if not isinstance(child_edge, Mapping):
            continue
        child_id = str(child_edge.get("child_conversation_id") or "")
        if not child_id:
            continue
        edges.append(
            {
                "child_conversation_id": child_id,
                "branch_id": str(child_edge.get("branch_id") or ""),
                "parent_conversation_id": str(child_edge.get("parent_conversation_id") or node_id),
                "forked_at_turn_ordinal": child_edge.get("forked_at_turn_ordinal"),
                "reason": str(child_edge.get("reason") or ""),
                "created_at": str(child_edge.get("created_at") or ""),
            }
        )
    return edges


def _visit_tree_node(
    store: ExpertConversationStore,
    branch_manager: ConversationBranchManager,
    connection: sqlite3.Connection,
    *,
    owner_id: str,
    owner_hash: str,
    node_id: str,
    focus_conversation_id: str,
    depth: int,
    parent_edge: Mapping[str, Any] | None,
    max_depth: int,
    max_nodes: int,
    visited_nodes: set[str],
) -> tuple[dict[str, Any] | None, bool]:
    if node_id in visited_nodes or len(visited_nodes) >= max_nodes:
        return None, True
    visited_nodes.add(node_id)
    node = _load_node_summary(
        store,
        connection,
        owner_hash=owner_hash,
        conversation_id=node_id,
        focus_conversation_id=focus_conversation_id,
        depth=depth,
        parent_edge=parent_edge,
    )
    edges = _child_edges(branch_manager, owner_id=owner_id, node_id=node_id)
    if depth >= max_depth:
        return node, bool(edges)
    truncated = False
    for edge in edges:
        child_id = str(edge["child_conversation_id"])
        edge_meta = {k: v for k, v in edge.items() if k != "child_conversation_id"}
        child_node, child_truncated = _visit_tree_node(
            store,
            branch_manager,
            connection,
            owner_id=owner_id,
            owner_hash=owner_hash,
            node_id=child_id,
            focus_conversation_id=focus_conversation_id,
            depth=depth + 1,
            parent_edge=edge_meta,
            max_depth=max_depth,
            max_nodes=max_nodes,
            visited_nodes=visited_nodes,
        )
        truncated = truncated or child_truncated
        if child_node is not None:
            node["children"].append(child_node)
    return node, truncated


def build_conversation_tree(
    store: ExpertConversationStore,
    *,
    owner_id: str,
    conversation_id: str,
    max_depth: int = MAX_TREE_DEPTH,
    max_nodes: int = MAX_TREE_NODES,
) -> dict[str, Any]:
    """Build a read-only branch and turn tree rooted at the conversation family root ($0)."""
    _validate_positive_bound(max_depth, minimum=1, maximum=MAX_TREE_DEPTH, name="max_depth")
    _validate_positive_bound(max_nodes, minimum=1, maximum=MAX_TREE_NODES, name="max_nodes")
    if not isinstance(conversation_id, str) or not conversation_id.strip():
        raise ConversationError(ErrorCode.INVALID_REQUEST, "conversation_id is required.", field_name="conversation_id")

    owner_hash = owner_binding_sha256(owner_id)
    branch_manager = ConversationBranchManager(store)
    active_path, path_truncated = _resolve_root_path(
        branch_manager,
        owner_id=owner_id,
        conversation_id=conversation_id,
        max_depth=max_depth,
    )
    root_id = active_path[0]

    visited_nodes: set[str] = set()
    with store._reader() as connection:
        root_node, tree_truncated = _visit_tree_node(
            store,
            branch_manager,
            connection,
            owner_id=owner_id,
            owner_hash=owner_hash,
            node_id=root_id,
            focus_conversation_id=conversation_id,
            depth=0,
            parent_edge=None,
            max_depth=max_depth,
            max_nodes=max_nodes,
            visited_nodes=visited_nodes,
        )

    if root_node is None:
        raise ConversationError(ErrorCode.NOT_FOUND, "Conversation tree root could not be loaded.")

    return {
        "schema_version": TREE_SCHEMA_VERSION,
        "kind": TREE_KIND,
        "writes_canonical_state": False,
        "cost_usd": 0.0,
        "focus_conversation_id": conversation_id,
        "root_conversation_id": root_id,
        "active_path": active_path,
        "node_count": len(visited_nodes),
        "truncated": path_truncated or tree_truncated,
        "root": root_node,
    }


def _render_node_lines(node: Mapping[str, Any], *, prefix: str, is_last: bool, is_root: bool, out: list[str]) -> None:
    connector = "" if is_root else ("`-- " if is_last else "+-- ")
    edge = node.get("parent_edge")
    edge_note = ""
    if isinstance(edge, Mapping):
        ordinal = edge.get("forked_at_turn_ordinal")
        reason = str(edge.get("reason") or "").strip()
        edge_note = f" (fork@t{ordinal}" + (f": {reason})" if reason else ")")
    focus_marker = " *focus" if node.get("is_focus") else ""
    line = (
        f"{prefix}{connector}{node.get('conversation_id')} "
        f"[{node.get('state')} v{node.get('version')} {node.get('turns_completed')}t]"
        f"{edge_note}{focus_marker}"
    )
    out.append(line)

    child_prefix = "" if is_root else (prefix + ("    " if is_last else "|   "))
    turns = node.get("turns", [])
    if isinstance(turns, list):
        for turn in turns:
            if not isinstance(turn, Mapping):
                continue
            digest = str(turn.get("artifact_sha256") or turn.get("request_sha256") or "")[:8]
            preview = turn.get("prompt_preview")
            preview_text = f" {preview}" if preview else ""
            out.append(f"{child_prefix}  t{turn.get('ordinal')} [{turn.get('state')}] ({digest}){preview_text}")

    children = node.get("children", [])
    if isinstance(children, list):
        for index, child in enumerate(children):
            if isinstance(child, Mapping):
                _render_node_lines(
                    child,
                    prefix=child_prefix,
                    is_last=(index == len(children) - 1),
                    is_root=False,
                    out=out,
                )


def render_conversation_tree(tree: Mapping[str, Any]) -> str:
    """Format a conversation tree dict into an ASCII-safe human-readable view."""
    root = tree.get("root")
    if not isinstance(root, Mapping):
        return ""
    lines: list[str] = []
    _render_node_lines(root, prefix="", is_last=True, is_root=True, out=lines)
    if tree.get("truncated"):
        lines.append("[truncated]")
    return "\n".join(lines)


def _format_handoff_markdown(
    *,
    conversation_id: str,
    cutoff_ordinal: int,
    snapshot_id: str,
    snapshot_sha256: str,
    roster_hash: str,
    latest_turn_id: str | None,
    latest_artifact_sha256: str | None,
    decision_brief: str | None,
    sections: Mapping[str, Any],
    max_bytes: int,
) -> str:
    lines: list[str] = [
        f"## Branch Handoff ({conversation_id} @ turn {cutoff_ordinal})",
        f"- snapshot_id: {snapshot_id}",
        f"- snapshot_sha256: {snapshot_sha256}",
        f"- roster_hash: {roster_hash}",
    ]
    if latest_turn_id:
        lines.append(f"- latest_turn_id: {latest_turn_id} (artifact_sha256: {latest_artifact_sha256 or 'none'})")
    if decision_brief:
        lines.append(f"- prior_decision_brief: {_compact_preview(decision_brief, 400)}")

    for label, key in (
        ("Decision Proposals", "decision_proposals"),
        ("Open Questions", "open_questions"),
        ("Dissent", "dissent"),
        ("Evidence Quotes", "bounded_evidence_quotes"),
    ):
        items = sections.get(key, [])
        if isinstance(items, list) and items:
            lines.append(f"### {label}")
            for item in items[:5]:
                if isinstance(item, Mapping):
                    text = str(item.get("text") or item.get("quote") or "").strip()
                    ref = str(item.get("evidence_ref") or item.get("source_turn_id") or "").strip()
                    if text:
                        lines.append(f"- [{ref}] {text}" if ref else f"- {text}")
    return _bound_utf8("\n".join(lines), max_bytes)


def build_branch_handoff_summary(
    store: ExpertConversationStore,
    *,
    owner_id: str,
    conversation_id: str,
    at_turn_ordinal: int | None = None,
    max_bytes: int = DEFAULT_BRANCH_HANDOFF_BYTES,
) -> dict[str, Any]:
    """Build a deterministic, revision-pinned handoff summary for branching ($0)."""
    _validate_positive_bound(
        max_bytes, minimum=MIN_BRANCH_HANDOFF_BYTES, maximum=MAX_BRANCH_HANDOFF_BYTES, name="max_bytes"
    )
    if at_turn_ordinal is not None and (
        isinstance(at_turn_ordinal, bool) or not isinstance(at_turn_ordinal, int) or at_turn_ordinal < 0
    ):
        raise ConversationError(
            ErrorCode.INVALID_REQUEST,
            "at_turn_ordinal must be a non-negative integer.",
            field_name="at_turn_ordinal",
        )

    owner_hash = owner_binding_sha256(owner_id)
    with store._reader() as connection:
        row = store._owned_row(connection, conversation_id, owner_hash)
        store._check_expired(row, store._now())
        if row["content_deleted_at"] is not None:
            raise ConversationError(
                ErrorCode.CONTENT_DELETED,
                "Conversation content has been deleted.",
                conversation_id=conversation_id,
            )
        snapshot = store._snapshot_payload(connection, row)
        if snapshot.get("content_available") is not True or snapshot.get("expert_snapshots") is None:
            raise ConversationError(
                ErrorCode.CONTENT_DELETED,
                "Conversation content has been deleted.",
                conversation_id=conversation_id,
            )
        decision_brief = store._decision_brief(connection, row)

        completed_rows = connection.execute(
            """SELECT turn_id, ordinal, request_sha256, artifact_sha256
               FROM conversation_turns
               WHERE conversation_id = ? AND state IN ('completed', 'input_required')
               ORDER BY ordinal ASC""",
            (conversation_id,),
        ).fetchall()

        if at_turn_ordinal is not None:
            selected = [item for item in completed_rows if int(item["ordinal"]) <= at_turn_ordinal]
            if at_turn_ordinal > 0 and (not selected or int(selected[-1]["ordinal"]) != at_turn_ordinal):
                raise ConversationError(
                    ErrorCode.INVALID_REQUEST,
                    f"Turn ordinal {at_turn_ordinal} is not a completed prefix in this conversation.",
                    field_name="at_turn_ordinal",
                )
        else:
            selected = list(completed_rows)

        cutoff_ordinal = int(selected[-1]["ordinal"]) if selected else 0
        latest_turn_id = str(selected[-1]["turn_id"]) if selected else None
        latest_artifact_sha256 = str(selected[-1]["artifact_sha256"] or "") if selected else None
        turns = store._recent_turn_candidates(connection, conversation_id, before_ordinal=cutoff_ordinal + 1)

    take_manager = ConversationTakeManager(store)
    takes = take_manager.list_takes(owner_id=owner_id, conversation_id=conversation_id)
    return_posts = take_manager.list_return_posts(owner_id=owner_id, conversation_id=conversation_id)
    card = build_episode_compaction_card(
        conversation_id=conversation_id,
        snapshot=snapshot,
        decision_brief=decision_brief,
        turns=turns,
        takes=takes,
        return_posts=return_posts,
        max_bytes=max_bytes,
    )
    decision_brief_markdown = _format_handoff_markdown(
        conversation_id=conversation_id,
        cutoff_ordinal=cutoff_ordinal,
        snapshot_id=str(snapshot.get("snapshot_id") or ""),
        snapshot_sha256=str(snapshot.get("snapshot_sha256") or ""),
        roster_hash=str(snapshot.get("roster_hash") or ""),
        latest_turn_id=latest_turn_id,
        latest_artifact_sha256=latest_artifact_sha256 or None,
        decision_brief=decision_brief,
        sections=card.sections,
        max_bytes=max_bytes,
    )
    return {
        "schema_version": BRANCH_HANDOFF_SCHEMA_VERSION,
        "kind": BRANCH_HANDOFF_KIND,
        "writes_canonical_state": False,
        "cost_usd": 0.0,
        "conversation_id": conversation_id,
        "cutoff_ordinal": cutoff_ordinal,
        "snapshot_id": str(snapshot.get("snapshot_id") or ""),
        "snapshot_sha256": str(snapshot.get("snapshot_sha256") or ""),
        "roster_hash": str(snapshot.get("roster_hash") or ""),
        "latest_turn_id": latest_turn_id,
        "latest_turn_artifact_sha256": latest_artifact_sha256 or None,
        "compaction_card": card.to_dict(),
        "decision_brief_markdown": decision_brief_markdown,
    }


__all__ = [
    "BRANCH_HANDOFF_KIND",
    "BRANCH_HANDOFF_SCHEMA_VERSION",
    "DEFAULT_BRANCH_HANDOFF_BYTES",
    "MAX_BRANCH_HANDOFF_BYTES",
    "MAX_TREE_DEPTH",
    "MAX_TREE_NODES",
    "MIN_BRANCH_HANDOFF_BYTES",
    "TREE_KIND",
    "TREE_SCHEMA_VERSION",
    "build_branch_handoff_summary",
    "build_conversation_tree",
    "render_conversation_tree",
]
