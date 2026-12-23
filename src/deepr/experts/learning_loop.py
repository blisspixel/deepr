"""S1-S4 reviewed learning loop helpers and maturity gate report (#419, $0).

Connects existing playbooks (`deepr.experts.playbooks`) and point-in-time
belief/position integrity (#416) into inspectable S1-S4 controls:
- S1: classify upstream change vs unchanged digest vs inaccessible vs weak
  contradiction, surfacing explicit currency gaps and revision conditions.
- S2: link prediction & observation to the exact cutoff context without rewriting
  prior positions or unrelated advice; support justifiable retention.
- S3: enforce STATUS_REVIEWED and counterexample boundaries on procedural reuse;
  playbooks remain non-executable (`executes_code=False`).
- S4/S5: report all 5 maturity gates individually and keep S5 unattended gated.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from typing import Any, Literal

from deepr.experts.playbooks import STATUS_REVIEWED, ProceduralPlaybook

LEARNING_LOOP_SCHEMA_VERSION = "deepr-learning-loop-v1"

UpstreamClass = Literal["changed_relevant", "unchanged_digest", "inaccessible_source", "weak_contradiction"]


@dataclass(frozen=True)
class UpstreamChangeAssessment:
    """S1 classification of one source relative to a dated recommendation."""

    classification: UpstreamClass
    requires_rebrief: bool
    currency_gap: str
    would_change_answer: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def classify_upstream_change(
    *,
    previous_digest: str,
    current_digest: str | None,
    accessible: bool,
    affects_question_scope: bool,
    corroboration_strength: Literal["strong", "moderate", "weak"] = "strong",
    would_change_answer: str,
) -> UpstreamChangeAssessment:
    """S1: distinguish actionable upstream changes from noise and unreachable currency."""
    if not accessible or not (current_digest or "").strip():
        return UpstreamChangeAssessment(
            classification="inaccessible_source",
            requires_rebrief=False,
            currency_gap="Upstream source could not be accessed; currency remains unestablished.",
            would_change_answer=would_change_answer,
        )
    if current_digest.strip() == previous_digest.strip():
        return UpstreamChangeAssessment(
            classification="unchanged_digest",
            requires_rebrief=False,
            currency_gap="Digest unchanged; currency rests on last observation date.",
            would_change_answer=would_change_answer,
        )
    if not affects_question_scope or corroboration_strength == "weak":
        return UpstreamChangeAssessment(
            classification="weak_contradiction",
            requires_rebrief=False,
            currency_gap=(
                "Changed upstream signal is weak or outside question scope; preserve prior decision with caution."
            ),
            would_change_answer=would_change_answer,
        )
    return UpstreamChangeAssessment(
        classification="changed_relevant",
        requires_rebrief=True,
        currency_gap="",
        would_change_answer=would_change_answer,
    )


@dataclass(frozen=True)
class PredictionRecord:
    """S2 prediction linked to exact delivered context digest and cutoff."""

    prediction_id: str
    question: str
    decision_at_cutoff: str
    cutoff_at: str
    delivered_context_sha256: str
    expected_outcome: str
    test_criterion: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def register_prediction(
    *,
    question: str,
    decision_at_cutoff: str,
    cutoff_at: str,
    delivered_context_sha256: str,
    expected_outcome: str,
    test_criterion: str,
) -> PredictionRecord:
    """Create a deterministic prediction bound to its exact delivered cutoff context."""
    digest = hashlib.sha256(
        json.dumps(
            {
                "question": question,
                "decision": decision_at_cutoff,
                "cutoff": cutoff_at,
                "ctx": delivered_context_sha256,
            },
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()[:12]
    return PredictionRecord(
        prediction_id=f"pred_{digest}",
        question=question.strip(),
        decision_at_cutoff=decision_at_cutoff.strip(),
        cutoff_at=cutoff_at.strip(),
        delivered_context_sha256=delivered_context_sha256.strip(),
        expected_outcome=expected_outcome.strip(),
        test_criterion=test_criterion.strip(),
    )


def record_prediction_outcome(
    prediction: PredictionRecord,
    *,
    observed_result: str,
    observed_at: str,
    scoped_correction_sha: str | None,
    retain_original_justified: bool,
    unrelated_positions: Sequence[Mapping[str, Any]] = (),
) -> dict[str, Any]:
    """S2: record outcome against cutoff context, leaving prior & unrelated positions intact."""
    action = "retain_original" if retain_original_justified else "revise_scoped_position"
    return {
        "schema_version": LEARNING_LOOP_SCHEMA_VERSION,
        "prediction": prediction.to_dict(),
        "observed_result": observed_result.strip(),
        "observed_at": observed_at.strip(),
        "scoped_correction_sha": (scoped_correction_sha or "").strip(),
        "action": action,
        "historical_cutoff_preserved": True,
        "unrelated_positions": [dict(pos) for pos in unrelated_positions],
    }


def evaluate_playbook_transfer(
    playbook: ProceduralPlaybook,
    *,
    case_scope: str,
    counterexample_triggered: bool = False,
) -> dict[str, Any]:
    """S3: allow reviewed procedure application only inside scope without counterexamples."""
    scope = case_scope.strip().lower()
    in_scope = bool(scope) and (
        scope in playbook.applicability.lower() or any(word in playbook.applicability.lower() for word in scope.split())
    )
    if playbook.status != STATUS_REVIEWED:
        return {
            "admitted": False,
            "reason": f"playbook_status_{playbook.status}_requires_reviewed",
            "executes_code": False,
            "self_modifying": False,
        }
    if counterexample_triggered:
        return {
            "admitted": False,
            "reason": "counterexample_boundary_triggered",
            "executes_code": False,
            "self_modifying": False,
        }
    if not in_scope:
        return {
            "admitted": False,
            "reason": "outside_reviewed_applicability_scope",
            "executes_code": False,
            "self_modifying": False,
        }
    return {
        "admitted": True,
        "reason": "reviewed_in_scope",
        "playbook_id": playbook.playbook_id,
        "steps": list(playbook.steps),
        "executes_code": False,
        "self_modifying": False,
    }


def build_maturity_gate_report(
    *,
    read_passed: bool,
    learning_passed: bool,
    self_model_passed: bool,
    workspace_passed: bool,
    unattended_passed: bool = False,
    unattended_authorized: bool = False,
    notes: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """S4/S5: report each maturity gate separately and keep unattended S5 gated."""
    unattended_status = "passed" if (unattended_passed and unattended_authorized) else "gated_blocked"
    gates = {
        "read": "passed" if read_passed else "failed",
        "learning": "passed" if learning_passed else "failed",
        "self_model": "passed" if self_model_passed else "failed",
        "workspace": "passed" if workspace_passed else "failed",
        "unattended": unattended_status,
    }
    note_map = dict(notes or {})
    return {
        "schema_version": LEARNING_LOOP_SCHEMA_VERSION,
        "gates": gates,
        "s4_ready": all((read_passed, learning_passed, self_model_passed, workspace_passed)),
        "s5_unattended_gated": not (unattended_passed and unattended_authorized),
        "notes": note_map,
    }
