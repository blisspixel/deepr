"""Tests for Grok provider implementation."""

import os
from unittest.mock import AsyncMock, MagicMock, patch

import openai
import pytest

from deepr.providers.base import ResearchRequest, ToolConfig
from deepr.providers.dispatch_authority import PaidDispatchAuthorityError
from deepr.providers.grok_provider import GrokProvider
from tests.unit.test_providers._provider_authority import submit_adapter


class TestGrokProvider:
    """Test Grok provider initialization and configuration."""

    @pytest.fixture
    def provider(self):
        """Create provider instance for testing."""
        return GrokProvider(api_key="test-xai-key")

    def test_provider_initialization(self, provider):
        """Test provider initializes correctly."""
        assert provider.client is not None

    def test_provider_initialization_no_api_key(self):
        """Test provider fails without API key."""
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(ValueError, match="xAI API key is required"):
                GrokProvider(api_key=None)

    @pytest.mark.parametrize(
        "model",
        [
            "grok-build-0.1",
            "grok-build-0-1",
            "grok-build",
            "grok-code-fast",
            "grok-code-fast-1",
            "grok-code-fast-1-0825",
        ],
    )
    def test_retired_coding_models_refused_before_job_creation(self, provider, model):
        from deepr.providers.base import ProviderError
        from deepr.providers.registry import is_auto_selectable
        from deepr.routing.deprecation import migrate_model

        with pytest.raises(ProviderError, match="2026-11-19"):
            provider.get_model_name(model)
        assert provider.jobs == {}
        assert not is_auto_selectable("xai", model)
        assert migrate_model(model)[0] == model

    def test_model_name_mapping(self, provider):
        """Test model name mapping for Grok 4.20 and 4.1 Fast."""
        # Grok 4.20 flagship models
        assert provider.get_model_name("grok-4.20-0309-reasoning") == "grok-4.20-0309-reasoning"
        assert provider.get_model_name("grok-4.20-0309-non-reasoning") == "grok-4.20-0309-non-reasoning"
        assert provider.get_model_name("grok-4.20-multi-agent-0309") == "grok-4.20-multi-agent-0309"
        assert provider.get_model_name("grok-4.20") == "grok-4.20-0309-non-reasoning"

        # Grok 4.1 Fast budget tier
        assert provider.get_model_name("grok-4-1-fast-non-reasoning") == "grok-4-1-fast-non-reasoning"
        assert provider.get_model_name("grok-4-1-fast-reasoning") == "grok-4-1-fast-reasoning"

        assert provider.get_model_name("grok-4-6") == "grok-4.6"

        # Grok 4 full reasoning model
        assert provider.get_model_name("grok-4") == "grok-4"

        # Aliases map to the canonical dotted flagship id so cost lookups
        # match the pricing table. Flagship is grok-4.7.
        assert provider.get_model_name("grok-4.7") == "grok-4.7"
        assert provider.get_model_name("grok-4-7") == "grok-4.7"
        assert provider.get_model_name("grok") == "grok-4.7"
        assert provider.get_model_name("grok-fast") == "grok-4.20-0309-non-reasoning"
        assert provider.get_model_name("grok-flagship") == "grok-4.7"
        assert provider.get_model_name("grok-reasoning") == "grok-4.7"
        assert provider.get_model_name("grok-multi-agent") == "grok-4.20-multi-agent-0309"

        # Legacy models
        assert provider.get_model_name("grok-3") == "grok-3"
        assert provider.get_model_name("grok-3-mini") == "grok-3-mini"
        assert provider.get_model_name("grok-mini") == "grok-3-mini"

    def test_pricing_configuration(self, provider):
        """Test pricing is configured for Grok models."""
        assert hasattr(provider, "pricing")

        # Grok 4.20 flagship pricing
        assert "grok-4.20-0309-reasoning" in provider.pricing
        assert "grok-4.20-0309-non-reasoning" in provider.pricing
        assert "grok-4.20-multi-agent-0309" in provider.pricing
        assert provider.pricing["grok-4.20-0309-reasoning"]["input"] == 1.25
        assert provider.pricing["grok-4.20-0309-reasoning"]["output"] == 2.50

        assert provider.pricing["grok-4.6"] == {"input": 2.00, "output": 6.00, "cached_input": 0.50}
        assert provider.pricing["grok-4.5"] == {"input": 2.00, "output": 6.00, "cached_input": 0.30}
        assert provider.pricing["grok-build-0.1"] == {"input": 1.00, "output": 2.00, "cached_input": 0.20}
        assert provider.pricing["grok-4.20-0309-reasoning"]["cached_input"] == 0.20

        # Grok 4.1 Fast budget pricing
        assert "grok-4-1-fast-reasoning" in provider.pricing
        assert "grok-4-1-fast-non-reasoning" in provider.pricing
        assert provider.pricing["grok-4-1-fast-reasoning"]["input"] == 0.20
        assert provider.pricing["grok-4-1-fast-reasoning"]["output"] == 0.50

        # Grok 4.20 flagship pricing
        assert "grok-4.20-0309-reasoning" in provider.pricing
        assert provider.pricing["grok-4.20-0309-reasoning"]["input"] == 1.25
        assert provider.pricing["grok-4.20-0309-reasoning"]["output"] == 2.50

        # Grok 3 pricing
        assert "grok-3" in provider.pricing
        assert "grok-3-mini" in provider.pricing

    def test_calculate_cost_grok_4_1_fast(self, provider):
        """Test cost calculation for Grok 4.1 Fast (budget model)."""
        # 1M input tokens + 1M output tokens = $0.20 + $0.50 = $0.70
        cost = provider._calculate_cost(
            prompt_tokens=1_000_000, completion_tokens=1_000_000, model="grok-4-1-fast-reasoning"
        )
        assert cost == 0.70

        # Test non-reasoning mode (same pricing)
        cost_non_reasoning = provider._calculate_cost(
            prompt_tokens=1_000_000, completion_tokens=1_000_000, model="grok-4-1-fast-non-reasoning"
        )
        assert cost_non_reasoning == 0.70

    def test_calculate_cost_with_reasoning_tokens(self, provider):
        """Test cost calculation includes reasoning tokens as output."""
        # Reasoning tokens are billed as output tokens
        cost = provider._calculate_cost(
            prompt_tokens=1_000_000,
            completion_tokens=500_000,
            model="grok-4-1-fast-reasoning",
            reasoning_tokens=500_000,  # Additional reasoning tokens
        )
        # Total output = 500k + 500k = 1M at $0.50 = $0.50
        # Input = 1M at $0.20 = $0.20
        # Total = $0.70
        assert cost == 0.70

    def test_calculate_cost_grok_4_20(self, provider):
        """Test cost calculation for Grok 4.20 (flagship model)."""
        # At 1M prompt tokens the inclusive long-context rates are $2.50/$5.00.
        cost = provider._calculate_cost(
            prompt_tokens=1_000_000, completion_tokens=1_000_000, model="grok-4.20-0309-reasoning"
        )
        assert cost == 7.50

    def test_calculate_cost_with_cached_prompt_tokens(self, provider):
        """Cached prompt tokens should use xAI cached-input rates."""
        cost = provider._calculate_cost(
            prompt_tokens=1_000_000,
            completion_tokens=1_000_000,
            model="grok-4.20-0309-reasoning",
            cached_input_tokens=500_000,
        )
        assert cost == pytest.approx(6.45)

    @pytest.mark.parametrize(
        "model",
        [
            "grok-4.6",
            "grok-4.5",
            "grok-4.3",
            "grok-build-0.1",
            "grok-4.20-0309-reasoning",
            "grok-4.20-0309-non-reasoning",
            "grok-4.20-multi-agent-0309",
        ],
    )
    def test_current_grok_settlement_uses_inclusive_long_context_boundary(self, provider, model):
        rates = provider.pricing[model]
        base_input = rates["input"]
        base_output = rates["output"]

        for prompt_tokens, multiplier in ((199_999, 1.0), (200_000, 2.0), (200_001, 2.0)):
            expected = (prompt_tokens * base_input * multiplier + 10_000 * base_output * multiplier) / 1_000_000
            assert provider._calculate_cost(prompt_tokens, 10_000, model) == pytest.approx(expected)

    def test_cost_scales_linearly(self, provider):
        """Test that cost scales linearly with token count."""
        model = "grok-4-1-fast-reasoning"

        cost_1k = provider._calculate_cost(1000, 1000, model)
        cost_2k = provider._calculate_cost(2000, 2000, model)
        cost_10k = provider._calculate_cost(10000, 10000, model)

        # Should scale linearly
        assert abs(cost_2k - (cost_1k * 2)) < 0.000001
        assert abs(cost_10k - (cost_1k * 10)) < 0.000001

    @pytest.mark.asyncio
    async def test_submit_research_basic(self, provider):
        """Test basic research submission (mocked)."""
        # Mock the OpenAI client response
        mock_choice = MagicMock()
        mock_choice.message.content = "Test response content"

        mock_usage = MagicMock()
        mock_usage.prompt_tokens = 100
        mock_usage.completion_tokens = 50
        mock_usage.total_tokens = 150
        mock_usage.completion_tokens_details = None

        mock_response = MagicMock()
        mock_response.choices = [mock_choice]
        mock_response.usage = mock_usage

        with patch.object(provider.client.chat.completions, "create", new_callable=AsyncMock) as mock_create:
            mock_create.return_value = mock_response

            request = ResearchRequest(
                prompt="What is Python?",
                model="grok-4-1-fast-non-reasoning",
                system_message="You are a helpful assistant.",
                tools=[],
            )

            job_id = await submit_adapter(provider, request)
            assert job_id is not None
            assert job_id.startswith("grok-")

            # Verify job was executed
            status = await provider.get_status(job_id)
            assert status.status == "completed"
            assert status.output is not None

    @pytest.mark.asyncio
    async def test_status_reports_long_context_cost_and_model(self, provider):
        mock_choice = MagicMock()
        mock_choice.message.content = "Test response content"

        mock_usage = MagicMock()
        mock_usage.prompt_tokens = 200_000
        mock_usage.completion_tokens = 10_000
        mock_usage.total_tokens = 210_000
        mock_usage.prompt_tokens_details = None
        mock_usage.completion_tokens_details = None

        mock_response = MagicMock()
        mock_response.model = "grok-4.20-0309-reasoning"
        mock_response.choices = [mock_choice]
        mock_response.usage = mock_usage

        with patch.object(provider.client.chat.completions, "create", new_callable=AsyncMock) as mock_create:
            mock_create.return_value = mock_response
            request = ResearchRequest(
                prompt="Research",
                model="grok-4.20-0309-reasoning",
                system_message="Test",
                max_input_tokens=200_000,
                max_output_tokens=10_000,
                max_provider_requests=1,
            )
            job_id = await submit_adapter(provider, request)

        status = await provider.get_status(job_id)
        assert status.model == "grok-4.20-0309-reasoning"
        assert status.usage is not None
        assert status.usage.cost == pytest.approx(0.55)


