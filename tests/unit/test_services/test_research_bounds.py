"""No-network contracts for bounded paid research requests."""

from __future__ import annotations

import pytest

from deepr.providers.base import ResearchRequest, ToolConfig, UsageStats
from deepr.services.research_bounds import (
    ResearchRequestBoundsError,
    bounded_research_cost_estimate,
    request_bound_metadata,
    validate_persisted_request_bounds,
    validate_provider_payload_bytes,
    validate_research_request_bounds,
)


@pytest.fixture(autouse=True)
def _no_provider_keys(monkeypatch) -> None:
    for name in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY", "XAI_API_KEY", "OPENROUTER_API_KEY"):
        monkeypatch.delenv(name, raising=False)


def test_openai_envelope_includes_exact_token_and_web_ceilings() -> None:
    request = ResearchRequest(
        prompt="Research",
        model="o4-mini-deep-research",
        system_message="Test",
        tools=[
            ToolConfig(type="web_search_preview"),
        ],
        max_input_tokens=128_000,
        max_output_tokens=16_000,
        max_tool_calls=10,
        max_provider_requests=1,
    )

    # o4-mini-deep-research shut down on 2026-07-23 and is refused at dispatch.
    # Its retained small-context price contract still exercises the envelope
    # arithmetic through an explicit write-free preview.
    estimate = bounded_research_cost_estimate(request=request, provider="openai", allow_preview_only=True)

    # $1/$4 per MTok + $0.025 per web call.
    assert estimate.max_cost == pytest.approx(0.442)
    assert estimate.expected_cost == estimate.max_cost


def test_code_interpreter_fails_closed_without_memory_and_session_envelope() -> None:
    request = ResearchRequest(
        prompt="Research",
        model="gpt-5.6-terra",
        system_message="Test",
        tools=[ToolConfig(type="code_interpreter", container={"type": "auto", "memory_limit": "4g"})],
        max_input_tokens=128_000,
        max_output_tokens=16_000,
        max_tool_calls=10,
        max_provider_requests=1,
    )

    with pytest.raises(ResearchRequestBoundsError) as raised:
        bounded_research_cost_estimate(request=request, provider="openai")

    assert raised.value.code == "research_code_interpreter_cost_unbounded"


def test_multiple_provider_requests_multiply_model_and_tool_ceiling() -> None:
    request = ResearchRequest(
        prompt="Research",
        model="o3-deep-research",
        system_message="Test",
        tools=[ToolConfig(type="web_search_preview")],
        max_input_tokens=128_000,
        max_output_tokens=16_000,
        max_tool_calls=16,
        max_provider_requests=2,
    )

    # Retired small-context contract, priced through an explicit preview (see above).
    estimate = bounded_research_cost_estimate(request=request, provider="OpenAIProvider", allow_preview_only=True)

    # Each request: $0.64 input + $0.32 output + $0.40 maximum web calls.
    assert estimate.max_cost == pytest.approx(2.72)


def test_serialized_request_and_exact_provider_payload_have_hard_byte_limits() -> None:
    request = ResearchRequest(
        prompt="x" * 300,
        model="o4-mini-deep-research",
        system_message="Test",
        max_request_bytes=512,
    )
    with pytest.raises(ResearchRequestBoundsError) as raised:
        validate_research_request_bounds(request)
    assert raised.value.code == "research_request_bytes_exceeded"

    with pytest.raises(ResearchRequestBoundsError) as provider_raised:
        validate_provider_payload_bytes({"input": "x" * 600}, 512)
    assert provider_raised.value.code == "research_provider_payload_bytes_exceeded"


def test_invalid_boolean_bound_is_rejected() -> None:
    request = ResearchRequest(
        prompt="Research",
        model="o4-mini-deep-research",
        system_message="Test",
        max_provider_requests=True,  # type: ignore[arg-type]
    )
    with pytest.raises(ResearchRequestBoundsError) as raised:
        validate_research_request_bounds(request)
    assert raised.value.code == "invalid_research_request_bound"


