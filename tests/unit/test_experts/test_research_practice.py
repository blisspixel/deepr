"""What an expert does to stay expert, rather than what it knows.

The split under test throughout: which sources it follows is measured and not
the model's call, while what it chases and where its attention goes is entirely
the model's. Letting a model rank sources would reintroduce exactly the
guessing that measuring them replaced.
"""

import pytest

from deepr.experts.research_practice import (
    DEPTH_DEEPENING,
    DEPTH_MAINTAINING,
    PURSUIT_ABANDONED,
    PURSUIT_ANSWERED,
    Interest,
    PracticeHeld,
    Pursuit,
    ResearchPractice,
    Watch,
    apply_practice_update,
    build_practice_prompt,
    open_pursuits,
    render_practice,
    resolve_pursuit,
    set_interests,
    strict_practice_snapshot,
    update_watches,
    validate_practice_reply,
)

AT = "2026-08-09T00:00:00+00:00"


def _practice(**overrides) -> ResearchPractice:
    practice = ResearchPractice(expert_name="E")
    for key, value in overrides.items():
        setattr(practice, key, value)
    return practice


class TestPursuitsAreChoicesNotGaps:
    def test_a_pursuit_records_why_it_matters(self):
        """A gap is missing material. A pursuit is something it chose to care about."""
        practice = _practice()
        open_pursuits(practice, ["Does X scale?"], origin="viva", at=AT, why="it decides position 3")

        assert practice.pursuits[0].why_it_matters == "it decides position 3"
        assert practice.pursuits[0].origin == "viva"

    def test_the_same_question_does_not_open_twice(self):
        practice = _practice()
        open_pursuits(practice, ["Does X scale?"], origin="viva", at=AT)
        added = open_pursuits(practice, ["does x scale"], origin="profile", at=AT)

        assert added == 0
        assert len(practice.pursuits) == 1

    def test_an_abandoned_question_does_not_silently_reopen(self):
        """Reopening a line of enquiry should be a decision. Reappearing is not one."""
        practice = _practice(pursuits=[Pursuit(question="Does X scale?", status=PURSUIT_ABANDONED)])

        assert open_pursuits(practice, ["Does X scale?"], origin="viva", at=AT) == 0

    def test_answering_one_records_what_answered_it(self):
        practice = _practice()
        open_pursuits(practice, ["Does X scale?"], origin="viva", at=AT)

        assert resolve_pursuit(practice, "does X scale", resolution="the 2026 benchmark settles it", at=AT)
        assert practice.pursuits[0].status == PURSUIT_ANSWERED
        assert practice.pursuits[0].resolution == "the 2026 benchmark settles it"

    def test_resolving_something_it_is_not_chasing_reports_no_match(self):
        assert not resolve_pursuit(_practice(), "unheard of", resolution="x", at=AT)


class TestAttentionIsEarnedNotChosen:
    def test_a_source_carrying_positions_becomes_a_watch(self):
        practice = _practice()
        update_watches(practice, [("anthropic.com", 6)], at=AT)

        assert practice.watches[0].origin == "anthropic.com"
        assert practice.watches[0].positions_resting_on_it == 6

    def test_watches_are_ordered_by_how_much_rests_on_them(self):
        practice = _practice()
        update_watches(practice, [("minor.org", 1), ("major.org", 9)], at=AT)

        assert [w.origin for w in practice.watches] == ["major.org", "minor.org"]

    def test_a_quiet_round_does_not_drop_a_source(self):
        """A publisher with a quiet quarter has not stopped mattering."""
        practice = _practice()
        update_watches(practice, [("a.org", 3)], at=AT)
        update_watches(practice, [], at=AT)

        assert [w.origin for w in practice.watches] == ["a.org"]
        assert practice.watches[0].quiet_rounds == 1

    def test_three_quiet_rounds_drops_it(self):
        """How a field moving on becomes visible instead of carried forever."""
        practice = _practice()
        update_watches(practice, [("a.org", 3)], at=AT)
        for _ in range(3):
            update_watches(practice, [], at=AT)

        assert practice.watches == []

    def test_carrying_something_again_resets_the_counter(self):
        practice = _practice()
        update_watches(practice, [("a.org", 3)], at=AT)
        update_watches(practice, [], at=AT)
        update_watches(practice, [("a.org", 1)], at=AT)

        assert practice.watches[0].quiet_rounds == 0

    def test_the_reading_list_is_bounded(self):
        practice = _practice()
        update_watches(practice, [(f"pub{i}.org", i) for i in range(30)], at=AT)

        assert len(practice.watches) == 12


