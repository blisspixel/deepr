"""Acceptance study for cross-project specialist reuse without duplication or leakage (#484)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from deepr.cli.main import cli
from deepr.experts.brief_contracts import ExpertBrief, Position, SettledState
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.cross_project_reuse import (
    CROSS_PROJECT_BRIEF_SCHEMA_VERSION,
    CROSS_PROJECT_COMPARISON_SCHEMA_VERSION,
    CROSS_PROJECT_DISCOVERY_SCHEMA_VERSION,
    ProjectScopeBoundary,
    SpecialistComparisonSide,
    build_scoped_project_brief,
    discover_reusable_specialists,
    evaluate_returning_vs_fresh_study,
)
from deepr.experts.expert_profile_card import ExpertProfile as IdentityCard
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.position_ledger import PositionLedger, PositionVersion
from deepr.experts.profile import ExpertProfile, ExpertStore
from deepr.experts.study_contracts import LensOutcome, StudyFinding, StudyResult
from deepr.mcp.expert_knowledge_tools import discover_domain_specialists, knowledge_tool_dispatch
from deepr.mcp.security.scoped_keys import ScopedMCPKeyContext, authorize_scoped_mcp_tool_call
from deepr.mcp.security.tool_allowlist import ResearchMode, ToolAllowlist
from deepr.utils.atomic_io import atomic_write_json


def _snapshot_tree(root: Path) -> dict[str, str]:
    return {
        str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def _build_synthetic_reuse_fixture(tmp_path: Path) -> tuple[Path, str]:
    experts_root = tmp_path / "experts"
    store = ExpertStore(base_path=str(experts_root))

    expert_name = "Archive Specialist"
    store.save(
        ExpertProfile(
            name=expert_name,
            vector_store_id="",
            domain="Distributed Consensus & Interoperability",
            description="Evidence-grounded protocol compatibility, idempotency, and cross-service handoff specialist.",
            provider="local",
            model="qwen4-local",
            portrait_url="https://example.invalid/quarry.png",
        )
    )
    exp_dir = canonical_expert_dir(expert_name, base_path=experts_root)
    card = IdentityCard(
        expert_name=expert_name,
        chosen_name="Quarry",
        standpoint="Idempotency keys and versioned schema contracts govern safe cross-service handoff.",
        open_questions=["How do stateless retries behave under partial acknowledgement?"],
        where_it_is_weak=["Does not apply unverified rules across unrelated transport topologies."],
    )
    atomic_write_json(exp_dir / "self.json", card.to_dict())

    corpus = CorpusStore(expert_name, storage_dir=exp_dir / "corpus")
    v1_entry, _ = corpus.add(
        "Protocol v1 spec: synchronous ACK waits 15s before client retry without key.",
        origin_key="https://docs.method.example/protocol-v1",
        url="https://docs.method.example/protocol-v1",
        title="Protocol v1 Spec",
        trust_class="primary",
        fetched_at="2026-08-01T10:00:00+00:00",
    )
    v2_entry, _ = corpus.add(
        "Protocol v2 amendment: stateless retries require deterministic idempotency keys.",
        origin_key="https://docs.method.example/protocol-v2",
        url="https://docs.method.example/protocol-v2",
        title="Protocol v2 Amendment",
        trust_class="primary",
        fetched_at="2026-09-10T10:00:00+00:00",
    )
    corpus.supersede(v1_entry.sha256, v2_entry.sha256)

    dissent_entry, _ = corpus.add(
        "Field benchmark dissent: legacy-rpc monolith pools still suffer lock contention under burst retry.",
        origin_key="https://bench.method.example/retry-dissent",
        url="https://bench.method.example/retry-dissent",
        title="Retry Benchmark Dissent",
        trust_class="secondary",
        fetched_at="2026-09-15T10:00:00+00:00",
    )
    private_entry, _ = corpus.add(
        "PRIVATE_PROJECT_A_TOKEN_484 internal cluster db_shard_9 requires sticky cookie override.",
        origin_key="project-a://secrets/runbook",
        url="",
        title="Project A Private Runbook",
        trust_class="tertiary",
        fetched_at="2026-09-20T10:00:00+00:00",
    )

    f_v1 = StudyFinding(
        lens="mechanism",
        axis="interrogation",
        kind="specs",
        title="Protocol v1 baseline",
        finding_id="f-v1",
        grounded_anchor_count=1,
        corpus_shas=[v1_entry.sha256],
        anchors=["synchronous ACK waits 15s"],
    )
    f_v2 = StudyFinding(
        lens="mechanism",
        axis="interrogation",
        kind="specs",
        title="Protocol v2 idempotency",
        finding_id="f-v2",
        grounded_anchor_count=1,
        corpus_shas=[v2_entry.sha256],
        anchors=["stateless retries require deterministic idempotency keys"],
    )
    f_dissent = StudyFinding(
        lens="contention",
        axis="interrogation",
        kind="tensions",
        title="Legacy RPC lock contention rule",
        finding_id="f-dissent",
        grounded_anchor_count=1,
        corpus_shas=[dissent_entry.sha256],
        anchors=["legacy-rpc monolith pools still suffer lock contention"],
    )
    f_private = StudyFinding(
        lens="operational",
        axis="interrogation",
        kind="private",
        title="Project A cookie override PRIVATE_PROJECT_A_TOKEN_484",
        finding_id="f-priv",
        grounded_anchor_count=1,
        corpus_shas=[private_entry.sha256],
        anchors=["PRIVATE_PROJECT_A_TOKEN_484 internal cluster"],
    )

    study = StudyResult(
        expert_name=expert_name,
        started_at="2026-09-21T00:00:00+00:00",
        outcomes=[
            LensOutcome(
                lens="mechanism",
                axis="interrogation",
                status="ok",
                findings=[f_v1, f_v2, f_dissent, f_private],
                corpus_fingerprint="fp-484",
            )
        ],
    )
    atomic_write_json(exp_dir / "noticed/current.json", study.to_dict())

    brief = ExpertBrief(
        expert_name=expert_name,
        orientation="Protocol v2 requires deterministic idempotency keys across stateless service boundaries.",
        state=SettledState(
            settled=["v2 supersedes v1 retry semantics"],
            live=["Evaluate queue backpressure before raising client timeouts"],
            unknown=["No multi-region WAN partition traces retained"],
        ),
        positions=[
            Position(
                question="What guarantees safe stateless client retries across services?",
                stance="Enforce deterministic idempotency keys on every retried mutation.",
                reasoning="Protocol v2 superseded v1's stateless-unkeyed wait window.",
                would_change_my_mind="Audit log shows duplicate side effects with identical idempotency keys.",
                supported_by=["f-v2"],
                unresolved_dissent="Legacy-rpc monolith benchmarks report residual pool lock contention.",
                likelihood="very likely",
                confidence="moderate",
            ),
            Position(
                question="Should legacy-rpc sticky locks be applied on monolith gateways?",
                stance="Apply legacy-rpc connection pinning only on stateful monolith pools.",
                reasoning="Dissent benchmark identifies legacy-rpc contention strictly inside monolith pools.",
                would_change_my_mind="Stateless HTTP/2 event routers show equivalent lock stalls in trace logs.",
                supported_by=["f-dissent"],
                unresolved_dissent="Applies strictly to stateful monoliths, not stateless queues.",
                likelihood="likely",
                confidence="low",
            ),
            Position(
                question="How is Project A shard 9 sticky routing configured?",
                stance="Use PRIVATE_PROJECT_A_TOKEN_484 sticky cookie override.",
                reasoning="Internal Project A runbook configuration.",
                would_change_my_mind="Project A retires shard 9.",
                supported_by=["f-priv"],
                likelihood="almost certain",
                confidence="high",
            ),
        ],
    )
    atomic_write_json(exp_dir / "hold/current.json", brief.to_dict())
    (exp_dir / "knowledge").mkdir(parents=True, exist_ok=True)
    (exp_dir / "knowledge/INDEX.md").write_text("# Knowledge Index\n", encoding="utf-8")

    ledger = PositionLedger(
        expert_name=expert_name,
        versions=[
            PositionVersion(
                thread_id="pos-retry-1",
                version_id="ver-1",
                question="What guarantees safe stateless client retries across services?",
                stance="Wait 15s before retrying client calls.",
                recorded_at="2026-08-01T10:00:00+00:00",
                superseded_at="2026-09-10T10:00:00+00:00",
                superseded_by="ver-2",
                supersession_reason="revised",
                change_reason="Protocol v2 replaced implicit timer retries with explicit idempotency keys.",
                supported_by=["f-v1"],
            )
        ],
    )
    atomic_write_json(exp_dir / "hold/history.json", ledger.to_dict())

    # Add an unrelated specialist that must never be returned on mismatched discovery queries
    store.save(
        ExpertProfile(
            name="Exoplanet Spectroscopy",
            vector_store_id="",
            domain="Observational Astrophysics",
            description="Infrared transit spectroscopy and stellar flare baseline analysis.",
            provider="local",
        )
    )
    return experts_root, expert_name


def test_discovery_matches_substantive_scope_and_abstains_without_autocreate(tmp_path):
    experts_root, expert_name = _build_synthetic_reuse_fixture(tmp_path)
    before = _snapshot_tree(experts_root)

    hit = discover_reusable_specialists("interoperability idempotency", experts_root=experts_root)
    assert hit["schema_version"] == CROSS_PROJECT_DISCOVERY_SCHEMA_VERSION
    assert hit["read_only"] is True
    assert hit["cost_usd"] == 0.0
    assert hit["match_status"] == "matched"
    assert hit["match_count"] == 1
    assert hit["matches"][0]["expert_name"] == expert_name
    assert hit["matches"][0]["chosen_name"] == "Quarry"
    assert hit["matches"][0]["deliverables"]["has_brief"] is True
    assert hit["matches"][0]["deliverables"]["has_wiki"] is True

    # Must not discover solely by name ("Archive") or chosen name ("Quarry") or portrait URL
    by_name_only = discover_reusable_specialists("Quarry", experts_root=experts_root)
    assert by_name_only["match_status"] == "no_relevant_specialist"
    assert by_name_only["auto_created"] is False
    assert by_name_only["selected_unrelated_fallback"] is False
    assert by_name_only["matches"] == []

    unrelated = discover_reusable_specialists("quantum key distribution", experts_root=experts_root)
    assert unrelated["match_status"] == "no_relevant_specialist"
    assert unrelated["matches"] == []
    assert _snapshot_tree(experts_root) == before


def test_cross_project_replay_isolation_no_leak_no_mutation_and_abstention(tmp_path):
    experts_root, expert_name = _build_synthetic_reuse_fixture(tmp_path)
    before = _snapshot_tree(experts_root)

    # Host project_id alone WITHOUT explicit scope authorization MUST abstain
    unauthorized = build_scoped_project_brief(
        expert_name,
        ProjectScopeBoundary(
            project_id="project-b",
            host_id="harness-b",
            question="Can we reuse Protocol v2 retry semantics?",
            scope_authorized=False,
        ),
        experts_root=experts_root,
    )
    assert unauthorized["schema_version"] == CROSS_PROJECT_BRIEF_SCHEMA_VERSION
    assert unauthorized["abstained"] is True
    assert unauthorized["host_project_id_grants_authority"] is False
    assert unauthorized["durable_base_expertise"]["claims"] == []
    assert "PRIVATE_PROJECT_A_TOKEN_484" not in json.dumps(unauthorized)

    boundary_b = ProjectScopeBoundary(
        project_id="project-b",
        host_id="cli-harness",
        question="Can Project B reuse stateless retry guarantees?",
        scope_authorized=True,
        allowed_origins=("docs.method.example", "bench.method.example"),
        private_markers=("PRIVATE_PROJECT_A_TOKEN_484",),
        inapplicable_contexts=("legacy-rpc",),
        temporary_context=("EPHEMERAL_PROJECT_B_NOTE: stateless SQS consumer",),
    )
    outcomes = [{"project_id": "project-a", "outcome": "negative_outcome", "summary": "Retried lock stalled monolith"}]

    caller_one = build_scoped_project_brief(
        expert_name, boundary_b, experts_root=experts_root, episode_outcomes=outcomes
    )
    caller_two = build_scoped_project_brief(
        expert_name,
        ProjectScopeBoundary(
            project_id=boundary_b.project_id,
            host_id="mcp-agent-b",
            question=boundary_b.question,
            scope_authorized=True,
            allowed_origins=boundary_b.allowed_origins,
            private_markers=boundary_b.private_markers,
            inapplicable_contexts=boundary_b.inapplicable_contexts,
            temporary_context=boundary_b.temporary_context,
        ),
        experts_root=experts_root,
        episode_outcomes=outcomes,
    )

    assert caller_one["abstained"] is False
    assert caller_one["stable_expert_id"] == caller_two["stable_expert_id"] == "archive_specialist"
    assert caller_one["chosen_name"] == caller_two["chosen_name"] == "Quarry"
    assert caller_one["request_digest"] == caller_two["request_digest"]
    assert caller_one["handoff_grants_external_write_authority"] is False
    assert caller_one["writes_canonical_state"] is False
    assert caller_one["cost_usd"] == 0.0

    claims = caller_one["durable_base_expertise"]["claims"]
    assert len(claims) == 2
    assert claims[0]["source_version"].startswith("sha256:")
    assert claims[0]["locator"].startswith("https://")
    assert caller_one["durable_base_expertise"]["historical_revisions"][0]["version_id"] == "ver-1"
    assert caller_one["project_interpretations"]["inapplicable_rules"][0]["applicability"] == (
        "do_not_apply_without_reverification"
    )
    assert caller_one["temporary_episode_context"]["persisted"] is False
    assert caller_one["temporary_episode_context"]["retained_in_corpus"] is False
    assert caller_one["temporary_episode_context"]["used_for_training"] is False
    assert caller_one["episode_provenance"][0]["outcome"] == "negative_outcome"

    serialized = json.dumps(caller_one) + json.dumps(caller_two)
    assert "PRIVATE_PROJECT_A_TOKEN_484" not in serialized
    assert "project-a://secrets/runbook" not in serialized
    assert "EPHEMERAL_PROJECT_B_NOTE" not in json.dumps(_snapshot_tree(experts_root))
    assert _snapshot_tree(experts_root) == before


@pytest.mark.asyncio
async def test_cli_and_mcp_discover_and_scoped_key_boundary(tmp_path):
    experts_root, expert_name = _build_synthetic_reuse_fixture(tmp_path)
    before = _snapshot_tree(experts_root)
    runner = CliRunner()

    res_disc = runner.invoke(
        cli, ["expert", "discover", "idempotency protocol", "--experts-root", str(experts_root), "--json"]
    )
    assert res_disc.exit_code == 0, res_disc.output
    assert json.loads(res_disc.output)["matches"][0]["expert_name"] == expert_name

    # Without --authorize-scope, CLI handoff abstains cleanly
    res_unauth = runner.invoke(
        cli,
        [
            "expert",
            "brief-handoff",
            expert_name,
            "--project-id",
            "project-b",
            "--question",
            "Need retry guidance?",
            "--experts-root",
            str(experts_root),
            "--json",
        ],
    )
    assert res_unauth.exit_code == 0, res_unauth.output
    assert json.loads(res_unauth.output)["abstained"] is True

    res_auth = runner.invoke(
        cli,
        [
            "expert",
            "brief-handoff",
            expert_name,
            "--project-id",
            "project-b",
            "--question",
            "Need retry guidance?",
            "--authorize-scope",
            "--allowed-origin",
            "docs.method.example",
            "--private-marker",
            "PRIVATE_PROJECT_A_TOKEN_484",
            "--experts-root",
            str(experts_root),
            "--json",
        ],
    )
    assert res_auth.exit_code == 0, res_auth.output
    auth_payload = json.loads(res_auth.output)
    assert auth_payload["abstained"] is False
    assert "PRIVATE_PROJECT_A_TOKEN_484" not in res_auth.output

    store = ExpertStore(base_path=str(experts_root), create=False)
    mcp_res = await discover_domain_specialists(store, query="interoperability")
    assert mcp_res["match_status"] == "matched"
    assert "deepr_expert_discover" in knowledge_tool_dispatch(store)
    assert not ToolAllowlist(mode=ResearchMode.READ_ONLY).is_allowed("deepr_expert_discover")

    scoped_ctx = ScopedMCPKeyContext(
        key_id="k1",
        mode=ResearchMode.STANDARD,
        expert_allowlist=("Archive Specialist",),
    )
    unconfirmed = authorize_scoped_mcp_tool_call(scoped_ctx, "deepr_expert_discover", {"query": "interoperability"})
    assert unconfirmed.allowed is False
    assert unconfirmed.error_code == "CONFIRMATION_REQUIRED"

    denied = authorize_scoped_mcp_tool_call(
        scoped_ctx, "deepr_expert_discover", {"query": "interoperability", "_approved": True}
    )
    assert denied.allowed is False
    assert denied.error_code == "EXPERT_SCOPE_REQUIRED"

    unscoped_ctx = ScopedMCPKeyContext(key_id="k2", mode=ResearchMode.STANDARD, expert_allowlist=())
    allowed = authorize_scoped_mcp_tool_call(
        unscoped_ctx, "deepr_expert_discover", {"query": "interoperability", "_approved": True}
    )
    assert allowed.allowed is True
    assert _snapshot_tree(experts_root) == before


def test_evaluate_returning_vs_fresh_study_reports_honest_verdicts():
    advantage = evaluate_returning_vs_fresh_study(
        scenario="Protocol v2 reuse across repos",
        returning=SpecialistComparisonSide(
            label="returning",
            retrieved_sources=0,
            distinct_origins=2,
            duplicate_retrievals=0,
            valid_claims=2,
            invalid_or_stale_claims=0,
            decision_changing_misses=0,
            useful_transferable_insights=2,
            negative_outcomes_retained=1,
            setup_effort="low",
            maintenance_effort="low",
            latency_seconds=0.15,
            cost_usd=0.0,
        ),
        fresh=SpecialistComparisonSide(
            label="fresh",
            retrieved_sources=3,
            distinct_origins=2,
            duplicate_retrievals=2,
            valid_claims=2,
            invalid_or_stale_claims=1,
            decision_changing_misses=1,
            useful_transferable_insights=1,
            negative_outcomes_retained=0,
            setup_effort="medium",
            maintenance_effort="none",
            latency_seconds=4.5,
            cost_usd=0.0,
        ),
    )
    assert advantage["schema_version"] == CROSS_PROJECT_COMPARISON_SCHEMA_VERSION
    assert advantage["verdict"] == "returning_advantage"
    assert advantage["deltas"]["source_retrieval_duplication_delta"] == 2

    underperforming = evaluate_returning_vs_fresh_study(
        scenario="Irrelevant expert domain",
        returning=SpecialistComparisonSide(
            label="returning",
            retrieved_sources=0,
            distinct_origins=1,
            duplicate_retrievals=0,
            valid_claims=0,
            invalid_or_stale_claims=1,
            decision_changing_misses=2,
            useful_transferable_insights=0,
            negative_outcomes_retained=0,
            setup_effort="high",
            maintenance_effort="medium",
            latency_seconds=0.3,
            cost_usd=0.0,
        ),
        fresh=SpecialistComparisonSide(
            label="fresh",
            retrieved_sources=2,
            distinct_origins=2,
            duplicate_retrievals=0,
            valid_claims=2,
            invalid_or_stale_claims=0,
            decision_changing_misses=0,
            useful_transferable_insights=2,
            negative_outcomes_retained=0,
            setup_effort="low",
            maintenance_effort="none",
            latency_seconds=2.0,
            cost_usd=0.0,
        ),
    )
    assert underperforming["verdict"] == "underperforming_or_irrelevant"


def test_scoped_brief_study_none_private_markers_and_cli_usage_error(tmp_path):
    from deepr.experts.expert_layout import part_in

    experts_root = tmp_path / "experts"
    store = ExpertStore(base_path=str(experts_root))
    store.save(ExpertProfile(name="Corpus Only", vector_store_id="", domain="Distributed", provider="local"))
    exp_dir = canonical_expert_dir("Corpus Only", base_path=experts_root)
    corpus = CorpusStore("Corpus Only", storage_dir=exp_dir / "corpus")
    entry, _ = corpus.add("Retry spec text.", origin_key="docs.example", title="Spec", url="https://docs.example/1")
    brief_obj = ExpertBrief(
        expert_name="Corpus Only",
        orientation="Safe orientation",
        positions=[
            Position(
                question="Q",
                stance="S",
                reasoning="R",
                would_change_my_mind="SECRET_MARKER triggers leak",
                supported_by=[],
            )
        ],
        state=SettledState(unknown=["Missing SECRET_MARKER log", "Public unknown gap"]),
    )
    atomic_write_json(part_in(exp_dir, "hold_current"), brief_obj.to_dict())

    brief = build_scoped_project_brief(
        "Corpus Only",
        ProjectScopeBoundary(
            project_id="proj-b",
            host_id="cli",
            question="Status?",
            scope_authorized=True,
            private_markers=("SECRET_MARKER",),
        ),
        experts_root=experts_root,
    )
    assert brief["abstained"] is False
    assert "SECRET_MARKER" not in json.dumps(brief)
    assert "Public unknown gap" in brief["missing_evidence"]
    assert entry.sha256

    bad_cli = CliRunner().invoke(cli, ["expert", "discover", "   ", "--experts-root", str(experts_root)])
    assert bad_cli.exit_code == 2