def test_file_search_fails_before_spend_until_storage_is_bounded() -> None:
    request = ResearchRequest(
        prompt="Research",
        model="gpt-5.6-terra",
        system_message="Test",
        tools=[ToolConfig(type="file_search", vector_store_ids=["vs-1"])],
    )
    with pytest.raises(ResearchRequestBoundsError) as raised:
        bounded_research_cost_estimate(request=request, provider="openai")
    assert raised.value.code == "research_file_storage_unbounded"


def test_gemini_deep_research_explains_missing_provider_budget_control() -> None:
    request = ResearchRequest(
        prompt="Research",
        model="deep-research-max-preview-04-2026",
        system_message="Test",
    )
    with pytest.raises(ResearchRequestBoundsError) as raised:
        bounded_research_cost_estimate(request=request, provider="gemini")
    assert raised.value.code == "gemini_deep_research_budget_unbounded"
    assert "autonomous tool loop" in str(raised.value)


@pytest.mark.parametrize(
    ("model", "expected_maximum"),
    [
        ("gemini-flash", 0.019788),
        ("gemini-flash-lite", 0.0049576),
    ],
)
def test_current_gemini_aliases_have_exact_bounded_pricing(model: str, expected_maximum: float) -> None:
    request = ResearchRequest(
        prompt="Research",
        model=model,
        system_message="Test",
        max_input_tokens=8_192,
        max_output_tokens=1_000,
        max_provider_requests=1,
    )

    estimate = bounded_research_cost_estimate(request=request, provider="gemini")

    assert estimate.max_cost == pytest.approx(expected_maximum)


@pytest.mark.parametrize("model", ["gemini-flash", "gemini-flash-lite"])
def test_current_gemini_aliases_enforce_provider_output_limit(model: str) -> None:
    request = ResearchRequest(
        prompt="Research",
        model=model,
        system_message="Test",
        max_input_tokens=8_192,
        max_output_tokens=65_537,
        max_provider_requests=1,
    )

    with pytest.raises(ResearchRequestBoundsError) as raised:
        bounded_research_cost_estimate(request=request, provider="gemini")

    assert raised.value.code == "research_output_bound_unsupported"
    assert "65,536" in str(raised.value)


@pytest.mark.parametrize(
    ("model", "provider", "max_input_tokens", "expected_maximum"),
    [
        ("gemini-4-argon", "gemini", 200_000, 2.0),
        ("gemini-4-argon", "gemini", 200_001, 2.000008),
        # Reviewed $2/$10 and $8/$40 per MTok; above 272K, input is 2x and output 1.5x.
        ("gpt-6.2-sol", "openai", 272_000, 1.288),
        ("gpt-6.2-sol", "openai", 272_001, 2.476008),
        ("gpt-6.2-astra", "openai", 272_000, 5.152),
        ("gpt-6.2-astra", "openai", 272_001, 9.904032),
        # Reviewed $4/$20 per MTok; above 272K, input is 2x and output 1.5x.
        ("gpt-5.6", "openai", 272_000, 2.576),
        ("gpt-5.6", "openai", 272_001, 4.952016),
        ("grok-4.6", "xai", 199_999, 0.919996),
        ("grok-4.6", "xai", 200_000, 1.84),
        ("grok-4.6", "xai", 200_001, 1.840008),
        ("grok-4.5", "xai", 199_999, 0.919996),
        ("grok-4.5", "xai", 200_000, 1.84),
        ("grok-4.5", "xai", 200_001, 1.840008),
        ("grok-4.3", "xai", 199_999, 0.5499975),
        ("grok-4.3", "xai", 200_000, 1.1),
        ("grok-4.3", "xai", 200_001, 1.100005),
        ("grok-build-0.1", "xai", 199_999, 0.439998),
        ("grok-build-0.1", "xai", 200_000, 0.88),
        ("grok-build-0.1", "xai", 200_001, 0.880004),
        ("grok-4.20-0309-reasoning", "xai", 199_999, 0.5499975),
        ("grok-4.20-0309-reasoning", "xai", 200_000, 1.1),
        ("grok-4.20-0309-reasoning", "xai", 200_001, 1.100005),
        ("grok-4.20-0309-non-reasoning", "xai", 199_999, 0.5499975),
        ("grok-4.20-0309-non-reasoning", "xai", 200_000, 1.1),
        ("grok-4.20-0309-non-reasoning", "xai", 200_001, 1.100005),
    ],
)
def test_tiered_research_reservation_covers_maximum_settlement(
    model: str,
    provider: str,
    max_input_tokens: int,
    expected_maximum: float,
) -> None:
    max_output_tokens = 10_000
    max_provider_requests = 2
    request = ResearchRequest(
        prompt="Research",
        model=model,
        system_message="Test",
        max_input_tokens=max_input_tokens,
        max_output_tokens=max_output_tokens,
        max_provider_requests=max_provider_requests,
    )

    historical = model in {"grok-build-0.1", "gemini-4-argon"}
    if historical:
        with pytest.raises(ResearchRequestBoundsError) as refused:
            bounded_research_cost_estimate(request=request, provider=provider)
        assert refused.value.code == "research_model_deprecated"
    estimate = bounded_research_cost_estimate(request=request, provider=provider, allow_preview_only=historical)
    maximum_settlement = (
        UsageStats.calculate_cost_with_cached_input(
            max_input_tokens,
            max_output_tokens,
            model,
            cached_input_tokens=0,
        )
        * max_provider_requests
    )

    assert maximum_settlement == pytest.approx(expected_maximum)
    assert estimate.max_cost >= maximum_settlement