class TestGrokToolConfiguration:
    """Test Grok-specific tool configuration."""

    @pytest.fixture
    def provider(self):
        """Create provider instance for testing."""
        return GrokProvider(api_key="test-key")

    def test_web_search_tool_format(self, provider):
        """Test web search tool configuration."""
        tools = [ToolConfig(type="web_search")]
        assert tools[0].type == "web_search"

    def test_x_search_tool_format(self, provider):
        """Test X search tool format (Grok's unique feature)."""
        tools = [ToolConfig(type="x_search")]
        assert tools[0].type == "x_search"

    def test_code_interpreter_tool(self, provider):
        """Test code interpreter tool configuration."""
        tools = [ToolConfig(type="code_interpreter")]
        assert tools[0].type == "code_interpreter"

    @pytest.mark.asyncio
    async def test_code_interpreter_is_blocked_before_grok_api(self, provider):
        """Unbounded Code Interpreter pricing must stop before provider IO."""
        mock_choice = MagicMock()
        mock_choice.message.content = "Test response"

        mock_usage = MagicMock()
        mock_usage.prompt_tokens = 100
        mock_usage.completion_tokens = 50
        mock_usage.total_tokens = 150
        mock_usage.completion_tokens_details = None

        mock_response = MagicMock()
        mock_response.choices = [mock_choice]
        mock_response.usage = mock_usage

        with patch.object(provider.client.chat.completions, "create", new_callable=AsyncMock) as mock_create:
            mock_create.return_value = mock_response

            request = ResearchRequest(
                prompt="Search for Python tutorials",
                model="grok-4-1-fast-non-reasoning",
                system_message="You are a helpful assistant.",
                tools=[
                    ToolConfig(type="web_search"),
                    ToolConfig(type="code_interpreter"),
                ],
            )

            with pytest.raises(PaidDispatchAuthorityError, match="code_interpreter"):
                await submit_adapter(provider, request)

            mock_create.assert_not_awaited()


