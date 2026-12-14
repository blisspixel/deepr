"""
Anthropic Claude provider for Deep Research.

Uses Claude's Extended Thinking + Agentic workflow for research tasks.

Architecture:
- Claude doesn't have a turnkey "deep research" API like OpenAI
- Instead: Extended Thinking + tool use + our orchestration = research capability
- We control the agentic loop (planning, web search, synthesis)
- Extended Thinking provides reasoning transparency (like o1/o3)

Key Insight from Research:
- Anthropic has "Research" feature in claude.ai (5+ tool calls, synthesize sources)
- This is UI-only, not an API endpoint
- We replicate this by: Extended Thinking + web search tools + our workflow

Comparison to OpenAI:
- OpenAI: Submit prompt -> get comprehensive report (turnkey)
- Anthropic: Submit prompt with tools -> manage multi-turn workflow ourselves
"""

import asyncio
import json
import logging
import os
import re
from datetime import UTC, datetime
from typing import Any

import httpx2

logger = logging.getLogger(__name__)

# A base id optionally followed by an 8-digit snapshot date (claude-opus-4-1-20250805).
_RETIRED_SNAPSHOT = re.compile(r"(.+?)(?:-\d{8})?")

try:
    from anthropic import Anthropic, AnthropicError

    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False

from deepr.providers.base import (
    DeepResearchProvider,
    ProviderError,
    ResearchRequest,
    ResearchResponse,
    UsageStats,
    VectorStore,
    coerce_usage_int,
)
from deepr.providers.dispatch_authority import default_paid_endpoint, require_official_paid_endpoint
from deepr.tools import ToolRegistry


