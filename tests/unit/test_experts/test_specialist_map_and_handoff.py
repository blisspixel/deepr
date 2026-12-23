"""Unit tests for Wave 5 authorized specialist map and peer handoff validation (#418)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from deepr.experts.corpus_store import CorpusStore, content_hash
from deepr.experts.research_team import (
    DEFAULT_RESEARCH_MODE,
    LaneEvidenceClaim,
    PeerHandoffQuestion,
    PeerHandoffReply,
    validate_peer_handoff,
)
from deepr.experts.specialist_map import (
    SPECIALIST_MAP_SCHEMA_VERSION,
    ReferralProvenance,
    SpecialistMapEntry,
    build_specialist_map,
    diff_specialist_maps,
)


def test_build_specialist_map_dedups_origins_strips_private_markers_and_diffs():
    origin_sha = "a" * 64
    rev_before = SpecialistMapEntry(
        stable_key="NetworkOps",
        chosen_name="Hazel",
        declared_scope=("retry policy", "PRIVATE_TOKEN_X should be hidden"),
        freshness_at="2026-12-20T00:00:00+00:00",
        last_evidence_version="v1-sha",
        open_questions=("Check Tern v3 keys",),
        material_uncertainty=("Limited Windows coverage", "secret marker PRIVATE_TOKEN_X"),
    )
    rev_other = SpecialistMapEntry(
        stable_key="StorageOps",
        chosen_name="Silas",
        declared_scope=("wal checkpoints",),
        freshness_at="2026-12-20T00:00:00+00:00",
        last_evidence_version="v2-sha",
        open_questions=("Measure truncation tail",),
        material_uncertainty=(),
    )
    referrals = [
        ReferralProvenance(
            from_expert="NetworkOps",
            to_expert="StorageOps",
            claim_id="c-dup-1",
            source_sha256=origin_sha,
            source_origin="https://example.org/shared-bulletin",
            prov_relation="wasDerivedFrom",
            supporting_passage="Manual section 4 specifies retry guardrails.",
        ),
        ReferralProvenance(
            from_expert="StorageOps",
            to_expert="NetworkOps",
            claim_id="c-dup-2",
            source_sha256=origin_sha,
            source_origin="https://example.org/shared-bulletin",
            prov_relation="wasAttributedTo",
            supporting_passage="Mirrored bulletin also says retry guardrails.",
            dissent="Window applies only with explicit key.",
        ),
        ReferralProvenance(
            from_expert="NetworkOps",
            to_expert="StorageOps",
            claim_id="c-private",
            source_sha256="b" * 64,
            source_origin="https://internal.local/PRIVATE_TOKEN_X",
            supporting_passage="PRIVATE_TOKEN_X internal credential.",
        ),
    ]
    before = build_specialist_map(
        [rev_before, rev_other],
        referrals=referrals,
        private_markers=("PRIVATE_TOKEN_X",),
    )
    assert before["schema_version"] == SPECIALIST_MAP_SCHEMA_VERSION
    assert before["contract"]["cost_usd"] == 0.0
    assert before["contract"]["infers_traits_or_availability"] is False
    assert before["independent_evidence_origins"] == 1
    assert before["origin_groups"] == {"https://example.org/shared-bulletin": ["c-dup-1", "c-dup-2"]}
    assert before["blocked_private_referrals"] == 1
    assert "PRIVATE_TOKEN_X" not in str(before)

    after = build_specialist_map(
        [rev_before, rev_other],
        referrals=referrals,
        withdrawn_shas=(origin_sha,),
        superseded_versions=("v1-sha",),
        private_markers=("PRIVATE_TOKEN_X",),
    )
    assert after["independent_evidence_origins"] == 0
    net_entry = next(e for e in after["specialists"] if e["stable_key"] == "NetworkOps")
    assert net_entry["status"] == "historical"

    delta = diff_specialist_maps(before, after)
    assert [c["stable_key"] for c in delta["changed_specialists"]] == ["NetworkOps"]
    assert delta["newly_historical_or_withdrawn_referrals"] == ["c-dup-1", "c-dup-2"]


def test_peer_handoff_verifies_rereads_dedups_origins_and_preserves_focused_default(tmp_path):
    assert DEFAULT_RESEARCH_MODE == "focused"
    corpus = CorpusStore("StorageOps", storage_dir=tmp_path / "storage_corpus")
    passage = "Observed 52-second WAL TRUNCATE pause exceeded 45s lease."
    late_passage = "Post-cutoff memo content that must not leak."
    entry, _ = corpus.add(
        passage,
        title="WAL Benchmark",
        url="https://example.org/wal",
        origin_key="https://example.org/wal",
        fetched_at="2026-12-10T00:00:00+00:00",
    )
    late_entry, _ = corpus.add(
        late_passage,
        title="Late Memo",
        url="https://example.org/late",
        origin_key="https://example.org/late",
        fetched_at="2026-12-25T00:00:00+00:00",
    )

    req = PeerHandoffQuestion(
        handoff_id="h-1",
        from_expert="NetworkOps",
        to_expert="StorageOps",
        question="Does WAL pause exceed retry lease?",
        as_of="2026-12-20T00:00:00+00:00",
        parent_budget_usd=0.0,
    )
    reply = PeerHandoffReply(
        handoff_id="h-1",
        responder_expert="StorageOps",
        disposition="admissible_packet",
        claims=(
            LaneEvidenceClaim(
                claim="WAL TRUNCATE pause exceeds 45s lease.",
                supporting_passage=passage,
                locator="section:wal",
                source_sha256=entry.sha256,
                source_url=entry.url,
                source_origin=entry.origin_key,
                observed_at="2026-12-10T00:00:00+00:00",
            ),
            LaneEvidenceClaim(
                claim="Duplicate origin claim.",
                supporting_passage=passage,
                locator="section:wal",
                source_sha256=entry.sha256,
                source_url=entry.url,
                source_origin=entry.origin_key,
                observed_at="2026-12-10T00:00:00+00:00",
            ),
            LaneEvidenceClaim(
                claim="Contains PRIVATE_TAG_99",
                supporting_passage=passage,
                locator="section:priv",
                source_sha256=entry.sha256,
                source_url=entry.url,
                source_origin=entry.origin_key,
                observed_at="2026-12-10T00:00:00+00:00",
            ),
            LaneEvidenceClaim(
                claim="Post-cutoff claim",
                supporting_passage=late_passage,
                locator="section:late",
                source_sha256=late_entry.sha256,
                source_url=late_entry.url,
                source_origin=late_entry.origin_key,
                observed_at="2026-12-25T00:00:00+00:00",
            ),
        ),
        model_calls=1,
        input_tokens=320,
        output_tokens=80,
        cost_usd=0.0,
    )
    checked = validate_peer_handoff(
        req,
        reply,
        to_corpus=corpus,
        private_markers=("PRIVATE_TAG_99",),
        shared_origin_hashes={content_hash(passage)},
    )
    assert checked["disposition"] == "admissible_packet"
    assert checked["default_research_mode"] == "focused"
    assert checked["writes_canonical_state"] is False
    assert len(checked["verified_claims"]) == 2
    assert all(item["duplicate_of_prior_origin"] is True for item in checked["verified_claims"])
    assert checked["new_independent_origins"] == 0
    assert [r["reason"] for r in checked["rejected_claims"]] == [
        "private_marker_blocked",
        "post_cutoff_or_undated",
    ]
    assert checked["metrics"] == {"model_calls": 1, "input_tokens": 320, "output_tokens": 80, "cost_usd": 0.0}

    with pytest.raises(ValueError, match="parent allowance"):
        validate_peer_handoff(
            req,
            PeerHandoffReply(handoff_id="h-1", responder_expert="StorageOps", disposition="declined", cost_usd=0.5),
            to_corpus=corpus,
        )
    assert datetime(2026, 12, 22, tzinfo=UTC) is not None