def test_grok_multi_agent_boundary_remains_blocked_without_parent_reservation() -> None:
    request = ResearchRequest(
        prompt="Research",
        model="grok-4.20-multi-agent-0309",
        system_message="Test",
        max_input_tokens=200_000,
        max_output_tokens=10_000,
        max_provider_requests=2,
    )

    with pytest.raises(ResearchRequestBoundsError) as raised:
        bounded_research_cost_estimate(request=request, provider="xai")

    assert raised.value.code == "xai_multi_agent_research_budget_unbounded"


def test_provider_model_mismatch_fails_before_cost_admission() -> None:
    request = ResearchRequest(
        prompt="Research",
        model="gemini-3.8-flash",
        system_message="Test",
        max_input_tokens=8_192,
        max_output_tokens=1_000,
        max_provider_requests=1,
    )

    with pytest.raises(ResearchRequestBoundsError) as raised:
        bounded_research_cost_estimate(request=request, provider="xai")

    assert raised.value.code == "research_provider_model_mismatch"
    assert "gemini" in str(raised.value)
    assert "xai" in str(raised.value)


def test_azure_accepts_openai_model_contracts() -> None:
    request = ResearchRequest(
        prompt="Research",
        model="gpt-5.6-terra",
        system_message="Test",
        tools=[],
        max_input_tokens=8_192,
        max_output_tokens=1_000,
        max_provider_requests=1,
    )

    estimate = bounded_research_cost_estimate(request=request, provider="azure")

    assert estimate.max_cost > 0


def test_openrouter_exact_model_can_be_priced_only_for_preview() -> None:
    request = ResearchRequest(
        prompt="Research",
        model="qwen/qwen3.8-omni-flash",
        system_message="Test",
        max_input_tokens=8_192,
        max_output_tokens=1_000,
        max_provider_requests=1,
    )

    estimate = bounded_research_cost_estimate(
        request=request,
        provider="openrouter",
        allow_preview_only=True,
    )

    # Ordinary input and a full-input cache write are both reserved.
    assert estimate.max_cost == pytest.approx(0.0029276)
    assert "cache-write reserve/request" in estimate.reasoning