class TestGrokCapabilities:
    """Document Grok 4 Fast capabilities and use cases."""

    @pytest.fixture
    def provider(self):
        """Create provider instance for testing."""
        return GrokProvider(api_key="test-key")

    def test_grok_4_20_features(self, provider):
        """Document Grok 4.20 flagship key features.

        Grok 4.20:
        - Flagship: $1.25 input / $2.50 output per 1M tokens
        - Lowest hallucination rate, strict prompt adherence
        - 1M token context window
        - Multi-agent variant for deep research

        Grok 4.1 Fast (budget tier):
        - Cost-effective: $0.20 input / $0.50 output per 1M tokens
        - 2M token context window
        - Unified reasoning/non-reasoning in single model
        """
        # Verify flagship pricing
        assert provider.pricing["grok-4.20-0309-reasoning"]["input"] == 1.25
        assert provider.pricing["grok-4.20-0309-reasoning"]["output"] == 2.50

        # Verify budget tier pricing
        assert provider.pricing["grok-4-1-fast-reasoning"]["input"] == 0.20
        assert provider.pricing["grok-4-1-fast-reasoning"]["output"] == 0.50

        # Verify model mappings (flagship alias tracks the newest model)
        assert provider.get_model_name("grok") == "grok-4.7"
        assert provider.get_model_name("grok-fast") == "grok-4.20-0309-non-reasoning"

    def test_grok_use_cases(self, provider):
        """Document Grok's ideal use cases.

        Grok 4 Fast is BEST for:
        - Expert chat (fast, cheap, good reasoning)
        - Team research (multi-agent synthesis)
        - Planning (good reasoning, fast)
        - Context summarization (large context window)
        - Link filtering for scraping (relevance scoring)
        - Real-time X/Twitter intelligence

        Grok is NOT for:
        - Deep Research (use OpenAI o3/o4-mini - unique async API)
        """
        assert provider.get_model_name("grok-fast") == "grok-4.20-0309-non-reasoning"
        assert provider.get_model_name("grok-multi-agent") == "grok-4.20-multi-agent-0309"
        assert provider.pricing["grok-4-1-fast-reasoning"]["input"] < provider.pricing["grok-4.3"]["input"]

    def test_grok_vs_gpt5_cost_comparison(self, provider):
        """Compare Grok 4.1 Fast vs GPT-5 costs.

        For 1M input + 1M output tokens:
        - GPT-5: $1.25 + $10 = $11.25
        - Grok 4.1 Fast: $0.20 + $0.50 = $0.70
        - Savings: 94%

        For 10M input + 10M output tokens:
        - GPT-5: $12.50 + $100 = $112.50
        - Grok 4.1 Fast: $2 + $5 = $7.00
        - Savings: 94%
        """
        # 1M tokens
        grok_cost = provider._calculate_cost(1_000_000, 1_000_000, "grok-4-1-fast-reasoning")
        flagship_cost = provider._calculate_cost(1_000_000, 1_000_000, "grok-4.20-0309-reasoning")

        assert grok_cost == 0.70
        assert flagship_cost == 7.50
        assert grok_cost < flagship_cost * 0.20

    def test_context_window_size(self, provider):
        """Document Grok 4 Fast context window.

        Grok 4.20: 1,000,000 tokens (1M)
        GPT-5: Varies by model, typically much smaller

        This large context is ideal for:
        - Long expert conversations
        - Document processing
        - Multi-turn research
        """
        assert provider.get_model_name("grok-4.20") == "grok-4.20-0309-non-reasoning"
        assert provider.pricing["grok-4.20-0309-reasoning"]["input"] > 0
        assert provider.pricing["grok-4.20-0309-reasoning"]["output"] > 0


