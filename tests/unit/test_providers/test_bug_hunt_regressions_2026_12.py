"""Regression tests for the 2026-12-14 bug hunt, model currency, and #388 fixes."""

from __future__ import annotations

import importlib.util
import math
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from deepr.backends import admission, capacity, selection, waterfall
from deepr.core.costs import CostController
from deepr.core.jobs import JobManager, JobRecord
from deepr.core.research import _provider_identity
from deepr.experts.beliefs import Belief, BeliefStore
from deepr.experts.brief import assemble_brief
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.graph_commit_apply import _edge_already_applied
from deepr.experts.perspective import what_changed
from deepr.experts.position_ledger import PositionLedger, record_brief
from deepr.experts.temporal import TemporalState
from deepr.experts.temporal_knowledge import TemporalKnowledgeTracker
from deepr.mcp.request_context import MCPRequestIdentity
from deepr.mcp.security.scoped_keys import ResearchMode, ScopedMCPKeyStore
from deepr.mcp.subscriptions_listen import open_listen_session
from deepr.mcp.tasks_protocol import AdmittedTaskSubmission, maybe_dispatch_task_tool_call
from deepr.mcp.tasks_store import MCPTaskStore
from deepr.providers.anthropic_provider import AnthropicProvider
from deepr.providers.azure_foundry_provider import AzureFoundryProvider
from deepr.providers.base import UsageStats
from deepr.providers.gemini_provider import GeminiProvider, _FallbackGenerateContentConfig, _FallbackThinkingConfig
from deepr.providers.grok_provider import GrokProvider
from deepr.providers.openai_params import accepts_sampling_params
from deepr.providers.openrouter_completion import build_openrouter_completion_request
from deepr.providers.registry_pricing import get_cached_input_pricing, get_resolved_model_contract_identity
from deepr.routing.auto_mode import _has_api_key
from deepr.routing.deprecation import check_deprecation, is_shutdown
from deepr.routing.quality_priors import get_quality_prior
from deepr.security.key_quarantine import QUARANTINE_PREFIX
from deepr.security.permissions import PermissionEnforcer, PermissionPolicy
from deepr.services.context_index import ContextIndex
from deepr.services.provider_completion import _model_contract_matches
from deepr.services.provider_router import ProviderRouter, create_router_from_env
from deepr.storage.findings_store import FindingsStore

_REPO_ROOT = Path(__file__).resolve().parents[3]


