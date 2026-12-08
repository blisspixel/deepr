"""Regression tests for S2 historical evidence packing (2026-12-02)."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from deepr.experts.belief_edges import Edge
from deepr.experts.beliefs import Belief, BeliefStore
from deepr.experts.perspective import temporal_edges
from deepr.experts.position_ledger import PositionLedger, PositionVersion, record_brief
from deepr.experts.record_time import END_OF_TIME

CUTOFF = "2026-04-04T00:00:00+00:00"
WRITE_TIMES = [f"2026-04-{day:02}T00:00:00+00:00" for day in (1, 8, 10)]


def _snapshot(store: BeliefStore, ledger: PositionLedger) -> dict:
    (edge,) = temporal_edges(store, observed_until=CUTOFF, valid_at=CUTOFF)["edges"]
    (position,) = ledger.as_of(CUTOFF)
    fields = position.to_dict()
    return {
        "edge": {key: edge[key] for key in ("provenance", "temporal_contexts")},
        "position": {
            key: fields[key]
            for key in (
                "stance",
                "recorded_at",
                "superseded_at",
                "supersession_reason",
                "corpus_fingerprint",
                "corroborated_over",
            )
        },
    }


def test_historical_cutoff_bytes_match_before_and_after_later_writes(tmp_path: Path) -> None:
    """Exact 2026-12-02 temporal-replay fixture: before == after byte-for-byte."""
    store = BeliefStore("Fixture", storage_dir=tmp_path)
    endpoints: list[str] = []
    for claim in ("Catalog reading", "Dated bulletin"):
        belief, _ = store.add_belief(Belief(claim=claim, domain="fixture", confidence=0.5), check_conflicts=False)
        endpoints.append(belief.id)

    ledger = PositionLedger("Fixture")
    before: dict | None = None
    for count, (stamp, stance) in enumerate(
        zip(WRITE_TIMES, ("First edition", "First edition", "Revised edition"), strict=True), 1
    ):
        position = SimpleNamespace(question="Which catalog edition?", stance=stance)
        record_brief(ledger, [position], at=stamp, corpus_fingerprint=f"fixture-snapshot-{count}")
        if count <= 2:
            store.add_edge(
                endpoints[0],
                endpoints[1],
                "derived_from",
                provenance=f"fixture-source-{count}",
                temporal_context={"valid_from": "2026-04-01", "observed_at": stamp},
            )
        if count == 1:
            before = _snapshot(store, ledger)

    reloaded_store = BeliefStore("Fixture", storage_dir=tmp_path)
    reloaded_ledger = PositionLedger.from_dict(ledger.to_dict())
    after = _snapshot(reloaded_store, reloaded_ledger)

    assert before is not None
    assert json.dumps(before, sort_keys=True) == json.dumps(after, sort_keys=True)
    assert after["edge"]["provenance"] == ["fixture-source-1"]
    assert after["position"]["superseded_at"] == END_OF_TIME
    assert after["position"]["supersession_reason"] == ""
    assert after["position"]["corroborated_over"] == []

    # Retrospective history remains completely readable without cutoff filters.
    unfiltered = temporal_edges(reloaded_store)
    assert unfiltered["edges"][0]["provenance"] == ["fixture-source-1", "fixture-source-2"]
    assert len(unfiltered["edges"][0]["temporal_contexts"]) == 2

    thread_id = reloaded_ledger.versions[0].thread_id
    history = reloaded_ledger.history_of(thread_id)
    assert len(history) == 2
    assert history[0].superseded_at == WRITE_TIMES[2]
    assert history[0].supersession_reason == "revised"
    assert history[0].corroborated_over == ["fixture-snapshot-2"]
    assert history[1].stance == "Revised edition"
    assert reloaded_ledger.survived(thread_id) == 3

    # Cutoff after restatement but before revision includes snapshot-2 corroboration only.
    mid = reloaded_ledger.as_of("2026-04-09T00:00:00+00:00")
    assert len(mid) == 1
    assert mid[0].stance == "First edition"
    assert mid[0].corroborated_over == ["fixture-snapshot-2"]
    assert mid[0].superseded_at == END_OF_TIME
    assert mid[0].supersession_reason == ""


def test_legacy_unlinked_edge_and_corroboration_are_disclosed_not_leaked(tmp_path: Path) -> None:
    """Legacy data lacking observation timestamps is excluded from filtered provenance and disclosed."""
    store = BeliefStore("Legacy", storage_dir=tmp_path)
    a, _ = store.add_belief(Belief(claim="Legacy claim A", domain="legacy", confidence=0.5), check_conflicts=False)
    b, _ = store.add_belief(Belief(claim="Legacy claim B", domain="legacy", confidence=0.5), check_conflicts=False)
    legacy_edge = Edge.from_dict(
        {
            "src_id": a.id,
            "dst_id": b.id,
            "edge_type": "derived_from",
            "provenance": ["legacy-source-1", "legacy-source-2"],
            "temporal_contexts": [{"valid_from": "2026-04-01", "observed_at": "2026-04-01T00:00:00+00:00"}],
        }
    )
    store.edges[legacy_edge.key()] = legacy_edge

    filtered = temporal_edges(store, observed_until=CUTOFF, valid_at=CUTOFF)
    (edge_out,) = filtered["edges"]
    assert edge_out["provenance"] == []
    assert edge_out["unattributed_legacy_provenance"] == ["legacy-source-1", "legacy-source-2"]
    assert "cannot be placed before the cutoff" in edge_out["provenance_disclosure"]

    # Unfiltered retrospective view keeps legacy aggregate provenance intact.
    unfiltered = temporal_edges(store)
    assert unfiltered["edges"][0]["provenance"] == ["legacy-source-1", "legacy-source-2"]
    assert "unattributed_legacy_provenance" not in unfiltered["edges"][0]

    # Legacy PositionVersion without corroboration_events discloses unattributed corroborations.
    legacy_version = PositionVersion.from_dict(
        {
            "thread_id": "t1",
            "version_id": "v1",
            "question": "Legacy question?",
            "stance": "Legacy stance",
            "recorded_at": "2026-04-01T00:00:00+00:00",
            "superseded_at": "2026-04-10T00:00:00+00:00",
            "supersession_reason": "revised",
            "corpus_fingerprint": "fp-1",
            "corroborated_over": ["fp-legacy-later"],
        }
    )
    ledger = PositionLedger("Legacy", versions=[legacy_version])
    (projected,) = ledger.as_of(CUTOFF)
    assert projected.corroborated_over == []
    assert projected.unattributed_legacy_corroborations == ["fp-legacy-later"]
    assert projected.superseded_at == END_OF_TIME
    assert projected.supersession_reason == ""