class TestGrokErrorHandling:
    """Test error handling in Grok provider."""

    @pytest.fixture
    def provider(self):
        """Create provider instance for testing."""
        return GrokProvider(api_key="test-key")

    @pytest.mark.asyncio
    async def test_api_error_handling(self, provider):
        """API errors mark the job failed and return the job_id (matching
        Gemini's contract). The previous behaviour re-raised mid-submit
        so the caller never received the job_id while the failure was
        simultaneously stored under that orphaned id."""
        with patch.object(provider.client.chat.completions, "create", new_callable=AsyncMock) as mock_create:
            mock_create.side_effect = openai.OpenAIError("API Error")

            request = ResearchRequest(
                prompt="Test query",
                model="grok-4-1-fast-non-reasoning",
                system_message="You are a helpful assistant.",
            )

            job_id = await submit_adapter(provider, request)
            assert job_id in provider.jobs
            assert provider.jobs[job_id]["status"] == "failed"
            assert "API Error" in provider.jobs[job_id]["error"]

    @pytest.mark.asyncio
    async def test_invalid_job_id(self, provider):
        """Test that invalid job IDs raise appropriate errors."""
        with pytest.raises(Exception):  # Should raise ProviderError
            await provider.get_status("invalid-job-id")

    @pytest.mark.asyncio
    async def test_cancel_job(self, provider):
        """Test job cancellation."""
        # Mock response
        mock_choice = MagicMock()
        mock_choice.message.content = "Test"
        mock_usage = MagicMock()
        mock_usage.prompt_tokens = 10
        mock_usage.completion_tokens = 10
        mock_usage.total_tokens = 20
        mock_usage.completion_tokens_details = None
        mock_response = MagicMock()
        mock_response.choices = [mock_choice]
        mock_response.usage = mock_usage

        with patch.object(provider.client.chat.completions, "create", new_callable=AsyncMock) as mock_create:
            mock_create.return_value = mock_response

            request = ResearchRequest(
                prompt="Test",
                model="grok-4-1-fast-non-reasoning",
                system_message="You are a helpful assistant.",
            )

            job_id = await submit_adapter(provider, request)

            # Since Grok executes immediately, cancellation doesn't really work
            # but the method should still be callable
            result = await provider.cancel_job(job_id)
            assert isinstance(result, bool)