def _load_script(name: str):
    path = _REPO_ROOT / "scripts" / name
    spec = importlib.util.spec_from_file_location(f"test_script_{path.stem}", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_gpt_6_3_astra_registration_and_sampling_params() -> None:
    assert get_quality_prior("openai", "gpt-6.3-astra") == 0.78
    assert not accepts_sampling_params("gpt-6.3-astra")
    assert not accepts_sampling_params("openai/gpt-6.3-astra")
    assert not accepts_sampling_params("o3")
    assert not accepts_sampling_params("o4-mini")
    assert not accepts_sampling_params("o1")
    assert accepts_sampling_params("gpt-4.1")


def test_azure_foundry_provider_scoped_pricing_and_retirement_date() -> None:
    assert check_deprecation("gpt-4o-2024-05-13", provider="azure-foundry").sunset_date == "2027-01-14"
    assert not is_shutdown("gpt-4o-2024-05-13", provider="azure-foundry", today=date(2026, 12, 14))
    assert is_shutdown("gpt-4o-2024-05-13", provider="azure-foundry", today=date(2027, 1, 14))

    assert get_resolved_model_contract_identity("o3-deep-research", provider="azure-foundry") == (
        "azure-foundry",
        "o3-deep-research",
    )
    assert _model_contract_matches(
        provider="azure-foundry",
        canonical_model="o3-deep-research",
        observed_model="o3-deep-research",
    )
    foundry_cost = UsageStats.calculate_cost(1_000_000, 1_000_000, "o3-deep-research", provider="azure-foundry")
    openai_cost = UsageStats.calculate_cost(1_000_000, 1_000_000, "o3-deep-research", provider="openai")
    assert foundry_cost == pytest.approx(55.0)
    assert openai_cost == pytest.approx(25.0)
    assert get_cached_input_pricing("gpt-4.1", provider="azure-foundry") == pytest.approx(0.50)


def test_anthropic_cache_rates_and_snapshot_preservation() -> None:
    provider = AnthropicProvider.__new__(AnthropicProvider)
    provider.model = "claude-opus-5-5"
    fable_rates = provider._cache_rates_for_model("claude-fable-5-2", 8.0)
    assert fable_rates == {"cache_write": 10.0, "cache_read": 0.20}
    opus_rates = provider._cache_rates_for_model("claude-opus-5-5", 4.0)
    assert opus_rates == {"cache_write": 5.0, "cache_read": 0.20}
    sonnet_rates = provider._cache_rates_for_model("claude-sonnet-5-5", 2.0)
    assert sonnet_rates == {"cache_write": 2.5, "cache_read": 0.10}

    assert provider.get_model_name("claude-fable-5-1") == "claude-fable-5-1"
    assert provider.get_model_name("claude-haiku-4-5-20251001") == "claude-haiku-4-5-20251001"

    class _PydanticBlock:
        def model_dump(self, *, mode: str = "json", exclude_none: bool = True) -> dict:
            return {"type": "text", "text": "hello"}

    assert provider._serialize_content_blocks([_PydanticBlock()]) == [{"type": "text", "text": "hello"}]


def test_openrouter_request_pins_only_deny_and_skips_temperature_for_gpt5() -> None:
    body = build_openrouter_completion_request(
        model="openai/gpt-5.6-sol",
        system_message="sys",
        prompt="hi",
        max_tokens=32,
        prompt_max_price=4.0,
        completion_max_price=20.0,
    )
    assert "temperature" not in body
    assert body["provider"]["only"] == ["openai"]
    assert body["provider"]["data_collection"] == "deny"
    assert body["provider"]["max_price"]["request"] == 0.0


def test_gemini_fallback_config_and_none_grounding_fields() -> None:
    cfg = _FallbackGenerateContentConfig(
        temperature=0.2,
        thinking_config=_FallbackThinkingConfig(thinking_level="LOW"),
        empty=None,
    )
    assert cfg.model_dump() == {"temperature": 0.2, "thinking_config": {"thinking_level": "LOW"}}

    provider = GeminiProvider.__new__(GeminiProvider)
    interaction = SimpleNamespace(
        outputs=[SimpleNamespace(grounding_metadata=SimpleNamespace(grounding_chunks=None, web_search_queries=None))]
    )
    assert provider._extract_interaction_citations(interaction) == []
    assert provider._extract_search_query_count(interaction) == 0


@pytest.mark.asyncio
async def test_grok_handles_empty_choices_and_grok_3_mini_pricing() -> None:
    provider = GrokProvider.__new__(GrokProvider)
    provider.pricing = {"grok-3-mini": {"input": 0.30, "output": 0.50, "cached_input": 0.30}}
    assert provider._calculate_cost(1_000_000, 1_000_000, "grok-3-mini") == pytest.approx(0.80)

    provider.client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=AsyncMock(return_value=SimpleNamespace(choices=[]))))
    )
    provider.jobs = {
        "grok-1": {
            "status": "processing",
            "request": SimpleNamespace(
                system_message="sys",
                prompt="hi",
                temperature=0.5,
                max_output_tokens=64,
                max_request_bytes=64_000,
                reasoning_effort=None,
            ),
            "model": "grok-4.7",
        }
    }
    await provider._execute_research("grok-1")
    assert provider.jobs["grok-1"]["status"] == "failed"