@pytest.mark.parametrize(
    ("model", "requests"),
    [
        ("openai/gpt-6.2-sol", 3),
        ("openai/gpt-6-luna", 3),
        ("openai/gpt-6.3-astra", 1),
        ("anthropic/claude-sonnet-5.5", 3),
        ("anthropic/claude-opus-5.5", 2),
        ("anthropic/claude-haiku-5.5", 3),
        ("google/gemini-3.8-flash", 3),
        ("google/gemini-helium", 3),
        ("x-ai/grok-4.7", 3),
        ("qwen/qwen3.8-omni-flash", 3),
        ("qwen/qwen4-max", 3),
        ("deepseek/deepseek-v4.1-flash-1214", 3),
        ("moonshotai/kimi-k3.1-pro", 3),
    ],
)
def test_every_openrouter_preview_full_envelope_stays_within_absolute_ceiling(model: str, requests: int) -> None:
    request = ResearchRequest(
        prompt="Research",
        model=model,
        system_message="Test",
        max_input_tokens=128_000,
        max_output_tokens=16_000,
        max_provider_requests=requests,
    )

    estimate = bounded_research_cost_estimate(
        request=request,
        provider="openrouter",
        allow_preview_only=True,
    )

    assert 0 < estimate.max_cost <= 5.0
    assert estimate.expected_cost == estimate.max_cost


def test_openrouter_dispatch_envelope_fails_closed() -> None:
    request = ResearchRequest(
        prompt="Research",
        model="openai/gpt-6-luna",
        system_message="Test",
        max_input_tokens=8_192,
        max_output_tokens=1_000,
        max_provider_requests=1,
    )

    with pytest.raises(ResearchRequestBoundsError) as raised:
        bounded_research_cost_estimate(request=request, provider="openrouter")

    assert raised.value.code == "research_provider_preview_only"
    assert "no executable adapter" in str(raised.value)


def test_attended_openrouter_envelope_is_admitted_without_tools() -> None:
    request = ResearchRequest(
        prompt="Research",
        model="openai/gpt-6-luna",
        system_message="Test",
        tools=[],
        max_input_tokens=8_000,
        max_output_tokens=4_000,
        max_provider_requests=1,
        max_tool_calls=1,
    )

    estimate = bounded_research_cost_estimate(
        request=request,
        provider="openrouter",
        allow_attended_openrouter=True,
    )

    assert 0 < estimate.max_cost <= 5.0


@pytest.mark.parametrize("model", ["gemini-3-pro-preview", "gemini-3.1-flash-lite-preview"])
def test_deprecated_gemini_model_fails_before_cost_admission(model: str) -> None:
    request = ResearchRequest(
        prompt="Research",
        model=model,
        system_message="Test",
        max_input_tokens=8_192,
        max_output_tokens=1_000,
        max_provider_requests=1,
    )

    with pytest.raises(ResearchRequestBoundsError) as raised:
        bounded_research_cost_estimate(request=request, provider="gemini")

    assert raised.value.code == "research_model_deprecated"
    assert "successor" in str(raised.value)


@pytest.mark.parametrize("model", ["gpt-4.1-nano", "o3-deep-research", "gpt-5-mini"])
def test_retired_openai_model_is_previewable_but_never_admitted(model: str) -> None:
    """#292: explicit write-free previews keep historical pricing; dispatch refuses."""
    request = ResearchRequest(
        prompt="Research",
        model=model,
        system_message="Test",
        max_input_tokens=8_192,
        max_output_tokens=1_000,
        max_provider_requests=1,
    )

    with pytest.raises(ResearchRequestBoundsError) as raised:
        bounded_research_cost_estimate(request=request, provider="openai")
    assert raised.value.code == "research_model_deprecated"
    assert "gpt-6" in str(raised.value)

    preview = bounded_research_cost_estimate(request=request, provider="openai", allow_preview_only=True)
    assert preview.max_cost > 0


def test_persisted_request_bounds_must_match_exactly() -> None:
    request = ResearchRequest(
        prompt="Research",
        model="o4-mini-deep-research",
        system_message="Test",
    )
    metadata = request_bound_metadata(request)
    validate_persisted_request_bounds(metadata, request)

    metadata["research_max_output_tokens"] += 1
    with pytest.raises(ResearchRequestBoundsError) as raised:
        validate_persisted_request_bounds(metadata, request)
    assert raised.value.code == "research_request_bounds_mismatch"