class TestGrokHyphenatedRegistryForms:
    """Regression: registry keys use hyphenated grok-4-20-* but the provider
    mappings/pricing were keyed only by the dotted API form. A routed
    "grok-4-20-reasoning" then went unmapped (wrong API id) and fell to the
    grok-4-1-fast default price ($0.7 vs $7.50 per 1M/1M at long-context rates).
    """

    @pytest.fixture
    def provider(self):
        return GrokProvider(api_key="test-xai-key")

    def test_hyphenated_forms_map_to_api_ids(self, provider):
        assert provider.get_model_name("grok-4-20-reasoning") == "grok-4.20-0309-reasoning"
        assert provider.get_model_name("grok-4-20-non-reasoning") == "grok-4.20-0309-non-reasoning"
        assert provider.get_model_name("grok-4-20-multi-agent") == "grok-4.20-multi-agent-0309"

    def test_hyphenated_forms_priced_at_flagship_rate(self, provider):
        # Long-context $2.50/$5.00 per MTok -> $7.50 for 1M in + 1M out.
        for model in ("grok-4-20-reasoning", "grok-4-20-non-reasoning", "grok-4-20-multi-agent"):
            cost = provider._calculate_cost(1_000_000, 1_000_000, model)
            assert cost == 7.50, f"{model} mispriced: {cost}"

    def test_dotted_and_hyphenated_prices_match(self, provider):
        assert provider._calculate_cost(1_000_000, 1_000_000, "grok-4-20-reasoning") == provider._calculate_cost(
            1_000_000, 1_000_000, "grok-4.20-0309-reasoning"
        )