@pytest.mark.asyncio
async def test_azure_foundry_registry_pricing_and_fatal_poll_error() -> None:
    with patch(
        "deepr.providers.azure_foundry_provider.require_official_paid_endpoint", side_effect=lambda _, ep, **__: ep
    ):
        provider = AzureFoundryProvider(project_endpoint="https://example.services.ai.azure.com/api/projects/p")
    assert provider._calculate_cost(100_000, 100_000, "gpt-6.3-astra") == pytest.approx(4.8)
    assert provider._calculate_cost(1_000_000, 1_000_000, "gpt-6.3-astra") == pytest.approx(76.0)

    provider._jobs["t:r"] = {
        "status": "in_progress",
        "kind": "regular",
        "thread_id": "t",
        "run_id": "r",
        "model": "gpt-4.1",
    }

    class _AuthError(Exception):
        status_code = 401

    provider._agents_client = SimpleNamespace(runs=SimpleNamespace(get=MagicMock(side_effect=_AuthError("denied"))))
    resp = await provider.get_status("t:r")
    assert resp.status == "failed"


def test_provider_identity_reads_provider_key_and_nan_safety_gates() -> None:
    class _Adapter:
        provider_key = "openai"

    assert _provider_identity(_Adapter()) == "openai"  # type: ignore[arg-type]

    enforcer = PermissionEnforcer(PermissionPolicy(name="strict", budget_per_operation=1.0, budget_per_session=2.0))
    assert not enforcer.check_budget(float("nan")).allowed
    assert not enforcer.check_budget(float("inf")).allowed
    with pytest.raises(ValueError, match="finite"):
        enforcer.record_spend(float("nan"))

    with pytest.raises(admission.AdmissionEvidenceError):
        admission._validate_probability("score", float("nan"))
    with pytest.raises(ValueError):
        selection._validate_optional_score("floor", float("nan"))
    assert not math.isnan(admission._safe_score(float("nan")))
    assert admission._safe_score(float("nan")) == -1.0

    fake_backend = SimpleNamespace(backend_id="local-ollama:m", metadata={"model": "m"})
    fake_adm = SimpleNamespace(score=float("nan"))
    assert waterfall._quality_scores([fake_backend], {"m": fake_adm}) == {}  # type: ignore[list-item,dict-item]


