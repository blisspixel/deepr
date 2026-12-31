"""The historical cutoff applies to this synthesis, even on an unchanged study."""

from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import replace

import pytest

from deepr.evals.brief_freshness_eval import build_freshness_fixture
from deepr.experts import brief_freshness
from deepr.experts.brief import assemble_brief
from deepr.experts.brief_contracts import ExpertBrief
from deepr.experts.brief_delta import delta_rebrief
from deepr.experts.brief_freshness import BriefFreshnessReceipt, build_freshness_receipt, evaluate_brief_freshness
from deepr.experts.corpus_store import CorpusStore

FIRST = "2026-01-16T00:25:30.123456+00:00"
SECOND = "2026-01-16T01:00:00Z"


@pytest.fixture
def snapshot(tmp_path):
    fx = build_freshness_fixture(tmp_path)
    return fx["brief_v1"], {"study": fx["study_v1"], "entries": [fx["entries"]["v1_manual"]]}


def test_finish_time_and_revised_snapshot_on_same_study(snapshot, monkeypatch):
    brief, inputs = snapshot
    times = iter([FIRST, SECOND])
    monkeypatch.setattr(brief_freshness, "utc_now", lambda: next(times))
    brief.freshness_receipt = build_freshness_receipt(brief, **inputs).to_dict()
    original = ExpertBrief.from_dict(json.loads(json.dumps(brief.to_dict())))
    assert original.freshness_receipt["generated_at"] == FIRST
    before = evaluate_brief_freshness(original, as_of="2026-01-15T16:25:30.123455-08:00", **inputs)
    assert before.status == "brief_postdates_cutoff"
    assert not before.usable_for_as_of and before.fallback_to_sources
    assert evaluate_brief_freshness(original, as_of="2026-01-16T05:55:30.123456+05:30", **inputs).usable_for_as_of

    brief.positions[0].stance = "A later conclusion on the very same material."
    stale = evaluate_brief_freshness(brief, as_of=FIRST, **inputs)
    assert stale.status == "unverified_brief_availability"
    assert not stale.usable_for_as_of and not stale.position_statuses
    brief.freshness_receipt = build_freshness_receipt(brief, **inputs).to_dict()
    assert brief.freshness_receipt["generated_at"] == SECOND
    assert not evaluate_brief_freshness(brief, as_of=FIRST, **inputs).usable_for_as_of
    assert evaluate_brief_freshness(brief, as_of=SECOND, **inputs).usable_for_as_of
    assert evaluate_brief_freshness(original, as_of=FIRST, **inputs).usable_for_as_of
    assert evaluate_brief_freshness(brief, **inputs).usable_for_current


@pytest.mark.parametrize("stamp", ["2026-01-16T00:00:00Z", FIRST])
def test_unmarked_legacy_time_never_promotes_itself_on_read(snapshot, stamp):
    brief, inputs = snapshot
    brief.freshness_receipt.pop("synthesis_sha256", None)
    brief.freshness_receipt["generated_at"] = stamp
    expected = deepcopy(brief.to_dict())
    receipt = BriefFreshnessReceipt.from_dict(brief.freshness_receipt)
    assert receipt and "synthesis_sha256" not in receipt.to_dict()
    held = evaluate_brief_freshness(brief, as_of=SECOND, **inputs)
    assert held.status == "unverified_brief_availability"
    assert not held.usable_for_as_of and held.fallback_to_sources
    assert evaluate_brief_freshness(brief, **inputs).status == "fresh"
    assert brief.to_dict() == expected


@pytest.mark.parametrize("stamp", ["unknown", "2026-01-16", "2026-01-16T00:03:00", "2026-01-15T23:59:00Z"])
def test_ambiguous_or_impossible_generation_time_is_held(snapshot, stamp):
    brief, inputs = snapshot
    brief.freshness_receipt = build_freshness_receipt(brief, generated_at=stamp, **inputs).to_dict()
    verdict = evaluate_brief_freshness(brief, as_of=SECOND, **inputs)
    assert verdict.status == "unverified_brief_availability"
    assert verdict.fallback_to_sources and not verdict.usable_for_as_of