class TestTheDeepeningBudget:
    def test_excess_deepening_areas_are_demoted_not_dropped(self):
        """It still cares; it just cannot go deep on eight things at once."""
        practice = _practice()
        set_interests(practice, [Interest(area=f"area {i}", depth=DEPTH_DEEPENING) for i in range(6)])

        assert len(practice.deepening) == 3
        assert len(practice.interests) == 6
        assert all(i.depth == DEPTH_MAINTAINING for i in practice.interests[3:])

    def test_a_demoted_area_says_why(self):
        practice = _practice()
        set_interests(practice, [Interest(area=f"a{i}", depth=DEPTH_DEEPENING) for i in range(4)])

        assert "deepening budget is full" in practice.interests[3].why


class TestWhetherItIsPractisingAtAll:
    def test_a_live_question_and_somewhere_to_look_is_a_practice(self):
        practice = _practice(pursuits=[Pursuit(question="Q")], watches=[Watch(origin="a.org")])
        assert practice.is_practising

    def test_questions_with_nowhere_to_look_is_not(self):
        assert not _practice(pursuits=[Pursuit(question="Q")]).is_practising

    def test_sources_with_nothing_to_chase_is_not(self):
        """Waiting to be re-researched, which is what the whole fleet does."""
        assert not _practice(watches=[Watch(origin="a.org")]).is_practising

    def test_the_render_says_so_plainly(self):
        assert "waiting to be re-researched" in render_practice(_practice())


class TestNextReading:
    def test_questions_come_before_sources(self):
        """A question is a better search than a topic."""
        practice = _practice(pursuits=[Pursuit(question="Does X scale?")], watches=[Watch(origin="a.org")])

        assert practice.next_reading()[0] == "Does X scale?"

    def test_answered_questions_drop_off_the_list(self):
        practice = _practice(pursuits=[Pursuit(question="Q", status=PURSUIT_ANSWERED)])
        assert practice.next_reading() == []


class TestTheAgenticHalf:
    def test_the_prompt_tells_it_the_source_list_is_not_its_call(self):
        prompt = build_practice_prompt(expert_name="E", standpoint="S", practice=_practice(), material="M")
        assert "already settled" in prompt
        assert "cannot promote a source you" in prompt

    def test_the_prompt_carries_the_deepening_budget(self):
        prompt = build_practice_prompt(expert_name="E", standpoint="S", practice=_practice(), material="M")
        assert "At most 3 may be deepening" in prompt

    def test_abandoning_is_offered_as_a_real_finding(self):
        prompt = build_practice_prompt(expert_name="E", standpoint="S", practice=_practice(), material="M")
        assert "is not a failure" in prompt

    def test_an_update_answers_abandons_and_opens(self):
        practice = _practice()
        open_pursuits(practice, ["settled one", "wrong question"], origin="viva", at=AT)

        changed = apply_practice_update(
            practice,
            {
                "reviewed": [
                    {"question": "settled one", "verdict": "answered", "resolution": "the 2026 study"},
                    {"question": "wrong question", "verdict": "abandon", "resolution": "it was the wrong frame"},
                ],
                "new_pursuits": [{"question": "a fresh one", "why_it_matters": "it decides position 3"}],
                "interests": [{"area": "verification", "depth": "deepening"}],
            },
            at=AT,
        )

        assert changed == {"answered": 0, "abandoned": 1, "opened": 1, "proposed_answers": 1}
        assert [p.question for p in practice.live_pursuits] == ["settled one", "a fresh one"]
        assert practice.pursuits[0].proposed_answers[0]["resolution"] == "the 2026 study"
        assert practice.deepening[0].area == "verification"

    def test_a_question_with_proposed_answer_then_reasked_does_not_duplicate(self):
        """A self-reported answer remains a proposal; rephrase deduplicates."""
        practice = _practice()
        open_pursuits(practice, ["Does X scale?"], origin="viva", at=AT)

        apply_practice_update(
            practice,
            {
                "reviewed": [{"question": "Does X scale?", "verdict": "answered", "resolution": "yes"}],
                "new_pursuits": [{"question": "does x scale"}],
            },
            at=AT,
        )

        assert len(practice.pursuits) == 1
        assert practice.pursuits[0].is_live
        assert len(practice.pursuits[0].proposed_answers) == 1

    def test_junk_in_the_reply_does_not_corrupt_the_practice(self):
        practice = _practice()
        changed = apply_practice_update(
            practice, {"reviewed": ["nope", {}], "new_pursuits": [None, {"question": "  "}]}, at=AT
        )
        assert changed == {"answered": 0, "abandoned": 0, "opened": 0, "proposed_answers": 0}
        assert practice.pursuits == []

    def test_an_abandon_with_no_reason_still_records_that_it_was_abandoned(self):
        practice = _practice()
        open_pursuits(practice, ["Q"], origin="viva", at=AT)
        apply_practice_update(practice, {"reviewed": [{"question": "Q", "verdict": "abandon"}]}, at=AT)

        assert practice.pursuits[0].status == PURSUIT_ABANDONED
        assert "without a stated reason" in practice.pursuits[0].resolution


