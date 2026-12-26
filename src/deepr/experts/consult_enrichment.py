"""Deterministic, read-only ($0) practitioner context enrichment for expert consults.

Reads reviewed playbooks, operator-attested episodic outcomes, standpoint
shifts and stated epistemic limits from ``self.json``, 2-hop typed edges from
the expert's temporal belief graph, and optional persisted crux tables.
Deterministic token overlap and graph traversal route and pack evidence with
explicit provenance and counterexamples; model judgment still owns synthesis
and meaning (see docs/plans/AGENTIC_BALANCE.md).
"""

from __future__ import annotations

import json
import logging
import re
from collections import deque
from pathlib import Path
from typing import TYPE_CHECKING, Any

from deepr.experts.belief_edges import Edge
from deepr.experts.beliefs import Belief, BeliefStore, BeliefStoreError
from deepr.experts.expert_profile_card import ExpertProfile
from deepr.experts.outcomes import OUTCOME_RELATIVE_PATH, ExpertOutcome, ExpertOutcomeStore, OutcomeStorageError
from deepr.experts.playbooks import (
    STATUS_REVIEWED,
    PlaybookError,
    PlaybookStore,
    PlaybookUnreadableError,
    ProceduralPlaybook,
)

if TYPE_CHECKING:
    from deepr.experts.consult_context import ConsultContext

logger = logging.getLogger(__name__)

_MAX_PLAYBOOKS = 4
_MAX_OUTCOMES = 5
_MAX_SHIFTS = 3
_MAX_LIMITS = 6
_MAX_GRAPH_PATHS = 6
_MAX_CRUXES = 4
_MAX_TEXT_CHARS = 240

_STOPWORDS = frozenset(
    {
        "about",
        "could",
        "does",
        "from",
        "have",
        "into",
        "should",
        "that",
        "their",
        "there",
        "these",
        "this",
        "what",
        "when",
        "where",
        "which",
        "with",
        "would",
    }
)

_RESULT_PRIORITY = {
    "failed": 3,
    "mixed": 2,
    "unresolved": 1,
    "succeeded": 0,
}

_EDGE_PRIORITY = {
    "contradicts": 3,
    "enables": 2,
    "derived_from": 1,
    "supports": 0,
}

_TOKEN_RE = re.compile(r"[a-z0-9]{3,}")


def _clean_snippet(value: Any, limit: int = _MAX_TEXT_CHARS) -> str:
    text = " ".join(str(value or "").split())
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


def _query_tokens(text: str) -> set[str]:
    return {tok for tok in _TOKEN_RE.findall(str(text or "").lower()) if tok not in _STOPWORDS}


def _overlap_score(tokens: set[str], *fields: str) -> int:
    if not tokens:
        return 0
    candidate = _query_tokens(" ".join(fields))
    return len(tokens & candidate)


def _load_reviewed_playbooks(
    expert_name: str,
    expert_dir: Path,
    tokens: set[str],
    warnings: list[str],
) -> list[dict[str, Any]]:
    playbooks_path = expert_dir / "playbooks.json"
    if not playbooks_path.exists():
        return []
    try:
        items = PlaybookStore(expert_name, directory=expert_dir).list_all(status=STATUS_REVIEWED)
    except (PlaybookError, PlaybookUnreadableError, ValueError, OSError) as exc:
        warnings.append(f"Practitioner playbooks unavailable: {exc}")
        return []

    def _rank(pb: ProceduralPlaybook) -> tuple[int, int, str]:
        haystack = " ".join([pb.title, pb.applicability, *pb.required_inputs, *pb.steps, *pb.counterexamples])
        return (
            _overlap_score(tokens, haystack),
            1 if pb.counterexamples else 0,
            pb.playbook_id,
        )

    ranked = sorted(items, key=_rank, reverse=True)[:_MAX_PLAYBOOKS]
    return [
        {
            "playbook_id": pb.playbook_id,
            "title": _clean_snippet(pb.title, 120),
            "applicability": _clean_snippet(pb.applicability, 180),
            "required_inputs": [_clean_snippet(item, 80) for item in pb.required_inputs[:4]],
            "steps": [_clean_snippet(step, 140) for step in pb.steps[:4]],
            "counterexamples": [_clean_snippet(ce, 140) for ce in pb.counterexamples[:3]],
            "source_refs": list(pb.source_refs[:4]),
        }
        for pb in ranked
    ]


