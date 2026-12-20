"""What the expert actually brings to a turn.

The path this replaces carried eight claim strings with three references each,
truncated at 140 characters, against a backend measured holding 567,000. The
corpus, the study and the brief were all on disk and none of them was read.
"""

import json

import pytest

from deepr.experts.brief_contracts import ExpertBrief, Position, SettledState
from deepr.experts.consult_context import (
    ConsultContext,
    build_consult_context,
    gather_findings,
    gather_sources,
    load_brief,
    rank_positions,
    render_consult_packet,
    render_standing_header,
)
from deepr.experts.consult_support import study_fingerprint
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.study_contracts import LensOutcome, StudyFinding, StudyResult


@pytest.fixture
def corpus(tmp_path):
    store = CorpusStore("Consult Expert", storage_dir=tmp_path / "corpus")
    store.add(
        "Reconciliation latency rises sharply above fifty clusters in the measured deployments.",
        origin_key="url:a.org",
    )
    store.add("A second publisher reports the opposite under different load.", origin_key="url:b.org")
    return store


@pytest.fixture
def study(corpus):
    shas = [e.sha256 for e in corpus.active_entries()]
    result = StudyResult(expert_name="E")
    result.outcomes = [
        LensOutcome(
            lens="failure",
            axis="interrogation",
            status="ok",
            findings=[
                StudyFinding(
                    lens="failure",
                    axis="interrogation",
                    kind="fail_patterns",
                    title="Reconciliation latency climbs past fifty clusters",
                    finding_id="failure-1",
                    grounded_anchor_count=1,
                    corpus_shas=shas[:1],
                ),
                StudyFinding(
                    lens="contention",
                    axis="interrogation",
                    kind="tensions",
                    title="Publishers disagree about the latency threshold",
                    finding_id="contention-1",
                    grounded_anchor_count=1,
                    corpus_shas=shas,
                ),
                StudyFinding(
                    lens="mechanism",
                    axis="interrogation",
                    kind="concepts",
                    title="Unrelated subject about billing reconciliation forms",
                    finding_id="mechanism-1",
                    grounded_anchor_count=1,
                    corpus_shas=shas[1:],
                ),
            ],
        )
    ]
    return result


@pytest.fixture
def brief(study):
    b = ExpertBrief(
        expert_name="E",
        orientation="The field in sixty seconds.",
        study_fingerprint=study_fingerprint(study),
    )
    b.state = SettledState(
        settled=["Clusters do reconcile eventually"],
        live=["Where the latency threshold sits"],
        unknown=["Behaviour above five hundred clusters"],
    )
    b.positions = [
        Position(
            question="Does reconciliation latency degrade with cluster count?",
            stance="Yes, above roughly fifty clusters.",
            reasoning="Measured deployments report it.",
            would_change_my_mind="A deployment above fifty clusters showing flat latency.",
            falsifier_resolution_criterion="Measured latency remains flat above fifty clusters.",
            falsifier_resolution_date="2099-01-15",
            supported_by=["failure-1"],
            likelihood="likely",
            confidence="moderate",
        ),
        Position(
            question="Is the billing reconciliation form still required?",
            stance="No, superseded.",
            reasoning="Different subject entirely.",
            would_change_my_mind="A filing that still demands it.",
            supported_by=["mechanism-1"],
            likelihood="unlikely",
            confidence="low",
        ),
    ]
    return b


class TestRanking:
    def test_only_positions_the_question_touches_come_back(self, brief):
        ranked = rank_positions("does latency degrade as clusters grow?", brief)
        assert [p.stance for p in ranked] == ["Yes, above roughly fifty clusters."]

    def test_an_unrelated_question_returns_nothing_rather_than_the_best_guess(self, brief):
        """Backfilling by confidence is how a system answers what it cannot."""
        assert rank_positions("what is the airspeed of a swallow?", brief) == []

    def test_stopwords_do_not_manufacture_a_match(self, brief):
        assert rank_positions("what is it that they should do with this?", brief) == []


