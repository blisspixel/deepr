"""Regression tests for Wave 5B core correctness and resilience fixes."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from deepr.experts.belief_edges import Edge
from deepr.experts.beliefs import Belief, BeliefChange, BeliefStore
from deepr.experts.brief_contracts import Position
from deepr.experts.consult_context import _source_passage, gather_findings, load_brief, load_study
from deepr.experts.corpus_store import CorpusStore, active_source_count
from deepr.experts.mutation_audit import iter_mutation_audit
from deepr.experts.perspective import what_changed
from deepr.experts.position_ledger import LedgerUnreadableError, PositionLedger, PositionVersion, load_ledger
from deepr.experts.profile import ExpertProfile
from deepr.experts.record_time import overlaps
from deepr.experts.report_absorber import ReportAbsorber
from deepr.experts.report_absorber_contracts import CandidateClaim, ReportAbsorberCostError
from deepr.experts.report_absorber_costs import bounded_metered_completion_kwargs
from deepr.experts.study_contracts import LensOutcome, StudyFinding, StudyResult
from deepr.providers.base import ResearchRequest, ToolConfig
from deepr.providers.registry import MODEL_CAPABILITIES, is_auto_selectable
from deepr.providers.registry_pricing import get_resolved_model_capability, get_token_pricing
from deepr.queue.base import JobStatus, ResearchJob
from deepr.queue.local_queue import SQLiteQueue
from deepr.routing import auto_mode
from deepr.routing.auto_mode import AutoModeRouter
from deepr.routing.deprecation import check_deprecation
from deepr.services.research_bounds import (
    ResearchRequestBoundsError,
    bounded_research_cost_estimate,
    validate_persisted_request_bounds,
)


def test_absorber_cost_ceiling_uses_long_context_tier_clamps_output_and_rejects_bool() -> None:
    # GPT-6.2-sol has a 272K long-context tier (2x input, 1.5x output).
    _, short_cost = bounded_metered_completion_kwargs(
        operation="extraction",
        model="gpt-6.2-sol",
        call_ceiling=5.0,
        kwargs={
            "model": "gpt-6.2-sol",
            "messages": [{"role": "user", "content": "short"}],
            "max_completion_tokens": 1_000,
        },
    )
    long_msg = "x" * 300_000
    _, tiered_cost = bounded_metered_completion_kwargs(
        operation="extraction",
        model="gpt-6.2-sol",
        call_ceiling=5.0,
        kwargs={
            "model": "gpt-6.2-sol",
            "messages": [{"role": "user", "content": long_msg}],
            "max_completion_tokens": 1_000,
        },
    )
    # Tiered pricing over 272K doubles input rate ($4/MTok vs $2/MTok for gpt-6.2-sol).
    assert tiered_cost > short_cost * 2
    assert tiered_cost >= (300_000 / 1_000_000) * 4.0

    # Above 272K on gpt-6-luna ($0.20/MTok tiered), $0.03 cannot cover input alone.
    with pytest.raises(ReportAbsorberCostError, match="leaves no output token"):
        bounded_metered_completion_kwargs(
            operation="extraction",
            model="gpt-6-luna",
            call_ceiling=0.03,
            kwargs={"model": "gpt-6-luna", "messages": [{"role": "user", "content": "x" * 270_000}]},
        )

    # Output token ceiling clamped to model's max_output_tokens when requested exceeds it.
    bounded, _ = bounded_metered_completion_kwargs(
        operation="extraction",
        model="gpt-6.2-sol",
        call_ceiling=50.0,
        kwargs={
            "model": "gpt-6.2-sol",
            "messages": [{"role": "user", "content": "hi"}],
            "max_completion_tokens": 999_999,
        },
    )
    assert bounded["max_completion_tokens"] <= 128_000

    with pytest.raises(ReportAbsorberCostError, match="max_completion_tokens"):
        bounded_metered_completion_kwargs(
            operation="extraction",
            model="gpt-6.2-sol",
            call_ceiling=5.0,
            kwargs={
                "model": "gpt-6.2-sol",
                "messages": [{"role": "user", "content": "hi"}],
                "max_completion_tokens": True,
            },
        )


def test_absorber_single_token_excerpt_does_not_inflate_independent_sources(tmp_path: Path) -> None:
    store = BeliefStore("excerpt-guard", storage_dir=tmp_path)
    expert = ExpertProfile(name="excerpt-guard", vector_store_id="vs_test", domain="db")
    absorber = ReportAbsorber(expert, model="gpt-6.2-sol", belief_store=store, estimated_cost=0.0)
    # Polarity guard in _find_similar_router_match must skip opposite-polarity matches.
    existing = Belief(claim="Redis supports vector search in production", domain="db", confidence=0.7)
    store.beliefs[existing.id] = existing
    store._index_belief(existing)
    negated = Belief(claim="Redis does not support vector search in production", domain="db", confidence=0.7)
    assert absorber._find_similar_router_match(negated, [existing]) is None

    # Verify evidence prefix normalization keeps single-token excerpts inside one source bucket.
    belief = Belief(
        claim="Cache TTL is 60 seconds",
        domain="db",
        confidence=0.9,
        trust_class="tertiary",
        evidence_refs=["report:file:spec.md", "evidence: 60s"],
    )
    assert belief._independent_source_count() == 1
    assert belief.get_current_confidence() <= 0.60


async def test_absorber_runs_grounding_before_contradiction_flagging(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = BeliefStore("grounding-order", storage_dir=tmp_path)
    existing = Belief(
        claim="Widget latency is under 10ms in release 2",
        domain="perf",
        confidence=0.8,
        trust_class="primary",
        evidence_refs=["report:file:a.md"],
    )
    store.add_belief(existing)

    expert = ExpertProfile(name="grounding-order", vector_store_id="vs_test", domain="perf")
    absorber = ReportAbsorber(expert, model="gpt-6.2-sol", belief_store=store, estimated_cost=0.0)
    calls: list[str] = []

    async def fake_extract(*_args: object, **_kwargs: object) -> list[CandidateClaim]:
        return [
            CandidateClaim(
                statement="Widget latency is not under 10ms in release 2",
                confidence=0.85,
                evidence=["latency exceeded 10ms"],
            )
        ]

    async def fake_grounding(*_args: object, **_kwargs: object) -> bool:
        calls.append("grounding")
        return False

    async def fake_contradiction(*_args: object, **_kwargs: object) -> bool | None:
        calls.append("contradiction")
        return True

    monkeypatch.setattr(absorber, "_extract_claims", fake_extract)
    monkeypatch.setattr(absorber, "_check_grounding", fake_grounding)
    monkeypatch.setattr(absorber, "_verify_contradiction", fake_contradiction)

    result = await absorber.absorb(
        "rep-grounding",
        "Widget latency report text.",
        dry_run=False,
    )
    assert calls == ["contradiction", "grounding"]
    assert len(result.flagged) == 0


def test_belief_change_and_perspective_normalize_naive_timestamps_and_null_fields(tmp_path: Path) -> None:
    change = BeliefChange.from_dict(
        {
            "belief_id": "b1",
            "change_type": "revised",
            "timestamp": "2026-06-01T12:00:00",
            "invalidated_at": "2026-06-02T12:00:00",
        }
    )
    assert change.timestamp.tzinfo is UTC
    assert change.invalidated_at is not None and change.invalidated_at.tzinfo is UTC

    belief = Belief.from_dict(
        {
            "id": "b1",
            "claim": "Test claim",
            "domain": "tech",
            "confidence": 0.7,
            "evidence_refs": None,
            "contradictions_with": None,
            "history": None,
        }
    )
    assert belief.evidence_refs == []
    assert belief.contradictions_with == []
    assert belief.history == []

    store = BeliefStore("ts-norm", storage_dir=tmp_path)
    store.changes.append(change)
    assert store.get_recent_changes(0) == []
    assert store.get_recent_changes(-5) == []

    # Naive `since` must not raise TypeError.
    diff = what_changed(store, since=datetime(2026, 6, 1, 0, 0, 0))
    assert diff.total_changes == 1


def test_position_ledger_fail_closed_corroborations_and_chronological_history(tmp_path: Path) -> None:
    v_late = PositionVersion(
        thread_id="t1",
        version_id="v2",
        question="Which DB?",
        stance="Use PostgreSQL",
        recorded_at="2026-06-02T10:00:00+00:00",
        corroborated_over=["bad-ts-fp"],
        corroboration_events=[{"corpus_fingerprint": "bad-ts-fp", "recorded_at": "not-a-timestamp"}],
    )
    v_early = PositionVersion(
        thread_id="t1",
        version_id="v1",
        question="Which DB?",
        stance="Earlier stance",
        recorded_at="2026-06-01T00:00:00+00:00",
        superseded_at="2026-06-02T10:00:00+00:00",
        superseded_by="v2",
    )
    ledger = PositionLedger(expert_name="ledger-test", versions=[v_late, v_early])

    as_of = ledger.as_of("2026-06-03T00:00:00+00:00")
    assert len(as_of) == 1
    assert "bad-ts-fp" not in as_of[0].corroborated_over
    assert "bad-ts-fp" in as_of[0].unattributed_legacy_corroborations

    history = ledger.history_of("t1")
    assert [v.stance for v in history] == ["Earlier stance", "Use PostgreSQL"]

    # Non-dict JSON fails closed.
    bad_path = tmp_path / "positions.json"
    bad_path.write_text('["not", "a", "dict"]', encoding="utf-8")
    with pytest.raises(LedgerUnreadableError):
        load_ledger(bad_path)


def test_record_interval_empty_interval_never_overlaps() -> None:
    t = datetime(2026, 6, 1, tzinfo=UTC).isoformat()
    earlier = (datetime(2026, 6, 1, tzinfo=UTC) - timedelta(hours=1)).isoformat()
    later = (datetime(2026, 6, 1, tzinfo=UTC) + timedelta(hours=1)).isoformat()
    assert overlaps(t, t, earlier, later) is False
    assert overlaps(earlier, later, t, t) is False
    assert overlaps(t, t, t, t) is False


def test_consult_context_empty_finding_id_carried_findings_and_whitespace_anchor(tmp_path: Path) -> None:
    # Non-dict brief/study JSON fail closed.
    (tmp_path / "brief.json").write_text("[]", encoding="utf-8")
    (tmp_path / "study.json").write_text("123", encoding="utf-8")
    assert load_brief(tmp_path) is None
    assert load_study(tmp_path) is None

    # Whitespace-only anchor must not collapse text to empty.
    long_text = "First sentence about caching. " * 20
    passage = _source_passage(long_text, ["   "], max_chars=80)
    assert "First sentence" in passage

    # gather_findings handles empty finding_id and preserves carried findings under semantic_ranking.
    study = StudyResult(
        expert_name="test",
        outcomes=[
            LensOutcome(
                lens="l",
                axis="a",
                status="ok",
                findings=[
                    StudyFinding(
                        finding_id="", lens="l", axis="a", kind="obs", title="Empty id finding about indexing"
                    ),
                    StudyFinding(
                        finding_id="f-carried",
                        lens="l",
                        axis="a",
                        kind="obs",
                        title="Carried finding about replication lag",
                    ),
                    StudyFinding(
                        finding_id="f-semantic",
                        lens="l",
                        axis="a",
                        kind="obs",
                        title="Semantic finding about caching strategy",
                    ),
                ],
            )
        ],
    )
    pos = Position(
        question="DB replication?",
        stance="Monitor lag",
        reasoning="Replication lag impacts reads",
        would_change_my_mind="Zero lag measured",
        supported_by=["f-carried"],
    )
    findings = gather_findings(
        "caching strategy",
        study,
        [pos],
        semantic_ranking=["f-semantic", "f-semantic"],
    )
    returned_ids = [f.finding_id for f in findings]
    assert "f-carried" in returned_ids
    assert returned_ids.count("f-semantic") == 1


def test_research_bounds_attended_openrouter_tools_not_masked_and_bool_rejected() -> None:
    req = ResearchRequest(
        prompt="hello",
        model="qwen/qwen3.8-flash",
        system_message="test",
        tools=[ToolConfig(type="web_search_preview")],
        max_provider_requests=1,
    )
    with pytest.raises(ResearchRequestBoundsError) as exc_info:
        bounded_research_cost_estimate(
            request=req,
            provider="openrouter",
            allow_preview_only=False,
            allow_attended_openrouter=True,
        )
    assert exc_info.value.code == "openrouter_attended_tools_forbidden"

    bound_req = ResearchRequest(
        prompt="hello",
        model="gpt-6.2-sol",
        system_message="test",
        max_input_tokens=1,
        max_output_tokens=1000,
        max_tool_calls=0,
        max_provider_requests=1,
        max_request_bytes=10000,
    )
    with pytest.raises(ResearchRequestBoundsError):
        validate_persisted_request_bounds(
            {
                "research_max_input_tokens": True,
                "research_max_output_tokens": 1000,
                "research_max_tool_calls": 0,
                "research_max_provider_requests": 1,
                "research_max_request_bytes": 10000,
            },
            bound_req,
        )


def test_deprecation_registry_normalization_azure_snapshots_and_provider_pricing() -> None:
    assert check_deprecation("AZURE_FOUNDRY/o3-2025-04-16") is not None
    assert check_deprecation("o3-2025-04-16", provider="azure_foundry").sunset_date == "2026-11-19"  # type: ignore[union-attr]
    assert check_deprecation("gpt-5-2025-08-07", provider="AZURE-OPENAI").sunset_date == "2027-02-09"  # type: ignore[union-attr]
    assert check_deprecation("openai/GPT-5").sunset_date == "2026-12-11"  # type: ignore[union-attr]

    # Unregistered Azure dated snapshot obeys Azure retirement date via is_auto_selectable.
    assert is_auto_selectable("azure", "gpt-5-2025-08-07", today=date(2027, 2, 8)) is True
    assert is_auto_selectable("azure", "gpt-5-2025-08-07", today=date(2027, 2, 9)) is False

    # Grok successor strings match deprecation registry.
    assert MODEL_CAPABILITIES["xai/grok-4-1-fast-non-reasoning"].successor == "xai/grok-4-3"
    assert MODEL_CAPABILITIES["xai/grok-4-fast-non-reasoning"].successor == "xai/grok-4-3"
    assert MODEL_CAPABILITIES["xai/grok-imagine-image-pro"].successor == "xai/grok-imagine-image-2.0"

    # Provider-aware lookup resolves azure-foundry/gpt-5 over openai/gpt-5 when requested.
    az_cap = get_resolved_model_capability("gpt-5", provider="azure-foundry")
    assert az_cap is not None and az_cap.provider == "azure-foundry"
    az_price = get_token_pricing("gpt-5", provider="azure-foundry")
    assert az_price["input"] == pytest.approx(1.25)


def test_auto_mode_fallback_respects_budget_circuit_and_deleted_benchmarks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("XAI_API_KEY", "test-key")

    class OpenAllCircuits:
        def is_circuit_available(self, provider: str, model: str) -> bool:
            return provider == "xai" and model == "grok-4-3"

    router = AutoModeRouter(provider_router=OpenAllCircuits())  # type: ignore[arg-type]
    # Budget $0.06 allows grok-4-3 ($0.05) but excludes gemini-4-carbon ($0.12) and gpt-6.2-sol ($0.12).
    provider, model, cost, _reason = router._get_fallback("complex", "research", budget=0.06)
    assert (provider, model) == ("xai", "grok-4-3")
    assert cost <= 0.06

    # Deleted benchmark directory invalidates cached mtime.
    bench_dir = tmp_path / "benchmarks"
    bench_dir.mkdir()
    bench_file = bench_dir / "benchmark_20260601.json"
    bench_file.write_text(
        json.dumps({"rankings": [{"model_key": "openai/gpt-6.2-sol", "scores_by_type": {"quick_lookup": 0.99}}]}),
        encoding="utf-8",
    )
    monkeypatch.setattr(auto_mode, "runtime_data_path", lambda *parts: tmp_path.joinpath(*parts))
    monkeypatch.setattr(auto_mode, "_rankings_cache", None)
    monkeypatch.setattr(auto_mode, "_rankings_mtime", 0.0)
    monkeypatch.setattr(auto_mode, "_rankings_check_ts", 0.0)

    loaded = auto_mode._get_benchmark_rankings()
    assert loaded is not None and any(r[2] == 0.99 for r in loaded["quick_lookup"])

    bench_file.unlink()
    monkeypatch.setattr(auto_mode, "_rankings_check_ts", 0.0)
    reloaded = auto_mode._get_benchmark_rankings()
    assert reloaded is not None and not any(r[2] == 0.99 for r in reloaded["quick_lookup"])


def test_corrupted_stores_fail_closed_without_crashing(tmp_path: Path) -> None:
    # Non-dict beliefs.json marks store unreadable with empty in-memory collections.
    (tmp_path / "beliefs.json").write_text('["bad"]', encoding="utf-8")
    store = BeliefStore("corrupt-store", storage_dir=tmp_path)
    assert store._unreadable is True
    assert store.beliefs == {}

    # Malformed edge after valid belief clears partially loaded beliefs too.
    (tmp_path / "beliefs.json").write_text(
        json.dumps(
            {
                "beliefs": {"b1": {"id": "b1", "claim": "ok", "domain": "d"}},
                "edges": ["not-a-dict"],
                "changes": [],
            }
        ),
        encoding="utf-8",
    )
    store2 = BeliefStore("corrupt-edge", storage_dir=tmp_path)
    assert store2._unreadable is True
    assert store2.beliefs == {}

    with pytest.raises(TypeError):
        Edge.from_dict("bad")  # type: ignore[arg-type]

    # Non-dict lines in events.jsonl and mutation_audit.jsonl are skipped cleanly.
    (tmp_path / "events.jsonl").write_text('["bad"]\n123\n', encoding="utf-8")
    assert store2.iter_events() == []
    audit_path = tmp_path / "mutation_audit.jsonl"
    audit_path.write_text('["bad"]\nnull\n', encoding="utf-8")
    assert iter_mutation_audit(audit_path) == []

    # Non-dict lines in corpus index.jsonl are skipped cleanly.
    corpus_dir = tmp_path / "corpus"
    corpus_dir.mkdir()
    (corpus_dir / "index.jsonl").write_text('["bad"]\n{"broken": true}\n', encoding="utf-8")
    corpus = CorpusStore("corrupt-corpus", storage_dir=corpus_dir)
    assert corpus.entries == {}
    assert active_source_count('["bad"]\n{"broken": true}\n') == 0


def test_local_queue_prefix_lookup_escapes_backslash(tmp_path: Path) -> None:
    queue = SQLiteQueue(tmp_path / "queue.db")
    job_a = ResearchJob(
        id="job-alpha-111",
        prompt="hello",
        model="gpt-6.2-sol",
        status=JobStatus.QUEUED,
        submitted_at=datetime.now(UTC),
    )
    queue._enqueue_sync(job_a)
    # A trailing backslash must not escape the trailing '%' wildcard in LIKE.
    assert queue._get_job_sync("job-alpha\\") is None
    found = queue._get_job_sync("job-alpha")
    assert found is not None and found.id == "job-alpha-111"
