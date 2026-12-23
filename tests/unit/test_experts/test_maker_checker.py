"""Tests for the cross-vendor maker-checker core."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from deepr.experts.maker_checker import (
    ASSURANCE_LEVELS,
    VERIFIED_ASSURANCES,
    CheckAssurance,
    CheckVerdict,
    assurance_short_label,
    build_disconfirm_messages,
    check_claim,
    choose_checker_vendor,
    is_verified_assurance,
    make_grounding_checker,
    parse_verdict,
)
from deepr.experts.semantic_model_gate import _mark_zero_dollar_client


class _FakeClient:
    """OpenAI-shaped chat client returning a canned reply (or raising)."""

    def __init__(self, reply: str | None = None, error: Exception | None = None):
        self._reply = reply
        self._error = error
        self.calls: list[dict] = []

        async def _create(**kwargs):
            self.calls.append(kwargs)
            if self._error:
                raise self._error
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=self._reply))])

        self.chat = SimpleNamespace(completions=SimpleNamespace(create=_create))
        _mark_zero_dollar_client(self, capacity_source="local")


class TestChooseCheckerVendor:
    def test_prefers_a_different_vendor(self):
        choice = choose_checker_vendor("openai", ["openai", "anthropic"])
        assert choice.vendor == "anthropic"
        assert choice.assurance is CheckAssurance.CROSS_VENDOR

    def test_order_controls_preference(self):
        choice = choose_checker_vendor("openai", ["xai", "anthropic"])
        assert choice.vendor == "xai"  # first different vendor wins

    def test_falls_back_to_same_vendor_fresh_context(self):
        choice = choose_checker_vendor("openai", ["openai"])
        assert choice.vendor == "openai"
        assert choice.assurance is CheckAssurance.SAME_VENDOR_FRESH_CONTEXT

    def test_unverified_when_no_vendor(self):
        choice = choose_checker_vendor("openai", [])
        assert choice.vendor is None
        assert choice.assurance is CheckAssurance.UNVERIFIED


class TestParseVerdict:
    @pytest.mark.parametrize(
        ("reply", "expected"),
        [
            ("SUPPORTED\nThe evidence states it directly.", True),
            ("UNSUPPORTED\nThe evidence never mentions the figure.", False),
            ("UNVERIFIABLE\nNot enough evidence.", None),
            ("supported", True),
            ("unsupported - the number is different", False),
            ("Maybe?", None),  # off-format -> could not verify, never a verdict
            ("", None),
        ],
    )
    def test_first_word_decides(self, reply, expected):
        supported, _reason = parse_verdict(reply)
        assert supported is expected

    def test_reason_is_captured_and_bounded(self):
        _supported, reason = parse_verdict("UNSUPPORTED\n" + "x" * 500)
        assert reason.startswith("x")
        assert len(reason) <= 200


class TestPrompt:
    def test_fresh_context_contains_only_claim_and_evidence(self):
        messages = build_disconfirm_messages("Topic X shipped in 2026", "Topic X shipped in 2026 per the release.")
        user = messages[1]["content"]
        assert "CLAIM:" in user and "EVIDENCE:" in user
        assert "Topic X shipped in 2026" in user
        # The disconfirm/entailment framing is in the system prompt.
        assert "entail" in messages[0]["content"].lower()

    def test_missing_evidence_is_marked(self):
        messages = build_disconfirm_messages("A claim", "")
        assert "(no evidence provided)" in messages[1]["content"]


class TestCheckClaim:
    async def test_unproven_client_is_rejected_before_dispatch(self):
        client = _FakeClient(reply="SUPPORTED")
        delattr(client, "_deepr_zero_dollar_capacity")

        with pytest.raises(ValueError, match="zero-dollar capacity proof"):
            await check_claim(
                "X",
                "X is stated.",
                client=client,
                checker_vendor="anthropic",
                assurance=CheckAssurance.CROSS_VENDOR,
                model="claude",
            )

        assert client.calls == []

    async def test_supported_claim_passes(self):
        client = _FakeClient(reply="SUPPORTED\nDirectly stated.")
        verdict = await check_claim(
            "X",
            "X is stated.",
            client=client,
            checker_vendor="anthropic",
            assurance=CheckAssurance.CROSS_VENDOR,
            model="claude",
        )
        assert verdict.supported is True
        assert verdict.refuted is False
        assert verdict.assurance is CheckAssurance.CROSS_VENDOR
        assert verdict.checker_vendor == "anthropic"

    async def test_unsupported_claim_is_refuted(self):
        client = _FakeClient(reply="UNSUPPORTED\nThe evidence says $10, the claim says $30.")
        verdict = await check_claim(
            "Price is $30",
            "The price is $10.",
            client=client,
            checker_vendor="anthropic",
            assurance=CheckAssurance.CROSS_VENDOR,
            model="claude",
        )
        assert verdict.supported is False
        assert verdict.refuted is True

    async def test_no_client_is_unverified(self):
        verdict = await check_claim(
            "X", "E", client=None, checker_vendor=None, assurance=CheckAssurance.UNVERIFIED, model="m"
        )
        assert verdict.supported is None
        assert verdict.assurance is CheckAssurance.UNVERIFIED
        assert verdict.refuted is False

    async def test_model_failure_is_could_not_verify_not_a_refutation(self):
        client = _FakeClient(error=RuntimeError("provider down"))
        verdict = await check_claim(
            "X",
            "E",
            client=client,
            checker_vendor="xai",
            assurance=CheckAssurance.CROSS_VENDOR,
            model="grok",
        )
        assert verdict.supported is None  # could not verify
        assert verdict.refuted is False  # a failure is NOT a refutation
        assert verdict.checker_vendor == "xai"

    async def test_passes_model_and_fresh_context_prompt_to_client(self):
        client = _FakeClient(reply="SUPPORTED")
        await check_claim(
            "claim text",
            "evidence text",
            client=client,
            checker_vendor="anthropic",
            assurance=CheckAssurance.CROSS_VENDOR,
            model="claude-x",
        )
        call = client.calls[0]
        assert call["model"] == "claude-x"
        assert any("evidence text" in m["content"] for m in call["messages"])


async def test_make_grounding_checker_adapts_client_to_absorber_seam():
    client = _FakeClient(reply="SUPPORTED\nThe evidence states it.")
    checker = make_grounding_checker(
        client=client,
        checker_vendor="anthropic",
        assurance=CheckAssurance.CROSS_VENDOR,
        model="claude",
    )

    verdict = await checker("claim text", "evidence text")

    assert verdict.supported is True
    assert verdict.checker_vendor == "anthropic"
    assert client.calls[0]["model"] == "claude"


def test_verdict_to_dict_shape():
    v = CheckVerdict(False, CheckAssurance.CROSS_VENDOR, "anthropic", "mismatch")
    assert v.to_dict() == {
        "supported": False,
        "assurance": "cross_vendor",
        "checker_vendor": "anthropic",
        "reason": "mismatch",
    }


def test_assurance_level_constants_track_the_enum():
    # Pin the literal values and order, not the derivation expression: this fails
    # if a level is renamed, reordered, or dropped, which a self-referential
    # `tuple(level.value for level in CheckAssurance)` assertion could never catch.
    assert ASSURANCE_LEVELS == ("cross_vendor", "same_vendor_fresh_context", "unverified")
    assert VERIFIED_ASSURANCES == {
        CheckAssurance.CROSS_VENDOR.value,
        CheckAssurance.SAME_VENDOR_FRESH_CONTEXT.value,
    }
    # UNVERIFIED is the one level that is never counted as corroborated.
    assert CheckAssurance.UNVERIFIED.value not in VERIFIED_ASSURANCES


def test_is_verified_assurance_only_true_for_real_checks():
    assert is_verified_assurance("cross_vendor") is True
    assert is_verified_assurance("same_vendor_fresh_context") is True
    assert is_verified_assurance("unverified") is False
    # An empty string, None, or an unrecognized value is never "verified": the
    # predicate answers "did a checker corroborate this", not "assume the best".
    assert is_verified_assurance("") is False
    assert is_verified_assurance(None) is False
    assert is_verified_assurance("something_new") is False


def test_assurance_short_label_keeps_levels_distinct():
    # Cross-vendor (two independent vendors) is a stronger signal than a single
    # vendor's fresh-context re-check, so the labels must not collapse together.
    assert assurance_short_label("cross_vendor") == "cross-vendor verified"
    assert assurance_short_label("same_vendor_fresh_context") == "same-vendor verified"
    # Unverified and unknown values render no label at all: absence is the honest
    # signal, never a fabricated "unverified" annotation on the belief line.
    assert assurance_short_label("unverified") == ""
    assert assurance_short_label(None) == ""
    assert assurance_short_label("mystery") == ""


def test_granite_guardian_template_detection_and_inverted_verdict_mapping():
    import asyncio
    from types import SimpleNamespace

    from deepr.experts.maker_checker import (
        build_granite_guardian_messages,
        is_granite_guardian_model,
        make_grounding_checker,
        parse_granite_guardian_verdict,
    )

    assert is_granite_guardian_model("granite3-guardian:8b") is True
    assert is_granite_guardian_model("ibm/granite-guardian-3.2-5b") is True
    assert is_granite_guardian_model("qwen3.8:27b") is False

    messages = build_granite_guardian_messages("Claim B.", "Passage A.")
    assert messages == [
        {"role": "system", "content": "groundedness"},
        {"role": "user", "content": "Passage A."},
        {"role": "assistant", "content": "Claim B."},
    ]
    assert parse_granite_guardian_verdict("No")[0] is True
    assert parse_granite_guardian_verdict("Yes")[0] is False
    assert parse_granite_guardian_verdict("unclear")[0] is None

    safe_client = _FakeClient("No")
    checker = make_grounding_checker(
        client=safe_client,
        checker_vendor="ollama",
        assurance=CheckAssurance.SAME_VENDOR_FRESH_CONTEXT,
        model="granite3-guardian:8b",
        checker_template="auto",
    )
    verdict = asyncio.run(checker("Claim B.", "Passage A."))
    assert safe_client.calls[0]["messages"] == messages
    assert verdict.supported is True

    risk_client = _FakeClient("Yes")
    risk_checker = make_grounding_checker(
        client=risk_client,
        checker_vendor="ollama",
        assurance=CheckAssurance.SAME_VENDOR_FRESH_CONTEXT,
        model="granite3-guardian:8b",
        checker_template="granite-guardian",
    )
    assert asyncio.run(risk_checker("Claim B.", "Passage A.")).supported is False