def _load_active_outcomes(
    expert_name: str,
    expert_dir: Path,
    tokens: set[str],
    warnings: list[str],
) -> list[dict[str, Any]]:
    outcomes_path = expert_dir / OUTCOME_RELATIVE_PATH
    if not outcomes_path.exists():
        return []
    if outcomes_path.is_symlink():
        warnings.append("Practitioner outcome log ignored: symlinked path rejected.")
        return []
    try:
        store = ExpertOutcomeStore(base_path=expert_dir.parent)
        canonical_path = store.path_for(expert_name)
        if canonical_path.resolve() != outcomes_path.resolve():
            return []
        outcomes = store.load_all(expert_name)
    except (OutcomeStorageError, ValueError, OSError) as exc:
        warnings.append(f"Practitioner outcomes unavailable: {exc}")
        return []

    superseded_ids = {item.supersedes_outcome_id for item in outcomes if item.supersedes_outcome_id is not None}
    active = [item for item in outcomes if item.outcome_id not in superseded_ids]

    def _rank(item: ExpertOutcome) -> tuple[int, int, str, str]:
        return (
            _RESULT_PRIORITY.get(item.result, 0),
            _overlap_score(tokens, item.decision_summary, item.observation),
            item.observed_at,
            item.outcome_id,
        )

    ranked = sorted(active, key=_rank, reverse=True)[:_MAX_OUTCOMES]
    return [
        {
            "outcome_id": item.outcome_id,
            "decision_id": item.decision_id,
            "result": item.result,
            "decision_summary": _clean_snippet(item.decision_summary, 160),
            "observation": _clean_snippet(item.observation, 180),
            "attested_by": _clean_snippet(item.attested_by, 80),
            "observed_at": item.observed_at,
            "belief_ids": list(item.belief_ids[:4]),
        }
        for item in ranked
    ]


