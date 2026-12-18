"""Version-specific source support through the normal event writers."""

from datetime import UTC, datetime, timedelta

import pytest

from deepr.experts.beliefs import Belief, BeliefChange, BeliefStore, ConflictResolution
from deepr.experts.historical_evidence import pack_historical_evidence, reconstruct_endpoint_as_of
from deepr.experts.perspective import what_changed

ORIGINAL = "https://manual.example/limits"
NOTICE = "https://notice.example/revision"


def _belief():
    return Belief(id="limit", claim="Upload limit is 32 MB", confidence=0.93, decay_rate=0, evidence_refs=[ORIGINAL])


def _packet(store, instant):
    return pack_historical_evidence(store, observed_until=instant, belief_ref="limit")["matched_belief"]


def test_normal_writers_preserve_version_specific_support_across_restart(tmp_path):
    store = BeliefStore("Test", storage_dir=tmp_path)
    belief, created = store.add_belief(_belief())
    first = _packet(store, created.timestamp)
    assert first["evidence_refs"] == [ORIGINAL]
    assert first["trust_class"] == "tertiary"
    assert first["effective_confidence"] == belief.get_current_confidence() == 0.60
    corroborated = store.update_belief("limit", new_evidence="doc:replica")
    assert _packet(store, corroborated.timestamp)["effective_confidence"] == 0.80
    revised = store.revise_belief("limit", "Upload limit is 8 MB", 0.93, "Amended", evidence=NOTICE)
    assert belief.supporting_refs == [NOTICE]
    assert belief.get_current_confidence() == 0.60
    archived = store.archive_belief("limit")
    assert store.restore_belief("limit").supporting_refs == [NOTICE]
    restored = store.iter_events()[-1]
    reopened = BeliefStore("Test", storage_dir=tmp_path, read_only=True)
    assert _packet(reopened, created.timestamp) == first
    assert _packet(reopened, corroborated.timestamp)["evidence_refs"] == [ORIGINAL, "doc:replica"]
    assert _packet(reopened, archived.timestamp)["status"] == "archived"
    for event in [revised, restored]:
        state = _packet(reopened, event.timestamp)
        assert state["evidence_refs"] == [NOTICE]
        assert state["effective_confidence"] == state["trust_ceiling"] == 0.60
    delta = what_changed(reopened, created.timestamp - timedelta(seconds=1))
    assert delta.added[0]["confidence"] == 0.60
    assert delta.revised[0]["confidence"] == 0.80
    assert delta.revised[1]["old_confidence"] == 0.80
    assert delta.revised[1]["confidence"] == 0.60


@pytest.mark.parametrize(
    "alias",
    [
        "https://WWW.Manual.example:443/other",
        "https://manual.example./r",
        "https://u@another.example/",
        "https://[broken",
        "https://else.example:bad/",
        "attribution:speaker=b",
        "conflicting:doc:3",
        "a quotation with spaces",
    ],
)
def test_same_origin_and_invalid_identifiers_never_lift_support(tmp_path, alias):
    store = BeliefStore("Test", storage_dir=tmp_path)
    b = _belief()
    b.add_evidence(alias)
    _, created = store.add_belief(b)
    state = _packet(store, created.timestamp)
    assert state["independent_source_count"] == b._independent_source_count() == 1
    assert state["effective_confidence"] == b.get_current_confidence() == 0.60


@pytest.mark.parametrize(
    "snapshot",
    [None, {}, {"evidence_refs": "bad", "trust_class": "primary"}, {"evidence_refs": [{}], "trust_class": "primary"}],
)
def test_incomplete_legacy_replacement_cannot_inherit_a_tier(tmp_path, snapshot):
    store = BeliefStore("Test", storage_dir=tmp_path)
    now = datetime.now(UTC)
    store.changes.extend(
        [
            BeliefChange(
                "limit",
                "created",
                "old",
                0.9,
                timestamp=now - timedelta(days=1),
                snapshot={"trust_class": "primary", "evidence_refs": [ORIGINAL]},
            ),
            BeliefChange("limit", "revised", "new", 0.93, evidence=NOTICE, timestamp=now, snapshot=snapshot),
        ]
    )
    result = reconstruct_endpoint_as_of(store, "limit", as_of=now)
    assert result["confidence"] == 0.93
    assert result["trust_ceiling"] is None and result["effective_confidence"] is None
    assert ORIGINAL not in result["evidence_refs"]


@pytest.mark.parametrize("strategy", [ConflictResolution.NEWER_WINS, ConflictResolution.HIGHER_CONFIDENCE])
def test_replacement_separates_retained_lineage_from_current_evidence(tmp_path, strategy):
    store = BeliefStore("Test", storage_dir=tmp_path, conflict_resolution=strategy)
    original = _belief()
    original.trust_class = "primary"
    original.confidence = 0.51
    _, first = store.add_belief(original)
    b, change = store.add_belief(Belief(claim="Upload limit is 8 MB", confidence=0.99, evidence_refs=[NOTICE]))
    assert b.id == "limit" and b.claim == "Upload limit is 8 MB"
    assert b.supporting_refs == [NOTICE]
    assert b.trust_class == "tertiary"
    assert _packet(store, change.timestamp)["effective_confidence"] == 0.60
    reloaded = BeliefStore("Test", storage_dir=tmp_path)
    assert reloaded.beliefs["limit"].supporting_refs == [NOTICE]
    assert _packet(reloaded, first.timestamp)["trust_class"] == "primary"
    reloaded.update_belief("limit", new_evidence=ORIGINAL)
    assert reloaded.beliefs["limit"]._trust_ceiling() == 0.80
