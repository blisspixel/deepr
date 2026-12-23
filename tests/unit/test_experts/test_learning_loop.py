"""Unit tests for Wave 5 S1-S4 reviewed learning loop controls (#419)."""

from __future__ import annotations

from deepr.experts.learning_loop import (
    build_maturity_gate_report,
    classify_upstream_change,
    evaluate_playbook_transfer,
    record_prediction_outcome,
    register_prediction,
)
from deepr.experts.playbooks import PlaybookStore, load_playbooks


def test_classify_upstream_change_covers_all_four_s1_outcomes():
    changed = classify_upstream_change(
        previous_digest="sha-old",
        current_digest="sha-new",
        accessible=True,
        affects_question_scope=True,
        corroboration_strength="strong",
        would_change_answer="Verified 12 ML/day limit overrides 30 ML/day.",
    )
    assert changed.classification == "changed_relevant"
    assert changed.requires_rebrief is True

    unchanged = classify_upstream_change(
        previous_digest="sha-old",
        current_digest="sha-old",
        accessible=True,
        affects_question_scope=True,
        would_change_answer="New test log contradicting limit.",
    )
    assert unchanged.classification == "unchanged_digest"
    assert unchanged.requires_rebrief is False

    inaccessible = classify_upstream_change(
        previous_digest="sha-old",
        current_digest="",
        accessible=False,
        affects_question_scope=True,
        would_change_answer="Accessible upstream snapshot.",
    )
    assert inaccessible.classification == "inaccessible_source"
    assert "unestablished" in inaccessible.currency_gap

    weak = classify_upstream_change(
        previous_digest="sha-old",
        current_digest="sha-new",
        accessible=True,
        affects_question_scope=True,
        corroboration_strength="weak",
        would_change_answer="Direct independent verification.",
    )
    assert weak.classification == "weak_contradiction"
    assert weak.requires_rebrief is False


def test_record_prediction_outcome_preserves_cutoff_and_unrelated_positions():
    prediction = register_prediction(
        question="Can Windows Tern v3 retry automatically?",
        decision_at_cutoff="Auto-retry allowed under v2 assumptions.",
        cutoff_at="2026-02-01T00:00:00+00:00",
        delivered_context_sha256="c" * 64,
        expected_outcome="Retries stay idempotent without explicit key.",
        test_criterion="Run duplicate POST test against Tern v3 Windows node.",
    )
    unrelated = [{"question": "Queue alarm threshold", "stance": "Set at 1000 pending jobs."}]
    retained = record_prediction_outcome(
        prediction,
        observed_result="Observed test passed under explicit key.",
        observed_at="2026-03-15T00:00:00+00:00",
        scoped_correction_sha=None,
        retain_original_justified=True,
        unrelated_positions=unrelated,
    )
    assert retained["action"] == "retain_original"
    assert retained["historical_cutoff_preserved"] is True
    assert retained["unrelated_positions"] == unrelated

    revised = record_prediction_outcome(
        prediction,
        observed_result="Tern v3 retried without key.",
        observed_at="2026-03-20T00:00:00+00:00",
        scoped_correction_sha="d" * 64,
        retain_original_justified=False,
        unrelated_positions=unrelated,
    )
    assert revised["action"] == "revise_scoped_position"
    assert revised["scoped_correction_sha"] == "d" * 64
    assert revised["unrelated_positions"] == unrelated


def test_playbook_transfer_enforces_reviewed_scope_counterexamples_and_restart(tmp_path):
    expert_dir = tmp_path / "expert"
    store = PlaybookStore("Systems", directory=expert_dir)
    draft = store.propose(
        title="Check Windows key retry",
        applicability="Windows Tern v3 retry checks",
        steps=["Inspect Tern client version.", "Require explicit idempotency key on retries."],
        counterexamples=["Queue alarm threshold configuration"],
    )
    draft_eval = evaluate_playbook_transfer(draft, case_scope="Windows Tern v3 retry checks")
    assert draft_eval["admitted"] is False
    assert draft_eval["reason"] == "playbook_status_draft_requires_reviewed"

    reviewed = store.approve(draft.playbook_id, review_note="owner reviewed")
    reloaded = load_playbooks("Systems", directory=expert_dir)[0]
    assert reloaded.playbook_id == reviewed.playbook_id

    admitted = evaluate_playbook_transfer(reloaded, case_scope="Windows Tern v3 retry checks")
    assert admitted["admitted"] is True
    assert admitted["executes_code"] is False
    assert admitted["self_modifying"] is False

    misuse = evaluate_playbook_transfer(
        reloaded, case_scope="Windows Tern v3 retry checks", counterexample_triggered=True
    )
    assert misuse["admitted"] is False
    assert misuse["reason"] == "counterexample_boundary_triggered"

    out_of_scope = evaluate_playbook_transfer(reloaded, case_scope="Billing ledger tax")
    assert out_of_scope["admitted"] is False
    assert out_of_scope["reason"] == "outside_reviewed_applicability_scope"

    store.deprecate(draft.playbook_id, reason="Superseded by v4 client.")
    reloaded_after_dep = load_playbooks("Systems", directory=expert_dir)[0]
    dep_eval = evaluate_playbook_transfer(reloaded_after_dep, case_scope="Windows Tern v3 retry checks")
    assert dep_eval["admitted"] is False
    assert dep_eval["reason"] == "playbook_status_deprecated_requires_reviewed"


def test_maturity_gate_report_keeps_s5_unattended_gated():
    report = build_maturity_gate_report(
        read_passed=True,
        learning_passed=True,
        self_model_passed=True,
        workspace_passed=True,
        unattended_passed=True,
        unattended_authorized=False,
        notes={"unattended": "Waiting on explicit owner signoff."},
    )
    assert report["s4_ready"] is True
    assert report["s5_unattended_gated"] is True
    assert report["gates"]["unattended"] == "gated_blocked"
    assert report["gates"]["learning"] == "passed"
