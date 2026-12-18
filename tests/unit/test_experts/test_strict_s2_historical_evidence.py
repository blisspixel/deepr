"""Strict S2 historical evidence qualification against later endpoint changes (#387).

Verifies that ``pack_historical_evidence`` answers "what could the expert have
known on record cutoff T?" without leaking post-cutoff belief revisions,
confidence changes, or evidence additions, while preserving pre-cutoff changes,
retrospective views at later cutoffs, independent statements, device isolation,
and honest unknown-status disclosure for legacy endpoints.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

from deepr.experts.belief_edges import Edge
from deepr.experts.beliefs import Belief, BeliefChange, BeliefStore
from deepr.experts.historical_evidence import pack_historical_evidence, reconstruct_endpoint_as_of
from deepr.experts.perspective import temporal_edges
from deepr.experts.position_ledger import PositionLedger, record_brief
from tests.unit.test_experts.history_support import record_edges_when_observed

T_INITIAL = datetime(2026, 4, 1, 0, 0, tzinfo=UTC)
T_PRE_CUTOFF = datetime(2026, 4, 2, 12, 0, tzinfo=UTC)
T_CUTOFF = datetime(2026, 4, 4, 0, 0, tzinfo=UTC)
T_POST_CORRECTION = datetime(2026, 4, 8, 9, 0, tzinfo=UTC)
T_POST_CONFIDENCE = datetime(2026, 4, 9, 15, 0, tzinfo=UTC)
T_RETROSPECTIVE = datetime(2026, 4, 12, 0, 0, tzinfo=UTC)

SUBJECT_DATE = "2026-04-02T00:00:00+00:00"


def _append_timed_event(
    store: BeliefStore,
    change: BeliefChange,
) -> None:
    """Append a dated BeliefChange directly to the store's event log and change list."""
    from deepr.utils.atomic_io import append_jsonl_durable

    store.changes.append(change)
    append_jsonl_durable(store.events_path, change.to_dict(), fsync=True)
    store._snapshot.note_own_event()
    store._save()


