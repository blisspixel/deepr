"""Version-specific source support through the normal event writers."""

import json
from datetime import UTC, datetime, timedelta

import pytest
from click.testing import CliRunner
from flask import Flask

from deepr.cli.commands.semantic.expert_knowledge import expert
from deepr.experts.beliefs import Belief, BeliefChange, BeliefStore, ConflictResolution
from deepr.experts.historical_evidence import pack_historical_evidence, reconstruct_endpoint_as_of
from deepr.experts.perspective import what_changed
from deepr.experts.profile import ExpertProfile, ExpertStore
from deepr.mcp.expert_knowledge_tools import get_expert_history_pack
from deepr.web.expert_v2_api import register_expert_v2_api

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
        "https://manual.example\u3002/r",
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


def test_replacement_never_combines_old_raw_confidence_with_new_trust(tmp_path):
    store = BeliefStore("Test", storage_dir=tmp_path, conflict_resolution=ConflictResolution.HIGHER_CONFIDENCE)
    store.add_belief(_belief())
    winner = Belief(claim="Upload limit is 8 MB", confidence=0.71, trust_class="primary", evidence_refs=[NOTICE])
    current, change = store.add_belief(winner)
    assert current.id == "limit" and current.claim == winner.claim
    assert current.confidence == change.new_confidence == 0.71
    assert _packet(store, change.timestamp)["effective_confidence"] == 0.71


@pytest.mark.asyncio
async def test_same_subject_date_across_record_cutoffs_in_public_readers(tmp_path, monkeypatch):
    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(tmp_path / "experts"))
    ExpertStore().save(ExpertProfile(name="Atlas", domain="Upload limits", vector_store_id="vs_test"))
    store = BeliefStore("Atlas")
    assert store.storage_dir.is_relative_to(tmp_path)
    _, created = store.add_belief(_belief(), check_conflicts=False, dedup=False)
    day = created.timestamp.date().isoformat()
    initial = _packet(store, created.timestamp)
    revised = store.revise_belief("limit", "Upload limit is 8 MB", 0.81, "Correction", evidence=NOTICE)
    recorded = store.events_path.read_bytes()
    app = Flask(__name__)
    register_expert_v2_api(app, lambda raw: (raw, None), app.logger)
    for event, expected in [(created, initial), (revised, _packet(store, revised.timestamp))]:
        at = event.timestamp.isoformat()
        filters = dict(valid_at=day, belief_ref="limit")
        mcp = await get_expert_history_pack(ExpertStore(), expert_name="Atlas", observed_until=at, **filters)
        web = app.test_client().get("/api/experts/Atlas/history-pack", query_string=dict(as_of=at, **filters))
        cli = CliRunner().invoke(
            expert, ["history-pack", "Atlas", "--as-of", at, "--valid-at", day, "--belief", "limit", "--json"]
        )
        assert cli.exit_code == 0, cli.output
        for packet in [mcp, web.get_json(), json.loads(cli.output)]:
            assert packet["matched_belief"] == expected
            assert packet["matched_belief"]["evidence_refs"] == ([ORIGINAL] if event is created else [NOTICE])
            assert packet["matched_belief"]["effective_confidence"] == 0.60
    assert store.events_path.read_bytes() == recorded


def test_legacy_truncation_cannot_establish_that_a_claim_did_not_exist(tmp_path):
    store = BeliefStore("Test", storage_dir=tmp_path)
    now = datetime.now(UTC)
    store.changes.extend(
        BeliefChange("limit", "updated", "later", 0.93, timestamp=now, evidence=NOTICE) for _ in range(100)
    )
    state = reconstruct_endpoint_as_of(store, "limit", as_of=now - timedelta(days=1))
    assert state["history_status"] == "unknown"
    assert "truncated" in state["disclosure"]
    assert state["confidence"] is None and state["evidence_refs"] == []


@pytest.mark.parametrize("tier,raw", [("primary", 0.45), ("tertiary", 0.99)])
def test_losing_numeric_alternative_cannot_corroborate_the_retained_version(tmp_path, tier, raw):
    store = BeliefStore("Test", storage_dir=tmp_path)
    store.add_belief(_belief())
    retained, change = store.add_belief(
        Belief(claim="Upload limit is 8 MB", confidence=raw, trust_class=tier, evidence_refs=[NOTICE])
    )
    assert retained.id == "limit" and change is None
    assert retained.supporting_refs == [ORIGINAL]
    assert retained.get_current_confidence() == 0.60
    assert len(list(store.iter_events())) == 1


def test_scorecard_fallback_uses_the_same_origin_rules():
    from deepr.experts.quality_scorecard import _belief_independent_source_count

    assert _belief_independent_source_count(object(), [ORIGINAL, "https://www.manual.example./", "attribution:X"]) == 1


