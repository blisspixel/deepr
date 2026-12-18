"""A handoff must preserve the evidence owner, date boundary and usage."""

from dataclasses import replace

import pytest

from deepr.experts.corpus_store import CorpusStore
from deepr.experts.research_team import (
    LaneEvidenceClaim,
    ResearchLanePacket,
    build_isolated_lane_input,
    resume_research_handle,
    synthesize_research_handle,
)


@pytest.fixture
def handoff(tmp_path):
    corpus = CorpusStore("Parcel", storage_dir=tmp_path / "owner")
    entry, _ = corpus.add(
        "Oak guests have a limit of 8 kg.",
        origin_key="manual",
        url="https://example.org/limit",
        fetched_at="2026-10-10T10:00:00Z",
    )
    claim = LaneEvidenceClaim(
        "8 kg", "limit of 8 kg", "rule", entry.sha256, entry.url, entry.origin_key, entry.fetched_at
    )
    done = ResearchLanePacket(
        "policy",
        "confirming",
        "completed",
        claims=(claim,),
        source_reads=(entry.sha256,),
        model_calls=1,
        elapsed_ms=550,
    )
    interrupted = ResearchLanePacket(
        "test", "contrary", "interrupted", source_reads=(entry.sha256,), model_calls=2, elapsed_ms=50, cost_usd=0.02
    )
    return corpus, done, interrupted


def _take(corpus, *packets):
    return synthesize_research_handle(
        handle_id="shipment",
        question="Resend?",
        mode="isolated_team",
        packets=packets,
        corpus=corpus,
        coordinator_calls=1,
    )


def test_manifest_observation_cutoff_precedes_dispatch(handoff):
    corpus, _, _ = handoff
    entry = corpus.active_entries()[0]
    args = dict(
        handle_id="take",
        lane_id="a",
        role="confirming",
        question="Resend?",
        scope="Oak",
        entries=[
            entry,
            replace(entry, title="future", fetched_at="2026-10-10T10:00:01Z"),
            replace(entry, title="undated", fetched_at=""),
        ],
    )
    manifest = build_isolated_lane_input(**args, as_of="2026-10-10T12:00:00+02:00").source_manifest
    assert len(manifest) == 1 and manifest[0]["origin_key"] == "manual"
    with pytest.raises(ValueError, match="cutoff"):
        build_isolated_lane_input(**args, as_of="invalid")


@pytest.mark.parametrize("field", ["source_origin", "source_url", "observed_at"])
def test_quoted_bytes_do_not_authenticate_lane_supplied_provenance(handoff, field):
    corpus, done, _ = handoff
    changed = replace(done.claims[0], **{field: "unbound"})
    result = _take(corpus, replace(done, claims=(changed,)))
    assert result.rejected_unverified_claims[0]["reason"] == "source_metadata_mismatch"
    assert not result.verified_claims and not result.independent_origin_hashes


def test_resume_is_incremental_and_rereads_prior_work(handoff):
    corpus, done, interrupted = handoff
    prior = _take(corpus, done, interrupted)
    corpus._source_path(done.source_reads[0]).write_text("Changed.", encoding="utf-8")
    new = replace(interrupted, status="completed", model_calls=1, cost_usd=0.01, elapsed_ms=100)
    final = resume_research_handle(prior, [new], corpus=corpus, additional_coordinator_calls=2)
    assert final.state == "final" and not final.verified_claims
    assert final.rejected_unverified_claims[0]["reason"] == "source_digest_mismatch"
    assert final.metrics["total_model_calls"] == 7
    assert final.metrics["total_cost_usd"] == 0.03
    assert final.metrics["total_source_reads"] == 3
    assert final.metrics["elapsed_ms"] == 650
    assert final.metrics["synthesis_rereads"] == 2
    assert prior.metrics["total_model_calls"] == 4
    with pytest.raises(ValueError, match="unfinished"):
        resume_research_handle(final, [new], corpus=corpus)


