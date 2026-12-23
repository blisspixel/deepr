"""Unit tests for Wave 4 opt-in sentence citations and advisory checking (#456)."""

from __future__ import annotations

import asyncio
import copy

from deepr.experts.consult_citations import (
    audit_answer_citations,
    check_cited_sentences,
    citation_aliases_scope,
    collect_manifest_aliases,
    extract_delivered_block_texts,
    render_answer_citations,
    strip_valid_citation_aliases,
)
from deepr.experts.consult_prompt import PacketBlock, build_synthesis_packet, pack_blocks
from deepr.experts.consult_response import admit_response_form
from deepr.experts.council import ExpertCouncil, ExpertPerspective
from deepr.experts.council_synthesis_runtime import SynthesisProviderResponse
from deepr.experts.maker_checker import CheckAssurance, CheckVerdict


def _make_perspective(expert_name: str, *, key_suffix: str) -> ExpertPerspective:
    blocks = [
        PacketBlock(
            key=f"position:{key_suffix}",
            label=f"position {key_suffix}",
            text=f"Position from {expert_name}: prefer streaming checks [finding:{key_suffix}].",
            cites=(key_suffix,),
            passages=(f"sha-{key_suffix}-a",),
        ),
        PacketBlock(
            key=f"finding:{key_suffix}",
            label=f"finding {key_suffix}",
            text=f"Finding {key_suffix}: bounded streaming reduces tail latency.",
            passages=(f"sha-{key_suffix}-a",),
        ),
        PacketBlock(
            key=f"window:{key_suffix}:sha-{key_suffix}-a",
            label=f"source {key_suffix}",
            text=f"Primary source text from {expert_name} showing bounded memory.",
            passages=(f"sha-{key_suffix}-a",),
        ),
    ]
    return ExpertPerspective(
        expert_name=expert_name,
        domain="systems",
        response="",
        confidence=0.9,
        cost=0.0,
        context={},
        synthesis_blocks=blocks,
    )


def test_build_synthesis_packet_citation_aliases_unique_across_experts():
    perspectives = [
        _make_perspective("Alpha", key_suffix="alpha"),
        _make_perspective("Beta", key_suffix="beta"),
    ]
    prompt, manifest = build_synthesis_packet(
        "How should streaming work?",
        perspectives,
        include_citation_aliases=True,
    )
    aliases = collect_manifest_aliases(manifest)
    assert set(aliases) == {"P1", "F1", "S1", "P2", "F2", "S2"}
    assert aliases["P1"]["expert"] == "Alpha"
    assert aliases["S2"]["expert"] == "Beta"
    assert "[P1]" in prompt and "[S2]" in prompt
    assert "Citation keys: cite the short bracketed key(s) printed on delivered blocks" in prompt


def test_build_synthesis_packet_default_preserves_unaliased_legacy_format():
    perspectives = [_make_perspective("Alpha", key_suffix="alpha")]
    prompt, manifest = build_synthesis_packet("How should streaming work?", perspectives)
    assert collect_manifest_aliases(manifest) == {}
    assert "[P1]" not in prompt
    assert "[S1]" not in prompt


def test_audit_answer_citations_counts_cited_uncited_and_unknown_tags():
    manifest = {
        "block_aliases": {
            "P1": {"key": "position:p1", "expert": "Alpha", "label": "position 1"},
            "S1": {"key": "window:f1:abc", "expert": "Alpha", "label": "source alpha"},
        }
    }
    answer = (
        "Streaming limits memory [S1]. "
        "Combine positions carefully [P1, S99]. "
        "Unattributed claims remain clearly visible."
    )
    audit = audit_answer_citations(answer, manifest)
    assert audit["schema_version"] == "deepr-answer-citations-v1"
    assert audit["sentence_count"] == 3
    assert audit["cited_sentence_count"] == 2
    assert audit["uncited_claim_sentences"] == ["Unattributed claims remain clearly visible."]
    assert audit["resolved_aliases"] == ["S1", "P1"]
    assert audit["unknown_aliases"] == ["S99"]
    assert audit["unknown_alias_count"] == 1


def test_strip_valid_citation_aliases_and_word_cap_exclusion():
    text = "Answer stays concise [P1] even in 2026 [2026] with sources [S1, S2]."
    cleaned = strip_valid_citation_aliases(text, {"P1", "S1", "S2"})
    assert cleaned == "Answer stays concise even in 2026 [2026] with sources."

    admitted = admit_response_form(
        "Answer in at most 8 words.",
        {"text": "Alpha works cleanly [P1] across streams [S1, S2]."},
        valid_aliases={"P1", "S1", "S2"},
    )
    assert admitted["response_form"]["status"] == "met"
    assert admitted["response_form"]["actual_words"] == 5
    assert admitted["response_form"]["counting_rule"] == "visible-whitespace-tokens-excluding-aliases-v1"


