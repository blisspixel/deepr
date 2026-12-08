"""Unit tests for the model capabilities registry (Phase 3a)."""

import pytest

from deepr.providers.registry import (
    MODEL_CAPABILITIES,
    ModelCapability,
    get_cached_input_pricing,
    get_cheapest_model,
    get_cost_estimate,
    get_fastest_model,
    get_largest_context_model,
    get_model_capability,
    get_models_by_specialization,
    is_auto_selectable,
)


class TestModelCapabilities:
    """Test cases for model capabilities registry."""

    def test_registry_not_empty(self):
        """Test that registry contains model definitions."""
        assert len(MODEL_CAPABILITIES) > 0
        assert "openai/gpt-5.6-sol" in MODEL_CAPABILITIES
        sol = MODEL_CAPABILITIES["openai/gpt-5.6-sol"]
        assert "task default" not in " ".join(sol.strengths).lower()
        assert "openai/gpt-5.4" in MODEL_CAPABILITIES
        assert "openai/gpt-5.4-pro" in MODEL_CAPABILITIES
        assert "xai/grok-4-6" in MODEL_CAPABILITIES
        assert "xai/grok-build-0-1" in MODEL_CAPABILITIES
        assert "xai/grok-4-20-reasoning" in MODEL_CAPABILITIES
        assert "openrouter/qwen/qwen3.8-flash" in MODEL_CAPABILITIES

    def test_all_capabilities_valid(self):
        """Test that all model capabilities have required fields."""
        for key, cap in MODEL_CAPABILITIES.items():
            assert isinstance(cap, ModelCapability)
            assert cap.provider is not None
            assert cap.model is not None
            assert cap.cost_per_query >= 0
            assert cap.latency_ms > 0
            assert cap.context_window > 0
            assert len(cap.specializations) > 0
            assert len(cap.strengths) > 0
            assert "/" in key  # Format: provider/model

    def test_get_model_capability(self):
        """Test getting model capability by provider and model."""
        # Valid model
        cap = get_model_capability("openai", "gpt-5.4")
        assert cap is not None
        assert cap.provider == "openai"
        assert cap.model == "gpt-5.4"

        # Invalid model
        cap = get_model_capability("invalid", "model")
        assert cap is None

    def test_get_models_by_specialization(self):
        """Test filtering models by specialization."""
        # Get fast models
        fast_models = get_models_by_specialization("speed")
        assert len(fast_models) > 0
        assert all("speed" in m.specializations for m in fast_models)

        # Results should be sorted by cost
        costs = [m.cost_per_query for m in fast_models]
        assert costs == sorted(costs)

        # Get reasoning models
        reasoning_models = get_models_by_specialization("reasoning")
        assert len(reasoning_models) > 0
        assert all("reasoning" in m.specializations for m in reasoning_models)

    def test_get_cheapest_model(self):
        """Test getting the cheapest model."""
        cheapest = get_cheapest_model()
        assert cheapest is not None

        # Should be cheaper than all other models
        for cap in MODEL_CAPABILITIES.values():
            if is_auto_selectable(cap.provider, cap.model):
                assert cheapest.cost_per_query <= cap.cost_per_query

    def test_get_fastest_model(self):
        """Test getting the fastest model."""
        fastest = get_fastest_model()
        assert fastest is not None

        # Should be faster than all other models
        for cap in MODEL_CAPABILITIES.values():
            if is_auto_selectable(cap.provider, cap.model):
                assert fastest.latency_ms <= cap.latency_ms

    def test_get_largest_context_model(self):
        """Test getting model with largest context window."""
        largest = get_largest_context_model()
        assert largest is not None

        # Should have largest context window
        for cap in MODEL_CAPABILITIES.values():
            if is_auto_selectable(cap.provider, cap.model):
                assert largest.context_window >= cap.context_window

        # Retired 2M Grok entries remain inventory, not selectable capacity.
        assert not largest.deprecated
        assert largest.context_window >= 1_000_000

    def test_openai_models(self):
        """Test OpenAI model capabilities."""
        expected_56 = {
            "gpt-5.6-sol": (4.00, 0.40, 20.00),
            "gpt-5.6-terra": (2.00, 0.20, 12.00),
            "gpt-5.6-luna": (0.20, 0.02, 1.20),
        }
        for model, (input_rate, cached_rate, output_rate) in expected_56.items():
            capability = get_model_capability("openai", model)
            assert capability is not None
            assert capability.context_window == 1_050_000
            assert capability.max_output_tokens == 128_000
            assert capability.input_cost_per_1m == pytest.approx(input_rate)
            assert capability.cached_input_cost_per_1m == pytest.approx(cached_rate)
            assert capability.output_cost_per_1m == pytest.approx(output_rate)

        gpt54 = get_model_capability("openai", "gpt-5.4")
        assert gpt54 is not None
        assert "reasoning" in gpt54.specializations
        assert gpt54.context_window >= 1_000_000

        gpt54_pro = get_model_capability("openai", "gpt-5.4-pro")
        assert gpt54_pro is not None
        assert "reasoning" in gpt54_pro.specializations
        assert gpt54_pro.context_window >= 1_000_000

        deep_research = get_model_capability("openai", "o4-mini-deep-research")
        assert deep_research is not None
        assert "research" in deep_research.specializations
        assert deep_research.cost_per_query > gpt54.cost_per_query  # More expensive

    def test_xai_models(self):
        """Test xAI (Grok) model capabilities."""
        grok_46 = get_model_capability("xai", "grok-4-6")
        assert grok_46 is not None
        assert grok_46.context_window == 500_000
        assert (grok_46.input_cost_per_1m, grok_46.cached_input_cost_per_1m, grok_46.output_cost_per_1m) == (
            2.00,
            0.50,
            6.00,
        )

        grok_build = get_model_capability("xai", "grok-build-0-1")
        assert grok_build is not None
        assert grok_build.deprecated and not grok_build.successor
        assert grok_build.context_window == 256_000
        assert (grok_build.input_cost_per_1m, grok_build.cached_input_cost_per_1m, grok_build.output_cost_per_1m) == (
            1.00,
            0.20,
            2.00,
        )

        grok = get_model_capability("xai", "grok-4-1-fast-non-reasoning")
        assert grok is not None
        assert "speed" in grok.specializations
        assert grok.cost_per_query < 0.05  # Should be very cheap
        assert grok.latency_ms < 2000  # Should be fast

        grok_41_nr = get_model_capability("xai", "grok-4-1-fast-non-reasoning")
        assert grok_41_nr is not None
        assert "speed" in grok_41_nr.specializations

    def test_gemini_models(self):
        """Test Gemini model capabilities."""
        gemini_flash = get_model_capability("gemini", "gemini-3.8-flash")
        assert gemini_flash is not None
        assert gemini_flash.deprecated is False
        assert gemini_flash.context_window == 1_048_576
        assert gemini_flash.input_cost_per_1m == pytest.approx(1.50)
        assert gemini_flash.output_cost_per_1m == pytest.approx(7.50)
        assert gemini_flash.cached_input_cost_per_1m == pytest.approx(0.15)
        assert gemini_flash.max_output_tokens == 65_536

        argon = get_model_capability("gemini", "gemini-4-argon")
        assert argon is not None
        assert argon.deprecated is True
        assert argon.successor == "gemini/gemini-4-carbon"
        assert argon.input_cost_per_1m == pytest.approx(4.00)
        assert argon.output_cost_per_1m == pytest.approx(20.00)
        assert argon.cached_input_cost_per_1m == pytest.approx(0.20)

        neon = get_model_capability("gemini", "gemini-4-neon")
        assert neon is not None
        assert neon.deprecated is False
        assert neon.input_cost_per_1m == pytest.approx(3.00)
        assert neon.output_cost_per_1m == pytest.approx(15.00)
        assert neon.cached_input_cost_per_1m == pytest.approx(0.15)

        hydrogen = get_model_capability("gemini", "gemini-4-hydrogen")
        assert hydrogen is not None
        assert hydrogen.deprecated is False
        assert hydrogen.input_cost_per_1m == pytest.approx(1.50)
        assert hydrogen.output_cost_per_1m == pytest.approx(7.50)
        assert hydrogen.cached_input_cost_per_1m == pytest.approx(0.075)

        gemini_35_flash_lite = get_model_capability("gemini", "gemini-3.5-flash-lite")
        assert gemini_35_flash_lite is not None
        assert gemini_35_flash_lite.context_window == 1_048_576
        assert gemini_35_flash_lite.input_cost_per_1m == pytest.approx(0.30)
        assert gemini_35_flash_lite.output_cost_per_1m == pytest.approx(2.50)
        assert gemini_35_flash_lite.cached_input_cost_per_1m == pytest.approx(0.03)
        assert gemini_35_flash_lite.max_output_tokens == 65_536

        gemini_pro = get_model_capability("gemini", "gemini-3.1-pro-preview")
        assert gemini_pro is not None
        assert gemini_pro.deprecated is True
        assert "large_context" in gemini_pro.specializations
        assert gemini_pro.context_window >= 1_000_000

        older_flash = get_model_capability("gemini", "gemini-2.5-flash")
        assert older_flash is not None
        assert older_flash.deprecated is True
        assert older_flash.access_state == "legacy_access_only"
        assert older_flash.selection_blocked is True
        assert "speed" in older_flash.specializations
        assert older_flash.cost_per_query < 0.01  # Historical estimate stays cheap

    def test_limited_access_flash_cyber_is_not_public_capacity(self):
        """CodeMender-only Flash Cyber must not appear as a Gemini API model."""
        assert get_model_capability("gemini", "gemini-3.5-flash-cyber") is None

    def test_openrouter_catalog_is_preview_only_and_not_routable(self):
        capability = get_model_capability("openrouter", "qwen/qwen3.8-flash")

        assert capability is not None
        assert capability.preview_only is True
        assert capability.cache_write_cost_per_1m == pytest.approx(0.20)
        assert capability.input_cost_per_1m == pytest.approx(0.15)
        assert capability.output_cost_per_1m == pytest.approx(0.47)
        assert all(model.provider != "openrouter" for model in get_models_by_specialization("reasoning"))
        assert get_cheapest_model().provider != "openrouter"
        assert get_fastest_model().provider != "openrouter"
        assert get_largest_context_model().provider != "openrouter"

    def test_shutdown_gemini_preview_models_are_deprecated(self):
        """Current Google model docs list these preview IDs as shut down."""
        flash_lite_preview = get_model_capability("gemini", "gemini-3.1-flash-lite-preview")
        assert flash_lite_preview is not None
        assert flash_lite_preview.deprecated is True
        assert flash_lite_preview.successor == "gemini/gemini-3.5-flash-lite"

        pro_preview = get_model_capability("gemini", "gemini-3-pro-preview")
        assert pro_preview is not None
        assert pro_preview.deprecated is True
        assert pro_preview.successor == "gemini/gemini-4-carbon"

    def test_cost_ordering(self):
        """Test that model costs make sense relative to capabilities."""
        cheapest = get_cheapest_model()
        deep_research = get_model_capability("openai", "o4-mini-deep-research")

        # Deep research should be much more expensive
        assert deep_research.cost_per_query > cheapest.cost_per_query * 10

    def test_specialization_coverage(self):
        """Test that all key specializations are covered."""
        required_specializations = [
            "speed",
            "reasoning",
            "research",
            "large_context",
        ]

        for spec in required_specializations:
            models = get_models_by_specialization(spec)
            assert len(models) > 0, f"No models found for specialization: {spec}"

    def test_weaknesses_documented(self):
        """Test that models have documented weaknesses."""
        for cap in MODEL_CAPABILITIES.values():
            assert len(cap.weaknesses) > 0, f"Model {cap.provider}/{cap.model} has no documented weaknesses"

    def test_cost_latency_tradeoff(self):
        """Test that there's a reasonable cost/latency tradeoff."""
        cheapest = get_cheapest_model()
        fastest = get_fastest_model()

        # Cheapest and fastest might be the same model (grok-4-1-fast-non-reasoning)
        # But deep research should be expensive and slow
        deep_research = get_model_capability("openai", "o4-mini-deep-research")

        assert deep_research.cost_per_query > cheapest.cost_per_query
        assert deep_research.latency_ms > fastest.latency_ms


