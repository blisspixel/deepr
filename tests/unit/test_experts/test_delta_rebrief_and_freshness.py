"""Tests for per-position freshness receipts and delta re-brief reconciliation (#454)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from deepr.cli.main import cli
from deepr.experts.belief_retraction import analyze_retraction_impact
from deepr.experts.brief_contracts import ExpertBrief, Position
from deepr.experts.brief_delta import DeltaRebriefError, delta_rebrief
from deepr.experts.brief_freshness import (
    build_freshness_receipt,
    evaluate_brief_freshness,
    position_source_refs,
)
from deepr.experts.briefed_perspective import build_briefed_perspective
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.council import ExpertPerspective
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.position_ledger import (
    REASON_NOT_RESTATED,
    REASON_RETIRED,
    REASON_REVISED,
    PositionLedger,
    record_brief,
)
from deepr.experts.profile import ExpertProfile, ExpertStore
from deepr.experts.record_identity import position_thread_id
from deepr.experts.study_contracts import LensOutcome, StudyFinding, StudyResult


def _build_two_topic_fixture(tmp_path: Path):
    corpus = CorpusStore("Scoped Expert", storage_dir=tmp_path / "corpus")
    s1, _ = corpus.add(
        "Source A: Windows retries must keep idempotency keys enabled.",
        origin_key="url:a.example",
        title="Windows Guide",
        fetched_at="2026-01-10T00:00:00+00:00",
    )
    s2, _ = corpus.add(
        "Source B: Linux queues flush synchronously within 500ms.",
        origin_key="url:b.example",
        title="Linux Guide",
        fetched_at="2026-01-10T00:00:00+00:00",
    )
    f1 = StudyFinding(
        lens="mechanism",
        axis="interrogation",
        kind="mechanisms",
        finding_id="f-win-1",
        title="Windows idempotency default",
        anchors=["Windows retries must keep idempotency keys enabled."],
        grounded_anchor_count=1,
        corpus_shas=[s1.sha256],
    )
    f2 = StudyFinding(
        lens="mechanism",
        axis="interrogation",
        kind="mechanisms",
        finding_id="f-lin-1",
        title="Linux synchronous flush",
        anchors=["Linux queues flush synchronously within 500ms."],
        grounded_anchor_count=1,
        corpus_shas=[s2.sha256],
    )
    study = StudyResult(
        expert_name="Scoped Expert",
        outcomes=[
            LensOutcome(
                lens="mechanism", axis="interrogation", status="ok", findings=[f1, f2], corpus_fingerprint="fp1"
            )
        ],
        started_at="2026-01-15T00:00:00+00:00",
    )
    p1 = Position(
        question="Should Windows clients enable idempotency keys?",
        stance="Yes, always keep idempotency keys enabled on Windows.",
        reasoning="Supported by Windows Guide.",
        would_change_my_mind="A release note disabling Windows idempotency keys.",
        supported_by=["f-win-1"],
        confidence="high",
    )
    p2 = Position(
        question="How fast do Linux queues flush?",
        stance="Synchronously within 500ms.",
        reasoning="Supported by Linux Guide.",
        would_change_my_mind="A benchmark showing median flush > 1000ms.",
        supported_by=["f-lin-1"],
        confidence="high",
    )
    brief = ExpertBrief(expert_name="Scoped Expert", positions=[p1, p2], study_fingerprint="sfp1")
    brief.freshness_receipt = build_freshness_receipt(
        brief, study=study, entries=list(corpus.entries.values())
    ).to_dict()
    return corpus, study, brief, s1, s2, p1, p2


def test_per_position_freshness_receipt_and_retraction_parity(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(tmp_path / "experts"))
    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path / "data"))
    store = ExpertStore(str(tmp_path / "experts"))
    store.save(ExpertProfile(name="Parity Expert", description="Test", vector_store_id="local"))
    edir = canonical_expert_dir("Parity Expert")

    corpus = CorpusStore("Parity Expert", storage_dir=edir / "corpus")
    s1, _ = corpus.add(
        "Source A: Windows retries must keep idempotency keys enabled.",
        origin_key="url:a.example",
        fetched_at="2026-01-10T00:00:00+00:00",
    )
    s2, _ = corpus.add(
        "Source B: Linux queues flush synchronously within 500ms.",
        origin_key="url:b.example",
        fetched_at="2026-01-10T00:00:00+00:00",
    )
    f1 = StudyFinding(
        lens="mechanism",
        axis="interrogation",
        kind="mechanisms",
        finding_id="f-win-1",
        title="Windows idempotency",
        anchors=["Windows retries"],
        grounded_anchor_count=1,
        corpus_shas=[s1.sha256],
    )
    f2 = StudyFinding(
        lens="mechanism",
        axis="interrogation",
        kind="mechanisms",
        finding_id="f-lin-1",
        title="Linux flush",
        anchors=["Linux queues"],
        grounded_anchor_count=1,
        corpus_shas=[s2.sha256],
    )
    study = StudyResult(
        expert_name="Parity Expert",
        outcomes=[
            LensOutcome(
                lens="mechanism", axis="interrogation", status="ok", findings=[f1, f2], corpus_fingerprint="fp1"
            )
        ],
        started_at="2026-01-15T00:00:00+00:00",
    )
    p1 = Position(
        question="Should Windows clients enable idempotency keys?",
        stance="Yes.",
        reasoning="Guide.",
        would_change_my_mind="Release note.",
        supported_by=["f-win-1"],
    )
    p2 = Position(
        question="How fast do Linux queues flush?",
        stance="Within 500ms.",
        reasoning="Guide.",
        would_change_my_mind="Benchmark > 1s.",
        supported_by=["f-lin-1"],
    )
    from deepr.experts.consult_support import study_fingerprint

    brief = ExpertBrief(expert_name="Parity Expert", positions=[p1, p2], study_fingerprint=study_fingerprint(study))
    brief.freshness_receipt = build_freshness_receipt(
        brief, study=study, entries=list(corpus.entries.values())
    ).to_dict()

    (edir / "noticed").mkdir(parents=True, exist_ok=True)
    (edir / "hold").mkdir(parents=True, exist_ok=True)
    (edir / "noticed" / "current.json").write_text(json.dumps(study.to_dict()), encoding="utf-8")
    (edir / "hold" / "current.json").write_text(json.dumps(brief.to_dict()), encoding="utf-8")

    # Supersede only Source A
    s1_new, _ = corpus.add(
        "Correction: Windows retries disable idempotency keys in v3.",
        origin_key="url:a.example",
        fetched_at="2026-02-01T00:00:00+00:00",
    )
    corpus.supersede(s1.sha256, s1_new.sha256)

    # Check shared mapping helper + retraction impact parity
    refs_p1 = position_source_refs(p1, {"f-win-1": f1, "f-lin-1": f2})
    assert refs_p1 == [f"sha256:{s1.sha256}"]

    verdict = evaluate_brief_freshness(brief, study=study, entries=list(corpus.entries.values()))
    assert not verdict.usable_for_current
    t1 = position_thread_id(p1.question)
    t2 = position_thread_id(p2.question)
    assert verdict.position_statuses[t1]["status"] == "stale_source_superseded"
    assert verdict.position_statuses[t1]["usable_for_current"] is False
    assert verdict.position_statuses[t2]["status"] == "current"
    assert verdict.position_statuses[t2]["usable_for_current"] is True

    impact = analyze_retraction_impact("Parity Expert", [s1.sha256], base_path=tmp_path / "experts")
    assert impact["summary"]["unaffected_position_count"] == 1
    assert impact["summary"]["retracted_ungrounded_position_count"] + impact["summary"]["degraded_position_count"] == 1

    # With per_position_freshness=False, standard whole-brief guard notice applies
    whole = build_briefed_perspective(
        "Windows?", "Parity Expert", "Ops", ExpertPerspective, per_position_freshness=False
    )
    whole_text = "\n".join(block.text for block in (whole.synthesis_blocks or ()))
    assert "Treat the cached brief below as historical only" in whole_text
    assert whole.context["freshness"].get("scoped_per_position") is None

    # With per_position_freshness=True, only affected position is demoted
    scoped = build_briefed_perspective("Linux?", "Parity Expert", "Ops", ExpertPerspective, per_position_freshness=True)
    scoped_text = "\n".join(block.text for block in (scoped.synthesis_blocks or ()))
    assert scoped.context["freshness"]["scoped_per_position"] is True
    assert scoped.context["freshness"]["stale_position_threads"] == [t1]
    assert scoped.context["freshness"]["current_position_threads"] == [t2]
    assert "1 affected position(s)" in scoped_text
    assert "1 unaffected position(s) remain CURRENT" in scoped_text


@pytest.mark.asyncio
async def test_delta_rebrief_keeps_byte_identical_updates_revises_retires_and_distinguishes_mode(
    tmp_path: Path,
) -> None:
    corpus, study, brief, _, _, _p1, p2 = _build_two_topic_fixture(tmp_path)
    p3 = Position(
        question="Legacy feature X?",
        stance="Deprecated.",
        reasoning="Superseded.",
        would_change_my_mind="Reactivation announcement.",
        supported_by=["f-win-1"],
    )
    brief.positions.append(p3)

    ledger = PositionLedger(expert_name="Scoped Expert")
    first = record_brief(ledger, list(brief.positions), at="2026-01-15T00:00:00+00:00", corpus_fingerprint="fp1")
    assert first["new"] == 3

    # 1) All keep on moved corpus fingerprint -> zero revised threads, delta_kept recorded distinctly
    async def keep_all(_prompt: str) -> str:
        return json.dumps(
            {
                "reasoning": "All three positions remain valid against F1 and F2.",
                "ops": [
                    {"action": "keep", "alias": "P1", "supported_by": ["F1"], "reason": "unchanged"},
                    {"action": "keep", "alias": "P2", "supported_by": ["F2"], "reason": "unchanged"},
                    {"action": "keep", "alias": "P3", "supported_by": ["F1"], "reason": "unchanged"},
                ],
            }
        )

    res_keep = await delta_rebrief(
        expert_name="Scoped Expert",
        prior_brief=brief,
        prior_positions=list(brief.positions),
        result=study,
        corpus=corpus,
        completion=keep_all,
    )
    assert res_keep.attempts == 1
    assert len(res_keep.kept_threads) == 3
    assert res_keep.brief.positions == brief.positions

    c_keep = record_brief(
        ledger,
        list(res_keep.brief.positions),
        at="2026-01-20T00:00:00+00:00",
        corpus_fingerprint="fp2",
        corroboration_mode="delta_kept",
    )
    assert c_keep["revised"] == 0
    assert c_keep["unchanged"] == 3
    assert ledger.live[0].corroboration_events[-1]["mode"] == "delta_kept"

    # 2) Mix keep P1, revise P2, retire P3, add new -> ledger records REASON_REVISED with change_reason + REASON_RETIRED
    async def mixed_ops(_prompt: str) -> str:
        return json.dumps(
            {
                "reasoning": "P2 flush latency updated and P3 should be retired.",
                "ops": [
                    {"action": "keep", "alias": "P1", "supported_by": ["F1"], "reason": "unchanged"},
                    {
                        "action": "revise",
                        "alias": "P2",
                        "reason": "Linux queue benchmark updated to 650ms",
                        "changed_fields": ["stance"],
                        "stance": "Synchronously within 650ms under sustained load.",
                        "supported_by": ["F2"],
                    },
                    {"action": "retire", "alias": "P3", "reason": "Legacy feature X permanently removed"},
                    {
                        "action": "add",
                        "reason": "New evidence covers backoff",
                        "question": "What backoff floor applies?",
                        "stance": "Keep 500ms floor.",
                        "reasoning": "Grounded in F1.",
                        "would_change_my_mind": "Benchmark < 50ms.",
                        "supported_by": ["F1"],
                    },
                ],
            }
        )

    res_mix = await delta_rebrief(
        expert_name="Scoped Expert",
        prior_brief=brief,
        prior_positions=list(brief.positions),
        result=study,
        corpus=corpus,
        completion=mixed_ops,
    )
    assert len(res_mix.revised_threads) == 1
    assert len(res_mix.retired_threads) == 1
    assert len(res_mix.added_threads) == 1
    assert len(res_mix.brief.positions) == 3

    c_mix = record_brief(
        ledger,
        list(res_mix.brief.positions),
        at="2026-02-01T00:00:00+00:00",
        corpus_fingerprint="fp3",
        retired_reasons=res_mix.retired_threads,
        revision_reasons=res_mix.revised_threads,
        corroboration_mode="delta_kept",
    )
    assert c_mix == {"new": 1, "revised": 1, "unchanged": 1, "not_restated": 0, "retired": 1}

    t3 = position_thread_id(p3.question)
    p3_history = ledger.history_of(t3)
    assert p3_history[0].supersession_reason == REASON_RETIRED
    assert p3_history[0].supersession_reason != REASON_NOT_RESTATED
    assert "permanently removed" in p3_history[0].change_reason

    t2 = position_thread_id(p2.question)
    p2_history = ledger.history_of(t2)
    assert p2_history[0].supersession_reason == REASON_REVISED
    assert "Linux queue benchmark updated" in p2_history[1].change_reason


@pytest.mark.asyncio
async def test_delta_rebrief_retries_once_then_fails_cleanly_without_fallback(tmp_path: Path) -> None:
    corpus, study, brief, _, _, _, _ = _build_two_topic_fixture(tmp_path)
    seen_prompts: list[str] = []

    async def invalid_once_then_valid(prompt: str) -> str:
        seen_prompts.append(prompt)
        if len(seen_prompts) == 1:
            return json.dumps(
                {
                    "reasoning": "Missing P2 and bad alias P99.",
                    "ops": [
                        {"action": "keep", "alias": "P1", "supported_by": ["F999"]},
                        {"action": "keep", "alias": "P99", "supported_by": ["F1"]},
                    ],
                }
            )
        return json.dumps(
            {
                "reasoning": "Fixed errors after retry.",
                "ops": [
                    {"action": "keep", "alias": "P1", "supported_by": ["F1"]},
                    {"action": "keep", "alias": "P2", "supported_by": ["F2"]},
                ],
            }
        )

    res = await delta_rebrief(
        expert_name="Scoped Expert",
        prior_brief=brief,
        prior_positions=list(brief.positions),
        result=study,
        corpus=corpus,
        completion=invalid_once_then_valid,
    )
    assert res.attempts == 2
    assert "P99" in seen_prompts[1]
    assert "F999" in seen_prompts[1]

    always_bad_calls = 0

    async def always_invalid(_prompt: str) -> str:
        nonlocal always_bad_calls
        always_bad_calls += 1
        return json.dumps({"reasoning": "", "ops": []})

    with pytest.raises(DeltaRebriefError) as exc_info:
        await delta_rebrief(
            expert_name="Scoped Expert",
            prior_brief=brief,
            prior_positions=list(brief.positions),
            result=study,
            corpus=corpus,
            completion=always_invalid,
        )
    assert always_bad_calls == 2
    assert exc_info.value.validation_errors


def test_cli_expert_brief_delta_runs_end_to_end(tmp_path: Path, monkeypatch) -> None:
    from types import SimpleNamespace

    from deepr.cli.commands.semantic import expert_study as es_mod
    from deepr.experts.consult_support import study_fingerprint

    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(tmp_path / "experts"))
    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path / "data"))
    ExpertStore(str(tmp_path / "experts")).save(
        ExpertProfile(name="Delta CLI", description="Test", vector_store_id="local", provider="local")
    )
    edir = canonical_expert_dir("Delta CLI")
    corpus = CorpusStore("Delta CLI", storage_dir=edir / "corpus")
    s1, _ = corpus.add("Body one about idempotent writes.", origin_key="url:a.example")

    f1 = StudyFinding(
        lens="mechanism",
        axis="interrogation",
        kind="mechanisms",
        finding_id="f-delta-1",
        title="Idempotent writes",
        anchors=["idempotent writes"],
        grounded_anchor_count=1,
        corpus_shas=[s1.sha256],
    )
    study = StudyResult(
        expert_name="Delta CLI",
        outcomes=[
            LensOutcome(lens="mechanism", axis="interrogation", status="ok", findings=[f1], corpus_fingerprint="fp-cli")
        ],
        started_at="2026-01-15T00:00:00+00:00",
    )
    p1 = Position(
        question="Should writes be idempotent?",
        stance="Yes, enforce idempotent writes.",
        reasoning="Grounded in corpus.",
        would_change_my_mind="Benchmark showing non-idempotent is mandatory.",
        supported_by=["f-delta-1"],
    )
    brief = ExpertBrief(expert_name="Delta CLI", positions=[p1], study_fingerprint=study_fingerprint(study))
    ledger = PositionLedger(expert_name="Delta CLI")
    record_brief(ledger, [p1], at="2026-01-15T00:00:00+00:00", corpus_fingerprint="fp-0")

    (edir / "noticed").mkdir(parents=True, exist_ok=True)
    (edir / "hold").mkdir(parents=True, exist_ok=True)
    (edir / "noticed" / "current.json").write_text(json.dumps(study.to_dict()), encoding="utf-8")
    (edir / "hold" / "current.json").write_text(json.dumps(brief.to_dict()), encoding="utf-8")
    (edir / "hold" / "history.json").write_text(json.dumps(ledger.to_dict()), encoding="utf-8")

    async def fake_completion(_prompt: str) -> str:
        return json.dumps(
            {
                "reasoning": "Keep P1 identically.",
                "ops": [{"action": "keep", "alias": "P1", "supported_by": ["F1"], "reason": "unchanged"}],
            }
        )

    fake_backend = SimpleNamespace(
        completion=fake_completion,
        model="qwen3.8:27b",
        capacity_source="local:qwen3.8:27b",
        cost_note="$0 local",
        brief_prompt_chars=24_000,
    )
    monkeypatch.setattr(es_mod, "build_study_backend", lambda **_kw: fake_backend)

    res = CliRunner().invoke(cli, ["expert", "brief", "Delta CLI", "--local", "--delta", "--json"])
    assert res.exit_code == 0, res.output
    updated_ledger = PositionLedger.from_dict(json.loads((edir / "hold" / "history.json").read_text(encoding="utf-8")))
    assert updated_ledger.live[0].corroboration_events[-1]["mode"] == "delta_kept"


def test_build_delta_prompt_includes_payload_details_and_change_tags() -> None:
    from deepr.experts.brief_delta import build_delta_prompt

    p1 = Position(
        question="What is the circuit breaker failure threshold?",
        stance="Open after 5 failures in 30s.",
        reasoning="Initial note.",
        would_change_my_mind="Updated benchmark.",
        supported_by=["f-cited"],
    )
    f_cited = StudyFinding(
        lens="mechanism",
        axis="interrogation",
        kind="mechanisms",
        finding_id="f-cited",
        title="Existing retry policy",
        payload={"summary": "Workers retry within 45s window"},
        anchors=["retry within 45s window"],
        grounded_anchor_count=1,
        corpus_shas=["a" * 64],
    )
    f_new = StudyFinding(
        lens="operational",
        axis="interrogation",
        kind="rules",
        finding_id="f-new",
        title="Circuit breaker update",
        payload={"threshold": "12 failures over 60 seconds with 45s open state"},
        anchors=["12 failures over 60 seconds"],
        grounded_anchor_count=1,
        corpus_shas=["b" * 64],
    )
    study = StudyResult(
        expert_name="Prompt Expert",
        outcomes=[LensOutcome(lens="mechanism", axis="interrogation", status="ok", findings=[f_cited, f_new])],
        started_at="2026-12-22T00:00:00+00:00",
    )
    prompt, _, _, _ = build_delta_prompt(expert_name="Prompt Expert", domain="Ops", prior_positions=[p1], result=study)
    assert "[CITED; mechanism;" in prompt
    assert "[NEW/UPDATED; operational;" in prompt
    assert "12 failures over 60 seconds with 45s open state" in prompt
    assert "Workers retry within 45s window" in prompt


@pytest.mark.asyncio
async def test_delta_rebrief_keep_preserves_valid_prior_supported_by_for_ledger(tmp_path: Path) -> None:
    corpus, study, brief, _, _, p1, p2 = _build_two_topic_fixture(tmp_path)
    p3 = Position(
        question="Legacy Q?",
        stance="Old stance.",
        reasoning="Guide.",
        would_change_my_mind="New test.",
        supported_by=["f-old-missing"],
    )
    ledger = PositionLedger(expert_name="Keep Support Expert")
    record_brief(ledger, [p1, p2, p3], at="2026-01-15T00:00:00+00:00", corpus_fingerprint="fp1")

    async def keep_superset(_prompt: str) -> str:
        return json.dumps(
            {
                "reasoning": "Keep P1..P3.",
                "ops": [
                    {"action": "keep", "alias": "P1", "supported_by": ["F1", "F2"], "reason": "unchanged"},
                    {"action": "keep", "alias": "P2", "supported_by": ["F2"], "reason": "unchanged"},
                    {"action": "keep", "alias": "P3", "supported_by": ["F1"], "reason": "remap missing support"},
                ],
            }
        )

    res = await delta_rebrief(
        expert_name="Keep Support Expert",
        prior_brief=brief,
        prior_positions=[p1, p2, p3],
        result=study,
        corpus=corpus,
        completion=keep_superset,
    )
    # Valid prior supported_by is preserved byte-for-byte; only missing supported_by remaps.
    assert res.brief.positions[0].supported_by == ["f-win-1"]
    assert res.brief.positions[1].supported_by == ["f-lin-1"]
    assert res.brief.positions[2].supported_by == ["f-win-1"]

    counts = record_brief(
        ledger,
        list(res.brief.positions),
        at="2026-01-20T00:00:00+00:00",
        corpus_fingerprint="fp2",
        corroboration_mode="delta_kept",
    )
    assert counts["unchanged"] == 2
    assert counts["revised"] == 1
    assert ledger.live[0].corroboration_events[-1]["mode"] == "delta_kept"