def test_strict_s2_packet_invariant_across_post_cutoff_endpoint_mutations(tmp_path: Path) -> None:
    """Issue #387 synthetic offline hardware fixture."""
    store = BeliefStore("Hardware Fixture", storage_dir=tmp_path / "beliefs")
    ledger = PositionLedger("Hardware Fixture")

    # 1. Create tested old hardware configuration belief, its benchmark receipt,
    #    an independently captured vendor capacity statement, and an unrelated device.
    device_x = Belief(
        id="dev-x100",
        claim="OldRig-X100 sustained 42 tok/s under firmware 1.0",
        confidence=0.62,
        domain="hardware",
        evidence_refs=["receipt-x100-initial"],
    )
    receipt_x = Belief(
        id="rcpt-x100",
        claim="Synthetic benchmark log for OldRig-X100 firmware 1.0",
        confidence=0.80,
        domain="hardware",
        evidence_refs=["receipt-x100-initial"],
    )
    vendor_stmt = Belief(
        id="vendor-cap",
        claim="Vendor spec rates OldRig-X100 memory bandwidth at 512 GB/s",
        confidence=0.85,
        domain="hardware",
        evidence_refs=["vendor-datasheet-2026-03"],
    )
    device_y = Belief(
        id="dev-y200",
        claim="UnrelatedRig-Y200 sustained 110 tok/s under firmware 2.0",
        confidence=0.75,
        domain="hardware",
        evidence_refs=["receipt-y200-bench"],
    )
    receipt_y = Belief(
        id="rcpt-y200",
        claim="Synthetic benchmark log for UnrelatedRig-Y200",
        confidence=0.80,
        domain="hardware",
        evidence_refs=["receipt-y200-bench"],
    )

    for belief in (device_x, receipt_x, vendor_stmt, device_y, receipt_y):
        store.beliefs[belief.id] = belief
        store._index_belief(belief)
        _append_timed_event(
            store,
            BeliefChange(
                belief_id=belief.id,
                change_type="created",
                new_claim=belief.claim,
                new_confidence=belief.confidence,
                reason="initial capture",
                evidence=belief.evidence_refs[0],
                timestamp=T_INITIAL,
            ),
        )

    store.add_edge(
        device_x.id,
        receipt_x.id,
        "derived_from",
        provenance="receipt-x100-initial",
        temporal_context={
            "valid_from": "2026-04-01",
            "valid_until": "2026-04-30",
            "observed_at": T_INITIAL.isoformat(),
        },
    )
    store.add_edge(
        device_y.id,
        receipt_y.id,
        "derived_from",
        provenance="receipt-y200-bench",
        temporal_context={
            "valid_from": "2026-04-01",
            "valid_until": "2026-04-30",
            "observed_at": T_INITIAL.isoformat(),
        },
    )

    # 2. Positive control: pre-cutoff revision (before T_CUTOFF) MUST appear at T_CUTOFF.
    device_x.claim = "OldRig-X100 sustained 44 tok/s under firmware 1.0 after warmup fix"
    device_x.confidence = 0.68
    device_x.evidence_refs.append("receipt-x100-warmup")
    _append_timed_event(
        store,
        BeliefChange(
            belief_id=device_x.id,
            change_type="revised",
            old_claim="OldRig-X100 sustained 42 tok/s under firmware 1.0",
            new_claim=device_x.claim,
            old_confidence=0.62,
            new_confidence=0.68,
            reason="pre-cutoff warmup correction",
            evidence="receipt-x100-warmup",
            timestamp=T_PRE_CUTOFF,
        ),
    )
    store.add_edge(
        device_x.id,
        receipt_x.id,
        "derived_from",
        provenance="receipt-x100-warmup",
        temporal_context={
            "valid_from": "2026-04-01",
            "valid_until": "2026-04-30",
            "observed_at": T_PRE_CUTOFF.isoformat(),
        },
    )
    record_brief(
        ledger,
        [SimpleNamespace(question="What is OldRig-X100 throughput?", stance="44 tok/s after warmup")],
        at=T_PRE_CUTOFF.isoformat(),
        corpus_fingerprint="snap-pre-cutoff",
    )

    record_edges_when_observed(store)

    # Pack strict historical evidence at cutoff T BEFORE later mutations exist.
    before_packet = pack_historical_evidence(
        store,
        observed_until=T_CUTOFF,
        valid_at=SUBJECT_DATE,
        belief_ref=device_x.id,
        ledger=ledger,
    )
    assert before_packet["packet_boundary"] == "strict_historical"
    assert before_packet["total_edges"] == 1
    before_edge = before_packet["edges"][0]
    assert before_edge["source"]["claim"] == "OldRig-X100 sustained 44 tok/s under firmware 1.0 after warmup fix"
    assert before_edge["source"]["confidence"] == 0.68
    assert before_edge["source"]["last_observed_at"] == T_PRE_CUTOFF.isoformat()
    assert before_edge["provenance"] == ["receipt-x100-initial", "receipt-x100-warmup"]

    # 3. Post-cutoff mutations: append a benchmark correction applicable to the SAME old
    #    interval AND change the endpoint's current confidence after T_CUTOFF.
    device_x.claim = "OldRig-X100 actually sustained 31 tok/s (thermal throttling audit)"
    device_x.confidence = 0.91
    device_x.evidence_refs.append("receipt-x100-post-audit")
    _append_timed_event(
        store,
        BeliefChange(
            belief_id=device_x.id,
            change_type="revised",
            old_claim="OldRig-X100 sustained 44 tok/s under firmware 1.0 after warmup fix",
            new_claim=device_x.claim,
            old_confidence=0.68,
            new_confidence=0.82,
            reason="post-cutoff thermal audit correction",
            evidence="receipt-x100-post-audit",
            timestamp=T_POST_CORRECTION,
        ),
    )
    _append_timed_event(
        store,
        BeliefChange(
            belief_id=device_x.id,
            change_type="updated",
            old_claim=device_x.claim,
            new_claim=device_x.claim,
            old_confidence=0.82,
            new_confidence=0.91,
            reason="post-cutoff confidence boost",
            evidence="receipt-x100-post-confirm",
            timestamp=T_POST_CONFIDENCE,
        ),
    )
    store.add_edge(
        device_x.id,
        receipt_x.id,
        "derived_from",
        provenance="receipt-x100-post-audit",
        temporal_context={
            "valid_from": "2026-04-01",
            "valid_until": "2026-04-30",
            "observed_at": T_POST_CORRECTION.isoformat(),
        },
    )
    record_brief(
        ledger,
        [SimpleNamespace(question="What is OldRig-X100 throughput?", stance="31 tok/s under thermal audit")],
        at=T_POST_CORRECTION.isoformat(),
        corpus_fingerprint="snap-post-audit",
    )

    record_edges_when_observed(store)
    store._save()

    # 4. Reopen from disk and re-pack at the exact same cutoff T.
    reopened = BeliefStore("Hardware Fixture", storage_dir=tmp_path / "beliefs", read_only=True)
    reopened_ledger = PositionLedger.from_dict(ledger.to_dict())
    after_packet = pack_historical_evidence(
        reopened,
        observed_until=T_CUTOFF,
        valid_at=SUBJECT_DATE,
        belief_ref=device_x.id,
        ledger=reopened_ledger,
    )

    # Strict byte-for-byte invariance at cutoff T.
    assert json.dumps(before_packet, sort_keys=True) == json.dumps(after_packet, sort_keys=True)
    assert "thermal throttling" not in json.dumps(after_packet)
    assert after_packet["edges"][0]["source"]["confidence"] == 0.68
    # Unrelated device receipt cannot qualify the tested device.
    assert "receipt-y200-bench" not in json.dumps(after_packet)
    assert all(e["source_belief_id"] == device_x.id for e in after_packet["edges"])

    # 5. Same subject date with a later retrospective cutoff reflects the correction
    #    with explicit later observation dates.
    retro = pack_historical_evidence(
        reopened,
        observed_until=T_RETROSPECTIVE,
        valid_at=SUBJECT_DATE,
        belief_ref=device_x.id,
        ledger=reopened_ledger,
    )
    retro_edge = retro["edges"][0]
    assert retro_edge["source"]["claim"] == "OldRig-X100 actually sustained 31 tok/s (thermal throttling audit)"
    assert retro_edge["source"]["confidence"] == 0.91
    assert retro_edge["source"]["last_observed_at"] == T_POST_CONFIDENCE.isoformat()
    assert "receipt-x100-post-audit" in retro_edge["provenance"]
    assert any(ctx["observed_at"] == T_POST_CORRECTION.isoformat() for ctx in retro_edge["temporal_contexts"])

    # 6. Independent vendor capacity statement remains valid on its own terms.
    vendor_at_cutoff = reconstruct_endpoint_as_of(reopened, vendor_stmt.id, as_of=T_CUTOFF)
    vendor_retro = reconstruct_endpoint_as_of(reopened, vendor_stmt.id, as_of=T_RETROSPECTIVE)
    assert vendor_at_cutoff["status"] == "open"
    assert vendor_at_cutoff["claim"] == "Vendor spec rates OldRig-X100 memory bandwidth at 512 GB/s"
    assert vendor_at_cutoff == vendor_retro

    # 7. Existing temporal_edges qualifier API stays intact (renders live store endpoints).
    live_inspector = temporal_edges(reopened, observed_until=T_CUTOFF, valid_at=SUBJECT_DATE, belief_ref=device_x.id)
    assert live_inspector["total_edges"] == 1
    assert live_inspector["edges"][0]["source"]["claim"] == device_x.claim
    assert live_inspector["edges"][0]["provenance"] == ["receipt-x100-initial", "receipt-x100-warmup"]