def test_refuse_replaced_roles_owners_and_completed_lanes(handoff, tmp_path):
    corpus, done, interrupted = handoff
    prior = _take(corpus, done, interrupted)
    for packets in [
        [done],
        [replace(interrupted, lane_id="extra")],
        [replace(interrupted, role="confirming")],
        [interrupted, interrupted],
    ]:
        with pytest.raises(ValueError, match="lane"):
            resume_research_handle(prior, packets, corpus=corpus)
    with pytest.raises(ValueError, match="different expert"):
        resume_research_handle(prior, [interrupted], corpus=CorpusStore("Peer", storage_dir=tmp_path / "other"))


@pytest.mark.parametrize(
    "bad",
    [
        {"model_calls": -1},
        {"model_calls": True},
        {"elapsed_ms": -1},
        {"cost_usd": -1},
        {"cost_usd": 10**400},
        {"status": "unknown"},
        {"role": "unknown"},
        {"cost_usd": float("nan")},
        {"cost_usd": float("inf")},
    ],
)
def test_resume_cannot_reduce_or_corrupt_consumed_capacity(handoff, bad):
    corpus, done, interrupted = handoff
    prior = _take(corpus, done, interrupted)
    with pytest.raises(ValueError):
        resume_research_handle(prior, [replace(interrupted, **bad)], corpus=corpus)
    with pytest.raises(ValueError):
        resume_research_handle(prior, [interrupted], corpus=corpus, additional_coordinator_calls=-1)


def test_sum_of_valid_costs_must_remain_finite(handoff):
    corpus, done, interrupted = handoff
    with pytest.raises(ValueError, match="total lane cost"):
        _take(corpus, replace(done, cost_usd=1e308), replace(interrupted, cost_usd=1e308))


def _assignment(corpus, packet, cutoff="2026-10-11"):
    return build_isolated_lane_input(
        handle_id="shipment",
        lane_id=packet.lane_id,
        role=packet.role,
        question="Resend?",
        as_of=cutoff,
        scope="Oak",
        entries=corpus.active_entries(),
    )


def _bound(corpus, task, packet):
    return synthesize_research_handle(
        handle_id="shipment",
        question="Resend?",
        mode="isolated_team",
        lane_inputs=[task],
        packets=[packet],
        corpus=corpus,
    )


def test_worker_may_not_use_later_material_already_in_the_same_expert(handoff):
    corpus, done, _ = handoff
    task = _assignment(corpus, done, "2026-10-01")
    assert not task.source_manifest
    packet = replace(done, input_sha256=task.input_sha256)
    for outside in (packet, replace(packet, claims=()), replace(packet, source_reads=())):
        with pytest.raises(ValueError, match="unassigned"):
            _bound(corpus, task, outside)
    with pytest.raises(ValueError, match="assignment"):
        _take(corpus, packet)


def test_resume_keeps_host_assignment_without_publishing_the_manifest(handoff):
    corpus, _, pending = handoff
    task = _assignment(corpus, pending)
    packet = replace(pending, input_sha256=task.input_sha256)
    prior = _bound(corpus, task, packet)
    assert prior.metrics["assignments_checked"]
    assert "source_manifest" not in str(prior.to_dict())
    finished = replace(packet, status="completed")
    for digest in ("", "stale"):
        with pytest.raises(ValueError, match="assignment"):
            resume_research_handle(prior, [replace(finished, input_sha256=digest)], corpus=corpus)
    result = resume_research_handle(prior, [finished], corpus=corpus)
    assert result.state == "final" and result.metrics["assignments_checked"]
    with pytest.raises(ValueError, match="assignment"):
        _bound(corpus, replace(task, scope="All"), packet)
    task.source_manifest[0]["url"] = "different"
    with pytest.raises(ValueError, match="assignment"):
        resume_research_handle(prior, [finished], corpus=corpus)