class TestSerialization:
    def test_the_practice_round_trips(self):
        practice = _practice(
            pursuits=[Pursuit(question="Q", origin="viva")],
            watches=[Watch(origin="a.org", positions_resting_on_it=4)],
            interests=[Interest(area="verification", depth=DEPTH_DEEPENING)],
        )
        restored = ResearchPractice.from_dict(practice.to_dict())

        assert restored.stats() == practice.stats()
        assert restored.watches[0].positions_resting_on_it == 4

    def test_junk_is_dropped_rather_than_raising(self):
        restored = ResearchPractice.from_dict({"pursuits": ["x", {}], "watches": ["y", {}], "interests": ["z", {}]})
        assert restored.pursuits == restored.watches == restored.interests == []


class TestAWatchNeverLeavesSilently:
    """ "Append-only where it matters" has to include the removals.

    `update_watches` dropped stale watches and truncated to the cap with no
    record of either. A practice that silently truncated read as twelve
    deliberately chosen sources whether or not it had ever been asked to
    choose, and a publisher the expert decided had stopped mattering vanished
    with the judgement that removed it.
    """

    _AT = "2026-08-11T00:00:00+00:00"

    def test_being_outranked_is_recorded_with_a_reason(self) -> None:
        practice = ResearchPractice(expert_name="e")
        update_watches(practice, [(f"pub{i}", 100 - i) for i in range(15)], at=self._AT)

        assert len(practice.watches) == 12
        dropped = {d["origin"] for d in practice.dropped_watches}
        assert dropped == {"pub12", "pub13", "pub14"}
        assert all("outranked" in d["why"] for d in practice.dropped_watches)

    def test_the_ones_kept_are_the_ones_carrying_the_most(self) -> None:
        practice = ResearchPractice(expert_name="e")
        update_watches(practice, [(f"pub{i}", 100 - i) for i in range(15)], at=self._AT)
        assert practice.watches[0].origin == "pub0"

    def test_going_quiet_is_recorded_with_a_reason(self) -> None:
        practice = ResearchPractice(expert_name="e")
        update_watches(practice, [("loud", 5), ("quiet", 4)], at=self._AT)
        for _ in range(3):
            update_watches(practice, [("loud", 5)], at=self._AT)

        assert [w.origin for w in practice.watches] == ["loud"]
        assert [d["origin"] for d in practice.dropped_watches] == ["quiet"]
        assert "carried nothing" in practice.dropped_watches[0]["why"]

    def test_a_quiet_spell_shorter_than_the_threshold_keeps_it(self) -> None:
        """Three rounds, not one: a quiet quarter is not a dead publisher."""
        practice = ResearchPractice(expert_name="e")
        update_watches(practice, [("loud", 5), ("quiet", 4)], at=self._AT)
        for _ in range(2):
            update_watches(practice, [("loud", 5)], at=self._AT)

        assert {w.origin for w in practice.watches} == {"loud", "quiet"}
        assert practice.dropped_watches == []

    def test_nothing_is_dropped_when_nothing_needs_to_be(self) -> None:
        practice = ResearchPractice(expert_name="e")
        update_watches(practice, [("a", 3), ("b", 2)], at=self._AT)
        assert practice.dropped_watches == []

    def test_the_record_survives_a_round_trip(self) -> None:
        practice = ResearchPractice(expert_name="e")
        update_watches(practice, [(f"pub{i}", 100 - i) for i in range(15)], at=self._AT)
        restored = ResearchPractice.from_dict(practice.to_dict())
        assert len(restored.dropped_watches) == 3


