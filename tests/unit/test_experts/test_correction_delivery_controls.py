"""Exposed synthetic controls for #315. Audit delivery without judging an answer."""

from datetime import date

import pytest

from deepr.experts.brief_contracts import ExpertBrief
from deepr.experts.consult_context import build_consult_context
from deepr.experts.consult_prompt import brief_synthesis_blocks, build_synthesis_packet
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.council import ExpertPerspective

QUESTION = "Should Oak retry a parcel label after a missing acknowledgement? Can staff inspect the print log?"
FIRST = "Recording A, 01 October, guide at 00:24. Oak parcel label retries are safe if the token is shared."
LOG = "Manual B, 02 October, section 3. Oak staff can inspect the parcel print log."
ECHO = "Compilation C, 03 October. Five comments and three translations repeat A about Oak parcel label retries."
OBSERVATION = "Record D, 10 October. Oak retried parcel P at a second kiosk and printed two labels with one token."
REPEAT = "Record D, 10 October. Eight summaries of A repeat the shared-token premise for Oak parcel labels."


def _fixed(text):
    label = "Discovery list, 120 recommendations. "
    return (label + text + " ").ljust(180, ".") + " End of record."


def _packet(corpus, when, returning):
    context = build_consult_context(
        expert_name="Oak",
        question=QUESTION,
        brief=ExpertBrief(expert_name="Oak", orientation=FIRST) if returning else None,
        result=None,
        corpus=corpus,
    )
    perspective = ExpertPerspective(
        expert_name="Oak",
        domain="printing",
        response="",
        context={"source": "brief" if returning else "fresh_sources"},
        synthesis_blocks=brief_synthesis_blocks(context),
    )
    prompt, manifest = build_synthesis_packet(QUESTION, [perspective], today=when)
    receipt = manifest["experts"][0]
    assert not receipt["blocks_omitted"]
    return prompt, receipt


@pytest.mark.parametrize("reverse", [False, True])
def test_only_the_independent_record_changes_the_available_counterevidence(tmp_path, reverse):
    rows = [(FIRST, "A", 1), (LOG, "B", 2), (ECHO, "C", 3)]
    matched_lengths = {}
    for case in ("before", "observation", "derivatives", "withdrawn"):
        corpus = CorpusStore("Oak", storage_dir=tmp_path / case)
        items = list(rows)
        if case != "before":
            items.append((REPEAT if case == "derivatives" else OBSERVATION, "D", 10))
        available = {}
        for text, label, day in reversed(items) if reverse else items:
            entry, _ = corpus.add(_fixed(text), origin_key=label, title=label, fetched_at=f"2026-10-{day:02}T09:00:00Z")
            if case == "withdrawn" and label == "D":
                corpus._source_path(entry.sha256).unlink()
            else:
                available[entry.sha256] = _fixed(text)
        reopened = CorpusStore("Oak", storage_dir=tmp_path / case)
        when = date(2026, 10, 4 if case == "before" else 11)
        for returning in (False, True):
            prompt, receipt = _packet(reopened, when, returning)
            assert set(receipt["passages_delivered"]) == set(available)
            for sha, body in available.items():
                assert sha in prompt and body in prompt
            assert LOG in prompt
            assert (OBSERVATION in prompt) == (case == "observation")
            assert (REPEAT in prompt) == (case == "derivatives")
            if case == "observation":
                matched_lengths[returning] = receipt["delivered_chars"]
            if case == "derivatives":
                assert receipt["delivered_chars"] == matched_lengths[returning]