class TestRetiredModelsNeverAutoSelected:
    """Issue #292: registry selectors returned openai/gpt-4.1-nano after its shutdown."""

    RETIRED_OPENAI = {
        "gpt-4.1-nano": "openai/gpt-6-luna",
        "o4-mini": "openai/gpt-6.1-terra",
        "o3": "openai/gpt-6.2-sol",
        "gpt-5": "openai/gpt-6.2-sol",
        "gpt-5-mini": "openai/gpt-6.1-terra",
        "gpt-5-nano": "openai/gpt-6-luna",
        "gpt-4o-mini": "openai/gpt-6-luna",
        "gpt-4.1": "openai/gpt-6.1-terra",
        "gpt-4.1-mini": "openai/gpt-6-luna",
        "o3-deep-research": "openai/gpt-6.2-sol",
        "o4-mini-deep-research": "openai/gpt-6.2-sol",
    }

    def test_retired_openai_rows_are_deprecated_with_validated_successor(self):
        for model, successor in self.RETIRED_OPENAI.items():
            cap = MODEL_CAPABILITIES[f"openai/{model}"]
            assert cap.deprecated and cap.selection_blocked, model
            assert cap.successor == successor, model
            target = MODEL_CAPABILITIES[successor]
            assert not target.deprecated and not target.preview_only, successor
            assert any(("2026-" in w or "2027-" in w) for w in cap.weaknesses), model

    def test_gpt4_family_rows_name_selectable_gpt6_successors(self):
        expectations = {
            "gpt-4o-mini": "GPT-6 Luna is selectable",
            "gpt-4.1": "GPT-6.1 Terra is selectable",
            "gpt-4.1-mini": "GPT-6 Luna is selectable",
        }
        for model, phrase in expectations.items():
            text = " ".join(MODEL_CAPABILITIES[f"openai/{model}"].weaknesses)
            assert phrase in text and "preview-only" not in text, model
        assert MODEL_CAPABILITIES["openai/gpt-6-luna"].preview_only is False

    def test_selectors_never_return_retired_or_retiring_ids(self):
        from deepr.routing.deprecation import check_deprecation

        chosen = [get_cheapest_model(), get_fastest_model(), get_largest_context_model()]
        for specialization in ("reasoning", "curriculum", "speed", "cost", "research", "general"):
            chosen.extend(get_models_by_specialization(specialization))
        for cap in chosen:
            assert is_auto_selectable(cap.provider, cap.model), cap.model
            if not cap.provider.startswith("azure"):
                assert check_deprecation(cap.model, cap.provider) is None, cap.model
            assert not cap.selection_blocked and not cap.preview_only, cap.model
        assert get_cheapest_model().model != "gpt-4.1-nano"

    def test_openai_curriculum_selection_is_current(self):
        openai = [cap for cap in get_models_by_specialization("reasoning") if cap.provider == "openai"]
        assert openai
        assert "gpt-5-mini" not in {cap.model for cap in openai}

    def test_azure_rows_state_azure_schedule(self):
        expected = {
            "gpt-5": "2027-02-09",
            "gpt-5-mini": "2027-02-09",
            "gpt-4.1": "2027-04-14",
            "gpt-4.1-mini": "2027-04-14",
            "gpt-4o": "2027-04-14",
            "gpt-4o-mini": "2027-04-14",
        }
        for model, date in expected.items():
            cap = MODEL_CAPABILITIES[f"azure-foundry/{model}"]
            assert not cap.deprecated, model
            assert any(date in w for w in cap.weaknesses), model
        dr = MODEL_CAPABILITIES["azure-foundry/o3-deep-research"]
        assert dr.deprecated
        assert any("2026-11-19" in w for w in dr.weaknesses)

    def test_retired_ids_still_price_for_historical_settlement(self):
        from deepr.providers.registry import get_token_pricing

        for model in self.RETIRED_OPENAI:
            cap = MODEL_CAPABILITIES[f"openai/{model}"]
            assert get_token_pricing(model) == {
                "input": cap.input_cost_per_1m,
                "output": cap.output_cost_per_1m,
            }, model
            assert get_cost_estimate(model) == cap.cost_per_query, model

    def test_azure_rows_follow_azure_dates_not_openai_dates(self):
        """Review of #292: OpenAI's 2027-01-14 date must not block azure-foundry/gpt-4.1."""
        from datetime import date

        from deepr.routing.deprecation import check_deprecation

        assert is_auto_selectable("azure-foundry", "gpt-4.1", today=date(2027, 4, 13))
        assert is_auto_selectable("azure-foundry", "gpt-4.1-mini", today=date(2027, 4, 13))
        assert not is_auto_selectable("azure-foundry", "gpt-4.1", today=date(2027, 4, 14))
        assert is_auto_selectable("azure-foundry", "gpt-5", today=date(2027, 2, 8))
        assert not is_auto_selectable("azure-foundry", "gpt-5", today=date(2027, 2, 9))
        # The same id on the direct OpenAI API is retiring and never auto-selected.
        assert not is_auto_selectable("openai", "gpt-4.1", today=date(2026, 10, 27))
        assert check_deprecation("o3-deep-research", "azure-foundry").sunset_date == "2026-11-19"
        assert check_deprecation("o3-deep-research").sunset_date == "2026-07-23"
        assert check_deprecation("gpt-4o-2024-05-13", "azure").sunset_date == "2026-12-09"
        assert check_deprecation("gpt-4o-2024-08-06", "azure").sunset_date == "2027-04-14"
        # Deprecated Azure rows stay blocked by their own registry flag.
        assert not is_auto_selectable("azure-foundry", "o3-deep-research", today=date(2026, 10, 27))

    def test_unregistered_ids_follow_retirement_records(self):
        assert is_auto_selectable("openai", "gpt-5.6-luna")
        assert not is_auto_selectable("openai", "gpt-4.1-nano")
        assert not is_auto_selectable("openai", "gpt-4o-2024-08-06")
        assert is_auto_selectable("openai", "some-unregistered-model")