def test_quarantine_aware_read_only_key_detection(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in (
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "AZURE_OPENAI_KEY",
        "AZURE_OPENAI_API_KEY",
        "OPENROUTER_API_KEY",
    ):
        monkeypatch.delenv(var, raising=False)
        monkeypatch.delenv(f"{QUARANTINE_PREFIX}{var}", raising=False)
    monkeypatch.setenv(f"{QUARANTINE_PREFIX}OPENAI_API_KEY", "placeholder-openai")
    monkeypatch.setenv(f"{QUARANTINE_PREFIX}AZURE_OPENAI_KEY", "placeholder-azure")
    monkeypatch.setenv(f"{QUARANTINE_PREFIX}OPENROUTER_API_KEY", "placeholder-openrouter")

    sources = {s.backend_id: s for s in capacity._detect_metered()}
    assert sources["openai"].available is True
    assert sources["azure_openai"].available is True
    assert sources["openrouter"].available is True
    assert _has_api_key("openai") is True
    assert _has_api_key("azure") is True

    # Live dispatch router does not treat quarantined-only keys as active,
    # while still accepting AZURE_OPENAI_KEY when actively set.
    with pytest.raises(ValueError, match="No provider API keys found"):
        create_router_from_env()
    monkeypatch.setenv("AZURE_OPENAI_KEY", "placeholder-azure")
    router = create_router_from_env()
    assert "azure" in router.available_providers
    assert ProviderRouter(["gemini", "xai"]).route_task("analysis") == "gemini"


@pytest.mark.asyncio
async def test_context_index_fts_survives_force_reindex_and_clear(tmp_path: Path) -> None:
    reports_dir = tmp_path / "reports"
    job_dir = reports_dir / "job-1"
    job_dir.mkdir(parents=True)
    (job_dir / "report.md").write_text("# Quantum Report\nQuantum error correction results.\n", encoding="utf-8")
    (job_dir / "metadata.json").write_text(
        '{"prompt": "Quantum error correction", "model": "gpt-6.2-sol", "created_at": "2026-12-01T00:00:00+00:00"}',
        encoding="utf-8",
    )

    idx = ContextIndex(data_dir=tmp_path / "data", reports_dir=reports_dir)
    assert await idx.index_reports() == 1
    assert await idx.index_reports(force=True) == 1
    hits = await idx.search("Quantum", include_keyword=True, include_semantic=False)
    assert len(hits) == 1

    idx.clear()
    assert await idx.index_reports() == 1
    hits_after_clear = await idx.search("Quantum", include_keyword=True, include_semantic=False)
    assert len(hits_after_clear) == 1


@pytest.mark.asyncio
async def test_findings_store_filters_min_confidence_before_top_k(tmp_path: Path) -> None:
    store = FindingsStore(db_path=tmp_path / "findings.db")
    try:
        await store.store_finding("job-1", 1, "distributed consensus raft protocol low", confidence=0.2)
        await store.store_finding("job-1", 1, "distributed consensus raft protocol high", confidence=0.9)
        results = await store.retrieve_relevant("job-1", "distributed consensus raft", top_k=1, min_confidence=0.8)
        assert len(results) == 1
        assert results[0].confidence == pytest.approx(0.9)
    finally:
        store.close()


@pytest.mark.asyncio
async def test_core_costs_year_rollover_and_jobs_naive_aware_sort(tmp_path: Path) -> None:
    cc = CostController()
    cc.monthly_spending = 4.5
    cc.last_reset = datetime.now(UTC).replace(year=datetime.now(UTC).year - 1)
    cc.reset_if_needed()
    assert cc.monthly_spending == 0.0

    jm = JobManager(log_path=str(tmp_path / "jobs.jsonl"))
    await jm._write_jsonl_record(
        JobRecord(response_id="j1", status="completed", timestamp="2026-01-01T00:00:00", original_prompt="a")
    )
    await jm._write_jsonl_record(
        JobRecord(response_id="j2", status="completed", timestamp="2026-06-01T00:00:00+00:00", original_prompt="b")
    )
    listed = await jm.list_jobs(None, 10)
    assert [j.response_id for j in listed] == ["j2", "j1"]


def test_expert_temporal_perspective_ledger_graph_brief_corpus_fixes(tmp_path: Path) -> None:
    # 1. what_changed preserves archived claim and avoids future confidence leakage
    store = BeliefStore("Expert", storage_dir=tmp_path / "beliefs")
    since = datetime.now(UTC) - timedelta(minutes=1)
    b, _ = store.add_belief(Belief(claim="Initial claim", confidence=0.40, domain="d"), check_conflicts=False)
    store.update_belief(b.id, new_confidence=0.90, reason="later boost")
    store.archive_belief(b.id, reason="retired")
    delta = what_changed(store, since)
    assert delta.added[0]["confidence"] == pytest.approx(0.40)
    assert delta.archived[0]["claim"] == "Initial claim"

    # 2. PositionLedger.as_of handles whitespace around timestamp
    ledger = PositionLedger("Expert")
    pos = SimpleNamespace(question="Q?", stance="S")
    record_brief(ledger, [pos], at="2026-04-01T00:00:00+00:00", corpus_fingerprint="fp-1")
    record_brief(ledger, [pos], at="2026-04-05T00:00:00+00:00", corpus_fingerprint="fp-2")
    (projected,) = ledger.as_of("  2026-04-06T00:00:00+00:00  ")
    assert projected.corroborated_over == ["fp-2"]

    # 3. _edge_already_applied verifies (provenance, temporal_context) pair binding
    a, _ = store.add_belief(Belief(claim="A", confidence=0.5, domain="d"), check_conflicts=False)
    c, _ = store.add_belief(Belief(claim="C", confidence=0.5, domain="d"), check_conflicts=False)
    t1 = {"observed_at": "2026-04-01T00:00:00+00:00"}
    t2 = {"observed_at": "2026-04-02T00:00:00+00:00"}
    store.add_edge(a.id, c.id, "supports", provenance="p1", temporal_context=t1)
    store.add_edge(a.id, c.id, "supports", provenance="p2", temporal_context=t2)
    assert not _edge_already_applied(
        store,
        {"src_id": a.id, "dst_id": c.id, "edge_type": "supports", "provenance": "p1", "temporal": t2},
        {},
    )

    # 4. assemble_brief filters orientation_statements even when selection is None
    fake_result = SimpleNamespace(
        findings=[SimpleNamespace(finding_id="f-1", title="Real", is_grounded=True)],
        outcomes=[],
        limitations=[],
        synthesis_notes="",
    )
    fake_corpus = CorpusStore("BriefExpert", storage_dir=tmp_path / "brief_corpus")
    brief = assemble_brief(
        {"orientation_statements": [{"text": "Ground check", "supported_by": ["f-1", "fabricated-id"]}]},
        expert_name="BriefExpert",
        result=fake_result,
        corpus=fake_corpus,
        selection=None,
    )
    assert brief.orientation_statements[0].supported_by == ["f-1"]

    # 5. CorpusStore rejects self-supersede
    e1, _ = fake_corpus.add("Body one", origin_key="orig-1")
    assert fake_corpus.supersede(e1.sha256, e1.sha256) is False
    assert fake_corpus.entries[e1.sha256].is_active is True

    # 6. TemporalState and TemporalKnowledgeTracker naive timestamps + valid_for_days=0 + unique IDs
    ts = TemporalState.from_dict({"created_at": "2026-01-01T00:00:00", "last_activity": "2026-01-01T00:00:00"})
    assert ts.days_since_creation() >= 0
    tk = TemporalKnowledgeTracker("TK Expert", base_path=str(tmp_path / "experts"))
    fid0 = tk.record_learning("Topic", "Expires now", "src", 0.8, valid_for_days=0)
    assert tk.facts_by_id[fid0].valid_until is not None
    assert tk.facts_by_id[fid0].is_current is False
    ids = {tk.record_learning("Topic", f"Fact {i}", "src", 0.8) for i in range(5)}
    assert len(ids) == 5


@pytest.mark.asyncio
async def test_mcp_tasks_on_start_result_pending_cancel_and_revocation(tmp_path: Path) -> None:
    store = MCPTaskStore(str(tmp_path / "nested" / "tasks.db"))
    try:
        key_store = ScopedMCPKeyStore(tmp_path / "keys.json")
        _secret, created_key = key_store.create_key(
            mode=ResearchMode.STANDARD,
            expert_allowlist=("alpha",),
        )
        identity = MCPRequestIdentity.http_scoped_key(
            key_id=created_key.key_id,
            expert_allowlist=created_key.expert_allowlist,
            peer_is_loopback=True,
        )
        rec, _ = store.create_or_reconcile_task(
            job_id="job-rev",
            tool_name="deepr_expert_validate",
            arguments={},
            identity=identity,
            bounds={},
            trace_id="t1",
            expert_scope=("alpha",),
        )
        store.request_input(
            rec.task_id,
            input_key="k1",
            request_payload={"method": "elicitation/create", "params": {"message": "Confirm?"}},
        )
        store.request_input(
            rec.task_id,
            input_key="k2",
            request_payload={"method": "elicitation/create", "params": {"message": "Confirm 2?"}},
        )

        # Revoked scoped key stops receiving notifications on open listen session
        received: list[dict] = []

        async def _send(msg: dict) -> None:
            received.append(msg)

        from deepr.mcp import protocol_modern as pm

        session = await open_listen_session(
            resource_handler=MagicMock(),
            request_id="req-1",
            params={
                "notifications": {"taskIds": [rec.task_id]},
                "_meta": {
                    pm.META_PROTOCOL_VERSION: pm.MODERN_PROTOCOL_VERSION,
                    pm.META_CLIENT_CAPABILITIES: {"extensions": {pm.TASKS_EXTENSION: {}}},
                },
            },
            send=_send,
            identity=identity,
            task_store=store,
            scoped_key_store=key_store,
        )
        assert session.honored["taskIds"] == [rec.task_id]
        received.clear()
        key_store.revoke(created_key.key_id)
        await store.notify_task(rec.task_id)
        assert received == []

        # Declining k2 in a mixed batch cancels k1 and leaves no pending inputs
        outcome = store.apply_input_responses(
            rec.task_id,
            identity,
            {"k1": {"action": "accept", "content": {}}, "k2": {"action": "decline"}},
        )
        assert outcome.task.status == "cancelled"
        assert outcome.accepted_keys == ()
        _, pending = store.get_task_authorized(rec.task_id, identity)
        assert pending == {}

        # maybe_dispatch_task_tool_call returns post-on_start status
        async def _on_start(record, task_store):
            task_store.complete_task(record.task_id, result={"content": [], "isError": False}, status_message="done")

        async def _runner(_srv, _tool, _args, _ident):
            return AdmittedTaskSubmission(job_id="job-fast", bounds={}, on_start=_on_start)

        fake_jobs = SimpleNamespace(
            create_job=AsyncMock(),
            update_phase=AsyncMock(),
            get_state=MagicMock(return_value=SimpleNamespace(metadata={})),
        )
        fake_server = SimpleNamespace(
            _task_runners={"deepr_test": _runner},
            _task_hooks={},
            task_store=store,
            resource_handler=SimpleNamespace(jobs=fake_jobs, persist_job=MagicMock()),
            available_tool_names=lambda: {"deepr_test"},
            tool_allowlist=SimpleNamespace(
                validate_tool_call=MagicMock(return_value={"allowed": True, "requires_confirmation": False})
            ),
        )
        ctx = SimpleNamespace(client_capabilities={"extensions": {pm.TASKS_EXTENSION: {}}})
        with pytest.raises(pm.JsonRpcProtocolError, match="arguments must be an object"):
            await maybe_dispatch_task_tool_call(
                fake_server,  # type: ignore[arg-type]
                {"name": "deepr_test", "arguments": "bad"},
                ctx,  # type: ignore[arg-type]
            )
        result = await maybe_dispatch_task_tool_call(
            fake_server,  # type: ignore[arg-type]
            {"name": "deepr_test", "arguments": {}},
            ctx,  # type: ignore[arg-type]
        )
        assert result is not None
        assert result["resultType"] == "task"
        assert result["status"] == "completed"
    finally:
        store.close()


def test_issue_388_benchmark_and_discover_scripts_drop_retiring_models(monkeypatch: pytest.MonkeyPatch) -> None:
    bench = _load_script("benchmark_models.py")
    for model_list in (bench.DEFAULT_MODELS, bench.NEWS_MODELS, bench.ORCHESTRATED_RESEARCH_MODELS, bench.DOCS_MODELS):
        for key in model_list:
            provider, model = key.split("/", 1)
            assert not is_shutdown(model, provider=provider, today=date(2027, 1, 15)), key
            assert model not in {"gpt-4.1", "gpt-4.1-mini", "gpt-5-mini", "o3"}

    monkeypatch.setenv("OPENAI_API_KEY", "placeholder-openai")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert bench.pick_judge_model([], None) == "openai/gpt-6-luna"

    ev = bench.saved_result_to_eval({"model": "openai/gpt-6.2-sol", "judge_model": "openai/gpt-6-luna"})
    assert ev.judge_model == "openai/gpt-6-luna"

    disc = _load_script("discover_models.py")
    monkeypatch.setenv("XAI_API_KEY", "placeholder-xai")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "ant-test")
    assert disc._pick_llm("xai")["model"] == "grok-4.3"
    assert disc._pick_llm("openai")["model"] == "gpt-6-luna"
    assert disc._pick_llm("anthropic")["model"] == "claude-haiku-5-5"