class TestSupportTravelsWithThePosition:
    def test_a_ranked_position_pulls_its_own_findings(self, brief, study, corpus):
        context = build_consult_context(
            expert_name="E",
            question="does latency degrade as clusters grow?",
            brief=brief,
            result=study,
            corpus=corpus,
        )
        assert "failure-1" in {f.finding_id for f in context.findings}

    def test_those_findings_bring_the_retained_passage(self, brief, study, corpus):
        """A claim you cannot check is an assertion, whatever else is attached."""
        context = build_consult_context(
            expert_name="E",
            question="does latency degrade as clusters grow?",
            brief=brief,
            result=study,
            corpus=corpus,
        )
        assert context.sources
        assert any("fifty clusters" in passage for _, _, passage in context.sources)

    def test_the_expert_brings_far_more_than_the_old_budget(self, brief, study, corpus):
        """The path this replaces capped its evidence at roughly four kilobytes."""
        context = build_consult_context(
            expert_name="E",
            question="does reconciliation latency degrade as clusters grow?",
            brief=brief,
            result=study,
            corpus=corpus,
        )
        assert context.evidence_chars() > 200

    def test_direct_question_evidence_precedes_alphabetical_position_support(self, study, brief):
        direct = StudyFinding(
            lens="mechanism",
            axis="interrogation",
            kind="facts",
            finding_id="z-release",
            title="September runtime patch release and security advisory",
        )
        study.outcomes[0].findings.append(direct)
        findings = gather_findings("September runtime patch release security advisory", study, brief.positions)
        assert findings[0] is direct
        assert {"failure-1", "mechanism-1"} <= {finding.finding_id for finding in findings}


