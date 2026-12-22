"""Read-only next-action guidance for one expert.

This module turns existing structural evidence into a short operator plan. It
does not judge semantic quality or claim that an expert has reached a maturity
level. Human review and calibrated evals remain the authority for meaning.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from deepr.core.contracts import ExpertManifest
    from deepr.experts.loop_runs import ExpertLoopRun
    from deepr.experts.profile import ExpertProfile

EXPERT_NEXT_SCHEMA_VERSION = "deepr-expert-next-v1"
EXPERT_NEXT_KIND = "deepr.expert.next"


def _status_value(value: object) -> str:
    raw = getattr(value, "value", value)
    return str(raw or "")


def formation_next_action(name: str, *, has_sources: bool, formation: dict[str, Any] | None = None) -> dict[str, Any]:
    """One formation-first action, shared by status, health and next."""
    attempt = (formation or {}).get("study_attempt") or {}
    totals = attempt.get("totals") or {}
    reason = "The expert has no completed research foundation."
    if attempt:
        reason = (
            f"Study ran with {attempt.get('model') or 'unrecorded model'}: "
            f"{totals.get('grounded_findings', 0)} of {totals.get('findings', 0)} findings anchored. "
            "Formation is incomplete; retained work is available for retry."
        )
    argv = ["deepr", "expert", "build", name]
    if has_sources:
        argv.append("--no-discovery")
    return _action(
        "complete_formation", priority=0, title="Complete the research foundation", reason=reason, command_argv=[argv]
    )


def _action(
    action_id: str,
    *,
    priority: int,
    title: str,
    reason: str,
    command_argv: list[list[str]],
) -> dict[str, Any]:
    return {
        "id": action_id,
        "priority": priority,
        "title": title,
        "reason": reason,
        "command_argv": [list(argv) for argv in command_argv],
    }


def _learning_evidence(loop_runs: Iterable[ExpertLoopRun]) -> dict[str, Any]:
    runs = list(loop_runs)
    completed = [run for run in runs if _status_value(run.status) == "completed"]
    failed = [run for run in runs if _status_value(run.status) == "failed"]
    waiting = [run for run in runs if _status_value(run.status) == "waiting"]
    verified_improvements = [
        run
        for run in completed
        if int(run.accepted_changes) > 0
        and (
            _status_value(run.stop_reason) == "verifier_passed"
            or str(run.verifier_outcome).lower() in {"passed", "supported", "verified"}
        )
    ]
    latest = runs[0] if runs else None
    return {
        "run_count": len(runs),
        "completed_count": len(completed),
        "failed_count": len(failed),
        "waiting_count": len(waiting),
        "verified_improvement_count": len(verified_improvements),
        "latest_status": _status_value(latest.status) if latest is not None else "none",
        "latest_stop_reason": _status_value(latest.stop_reason) if latest is not None else "",
    }


def _operational_stage(*, claim_count: int, freshness_status: str, learning: dict[str, Any]) -> str:
    if claim_count == 0:
        return "foundation"
    if freshness_status in {"stale", "incomplete"} or learning["latest_status"] == "failed":
        return "recovery"
    if learning["verified_improvement_count"] == 0:
        return "learning"
    return "maintenance"


def _lint_next_actions(name: str, lint_summary: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not isinstance(lint_summary, dict):
        return []
    lint_errors = int(lint_summary.get("error", 0) or 0)
    lint_warnings = int(lint_summary.get("warning", 0) or 0)
    if lint_errors <= 0 and lint_warnings <= 0:
        return []
    return [
        _action(
            "inspect_lint_findings",
            priority=2 if lint_errors > 0 else 3,
            title="Inspect structural and provenance lint findings",
            reason=(
                f"Knowledge lint reported {lint_errors} error(s) and {lint_warnings} warning(s) "
                "needing operator review."
            ),
            command_argv=[["deepr", "expert", "lint", name]],
        )
    ]


def _calibration_next_actions(name: str, calibration_summary: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not isinstance(calibration_summary, dict):
        return []
    actions: list[dict[str, Any]] = []
    regime = str(calibration_summary.get("murphy_regime") or "").strip()
    conformal = calibration_summary.get("conformal_abstention")
    conformal_status = str(conformal.get("guarantee_status") or "").strip() if isinstance(conformal, dict) else ""
    threshold = conformal.get("recommended_threshold") if isinstance(conformal, dict) else None

    if regime == "miscalibrated_high_reliability_error":
        threshold_note = f" Conformal threshold={threshold}." if threshold is not None else ""
        actions.append(
            _action(
                "recalibrate_confidence_bounds",
                priority=2,
                title="Recalibrate extraction confidence thresholds",
                reason=(
                    "Murphy decomposition reports high reliability error; confidence ratings are misaligned "
                    f"with observed grounding.{threshold_note}"
                ),
                command_argv=[["deepr", "eval", "calibrate", name], ["deepr", "expert", "health", name]],
            )
        )
    elif regime == "low_discrimination_low_resolution":
        actions.append(
            _action(
                "improve_evidence_discrimination",
                priority=2,
                title="Strengthen source diversity and discrimination",
                reason=(
                    "Murphy decomposition reports low resolution; confidence scores poorly separate grounded from "
                    "ungrounded claims."
                ),
                command_argv=[["deepr", "expert", "independence-check", name], ["deepr", "eval", "continuity", name]],
            )
        )

    if conformal_status == "abstain_all":
        actions.append(
            _action(
                "review_abstention_gate",
                priority=2,
                title="Review split-conformal abstention boundary",
                reason=(
                    "No confidence cutoff satisfies the finite-sample Clopper-Pearson error bound; abstain or add "
                    "verified evidence before relying on high-confidence claims."
                ),
                command_argv=[["deepr", "expert", "health", name], ["deepr", "expert", "contested", name]],
            )
        )
    return actions


def _prioritize_actions(
    actions: list[dict[str, Any]],
    *,
    name: str,
    needs_formation: bool,
    has_sources: bool,
    formation: dict[str, Any] | None,
    max_actions: int,
) -> list[dict[str, Any]]:
    """A missing foundation must precede every maintenance suggestion."""
    if needs_formation:
        return [formation_next_action(name, has_sources=has_sources, formation=formation)]
    return sorted(actions, key=lambda item: (int(item["priority"]), str(item["id"])))[:max_actions]


def _build_next_evidence(
    manifest: ExpertManifest,
    *,
    freshness_status: str,
    active_contradictions: int,
    has_attested_blueprint: bool,
    learning: dict[str, Any],
    calibration_summary: dict[str, Any] | None,
) -> dict[str, Any]:
    evidence: dict[str, Any] = {
        "claim_count": manifest.claim_count,
        "open_gap_count": manifest.open_gap_count,
        "avg_confidence": round(float(manifest.avg_confidence), 3),
        "freshness_status": freshness_status,
        "active_contradiction_claim_count": active_contradictions,
        "operator_attested_blueprint": has_attested_blueprint,
        "learning_loops": learning,
    }
    if isinstance(calibration_summary, dict):
        evidence["calibration"] = dict(calibration_summary)
    return evidence


def build_expert_next_actions(
    profile: ExpertProfile,
    manifest: ExpertManifest,
    *,
    loop_runs: Iterable[ExpertLoopRun] = (),
    max_actions: int = 3,
    has_attested_blueprint: bool,
    formation: dict[str, Any] | None = None,
    needs_formation: bool = False,
    has_sources: bool = False,
    lint_summary: dict[str, Any] | None = None,
    calibration_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build deterministic, read-only guidance from current expert evidence."""
    if max_actions < 1:
        raise ValueError("max_actions must be positive")

    name = profile.name
    domain = profile.domain or manifest.domain or profile.name
    freshness = profile.get_freshness_status()
    freshness_status = str(freshness.get("status", "unknown"))
    active_contradictions = sum(1 for claim in manifest.claims if claim.contradicts)
    learning = _learning_evidence(loop_runs)

    stage = _operational_stage(
        claim_count=manifest.claim_count,
        freshness_status=freshness_status,
        learning=learning,
    )

    actions: list[dict[str, Any]] = []
    if not has_attested_blueprint:
        actions.append(
            _action(
                "define_expert_purpose",
                priority=1,
                title="Define the expert's purpose and acceptance cases",
                reason="No operator-attested blueprint states which decisions this expert exists to improve.",
                command_argv=[
                    [
                        "deepr",
                        "expert",
                        "blueprint",
                        name,
                        "--template",
                        "--output",
                        "expert-blueprint.json",
                    ]
                ],
            )
        )
    if manifest.claim_count == 0:
        actions.append(
            _action(
                "seed_verified_knowledge",
                priority=1,
                title="Seed a verified knowledge foundation",
                reason="The expert has no canonical claims, so later reflection and recall have no grounded base.",
                command_argv=[
                    ["deepr", "expert", "subscribe", name, domain],
                    [
                        "deepr",
                        "capacity",
                        "next",
                        "--task-class",
                        "sync",
                        "--context-mode",
                        "fresh",
                        "--expert",
                        name,
                        "--scheduled",
                    ],
                    [
                        "deepr",
                        "expert",
                        "sync",
                        name,
                        "--scheduled",
                        "--fresh-context",
                        "--compile-claims",
                        "-y",
                    ],
                ],
            )
        )
    elif freshness_status in {"aging", "stale", "incomplete"}:
        actions.append(
            _action(
                "refresh_knowledge",
                priority=1 if freshness_status in {"stale", "incomplete"} else 2,
                title="Refresh changed source material",
                reason=f"Freshness is {freshness_status}; refresh before relying on old context for new decisions.",
                command_argv=[
                    [
                        "deepr",
                        "capacity",
                        "next",
                        "--task-class",
                        "sync",
                        "--context-mode",
                        "fresh",
                        "--expert",
                        name,
                        "--scheduled",
                    ],
                    [
                        "deepr",
                        "expert",
                        "sync",
                        name,
                        "--scheduled",
                        "--fresh-context",
                        "--compile-claims",
                        "-y",
                    ],
                ],
            )
        )

    if learning["latest_status"] in {"failed", "waiting"}:
        actions.append(
            _action(
                "inspect_loop_blockers",
                priority=1,
                title="Inspect blocked or failed learning loops",
                reason="A failed or waiting loop should be resolved before adding more unattended work.",
                command_argv=[["deepr", "expert", "loop-status", name, "--json"]],
            )
        )

    if manifest.open_gap_count:
        actions.append(
            _action(
                "route_high_value_gaps",
                priority=2,
                title="Route the highest-value open gaps",
                reason=f"The expert has {manifest.open_gap_count} open gap(s) that limit useful coverage.",
                command_argv=[["deepr", "expert", "route-gaps", name, "--execute", "--scheduled", "--top", "3"]],
            )
        )

    if active_contradictions:
        actions.append(
            _action(
                "review_contradictions",
                priority=2,
                title="Review contested beliefs before synthesis",
                reason=f"The manifest contains {active_contradictions} claim(s) with active contradictions.",
                command_argv=[["deepr", "expert", "contested", name]],
            )
        )

    actions.extend(_lint_next_actions(name, lint_summary))
    actions.extend(_calibration_next_actions(name, calibration_summary))

    if manifest.claim_count and learning["verified_improvement_count"] == 0:
        actions.append(
            _action(
                "establish_learning_evidence",
                priority=3,
                title="Establish a measured learning baseline",
                reason="No completed loop currently proves a verifier-passed accepted change.",
                command_argv=[
                    ["deepr", "eval", "continuity", name],
                    ["deepr", "expert", "monitor", name, "--json"],
                ],
            )
        )

    if not actions:
        actions.extend(
            [
                _action(
                    "review_metacognition",
                    priority=3,
                    title="Review the learning strategy",
                    reason="Core structural signals are healthy; inspect measured traces before changing policy.",
                    command_argv=[["deepr", "expert", "monitor", name, "--json"]],
                ),
                _action(
                    "refresh_derived_orientation",
                    priority=4,
                    title="Refresh the derived expert orientation",
                    reason="Keep the human and host-agent memory card aligned with canonical state.",
                    command_argv=[["deepr", "expert", "memory-card", name, "--write"]],
                ),
            ]
        )

    ordered_actions = _prioritize_actions(
        actions,
        name=name,
        needs_formation=needs_formation,
        has_sources=has_sources,
        formation=formation,
        max_actions=max_actions,
    )
    evidence = _build_next_evidence(
        manifest,
        freshness_status=freshness_status,
        active_contradictions=active_contradictions,
        has_attested_blueprint=has_attested_blueprint,
        learning=learning,
        calibration_summary=calibration_summary,
    )

    return {
        "schema_version": EXPERT_NEXT_SCHEMA_VERSION,
        "kind": EXPERT_NEXT_KIND,
        "contract": {
            "read_only": True,
            "cost_usd": 0.0,
            "structural_signals_only": True,
            "semantic_maturity_verdict": False,
            "default_policy_change_allowed": False,
        },
        "expert": {"name": name, "domain": domain},
        "stage": stage,
        "evidence": evidence,
        "next_actions": ordered_actions,
        "limitations": [
            "This report measures structural evidence, not answer quality or semantic maturity.",
            "Human or calibrated-model evaluation must judge whether a perspective actually improved.",
        ],
    }


__all__ = [
    "EXPERT_NEXT_KIND",
    "EXPERT_NEXT_SCHEMA_VERSION",
    "build_expert_next_actions",
]
