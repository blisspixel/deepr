"""Reviewed draft-to-canonical TKG belief and edge promotion ($0, preview-first).

Promotes strictly grounded, falsifiable ``ExpertBrief`` positions whose cited
findings resolve to hash-verified retained corpus sources into canonical
``BeliefStore`` beliefs and typed TKG edges (``contradicts`` for unresolved dissent
and ``supports`` for shared verified evidence), keeping ungrounded or unverified
claims excluded and requiring explicit ``apply_tkg_promotion`` confirmation.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from deepr.experts.belief_edges import Edge
from deepr.experts.beliefs import Belief, BeliefStore
from deepr.experts.brief_contracts import ExpertBrief, Position
from deepr.experts.consult_context import load_brief, load_study
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.expert_layout import canonical_expert_dir, part_in
from deepr.experts.study_contracts import StudyResult

TKG_PROMOTION_SCHEMA_VERSION = "deepr-tkg-promotion-v1"

_CONFIDENCE_VALUES = {
    "high": 0.80,
    "moderate": 0.65,
    "low": 0.45,
}
_TRUST_RANK = {
    "tertiary": 1,
    "secondary": 2,
    "primary": 3,
}
_RANK_TO_TRUST = {rank: name for name, rank in _TRUST_RANK.items()}


def _stable_position_id(expert_name: str, question: str) -> str:
    norm = " ".join(question.strip().lower().split())
    digest = hashlib.sha256(f"{expert_name}:{norm}".encode()).hexdigest()[:12]
    return f"brief_{digest}"


def _snippet(value: Any, limit: int = 240) -> str:
    text = " ".join(str(value or "").split())
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


def _collect_finding_verified_shas(
    finding: Any,
    corpus: CorpusStore,
    verified_shas: list[str],
    trust_ranks: list[int],
) -> None:
    for sha in finding.corpus_shas:
        if corpus.read_verified(sha) is None:
            continue
        if sha not in verified_shas:
            verified_shas.append(sha)
        entry = corpus.entries.get(sha)
        if entry is not None:
            trust_ranks.append(_TRUST_RANK.get(entry.trust_class, 1))


def _verified_position_refs(
    position: Position,
    *,
    study: StudyResult | None,
    corpus: CorpusStore | None,
) -> tuple[list[str], str, str]:
    """Return ``(verified_shas, weakest_trust_class, skip_reason)`` for one position."""
    if not position.is_grounded:
        return [], "tertiary", "ungrounded"
    if not position.is_falsifiable:
        return [], "tertiary", "unfalsifiable"
    if study is None or corpus is None:
        return [], "tertiary", "missing_study_or_corpus"

    finding_map = {f.finding_id: f for f in study.findings}
    verified_shas: list[str] = []
    trust_ranks: list[int] = []
    for fid in position.supported_by:
        finding = finding_map.get(fid)
        if finding is not None:
            _collect_finding_verified_shas(finding, corpus, verified_shas, trust_ranks)
    if not verified_shas:
        return [], "tertiary", "unverified_source_bytes"
    weakest_trust = _RANK_TO_TRUST[min(trust_ranks)] if trust_ranks else "tertiary"
    return sorted(verified_shas), weakest_trust, ""


def _load_existing_belief_ids(expert_name: str, expert_dir: Path) -> tuple[set[str], set[tuple[str, str, str]]]:
    beliefs_file = expert_dir / "beliefs" / "beliefs.json"
    if not beliefs_file.exists() or beliefs_file.is_symlink():
        return set(), set()
    store = BeliefStore(expert_name, storage_dir=expert_dir / "beliefs", read_only=True)
    return set(store.beliefs.keys()), set(store.edges.keys())


def _shared_support_edges(
    promoted_refs: dict[str, set[str]],
    existing_edges: set[tuple[str, str, str]],
) -> list[dict[str, Any]]:
    edges: list[dict[str, Any]] = []
    admitted_ids = list(promoted_refs.keys())
    for idx, src_id in enumerate(admitted_ids):
        for dst_id in admitted_ids[idx + 1 :]:
            shared = sorted(promoted_refs[src_id] & promoted_refs[dst_id])
            if shared:
                edges.append(
                    {
                        "src_id": src_id,
                        "dst_id": dst_id,
                        "edge_type": "supports",
                        "provenance": f"shared_corpus_evidence:{shared[0][:12]}",
                        "already_present": Edge(src_id, dst_id, "supports").key() in existing_edges,
                    }
                )
    return edges


def _project_candidates(
    expert_name: str,
    brief: ExpertBrief,
    *,
    study: StudyResult | None,
    corpus: CorpusStore | None,
    existing_beliefs: set[str],
    existing_edges: set[tuple[str, str, str]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, str]]]:
    belief_candidates: list[dict[str, Any]] = []
    edge_candidates: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []
    promoted_refs: dict[str, set[str]] = {}

    for pos in brief.positions:
        verified_shas, trust_class, reason = _verified_position_refs(pos, study=study, corpus=corpus)
        if reason:
            skipped.append({"question": _snippet(pos.question, 140), "reason": reason})
            continue
        bid = _stable_position_id(expert_name, pos.question)
        if bid in promoted_refs:
            continue
        promoted_refs[bid] = set(verified_shas)
        belief_candidates.append(
            {
                "id": bid,
                "claim": f"{_snippet(pos.question, 120)} -> {_snippet(pos.stance, 180)}",
                "confidence": _CONFIDENCE_VALUES.get(pos.confidence, 0.55),
                "trust_class": trust_class,
                "evidence_refs": verified_shas,
                "domain": brief.expert_name,
                "already_present": bid in existing_beliefs,
            }
        )
        dissent = pos.unresolved_dissent.strip()
        if dissent:
            dissent_id = f"{bid}_dissent"
            belief_candidates.append(
                {
                    "id": dissent_id,
                    "claim": f"Unresolved dissent on '{_snippet(pos.question, 100)}': {_snippet(dissent, 180)}",
                    "confidence": 0.45,
                    "trust_class": "secondary",
                    "evidence_refs": verified_shas,
                    "domain": brief.expert_name,
                    "already_present": dissent_id in existing_beliefs,
                }
            )
            edge_candidates.append(
                {
                    "src_id": dissent_id,
                    "dst_id": bid,
                    "edge_type": "contradicts",
                    "provenance": f"brief_dissent:{bid}",
                    "already_present": Edge(dissent_id, bid, "contradicts").key() in existing_edges,
                }
            )

    edge_candidates.extend(_shared_support_edges(promoted_refs, existing_edges))
    return belief_candidates, edge_candidates, skipped


def preview_tkg_promotion(
    expert_name: str,
    *,
    expert_dir: Path | None = None,
) -> dict[str, Any]:
    """Build a deterministic $0 preview of brief positions eligible for TKG promotion."""
    resolved_dir = Path(expert_dir) if expert_dir is not None else canonical_expert_dir(expert_name)
    brief = load_brief(part_in(resolved_dir, "hold_current"))
    study = load_study(part_in(resolved_dir, "noticed"))
    corpus_dir = resolved_dir / "corpus"
    corpus = CorpusStore(expert_name, storage_dir=corpus_dir) if (corpus_dir / "index.jsonl").exists() else None
    existing_beliefs, existing_edges = _load_existing_belief_ids(expert_name, resolved_dir)

    if brief is None:
        return {
            "schema_version": TKG_PROMOTION_SCHEMA_VERSION,
            "expert": expert_name,
            "cost_usd": 0.0,
            "applied": False,
            "status": "no_brief",
            "belief_candidates": [],
            "edge_candidates": [],
            "skipped_positions": [],
        }

    beliefs, edges, skipped = _project_candidates(
        expert_name,
        brief,
        study=study,
        corpus=corpus,
        existing_beliefs=existing_beliefs,
        existing_edges=existing_edges,
    )
    return {
        "schema_version": TKG_PROMOTION_SCHEMA_VERSION,
        "expert": expert_name,
        "cost_usd": 0.0,
        "applied": False,
        "status": "ready" if (beliefs or edges) else "nothing_eligible",
        "belief_candidates": beliefs,
        "edge_candidates": edges,
        "skipped_positions": skipped,
    }


def apply_tkg_promotion(
    expert_name: str,
    *,
    expert_dir: Path | None = None,
    actor: str = "operator",
) -> dict[str, Any]:
    """Explicitly commit eligible grounded brief positions and typed edges to canonical ``BeliefStore``."""
    resolved_dir = Path(expert_dir) if expert_dir is not None else canonical_expert_dir(expert_name)
    preview = preview_tkg_promotion(expert_name, expert_dir=resolved_dir)
    if preview["status"] == "no_brief":
        return {
            **preview,
            "beliefs_added": 0,
            "edges_added": 0,
            "beliefs_skipped_existing": 0,
            "edges_skipped_existing": 0,
        }

    store = BeliefStore(expert_name, storage_dir=resolved_dir / "beliefs")
    beliefs_added = 0
    beliefs_skipped = 0
    edges_added = 0
    edges_skipped = 0

    with store.mutation():
        for cand in preview["belief_candidates"]:
            bid = str(cand["id"])
            if bid in store.beliefs:
                beliefs_skipped += 1
                continue
            belief = Belief(
                id=bid,
                claim=str(cand["claim"]),
                confidence=float(cand["confidence"]),
                trust_class=str(cand["trust_class"]),
                evidence_refs=list(cand["evidence_refs"]),
                domain=str(cand["domain"]),
                source_type="learned",
                grounding_assurance="verified_corpus_hash",
            )
            store.add_belief(
                belief,
                check_conflicts=False,
                dedup=False,
                change_reason=f"Promoted from grounded expert brief ({actor})",
            )
            beliefs_added += 1

        for ecand in preview["edge_candidates"]:
            src = str(ecand["src_id"])
            dst = str(ecand["dst_id"])
            etype = str(ecand["edge_type"])
            key = Edge(src, dst, etype).key()
            if key in store.edges:
                edges_skipped += 1
                continue
            if src in store.beliefs and dst in store.beliefs:
                store.add_edge(src, dst, etype, provenance=str(ecand["provenance"]))
                edges_added += 1

    return {
        **preview,
        "applied": True,
        "status": "applied",
        "beliefs_added": beliefs_added,
        "edges_added": edges_added,
        "beliefs_skipped_existing": beliefs_skipped,
        "edges_skipped_existing": edges_skipped,
    }


__all__ = [
    "TKG_PROMOTION_SCHEMA_VERSION",
    "apply_tkg_promotion",
    "preview_tkg_promotion",
]