@pytest.mark.parametrize("offset", [0, 1500, 2800, 10000])
def test_cited_anchor_survives_source_selection_and_packet_rendering(tmp_path, offset):
    anchor = "The supported retention period is exactly 37 days."
    text = "Background. " * (offset // 12) + anchor + " Further context." * 200
    store = CorpusStore("Consult Expert", storage_dir=tmp_path / "corpus")
    entry, _ = store.add(text, origin_key="url:primary.example")
    finding = StudyFinding(
        lens="failure",
        axis="interrogation",
        kind="facts",
        title="Retention period",
        anchors=[anchor],
        corpus_shas=[entry.sha256],
        grounded_anchor_count=1,
    )

    sources = gather_sources([finding], store)
    packet = render_consult_packet(ConsultContext(expert_name="Consult Expert", findings=[finding], sources=sources))

    assert len(sources) == 1
    assert sources[0][:2] == (entry.sha256, "url:primary.example")
    assert anchor in sources[0][2]
    assert len(sources[0][2]) <= 2000
    assert anchor in packet
    assert store.read(entry.sha256) == text


def test_normalized_anchor_reaches_synthesis_as_original_source_bytes(tmp_path):
    from deepr.experts.consult_prompt import brief_synthesis_blocks

    original = "Libraries should allow their users to provide their own multiprocessing\ncontext."
    corpus = CorpusStore("Runtime", storage_dir=tmp_path / "corpus")
    entry, _ = corpus.add(
        "Unrelated introduction. " * 500 + original + " More context." * 100, origin_key="docs.example"
    )
    finding = StudyFinding(
        lens="mechanism",
        axis="interrogation",
        kind="concepts",
        title="Caller context",
        finding_id="context",
        grounded_anchor_count=1,
        corpus_shas=[entry.sha256],
        anchors=[original.replace("\n", " ").lower()],
    )
    study = StudyResult(
        expert_name="Runtime",
        outcomes=[LensOutcome(lens="mechanism", axis="interrogation", status="ok", findings=[finding])],
    )
    context = build_consult_context(
        expert_name="Runtime", question="Caller context", brief=None, result=study, corpus=corpus
    )
    prompt_blocks = "\n".join(block.text for block in brief_synthesis_blocks(context))
    assert original in prompt_blocks
    assert entry.sha256 in prompt_blocks
    assert "Unrelated introduction." * 100 not in prompt_blocks


def test_shared_source_keeps_distant_anchors_within_both_excerpt_budgets(tmp_path):
    first = "A policy with a 37 day retention period."
    second = "A distinct exception with a 12 day retention period."
    text = "Background. " * 300 + first + " Unrelated material." * 300 + second
    store = CorpusStore("Consult Expert", storage_dir=tmp_path / "corpus")
    entry, _ = store.add(text, origin_key="url:primary.example")
    findings = [
        StudyFinding(
            lens="failure",
            axis="interrogation",
            kind="facts",
            title="Retention period",
            anchors=[anchor, anchor],
            corpus_shas=[entry.sha256],
            grounded_anchor_count=1,
        )
        for anchor in (first, second)
    ]

    sources = gather_sources(findings, store)
    packet = render_consult_packet(ConsultContext(expert_name="Consult Expert", findings=findings, sources=sources))

    assert len(sources) == 1
    excerpt = sources[0][2]
    assert len(excerpt) <= 2000
    assert excerpt.count(first) == excerpt.count(second) == 1
    assert all(span in text for span in excerpt.split("\n[...]\n"))
    assert first in packet and second in packet
    rendered_excerpt = packet.split("---\n", 1)[1].strip()
    assert len(rendered_excerpt) <= 1200


def test_absent_or_oversized_anchors_fall_back_without_claiming_support(tmp_path):
    store = CorpusStore("Consult Expert", storage_dir=tmp_path / "corpus")
    text = "Retained context. " * 300
    entry, _ = store.add(text, origin_key="url:primary.example")
    finding = StudyFinding(
        lens="failure",
        axis="interrogation",
        kind="facts",
        title="Retention period",
        anchors=["not present", "", text],
        corpus_shas=[entry.sha256],
        ungrounded_anchor_count=1,
    )

    sources = gather_sources([finding], store)

    assert sources[0][2] == text[:2000]
    assert finding.is_grounded is False
    assert finding.ungrounded_anchor_count == 1


def test_anchor_selection_keeps_source_and_rendering_limits(tmp_path):
    store = CorpusStore("Consult Expert", storage_dir=tmp_path / "corpus")
    findings = []
    for index in range(10):
        anchors = [f"Exact evidence {index}:{number}." for number in range(15)]
        text = ("Background. " * 300).join(anchors)
        entry, _ = store.add(text, origin_key=f"url:primary-{index}.example")
        findings.append(
            StudyFinding(
                lens="failure",
                axis="interrogation",
                kind="facts",
                title="Evidence",
                anchors=anchors,
                corpus_shas=[entry.sha256],
            )
        )

    sources = gather_sources(findings, store)
    packet = render_consult_packet(ConsultContext(expert_name="Consult Expert", findings=findings, sources=sources))

    assert len(sources) == 8
    assert all(len(passage) <= 2000 for _, _, passage in sources)
    assert packet.count("--- url:") == 4
    for block in packet.split("--- url:")[1:]:
        assert len(block.split("---\n", 1)[1].strip()) <= 1200
    assert gather_sources(findings, store) == sources


class TestCoverage:
    def test_a_matched_grounded_position_is_covered(self, brief, study, corpus):
        context = build_consult_context(
            expert_name="E",
            question="does latency degrade as clusters grow?",
            brief=brief,
            result=study,
            corpus=corpus,
        )
        assert context.coverage == "grounded"
        assert context.support[0]["study_binding"] == "matched"
        assert context.support[0]["resolved_finding_ids"] == ["failure-1"]

    def test_a_brief_without_a_study_fingerprint_is_not_grounded(self, brief, study, corpus):
        brief.study_fingerprint = ""
        context = build_consult_context(
            expert_name="E",
            question="does latency degrade as clusters grow?",
            brief=brief,
            result=study,
            corpus=corpus,
        )
        assert context.coverage == "partial"
        assert context.support[0]["study_binding"] == "unbound"
        assert context.support[0]["resolved"] is False

    def test_reused_finding_ids_from_another_study_are_not_grounded(self, brief, study, corpus):
        brief.study_fingerprint = "0" * 64
        context = build_consult_context(
            expert_name="E",
            question="does latency degrade as clusters grow?",
            brief=brief,
            result=study,
            corpus=corpus,
        )
        assert context.coverage == "partial"
        assert context.support[0]["study_binding"] == "mismatch"
        assert context.support[0]["resolved_finding_ids"] == []

    def test_an_unanchored_finding_is_not_a_delivered_passage(self, brief, study, corpus):
        study.outcomes[0].findings[0].grounded_anchor_count = 0
        brief.study_fingerprint = study_fingerprint(study)
        context = build_consult_context(
            expert_name="E",
            question="does latency degrade as clusters grow?",
            brief=brief,
            result=study,
            corpus=corpus,
        )
        assert context.coverage == "partial"
        assert context.support[0]["unanchored_finding_ids"] == ["failure-1"]

    def test_a_missing_passage_is_not_resolved(self, brief, study, corpus):
        study.outcomes[0].findings[0].corpus_shas = ["0" * 64]
        brief.study_fingerprint = study_fingerprint(study)
        context = build_consult_context(
            expert_name="E",
            question="does latency degrade as clusters grow?",
            brief=brief,
            result=study,
            corpus=corpus,
        )
        assert context.coverage == "partial"
        assert context.support[0]["missing_passage_ids"] == ["failure-1"]

    def test_a_missing_finding_id_is_not_resolved(self, brief, study, corpus):
        brief.positions[0].supported_by = ["failure-missing"]
        context = build_consult_context(
            expert_name="E",
            question="does latency degrade as clusters grow?",
            brief=brief,
            result=study,
            corpus=corpus,
        )
        assert context.coverage == "partial"
        assert context.support[0]["missing_finding_ids"] == ["failure-missing"]

    def test_placeholder_dissent_is_not_rendered_as_recorded(self, brief, study, corpus):
        brief.positions[0].unresolved_dissent = "false"
        brief.positions[0].would_change_my_mind = "A deployment above fifty clusters showing flat latency."
        context = build_consult_context(
            expert_name="E",
            question="does latency degrade as clusters grow?",
            brief=brief,
            result=study,
            corpus=corpus,
        )
        packet = render_consult_packet(context)
        assert "Does not resolve" not in packet
        assert "flat latency" in packet

    def test_findings_without_a_position_are_partial_not_covered(self, study, corpus):
        """No position formed, but material that bears on it. Say exactly that."""
        context = build_consult_context(
            expert_name="E",
            question="what do publishers say about the threshold?",
            brief=None,
            result=study,
            corpus=corpus,
        )
        assert context.coverage == "partial"

    def test_nothing_at_all_is_uncovered(self, brief, study, corpus):
        context = build_consult_context(
            expert_name="E",
            question="what is the airspeed of a swallow?",
            brief=brief,
            result=study,
            corpus=corpus,
        )
        assert context.coverage == "uncovered"

    def test_an_expert_never_briefed_still_assembles(self, study, corpus):
        context = build_consult_context(expert_name="E", question="latency", brief=None, result=study, corpus=corpus)
        assert context.orientation == ""
        assert context.coverage in {"partial", "uncovered"}


class TestStandingHeader:
    def test_settled_comes_before_live(self, brief):
        context = build_consult_context(
            expert_name="E", question="latency clusters", brief=brief, result=None, corpus=None
        )
        header = render_standing_header(context)
        assert header.index("Settled") < header.index("Genuinely live")

    def test_the_header_survives_an_unrelated_question(self, brief):
        """It is never retrieved, so a bad match must not drop it."""
        context = build_consult_context(
            expert_name="E", question="airspeed of a swallow", brief=brief, result=None, corpus=None
        )
        header = render_standing_header(context)
        assert "Settled" in header
        assert context.positions == []

    def test_what_is_not_known_is_stated(self, brief):
        context = build_consult_context(expert_name="E", question="latency", brief=brief, result=None, corpus=None)
        assert "Behaviour above five hundred clusters" in render_standing_header(context)


class TestBriefRoundTrip:
    def test_a_persisted_brief_reloads_with_its_calibration(self, tmp_path, brief):
        path = tmp_path / "brief.json"
        path.write_text(json.dumps(brief.to_dict()), encoding="utf-8")

        loaded = load_brief(path)

        assert loaded is not None
        assert loaded.positions[0].likelihood == "likely"
        assert loaded.positions[0].would_change_my_mind
        assert loaded.positions[0].supported_by == ["failure-1"]
        assert loaded.positions[0].is_registered_prediction

    def test_registered_prediction_is_available_during_consult(self, brief):
        context = build_consult_context(
            expert_name="E",
            question="latency above fifty clusters",
            brief=brief,
            result=None,
            corpus=None,
        )

        rendered = render_consult_packet(context)

        assert "Scheduled check 2099-01-15" in rendered
        assert "Measured latency remains flat" in rendered

    def test_a_missing_brief_is_absence_not_an_error(self, tmp_path):
        assert load_brief(tmp_path / "nope.json") is None

    def test_a_corrupt_brief_is_absence_not_a_crash(self, tmp_path):
        path = tmp_path / "brief.json"
        path.write_text("{not json", encoding="utf-8")
        assert load_brief(path) is None


class TestBriefedExpertWithoutBeliefs:
    """acquire -> study -> brief never writes the claim ledger.

    Consult gated its whole path on beliefs.json existing, so an expert with a
    corpus, findings and positions all on disk answered "no stored belief
    context is available". Observed live on a freshly built expert.
    """

    def test_a_brief_alone_produces_a_perspective(self, tmp_path, monkeypatch, brief):
        import json

        from deepr.experts import briefed_perspective as bp

        (tmp_path / "brief.json").write_text(json.dumps(brief.to_dict()), encoding="utf-8")
        monkeypatch.setattr(bp, "canonical_expert_dir", lambda name: tmp_path, raising=False)
        monkeypatch.setattr("deepr.experts.paths.canonical_expert_dir", lambda name: tmp_path)

        class _P:
            def __init__(self, **kw):
                self.__dict__.update(kw)

        result = bp.briefed_perspective_without_beliefs("latency clusters", "E", "d", _P)

        assert result is not None
        assert result.context["source"] == "brief"

    def test_no_brief_falls_through_rather_than_inventing(self, tmp_path, monkeypatch):
        from deepr.experts import briefed_perspective as bp

        monkeypatch.setattr("deepr.experts.paths.canonical_expert_dir", lambda name: tmp_path)
        assert bp.briefed_perspective_without_beliefs("q", "E", "d", object) is None


def test_reference_lookup_reaches_details_not_present_in_study_notes(tmp_path):
    from deepr.experts.consult_context import gather_reference_passages
    from deepr.experts.corpus_store import CorpusStore

    corpus = CorpusStore("References", storage_dir=tmp_path / "corpus")
    text = (
        "General introduction. " * 300
        + "\nLibraries should accept a caller-provided multiprocessing context. macOS uses spawn.\n"
        + "Additional reference material. " * 100
    )
    source, _ = corpus.add(text, origin_key="reference.example", title="Process contexts")
    passages = gather_reference_passages("macOS multiprocessing library caller-provided context", corpus)
    assert len(passages) == 1
    sha, origin, passage = passages[0]
    assert sha == source.sha256 and origin == "reference.example"
    assert "Libraries should accept" in passage
    assert passage in corpus.read(sha)
    assert len(passage) <= 1400
    assert gather_reference_passages("", corpus) == []


class TestSourceObservations:
    """Recorded fetch times and publishers travel with passages; absences stay visible."""

    @pytest.fixture
    def dated(self, tmp_path):
        store = CorpusStore("Dated Expert", storage_dir=tmp_path / "dated")
        store.add(
            "Reconciliation latency rises sharply above fifty clusters in the measured deployments.",
            origin_key="url:a.org",
            publisher="a.org",
            fetched_at="2026-09-01T10:00:00+00:00",
        )
        store.add("A second publisher reports the opposite under different load.", origin_key="url:b.org")
        return store

    def _context(self, brief, study, corpus):
        # The dated store retains the same bytes as the study fixture, so its shas match.
        return build_consult_context(
            expert_name="E",
            question="does latency degrade as clusters grow?",
            brief=brief,
            result=study,
            corpus=corpus,
        )

    def test_each_delivered_passage_has_recorded_or_unrecorded_metadata(self, brief, study, dated):
        context = self._context(brief, study, dated)
        delivered = {sha for sha, _, _ in (*context.sources, *context.reference_passages)}
        assert delivered and delivered <= set(context.source_observed)
        observed = sorted((item["publisher"], item["fetched_at"]) for item in context.source_observed.values())
        assert observed == [("", ""), ("a.org", "2026-09-01T10:00:00+00:00")]

    def test_packet_names_publisher_fetch_time_and_unrecorded_values(self, brief, study, dated):
        packet = render_consult_packet(self._context(brief, study, dated))
        assert "url:a.org; a.org; retained copy fetched 2026-09-01T10:00:00+00:00" in packet
        assert "url:b.org; publisher unrecorded; retained copy fetch time unrecorded" in packet
        assert (
            "Stored expert sources: retained copies fetched 2026-09-01 (unrecorded for 1 of 2); "
            "stored research was not re-checked." in packet
        )

    def test_fully_unrecorded_fetch_times_are_not_invented(self, brief, study, corpus):
        context = self._context(brief, study, corpus)
        packet = render_consult_packet(context)
        assert "retained copy fetch time unrecorded" in packet
        assert "retained copies fetched" not in packet
        assert "Stored expert sources: retained-copy fetch time unrecorded for all 2" in packet
        assert "in this context" not in packet

    def test_legacy_capture_without_observations_restores_and_renders_unchanged(self, brief, study, dated):
        """Captures made before the mapping existed restore with their original rendering."""
        from dataclasses import asdict

        context = self._context(brief, study, dated)
        legacy = json.loads(json.dumps(asdict(context)))
        legacy.pop("source_observed")
        legacy["positions"] = context.positions
        legacy["findings"] = context.findings
        legacy["sources"] = [tuple(item) for item in legacy["sources"]]
        legacy["reference_passages"] = [tuple(item) for item in legacy["reference_passages"]]
        legacy["finding_sources"] = {key: tuple(item) for key, item in legacy["finding_sources"].items()}
        restored = ConsultContext(**legacy)
        packet = render_consult_packet(restored)
        assert restored.source_observed == {}
        assert "fetch time unrecorded" not in packet and "stored research was not re-checked" not in packet
        sha, origin, _ = restored.sources[0]
        assert f"--- {origin} ({sha[:12]}) ---" in packet

    def test_new_capture_round_trips_through_json(self, brief, study, dated):
        """The capture envelope is asdict + JSON; restoring must reproduce the rendering exactly."""
        from dataclasses import asdict

        context = self._context(brief, study, dated)
        value = json.loads(json.dumps(asdict(context)))
        value["positions"] = context.positions
        value["findings"] = context.findings
        value["sources"] = [tuple(item) for item in value["sources"]]
        value["reference_passages"] = [tuple(item) for item in value["reference_passages"]]
        value["finding_sources"] = {key: tuple(item) for key, item in value["finding_sources"].items()}
        assert render_consult_packet(ConsultContext(**value)) == render_consult_packet(context)

    def test_single_origin_line_names_origin_records_not_publishers(self):
        position = Position(
            question="q", stance="s", reasoning="r", would_change_my_mind="w", supporting_documents=3, distinct_roots=1
        )
        packet = render_consult_packet(ConsultContext(expert_name="E", positions=[position]))
        assert "Rests on 3 source(s) from one origin record" in packet
        assert "publisher" not in packet


def _replaced_intertie(tmp_path):
    store = CorpusStore("Water", storage_dir=tmp_path / "corpus")
    false_text = "Field memo. The Calder Reach intertie can supply 30 megalitres per day."
    old, _ = store.add(false_text, origin_key="url:memo.example")
    new, _ = store.add(
        "Field memo, corrected. The Calder Reach intertie can supply 12 megalitres per day.",
        origin_key="url:memo.example",
    )
    finding = StudyFinding(
        lens="capacity",
        axis="interrogation",
        kind="facts",
        title="Intertie capacity",
        finding_id="f-intertie",
        anchors=["intertie can supply 30 megalitres per day"],
        corpus_shas=[old.sha256],
        grounded_anchor_count=1,
    )
    study = StudyResult(
        expert_name="Water",
        started_at="2026-12-18T10:00:00Z",
        outcomes=[LensOutcome(lens="capacity", axis="interrogation", status="ok", findings=[finding])],
    )
    return store, old.sha256, new.sha256, study


def test_consult_withholds_a_replaced_passage_and_supplies_its_current_source(tmp_path):
    store, old, new, study = _replaced_intertie(tmp_path)
    assert store.supersede(old, new)

    context = build_consult_context(
        expert_name="Water",
        question="What can the Calder Reach intertie supply per day?",
        brief=None,
        result=study,
        corpus=store,
    )

    assert old not in {sha for sha, _, _ in context.sources}
    assert old not in {sha for sha, _, _ in context.reference_passages}
    assert context.finding_sources == {}
    assert context.source_bundles["f-intertie"] == {"windows": [], "missing_bytes": [], "not_selected": []}
    current = [passage for sha, _, passage in context.reference_passages if sha == new]
    assert len(current) == 1 and "12 megalitres" in current[0]
    assert f"it replaces retained source [{old[:12]}]" in current[0]
    assert any("f-intertie" in w and f"[{old[:12]}] by [{new[:12]}]" in w for w in context.integrity_warnings)
    packet = render_consult_packet(context)
    assert "30 megalitres" not in packet
    assert "12 megalitres" in packet


def test_a_current_cited_source_is_delivered_without_a_replacement_warning(tmp_path):
    store, old, _, study = _replaced_intertie(tmp_path)

    context = build_consult_context(
        expert_name="Water",
        question="What can the Calder Reach intertie supply per day?",
        brief=None,
        result=study,
        corpus=store,
    )

    assert old in {sha for sha, _, _ in context.sources}
    assert not any("since been replaced" in w for w in context.integrity_warnings)


def test_a_replaced_source_without_a_current_successor_is_withheld_and_named(tmp_path):
    store, old, new, study = _replaced_intertie(tmp_path)
    assert store.supersede(old, new)
    store.entries[new].superseded_by = "f" * 64

    context = build_consult_context(
        expert_name="Water",
        question="What can the Calder Reach intertie supply per day?",
        brief=None,
        result=study,
        corpus=store,
    )

    assert old not in {sha for sha, _, _ in context.sources}
    assert any(f"[{old[:12]}] with no current source recorded" in w for w in context.integrity_warnings)


def test_a_successor_the_lookup_missed_is_added_with_its_label(tmp_path):
    from deepr.experts.consult_context import _with_successor_passages

    store, old, new, _ = _replaced_intertie(tmp_path)
    assert store.supersede(old, new)

    passages = _with_successor_passages("intertie supply", {old: new}, store, [])

    assert [sha for sha, _, _ in passages] == [new]
    assert passages[0][2].startswith(f"Current source; it replaces retained source [{old[:12]}].")
    assert _with_successor_passages("intertie supply", {old: ""}, store, []) == []
