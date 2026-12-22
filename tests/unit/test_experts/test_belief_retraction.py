"""Tests for deterministic $0 ATMS source-retraction blast-radius audit."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from deepr.cli.commands.semantic.experts import expert as expert_cli
from deepr.experts.belief_retraction import (
    RETRACTION_IMPACT_KIND,
    RETRACTION_IMPACT_SCHEMA_VERSION,
    analyze_retraction_impact,
)
from deepr.experts.beliefs import Belief, BeliefStore
from deepr.experts.brief_contracts import ExpertBrief, Position
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.epistemic_independence import analyze_expert_independence
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.profile import ExpertProfile, ExpertStore
from deepr.experts.study_contracts import LensOutcome, StudyFinding, StudyResult
from deepr.mcp.expert_knowledge_tools import check_retraction_impact
from deepr.mcp.security.scoped_keys import (
    ScopedMCPKeyContext,
    authorize_scoped_mcp_budget,
    authorize_scoped_mcp_tool_call,
)
from deepr.mcp.security.tool_allowlist import ResearchMode, ToolAllowlist, ToolCategory


def _snapshot_tree(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file() and not path.name.endswith(".lock")
    }


def _seed_atms_expert(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    name: str = "Atlas",
) -> tuple[ExpertStore, Path, str, str]:
    experts_root = tmp_path / "experts"
    experts_root.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(experts_root))

    store = ExpertStore()
    store.save(ExpertProfile(name=name, domain="Distributed systems", vector_store_id="vs_test"))

    expert_dir = canonical_expert_dir(name)
    corpus = CorpusStore(name, storage_dir=expert_dir / "corpus")
    entry_old, _ = corpus.add(
        "Legacy telemetry showed single-leader leases drift under GC pauses.\n",
        origin_key="https://retracted.example.com/report?utm_source=feed#sec1",
        url="https://retracted.example.com/report?utm_source=feed#sec1",
        publisher="Retracted Labs",
        trust_class="primary",
        fetched_at="2026-01-10T00:00:00+00:00",
    )
    entry_new, _ = corpus.add(
        "Correction notice replacing earlier telemetry report with updated lease measurements.\n",
        origin_key="https://retracted.example.com/report-v2",
        url="https://retracted.example.com/report-v2",
        publisher="Retracted Labs",
        trust_class="primary",
        fetched_at="2026-02-01T00:00:00+00:00",
    )
    corpus.supersede(entry_old.sha256, entry_new.sha256)

    entry_surv, _ = corpus.add(
        "Independent benchmark confirms bounded lease skew with monotonic clocks.\n",
        origin_key="https://independent.example.org/spec",
        url="https://independent.example.org/spec",
        publisher="Independent Spec Group",
        trust_class="primary",
        fetched_at="2026-02-10T00:00:00+00:00",
    )

    belief_store = BeliefStore(name, storage_dir=expert_dir / "beliefs")

    b_direct = Belief(
        id="b_direct",
        claim="Single-leader leases drift past bound under stop-the-world pauses.",
        confidence=0.85,
        domain="consensus",
        evidence_refs=["https://Retracted.example.com/report/#frag"],
        trust_class="primary",
    )
    b_derived = Belief(
        id="b_derived",
        claim="Lease timeouts must exceed worst-case GC pause window.",
        confidence=0.80,
        domain="consensus",
        evidence_refs=[],
        trust_class="primary",
    )
    b_cycle_a = Belief(
        id="b_cycle_a",
        claim="Cycle node A only supported by retracted root and cycle node B.",
        confidence=0.72,
        domain="consensus",
        evidence_refs=[entry_old.sha256],
        trust_class="secondary",
    )
    b_cycle_b = Belief(
        id="b_cycle_b",
        claim="Cycle node B reinforces cycle node A with no surviving external origin.",
        confidence=0.70,
        domain="consensus",
        evidence_refs=[],
        trust_class="secondary",
    )
    b_diamond = Belief(
        id="b_diamond",
        claim="Hybrid clock bounds keep lease skew small unless GC stalls exceed threshold.",
        confidence=0.88,
        domain="consensus",
        evidence_refs=[
            "https://retracted.example.com/report",
            "https://independent.example.org/spec",
        ],
        trust_class="tertiary",
    )
    b_unrelated = Belief(
        id="b_unrelated",
        claim="Raft leader election randomizes election timeouts.",
        confidence=0.92,
        domain="consensus",
        evidence_refs=[entry_surv.sha256],
        trust_class="primary",
    )

    for item in (b_direct, b_derived, b_cycle_a, b_cycle_b, b_diamond, b_unrelated):
        belief_store.add_belief(item, check_conflicts=False, dedup=False)

    # Edge direction conventions from deepr.experts.belief_edges:
    # - derived_from: dst -> src justification (child is src, parent is dst)
    # - supports/enables: src -> dst justification
    belief_store.add_edge("b_derived", "b_direct", "derived_from", provenance="unit:derivation")
    belief_store.add_edge("b_cycle_a", "b_cycle_b", "supports", provenance="unit:cycle")
    belief_store.add_edge("b_cycle_b", "b_cycle_a", "supports", provenance="unit:cycle")
    belief_store.add_edge("b_direct", "b_diamond", "enables", provenance="unit:diamond")
    belief_store.add_edge("b_unrelated", "b_diamond", "supports", provenance="unit:diamond")
    belief_store.add_edge("b_unrelated", "b_direct", "contradicts", provenance="unit:contradiction")

    # Persist noticed findings and hold/current brief backed by old + surviving corpus SHAs.
    noticed_dir = expert_dir / "noticed"
    noticed_dir.mkdir(parents=True, exist_ok=True)
    study = StudyResult(
        expert_name=name,
        outcomes=[
            LensOutcome(
                lens="mechanisms",
                axis="leases",
                status="ok",
                findings=[
                    StudyFinding(
                        lens="mechanisms",
                        axis="leases",
                        kind="observations",
                        title="Retracted telemetry measurement",
                        corpus_shas=[entry_old.sha256],
                        finding_id="mech-1",
                        grounded_anchor_count=1,
                    ),
                    StudyFinding(
                        lens="mechanisms",
                        axis="leases",
                        kind="observations",
                        title="Corroborated lease benchmark",
                        corpus_shas=[entry_old.sha256, entry_surv.sha256],
                        finding_id="mech-2",
                        grounded_anchor_count=2,
                    ),
                    StudyFinding(
                        lens="mechanisms",
                        axis="consensus",
                        kind="observations",
                        title="Surviving Raft spec",
                        corpus_shas=[entry_surv.sha256],
                        finding_id="mech-3",
                        grounded_anchor_count=1,
                    ),
                ],
            )
        ],
    )
    (noticed_dir / "current.json").write_text(json.dumps(study.to_dict()), encoding="utf-8")

    hold_dir = expert_dir / "hold"
    hold_dir.mkdir(parents=True, exist_ok=True)
    brief = ExpertBrief(
        expert_name=name,
        positions=[
            Position(
                question="Does single-leader lease telemetry hold under pauses?",
                stance="Unbounded drift observed in legacy lab telemetry.",
                reasoning="Based directly on mech-1 telemetry.",
                would_change_my_mind="Retraction of the telemetry dataset or replication under fixed GC.",
                supported_by=["mech-1"],
            ),
            Position(
                question="Can hybrid clocks constrain lease skew?",
                stance="Yes, skew stays bounded unless pauses exceed threshold.",
                reasoning="Supported by both legacy telemetry and independent spec.",
                would_change_my_mind="Benchmark showing monotonic skew divergence.",
                supported_by=["mech-2"],
            ),
            Position(
                question="How does Raft avoid split votes?",
                stance="Randomized election timeouts break symmetry.",
                reasoning="Independent specification confirms randomized timeout bounds.",
                would_change_my_mind="Deterministic election protocol proving zero split votes without jitter.",
                supported_by=["mech-3"],
            ),
        ],
    )
    (hold_dir / "current.json").write_text(json.dumps(brief.to_dict()), encoding="utf-8")

    return store, expert_dir, entry_old.sha256, entry_new.sha256


def test_retraction_impact_transitive_cycles_diamond_and_readonly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, expert_dir, old_sha, new_sha = _seed_atms_expert(tmp_path, monkeypatch)
    before = _snapshot_tree(expert_dir)

    report = analyze_retraction_impact(
        "Atlas",
        # Query via canonicalized URL + superseded SHA prefix sweep.
        ["http://retracted.example.com/report#section", new_sha],
        base_path=tmp_path / "experts",
    )

    assert report["schema_version"] == RETRACTION_IMPACT_SCHEMA_VERSION
    assert report["kind"] == RETRACTION_IMPACT_KIND
    assert report["contract"] == {
        "read_only": True,
        "writes_canonical_state": False,
        "semantic_verdict": False,
        "cost_usd": 0.0,
    }
    assert old_sha in report["resolved_retracted_corpus_shas"]
    assert new_sha in report["resolved_retracted_corpus_shas"]

    summary = report["summary"]
    assert summary["total_beliefs"] == 6
    assert summary["retracted_ungrounded_count"] == 4
    assert summary["degraded_partial_support_count"] == 1
    assert summary["unaffected_belief_count"] == 1

    ungrounded_ids = {item["belief_id"]: item for item in report["retracted_ungrounded_beliefs"]}
    assert set(ungrounded_ids) == {"b_direct", "b_derived", "b_cycle_a", "b_cycle_b"}
    assert ungrounded_ids["b_derived"]["dependency_path"] == ["b_direct", "b_derived"]
    assert ungrounded_ids["b_cycle_a"]["surviving_closure_origins"] == []
    assert ungrounded_ids["b_cycle_b"]["surviving_closure_origins"] == []

    # Diamond belief retains independent.example.org via both direct ref and b_unrelated edge,
    # while losing primary/retracted direct origin (independent count 2 -> 1 => ceiling 0.80 -> 0.60).
    assert len(report["degraded_beliefs"]) == 1
    diamond = report["degraded_beliefs"][0]
    assert diamond["belief_id"] == "b_diamond"
    assert diamond["trust_ceiling_before"] == pytest.approx(0.80)
    assert diamond["trust_ceiling_after"] == pytest.approx(0.60)
    assert diamond["trust_ceiling_dropped"] is True
    assert diamond["surviving_closure_origins"]

    # Brief positions mirror finding-level retraction impact cleanly.
    assert summary["retracted_ungrounded_position_count"] == 1
    assert summary["degraded_position_count"] == 1
    assert summary["unaffected_position_count"] == 1
    assert (
        report["retracted_ungrounded_positions"][0]["question"]
        == "Does single-leader lease telemetry hold under pauses?"
    )
    assert report["degraded_positions"][0]["question"] == "Can hybrid clocks constrain lease skew?"

    # Contradiction edge between b_unrelated and retracted b_direct is surfaced.
    assert summary["affected_contradiction_count"] == 1
    edge = report["affected_contradictions"][0]
    assert {edge["src_id"], edge["dst_id"]} == {"b_unrelated", "b_direct"}
    assert set(edge["ungrounded_endpoints"]) == {"b_direct"}

    # Regression check: brief positions + study findings in epistemic_independence use finding_id cleanly.
    indep = analyze_expert_independence(["Atlas"], base_path=tmp_path / "experts")
    assert indep["experts_analyzed"] == ["Atlas"]

    # Strictly read-only: zero byte modifications anywhere under expert_dir.
    assert _snapshot_tree(expert_dir) == before


def test_retraction_impact_cli_and_mcp_and_security_controls(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    store, expert_dir, old_sha, _ = _seed_atms_expert(tmp_path, monkeypatch)
    before = _snapshot_tree(expert_dir)

    runner = CliRunner()
    res_json = runner.invoke(
        expert_cli,
        ["retraction-impact", "Atlas", "--source", old_sha[:12], "--json"],
    )
    assert res_json.exit_code == 0, res_json.output
    payload = json.loads(res_json.output)
    assert payload["summary"]["retracted_ungrounded_count"] == 4
    assert payload["contract"]["cost_usd"] == 0.0

    res_text = runner.invoke(
        expert_cli,
        ["retraction-impact", "Atlas", "--source", "https://retracted.example.com/report"],
    )
    assert res_text.exit_code == 0, res_text.output
    assert "Retraction impact for Atlas:" in res_text.output
    assert "ungrounded_beliefs=4" in res_text.output
    assert "Affected contradiction edges: 1" in res_text.output

    missing_res = runner.invoke(
        expert_cli,
        ["retraction-impact", "NonExistentExpert", "--source", "https://example.com"],
    )
    assert missing_res.exit_code != 0

    invalid_err = asyncio.run(check_retraction_impact(store, expert_name="Atlas", retracted_sources=[]))
    assert invalid_err["error_code"] == "INVALID_REQUEST"
    assert "retracted_sources" in invalid_err["message"]

    missing_err = asyncio.run(
        check_retraction_impact(store, expert_name="NonExistentExpert", retracted_sources=["https://example.com"])
    )
    assert missing_err["error_code"] == "EXPERT_NOT_FOUND"

    mcp_payload = asyncio.run(
        check_retraction_impact(
            store,
            expert_name="Atlas",
            retracted_sources=["https://retracted.example.com/report"],
        )
    )
    assert mcp_payload["summary"]["retracted_ungrounded_count"] == 4

    # Security policy: SENSITIVE category, blocked in READ_ONLY, $0 estimate, expert-scoped.
    allowlist = ToolAllowlist()
    cfg = allowlist.get_tool_config("deepr_check_retraction_impact")
    assert cfg is not None
    assert cfg.category == ToolCategory.SENSITIVE
    assert (
        allowlist.validate_tool_call("deepr_check_retraction_impact", mode=ResearchMode.READ_ONLY)["allowed"] is False
    )
    std_check = allowlist.validate_tool_call(
        "deepr_check_retraction_impact",
        mode=ResearchMode.STANDARD,
    )
    assert std_check["allowed"] is True
    assert std_check["requires_confirmation"] is True

    scoped_ok = ScopedMCPKeyContext(
        key_id="k_atlas",
        mode=ResearchMode.STANDARD,
        expert_allowlist=("Atlas",),
        budget_limit_usd=1.0,
    )
    decision_ok = authorize_scoped_mcp_tool_call(
        scoped_ok,
        "deepr_check_retraction_impact",
        {"expert_name": "Atlas", "retracted_sources": ["https://retracted.example.com/report"], "_approved": True},
        allowlist=allowlist,
    )
    assert decision_ok.allowed is True

    decision_denied = authorize_scoped_mcp_tool_call(
        scoped_ok,
        "deepr_check_retraction_impact",
        {
            "expert_name": "OtherExpert",
            "retracted_sources": ["https://retracted.example.com/report"],
            "_approved": True,
        },
        allowlist=allowlist,
    )
    assert decision_denied.allowed is False
    assert decision_denied.error_code == "EXPERT_SCOPE_DENIED"

    budget_decision = authorize_scoped_mcp_budget(
        scoped_ok,
        "deepr_check_retraction_impact",
        {"expert_name": "Atlas", "retracted_sources": ["https://retracted.example.com/report"]},
        spent_usd=0.0,
        allowlist=allowlist,
    )
    assert budget_decision.allowed is True
    assert budget_decision.estimated_cost_usd == 0.0

    # Zero mutations across CLI and MCP checks.
    assert _snapshot_tree(expert_dir) == before
