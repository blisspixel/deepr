"""Tests for crux tables and Value-of-Information inquiry routing ($0)."""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import pytest
from click.testing import CliRunner

from deepr.cli.commands.semantic.experts import expert as expert_cli
from deepr.experts.crux_voi import (
    CRUX_TABLE_KIND,
    CRUX_TABLE_SCHEMA_VERSION,
    CruxAssumption,
    build_crux_table,
    build_crux_table_from_spec,
)
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.profile import ExpertProfile, ExpertStore


def _load_schema() -> dict[str, object]:
    schema_path = Path(__file__).resolve().parents[3] / "docs" / "schemas" / "crux-table-v1.json"
    return json.loads(schema_path.read_text(encoding="utf-8"))


def test_decision_invariant_uncertainty_routes_proceed_with_caveats() -> None:
    assumption = CruxAssumption(
        assumption_id="latency_tail",
        statement="p99 latency drops under batching, but option A still dominates in both worlds.",
        p_true=0.5,
        option_payoffs_if_true={"option_a": 0.90, "option_b": 0.60},
        option_payoffs_if_false={"option_a": 0.80, "option_b": 0.50},
    )

    report = build_crux_table(
        "Atlas",
        "Which replication mode should we deploy?",
        ["option_a", "option_b"],
        [assumption],
        stakes="high",
    )

    assert report["schema_version"] == CRUX_TABLE_SCHEMA_VERSION
    assert report["kind"] == CRUX_TABLE_KIND
    assert report["contract"] == {
        "read_only": True,
        "writes_canonical_state": False,
        "semantic_verdict": False,
        "authorizes_spend": False,
        "cost_usd": 0.0,
    }
    assert report["recommended_route"] == "proceed_with_explicit_caveats"
    assert report["has_decision_flipping_crux"] is False
    assert report["max_evpi"] == 0.0
    assert report["cruxes"][0]["flips_decision"] is False
    assert report["recommended_inquiries"] == []
    jsonschema.validate(instance=report, schema=_load_schema())


def test_decision_flipping_crux_exact_evpi_ranking_and_local_lookup_route() -> None:
    invariant = CruxAssumption(
        assumption_id="c_invariant",
        statement="Cosmetic formatting has zero flip impact.",
        p_true=0.5,
        option_payoffs_if_true={"plan_b": 0.8, "plan_a": 0.5},
        option_payoffs_if_false={"plan_b": 0.7, "plan_a": 0.4},
    )
    # Analytical EVPI check for flipping assumption:
    # EU(plan_a) = 0.6*1.0 + 0.4*0.0 = 0.60
    # EU(plan_b) = 0.6*0.2 + 0.4*0.9 = 0.48
    # Baseline best = plan_a (0.60). With info = 0.6*1.0 + 0.4*0.9 = 0.96. EVPI = 0.36.
    flipping = CruxAssumption(
        assumption_id="c_failover_bug",
        statement="Dual-primary mode suffers split-brain data loss under packet reorder.",
        p_true=0.6,
        option_payoffs_if_true={"plan_a": 1.0, "plan_b": 0.2},
        option_payoffs_if_false={"plan_a": 0.0, "plan_b": 0.9},
        local_lookup_query="split-brain packet reorder dual-primary",
    )

    report = build_crux_table(
        "Atlas",
        "Choose failover architecture",
        ["plan_a", "plan_b"],
        [invariant, flipping],
        stakes="high",
    )

    assert report["recommended_route"] == "abstain_or_gather_targeted_evidence"
    assert report["has_decision_flipping_crux"] is True
    assert report["max_evpi"] == pytest.approx(0.36)
    assert report["cruxes"][0]["assumption_id"] == "c_failover_bug"
    assert report["cruxes"][0]["evpi"] == pytest.approx(0.36)
    assert report["cruxes"][0]["flips_decision"] is True

    inquiries = report["recommended_inquiries"]
    assert len(inquiries) == 1
    assert inquiries[0]["authorizes_spend"] is False
    assert inquiries[0]["cost_usd"] == 0.0
    assert inquiries[0]["command_argv"] == [
        "deepr",
        "expert",
        "consult",
        "Atlas",
        "--local",
        "--allow-corpus-tools",
        "-q",
        "split-brain packet reorder dual-primary",
    ]
    jsonschema.validate(instance=report, schema=_load_schema())


def test_conformal_abstain_all_forces_abstain_under_high_stakes() -> None:
    report = build_crux_table(
        "Atlas",
        "High stakes rollout without flipping assumptions",
        ["opt1", "opt2"],
        [],
        stakes="high",
        conformal_status="abstain_all",
    )
    assert report["recommended_route"] == "abstain_or_gather_targeted_evidence"
    jsonschema.validate(instance=report, schema=_load_schema())


