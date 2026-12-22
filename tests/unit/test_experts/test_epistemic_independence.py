"""Tests for cross-expert epistemic independence, echo corroboration, and staleness divergence."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from deepr.cli.commands.semantic.experts import expert as expert_cli
from deepr.experts.beliefs import Belief, BeliefStore
from deepr.experts.consult import build_collaboration_contract
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.epistemic_independence import (
    EPISTEMIC_INDEPENDENCE_KIND,
    EPISTEMIC_INDEPENDENCE_SCHEMA_VERSION,
    analyze_expert_independence,
)
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.profile import ExpertProfile, ExpertStore
from deepr.mcp.expert_knowledge_tools import check_expert_independence
from deepr.mcp.security.scoped_keys import (
    ScopedMCPKeyContext,
    authorize_scoped_mcp_tool_call,
    estimate_scoped_mcp_tool_cost,
)
from deepr.mcp.security.tool_allowlist import ResearchMode, ToolAllowlist


def _create_expert(name: str, experts_dir: Path) -> tuple[Path, BeliefStore, CorpusStore]:
    store = ExpertStore(str(experts_dir), create=True)
    profile = ExpertProfile(name=name, description=f"Domain specialist for {name}", vector_store_id="")
    store.save(profile)
    exp_dir = canonical_expert_dir(profile.name, experts_dir)
    beliefs = BeliefStore(profile.name, storage_dir=exp_dir / "beliefs")
    corpus = CorpusStore(profile.name, storage_dir=exp_dir / "corpus", use_index_lock=False)
    return exp_dir, beliefs, corpus


def test_shared_url_origin_detects_echo_corroboration(tmp_path: Path) -> None:
    experts_dir = tmp_path / "data" / "experts"
    _, b_a, _ = _create_expert("Expert Alpha", experts_dir)
    _, b_b, _ = _create_expert("Expert Beta", experts_dir)

    b_a.add_belief(
        Belief(
            id="b-alpha-1",
            claim="Quorum requires odd node counts.",
            confidence=0.85,
            evidence_refs=["https://www.Spec.Example/v1"],
            domain="systems",
        )
    )
    b_b.add_belief(
        Belief(
            id="b-beta-1",
            claim="Odd cluster sizing avoids split-brain.",
            confidence=0.82,
            evidence_refs=["https://spec.example:8443/v2?utm=x"],
            domain="systems",
        )
    )

    report = analyze_expert_independence(["Expert Alpha", "Expert Beta"], base_path=experts_dir)
    assert report["schema_version"] == EPISTEMIC_INDEPENDENCE_SCHEMA_VERSION
    assert report["kind"] == EPISTEMIC_INDEPENDENCE_KIND
    assert report["writes_canonical_state"] is False
    assert report["cost_usd"] == 0.0
    assert report["semantic_verdict"] is False
    assert report["raw_citation_count"] == 2
    assert report["effective_independent_origins"] == 1
    assert report["independence_ratio"] == pytest.approx(0.5)
    assert report["echo_corroboration_origins"] == [
        {"origin": "url:spec.example", "experts": ["Expert Alpha", "Expert Beta"], "count": 2}
    ]
    assert report["pairwise_origin_jaccard"][0]["jaccard"] == pytest.approx(1.0)


def test_staleness_divergence_across_replacement_chain(tmp_path: Path) -> None:
    experts_dir = tmp_path / "data" / "experts"
    _, b_old, corpus_old = _create_expert("Stale Expert", experts_dir)
    _, b_cur, corpus_cur = _create_expert("Current Expert", experts_dir)

    e1, _ = corpus_old.add("Spec v1: timeout=5s", origin_key="local:spec", title="Spec v1")
    e2, _ = corpus_old.add("Spec v2: timeout=10s", origin_key="local:spec", title="Spec v2")
    e3, _ = corpus_old.add("Spec v3: timeout=15s", origin_key="local:spec", title="Spec v3")
    corpus_old.supersede(e1.sha256, e2.sha256)
    corpus_old.supersede(e2.sha256, e3.sha256)

    c_cur_e3, _ = corpus_cur.add("Spec v3: timeout=15s", origin_key="local:spec", title="Spec v3")
    assert c_cur_e3.sha256 == e3.sha256

    b_old.add_belief(
        Belief(
            id="b-old",
            claim="Timeout is 5s.",
            confidence=0.8,
            evidence_refs=[f"sha256:{e1.sha256}"],
            domain="ops",
        )
    )
    b_cur.add_belief(
        Belief(
            id="b-cur",
            claim="Timeout is 15s.",
            confidence=0.9,
            evidence_refs=[f"sha256:{c_cur_e3.sha256}"],
            domain="ops",
        )
    )

    report = analyze_expert_independence(["Stale Expert", "Current Expert"], base_path=experts_dir)
    assert len(report["staleness_divergence_pairs"]) == 1
    div = report["staleness_divergence_pairs"][0]
    assert div["stale_expert"] == "Stale Expert"
    assert div["current_expert"] == "Current Expert"
    assert div["stale_sha"] == e1.sha256
    assert div["active_sha"] == e3.sha256


def test_cli_mcp_and_collaboration_contract_wiring(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path / "data"))
    experts_dir = tmp_path / "data" / "experts"
    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(experts_dir))

    _, b1, _ = _create_expert("Gamma One", experts_dir)
    _, b2, _ = _create_expert("Gamma Two", experts_dir)
    b1.add_belief(Belief(id="g1", claim="Fact 1", confidence=0.8, evidence_refs=["https://alpha.example/doc"]))
    b2.add_belief(Belief(id="g2", claim="Fact 2", confidence=0.8, evidence_refs=["https://beta.example/doc"]))

    runner = CliRunner()
    cli_ok = runner.invoke(expert_cli, ["independence-check", "Gamma One", "Gamma Two", "--json"])
    assert cli_ok.exit_code == 0, cli_ok.output
    cli_data = json.loads(cli_ok.output)
    assert cli_data["raw_citation_count"] == 2
    assert cli_data["effective_independent_origins"] == 2
    assert cli_data["independence_ratio"] == pytest.approx(1.0)

    cli_missing = runner.invoke(expert_cli, ["independence-check", "Gamma One", "Nonexistent Expert"])
    assert cli_missing.exit_code == 2

    mcp_res = asyncio.run(
        check_expert_independence(ExpertStore(str(experts_dir), create=False), experts=["Gamma One", "Gamma Two"])
    )
    assert mcp_res["effective_independent_origins"] == 2
    assert mcp_res["cost_usd"] == 0.0
    assert mcp_res["writes_canonical_state"] is False

    # Security policy: blocked in READ_ONLY, allowed in STANDARD, expert-scoped via 'experts' list.
    ro = ToolAllowlist(mode=ResearchMode.READ_ONLY)
    assert not ro.is_allowed("deepr_check_expert_independence")
    std = ToolAllowlist(mode=ResearchMode.STANDARD)
    assert std.is_allowed("deepr_check_expert_independence")

    context = ScopedMCPKeyContext(
        key_id="gamma-only",
        mode=ResearchMode.STANDARD,
        expert_allowlist=("Gamma One", "Gamma Two"),
    )
    allowed_decision = authorize_scoped_mcp_tool_call(
        context,
        "deepr_check_expert_independence",
        {"experts": ["Gamma One", "Gamma Two"], "_approved": True},
    )
    denied_decision = authorize_scoped_mcp_tool_call(
        context,
        "deepr_check_expert_independence",
        {"experts": ["Gamma One", "Other Expert"], "_approved": True},
    )
    assert allowed_decision.allowed is True
    assert denied_decision.allowed is False
    assert denied_decision.error_code == "EXPERT_SCOPE_DENIED"
    assert (
        estimate_scoped_mcp_tool_cost("deepr_check_expert_independence", {"experts": ["Gamma One", "Gamma Two"]}) == 0.0
    )

    collab = build_collaboration_contract(
        "Compare findings",
        {
            "perspectives": [
                {"expert_name": "Gamma One", "domain": "d1", "confidence": 0.8},
                {"expert_name": "Gamma Two", "domain": "d2", "confidence": 0.8},
            ]
        },
    )
    indep = collab["evidence_packet"]["evidence_independence"]
    assert indep["effective_independent_origins"] == 2
    assert indep["independence_ratio"] == pytest.approx(1.0)
