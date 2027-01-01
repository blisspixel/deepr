"""A historical comparison has one event snapshot and one stable, bounded selection."""

from datetime import UTC, datetime
from unittest.mock import Mock

import pytest

from deepr.experts import historical_evidence as history
from deepr.experts.belief_edges import Edge
from deepr.experts.beliefs import BeliefChange, BeliefStore

EARLY = datetime(2026, 10, 1, tzinfo=UTC)
LATE = datetime(2026, 10, 10, tzinfo=UTC)


def _edge(store, source, when):
    edge = Edge(source, "target", "supports", temporal_contexts=[{"observed_at": when.isoformat()}], created_at=when)
    store.edges[edge.key()] = edge


def _compare(store, **kwargs):
    return history.diff_historical_evidence(store, from_as_of=EARLY, to_as_of=LATE, **kwargs)


def test_early_sorting_edge_does_not_displace_a_real_relationship(tmp_path):
    store = BeliefStore("Test", storage_dir=tmp_path)
    for number in range(201):
        _edge(store, f"s{number:04}", LATE if number == 0 else EARLY)
    diff = _compare(store)
    assert diff["summary"]["edges_added"] == 1
    assert diff["summary"]["edges_unchanged"] == 200
    assert diff["summary"]["edges_removed"] == 0
    assert not diff["edges"]["details_truncated"]
    assert [row["source_belief_id"] for row in diff["edges"]["added"]] == ["s0000"]


def test_detail_cap_does_not_hide_total_changed_edges(tmp_path):
    store = BeliefStore("Test", storage_dir=tmp_path)
    for number in range(207):
        _edge(store, f"s{number:04}", LATE)
    diff = _compare(store)
    assert len(diff["edges"]["added"]) == 200
    assert diff["edges"]["details_truncated"]
    assert diff["summary"]["edges_added"] == diff["edges"]["total_added"] == 207
    assert diff["edges"]["added"][-1]["source_belief_id"] == "s0199"


@pytest.fixture
def two_claims(tmp_path):
    store = BeliefStore("Test", storage_dir=tmp_path)
    store.changes.extend(
        [
            BeliefChange("oak", "created", "Original weight rule", 0.6, timestamp=EARLY),
            BeliefChange("other", "created", "Separate service", 0.6, timestamp=EARLY),
            BeliefChange("oak", "revised", "Amended allowance", 0.6, timestamp=LATE),
            BeliefChange("other", "revised", "Secret exception", 0.7, timestamp=LATE),
        ]
    )
    _edge(store, "oak", EARLY)
    _edge(store, "other", LATE)
    return store


@pytest.mark.parametrize("ref", ["oak", "Original weight rule", "Amended allowance"])
def test_id_or_either_version_stays_on_one_claim(two_claims, ref):
    ledger = Mock()
    result = _compare(two_claims, belief_ref=ref, ledger=ledger)
    assert "Secret exception" not in str(result)
    ledger.as_of.assert_not_called()
    assert result["summary"]["edges_unchanged"] == 1
    assert result["summary"]["edges_added"] == result["summary"]["edges_removed"] == 0
    assert [r["belief_id"] for r in result["beliefs"]["revised"]] == ["oak"]


def test_missing_filter_never_falls_back_to_the_whole_expert(two_claims):
    result = _compare(two_claims, belief_ref="absent")
    assert not any(result["summary"].values())
    with pytest.raises(ValueError, match="edge_type"):
        _compare(two_claims, edge_type="unknown")


@pytest.mark.parametrize("ref", ["oak", "Amended allowance", "absent"])
def test_belief_packet_never_includes_unrelated_position_evidence(two_claims, ref):
    ledger = Mock()
    ledger.as_of.return_value = []
    packet = history.pack_historical_evidence(two_claims, observed_until=LATE, belief_ref=ref, ledger=ledger)
    ledger.as_of.assert_not_called()
    assert "positions" not in packet
    assert "Secret exception" not in str(packet)
    assert packet["returned_edges"] == (0 if ref == "absent" else 1)


def test_whole_history_retains_original_source_digest_while_filtered_packet_omits_it(two_claims):
    from deepr.experts.corpus_store import content_hash
    from deepr.experts.position_ledger import PositionLedger, PositionVersion

    digest = content_hash("An unrelated position's retained source.")
    version = PositionVersion(
        thread_id="separate",
        version_id="first",
        question="Unrelated topic",
        stance="Independent decision",
        supported_by=["f1"],
        source_shas=[digest],
        recorded_at=EARLY.isoformat(),
    )
    ledger = PositionLedger("Test", versions=[version])
    whole = history.pack_historical_evidence(two_claims, observed_until=LATE, ledger=ledger)
    assert whole["positions"][0]["source_shas"] == [digest]
    filtered = history.pack_historical_evidence(two_claims, observed_until=LATE, belief_ref="oak", ledger=ledger)
    assert filtered["matched_belief"]["claim"] == "Amended allowance"
    assert digest not in str(filtered)
    assert "Independent decision" not in str(filtered)


def test_single_event_read_and_lazy_replay_for_bounded_results(two_claims, monkeypatch):
    load = Mock(wraps=history._store_change_history)
    replay = Mock(wraps=history._reconstruct_from_events)
    monkeypatch.setattr(history, "_store_change_history", load)
    monkeypatch.setattr(history, "_reconstruct_from_events", replay)
    _compare(two_claims, belief_ref="oak")
    load.assert_called_once_with(two_claims)
    assert [call.args[0] for call in replay.call_args_list] == ["oak", "oak"]
    replay.reset_mock()
    packet = history.pack_historical_evidence(two_claims, observed_until=LATE, limit=1)
    assert packet["returned_edges"] == 1 and packet["total_edges"] == 2
    assert [call.args[0] for call in replay.call_args_list] == ["oak", "target"]
    replay.reset_mock()
    history.pack_historical_evidence(two_claims, observed_until=LATE, belief_ref="other")
    assert [call.args[0] for call in replay.call_args_list] == ["other", "target"]