def test_missing_or_changed_time_and_invalid_cutoff(snapshot):
    brief, inputs = snapshot
    brief.freshness_receipt["generated_at"] = FIRST
    assert not evaluate_brief_freshness(brief, as_of=SECOND, **inputs).usable_for_as_of
    with pytest.raises(ValueError, match="cutoff"):
        evaluate_brief_freshness(brief, as_of="bad", **inputs)
    del brief.freshness_receipt["generated_at"]
    assert evaluate_brief_freshness(brief, as_of=SECOND, **inputs).status == "unbound_missing_receipt"


@pytest.mark.parametrize("stamp,eligible", [(FIRST, True), ("2026-01-15T23:59:00Z", False)])
def test_loaded_study_cannot_change_synthesis_time(snapshot, stamp, eligible):
    brief, inputs = snapshot
    brief.freshness_receipt = build_freshness_receipt(brief, generated_at=stamp, **inputs).to_dict()
    restored = ExpertBrief.from_dict(json.loads(json.dumps(brief.to_dict())))
    for study in (replace(inputs["study"], started_at=SECOND), None, inputs["study"]):
        verdict = evaluate_brief_freshness(restored, study=study, entries=inputs["entries"], as_of=FIRST)
        assert verdict.usable_for_as_of is eligible
        assert verdict.fallback_to_sources is not eligible


def test_invalid_original_run_clock_cannot_be_repaired_by_a_later_read(snapshot):
    brief, inputs = snapshot
    study = replace(inputs["study"], started_at="unknown")
    brief.freshness_receipt = build_freshness_receipt(
        brief, generated_at=FIRST, study=study, entries=inputs["entries"]
    ).to_dict()
    assert evaluate_brief_freshness(brief, as_of=SECOND, **inputs).status == "unverified_brief_availability"


async def test_full_and_delta_synthesis_have_separate_availability(tmp_path, snapshot, monkeypatch):
    template, inputs = snapshot
    study = inputs["study"]
    corpus = CorpusStore(template.expert_name, storage_dir=tmp_path / "manual")
    manual, _ = corpus.add(
        "Retries are safe by default on Windows agents.",
        origin_key="https://docs.tern.example/manual",
        fetched_at="2026-01-15T10:00:00Z",
    )
    study.findings[0].corpus_shas = [manual.sha256]
    inputs["entries"] = [manual]
    monkeypatch.setattr(brief_freshness, "utc_now", lambda: FIRST)
    original = assemble_brief(
        {"positions": [template.positions[0].to_dict()]}, expert_name=template.expert_name, result=study, corpus=corpus
    )

    async def revise(_prompt):
        monkeypatch.setattr(brief_freshness, "utc_now", lambda: SECOND)
        operation = {
            "action": "revise",
            "alias": "P1",
            "reason": "Limit the statement to the documented platform.",
            "changed_fields": ["stance"],
            "stance": "Only Windows default retries were documented.",
            "supported_by": ["F1"],
        }
        return json.dumps({"reasoning": "Clarify the scope.", "ops": [operation]})

    result = await delta_rebrief(
        expert_name=template.expert_name,
        prior_brief=original,
        prior_positions=original.positions,
        result=study,
        corpus=corpus,
        completion=revise,
    )
    revised = ExpertBrief.from_dict(result.brief.to_dict())
    assert revised.positions[0].stance != original.positions[0].stance
    assert evaluate_brief_freshness(original, as_of=FIRST, **inputs).usable_for_as_of
    assert evaluate_brief_freshness(revised, as_of=FIRST, **inputs).status == "brief_postdates_cutoff"
    assert evaluate_brief_freshness(revised, as_of=SECOND, **inputs).usable_for_as_of