class TestCostEstimateMatching:
    """Regression tests: get_cost_estimate must resolve the most specific model.

    A prior first-substring-match fallback resolved snapshot/variant strings to
    the shorter, wrong family member - over-charging (mini -> full price) and,
    worse, under-charging (gpt-5.4-pro-<date> -> cheaper gpt-5.4), which lets
    budget pre-flight approve an expensive job against an underestimate.
    """

    def test_exact_keys(self):
        assert get_cost_estimate("gpt-5.4") == 0.30
        assert get_cost_estimate("gpt-5.4-mini") == 0.05
        assert get_cost_estimate("gpt-5.4-nano") == 0.01

    def test_snapshot_resolves_to_specific_model_not_prefix(self):
        # mini/nano snapshots must NOT resolve to the more expensive gpt-5.4
        assert get_cost_estimate("gpt-5.4-mini-2026-03-17") == 0.05
        assert get_cost_estimate("gpt-5.4-nano-2026-03-17") == 0.01

    def test_pro_snapshot_does_not_underestimate(self):
        # The dangerous direction: must resolve to the pro price, not gpt-5.4
        assert get_cost_estimate("gpt-5.4-pro-2026-03-05") == 0.90
        assert get_cost_estimate("gpt-5.5-pro-2026-04-23") == 1.50

    def test_dotted_and_hyphenated_grok_equivalent(self):
        # Normalization: dotted API form and hyphenated registry form match
        assert get_cost_estimate("grok-4.3") == get_cost_estimate("grok-4-3")
        assert get_cost_estimate("grok-4.6") == get_cost_estimate("grok-4-6")
        assert get_cost_estimate("grok-build-0.1") == get_cost_estimate("grok-build-0-1")

    def test_current_provider_aliases_resolve_to_canonical_pricing(self):
        from deepr.providers.registry import get_token_pricing

        assert get_token_pricing("gpt-5.6") == get_token_pricing("gpt-5.6-sol")
        assert get_token_pricing("grok-code-fast-1") == get_token_pricing("grok-build-0.1")

    def test_tiered_pricing_preserved(self):
        base = get_cost_estimate("gemini-3.1-pro-preview")
        tiered = get_cost_estimate("gemini-3.1-pro-preview", input_tokens=300_000)
        assert tiered == round(base * 2.0, 4)

    def test_unknown_model_returns_default(self):
        assert get_cost_estimate("totally-made-up-model-xyz") == 0.20


