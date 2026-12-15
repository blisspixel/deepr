"""Optional JSON Canvas 1.0 projection and form validator for portable briefs (#399).

Strict form-only conformance against JSON Canvas Spec 1.0
(https://jsoncanvas.org/spec/1.0/). Never claims third-party viewer support
and never emits external embed nodes (type="link").
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable, Sequence
from typing import Any

from deepr.experts.corpus_store import CorpusEntry

JSON_CANVAS_SPEC_VERSION = "1.0"
JSON_CANVAS_SPEC_URL = "https://jsoncanvas.org/spec/1.0/"

_VALID_CANVAS_NODE_TYPES = frozenset({"text", "file", "link", "group"})
_VALID_CANVAS_SIDES = frozenset({"top", "right", "bottom", "left"})
_VALID_CANVAS_PRESET_COLORS = frozenset({"1", "2", "3", "4", "5", "6"})
_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _canvas_source_nodes(
    visible_entries: Sequence[CorpusEntry],
    origin_label_fn: Callable[[CorpusEntry], str],
    supersession_fn: Callable[[CorpusEntry], str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, str]]:
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    source_node_ids: dict[str, str] = {}
    for idx, entry in enumerate(visible_entries):
        nid = f"src-{entry.sha256[:12]}"
        source_node_ids[entry.sha256] = nid
        superseded_by = supersession_fn(entry)
        status = f"STALE (superseded by {superseded_by[:12]})" if superseded_by else "active"
        text = (
            f"Source {entry.sha256[:12]} [{entry.trust_class or 'unrecorded'}]\n"
            f"Origin: {origin_label_fn(entry)}\n"
            f"Fetched: {entry.fetched_at or 'unrecorded'}\n"
            f"Status: {status}"
        )
        nodes.append(
            {
                "id": nid,
                "type": "text",
                "x": 860,
                "y": idx * 210,
                "width": 340,
                "height": 170,
                "color": "3" if superseded_by else "5",
                "text": text,
            }
        )
    for entry in visible_entries:
        superseded_by = supersession_fn(entry)
        if superseded_by and superseded_by in source_node_ids:
            eid = f"edge-{_sha256_text(f'sup:{entry.sha256}:{superseded_by}')[:12]}"
            edges.append(
                {
                    "id": eid,
                    "fromNode": source_node_ids[entry.sha256],
                    "toNode": source_node_ids[superseded_by],
                    "fromSide": "bottom",
                    "toSide": "top",
                    "color": "3",
                    "label": "superseded_by",
                }
            )
    return nodes, edges, source_node_ids


def _canvas_position_nodes(
    position_records: Sequence[dict[str, Any]],
    source_node_ids: dict[str, str],
    added_nodes: set[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, str]]:
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    pos_node_by_thread: dict[str, str] = {}
    for idx, rec in enumerate(position_records):
        pid = rec["thread_id"]
        nid = f"pos-{_sha256_text(f'{pid}:{idx}')[:12]}"
        pos_node_by_thread[pid] = nid
        status = rec["status"]
        color = "4" if status == "supported" else ("1" if status == "contested" else "3")
        quote_lines = [f'Quote [{q["source_sha256"][:12]}]: "{q["quote"][:140]}"' for q in rec["quotes"][:2]]
        parts = [f"[{status.upper()}] {rec['question']}", f"Stance [inferred]: {rec['stance']}"]
        dissent = rec["dissent"]
        if dissent:
            parts.append(f"Dissent [contested]: {dissent}")
        parts.extend(quote_lines)
        nodes.append(
            {
                "id": nid,
                "type": "text",
                "x": 420,
                "y": idx * 260,
                "width": 380,
                "height": 220,
                "color": color,
                "text": "\n".join(parts),
            }
        )
        added_nodes.add(nid)
        for sha in rec["source_shas"]:
            if sha in source_node_ids:
                edges.append(
                    {
                        "id": f"edge-{_sha256_text(f'sup:{nid}:{sha}')[:12]}",
                        "fromNode": source_node_ids[sha],
                        "toNode": nid,
                        "fromSide": "left",
                        "toSide": "right",
                        "color": "4",
                        "label": "supports",
                    }
                )
        if dissent:
            dissent_key = f"{pid}:{dissent}"
            dissent_id = f"dis-{_sha256_text(dissent_key)[:12]}"
            if dissent_id not in added_nodes:
                nodes.append(
                    {
                        "id": dissent_id,
                        "type": "text",
                        "x": 0,
                        "y": 170 + idx * 240,
                        "width": 360,
                        "height": 170,
                        "color": "1",
                        "text": f"[CONTRADICTION / DISSENT]\n{dissent}",
                    }
                )
                added_nodes.add(dissent_id)
            edges.append(
                {
                    "id": f"edge-{_sha256_text(f'con:{dissent_id}:{nid}')[:12]}",
                    "fromNode": dissent_id,
                    "toNode": nid,
                    "fromSide": "right",
                    "toSide": "left",
                    "color": "1",
                    "label": "contradicts",
                }
            )
    return nodes, edges, pos_node_by_thread


def _canvas_revision_nodes(
    changes: Sequence[dict[str, Any]],
    pos_node_by_thread: dict[str, str],
    added_nodes: set[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    for idx, change in enumerate(changes):
        hist_id = f"rev-{change['earlier_version_id'][:12]}"
        if hist_id not in added_nodes:
            nodes.append(
                {
                    "id": hist_id,
                    "type": "text",
                    "x": -420,
                    "y": idx * 220,
                    "width": 360,
                    "height": 180,
                    "color": "6",
                    "text": (
                        f"[HISTORICAL / SUPERSEDED {change['earlier_version_id'][:12]}]\n"
                        f"Recorded: {change['earlier_recorded_at']}\n"
                        f"Reason: {change['reason']}\n"
                        f"Earlier stance: {change['earlier_stance']}"
                    ),
                }
            )
            added_nodes.add(hist_id)
        target_nid = pos_node_by_thread.get(change["thread_id"])
        if target_nid:
            edges.append(
                {
                    "id": f"edge-{_sha256_text(f'rev:{hist_id}:{target_nid}')[:12]}",
                    "fromNode": hist_id,
                    "toNode": target_nid,
                    "fromSide": "right",
                    "toSide": "left",
                    "color": "6",
                    "label": "revised_from",
                }
            )
    return nodes, edges


def build_canvas_v1(
    *,
    expert_name: str,
    view_mode: str,
    as_of: str | None,
    position_records: Sequence[dict[str, Any]],
    changes: Sequence[dict[str, Any]],
    visible_entries: Sequence[CorpusEntry],
    origin_label_fn: Callable[[CorpusEntry], str],
    supersession_fn: Callable[[CorpusEntry], str],
) -> dict[str, Any]:
    """Build a strict JSON Canvas 1.0 graph projection of positions, sources, and revisions."""
    cutoff_label = as_of or ""
    header_id = f"hdr-{_sha256_text(f'{expert_name}:{view_mode}:{cutoff_label}')[:12]}"
    header_node = {
        "id": header_id,
        "type": "text",
        "x": 0,
        "y": 0,
        "width": 360,
        "height": 120,
        "color": "5",
        "text": (
            f"# {expert_name} ({view_mode})\n"
            f"As-of cutoff: {as_of or 'current'}\n"
            "Derived view only; not canonical Deepr state."
        ),
    }
    added_nodes: set[str] = {header_id}
    src_nodes, src_edges, source_node_ids = _canvas_source_nodes(visible_entries, origin_label_fn, supersession_fn)
    added_nodes.update(source_node_ids.values())
    pos_nodes, pos_edges, pos_by_thread = _canvas_position_nodes(position_records, source_node_ids, added_nodes)
    rev_nodes, rev_edges = _canvas_revision_nodes(changes, pos_by_thread, added_nodes)
    return {
        "nodes": [header_node, *src_nodes, *pos_nodes, *rev_nodes],
        "edges": [*src_edges, *pos_edges, *rev_edges],
    }


def _validate_canvas_color(color: Any, label: str, errors: list[str]) -> None:
    if color is None:
        return
    if not isinstance(color, str) or (color not in _VALID_CANVAS_PRESET_COLORS and not _HEX_COLOR_RE.match(color)):
        errors.append(f"{label} has invalid JSON Canvas color: {color!r}")


def _validate_canvas_node(node: Any, idx: int, node_ids: set[str], errors: list[str]) -> None:
    if not isinstance(node, dict):
        errors.append(f"node[{idx}] must be an object.")
        return
    nid = node.get("id")
    if not isinstance(nid, str) or not nid:
        errors.append(f"node[{idx}] missing non-empty string 'id'.")
    elif nid in node_ids:
        errors.append(f"Duplicate node id: {nid}")
    else:
        node_ids.add(nid)
    ntype = node.get("type")
    if ntype not in _VALID_CANVAS_NODE_TYPES:
        errors.append(f"node[{idx}] invalid type: {ntype!r}")
    if ntype == "link":
        errors.append(f"node[{idx}] uses external embed type 'link', disallowed by export policy.")
    for dim in ("x", "y", "width", "height"):
        val = node.get(dim)
        if isinstance(val, bool) or not isinstance(val, int):
            errors.append(f"node[{idx}] field '{dim}' must be an integer.")
    if ntype == "text" and not isinstance(node.get("text"), str):
        errors.append(f"node[{idx}] text node must have string 'text'.")
    _validate_canvas_color(node.get("color"), f"node[{idx}]", errors)


def _validate_canvas_edge(edge: Any, idx: int, node_ids: set[str], edge_ids: set[str], errors: list[str]) -> None:
    if not isinstance(edge, dict):
        errors.append(f"edge[{idx}] must be an object.")
        return
    eid = edge.get("id")
    if not isinstance(eid, str) or not eid:
        errors.append(f"edge[{idx}] missing non-empty string 'id'.")
    elif eid in edge_ids:
        errors.append(f"Duplicate edge id: {eid}")
    else:
        edge_ids.add(eid)
    for field_name in ("fromNode", "toNode"):
        target = edge.get(field_name)
        if not isinstance(target, str) or target not in node_ids:
            errors.append(f"edge[{idx}] {field_name} references unknown node: {target!r}")
    for side_field in ("fromSide", "toSide"):
        side = edge.get(side_field)
        if side is not None and side not in _VALID_CANVAS_SIDES:
            errors.append(f"edge[{idx}] invalid {side_field}: {side!r}")
    _validate_canvas_color(edge.get("color"), f"edge[{idx}]", errors)


def validate_json_canvas_v1(payload: Any) -> list[str]:
    """Validate strict JSON Canvas 1.0 schema conformance (form-only, zero consumer claims)."""
    errors: list[str] = []
    if not isinstance(payload, dict):
        return ["Canvas root must be a JSON object."]
    unknown_top = sorted(set(payload.keys()) - {"nodes", "edges"})
    if unknown_top:
        errors.append(f"Unexpected top-level keys: {', '.join(unknown_top)}")
    nodes = payload.get("nodes")
    edges = payload.get("edges")
    if not isinstance(nodes, list):
        errors.append("'nodes' must be a list.")
        return errors
    if not isinstance(edges, list):
        errors.append("'edges' must be a list.")
        return errors

    node_ids: set[str] = set()
    for idx, node in enumerate(nodes):
        _validate_canvas_node(node, idx, node_ids, errors)
    edge_ids: set[str] = set()
    for idx, edge in enumerate(edges):
        _validate_canvas_edge(edge, idx, node_ids, edge_ids, errors)
    return errors


__all__ = [
    "JSON_CANVAS_SPEC_URL",
    "JSON_CANVAS_SPEC_VERSION",
    "build_canvas_v1",
    "validate_json_canvas_v1",
]