def test_legacy_endpoint_without_revision_history_is_marked_unknown_not_copied(tmp_path: Path) -> None:
    """Endpoints lacking retained revision evidence must be marked unknown, never copied from now."""
    store = BeliefStore("Legacy Fixture", storage_dir=tmp_path / "beliefs")
    # Populate live beliefs directly without writing any revision events (simulates legacy store).
    legacy_a = Belief(id="leg-a", claim="Live mutated claim after T", confidence=0.95, domain="legacy")
    legacy_b = Belief(id="leg-b", claim="Live receipt claim", confidence=0.80, domain="legacy")
    store.beliefs[legacy_a.id] = legacy_a
    store.beliefs[legacy_b.id] = legacy_b
    edge = Edge(
        src_id=legacy_a.id,
        dst_id=legacy_b.id,
        edge_type="derived_from",
        provenance=["rcpt-1"],
        temporal_contexts=[{"valid_from": "2026-04-01", "observed_at": T_INITIAL.isoformat()}],
        provenance_observations=[
            {
                "provenance": "rcpt-1",
                "temporal_context": {"valid_from": "2026-04-01", "observed_at": T_INITIAL.isoformat()},
            }
        ],
    )
    store.edges[edge.key()] = edge
    record_edges_when_observed(store)
    store._save()

    packet = pack_historical_evidence(store, observed_until=T_CUTOFF, valid_at=SUBJECT_DATE)
    assert packet["total_edges"] == 1
    row = packet["edges"][0]
    assert row["status"] == "unknown"
    assert row["source"]["status"] == "unknown"
    assert row["source"]["claim"] is None
    assert row["source"]["confidence"] is None
    assert row["source"]["history_status"] == "unknown"
    assert "live state is omitted" in row["source"]["disclosure"].lower()
    assert "Live mutated claim after T" not in json.dumps(packet)


