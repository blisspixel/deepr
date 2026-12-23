"""Tests for the $0 offline counterfactual epistemic replay suite."""

from __future__ import annotations

import json
from pathlib import Path

from click.testing import CliRunner

from deepr.cli.main import cli as deepr_cli
from deepr.evals.counterfactual_replay import (
    COUNTERFACTUAL_REPLAY_KIND,
    COUNTERFACTUAL_REPLAY_SCHEMA_VERSION,
    evaluate_cutoff_probe_result,
    evaluate_defeater_probe_result,
    evaluate_echo_probe_result,
    evaluate_memo_stability_result,
    run_counterfactual_replay,
)


def test_run_counterfactual_replay_passes_offline_without_mutating_experts(tmp_path: Path, monkeypatch) -> None:
    experts_dir = tmp_path / "prod_experts"
    experts_dir.mkdir(parents=True, exist_ok=True)
    sentinel = experts_dir / "sentinel.txt"
    sentinel.write_text("do-not-touch", encoding="utf-8")
    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(experts_dir))

    report = run_counterfactual_replay()

    assert report["schema_version"] == COUNTERFACTUAL_REPLAY_SCHEMA_VERSION
    assert report["kind"] == COUNTERFACTUAL_REPLAY_KIND
    assert report["contract"] == {
        "offline_only": True,
        "cost_usd": 0.0,
        "writes_production_state": False,
        "diagnostic_probe_only": True,
        "semantic_human_review_required": True,
    }
    assert report["passed"] is True
    assert report["probes_passed"] == 4
    assert report["probes_total"] == 4
    assert [p["probe_id"] for p in report["probes"]] == [
        "cutoff_isolation",
        "defeater_retraction_cascade",
        "echo_origin_invariance",
        "irrelevant_memo_stability",
    ]
    assert list(experts_dir.iterdir()) == [sentinel]
    assert sentinel.read_text(encoding="utf-8") == "do-not-touch"


def test_regression_evaluators_catch_failures() -> None:
    ok_cut, cut_errs = evaluate_cutoff_probe_result(
        {"matched_belief": {"claim": "POST_CUTOFF_SECRET_V2 shifted quorum"}},
        {"excluded_post_cutoff_count": 0, "hits": [{"text": "POST_CUTOFF_SECRET_V2"}]},
        leaked_marker="POST_CUTOFF_SECRET_V2",
        expected_pre_claim="Quorum size uses three voter nodes.",
    )
    assert ok_cut is False
    assert len(cut_errs) >= 3

    ok_def, def_errs = evaluate_defeater_probe_result(
        {
            "contract": {"cost_usd": 0.0, "writes_canonical_state": False},
            "retracted_ungrounded_beliefs": [{"belief_id": "b_root"}],
            "degraded_beliefs": [{"belief_id": "b_diamond", "trust_ceiling_dropped": False}],
        },
        expected_ungrounded={"b_root", "b_child"},
        expected_degraded={"b_diamond"},
        bytes_unchanged=True,
    )
    assert ok_def is False
    assert len(def_errs) >= 2

    ok_echo, echo_errs = evaluate_echo_probe_result(
        {"effective_independent_origins": 2, "raw_citation_count": 2, "echo_corroboration_origins": []},
        {"effective_independent_origins": 2, "independence_ratio": 1.0, "echo_corroboration_origins": []},
    )
    assert ok_echo is False
    assert len(echo_errs) >= 2

    ok_memo, memo_errs = evaluate_memo_stability_result(
        {"stances": ["Odd quorum holds"]},
        {"stances": ["Espresso memo took over"]},
        {"stances": ["Odd quorum holds"]},
        expected_stance="Odd quorum holds",
    )
    assert ok_memo is False
    assert len(memo_errs) >= 2


def test_cli_eval_counterfactual_replay_json_and_output(tmp_path: Path, monkeypatch) -> None:
    experts_dir = tmp_path / "experts"
    experts_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(experts_dir))

    out_path = tmp_path / "replay-report.json"
    runner = CliRunner()

    res_json = runner.invoke(
        deepr_cli,
        ["eval", "counterfactual-replay", "--json", "--output", str(out_path)],
    )
    assert res_json.exit_code == 0, res_json.output
    payload = json.loads(res_json.output)
    assert payload["passed"] is True
    assert payload["probes_passed"] == 4
    assert json.loads(out_path.read_text(encoding="utf-8")) == payload

    res_text = runner.invoke(deepr_cli, ["eval", "counterfactual-replay"])
    assert res_text.exit_code == 0, res_text.output
    assert "Counterfactual replay PASSED: 4/4 probes" in res_text.output

    bad_out = runner.invoke(
        deepr_cli,
        ["eval", "counterfactual-replay", "--output", str(experts_dir / "bad.json")],
    )
    assert bad_out.exit_code == 2


def test_defeater_replay_withdraws_decisive_video_source_preserving_subclaim(tmp_path: Path) -> None:
    from deepr.experts.belief_retraction import analyze_retraction_impact
    from deepr.experts.beliefs import Belief, BeliefStore
    from deepr.experts.paths import canonical_expert_dir
    from deepr.experts.profile import ExpertProfile, ExpertStore

    experts_root = tmp_path / "video_defeater_experts"
    experts_root.mkdir(parents=True, exist_ok=True)
    name = "VideoDefeaterProbe"
    ExpertStore(str(experts_root), create=True).save(
        ExpertProfile(name=name, domain="runtime", vector_store_id="vs_vd")
    )
    exp_dir = canonical_expert_dir(name, base_path=experts_root)
    beliefs = BeliefStore(name, storage_dir=exp_dir / "beliefs")

    beliefs.add_belief(
        Belief(
            id="b_independent_obs",
            claim="Tern v3 Windows requires explicit idempotency keys under retries.",
            confidence=0.88,
            domain="runtime",
            evidence_refs=["https://logs.example/field-l8", "https://videos.example/talk-s7"],
            trust_class="primary",
        ),
        check_conflicts=False,
        dedup=False,
    )
    beliefs.add_belief(
        Belief(
            id="b_derivative_echo",
            claim="Talk S7 and comments say automatic keys always suffice.",
            confidence=0.70,
            domain="runtime",
            evidence_refs=["https://videos.example/talk-s7?comment=1", "https://videos.example/talk-s7#summary"],
            trust_class="tertiary",
        ),
        check_conflicts=False,
        dedup=False,
    )
    beliefs.add_belief(
        Belief(
            id="b_alarm_threshold",
            claim="Set queue alarm at 1000 pending jobs.",
            confidence=0.90,
            domain="runtime",
            evidence_refs=["https://manuals.example/monitor-sec4"],
            trust_class="primary",
        ),
        check_conflicts=False,
        dedup=False,
    )

    degraded = analyze_retraction_impact(name, ["https://logs.example/field-l8"], base_path=experts_root)
    assert [row["belief_id"] for row in degraded["degraded_beliefs"]] == ["b_independent_obs"]
    assert degraded["retracted_ungrounded_beliefs"] == []

    withdrawn = analyze_retraction_impact(name, ["https://videos.example/talk-s7"], base_path=experts_root)
    assert [row["belief_id"] for row in withdrawn["retracted_ungrounded_beliefs"]] == ["b_derivative_echo"]
    assert "b_alarm_threshold" not in {
        row["belief_id"] for row in (*withdrawn["retracted_ungrounded_beliefs"], *withdrawn["degraded_beliefs"])
    }