class AnthropicProvider(DeepResearchProvider):
    """
    Anthropic Claude provider for deep research.

    Uses Extended Thinking for complex reasoning + tool use for web search.
    We manage the research workflow (not turnkey like OpenAI).
    """

    SUPPORTED_MODELS = [
        "claude-fable-5-2",  # Current frontier - $8/$40 per MTok
        "claude-opus-5-5",  # Current Opus - $4/$20 per MTok
        "claude-sonnet-5-5",  # Current Sonnet - $2/$10 per MTok
        "claude-haiku-5-5",  # Current Haiku - conservative over-100k tier $0.50/$2.50
        "claude-fable-5",  # Previous frontier tier - $10/$50 per MTok
        "claude-opus-5",  # Previous Opus flagship - $5/$25 per MTok
        "claude-sonnet-5",  # Previous Sonnet - $2/$10 per MTok
        "claude-opus-4-8",  # Previous Opus flagship - $5/$25 per MTok (adaptive thinking only)
        "claude-opus-4-7",  # Previous flagship - $5/$25 per MTok (adaptive thinking only)
        "claude-opus-4-6",  # $5/$25 per MTok (adaptive thinking recommended)
        "claude-opus-4-5",  # Deprecated, retires 2027-01-22 - $5/$25 per MTok
        "claude-sonnet-4-6",  # Best value - $3/$15 per MTok (adaptive thinking recommended)
        "claude-sonnet-4-5",  # Deprecated, retires 2026-11-30 - $3/$15 per MTok
        "claude-haiku-4-5",  # Fast/cheap - $1/$5 per MTok (no Extended Thinking)
    ]

    # Retired by Anthropic (model-deprecations page checked 2026-10-27). They
    # have no registry pricing contract, so they cannot be reserved or settled;
    # the reference rows in ANTHROPIC_PRICING are not a settlement path. They
    # are refused rather than silently swapped for the default. Dated snapshot
    # ids (for example claude-opus-4-1-20250805) and the old
    # claude-4-opus-legacy alias are refused too.
    RETIRED_MODELS = {
        "claude-opus-4": "2026-06-15",
        "claude-opus-4-0": "2026-06-15",
        "claude-sonnet-4": "2026-06-15",
        "claude-sonnet-4-0": "2026-06-15",
        "claude-opus-4-1": "2026-08-05",
        "claude-4-opus-legacy": "2026-08-05",
    }

    # Recommended models by use case
    RECOMMENDED_MODELS = {
        "research": "claude-opus-5-5",
        "frontier": "claude-fable-5-2",
        "balanced": "claude-sonnet-5-5",
        "fast": "claude-haiku-5-5",
    }

    # Models where thinking is adaptive-only: sending budget_tokens returns 400.
    # claude-fable-5 additionally rejects an explicit {"type": "disabled"}.
    ADAPTIVE_THINKING_MODELS = (
        "claude-fable-5-2",
        "claude-opus-5-5",
        "claude-sonnet-5-5",
        "claude-fable-5",
        "claude-opus-5",
        "claude-sonnet-5",
        "claude-opus-4-8",
        "claude-opus-4-7",
        "claude-opus-4-6",
        "claude-sonnet-4-6",
    )

    # Models with no Extended Thinking support at all - omit the param.
    NO_THINKING_MODELS = ("claude-haiku-4-5", "claude-haiku-5-5")

    provider_key = "anthropic"

    def __init__(
        self,
        api_key: str | None = None,
        model: str = "claude-opus-5-5",  # Default to the current Opus research model
        thinking_budget: int = 32000,  # Higher budget for Opus research tasks
        web_search_backend: str = "auto",  # brave, tavily, duckduckgo, auto
    ):
        """
        Initialize Anthropic provider.

        Args:
            api_key: Anthropic API key (defaults to ANTHROPIC_API_KEY env var)
            model: Claude model (default: claude-opus-5-5 for best research quality)
            thinking_budget: Token budget for Extended Thinking on legacy models.
                Adaptive-thinking models (4.6+/Fable) ignore the budget but still
                use it to size max_tokens headroom.
            web_search_backend: Web search backend (brave, tavily, duckduckgo, auto)

        Model recommendations:
            - Research tasks: claude-opus-5-5 - current Opus flagship
            - Frontier: claude-fable-5-2 - most capable current Fable
            - Balanced: claude-sonnet-5-5 - current Sonnet
            - Fast/cheap: claude-haiku-5-5 - no Extended Thinking support
        """
        if not ANTHROPIC_AVAILABLE:
            raise ImportError("Anthropic SDK not installed. Run: pip install anthropic")

        if api_key in ("***", ""):
            api_key = None
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise ValueError("ANTHROPIC_API_KEY not found in environment")

        self.model = model
        self.thinking_budget = max(1024, thinking_budget)
        # In-memory store for completed jobs. Anthropic responses are
        # synchronous, but the poller/queue contract expects a job_id we
        # can re-query for usage + output. Previously submit_research
        # discarded both, leaving every Anthropic call to be billed by
        # the provider while the cost ledger recorded $0.
        self._jobs: dict[str, ResearchResponse] = {}
        self._paid_endpoint = require_official_paid_endpoint(
            self.provider_key,
            default_paid_endpoint(self.provider_key),
            source="AnthropicProvider",
        )
        self.client = Anthropic(
            api_key=self.api_key,
            base_url=self._paid_endpoint,
            timeout=1200.0,
            max_retries=0,
            http_client=httpx2.Client(
                timeout=1200.0,
                trust_env=False,
                follow_redirects=False,
            ),
        )

        # Initialize tool executor
        self.tool_executor = ToolRegistry.create_executor(web_search=True, backend=web_search_backend)

    def _calculate_usage_cost(
        self,
        *,
        input_tokens: int,
        output_tokens: int,
        model: str | None = None,
        cache_creation_tokens: int = 0,
        cache_read_tokens: int = 0,
    ) -> float:
        """Calculate Anthropic cost across regular and prompt-cache buckets."""
        from deepr.providers.registry import get_token_pricing

        priced_model = model or self.model
        token_rates = get_token_pricing(priced_model, input_tokens=input_tokens)
        cache_rates = self._cache_rates_for_model(priced_model, token_rates["input"])

        input_cost = (max(input_tokens, 0) / 1_000_000) * token_rates["input"]
        output_cost = (max(output_tokens, 0) / 1_000_000) * token_rates["output"]
        cache_creation_cost = (max(cache_creation_tokens, 0) / 1_000_000) * cache_rates["cache_write"]
        cache_read_cost = (max(cache_read_tokens, 0) / 1_000_000) * cache_rates["cache_read"]

        return input_cost + output_cost + cache_creation_cost + cache_read_cost

    def _cache_rates_for_model(self, model_name: str, input_rate: float) -> dict[str, float]:
        """Return Anthropic prompt-cache rates for the configured model."""
        from deepr.providers.registry_pricing import get_resolved_model_capability

        capability = get_resolved_model_capability(model_name, provider=self.provider_key)
        if capability is not None and (
            capability.cache_write_cost_per_1m is not None or capability.cached_input_cost_per_1m is not None
        ):
            return {
                "cache_write": (
                    capability.cache_write_cost_per_1m
                    if capability.cache_write_cost_per_1m is not None
                    else round(input_rate * 1.25, 6)
                ),
                "cache_read": (
                    capability.cached_input_cost_per_1m
                    if capability.cached_input_cost_per_1m is not None
                    else round(input_rate * 0.10, 6)
                ),
            }
        for model in sorted(ANTHROPIC_CACHE_PRICING, key=len, reverse=True):
            if model_name.startswith(model):
                return ANTHROPIC_CACHE_PRICING[model]
        return {
            "cache_write": round(input_rate * 1.25, 6),
            "cache_read": round(input_rate * 0.10, 6),
        }

    @staticmethod
    def _serialize_content_blocks(blocks: Any) -> list[dict[str, Any]]:
        """Convert SDK response content blocks into JSON-serializable dicts."""
        serialized: list[dict[str, Any]] = []
        for block in blocks or ():
            if isinstance(block, dict):
                serialized.append(block)
            elif hasattr(block, "model_dump"):
                dumped = block.model_dump(mode="json", exclude_none=True)
                if isinstance(dumped, dict):
                    serialized.append(dumped)
            else:
                btype = getattr(block, "type", "text")
                entry: dict[str, Any] = {"type": btype}
                for attr in ("text", "thinking", "signature", "id", "name", "input"):
                    value = getattr(block, attr, None)
                    if value is not None:
                        entry[attr] = value
                serialized.append(entry)
        return serialized

    def _build_thinking_param(
        self,
        max_output_tokens: int | None = None,
        *,
        model_name: str | None = None,
    ) -> dict[str, Any] | None:
        """Return the thinking config appropriate for the configured model.

        - Adaptive-only models (Sonnet 5, Opus 4.6+, Sonnet 4.6, Fable 5): sending
          ``budget_tokens`` returns a 400, so use ``{"type": "adaptive"}``.
        - Haiku has no Extended Thinking: omit the param entirely.
        - Older models keep the legacy enabled+budget form.
        """
        active_model = model_name or self.model
        if any(active_model.startswith(m) for m in self.NO_THINKING_MODELS):
            return None
        if any(active_model.startswith(m) for m in self.ADAPTIVE_THINKING_MODELS):
            return {"type": "adaptive"}
        budget = self.thinking_budget
        if max_output_tokens is not None:
            budget = min(budget, max(1024, max_output_tokens - 1024))
        return {"type": "enabled", "budget_tokens": budget}

    async def _submit_research_impl(self, request: ResearchRequest) -> str:
        """
        Submit research using Claude Extended Thinking + agentic workflow.

        Since Anthropic doesn't have turnkey deep research:
        1. Use Extended Thinking to plan research approach
        2. Use tools for web search (if web_search_enabled)
        3. Synthesize findings
        4. Return comprehensive report

        Note: This is more manual than OpenAI's approach but gives more control.
        """
        try:
            resolved_model = self.get_model_name(request.model)
            # Build system prompt for research mode
            system_prompt = self._build_research_system_prompt(request)

            # Build user message with context
            user_message = self._build_research_prompt(request)

            # Get tool definitions if web search enabled
            tools = None
            if hasattr(request, "web_search_enabled") and request.web_search_enabled:
                tools = self.tool_executor.get_tool_definitions(format="anthropic")

            # Execute research with Extended Thinking (multi-turn for tool calls)
            messages: list[dict[str, Any]] = [{"role": "user", "content": user_message}]
            thinking_content = []
            response_content = []
            tool_calls_made: list[dict[str, Any]] = []

            # Per-turn token accumulation. The previous implementation
            # dropped response.usage entirely so every Anthropic research
            # call was billed by the provider but recorded as $0 in the
            # cost ledger / get_status response.
            total_input_tokens = 0
            total_output_tokens = 0
            total_cache_read_tokens = 0
            total_cache_creation_tokens = 0

            # Multi-turn loop for tool use
            max_turns = request.max_provider_requests
            for _turn in range(max_turns):
                request_kwargs: dict[str, Any] = {
                    "model": resolved_model,
                    "max_tokens": request.max_output_tokens,
                    "system": system_prompt,
                    "messages": messages,
                    "tools": tools,
                }
                thinking_param = self._build_thinking_param(
                    request.max_output_tokens,
                    model_name=resolved_model,
                )
                if thinking_param is not None:
                    request_kwargs["thinking"] = thinking_param
                from deepr.services.research_bounds import validate_provider_payload_bytes

                validate_provider_payload_bytes(request_kwargs, request.max_request_bytes)
                response = await asyncio.to_thread(
                    self.client.messages.create,  # type: ignore[arg-type]  # SDK types reject validated plain dictionaries
                    **request_kwargs,
                )

                # Safety classifiers (claude-fable-5) can decline with a
                # successful HTTP 200 + stop_reason "refusal". Pre-output
                # refusals carry an empty content array, so reading blocks
                # below would silently yield an empty report billed as
                # success. Surface it as a provider error instead.
                if getattr(response, "stop_reason", None) == "refusal":
                    details = getattr(response, "stop_details", None)
                    category = getattr(details, "category", None) if details else None
                    raise ProviderError(
                        f"Anthropic safety classifiers declined the request"
                        f"{f' (category: {category})' if category else ''}. "
                        "Retry on a different model (e.g. claude-opus-5).",
                        provider="anthropic",
                    )

                # Accumulate usage from this turn
                turn_usage = getattr(response, "usage", None)
                if turn_usage is not None:
                    total_input_tokens += coerce_usage_int(getattr(turn_usage, "input_tokens", 0))
                    total_output_tokens += coerce_usage_int(getattr(turn_usage, "output_tokens", 0))
                    total_cache_read_tokens += coerce_usage_int(getattr(turn_usage, "cache_read_input_tokens", 0))
                    total_cache_creation_tokens += coerce_usage_int(
                        getattr(turn_usage, "cache_creation_input_tokens", 0)
                    )

                # Extract thinking + content + collect tool uses
                has_tool_use = False
                tool_results_to_send = []

                for block in response.content:
                    if block.type == "thinking":
                        thinking_content.append(block.thinking)
                    elif block.type == "text":
                        response_content.append(block.text)
                    elif block.type == "tool_use":
                        if len(tool_calls_made) >= request.max_tool_calls:
                            response_content.append("\n\n_[Report truncated: tool-call ceiling reached.]_")
                            has_tool_use = False
                            break
                        has_tool_use = True
                        # Execute tool
                        tool_result = await self.tool_executor.execute(block.name, **block.input)
                        tool_calls_made.append(
                            {"tool": block.name, "input": block.input, "success": tool_result.success}
                        )

                        # Collect tool result for next message. The
                        # Anthropic spec accepts a string OR a list of
                        # blocks; ensure we always send a non-empty
                        # string so a None error doesn't produce a
                        # malformed message body.
                        if tool_result.success:
                            result_payload = json.dumps(tool_result.data)
                        else:
                            err_text = tool_result.error or "tool execution failed"
                            result_payload = str(err_text) or "tool execution failed"
                        tool_results_to_send.append(
                            {
                                "type": "tool_result",
                                "tool_use_id": block.id,
                                "content": result_payload,
                                **({"is_error": True} if not tool_result.success else {}),
                            }
                        )

                # If we made tool calls, add assistant message + tool results
                if has_tool_use:
                    messages.append({"role": "assistant", "content": self._serialize_content_blocks(response.content)})
                    messages.append({"role": "user", "content": tool_results_to_send})
                else:
                    # No tool use, we're done
                    break
            else:
                # for-else: ran ``max_turns`` iterations without an early
                # break. The final turn may have requested tool use that
                # was executed but never sent back for the model to
                # synthesise. Add an explicit note so the consumer can
                # detect a truncated response instead of silently
                # accepting a partial report.
                logger.warning(
                    "Anthropic research hit max_turns=%d without convergence; report may be incomplete",
                    max_turns,
                )
                response_content.append(
                    f"\n\n_[Report truncated: research loop reached the {max_turns}-turn ceiling. "
                    "Consider re-running with a higher max_turns or a narrower query.]_"
                )

            # Format report with thinking trace (for transparency)
            report_markdown = self._format_research_report(
                thinking="\n\n".join(thinking_content),
                findings="\n\n".join(response_content),
                tool_calls=tool_calls_made,
                request=request,
                model=resolved_model,
            )

            # Generate job ID (Anthropic doesn't return one)
            job_id = f"anthropic-{datetime.now(UTC).strftime('%Y%m%d%H%M%S%f')}"

            # Compute cost from accumulated usage. Anthropic reports regular
            # input, cache writes, and cache reads as separate token buckets.
            total_prompt_tokens = total_input_tokens + total_cache_creation_tokens + total_cache_read_tokens
            usage_stats = UsageStats(
                input_tokens=total_prompt_tokens,
                output_tokens=total_output_tokens,
                cached_input_tokens=total_cache_read_tokens,
                cache_creation_input_tokens=total_cache_creation_tokens,
                cache_read_input_tokens=total_cache_read_tokens,
                reasoning_tokens=0,
                total_tokens=total_prompt_tokens + total_output_tokens,
            )
            try:
                usage_stats.cost = self._calculate_usage_cost(
                    model=resolved_model,
                    input_tokens=total_input_tokens,
                    output_tokens=total_output_tokens,
                    cache_creation_tokens=total_cache_creation_tokens,
                    cache_read_tokens=total_cache_read_tokens,
                )
            except Exception:
                usage_stats.cost = None

            self._jobs[job_id] = ResearchResponse(
                id=job_id,
                status="completed",
                output=[
                    {
                        "type": "message",
                        "content": [{"type": "text", "text": report_markdown}],
                    }
                ],
                usage=usage_stats,
                model=resolved_model,
                created_at=datetime.now(UTC),
                completed_at=datetime.now(UTC),
            )

            return job_id

        except ProviderError:
            raise
        except AnthropicError as e:
            raise ProviderError(message=f"Anthropic API error: {e}", provider="anthropic", original_error=e) from e
        except Exception as e:
            raise ProviderError(
                message=f"Research submission failed: {e}", provider="anthropic", original_error=e
            ) from e

    async def get_status(self, job_id: str) -> ResearchResponse:
        """
        Get status of research job.

        Returns the stored response built during ``submit_research``.
        Anthropic responses are synchronous, so a job is always either
        present-and-completed or unknown. Previously this method returned
        ``output=None`` and ``cost=0.0`` for every call, which meant the
        poller recorded $0 for every Anthropic spend.
        """
        stored = self._jobs.get(job_id)
        if stored is not None:
            return stored
        return ResearchResponse(
            id=job_id,
            status="failed",
            output=None,
            usage=UsageStats(input_tokens=0, output_tokens=0, reasoning_tokens=0, cost=0.0),
            created_at=datetime.now(UTC),
            completed_at=datetime.now(UTC),
            error=f"Unknown Anthropic job id {job_id}",
        )

    async def cancel_job(self, job_id: str) -> bool:
        """
        Cancel research job.

        Not applicable for Anthropic (synchronous responses).
        """
        return False

    async def _upload_document_accounted(self, file_path: str, purpose: str = "assistants") -> str:
        """
        Upload document for context.

        Anthropic doesn't have persistent file storage like OpenAI.
        Documents must be embedded in message content directly.
        """
        raise NotImplementedError("Anthropic doesn't support file uploads. Embed documents directly in prompts.")

    async def _create_vector_store_accounted(self, name: str, file_ids: list[str]) -> VectorStore:
        """
        Create vector store.

        Anthropic doesn't have vector store feature.
        Use external vector DB if needed.
        """
        raise NotImplementedError(
            "Anthropic doesn't support vector stores. Use external solution (Pinecone, Weaviate, etc.)"
        )

    async def wait_for_vector_store(self, vector_store_id: str, timeout: int = 900, poll_interval: float = 2.0) -> bool:
        """Not applicable for Anthropic."""
        raise NotImplementedError("Anthropic doesn't support vector stores")

    async def delete_vector_store(self, vector_store_id: str) -> bool:
        """Not applicable for Anthropic."""
        raise NotImplementedError("Anthropic doesn't support vector stores")

    async def list_vector_stores(self, limit: int = 100) -> list[VectorStore]:
        """Not applicable for Anthropic."""
        raise NotImplementedError("Anthropic doesn't support vector stores")

    def get_model_name(self, model_key: str) -> str:
        """
        Map generic model key to Anthropic model name.

        Examples:
            "claude-opus" -> "claude-opus-5-5"
            "claude-sonnet" -> "claude-sonnet-5-5"
            "claude-haiku" -> "claude-haiku-5-5"
        """
        if model_key in self.SUPPORTED_MODELS:
            return model_key
        retired = _RETIRED_SNAPSHOT.fullmatch(model_key)
        if retired and retired.group(1) in self.RETIRED_MODELS:
            raise ProviderError(
                f"Anthropic retired {model_key} on {self.RETIRED_MODELS[retired.group(1)]}; "
                "choose a current Claude model.",
                provider="anthropic",
            )

        model_mapping = {
            # Current generation
            "claude-fable": "claude-fable-5-2",
            "claude-opus": "claude-opus-5-5",
            "claude-5-opus": "claude-opus-5-5",
            "claude-4-opus": "claude-opus-4-8",
            "claude-sonnet": "claude-sonnet-5-5",
            "claude-5-sonnet": "claude-sonnet-5-5",
            "claude-haiku": "claude-haiku-5-5",
        }

        if model_key in model_mapping:
            return model_mapping[model_key]

        from deepr.providers.registry_pricing import get_resolved_model_capability

        capability = get_resolved_model_capability(model_key, provider=self.provider_key)
        if capability is not None and capability.provider == self.provider_key:
            return model_key

        return self.model

    def _build_research_system_prompt(self, request: ResearchRequest) -> str:
        """Build system prompt for research mode."""
        return """You are a deep research assistant. Your goal is to produce comprehensive, well-sourced research reports.

Your research process:
1. Use Extended Thinking to plan your research approach
2. Break down the question into key areas to investigate
3. Use web_search tool to gather current information (if enabled)
4. Synthesize findings into a coherent, structured report
5. Cite sources and show your reasoning

Report format:
- Executive Summary (2-3 paragraphs)
- Key Findings (organized by theme)
- Detailed Analysis (with reasoning traces)
- Sources and Citations
- Recommendations or Conclusions

Always show your work. Transparency builds trust."""

    def _build_research_prompt(self, request: ResearchRequest) -> str:
        """Build user message for research request."""
        parts = [f"Research Question: {request.prompt}"]

        if hasattr(request, "additional_instructions") and request.additional_instructions:
            parts.append(f"\nAdditional Context:\n{request.additional_instructions}")

        if hasattr(request, "web_search_enabled") and request.web_search_enabled:
            parts.append("\nYou have access to web_search tool. Use it to gather current information.")

        parts.append("\nProduce a comprehensive research report.")

        return "\n".join(parts)

    def _format_research_report(
        self,
        thinking: str,
        findings: str,
        tool_calls: list[dict[str, Any]],
        request: ResearchRequest,
        model: str | None = None,
    ) -> str:
        """Format research report with thinking trace."""
        parts = [
            "# Research Report",
            f"\n**Query:** {request.prompt}",
            f"\n**Model:** {model or self.model}",
            f"\n**Date:** {datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC')}",
            "\n---\n",
        ]

        # Include thinking trace for transparency (if present)
        if thinking.strip():
            parts.append("## Research Process\n")
            parts.append("<details><summary>View reasoning trace</summary>\n")
            parts.append(f"\n{thinking}\n")
            parts.append("</details>\n\n")

        # Include tool calls for observability
        if tool_calls:
            parts.append("## Tool Usage\n")
            parts.append("<details><summary>View tool calls</summary>\n\n")
            for i, call in enumerate(tool_calls, 1):
                parts.append(f"{i}. **{call['tool']}**\n")
                parts.append(f"   - Input: `{call['input']}`\n")
                parts.append(f"   - Success: {call['success']}\n\n")
            parts.append("</details>\n\n")

        parts.append("## Findings\n")
        parts.append(findings)

        return "".join(parts)