def test_different_wording_and_lower_confidence_cannot_upgrade_the_source_tier(tmp_path):
    store = BeliefStore("Test", storage_dir=tmp_path)
    store.add_belief(Belief(claim="Oak kiosk supports guest service", confidence=0.9, evidence_refs=[ORIGINAL]))
    retained, change = store.add_belief(
        Belief(
            claim="Oak kiosk supports staffed service", confidence=0.4, trust_class="primary", evidence_refs=[NOTICE]
        )
    )
    assert change is None and retained.trust_class == "tertiary"
    assert retained.supporting_refs == [ORIGINAL]


def test_same_tier_near_match_without_numbers_cannot_lift_the_retained_ceiling(tmp_path):
    """Uploads and downloads differ by one word. A second source for one is not a second source for the other."""
    store = BeliefStore("Test", storage_dir=tmp_path)
    kept, _ = store.add_belief(
        Belief(
            claim="The gateway retries failed uploads automatically after a timeout",
            confidence=0.9,
            decay_rate=0,
            evidence_refs=["https://vendor-a.example/doc"],
        )
    )
    assert kept.get_current_confidence() == 0.60

    retained, change = store.add_belief(
        Belief(
            claim="The gateway retries failed downloads automatically after a timeout",
            confidence=0.5,
            decay_rate=0,
            evidence_refs=["https://forum-b.example/post"],
        )
    )

    assert retained.id == kept.id and change is None
    assert retained.claim.count("uploads") == 1
    assert retained.supporting_refs == ["https://vendor-a.example/doc"]
    assert retained.get_current_confidence() == 0.60


def test_identical_wording_still_gains_a_second_source(tmp_path):
    store = BeliefStore("Test", storage_dir=tmp_path)
    claim = "The gateway retries failed uploads automatically after a timeout"
    store.add_belief(Belief(claim=claim, confidence=0.9, decay_rate=0, evidence_refs=["https://vendor-a.example/doc"]))

    retained, change = store.add_belief(
        Belief(
            claim=f"  {claim.upper()}  ", confidence=0.5, decay_rate=0, evidence_refs=["https://forum-b.example/post"]
        )
    )

    assert change is not None
    assert retained.supporting_refs == ["https://vendor-a.example/doc", "https://forum-b.example/post"]
    assert retained.get_current_confidence() == 0.80


def test_acquire_retain_and_replay_use_one_publisher(tmp_path):
    from deepr.cli.commands.semantic.expert_study import _default_origin_key
    from deepr.experts.corpus_acquire import _origin_key_for

    alias = "https://WWW.MANUAL.example.:443/other"
    assert _origin_key_for(alias) == _default_origin_key(alias, tmp_path) == "url:manual.example"
    store = BeliefStore("Test", storage_dir=tmp_path)
    original = _belief()
    original.add_evidence(alias)
    _, created = store.add_belief(original)
    assert _packet(store, created.timestamp)["independent_source_count"] == 1


@pytest.mark.parametrize("confidence", [0.5, 0.95])
def test_verified_paraphrases_preserve_both_sources_on_the_exact_target(tmp_path, confidence):
    from deepr.experts.report_absorber_commit import StagedAbsorption, commit_staged_absorptions

    store = BeliefStore("Test", storage_dir=tmp_path)
    original, first = store.add_belief(_belief())
    candidate = Belief(
        claim="Upload limit equals 32 MB", confidence=confidence, trust_class="secondary", evidence_refs=[NOTICE]
    )
    staged = StagedAbsorption(candidate, merge_target=(original.id, original.claim))
    result = commit_staged_absorptions(store, [staged], report_id="example")
    assert result[0].outcome == "merged"
    assert candidate.claim == "Upload limit equals 32 MB"
    reopened = BeliefStore("Test", storage_dir=tmp_path, read_only=True)
    assert _packet(reopened, first.timestamp)["evidence_refs"] == [ORIGINAL]
    after = _packet(reopened, reopened.iter_events()[-1].timestamp)
    assert after["claim"] == "Upload limit is 32 MB"
    assert after["evidence_refs"] == [ORIGINAL, NOTICE]


def test_same_form_ignores_case_punctuation_and_articles_only():
    from deepr.experts.belief_support import same_claim_form

    assert same_claim_form("Python is a popular language.", "python is popular language")
    assert not same_claim_form("Retries failed uploads", "Retries failed downloads")
    assert not same_claim_form("Supports v2.1", "Supports v2.2")
    assert not same_claim_form("The API is stable", "The API is not stable")
    assert not same_claim_form("", "")