def _load_profile_perspective(
    expert_dir: Path,
    tokens: set[str],
    warnings: list[str],
) -> tuple[list[dict[str, Any]], list[str]]:
    profile_path = expert_dir / "self.json"
    if not profile_path.exists():
        return [], []
    if profile_path.is_symlink():
        warnings.append("Expert self profile ignored: symlinked path rejected.")
        return [], []
    try:
        raw = json.loads(profile_path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return [], []
        profile = ExpertProfile.from_dict(raw)
    except (OSError, ValueError, TypeError) as exc:
        warnings.append(f"Expert self profile unavailable: {exc}")
        return [], []

    shifts_ranked = sorted(
        profile.shifts,
        key=lambda sh: (_overlap_score(tokens, sh.was, sh.now, sh.because), sh.at),
        reverse=True,
    )[:_MAX_SHIFTS]
    shifts = [
        {
            "at": _clean_snippet(sh.at, 40),
            "was": _clean_snippet(sh.was, 140),
            "now": _clean_snippet(sh.now, 140),
            "because": _clean_snippet(sh.because, 160),
            "corpus_fingerprint": _clean_snippet(sh.corpus_fingerprint, 40),
        }
        for sh in shifts_ranked
    ]

    limit_candidates: list[tuple[int, str]] = []
    for item in profile.where_it_is_weak:
        cleaned = _clean_snippet(item, 180)
        if cleaned:
            limit_candidates.append((_overlap_score(tokens, cleaned), f"Weakness: {cleaned}"))
    for item in profile.open_questions:
        cleaned = _clean_snippet(item, 180)
        if cleaned:
            limit_candidates.append((_overlap_score(tokens, cleaned), f"Open question: {cleaned}"))
    limit_candidates.sort(key=lambda row: row[0], reverse=True)
    limits = [row[1] for row in limit_candidates[:_MAX_LIMITS]]
    return shifts, limits


def _edge_neighbors(edges: list[Edge]) -> dict[str, list[tuple[str, Edge]]]:
    adj: dict[str, list[tuple[str, Edge]]] = {}
    ordered = sorted(edges, key=lambda e: (_EDGE_PRIORITY.get(e.edge_type, 0), e.src_id, e.dst_id), reverse=True)
    for edge in ordered:
        adj.setdefault(edge.src_id, []).append((edge.dst_id, edge))
        adj.setdefault(edge.dst_id, []).append((edge.src_id, edge))
    return adj


def _select_seed_beliefs(beliefs: dict[str, Belief], edges: list[Edge], tokens: set[str]) -> list[str]:
    contradiction_nodes = {e.src_id for e in edges if e.edge_type == "contradicts"} | {
        e.dst_id for e in edges if e.edge_type == "contradicts"
    }
    scored: list[tuple[int, int, str]] = []
    for bid, belief in beliefs.items():
        if getattr(belief, "confidence", 0.0) <= 0.0:
            continue
        score = _overlap_score(tokens, belief.claim, belief.domain)
        has_contradiction = 1 if bid in contradiction_nodes else 0
        if score > 0 or has_contradiction or not tokens:
            scored.append((score, has_contradiction, bid))
    scored.sort(key=lambda row: (row[0], row[1], row[2]), reverse=True)
    return [row[2] for row in scored[:4]]


def _load_crux_rows(expert_dir: Path, tokens: set[str], warnings: list[str]) -> list[dict[str, Any]]:
    crux_path = expert_dir / "crux_table.json"
    if not crux_path.exists():
        return []
    if crux_path.is_symlink():
        warnings.append("Crux table ignored: symlinked path rejected.")
        return []
    try:
        raw = json.loads(crux_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        warnings.append(f"Crux table unavailable: {exc}")
        return []
    rows = raw.get("cruxes") if isinstance(raw, dict) else raw
    if not isinstance(rows, list):
        return []
    selected: list[tuple[int, dict[str, Any]]] = []
    for item in rows:
        if not isinstance(item, dict):
            continue
        question = _clean_snippet(item.get("crux_question") or item.get("question") or "", 160)
        option = _clean_snippet(item.get("decision_option") or item.get("option") or "", 100)
        status = _clean_snippet(item.get("status") or item.get("resolution") or "open", 40)
        if not question and not option:
            continue
        selected.append(
            (
                _overlap_score(tokens, question, option),
                {
                    "kind": "crux",
                    "decision_option": option,
                    "crux_question": question,
                    "status": status,
                    "voi": item.get("value_of_information") or item.get("voi"),
                },
            )
        )
    selected.sort(key=lambda row: row[0], reverse=True)
    return [row[1] for row in selected[:_MAX_CRUXES]]


def _load_belief_graph_paths(
    expert_name: str,
    expert_dir: Path,
    tokens: set[str],
    warnings: list[str],
) -> list[dict[str, Any]]:
    beliefs_file = expert_dir / "beliefs" / "beliefs.json"
    items: list[dict[str, Any]] = []
    if beliefs_file.exists():
        if beliefs_file.is_symlink():
            warnings.append("Belief graph ignored: symlinked store rejected.")
        else:
            try:
                store = BeliefStore(expert_name, storage_dir=expert_dir / "beliefs", read_only=True)
                edges = list(store.edges.values())
                seeds = _select_seed_beliefs(store.beliefs, edges, tokens)
                adj = _edge_neighbors(edges)
                seen_edges: set[tuple[str, str, str]] = set()
                queue: deque[tuple[str, int]] = deque((seed, 0) for seed in seeds)
                visited_nodes = set(seeds)
                while queue and len(items) < _MAX_GRAPH_PATHS:
                    node_id, depth = queue.popleft()
                    if depth >= 2:
                        continue
                    for neighbor_id, edge in adj.get(node_id, []):
                        ekey = edge.key()
                        if ekey in seen_edges:
                            continue
                        seen_edges.add(ekey)
                        src = store.beliefs.get(edge.src_id)
                        dst = store.beliefs.get(edge.dst_id)
                        items.append(
                            {
                                "kind": "edge",
                                "hop": depth + 1,
                                "src_id": edge.src_id,
                                "src_claim": _clean_snippet(src.claim if src else edge.src_id, 130),
                                "edge_type": edge.edge_type,
                                "dst_id": edge.dst_id,
                                "dst_claim": _clean_snippet(dst.claim if dst else edge.dst_id, 130),
                                "provenance": _clean_snippet(edge.provenance, 80),
                            }
                        )
                        if len(items) >= _MAX_GRAPH_PATHS:
                            break
                        if neighbor_id not in visited_nodes:
                            visited_nodes.add(neighbor_id)
                            queue.append((neighbor_id, depth + 1))
            except (BeliefStoreError, ValueError, OSError) as exc:
                warnings.append(f"Belief graph unavailable: {exc}")
    items.extend(_load_crux_rows(expert_dir, tokens, warnings))
    return items


def enrich_consult_context(
    context: ConsultContext,
    *,
    expert_dir: Path | None,
    question: str,
) -> ConsultContext:
    """Attach read-only practitioner context layers without modifying disk state."""
    if expert_dir is None or not expert_dir.exists():
        return context
    resolved = Path(expert_dir)
    if resolved.is_symlink():
        context.integrity_warnings.append("Practitioner context directory ignored: symlinked root rejected.")
        return context

    seed_parts = [question, context.orientation]
    for pos in context.positions[:4]:
        seed_parts.extend((pos.question, pos.stance, pos.unresolved_dissent))
    tokens = _query_tokens(" ".join(seed_parts))

    warnings: list[str] = []
    context.practitioner_playbooks = _load_reviewed_playbooks(context.expert_name, resolved, tokens, warnings)
    context.outcome_history = _load_active_outcomes(context.expert_name, resolved, tokens, warnings)
    shifts, limits = _load_profile_perspective(resolved, tokens, warnings)
    context.perspective_history = shifts
    context.self_identified_limits = limits
    context.belief_graph_paths = _load_belief_graph_paths(context.expert_name, resolved, tokens, warnings)
    context.integrity_warnings.extend(warnings)
    return context


def _render_playbooks_section(playbooks: list[dict[str, Any]]) -> str:
    lines = ["Reviewed practitioner playbooks (non-executable reference only):"]
    for pb in playbooks:
        title = pb.get("title") or pb.get("playbook_id") or "playbook"
        pid = pb.get("playbook_id") or ""
        header = f"- {title} [{pid}]" if pid else f"- {title}"
        if pb.get("applicability"):
            header += f": when {pb['applicability']}"
        lines.append(header)
        if pb.get("steps"):
            lines.append("  Steps: " + " -> ".join(pb["steps"]))
        if pb.get("counterexamples"):
            lines.append("  Counterexamples / failure modes: " + "; ".join(pb["counterexamples"]))
        if pb.get("source_refs"):
            lines.append("  Sources: " + ", ".join(pb["source_refs"]))
    return "\n".join(lines)


def _render_outcomes_section(outcomes: list[dict[str, Any]]) -> str:
    lines = ["Episodic outcome history (operator-attested; does not auto-update beliefs):"]
    for item in outcomes:
        result = str(item.get("result") or "unresolved").upper()
        summary = item.get("decision_summary") or item.get("decision_id") or "decision"
        observation = item.get("observation") or ""
        line = f"- [{result}] {summary} -> {observation}"
        meta = [part for part in (item.get("decision_id"), item.get("observed_at")) if part]
        if meta:
            line += f" ({', '.join(meta)})"
        lines.append(line)
        if item.get("attested_by"):
            lines.append(f"  Attested by: {item['attested_by']}")
    return "\n".join(lines)


def _render_perspective_section(context: ConsultContext) -> str:
    lines = ["Perspective shifts and self-identified epistemic limits:"]
    for sh in context.perspective_history:
        at = sh.get("at") or "prior"
        lines.append(f"- Shift ({at}): was '{sh.get('was', '')}' -> now '{sh.get('now', '')}'")
        if sh.get("because"):
            lines.append(f"  Because: {sh['because']}")
    for limit in context.self_identified_limits:
        lines.append(f"- {limit}")
    return "\n".join(lines)


def _render_belief_graph_section(context: ConsultContext) -> str:
    lines = ["Belief graph structure, tensions, and open cruxes:"]
    for item in context.belief_graph_paths:
        kind = item.get("kind")
        if kind == "edge":
            hop = item.get("hop", 1)
            lines.append(
                f"- [hop {hop} {item.get('edge_type', 'link')}] "
                f"{item.get('src_id')}: {item.get('src_claim')} -> "
                f"{item.get('dst_id')}: {item.get('dst_claim')}"
            )
        elif kind == "crux":
            option = item.get("decision_option") or "option"
            question = item.get("crux_question") or ""
            status = item.get("status") or "open"
            lines.append(f"- [crux {status}] {option}: {question}")
    for pos in context.positions:
        dissent = pos.unresolved_dissent.strip()
        if dissent:
            lines.append(
                f"- [unresolved dissent on '{_clean_snippet(pos.question, 90)}'] {_clean_snippet(dissent, 180)}"
            )
    return "\n".join(lines) if len(lines) > 1 else ""


def render_practitioner_sections(context: ConsultContext) -> list[tuple[str, str]]:
    """Return ordered ``(block_key, text)`` sections for non-empty practitioner state."""
    sections: list[tuple[str, str]] = []
    if context.practitioner_playbooks:
        sections.append(("playbooks", _render_playbooks_section(context.practitioner_playbooks)))
    if context.outcome_history:
        sections.append(("outcomes", _render_outcomes_section(context.outcome_history)))
    if context.perspective_history or context.self_identified_limits:
        sections.append(("perspective_shifts", _render_perspective_section(context)))
    graph_block = _render_belief_graph_section(context)
    if graph_block:
        sections.append(("belief_graph", graph_block))
    return sections