def test_crux_table_validation_errors() -> None:
    valid_a = CruxAssumption(
        assumption_id="a1",
        statement="Valid",
        p_true=0.5,
        option_payoffs_if_true={"o1": 1.0, "o2": 0.5},
        option_payoffs_if_false={"o1": 0.5, "o2": 1.0},
    )
    with pytest.raises(ValueError, match="two unique"):
        build_crux_table("Atlas", "Q", ["only_one"], [valid_a])
    with pytest.raises(ValueError, match="stakes"):
        build_crux_table("Atlas", "Q", ["o1", "o2"], [valid_a], stakes="extreme")
    with pytest.raises(ValueError, match="finite"):
        build_crux_table(
            "Atlas",
            "Q",
            ["o1", "o2"],
            [
                CruxAssumption(
                    assumption_id="nan_p",
                    statement="Bad",
                    p_true=float("nan"),
                    option_payoffs_if_true={"o1": 1.0, "o2": 0.0},
                    option_payoffs_if_false={"o1": 0.0, "o2": 1.0},
                )
            ],
        )
    with pytest.raises(ValueError, match="in \\[0, 1\\]"):
        build_crux_table(
            "Atlas",
            "Q",
            ["o1", "o2"],
            [
                CruxAssumption(
                    assumption_id="oob_p",
                    statement="Bad",
                    p_true=1.5,
                    option_payoffs_if_true={"o1": 1.0, "o2": 0.0},
                    option_payoffs_if_false={"o1": 0.0, "o2": 1.0},
                )
            ],
        )
    with pytest.raises(ValueError, match="missing"):
        build_crux_table(
            "Atlas",
            "Q",
            ["o1", "o2"],
            [
                CruxAssumption(
                    assumption_id="missing_opt",
                    statement="Missing o2",
                    p_true=0.5,
                    option_payoffs_if_true={"o1": 1.0},
                    option_payoffs_if_false={"o1": 0.0, "o2": 1.0},
                )
            ],
        )
    with pytest.raises(ValueError, match="stakes"):
        build_crux_table_from_spec(
            "Atlas",
            {
                "decision_question": "Choose option",
                "options": ["o1", "o2"],
                "stakes": None,
                "assumptions": [],
            },
        )


def test_cli_crux_audit_readonly_and_missing_expert(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    experts_dir = tmp_path / "experts"
    experts_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(experts_dir))

    store = ExpertStore()
    store.save(ExpertProfile(name="Atlas", domain="Distributed systems", vector_store_id="vs_atlas"))
    exp_dir = canonical_expert_dir("Atlas")
    before = {
        path.relative_to(exp_dir).as_posix(): path.read_bytes() for path in sorted(exp_dir.rglob("*")) if path.is_file()
    }

    spec_file = tmp_path / "crux-spec.json"
    spec_file.write_text(
        json.dumps(
            {
                "decision_question": "Adopt Raft pre-vote optimization?",
                "stakes": "high",
                "options": ["enable_prevote", "keep_standard"],
                "assumptions": [
                    {
                        "assumption_id": "partition_churn",
                        "statement": "Asymmetric network partitions trigger disruptive term bumps.",
                        "p_true": 0.65,
                        "option_payoffs_if_true": {"enable_prevote": 0.95, "keep_standard": 0.25},
                        "option_payoffs_if_false": {"enable_prevote": 0.45, "keep_standard": 0.85},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    runner = CliRunner()
    res_json = runner.invoke(expert_cli, ["crux-audit", "Atlas", "--from-file", str(spec_file), "--json"])
    assert res_json.exit_code == 0, res_json.output
    payload = json.loads(res_json.output)
    assert payload["recommended_route"] == "abstain_or_gather_targeted_evidence"
    jsonschema.validate(instance=payload, schema=_load_schema())

    res_text = runner.invoke(expert_cli, ["crux-audit", "Atlas", "--from-file", str(spec_file)])
    assert res_text.exit_code == 0, res_text.output
    assert "Crux audit for Atlas (stakes=high): route=abstain_or_gather_targeted_evidence" in res_text.output
    assert "[FLIP] partition_churn:" in res_text.output

    missing = runner.invoke(expert_cli, ["crux-audit", "MissingExpert", "--from-file", str(spec_file)])
    assert missing.exit_code != 0

    after = {
        path.relative_to(exp_dir).as_posix(): path.read_bytes() for path in sorted(exp_dir.rglob("*")) if path.is_file()
    }
    assert after == before
