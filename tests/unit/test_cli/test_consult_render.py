"""Terminal answers preserve the same evidence and limits as saved artifacts."""

from copy import deepcopy
from io import StringIO

import pytest
from rich.console import Console

from deepr.cli.consult_render import render_consult


def packet():
    return {
        "answer": "**Use the measured temperature.** " + "Complete advice. " * 110 + "FINAL SENTENCE.",
        "synthesis_status": "completed",
        "cost_usd": 0.0,
        "capacity": {"synthesis_backend": "local", "model": "fixture-model"},
        "context_delivery": {
            "freshness": "stored_context_only",
            "user_prompt": "[1 context block(s) omitted by the prompt limit: Reference. Coverage is incomplete; consult the full artifact.]",
            "delivery_manifest": {
                "experts": [
                    {
                        "positions": [
                            {"question": "When is it ready?", "status": "partial", "omitted_by_limit": ["failure-2"]},
                            {"question": "Does salt matter?", "status": "complete", "omitted_by_limit": []},
                        ]
                    }
                ]
            },
        },
        "perspectives": [
            {
                "expert": "Bread",
                "confidence": 0.75,
                "context": {
                    "studied_at": "2026-10-17",
                    "coverage": "partial",
                    "findings_anchored": 13,
                    "findings_included": 14,
                    "orientation": "Broader knowledge, not established by this study: Yeast strain may matter.",
                    "passages": [
                        {"sha256": "source-id", "origin": "bread.notes", "text": "At 24 C, expect 4 to 5 hours."}
                    ],
                    "positions": [
                        {
                            "question": "When is it ready?",
                            "confidence": "moderate",
                            "confidence_basis": "one note",
                            "would_change_my_mind": "A controlled trial showing the reverse.",
                        }
                    ],
                    "support": [{"question": "When is it ready?", "resolved": False, "study_binding": "unbound"}],
                    "recorded_dissent": ["Sources disagree about doubling."],
                    "unknown": ["Yeast strain."],
                    "live": ["How to measure readiness?"],
                },
            }
        ],
        "agreements": ["Measure the dough."],
        "disagreements": [f"Dissent {n}." for n in range(8)],
    }


@pytest.mark.parametrize("terminal", [False, True])
def test_all_sections_full_answer_narrow_width_and_no_payload_mutation(terminal):
    payload = packet()
    original = deepcopy(payload)
    output = StringIO()
    # Supply both dimensions: Rich's TERM=dumb fallback otherwise ignores width.
    console = Console(file=output, width=60, height=25, force_terminal=terminal, color_system=None)
    render_consult(payload, console)
    text = output.getvalue()
    assert payload == original
    for expected in (
        "Position / Synthesis",
        "Grounds",
        "Support",
        "Currency",
        "Pushback",
        "FINAL SENTENCE.",
        "At 24 C",
        "moderate (recorded label",
        "anchored 13 of 14",
        "studied 2026-10-17",
        "nothing checked live",
        "Sources disagree about doubling.",
        "Dissent 7.",
        "revision condition",
        "study binding unbound",
        "Delivered support for When is it ready?: partial; not delivered: failure-2.",
        "context block(s) omitted",
        "$0.0000 local fixture-model",
        "Knowledge writes: none",
    ):
        assert expected in " ".join(text.split())
    assert text.index("Use the measured temperature.") < text.index("Grounds")
    assert "**" not in text
    assert "75%" not in text
    assert all(len(line) <= 60 for line in text.splitlines())


def test_missing_sections_and_model_truncation_are_explicit():
    output = StringIO()
    render_consult(
        {"answer": "A cut answer", "synthesis_status": "truncated", "synthesis_stop_reason": "length"},
        Console(file=output, width=80),
    )
    text = output.getvalue()
    assert "truncated (length)" in text
    assert "None recorded; this is not proof of consensus." in text
    assert "Freshness: none recorded" in text
    assert "Grounds" in text and "Support" in text