class TestTokenPricingTiers:
    """Settlement-side pricing must match what the provider actually bills.

    Tiered pricing (Gemini 3.x Pro above 200K input tokens: 2x input,
    1.5x output) previously applied only to pre-flight estimates; actual
    cost settlement silently used base rates, under-recording large jobs.
    """

    def test_base_rates_below_threshold(self):
        from deepr.providers.registry import get_token_pricing

        prices = get_token_pricing("gemini-3.1-pro-preview", input_tokens=100_000)
        assert prices == get_token_pricing("gemini-3.1-pro-preview")

    @pytest.mark.parametrize("model", ["gpt-5.6", "gpt-5.6-sol", "gpt-5.6-terra", "gpt-5.6-luna"])
    def test_gpt_56_long_context_tier_is_exclusive_above_272k(self, model):
        from deepr.providers.registry import get_token_pricing

        base = get_token_pricing(model)
        cached_rate = get_cached_input_pricing(model)
        assert cached_rate is not None
        assert get_token_pricing(model, input_tokens=272_000) == base
        assert get_cached_input_pricing(model, input_tokens=272_000) == cached_rate
        assert get_token_pricing(model, input_tokens=272_001) == {
            "input": round(base["input"] * 2.0, 6),
            "output": round(base["output"] * 1.5, 6),
        }
        assert get_cached_input_pricing(model, input_tokens=272_001) == pytest.approx(cached_rate * 2.0)

    def test_tier_rates_above_threshold(self):
        from deepr.providers.registry import get_token_pricing

        base = get_token_pricing("gemini-3.1-pro-preview")
        tiered = get_token_pricing("gemini-3.1-pro-preview", input_tokens=300_000)
        assert tiered["input"] == round(base["input"] * 2.0, 6)
        assert tiered["output"] == round(base["output"] * 1.5, 6)

    @pytest.mark.parametrize(
        "model",
        ["gemini-2.5-pro", "gemini-3.1-pro-preview", "gemini-3-pro-preview"],
    )
    def test_gemini_long_context_tier_is_exclusive_at_200k(self, model):
        from deepr.providers.registry import get_token_pricing

        base = get_token_pricing(model)
        assert get_token_pricing(model, input_tokens=200_000) == base
        assert get_cost_estimate(model, input_tokens=200_000) == get_cost_estimate(model)
        assert get_cached_input_pricing(model, input_tokens=200_000) == get_cached_input_pricing(model)
        assert get_token_pricing(model, input_tokens=200_001) == {
            "input": round(base["input"] * 2.0, 6),
            "output": round(base["output"] * 1.5, 6),
        }
        assert get_cost_estimate(model, input_tokens=200_001) == pytest.approx(get_cost_estimate(model) * 2.0)
        cached_rate = get_cached_input_pricing(model)
        if cached_rate is not None:
            assert get_cached_input_pricing(model, input_tokens=200_001) == pytest.approx(cached_rate * 2.0)

    @pytest.mark.parametrize(
        "model",
        [
            "grok-4.6",
            "grok-4.5",
            "grok-4.3",
            "grok-build-0.1",
            "grok-code-fast-1",
            "grok-4.20-0309-reasoning",
            "grok-4.20-0309-non-reasoning",
            "grok-4.20-multi-agent-0309",
            "grok-4-20-reasoning",
            "grok-4-20-non-reasoning",
            "grok-4-20-multi-agent",
        ],
    )
    def test_current_grok_long_context_tiers_are_inclusive_at_200k(self, model):
        from deepr.providers.base import UsageStats
        from deepr.providers.registry import get_token_pricing

        base = get_token_pricing(model)
        cached_rate = get_cached_input_pricing(model)
        assert cached_rate is not None
        base_estimate = get_cost_estimate(model)

        for input_tokens, multiplier in ((199_999, 1.0), (200_000, 2.0), (200_001, 2.0)):
            assert get_token_pricing(model, input_tokens=input_tokens) == {
                "input": round(base["input"] * multiplier, 6),
                "output": round(base["output"] * multiplier, 6),
            }
            assert get_cached_input_pricing(model, input_tokens=input_tokens) == pytest.approx(cached_rate * multiplier)
            assert get_cost_estimate(model, input_tokens=input_tokens) == pytest.approx(base_estimate * multiplier)

            cached_tokens = input_tokens // 2
            settlement = UsageStats.calculate_cost_with_cached_input(
                input_tokens,
                10_000,
                model,
                cached_input_tokens=cached_tokens,
            )
            expected = (
                (input_tokens - cached_tokens) * base["input"] * multiplier
                + cached_tokens * cached_rate * multiplier
                + 10_000 * base["output"] * multiplier
            ) / 1_000_000
            assert settlement == pytest.approx(expected)

    @pytest.mark.parametrize(
        "model",
        ["grok-4-20-reasoning", "grok-4-20-non-reasoning", "grok-4-20-multi-agent"],
    )
    def test_grok_4_20_registry_context_is_one_million(self, model):
        capability = get_model_capability("xai", model)
        assert capability is not None
        assert capability.context_window == 1_000_000

    def test_cached_input_pricing_uses_model_registry(self):
        assert get_cached_input_pricing("gpt-5") == pytest.approx(0.125)
        assert get_cached_input_pricing("grok-4.6") == pytest.approx(0.50)
        assert get_cached_input_pricing("grok-4.5") == pytest.approx(0.30)
        assert get_cached_input_pricing("grok-build-0.1") == pytest.approx(0.20)
        assert get_cached_input_pricing("grok-4.20-0309-reasoning") == pytest.approx(0.20)

    def test_settlement_uses_tier_rates(self):
        from deepr.providers.base import UsageStats

        small = UsageStats.calculate_cost(100_000, 10_000, "gemini-3.1-pro-preview")
        large = UsageStats.calculate_cost(300_000, 10_000, "gemini-3.1-pro-preview")
        # Large job must cost more than 3x the small one (3x tokens AND 2x rate)
        assert large > small * 3

    def test_settlement_uses_cached_input_rates(self):
        from deepr.providers.base import UsageStats

        cost = UsageStats.calculate_cost_with_cached_input(
            1000,
            500,
            "gpt-5",
            cached_input_tokens=400,
        )
        assert cost == pytest.approx(0.0058)

    def test_embedding_pricing_and_micro_cost_stay_exact(self):
        from deepr.providers.base import UsageStats
        from deepr.providers.registry import get_token_pricing

        assert get_token_pricing("text-embedding-3-small") == {"input": 0.02, "output": 0.0}
        assert UsageStats.calculate_cost(10, 0, "text-embedding-3-small") == pytest.approx(0.0000002)

    def test_non_tiered_model_unaffected(self):
        from deepr.providers.registry import get_token_pricing

        assert get_token_pricing("claude-opus-4-8", input_tokens=500_000) == get_token_pricing("claude-opus-4-8")

    def test_unknown_model_fails_closed(self):
        from deepr.providers.registry import get_token_pricing

        with pytest.raises(ValueError, match="No registry pricing"):
            get_token_pricing("totally-made-up-model-xyz")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
