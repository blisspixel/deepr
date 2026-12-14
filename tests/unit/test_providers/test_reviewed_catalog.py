"""Reviewed releases have exact price contracts without automatic promotion."""

import pytest

from deepr.providers.registry import (
    get_cached_input_pricing,
    get_cheapest_model,
    get_fastest_model,
    get_largest_context_model,
    get_model_capability,
    get_models_by_specialization,
    get_token_pricing,
)
from deepr.providers.registry_pricing import get_resolved_model_contract_identity
from deepr.providers.reviewed_catalog import REVIEWED_CAPABILITIES
from deepr.routing.auto_mode import _enrich_with_provisional


@pytest.mark.parametrize(
    "model,input_rate,cached_rate,output_rate",
    [
        ("gpt-6.3-astra", 8.0, 0.4, 40.0),
        ("gpt-6.2-astra", 8.0, 0.4, 40.0),
        ("gpt-6.2-sol", 2.0, 0.1, 10.0),
        ("gpt-6-astra", 10.0, 1.0, 50.0),
        ("gpt-6.1-sol", 2.0, 0.1, 10.0),
        ("gpt-6-luna", 0.1, 0.01, 0.5),
        ("gpt-6.1-terra", 1.0, 0.05, 5.0),
        ("gpt-6-sol", 2.0, 0.2, 10.0),
        ("claude-fable-5-1", 10.0, 0.25, 50.0),
        ("claude-opus-5-5", 4.0, 0.2, 20.0),
        ("claude-sonnet-5-5", 2.0, 0.1, 10.0),
        ("claude-haiku-5-5", 0.5, 0.05, 2.5),
        ("grok-4.7", 2.0, 0.5, 6.0),
        ("gemini-4-carbon", 4.0, 0.2, 20.0),
        ("gemini-4-neon", 3.0, 0.15, 15.0),
        ("gemini-4-hydrogen", 1.5, 0.075, 7.5),
    ],
)
def test_reviewed_releases_resolve_exact_prices(model, input_rate, cached_rate, output_rate):
    assert get_token_pricing(model) == {"input": input_rate, "output": output_rate}
    assert get_cached_input_pricing(model) == pytest.approx(cached_rate)
    identity = get_resolved_model_contract_identity(model)
    assert identity is not None
    assert "/".join(identity) in REVIEWED_CAPABILITIES


@pytest.mark.parametrize(
    "model",
    ["gpt-6.3-astra", "gpt-6.2-astra", "gpt-6.2-sol", "gpt-6-astra", "gpt-6.1-sol", "gpt-6.1-terra", "gpt-6-sol", "gpt-6-luna"],
)
def test_reviewed_openai_long_context_boundary(model):
    base = get_token_pricing(model)
    cached = get_cached_input_pricing(model)
    assert cached is not None
    assert get_token_pricing(model, input_tokens=272_000) == base
    assert get_cached_input_pricing(model, input_tokens=272_000) == cached
    assert get_token_pricing(model, input_tokens=272_001) == {
        "input": base["input"] * 2,
        "output": base["output"] * 1.5,
    }
    assert get_cached_input_pricing(model, input_tokens=272_001) == pytest.approx(cached * 2)


def test_haiku_5_5_keeps_the_over_100k_cap_for_short_prompts():
    assert get_token_pricing("claude-haiku-5-5", input_tokens=100_000) == {"input": 0.5, "output": 2.5}
    assert get_cached_input_pricing("claude-haiku-5-5", input_tokens=100_000) == pytest.approx(0.05)
    capability = REVIEWED_CAPABILITIES["anthropic/claude-haiku-5-5"]
    assert capability.cache_write_cost_per_1m == pytest.approx(0.625)
    assert capability.context_window == 1_000_000
    assert capability.max_output_tokens == 128_000
    assert capability.preview_only is False


def test_gpt_6_sol_cache_stays_distinct_from_gpt_6_1_sol():
    assert get_cached_input_pricing("gpt-6-sol") == pytest.approx(0.2)
    assert get_cached_input_pricing("gpt-6.1-sol") == pytest.approx(0.1)


def test_reviewed_grok_uses_conservative_long_context_cap():
    assert get_token_pricing("grok-4.7", input_tokens=199_999) == {"input": 2.0, "output": 6.0}
    assert get_token_pricing("grok-4.7", input_tokens=200_000) == {"input": 4.0, "output": 12.0}
    assert get_cached_input_pricing("grok-4.7", input_tokens=200_000) == 1.0