def test_render_answer_citations_modes_and_delivered_block_extraction():
    counters: dict[str, int] = {}
    prompt, packed_manifest = pack_blocks(
        [
            PacketBlock(key="finding:f1", label="Finding 1", text="Finding 1 summary."),
            PacketBlock(key="window:f1:sha1", label="Spec note", text="Bounded queue stops growth."),
            PacketBlock(key="finding:f2", label="Finding 2", text="Finding 2 summary."),
            PacketBlock(key="window:f2:sha2", label="Bench note", text="Latency held flat at 12ms."),
        ],
        4000,
        expert_name="Systems",
        alias_counters=counters,
    )
    bounded_prompt = (
        f"Expert: Systems\n\n{prompt}\n[1 context block(s) omitted by the prompt limit: finding:f3]\n"
        "Delivered support: complete.\nQuestion: What holds?\n"
    )
    extracted = extract_delivered_block_texts(bounded_prompt, {"S1", "S2"})
    assert extracted == {
        "S1": "Bounded queue stops growth.",
        "S2": "Latency held flat at 12ms.",
    }

    rendered, footnotes = render_answer_citations(
        "Queues bound growth [S1]. Latency held flat [S2].",
        {"block_aliases": packed_manifest["block_aliases"]},
        style="footnotes",
    )
    assert rendered == "Queues bound growth [1]. Latency held flat [2]."
    assert footnotes == [
        "[1] [S1] Systems: window:f1:sha1 (Spec note)",
        "[2] [S2] Systems: window:f2:sha2 (Bench note)",
    ]


def test_check_cited_sentences_runs_advisory_pass():
    manifest = {
        "block_aliases": {
            "S1": {"key": "window:f1:sha1", "expert": "Systems", "label": "Spec note"},
            "S2": {"key": "window:f2:sha2", "expert": "Systems", "label": "Bench note"},
        }
    }
    user_prompt = "[S1] Queues stay bounded at 64 items.\n\n[S2] Latency averaged 14ms.\n"
    answer = "Queues cap at 64 items [S1]. Throughput doubled [S2]. Unknown note [S99]."

    calls: list[tuple[str, str]] = []

    async def fake_checker(claim: str, passage: str) -> CheckVerdict:
        calls.append((claim, passage))
        if "64 items" in claim:
            return CheckVerdict(True, CheckAssurance.SAME_VENDOR_FRESH_CONTEXT, "ollama", reason="Matches passage")
        return CheckVerdict(False, CheckAssurance.SAME_VENDOR_FRESH_CONTEXT, "ollama", reason="Throughput is absent")

    report = asyncio.run(
        check_cited_sentences(
            answer,
            manifest,
            user_prompt=user_prompt,
            checker=fake_checker,
            checker_label="local:granite3-guardian:8b",
        )
    )
    assert len(calls) == 2
    assert report["advisory"] is True
    assert report["checked_pairs"] == 2
    assert report["supported_count"] == 1
    assert report["unsupported_count"] == 1
    assert report["unverified_count"] == 0
    assert report["results"][0]["label"] == "supported by the delivered passage according to local:granite3-guardian:8b"
    assert (
        report["results"][1]["label"] == "unsupported by the delivered passage according to local:granite3-guardian:8b"
    )


def test_expert_council_synthesise_with_citation_aliases_scope(monkeypatch):
    seen_prompts: list[str] = []

    async def fake_dispatch(*, user_prompt, pre_dispatch_callback=None, **kwargs):
        seen_prompts.append(user_prompt)
        if pre_dispatch_callback is not None:
            await pre_dispatch_callback()
        return SynthesisProviderResponse(
            text="Prefer streaming validation [P1]. Evidence confirms flat tail latency [S1].",
            usage={"input_tokens": 10, "output_tokens": 10, "cost": 0.0},
            provider_request_id="req-local-1",
            stop_reason="stop",
        )

    monkeypatch.setattr("deepr.experts.council.dispatch_synthesis", fake_dispatch)
    council = ExpertCouncil(synthesis_provider="local", synthesis_model="qwen3.8:27b")
    council._require_owned_synthesis_authority = lambda: None
    perspectives = [_make_perspective("Alpha", key_suffix="alpha")]
    with citation_aliases_scope(True):
        result = asyncio.run(council._synthesise("How should streaming validation work?", perspectives, 0.0))

    assert len(seen_prompts) == 1
    assert "[P1]" in seen_prompts[0] and "[S1]" in seen_prompts[0]
    citations = copy.deepcopy(result["answer_citations"])
    assert citations["sentence_count"] == 2
    assert citations["cited_sentence_count"] == 2
    assert citations["uncited_claim_sentences"] == []
    assert citations["unknown_alias_count"] == 0
    assert "P1" in citations["resolved_aliases"]
    assert "S1" in citations["resolved_aliases"]
