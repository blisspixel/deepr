"""Legacy hash-only TKG diagnostics. Canonical promotion is held pending reviewed admission."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from deepr.experts.beliefs import BeliefStore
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
        entry = corpus.entries.get(sha)
        if entry is None or not entry.is_active or corpus.read_verified(sha) is None:
            continue
        if sha not in verified_shas:
            verified_shas.append(sha)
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
    if len(finding_map) != len(study.findings):
        return [], "tertiary", "ambiguous_finding_ids"
    verified_shas: list[str] = []
    trust_ranks: list[int] = []
    for fid in position.supported_by:
        finding = finding_map.get(fid)
        if finding is None:
            return [], "tertiary", "unknown_finding"
        finding_shas: list[str] = []
        _collect_finding_verified_shas(finding, corpus, finding_shas, trust_ranks)
        if (
            not finding.is_grounded
            or not finding.corpus_shas
            or any(sha not in finding_shas for sha in finding.corpus_shas)
        ):
            return [], "tertiary", "unverified_source_bytes"
        verified_shas.extend(sha for sha in finding_shas if sha not in verified_shas)
    if not verified_shas:
        return [], "tertiary", "unverified_source_bytes"
    weakest_trust = _RANK_TO_TRUST[min(trust_ranks)] if trust_ranks else "tertiary"
    return sorted(verified_shas), weakest_trust, ""


def _load_existing_belief_ids(expert_name: str, expert_dir: Path) -> tuple[set[str], dict[str, Any]]:
    beliefs_file = expert_dir / "beliefs" / "beliefs.json"
    if not beliefs_file.exists() or beliefs_file.is_symlink():
        return set(), {"belief_ids_with_hash_only_label": [], "edges_with_legacy_observation_count": 0}
    store = BeliefStore(expert_name, storage_dir=expert_dir / "beliefs", read_only=True)
    # Report only directly recognizable legacy provenance; do not reclassify or edit state.
    legacy = sorted(
        bid
        for bid, belief in store.beliefs.items()
        if bid.startswith("brief_") and belief.grounding_assurance == "verified_corpus_hash"
    )
    edges = sum(
        any(
            isinstance(value, str) and value.startswith(("shared_corpus_evidence:", "brief_dissent:"))
            for value in edge.provenance
        )
        for edge in store.edges.values()
    )
    return set(store.beliefs), {"belief_ids_with_hash_only_label": legacy, "edges_with_legacy_observation_count": edges}


def _project_candidates(
    expert_name: str,
    brief: ExpertBrief,
    *,
    study: StudyResult | None,
    corpus: CorpusStore | None,
    existing_beliefs: set[str],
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
                "unresolved_dissent": pos.unresolved_dissent,
                "already_present": bid in existing_beliefs,
            }
        )
    # Shared source identity is not a semantic support relation.
    return belief_candidates, edge_candidates, skipped


def preview_tkg_promotion(
    expert_name: str,
    *,
    expert_dir: Path | None = None,
) -> dict[str, Any]:
    """Legacy unreviewed diagnostic only; not admission or semantic authority."""
    resolved_dir = Path(expert_dir) if expert_dir is not None else canonical_expert_dir(expert_name)
    brief = load_brief(part_in(resolved_dir, "hold_current"))
    study = load_study(part_in(resolved_dir, "noticed"))
    corpus_dir = resolved_dir / "corpus"
    corpus = (
        CorpusStore(expert_name, storage_dir=corpus_dir, use_index_lock=False)
        if (corpus_dir / "index.jsonl").exists()
        else None
    )
    existing_beliefs, legacy = _load_existing_belief_ids(expert_name, resolved_dir)

    if brief is None:
        return {
            "schema_version": TKG_PROMOTION_SCHEMA_VERSION,
            "expert": expert_name,
            "cost_usd": 0.0,
            "applied": False,
            "semantic_reviewed": False,
            "apply_supported": False,
            "legacy_hash_only_provenance": legacy,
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
    )
    return {
        "schema_version": TKG_PROMOTION_SCHEMA_VERSION,
        "expert": expert_name,
        "cost_usd": 0.0,
        "applied": False,
        "semantic_reviewed": False,
        "apply_supported": False,
        "legacy_hash_only_provenance": legacy,
        "status": "review_required" if beliefs else "nothing_eligible",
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
    """Hold the legacy mutation path until a reviewed admission is implemented.

    The original arguments remain accepted for compatibility but are not proof
    of semantic review or authority. No preview, store or filesystem access.
    """
    return {
        "schema_version": TKG_PROMOTION_SCHEMA_VERSION,
        "expert": expert_name,
        "cost_usd": 0.0,
        "applied": False,
        "status": "review_required",
        "semantic_reviewed": False,
        "apply_supported": False,
        "belief_candidates": [],
        "edge_candidates": [],
        "skipped_positions": [],
        "beliefs_added": 0,
        "edges_added": 0,
        "beliefs_skipped_existing": 0,
        "edges_skipped_existing": 0,
    }


__all__ = [
    "TKG_PROMOTION_SCHEMA_VERSION",
    "apply_tkg_promotion",
    "preview_tkg_promotion",
]
