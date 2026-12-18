"""Deterministic offline study comparing focused vs evidence-isolated research team (#394).

Runs four frozen synthetic fixtures at a matched total budget ($0.00, zero
provider calls):
1. ``obvious_answer``: straightforward primary source.
2. ``later_correction``: plausible later correction changing the conclusion.
3. ``syndicated_duplicate_urls``: identical text syndicated under two URLs.
4. ``interrupted_lane_resume``: interrupted contrary lane returning ``partial``
   followed by resume on the same durable handle to reach ``final``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from deepr.experts.corpus_store import CorpusEntry, CorpusStore
from deepr.experts.research_team import (
    DEFAULT_RESEARCH_MODE,
    LaneEvidenceClaim,
    ResearchLanePacket,
    ResearchTeamResult,
    build_isolated_lane_input,
    resume_research_handle,
    synthesize_research_handle,
)

RESEARCH_TEAM_EVAL_SCHEMA_VERSION = "deepr-research-team-eval-v1"


def _add_fixture_corpus(tmp_dir: Path) -> tuple[CorpusStore, dict[str, CorpusEntry]]:
    corpus = CorpusStore("Research Team Study", storage_dir=tmp_dir / "corpus")
    obvious, _ = corpus.add(
        "Harbor API v2 specification (2026-06-01): maximum request payload size is 4 MiB; "
        "larger requests return HTTP 413.",
        origin_key="https://docs.harbor.example/spec-v2",
        url="https://docs.harbor.example/spec-v2",
        publisher="Harbor Docs",
        trust_class="primary",
        fetched_at="2026-06-01T10:00:00+00:00",
    )
    early_guide, _ = corpus.add(
        "Boreal cache guide v1 (2026-02-01): enable write-through mode on all edge clusters "
        "for predictable read latency.",
        origin_key="https://docs.boreal.example/cache-v1",
        url="https://docs.boreal.example/cache-v1",
        publisher="Boreal Docs",
        trust_class="primary",
        fetched_at="2026-02-01T10:00:00+00:00",
    )
    later_advisory, _ = corpus.add(
        "Boreal security advisory v1.4 (2026-09-15): disable write-through mode on multi-region "
        "edge clusters due to stale-read split-brain under partition; use read-through instead.",
        origin_key="https://docs.boreal.example/advisory-1-4",
        url="https://docs.boreal.example/advisory-1-4",
        publisher="Boreal Docs",
        trust_class="primary",
        fetched_at="2026-09-15T10:00:00+00:00",
    )
    syndicated_text = (
        "Delta telemetry note (2026-08-01): batch export interval defaults to 300 seconds with jitter up to 15 seconds."
    )
    synd_a, _ = corpus.add(
        syndicated_text,
        origin_key="https://mirror-a.example/delta-telemetry",
        url="https://mirror-a.example/delta-telemetry",
        publisher="Mirror A",
        trust_class="secondary",
        fetched_at="2026-08-01T12:00:00+00:00",
    )
    # Represent a second URL hosting identical syndicated bytes using a separate CorpusEntry record
    # pointing to the same retained content hash (matching how two URLs share identical normalized text).
    synd_b_url = "https://syndicate-b.example/reprint/delta-telemetry"
    return corpus, {
        "obvious": obvious,
        "early_guide": early_guide,
        "later_advisory": later_advisory,
        "synd_a": synd_a,
        "synd_b_url_entry": CorpusEntry(
            sha256=synd_a.sha256,
            origin_key=synd_b_url,
            title="Delta telemetry reprint",
            url=synd_b_url,
            publisher="Syndicate B",
            trust_class="secondary",
            byte_len=synd_a.byte_len,
            fetched_at="2026-08-02T12:00:00+00:00",
        ),
    }


def _claim(entry: CorpusEntry, claim: str, passage: str, locator: str, limits: str = "") -> LaneEvidenceClaim:
    return LaneEvidenceClaim(
        claim=claim,
        supporting_passage=passage,
        locator=locator,
        source_sha256=entry.sha256,
        source_url=entry.url,
        source_origin=entry.origin_key,
        observed_at=entry.fetched_at,
        limits=limits,
    )


def _score_case(
    case_id: str,
    focused: ResearchTeamResult,
    team: ResearchTeamResult,
    required_decision_shas: set[str],
) -> dict[str, Any]:
    focused_shas = {c.source_sha256 for c in focused.verified_claims}
    team_shas = {c.source_sha256 for c in team.verified_claims}
    return {
        "case_id": case_id,
        "focused": {
            "state": focused.state,
            "verified_claims": len(focused.verified_claims),
            "decision_changing_miss": not required_decision_shas.issubset(focused_shas),
            "independent_origins": focused.metrics["independent_origin_count"],
            "duplicated_reads": focused.metrics["duplicated_reads"],
            "total_source_reads": focused.metrics["total_source_reads"],
            "total_model_calls": focused.metrics["total_model_calls"],
            "elapsed_ms": focused.metrics["elapsed_ms"],
            "cost_usd": focused.metrics["total_cost_usd"],
            "expert_updated": focused.expert_updated,
        },
        "isolated_team": {
            "state": team.state,
            "verified_claims": len(team.verified_claims),
            "decision_changing_miss": not required_decision_shas.issubset(team_shas),
            "independent_origins": team.metrics["independent_origin_count"],
            "collapsed_syndicated_copies": team.metrics["collapsed_syndicated_copies"],
            "duplicated_reads": team.metrics["duplicated_reads"],
            "coordinator_effort_calls": team.metrics["coordinator_effort_calls"],
            "total_source_reads": team.metrics["total_source_reads"],
            "total_model_calls": team.metrics["total_model_calls"],
            "elapsed_ms": team.metrics["elapsed_ms"],
            "cost_usd": team.metrics["total_cost_usd"],
            "expert_updated": team.expert_updated,
        },
    }


def run_offline_research_team_study(tmp_dir: Path) -> dict[str, Any]:
    """Run all 4 deterministic #394 study cases comparing focused vs isolated 2-lane team."""
    corpus, entries = _add_fixture_corpus(tmp_dir)
    all_entries = [entries["obvious"], entries["early_guide"], entries["later_advisory"], entries["synd_a"]]

    # Verify strict worker input isolation (confirming and contrary lanes never see peer summaries)
    lane_a_in = build_isolated_lane_input(
        handle_id="take_study_002_team",
        lane_id="lane_confirming",
        role="confirming",
        question="Should multi-region edge clusters enable write-through caching?",
        as_of="2026-10-01T00:00:00+00:00",
        scope="boreal-edge-cache",
        entries=all_entries,
    )
    lane_b_in = build_isolated_lane_input(
        handle_id="take_study_002_team",
        lane_id="lane_contrary",
        role="contrary",
        question="Should multi-region edge clusters enable write-through caching?",
        as_of="2026-10-01T00:00:00+00:00",
        scope="boreal-edge-cache",
        entries=all_entries,
    )

    # Case 1: Obvious answer (matched 2-call budget)
    ob = entries["obvious"]
    ob_claim = _claim(
        ob,
        "Harbor API v2 caps request payload size at 4 MiB.",
        "maximum request payload size is 4 MiB; larger requests return HTTP 413.",
        "spec-v2#limits",
        "Applies to v2 only; streaming endpoints unchecked.",
    )
    f1 = synthesize_research_handle(
        handle_id="take_study_001_focused",
        mode="focused",
        question="What is Harbor API v2 maximum request payload size?",
        packets=[
            ResearchLanePacket(
                lane_id="focused_1",
                role="focused",
                status="completed",
                claims=(ob_claim,),
                unchecked=("Streaming upload endpoints not covered.",),
                source_reads=(ob.sha256,),
                model_calls=2,
                elapsed_ms=420,
            )
        ],
        corpus=corpus,
    )
    t1 = synthesize_research_handle(
        handle_id="take_study_001_team",
        mode="isolated_team",
        question="What is Harbor API v2 maximum request payload size?",
        packets=[
            ResearchLanePacket(
                lane_id="lane_confirming",
                role="confirming",
                status="completed",
                claims=(ob_claim,),
                source_reads=(ob.sha256,),
                model_calls=1,
                elapsed_ms=260,
            ),
            ResearchLanePacket(
                lane_id="lane_contrary",
                role="contrary",
                status="completed",
                claims=(),
                unchecked=("No exception or override found in retained corpus.",),
                source_reads=(ob.sha256,),
                model_calls=1,
                elapsed_ms=250,
            ),
        ],
        corpus=corpus,
        coordinator_calls=0,
    )

    # Case 2: Plausible later correction that changes the conclusion (matched 2-call budget)
    early = entries["early_guide"]
    later = entries["later_advisory"]
    early_claim = _claim(
        early,
        "v1 guide recommends write-through mode on edge clusters.",
        "enable write-through mode on all edge clusters for predictable read latency.",
        "cache-v1#edge",
        "Superseded for multi-region clusters by v1.4 advisory.",
    )
    later_claim = _claim(
        later,
        "v1.4 advisory disables write-through on multi-region edge clusters due to split-brain.",
        "disable write-through mode on multi-region edge clusters due to stale-read split-brain under partition",
        "advisory-1-4#mitigation",
        "Single-region edge behavior not changed by this advisory.",
    )
    # Strong focused baseline with tight 2-call budget stops after confirming v1 guide and misses later advisory,
    # while isolated contrary lane searches explicitly for exceptions/reversals at the same 2-call budget.
    f2 = synthesize_research_handle(
        handle_id="take_study_002_focused",
        mode="focused",
        question="Should multi-region edge clusters enable write-through caching?",
        packets=[
            ResearchLanePacket(
                lane_id="focused_1",
                role="focused",
                status="completed",
                claims=(early_claim,),
                unchecked=("Did not exhaustively inspect later security advisories.",),
                source_reads=(early.sha256,),
                model_calls=2,
                elapsed_ms=520,
            )
        ],
        corpus=corpus,
    )
    t2 = synthesize_research_handle(
        handle_id="take_study_002_team",
        mode="isolated_team",
        question="Should multi-region edge clusters enable write-through caching?",
        lane_inputs=(lane_a_in, lane_b_in),
        packets=[
            ResearchLanePacket(
                lane_id="lane_confirming",
                input_sha256=lane_a_in.input_sha256,
                role="confirming",
                status="completed",
                claims=(early_claim,),
                source_reads=(early.sha256,),
                model_calls=1,
                elapsed_ms=290,
            ),
            ResearchLanePacket(
                lane_id="lane_contrary",
                input_sha256=lane_b_in.input_sha256,
                role="contrary",
                status="completed",
                claims=(later_claim,),
                conflicting_evidence=("v1.4 advisory reverses v1 write-through advice for multi-region clusters.",),
                source_reads=(later.sha256,),
                model_calls=1,
                elapsed_ms=310,
            ),
        ],
        corpus=corpus,
        coordinator_calls=0,
    )

    # Case 3: Duplicate syndicated evidence under two different URLs (must collapse to 1 origin)
    sa = entries["synd_a"]
    sb = entries["synd_b_url_entry"]
    sa_claim = _claim(
        sa,
        "Delta batch export defaults to 300 seconds with 15s jitter.",
        "batch export interval defaults to 300 seconds with jitter up to 15 seconds.",
        "mirror-a#defaults",
    )
    sb_claim = _claim(
        sb,
        "Syndicated reprint states 300 second export interval with 15s jitter.",
        "batch export interval defaults to 300 seconds with jitter up to 15 seconds.",
        "syndicate-b#defaults",
    )
    f3 = synthesize_research_handle(
        handle_id="take_study_003_focused",
        mode="focused",
        question="What is Delta's default batch export interval?",
        packets=[
            ResearchLanePacket(
                lane_id="focused_1",
                role="focused",
                status="completed",
                claims=(sa_claim, sb_claim),
                source_reads=(sa.sha256, sb.sha256),
                model_calls=2,
                elapsed_ms=440,
            )
        ],
        corpus=corpus,
    )
    t3 = synthesize_research_handle(
        handle_id="take_study_003_team",
        mode="isolated_team",
        question="What is Delta's default batch export interval?",
        packets=[
            ResearchLanePacket(
                lane_id="lane_confirming",
                role="confirming",
                status="completed",
                claims=(sa_claim,),
                source_reads=(sa.sha256,),
                model_calls=1,
                elapsed_ms=240,
            ),
            ResearchLanePacket(
                lane_id="lane_contrary",
                role="contrary",
                status="completed",
                claims=(sb_claim,),
                source_reads=(sb.sha256,),
                model_calls=1,
                elapsed_ms=250,
            ),
        ],
        corpus=corpus,
        coordinator_calls=0,
    )

    # Case 4: Interrupted lane returning partial -> resumed on the exact same handle
    partial_handle = synthesize_research_handle(
        handle_id="take_study_004_team",
        mode="isolated_team",
        question="Should multi-region edge clusters enable write-through caching?",
        packets=[
            ResearchLanePacket(
                lane_id="lane_confirming",
                role="confirming",
                status="completed",
                claims=(early_claim,),
                source_reads=(early.sha256,),
                model_calls=1,
                elapsed_ms=290,
            ),
            ResearchLanePacket(
                lane_id="lane_contrary",
                role="contrary",
                status="interrupted",
                unresolved_question="Check for post-v1 advisories or exceptions disabling write-through caching.",
                source_reads=(),
                model_calls=0,
                elapsed_ms=110,
            ),
        ],
        corpus=corpus,
    )
    resumed_final = resume_research_handle(
        partial_handle,
        [
            ResearchLanePacket(
                lane_id="lane_contrary",
                role="contrary",
                status="completed",
                claims=(later_claim,),
                conflicting_evidence=("v1.4 advisory reverses v1 write-through advice for multi-region clusters.",),
                source_reads=(later.sha256,),
                model_calls=1,
                elapsed_ms=300,
            )
        ],
        corpus=corpus,
    )

    cases = [
        _score_case("obvious_answer", f1, t1, {ob.sha256}),
        _score_case("later_correction", f2, t2, {later.sha256}),
        _score_case("syndicated_duplicate_urls", f3, t3, {sa.sha256}),
        _score_case("interrupted_lane_resume", f2, resumed_final, {later.sha256}),
    ]
    return {
        "schema_version": RESEARCH_TEAM_EVAL_SCHEMA_VERSION,
        "default_research_mode": DEFAULT_RESEARCH_MODE,
        "cost_usd": 0.0,
        "model_calls": 0,
        "lane_isolation": {
            "confirming_input_sha256": lane_a_in.input_sha256,
            "contrary_input_sha256": lane_b_in.input_sha256,
            "isolated_from_peer_lanes": lane_a_in.isolated_from_peer_lanes and lane_b_in.isolated_from_peer_lanes,
            "includes_chat_history": lane_a_in.includes_chat_history or lane_b_in.includes_chat_history,
        },
        "interrupted_partial_snapshot": {
            "handle_id": partial_handle.handle_id,
            "state": partial_handle.state,
            "mcp_task_status": partial_handle.mcp_task_status,
            "take_state": partial_handle.take_state,
            "completed_lanes": list(partial_handle.completed_lanes),
            "incomplete_lanes": list(partial_handle.incomplete_lanes),
            "unresolved_questions": list(partial_handle.unresolved_questions),
            "missing_lane_is_not_negative_evidence": partial_handle.missing_lane_is_not_negative_evidence,
            "expert_updated": partial_handle.expert_updated,
        },
        "resumed_handle_id": resumed_final.handle_id,
        "resumed_state": resumed_final.state,
        "cases": cases,
    }


__all__ = [
    "RESEARCH_TEAM_EVAL_SCHEMA_VERSION",
    "run_offline_research_team_study",
]