# Pricing (as of 2026-08-13)
# Source: https://platform.claude.com/docs/en/about-claude/pricing
# INFORMATIONAL ONLY: actual billing/estimates use deepr/providers/registry.py
# (get_token_pricing). When adding a model, update the registry first - an
# unregistered model has no pricing contract and is refused before dispatch.
ANTHROPIC_PRICING = {
    # Claude 5.x family (current)
    "claude-fable-5-2": {
        "input": 8.00,
        "output": 40.00,
        "thinking": 40.00,
    },
    "claude-fable-5-1": {
        "input": 10.00,
        "output": 50.00,
        "thinking": 50.00,
    },
    "claude-opus-5-5": {
        "input": 4.00,
        "output": 20.00,
        "thinking": 20.00,
    },
    "claude-sonnet-5-5": {
        "input": 2.00,
        "output": 10.00,
        "thinking": 10.00,
    },
    "claude-haiku-5-5": {
        "input": 0.50,
        "output": 2.50,
        "thinking": None,
    },
    # Claude 5 family
    "claude-fable-5": {
        "input": 10.00,  # per MTok - new tokenizer uses ~30% more tokens for the same text
        "output": 50.00,
        "thinking": 50.00,  # Current-turn thinking is billed as output
    },
    "claude-opus-5": {
        "input": 5.00,
        "output": 25.00,
        "thinking": 25.00,
    },
    "claude-sonnet-5": {
        "input": 2.00,
        "output": 10.00,
        "thinking": 10.00,
    },
    # Claude 4.6-4.8 series
    "claude-opus-4-8": {
        "input": 5.00,  # per MTok
        "output": 25.00,
        "thinking": 25.00,
    },
    "claude-opus-4-7": {
        "input": 5.00,
        "output": 25.00,
        "thinking": 25.00,
    },
    "claude-opus-4-6": {
        "input": 5.00,
        "output": 25.00,
        "thinking": 25.00,
    },
    "claude-sonnet-4-6": {
        "input": 3.00,
        "output": 15.00,
        "thinking": 15.00,
    },
    # Claude 4.5 series
    "claude-opus-4-5": {
        # Deprecated 2026-11-23; retires 2027-01-22. Replacement: claude-opus-5-5.
        # Rates stay so historical usage can still be priced. Settlement uses the registry.
        "input": 5.00,  # per MTok
        "output": 25.00,
        "thinking": 25.00,
    },
    "claude-sonnet-4-5": {
        "input": 3.00,  # per MTok (prompts ≤200K tokens)
        "output": 15.00,
        "thinking": 15.00,
        # Note: $6/$15 for prompts >200K tokens
    },
    "claude-haiku-4-5": {
        "input": 1.00,  # per MTok
        "output": 5.00,
        "thinking": None,  # Haiku doesn't support Extended Thinking
    },
    # Claude 4 series (legacy but still available)
    "claude-opus-4-1": {
        "input": 15.00,
        "output": 75.00,
        "thinking": 75.00,
    },
    "claude-opus-4": {
        "input": 15.00,
        "output": 75.00,
        "thinking": 75.00,
    },
    "claude-sonnet-4": {
        "input": 3.00,
        "output": 15.00,
        "thinking": 15.00,
    },
    # Claude 3.7 (legacy)
    "claude-sonnet-3-7": {
        "input": 3.00,
        "output": 15.00,
        "thinking": 15.00,
    },
}