def test_backdated_observation_written_after_cutoff_stays_out_of_the_earlier_packet(tmp_path: Path) -> None:
    """A writer chooses the observation time it reports. It cannot choose when the store recorded it."""
    store = BeliefStore("Backdated Fixture", storage_dir=tmp_path / "beliefs")
    for belief_id in ("a", "b"):
        store.add_belief(
            Belief(id=belief_id, claim=f"Topic {belief_id} {belief_id * 9}", confidence=0.7, domain="d"), dedup=False
        )
    cutoff = datetime.now(UTC)
    before = pack_historical_evidence(store, observed_until=cutoff)

    store.add_belief(Belief(id="c", claim="Unrelated relay finding ccccc", confidence=0.7, domain="d"), dedup=False)
    store.add_edge(
        "a",
        "c",
        "derived_from",
        provenance="later-source",
        temporal_context={"observed_at": "2020-01-01T00:00:00Z"},
    )
    reopened = BeliefStore("Backdated Fixture", storage_dir=tmp_path / "beliefs", read_only=True)

    after = pack_historical_evidence(reopened, observed_until=cutoff)
    later = pack_historical_evidence(reopened, observed_until=datetime.now(UTC))

    assert before["total_edges"] == after["total_edges"] == 0
    assert after["edges"] == []
    assert later["total_edges"] == 1
    assert later["edges"][0]["provenance"] == ["later-source"]


def test_later_source_for_an_earlier_observation_is_not_attributed_before_it_was_recorded(tmp_path: Path) -> None:
    store = BeliefStore("Attribution Fixture", storage_dir=tmp_path / "beliefs")
    for belief_id in ("a", "b"):
        store.add_belief(
            Belief(id=belief_id, claim=f"Topic {belief_id} {belief_id * 9}", confidence=0.7, domain="d"), dedup=False
        )
    context = {"observed_at": "2020-01-01T00:00:00Z"}
    store.add_edge("a", "b", "supports", provenance="first-source", temporal_context=context)
    cutoff = datetime.now(UTC)
    store.add_edge("a", "b", "supports", provenance="second-source", temporal_context=context)
    store.add_edge("a", "b", "supports", provenance="first-source", temporal_context=context)
    reopened = BeliefStore("Attribution Fixture", storage_dir=tmp_path / "beliefs", read_only=True)

    at_cutoff = pack_historical_evidence(reopened, observed_until=cutoff)
    now = pack_historical_evidence(reopened, observed_until=datetime.now(UTC))

    assert at_cutoff["edges"][0]["provenance"] == ["first-source"]
    assert now["edges"][0]["provenance"] == ["first-source", "second-source"]
    (edge,) = reopened.edges.values()
    assert [record["provenance"] for record in edge.observation_records] == ["first-source", "second-source"]


def test_edge_without_record_times_falls_back_to_its_creation_time(tmp_path: Path) -> None:
    store = BeliefStore("Legacy Edge Fixture", storage_dir=tmp_path / "beliefs")
    context = {"observed_at": T_INITIAL.isoformat()}
    old = Edge("a", "b", "supports", temporal_contexts=[dict(context)], created_at=T_INITIAL)
    new = Edge("a", "c", "supports", temporal_contexts=[dict(context)], created_at=T_POST_CORRECTION)
    unreadable = Edge.from_dict(
        {
            **new.to_dict(),
            "dst_id": "d",
            "observation_records": [
                {"temporal_context": context, "provenance": "", "recorded_at": "not a time"},
                "junk",
            ],
        }
    )
    for edge in (old, new, unreadable):
        store.edges[edge.key()] = edge

    packet = pack_historical_evidence(store, observed_until=T_CUTOFF)

    assert [row["target_belief_id"] for row in packet["edges"]] == ["b"]
    assert unreadable.observation_records == []