def test_blank_and_replayed_proposed_answer_cannot_settle():
    practice = _practice(pursuits=[Pursuit(question="Q")])
    assert not resolve_pursuit(practice, "Q", resolution="", at=AT)
    blank = {
        "reviewed": [{"question": "Q", "verdict": "answered", "resolution": ""}],
        "new_pursuits": [],
        "interests": [],
    }
    with pytest.raises(PracticeHeld, match="blank_answer"):
        validate_practice_reply(blank)
    assert apply_practice_update(practice, blank, at=AT)["proposed_answers"] == 0
    blank["reviewed"][0]["resolution"] = "A proposed interpretation."
    assert apply_practice_update(practice, blank, at=AT, material_sha="a" * 64)["proposed_answers"] == 1
    assert apply_practice_update(practice, blank, at=AT, material_sha="a" * 64)["proposed_answers"] == 0
    assert practice.pursuits[0].is_live
    restored = strict_practice_snapshot(practice.to_dict(), "E")
    assert restored.pursuits[0].proposed_answers == practice.pursuits[0].proposed_answers


def test_watch_ages_only_on_distinct_material():
    practice = _practice()
    update_watches(practice, [("source", 1)], at=AT, material_sha="a" * 64)
    for _ in range(3):
        update_watches(practice, [], at=AT, material_sha="b" * 64)
    assert practice.watches[0].quiet_rounds == 1
    update_watches(practice, [], at=AT, material_sha="c" * 64)
    update_watches(practice, [], at=AT, material_sha="d" * 64)
    assert practice.watches == []


def test_legacy_answer_remains_historical_not_rewritten():
    raw = {"expert": "E", "pursuits": [{"question": "Q", "status": "answered", "resolution": "legacy"}]}
    practice = strict_practice_snapshot(raw, "E")
    assert practice.pursuits[0].status == PURSUIT_ANSWERED
    assert "Historical reported answers" in render_practice(practice)
    assert practice.pursuits[0].proposed_answers == []


@pytest.mark.parametrize(
    "raw",
    [
        {"expert": "Other"},
        {"expert": "E", "schema_version": "unknown"},
        {"expert": "E", "pursuits": [{"question": "Q", "status": "invalid"}]},
        {"expert": "E", "watches": [{"origin": "x", "quiet_rounds": True}]},
        {"expert": "E", "pursuits": [{"question": "Q"}, {"question": "q"}]},
    ],
)
def test_strict_native_snapshot_refuses_corruption(raw):
    with pytest.raises(PracticeHeld):
        strict_practice_snapshot(raw, "E")


def test_qualified_watch_receipt_requires_graph_digest():
    digest = "a" * 64
    payload = _practice().to_dict()
    receipt = {
        "input_sha": digest,
        "prior_sha": None,
        "prompt_sha": digest,
        "response_sha": digest,
        "watch_sha": digest,
        "material_sha": digest,
        "material_chars": 1,
        "artifact_hashes": {"profile": digest, "brief": digest, "graph": digest, "viva": None, "card": None},
        "at": AT,
        "status": "no_change",
        "watch_status": "qualified",
        "changes": {"answered": 0, "abandoned": 0, "opened": 0, "proposed_answers": 0, "interests_changed": 0},
        "seeded_changed": False,
        "model_changed": False,
    }
    payload["episodes"] = [receipt]
    assert strict_practice_snapshot(payload, "E").episodes == [receipt]
    receipt["artifact_hashes"]["graph"] = None
    with pytest.raises(PracticeHeld, match="qualified_watch_without_graph"):
        strict_practice_snapshot(payload, "E")
    receipt["watch_sha"] = None
    receipt["watch_status"] = "absent"
    assert strict_practice_snapshot(payload, "E").episodes == [receipt]
