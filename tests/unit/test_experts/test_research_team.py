"""Unit tests for evidence-isolated research lane packets and #394 offline study."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from deepr.evals.research_team_eval import (
    RESEARCH_TEAM_EVAL_SCHEMA_VERSION,
    run_offline_research_team_study,
)
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.research_team import (
    DEFAULT_RESEARCH_MODE,
    LANE_PACKET_SCHEMA_VERSION,
    TEAM_RESULT_SCHEMA_VERSION,
    LaneEvidenceClaim,
    ResearchLanePacket,
    build_isolated_lane_input,
    resume_research_handle,
    synthesize_research_handle,
)


def test_unchanged_quote_in_altered_document_does_not_verify(tmp_path: Path):
    corpus = CorpusStore("Recheck", storage_dir=tmp_path / "corpus")
    entry, _ = corpus.add("Keep the service online.", origin_key="fixture")
    corpus._source_path(entry.sha256).write_text("Keep the service online. Correction: shut down.", encoding="utf-8")
    claim = LaneEvidenceClaim("Keep online", "Keep the service online.", "p1", entry.sha256, "", "fixture", "")
    packet = ResearchLanePacket(lane_id="one", role="focused", status="completed", claims=(claim,))
    result = synthesize_research_handle(
        handle_id="take_changed", mode="focused", question="Proceed?", packets=[packet], corpus=corpus
    )
    assert not result.verified_claims
    assert not result.independent_origin_hashes
    assert result.rejected_unverified_claims[0]["reason"] == "source_digest_mismatch"
    assert result.metrics["synthesis_rereads"] == 1


def test_offline_research_team_study_covers_all_four_fixtures_and_invariants(tmp_path: Path):
    report = run_offline_research_team_study(tmp_path)
    assert report["schema_version"] == RESEARCH_TEAM_EVAL_SCHEMA_VERSION
    assert report["default_research_mode"] == DEFAULT_RESEARCH_MODE == "focused"
    assert report["cost_usd"] == 0.0
    assert report["model_calls"] == 0

    # 1. Strict lane isolation: workers never see peer summaries or chat transcripts
    iso = report["lane_isolation"]
    assert iso["isolated_from_peer_lanes"] is True
    assert iso["includes_chat_history"] is False
    assert iso["confirming_input_sha256"] != iso["contrary_input_sha256"]

    # 2. Interrupted partial result preserves completed lane, names unresolved question,
    #    never treats missing lane as negative evidence, never updates expert, and resumes on same handle
    partial = report["interrupted_partial_snapshot"]
    assert partial["state"] == "partial"
    assert partial["mcp_task_status"] == "input_required"
    assert partial["take_state"] == "running"
    assert partial["completed_lanes"] == ["lane_confirming"]
    assert partial["incomplete_lanes"] == ["lane_contrary"]
    assert len(partial["unresolved_questions"]) == 1
    assert partial["missing_lane_is_not_negative_evidence"] is True
    assert partial["expert_updated"] is False
    assert report["resumed_handle_id"] == partial["handle_id"]
    assert report["resumed_state"] == "final"
    for row in report["cases"]:
        focused = row["focused"]
        team = row["isolated_team"]
        assert focused["projection_basis"] == "sum_of_lanes"
        assert team["projection_basis"] == "sum_of_batch_maxima"
        assert focused["elapsed_ms"] == focused["projected_elapsed_ms"] == focused["summed_lane_ms"]
        assert team["projected_elapsed_ms"] == team["elapsed_ms"] <= team["summed_lane_ms"]
        assert focused["observed_wall_ms"] is team["observed_wall_ms"] is None
        if row["case_id"] == "interrupted_lane_resume":
            assert team["projected_elapsed_ms"] == max(290, 110) + 300
            assert team["summed_lane_ms"] == 290 + 110 + 300

    by_case = {row["case_id"]: row for row in report["cases"]}
    assert set(by_case) == {
        "obvious_answer",
        "later_correction",
        "syndicated_duplicate_urls",
        "interrupted_lane_resume",
    }

    # Case 1: Obvious answer -> both succeed at matched 2-call budget; zero expert mutation
    c1 = by_case["obvious_answer"]
    assert c1["focused"]["decision_changing_miss"] is False
    assert c1["isolated_team"]["decision_changing_miss"] is False
    assert c1["focused"]["total_model_calls"] == c1["isolated_team"]["total_model_calls"] == 2
    assert c1["isolated_team"]["duplicated_reads"] == 1
    assert c1["focused"]["expert_updated"] is False
    assert c1["isolated_team"]["expert_updated"] is False

    # Case 2: Later correction -> isolated team catches decision-changing advisory at same 2-call budget
    c2 = by_case["later_correction"]
    assert c2["focused"]["decision_changing_miss"] is True
    assert c2["isolated_team"]["decision_changing_miss"] is False
    assert c2["focused"]["total_model_calls"] == c2["isolated_team"]["total_model_calls"] == 2

    # Case 3: Syndicated duplicate URLs -> collapsed to 1 independent origin in both arms
    c3 = by_case["syndicated_duplicate_urls"]
    assert c3["focused"]["independent_origins"] == 1
    assert c3["isolated_team"]["independent_origins"] == 1
    assert c3["isolated_team"]["collapsed_syndicated_copies"] == 1

    # Case 4: Interrupted lane resumed on same handle -> final with decision-changing evidence intact
    c4 = by_case["interrupted_lane_resume"]
    assert c4["isolated_team"]["state"] == "final"
    assert c4["isolated_team"]["decision_changing_miss"] is False


def test_reread_on_synthesis_rejects_fabricated_or_missing_passages_and_tracks_in_progress(tmp_path: Path):
    corpus = CorpusStore("Verify Reread", storage_dir=tmp_path / "corpus")
    entry, _ = corpus.add(
        "Official protocol v1: idle timeout is 45 seconds.",
        origin_key="https://docs.proto.example/v1",
        url="https://docs.proto.example/v1",
        fetched_at="2026-05-01T00:00:00+00:00",
    )
    lane_in = build_isolated_lane_input(
        handle_id="take_reread_1",
        lane_id="lane_confirming",
        role="confirming",
        question="What is the idle timeout?",
        as_of="2026-06-01T00:00:00+00:00",
        scope="proto-v1",
        entries=[entry],
    )
    assert lane_in.isolated_from_peer_lanes is True
    assert lane_in.includes_chat_history is False

    # In-progress handle projects cleanly to working/running without transcript scraping
    working_res = synthesize_research_handle(
        handle_id="take_reread_1",
        mode="isolated_team",
        question="What is the idle timeout?",
        packets=[
            ResearchLanePacket(lane_id="lane_confirming", role="confirming", status="in_progress"),
            ResearchLanePacket(lane_id="lane_contrary", role="contrary", status="in_progress"),
        ],
        corpus=corpus,
    )
    assert working_res.state == "in_progress"
    assert working_res.mcp_task_status == "working"
    assert working_res.take_state == "running"
    assert working_res.expert_updated is False
    assert working_res.writes_canonical_state is False

    # Fabricated quote and missing SHA are rejected during source re-read on synthesis
    good_claim = LaneEvidenceClaim(
        claim="Idle timeout is 45 seconds.",
        supporting_passage="idle timeout is 45 seconds.",
        locator="v1#timeout",
        source_sha256=entry.sha256,
        source_url=entry.url,
        source_origin=entry.origin_key,
        observed_at=entry.fetched_at,
    )
    fabricated_claim = LaneEvidenceClaim(
        claim="Idle timeout is 900 seconds.",
        supporting_passage="idle timeout is 900 seconds.",
        locator="v1#timeout",
        source_sha256=entry.sha256,
        source_url=entry.url,
        source_origin=entry.origin_key,
        observed_at=entry.fetched_at,
    )
    missing_source_claim = LaneEvidenceClaim(
        claim="Missing source claim.",
        supporting_passage="anything",
        locator="absent#1",
        source_sha256="0" * 64,
        source_url="https://absent.example/x",
        source_origin="https://absent.example/x",
        observed_at="2026-05-01T00:00:00+00:00",
    )
    pkt = ResearchLanePacket(
        lane_id="lane_confirming",
        role="confirming",
        status="completed",
        claims=(good_claim, fabricated_claim, missing_source_claim),
        source_reads=(entry.sha256,),
        model_calls=1,
        elapsed_ms=200,
    )
    assert pkt.schema_version == LANE_PACKET_SCHEMA_VERSION
    partial = synthesize_research_handle(
        handle_id="take_reread_1",
        mode="isolated_team",
        question="What is the idle timeout?",
        packets=[
            pkt,
            ResearchLanePacket(
                lane_id="lane_contrary",
                role="contrary",
                status="interrupted",
                unresolved_question="Check whether v1.1 raised idle timeout.",
            ),
        ],
        corpus=corpus,
    )
    payload = partial.to_dict()
    assert payload["schema_version"] == TEAM_RESULT_SCHEMA_VERSION
    assert payload["state"] == "partial"
    assert len(payload["verified_claims"]) == 1
    assert len(payload["rejected_unverified_claims"]) == 2
    reasons = {item["reason"] for item in payload["rejected_unverified_claims"]}
    assert reasons == {"passage_not_found_on_reread", "source_bytes_missing"}

    final = resume_research_handle(
        partial,
        [ResearchLanePacket(lane_id="lane_contrary", role="contrary", status="completed", claims=(), model_calls=1)],
        corpus=corpus,
    )
    assert final.handle_id == partial.handle_id
    assert final.state == "final"
    assert final.resumed_from_partial is True
    assert final.mcp_task_status == "completed"
    assert final.take_state == "ready_for_review"
    assert final.expert_updated is False


def test_identical_lane_packets_cannot_establish_wall_time(tmp_path: Path):
    corpus = CorpusStore("Synthetic timing", storage_dir=tmp_path / "corpus")
    timing = []
    for start, finish in [(0, 100), (100, 200), (200, 300)]:
        result = synthesize_research_handle(
            handle_id="take_timing",
            mode="isolated_team",
            question="Measure?",
            corpus=corpus,
            packets=[
                ResearchLanePacket("a", "confirming", "completed", elapsed_ms=100),
                ResearchLanePacket("b", "contrary", "completed", elapsed_ms=finish - start),
            ],
        )
        assert result.metrics["projected_elapsed_ms"] == 100
        assert result.metrics["summed_lane_ms"] == 200
        assert result.metrics["observed_wall_ms"] is None
        legacy = replace(result, metrics={"elapsed_ms": 100})
        assert legacy.to_dict()["metrics"] == result.timing
        assert replace(legacy, lane_packets=()).timing["summed_lane_ms"] is None
        timing.append(result.timing)
        for invalid in (True, -1, 100.0):
            with pytest.raises(ValueError, match="Invalid projected"):
                replace(result, metrics={"elapsed_ms": invalid}).to_dict()
    assert timing[0] == timing[1] == timing[2]


def _claim_on(entry, passage: str) -> LaneEvidenceClaim:
    return LaneEvidenceClaim(
        claim=passage,
        supporting_passage=passage,
        locator="body",
        source_sha256=entry.sha256,
        source_url=entry.url,
        source_origin=entry.origin_key,
        observed_at=entry.fetched_at,
    )


def test_two_revisions_of_one_origin_are_one_independent_source(tmp_path: Path):
    """The same publisher saying a thing twice does not corroborate it."""
    corpus = CorpusStore("Revisions", storage_dir=tmp_path / "corpus")
    when = "2026-05-01T00:00:00+00:00"
    first, _ = corpus.add(
        "Limit is 32 kg. rev1", origin_key="url:vendor.example", url="https://vendor.example/a", fetched_at=when
    )
    second, _ = corpus.add(
        "Limit is 32 kg. rev2", origin_key="url:vendor.example", url="https://vendor.example/a", fetched_at=when
    )
    other, _ = corpus.add(
        "Limit is 32 kg per the regulator.",
        origin_key="url:regulator.example",
        url="https://regulator.example/r",
        fetched_at=when,
    )

    def synthesize(*entries):
        packet = ResearchLanePacket(
            lane_id="one",
            role="focused",
            status="completed",
            claims=tuple(_claim_on(entry, "Limit is 32 kg") for entry in entries),
        )
        return synthesize_research_handle(
            handle_id="take_revisions", mode="focused", question="What is the limit?", packets=[packet], corpus=corpus
        )

    same_origin = synthesize(first, second)
    assert len(same_origin.verified_claims) == 2
    assert same_origin.metrics["independent_origin_count"] == 1
    assert same_origin.metrics["same_origin_revisions"] == 1
    assert len(corpus.distinct_origins()) == 2

    two_origins = synthesize(first, second, other)
    assert two_origins.metrics["independent_origin_count"] == 2
    assert two_origins.metrics["same_origin_revisions"] == 1

    single = synthesize(first)
    assert single.metrics["independent_origin_count"] == 1
    assert single.metrics["same_origin_revisions"] == 0