# Additional Anthropic API costs (not per-token)
ANTHROPIC_TOOL_PRICING = {
    "web_search": 10.00,  # $10 per 1,000 searches (released Sept 2025)
    # Note: Web search also incurs token costs for results
}

# Prompt caching pricing (cache_write = 1.25x input, cache_read = 0.1x input)
ANTHROPIC_CACHE_PRICING = {
    "claude-fable-5-2": {
        "cache_write": 10.00,
        "cache_read": 0.20,
    },
    "claude-fable-5-1": {
        "cache_write": 12.50,
        "cache_read": 0.25,
    },
    "claude-opus-5-5": {
        "cache_write": 5.00,
        "cache_read": 0.20,
    },
    "claude-sonnet-5-5": {
        "cache_write": 2.50,
        "cache_read": 0.10,
    },
    "claude-haiku-5-5": {
        "cache_write": 0.625,
        "cache_read": 0.05,
    },
    "claude-fable-5": {
        "cache_write": 12.50,
        "cache_read": 1.00,
    },
    "claude-opus-5": {
        "cache_write": 6.25,
        "cache_read": 0.50,
    },
    "claude-sonnet-5": {
        "cache_write": 2.50,
        "cache_read": 0.20,
    },
    "claude-opus-4-8": {
        "cache_write": 6.25,
        "cache_read": 0.50,
    },
    "claude-sonnet-4-6": {
        "cache_write": 3.75,
        "cache_read": 0.30,
    },
    "claude-opus-4-5": {
        # Same 2027-01-22 retirement as the token row. Rates stay for historical pricing.
        "cache_write": 6.25,  # per MTok to write to cache
        "cache_read": 0.50,  # per MTok to read from cache (90% savings!)
    },
    "claude-sonnet-4-5": {
        "cache_write": 3.75,
        "cache_read": 0.30,
    },
}