def test_promoted_releases_are_selectable_and_preview_rows_stay_out():
    promoted = {key for key, cap in REVIEWED_CAPABILITIES.items() if not cap.preview_only}
    preview = {key for key, cap in REVIEWED_CAPABILITIES.items() if cap.preview_only}
    assert "openai/gpt-6.2-sol" in promoted
    assert "openai/gpt-6.3-astra" in promoted
    assert "openai/gpt-6.2-astra" in promoted
    assert "gemini/gemini-4-neon" in promoted
    assert "gemini/gemini-4-hydrogen" in promoted
    assert "openai/gpt-6.1-sol" in promoted
    assert "openai/gpt-6-sol" in preview
    assert "anthropic/claude-fable-5-1" in preview
    rankings = _enrich_with_provisional(None)
    assert rankings is not None
    ranked = {f"{provider}/{model}" for rows in rankings.values() for provider, model, _, _ in rows}
    assert preview.isdisjoint(ranked)
    for selector in (get_cheapest_model, get_fastest_model, get_largest_context_model):
        selected = selector()
        assert f"{selected.provider}/{selected.model}" not in preview
        assert not selected.preview_only
    assert all(not model.preview_only for model in get_models_by_specialization("reasoning"))


def test_historical_rows_stay_priced_and_embeddings_stay_put():
    assert get_token_pricing("gpt-5.6-sol") == {"input": 4.0, "output": 20.0}
    assert get_token_pricing("o3-deep-research")["input"] > 0
    assert get_token_pricing("text-embedding-3-small") == {"input": 0.02, "output": 0.0}
    assert get_token_pricing("grok-4.6")["input"] == 2.0
    assert get_model_capability("openai", "gpt-5.6-sol") is not None


def test_currency_review_preserves_workload_aliases():
    assert get_resolved_model_contract_identity("gpt-5.6") == ("openai", "gpt-5.6-sol")
    assert get_resolved_model_contract_identity("gemini-flash") == ("gemini", "gemini-3.8-flash")
    assert get_resolved_model_contract_identity("gemini-pro") == ("gemini", "gemini-4-carbon")


def test_deprecated_sonnet_retains_historical_pricing_without_provisional_promotion():
    capability = get_model_capability("anthropic", "claude-sonnet-4-5")
    assert capability is not None
    assert capability.deprecated
    assert capability.successor == "anthropic/claude-sonnet-5-5"
    assert get_token_pricing(capability.model) == {"input": 3.0, "output": 15.0}
    rankings = _enrich_with_provisional(None)
    assert rankings is not None
    assert all(model != capability.model for rows in rankings.values() for _, model, _, _ in rows)


def test_deprecated_opus_4_5_retains_historical_pricing_without_provisional_promotion():
    capability = get_model_capability("anthropic", "claude-opus-4-5")
    assert capability is not None
    assert capability.deprecated
    assert capability.successor == "anthropic/claude-opus-5-5"
    assert get_token_pricing(capability.model) == {"input": 5.0, "output": 25.0}
    rankings = _enrich_with_provisional(None)
    assert rankings is not None
    assert all(model != capability.model for rows in rankings.values() for _, model, _, _ in rows)


def test_deprecated_gemini_4_argon_retains_historical_pricing_without_provisional_promotion():
    capability = get_model_capability("gemini", "gemini-4-argon")
    assert capability is not None
    assert capability.deprecated is True
    assert capability.successor == "gemini/gemini-4-carbon"
    assert get_token_pricing(capability.model) == {"input": 4.0, "output": 20.0}
    rankings = _enrich_with_provisional(None)
    assert rankings is not None
    assert all(model != capability.model for rows in rankings.values() for _, model, _, _ in rows)


def test_deprecated_entries_cannot_win_direct_selectors(monkeypatch):
    from dataclasses import replace

    from deepr.providers.registry import MODEL_CAPABILITIES

    active = get_model_capability("openai", "gpt-5.6-sol")
    assert active is not None
    retired = replace(
        active, model="retired", deprecated=True, cost_per_query=0, latency_ms=1, context_window=2_000_000
    )
    monkeypatch.setitem(MODEL_CAPABILITIES, "openai/retired", retired)
    for selector in (get_cheapest_model, get_fastest_model, get_largest_context_model):
        assert not selector().deprecated
    assert all(not model.deprecated for model in get_models_by_specialization("reasoning"))