def test_untrusted_rich_markup_is_literal():
    payload = packet()
    payload["perspectives"][0]["expert"] = "[bold]not markup[/bold]"
    output = StringIO()
    render_consult(payload, Console(file=output, width=80))
    assert "[bold]not markup[/bold]" in output.getvalue()


def test_word_form_failure_shows_typed_error_and_count_without_clipping():
    payload = packet()
    payload.update(
        synthesis_status="failed",
        synthesis_stop_reason="stop",
        synthesis_error_type="ResponseWordLimit",
        response_form={"status": "exceeded", "actual_words": 235, "max_words": 180},
    )
    before = deepcopy(payload)
    output = StringIO()
    render_consult(payload, Console(file=output, width=160, force_terminal=False))
    rendered = output.getvalue()
    assert "ResponseWordLimit" in rendered
    assert "235 words" in rendered and "180" in rendered
    assert "FINAL SENTENCE." in rendered
    assert payload == before


def test_grounds_show_recorded_or_unrecorded_source_observations():
    payload = packet()
    payload["perspectives"][0]["context"]["passages"] = [
        {"sha256": "dated", "origin": "bread.notes", "text": "A.", "fetched_at": "2026-05-01", "publisher": "bakery"},
        {"sha256": "blank", "origin": "other.notes", "text": "B.", "fetched_at": "", "publisher": ""},
    ]
    output = StringIO()
    render_consult(payload, Console(file=output, width=200, force_terminal=False))
    text = output.getvalue()
    assert "Source: bread.notes; bakery; retained copy fetched 2026-05-01 (dated)" in text
    assert "Source: other.notes; publisher unrecorded; retained copy fetch time unrecorded (blank)" in text


def test_render_consult_citation_styles_and_advisory_disclosure_without_mutating_payload():
    def _render(payload_obj, *, citation_style: str) -> str:
        output = StringIO()
        render_consult(
            payload_obj,
            Console(file=output, width=200, force_terminal=False),
            citation_style=citation_style,
        )
        return output.getvalue()

    manifest = {
        "block_aliases": {
            "S1": {"key": "window:f1:abc", "expert": "Systems", "label": "Spec note"},
        }
    }
    base_payload = packet()
    base_payload["answer"] = "Streaming uses bounded buffers [S1] in 2026 [2026]."
    base_payload["context_delivery"]["delivery_manifest"] = manifest
    base_payload["answer_citations"] = {
        "schema_version": "deepr-answer-citations-v1",
        "sentence_count": 1,
        "cited_sentence_count": 1,
        "unknown_alias_count": 0,
        "resolved_aliases": ["S1"],
    }

    form_only_snapshot = deepcopy(base_payload)
    form_only_out = _render(base_payload, citation_style="footnotes")
    assert "[1]" in form_only_out
    assert "[1] [S1] Systems: window:f1:abc (Spec note)" in form_only_out
    assert (
        "Answer-level citation form check: 1 of 1 sentence(s) cited, 0 unknown key(s); semantic entailment unassessed."
        in form_only_out
    )
    assert base_payload == form_only_snapshot

    base_payload["answer_citation_checks"] = {
        "advisory": True,
        "checker": "local:granite3-guardian:8b",
        "checked_pairs": 1,
        "supported_count": 1,
        "unsupported_count": 0,
        "unverified_count": 0,
    }
    snapshot = deepcopy(base_payload)
    advisory_out = _render(base_payload, citation_style="footnotes")
    assert (
        "Advisory sentence check (local:granite3-guardian:8b): "
        "1 of 1 cited pair(s) marked supported by delivered passage; not a truth guarantee."
    ) in advisory_out
    assert advisory_out.count("Advisory sentence check") == 1

    hidden_out = _render(base_payload, citation_style="hidden")
    assert "[S1]" not in hidden_out
    assert "[2026]" in hidden_out

    inline_out = _render(base_payload, citation_style="inline")
    assert "[S1]" in inline_out
    assert base_payload == snapshot
