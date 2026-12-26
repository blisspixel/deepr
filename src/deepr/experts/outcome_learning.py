"""Closed outcome-grounded learning loop ($0 deterministic reflection and draft staging).

Turns operator-attested ``failed`` and ``mixed`` outcomes in ``ExpertOutcomeStore``
into structured belief-recalibration alerts, non-executable draft procedural
playbooks (carrying concrete counterexamples), and pending ``ShiftProposal`` records.
Never auto-modifies canonical beliefs, never auto-approves playbooks, and never
substitutes lexical heuristics for human or calibrated model review.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from deepr.experts.beliefs import BeliefStore, BeliefStoreError
from deepr.experts.expert_profile_card import ExpertProfile, stage_shift_proposal
from deepr.experts.outcomes import OUTCOME_RELATIVE_PATH, ExpertOutcome, ExpertOutcomeStore, OutcomeStorageError
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.playbooks import PlaybookError, PlaybookStore, PlaybookUnreadableError

OUTCOME_REFLECTION_SCHEMA_VERSION = "deepr-outcome-reflection-v1"
OUTCOME_STAGE_SCHEMA_VERSION = "deepr-outcome-stage-v1"
_ACTIONABLE_RESULTS = frozenset({"failed", "mixed"})


def _snippet(value: Any, limit: int = 160) -> str:
    text = " ".join(str(value or "").split())
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


def _load_active_outcomes(
    expert_name: str,
    expert_dir: Path,
    *,
    base_path: Path | None,
    warnings: list[str],
) -> list[ExpertOutcome]:
    outcomes_path = expert_dir / OUTCOME_RELATIVE_PATH
    if not outcomes_path.exists():
        return []
    if outcomes_path.is_symlink():
        warnings.append("Outcome log ignored: symlinked path rejected.")
        return []
    store_root = base_path if base_path is not None else expert_dir.parent
    try:
        store = ExpertOutcomeStore(base_path=store_root)
        if store.path_for(expert_name).resolve() != outcomes_path.resolve():
            return []
        outcomes = store.load_all(expert_name)
    except (OutcomeStorageError, ValueError, OSError) as exc:
        warnings.append(f"Outcome history unavailable: {exc}")
        return []

    superseded = {item.supersedes_outcome_id for item in outcomes if item.supersedes_outcome_id is not None}
    return [item for item in outcomes if item.outcome_id not in superseded]


def _collect_belief_alerts(
    expert_name: str,
    expert_dir: Path,
    actionable: list[ExpertOutcome],
    warnings: list[str],
) -> list[dict[str, Any]]:
    beliefs_file = expert_dir / "beliefs" / "beliefs.json"
    if not beliefs_file.exists():
        return []
    if beliefs_file.is_symlink():
        warnings.append("Belief store ignored during outcome reflection: symlinked path rejected.")
        return []
    try:
        store = BeliefStore(expert_name, storage_dir=expert_dir / "beliefs", read_only=True)
    except (BeliefStoreError, ValueError, OSError) as exc:
        warnings.append(f"Belief store unavailable: {exc}")
        return []

    alerts: list[dict[str, Any]] = []
    for outcome in actionable:
        for belief_id in outcome.belief_ids:
            belief = store.beliefs.get(belief_id)
            claim = belief.claim if belief is not None else ""
            confidence = round(belief.get_current_confidence(), 3) if belief is not None else None
            alerts.append(
                {
                    "belief_id": belief_id,
                    "belief_found": belief is not None,
                    "claim": _snippet(claim, 180),
                    "current_confidence": confidence,
                    "outcome_id": outcome.outcome_id,
                    "decision_id": outcome.decision_id,
                    "result": outcome.result,
                    "observation": _snippet(outcome.observation, 180),
                    "recommended_action": "review_or_recalibrate",
                }
            )
    return alerts


def _existing_playbook_keys(
    expert_name: str,
    expert_dir: Path,
    warnings: list[str],
) -> set[tuple[str, str]]:
    path = expert_dir / "playbooks.json"
    if not path.exists():
        return set()
    try:
        items = PlaybookStore(expert_name, directory=expert_dir).list_all()
    except (PlaybookError, PlaybookUnreadableError, ValueError, OSError) as exc:
        warnings.append(f"Playbook store unavailable: {exc}")
        return set()
    return {(" ".join(pb.title.lower().split()), " ".join(pb.applicability.lower().split())) for pb in items}


def _build_playbook_candidates(
    actionable: list[ExpertOutcome],
    existing_keys: set[tuple[str, str]],
) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    seen_keys = set(existing_keys)
    for outcome in actionable:
        title = f"Guard against: {_snippet(outcome.decision_summary, 70)}"
        applicability = (
            f"When facing situations matching {outcome.decision_id}: {_snippet(outcome.decision_summary, 90)}"
        )
        key = (" ".join(title.lower().split()), " ".join(applicability.lower().split()))
        refs = [ref for ref in (*outcome.evidence_refs, *outcome.source_refs) if ref]
        candidates.append(
            {
                "origin_outcome_id": outcome.outcome_id,
                "result": outcome.result,
                "title": title,
                "applicability": applicability,
                "required_inputs": [f"Verification of conditions from {outcome.decision_id}"],
                "steps": [
                    f"Check prior {outcome.result} observation ({outcome.outcome_id}): {_snippet(outcome.observation, 140)}",
                    "Require explicit counterexample verification before repeating this decision path.",
                ],
                "counterexamples": [f"[{outcome.result}] {_snippet(outcome.observation, 180)}"],
                "source_refs": refs[:4] or [outcome.decision_id],
                "already_staged": key in seen_keys,
            }
        )
        seen_keys.add(key)
    return candidates


def _build_shift_candidates(
    expert_dir: Path,
    actionable: list[ExpertOutcome],
    warnings: list[str],
) -> list[dict[str, Any]]:
    profile_path = expert_dir / "self.json"
    if not actionable or not profile_path.exists():
        return []
    if profile_path.is_symlink():
        warnings.append("Expert self profile ignored during outcome reflection: symlinked path rejected.")
        return []
    try:
        raw = json.loads(profile_path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return []
        profile = ExpertProfile.from_dict(raw)
    except (OSError, ValueError, TypeError) as exc:
        warnings.append(f"Expert self profile unavailable: {exc}")
        return []

    if not profile.has_standpoint:
        return []
    lead = actionable[0]
    passages = [f"{item.outcome_id} ({item.result}): {_snippet(item.observation, 140)}" for item in actionable[:3]]
    because = f"Operator-attested {lead.result} outcome ({lead.outcome_id}) challenges unqualified application."
    proposed = f"{_snippet(profile.standpoint, 500)} Qualifier from outcomes: {_snippet(lead.observation, 220)}"
    try:
        proposal = stage_shift_proposal(
            profile,
            at=datetime.now(UTC).date().isoformat(),
            change_kind="substantive_advice",
            proposed_standpoint=proposed,
            supporting_passages=passages,
            uncertainty=f"Pending review against {len(actionable)} failed/mixed outcome(s).",
            because=because,
        )
    except ValueError as exc:
        warnings.append(f"Shift proposal skipped: {exc}")
        return []
    return [proposal.to_dict()]


def build_outcome_reflection(
    expert_name: str,
    *,
    expert_dir: Path | None = None,
    base_path: Path | None = None,
) -> dict[str, Any]:
    """Deterministically analyze active outcomes and propose review-gated artifacts ($0)."""
    resolved_dir = Path(expert_dir) if expert_dir is not None else canonical_expert_dir(expert_name, base_path)
    warnings: list[str] = []
    active = _load_active_outcomes(expert_name, resolved_dir, base_path=base_path, warnings=warnings)
    counts = {
        "active": len(active),
        "failed": sum(1 for item in active if item.result == "failed"),
        "mixed": sum(1 for item in active if item.result == "mixed"),
        "unresolved": sum(1 for item in active if item.result == "unresolved"),
        "succeeded": sum(1 for item in active if item.result == "succeeded"),
    }
    actionable = sorted(
        [item for item in active if item.result in _ACTIONABLE_RESULTS],
        key=lambda item: (0 if item.result == "failed" else 1, item.observed_at, item.outcome_id),
    )

    alerts = _collect_belief_alerts(expert_name, resolved_dir, actionable, warnings)
    existing_keys = _existing_playbook_keys(expert_name, resolved_dir, warnings)
    playbook_candidates = _build_playbook_candidates(actionable, existing_keys)
    shift_candidates = _build_shift_candidates(resolved_dir, actionable, warnings)

    return {
        "schema_version": OUTCOME_REFLECTION_SCHEMA_VERSION,
        "expert": expert_name,
        "contract": {
            "read_only": True,
            "writes_canonical_state": False,
            "cost_usd": 0.0,
            "auto_promotes": False,
            "requires_operator_review": True,
        },
        "counts": counts,
        "actionable_outcome_ids": [item.outcome_id for item in actionable],
        "belief_review_alerts": alerts,
        "playbook_candidates": playbook_candidates,
        "shift_candidates": shift_candidates,
        "warnings": warnings,
    }


def stage_outcome_playbook_drafts(
    expert_name: str,
    reflection: dict[str, Any],
    *,
    expert_dir: Path | None = None,
) -> dict[str, Any]:
    """Explicitly stage draft playbooks proposed by ``build_outcome_reflection`` (never auto-approved)."""
    resolved_dir = Path(expert_dir) if expert_dir is not None else canonical_expert_dir(expert_name)
    store = PlaybookStore(expert_name, directory=resolved_dir)
    staged_ids: list[str] = []
    skipped_duplicates: list[str] = []

    for candidate in reflection.get("playbook_candidates") or ():
        if not isinstance(candidate, dict):
            continue
        try:
            created = store.propose(
                title=str(candidate.get("title") or ""),
                applicability=str(candidate.get("applicability") or ""),
                required_inputs=list(candidate.get("required_inputs") or ()),
                steps=list(candidate.get("steps") or ()),
                counterexamples=list(candidate.get("counterexamples") or ()),
                source_refs=list(candidate.get("source_refs") or ()),
                note=f"Staged from outcome {candidate.get('origin_outcome_id', '')} ({candidate.get('result', '')})",
            )
            staged_ids.append(created.playbook_id)
        except PlaybookError:
            skipped_duplicates.append(str(candidate.get("title") or ""))

    return {
        "schema_version": OUTCOME_STAGE_SCHEMA_VERSION,
        "expert": expert_name,
        "cost_usd": 0.0,
        "staged_status": "draft",
        "requires_operator_approval": True,
        "staged_playbook_ids": staged_ids,
        "skipped_duplicates": skipped_duplicates,
    }


__all__ = [
    "OUTCOME_REFLECTION_SCHEMA_VERSION",
    "OUTCOME_STAGE_SCHEMA_VERSION",
    "build_outcome_reflection",
    "stage_outcome_playbook_drafts",
]
