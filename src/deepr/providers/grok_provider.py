"""xAI Grok provider implementation for research.

Grok uses chat completions API (OpenAI-compatible) with:
- Grok 4.20 flagship models (reasoning, non-reasoning, multi-agent)
- Grok 4.1 Fast budget models (reasoning, non-reasoning)
- Grok 4.3 reasoning model with configurable reasoning effort
- Full agentic tool calling (web_search, x_search, code_interpreter)
- Multi-agent mode (4/16 parallel agents) via Responses API
- Document collections for file upload
"""

from __future__ import annotations

import os
from datetime import UTC, datetime
from typing import Any

import httpx2
import openai

from .base import (
    DeepResearchProvider,
    ProviderError,
    ResearchRequest,
    ResearchResponse,
    UsageStats,
    VectorStore,
    get_usage_detail_int,
    get_usage_int,
)
from .dispatch_authority import default_paid_endpoint, require_official_paid_endpoint


class GrokProvider(DeepResearchProvider):
    """xAI Grok implementation using chat completions API.

    Grok models are reasoning-first with autonomous tool calling.
    """

    provider_key = "xai"

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout: int = 3600,
    ):
        """
        Initialize Grok provider.

        Args:
            api_key: xAI API key (defaults to XAI_API_KEY env var)
            base_url: API endpoint
            timeout: Request timeout (default 3600s for reasoning models)
        """
        if api_key in ("***", ""):
            api_key = None
        api_key = api_key or os.getenv("XAI_API_KEY")
        if not api_key:
            raise ValueError("xAI API key is required (set XAI_API_KEY)")

        self._paid_endpoint = require_official_paid_endpoint(
            self.provider_key,
            base_url or default_paid_endpoint(self.provider_key),
            source="GrokProvider.base_url",
        )

        # Initialize OpenAI client pointing to xAI endpoint
        from openai import AsyncOpenAI

        self.client = AsyncOpenAI(
            api_key=api_key,
            base_url=self._paid_endpoint,
            timeout=timeout,
            max_retries=0,
            http_client=httpx2.AsyncClient(
                timeout=timeout,
                trust_env=False,
                follow_redirects=False,
            ),
        )

        # Store timeout for xAI SDK client
        self.timeout = timeout

        # Grok model mappings
        self.model_mappings = {
            # Grok 4.20 flagship (March 2026)
            "grok-4.20-0309-reasoning": "grok-4.20-0309-reasoning",
            "grok-4.20-0309-non-reasoning": "grok-4.20-0309-non-reasoning",
            "grok-4.20-multi-agent-0309": "grok-4.20-multi-agent-0309",
            "grok-4.20-reasoning": "grok-4.20-0309-reasoning",
            "grok-4.20-non-reasoning": "grok-4.20-0309-non-reasoning",
            "grok-4.20-multi-agent": "grok-4.20-multi-agent-0309",
            "grok-4.20": "grok-4.20-0309-non-reasoning",
            # Hyphenated registry forms (registry keys use grok-4-20-*, not the
            # dotted API form). Without these, a routed "grok-4-20-reasoning"
            # falls through unmapped to the wrong API id and pricing.
            "grok-4-20-reasoning": "grok-4.20-0309-reasoning",
            "grok-4-20-non-reasoning": "grok-4.20-0309-non-reasoning",
            "grok-4-20-multi-agent": "grok-4.20-multi-agent-0309",
            # Grok 4.1 Fast budget tier
            "grok-4-1-fast-reasoning": "grok-4-1-fast-reasoning",
            "grok-4-1-fast-non-reasoning": "grok-4-1-fast-non-reasoning",
            # Current Grok frontier models
            "grok-4-6": "grok-4.6",
            "grok-4.6": "grok-4.6",
            "grok-4-7": "grok-4.7",
            "grok-4.7": "grok-4.7",
            "grok-4-5": "grok-4.5",
            "grok-4.5": "grok-4.5",
            "grok-4-3": "grok-4.3",
            "grok-4.3": "grok-4.3",
            # Legacy / other
            "grok-3": "grok-3",
            "grok-3-mini": "grok-3-mini",
            # Aliases - map to a canonical dotted id so the pricing table lookup
            # matches and cost accounting does not silently fall back to the
            # much cheaper Grok 4.1 Fast pricing.
            "grok": "grok-4.7",
            "grok-fast": "grok-4.20-0309-non-reasoning",  # Fast non-reasoning
            "grok-flagship": "grok-4.7",
            "grok-reasoning": "grok-4.7",
            "grok-multi-agent": "grok-4.20-multi-agent-0309",  # Multi-agent stays 4.20
            "grok-mini": "grok-3-mini",
        }

        # Pricing (per million tokens) -- from registry where possible
        from .registry import get_cached_input_pricing, get_token_pricing

        def _rates(model: str) -> dict[str, float]:
            token_rates = get_token_pricing(model)
            cached_rate = get_cached_input_pricing(model)
            return {
                "input": token_rates["input"],
                "output": token_rates["output"],
                "cached_input": cached_rate if cached_rate is not None else token_rates["input"],
            }

        _grok_4_20 = _rates("grok-4-20-reasoning")
        _grok_4_6 = _rates("grok-4-6")
        _grok_4_7 = _rates("grok-4.7")
        _grok_4_5 = _rates("grok-4-5")
        _grok_4_3 = _rates("grok-4-3")
        _grok_build = _rates("grok-build-0.1")
        _grok_4_1_fast = get_token_pricing("grok-4-1-fast-non-reasoning")
        _grok_4_1_fast_cached = get_cached_input_pricing("grok-4-1-fast-non-reasoning")
        _grok_4_1_fast_rates = {
            "input": _grok_4_1_fast["input"],
            "output": _grok_4_1_fast["output"],
            "cached_input": _grok_4_1_fast_cached if _grok_4_1_fast_cached is not None else _grok_4_1_fast["input"],
        }
        self.pricing = {
            # Grok 4.20 flagship. Keyed under the dotted API
            # ids and the hyphenated registry forms so cost accounting is correct
            # regardless of which name reaches _calculate_cost.
            "grok-4.20-0309-reasoning": _grok_4_20,
            "grok-4.20-0309-non-reasoning": _grok_4_20,
            "grok-4.20-multi-agent-0309": _grok_4_20,
            "grok-4-20-reasoning": _grok_4_20,
            "grok-4-20-non-reasoning": _grok_4_20,
            "grok-4-20-multi-agent": _grok_4_20,
            "grok-4.6": _grok_4_6,
            "grok-4-6": _grok_4_6,
            "grok-4.7": _grok_4_7,
            "grok-4-7": _grok_4_7,
            # Grok 4.5 flagship. Dotted API id and hyphenated registry form both
            # keyed so cost accounting is correct regardless of caller spelling.
            "grok-4.5": _grok_4_5,
            "grok-4-5": _grok_4_5,
            # Grok 4.3. Listed under both the canonical
            # name and the hyphenated alias so any caller / older code path
            # that submits "grok-4-3" still gets accurate cost accounting.
            "grok-4.3": _grok_4_3,
            "grok-4-3": _grok_4_3,
            "grok-build-0.1": _grok_build,
            "grok-build-0-1": _grok_build,
            "grok-code-fast": _grok_build,
            "grok-code-fast-1": _grok_build,
            "grok-code-fast-1-0825": _grok_build,
            # Grok 4.1 Fast budget ($0.20/$0.50 per MTok)
            "grok-4-1-fast-reasoning": _grok_4_1_fast_rates,
            "grok-4-1-fast-non-reasoning": _grok_4_1_fast_rates,
            # Other
            "grok-3": _rates("grok-3"),
            "grok-3-mini": {"input": 0.30, "output": 0.50, "cached_input": 0.30},
        }

        # Store completed jobs in memory (simple implementation)
        self.jobs: dict[str, dict[str, Any]] = {}

    def get_model_name(self, model: str) -> str:
        """Map user-friendly model names to xAI model IDs."""
        from deepr.routing.deprecation import check_deprecation

        retirement = check_deprecation(model, provider="xai")
        if retirement and not retirement.new_model:
            raise ProviderError(retirement.warning, provider="grok")
        return self.model_mappings.get(model, model)

    def _get_reasoning_effort(self, request: ResearchRequest, model: str) -> str | None:
        """Determine reasoning effort for Grok 4.3 requests.

        Returns None for non-4.3 models (parameter not applicable).
        Returns request.reasoning_effort if specified, else "medium".
        """
        if "grok-4.3" not in model and "grok-4-3" not in model:
            return None
        return request.reasoning_effort or "medium"

    async def _submit_research_impl(self, request: ResearchRequest) -> str:
        """
        Submit research to Grok using chat completions.

        For multi-agent models (grok-4.20-multi-agent*), delegates to
        client-side parallel fan-out with per-agent budget isolation.
        Otherwise executes as a single synchronous completion.
        """
        import uuid

        # Generate job ID
        job_id = f"grok-{uuid.uuid4().hex[:16]}"
        resolved_model = self.get_model_name(request.model)

        # Store job
        self.jobs[job_id] = {
            "status": "processing",
            "request": request,
            "created_at": datetime.now(UTC),
            "model": resolved_model,
        }

        # Route to multi-agent if appropriate
        if "multi-agent" in resolved_model:
            await self._execute_multi_agent_research(job_id)
        else:
            await self._execute_research(job_id)

        return job_id

    async def _execute_research(self, job_id: str) -> None:
        """Execute research using Grok chat completions."""
        job_data = self.jobs[job_id]
        request = job_data["request"]
        model = job_data["model"]

        try:
            # Build messages
            messages = [
                {
                    "role": "system",
                    "content": request.system_message
                    or "You are Grok, a highly intelligent research assistant. Provide comprehensive, well-reasoned analysis with citations.",
                },
                {"role": "user", "content": request.prompt},
            ]

            # Build tools list (if enabled)
            # NOTE: Grok doesn't actually support tools in chat.completions API yet
            # Web search is automatic when needed. Skip tools parameter entirely.
            tools = None

            # Create completion
            completion_params = {
                "model": model,
                "messages": messages,
                "temperature": request.temperature if request.temperature is not None else 0.7,
                "max_tokens": request.max_output_tokens,
            }

            # Add tools if specified
            if tools:
                completion_params["tools"] = tools

            # Add reasoning_effort for Grok 4.3
            reasoning_effort = self._get_reasoning_effort(request, model)
            if reasoning_effort is not None:
                completion_params["reasoning_effort"] = reasoning_effort

            # Execute chat completion
            from deepr.services.research_bounds import validate_provider_payload_bytes

            validate_provider_payload_bytes(completion_params, request.max_request_bytes)
            response = await self.client.chat.completions.create(**completion_params)

            # Extract content
            choices = getattr(response, "choices", None) or []
            if not choices:
                raise ProviderError("Grok returned no completion choices", provider="grok")
            message = getattr(choices[0], "message", None)
            content = (getattr(message, "content", None) or "") if message is not None else ""

            # Calculate cost
            usage = getattr(response, "usage", None)
            cost: float | None = None
            if usage is not None:
                prompt_tokens = get_usage_int(usage, "prompt_tokens")
                completion_tokens = get_usage_int(usage, "completion_tokens")
                cached_input_tokens = get_usage_detail_int(usage, "prompt_tokens_details", "cached_tokens")
                reasoning_tokens = get_usage_detail_int(usage, "completion_tokens_details", "reasoning_tokens")
                cost = self._calculate_cost(
                    prompt_tokens,
                    completion_tokens,
                    model,
                    reasoning_tokens,
                    cached_input_tokens=cached_input_tokens,
                )

            # Store completion
            self.jobs[job_id].update(
                {
                    "status": "completed",
                    "content": content,
                    "usage": usage,
                    "cost": cost,
                    "completed_at": datetime.now(UTC),
                }
            )

        except (openai.OpenAIError, ProviderError, ValueError, TypeError, AttributeError) as e:
            # Match the Gemini contract: record failure in the jobs dict
            # and let the caller poll get_status, instead of re-raising
            # from inside submit_research. The previous behaviour caused
            # submit_research to throw mid-call so the caller never got
            # the job_id back, while the failure was simultaneously stored
            # under that orphaned id, making the failure invisible.
            self.jobs[job_id].update(
                {
                    "status": "failed",
                    "error": str(e),
                    "completed_at": datetime.now(UTC),
                }
            )

    async def get_status(self, job_id: str) -> ResearchResponse:
        """Get research job status."""
        if job_id not in self.jobs:
            raise ProviderError(f"Job {job_id} not found", provider="grok")

        job_data = self.jobs[job_id]
        status = job_data["status"]

        if status == "processing":
            return ResearchResponse(
                id=job_id,
                status="in_progress",
                model=job_data.get("model"),
                output=None,
                usage=None,
                error=None,
            )

        elif status == "completed":
            content = job_data.get("content", "")
            usage_data = job_data.get("usage")

            # Format output in standardized structure
            output = [{"type": "message", "content": [{"type": "output_text", "text": content}]}]

            # Create usage stats
            usage = None
            if usage_data:
                usage = UsageStats(
                    input_tokens=usage_data.prompt_tokens,
                    output_tokens=usage_data.completion_tokens,
                    total_tokens=usage_data.total_tokens,
                    reasoning_tokens=get_usage_detail_int(
                        usage_data,
                        "completion_tokens_details",
                        "reasoning_tokens",
                    ),
                    cached_input_tokens=get_usage_detail_int(usage_data, "prompt_tokens_details", "cached_tokens"),
                    cost=job_data.get("cost", 0.0),
                )

            return ResearchResponse(
                id=job_id,
                status="completed",
                model=job_data.get("model"),
                output=output,
                usage=usage,
                error=None,
            )

        else:  # failed
            return ResearchResponse(
                id=job_id,
                status="failed",
                model=job_data.get("model"),
                output=None,
                usage=None,
                error=job_data.get("error", "Unknown error"),
            )

    async def cancel_job(self, job_id: str) -> bool:
        """Cancel research job (immediate execution, cannot cancel)."""
        if job_id in self.jobs:
            if self.jobs[job_id]["status"] == "processing":
                self.jobs[job_id]["status"] = "cancelled"
                return True
        return False

    def _determine_agent_count(self, request: ResearchRequest) -> int:
        """Determine number of parallel agents based on query complexity and budget.

        Heuristic: longer/more complex prompts get more agents, capped by budget.
        Range: 4-16 agents.
        """
        if request.agent_count is not None:
            return max(4, min(16, request.agent_count))

        # Complexity heuristic based on prompt characteristics
        prompt = request.prompt
        word_count = len(prompt.split())
        question_marks = prompt.count("?")
        has_comparison = any(w in prompt.lower() for w in ["compare", "contrast", "versus", "difference"])
        has_multi_aspect = any(w in prompt.lower() for w in ["aspects", "dimensions", "factors", "perspectives"])

        # Base: 4 agents
        agent_count = 4
        if word_count > 50:
            agent_count += 2
        if word_count > 100:
            agent_count += 2
        if question_marks > 2:
            agent_count += 2
        if has_comparison or has_multi_aspect:
            agent_count += 2

        # Cap by budget (each agent costs roughly $0.10-0.50)
        if request.per_agent_budget and request.per_agent_budget < 0.05:
            agent_count = min(agent_count, 4)

        return max(4, min(16, agent_count))

    async def _execute_multi_agent_research(self, job_id: str) -> None:
        """Execute multi-agent research via client-side parallel fan-out.

        Integrates with SubagentRuntime and CircuitBreaker for bounded
        fan-out with per-agent budget isolation and shared trace IDs.

        Splits the query into N sub-queries, runs them in parallel using
        the SubagentRuntime, and synthesises results with per-agent attribution.
        """
        import uuid

        from deepr.agents.contract import (
            AgentBudget,
            AgentIdentity,
            AgentResult,
            AgentRole,
            AgentStatus,
            require_generic_subagent_execution,
        )
        from deepr.agents.runtime import FanOutConfig, SubagentRuntime

        require_generic_subagent_execution()

        job_data = self.jobs[job_id]
        request = job_data["request"]

        # Use single-agent model for individual completions
        single_model = "grok-4.20-0309-reasoning"

        agent_count = self._determine_agent_count(request)

        # Calculate total budget: (budget * 0.8) / agent_count with 20% synthesis reserve
        total_budget = request.per_agent_budget * agent_count if request.per_agent_budget else 5.0

        # Create root identity for trace correlation (shared across all agents)
        trace_id = request.trace_id or uuid.uuid4().hex[:16]
        root_identity = AgentIdentity(
            role=AgentRole.PLANNER,
            trace_id=trace_id,
            name=f"grok-multi-agent-{job_id[:8]}",
        )

        # Configure fan-out with circuit breaker
        fan_out_config = FanOutConfig(
            max_concurrent=min(agent_count, 16),
            operation_budget=total_budget,
            failure_rate_threshold=0.5,
            synthesis_reserve_fraction=0.2,
        )
        runtime = SubagentRuntime(config=fan_out_config)

        # Generate sub-queries (fan-out perspectives)
        sub_queries = self._generate_sub_queries(request.prompt, agent_count)

        async def _agent_factory(query: str, budget: AgentBudget, identity: AgentIdentity) -> AgentResult:
            """Factory that creates and runs a worker agent."""
            messages = [
                {
                    "role": "system",
                    "content": (
                        request.system_message
                        or "You are a research agent. Provide thorough analysis with evidence and citations."
                    )
                    + f"\n\nYou are one of {agent_count} agents working on different aspects of the same query.",
                },
                {"role": "user", "content": query},
            ]

            # Pre-flight budget check. Estimate cost from prompt size + a
            # bounded completion budget at this model's price, then refuse
            # the spend if the per-agent budget can't cover the worst case.
            # Without this check AgentBudget.record() only accumulates after
            # the API call has already happened, so a small per_agent_budget
            # does nothing to stop multi-call provider spend amplification.
            prompt_chars = sum(len(m["content"]) for m in messages)
            est_input_tokens = max(prompt_chars // 4, 1)
            # Reasoning models on the multi-agent path emit unbounded
            # reasoning tokens (billed as output). A 2048-token worst
            # case lets a single agent blow past the per-agent budget
            # by 5-10x before AgentBudget.record catches up. Use the
            # model's max-output token ceiling (~16K) when estimating
            # so the pre-flight reflects reality.
            est_output_tokens = 16384
            est_cost = self._calculate_cost(est_input_tokens, est_output_tokens, single_model)
            allowed, reason = budget.check(est_cost)
            if not allowed:
                return AgentResult(
                    agent_id=identity.agent_id,
                    trace_id=identity.trace_id,
                    output=f"Agent skipped: {reason}",
                    cost=0.0,
                    status=AgentStatus.BUDGET_EXCEEDED,
                    metadata={"estimated_cost": est_cost},
                )

            try:
                response = await self.client.chat.completions.create(
                    model=single_model,
                    messages=messages,  # type: ignore[arg-type]  # plain dicts; SDK wants typed message params
                    temperature=request.temperature if request.temperature is not None else 0.7,
                )
                content = response.choices[0].message.content or ""
                usage = response.usage
                prompt_tokens = usage.prompt_tokens if usage else 0
                completion_tokens = usage.completion_tokens if usage else 0
                cached_input_tokens = get_usage_detail_int(usage, "prompt_tokens_details", "cached_tokens")
                reasoning_tokens = get_usage_detail_int(usage, "completion_tokens_details", "reasoning_tokens")
                cost = self._calculate_cost(
                    prompt_tokens,
                    completion_tokens,
                    single_model,
                    reasoning_tokens,
                    cached_input_tokens=cached_input_tokens,
                )
                budget.record(cost)

                return AgentResult(
                    agent_id=identity.agent_id,
                    trace_id=identity.trace_id,
                    output=content,
                    cost=cost,
                    status=AgentStatus.SUCCESS if cost <= budget.max_cost else AgentStatus.BUDGET_EXCEEDED,
                    metadata={
                        "tokens_input": prompt_tokens,
                        "tokens_output": completion_tokens,
                    },
                )
            except Exception as e:
                return AgentResult(
                    agent_id=identity.agent_id,
                    trace_id=identity.trace_id,
                    output=f"Agent failed: {e}",
                    cost=budget.cost_accumulated,
                    status=AgentStatus.FAILED,
                    metadata={"error": str(e)},
                )

        try:
            # Execute fan-out via SubagentRuntime (handles circuit breaker + concurrency)
            fan_out_result = await runtime.fan_out(
                queries=sub_queries,
                agent_factory=_agent_factory,
                planner_identity=root_identity,
                operation_budget=total_budget,
            )

            # Collect successful agent outputs for synthesis
            agent_outputs = [r.output for r in fan_out_result.results if r.status == AgentStatus.SUCCESS]

            # Refuse synthesis if the operation budget has already been
            # consumed by the worker fan-out. Otherwise an exhausted budget
            # would still pay for one more provider call here.
            synthesis_reserve = total_budget * fan_out_config.synthesis_reserve_fraction
            remaining = max(0.0, total_budget - fan_out_result.total_cost)
            if remaining < synthesis_reserve:
                synthesis: dict[str, Any] = {
                    "content": "Synthesis skipped: operation budget exhausted by worker fan-out.",
                    "cost": 0.0,
                    "tokens_input": 0,
                    "tokens_output": 0,
                }
            else:
                # Synthesise results into single output with per-agent attribution
                synthesis = await self._synthesise_multi_agent(request.prompt, agent_outputs, single_model)
            total_cost = fan_out_result.total_cost + float(synthesis.get("cost", 0.0))

            total_input = sum(r.metadata.get("tokens_input", 0) for r in fan_out_result.results)
            total_output = sum(r.metadata.get("tokens_output", 0) for r in fan_out_result.results)
            total_input += synthesis.get("tokens_input", 0)
            total_output += synthesis.get("tokens_output", 0)

            # Build per-agent attribution
            agent_attribution = [
                {
                    "agent_id": r.agent_id,
                    "trace_id": r.trace_id,
                    "status": r.status.value,
                    "cost": r.cost,
                }
                for r in fan_out_result.results
            ]

            self.jobs[job_id].update(
                {
                    "status": "completed",
                    "content": synthesis.get("content", ""),
                    "cost": total_cost,
                    "completed_at": datetime.now(UTC),
                    "agent_count": len(fan_out_result.results),
                    "agent_attribution": agent_attribution,
                    "trace_id": trace_id,
                    "circuit_breaker_tripped": fan_out_result.circuit_breaker_tripped,
                    "usage": type(
                        "Usage",
                        (),
                        {
                            "prompt_tokens": total_input,
                            "completion_tokens": total_output,
                            "total_tokens": total_input + total_output,
                        },
                    )(),
                }
            )

        except Exception as e:
            self.jobs[job_id].update(
                {
                    "status": "failed",
                    "error": f"Multi-agent orchestration failed: {e}",
                    "completed_at": datetime.now(UTC),
                }
            )
            raise

    def _generate_sub_queries(self, prompt: str, agent_count: int) -> list[str]:
        """Split a research prompt into agent-specific sub-queries.

        Each agent gets the full context but a different analytical focus.
        """
        perspectives = [
            "Focus on factual claims, data points, and primary sources.",
            "Focus on historical context, trends, and how this has evolved over time.",
            "Focus on counterarguments, risks, limitations, and alternative viewpoints.",
            "Focus on practical implications, applications, and actionable insights.",
            "Focus on technical details, mechanisms, and implementation specifics.",
            "Focus on comparative analysis with related topics or competitors.",
            "Focus on expert opinions, consensus views, and areas of debate.",
            "Focus on recent developments, breaking news, and emerging trends.",
            "Focus on quantitative data, statistics, and measurable outcomes.",
            "Focus on stakeholder perspectives and impact on different groups.",
            "Focus on regulatory, legal, and compliance aspects.",
            "Focus on economic and financial implications.",
            "Focus on ethical considerations and societal impact.",
            "Focus on future outlook, predictions, and potential scenarios.",
            "Focus on methodology, evidence quality, and research design.",
            "Focus on cross-domain connections and interdisciplinary insights.",
        ]

        sub_queries = []
        for i in range(agent_count):
            perspective = perspectives[i % len(perspectives)]
            sub_queries.append(f"{prompt}\n\n[Research Directive: {perspective}]")
        return sub_queries

    async def _synthesise_multi_agent(
        self, original_query: str, agent_outputs: list[str], model: str
    ) -> dict[str, Any]:
        """Synthesise outputs from multiple agents into a unified report."""
        from deepr.agents.contract import require_generic_subagent_execution

        require_generic_subagent_execution()
        if not agent_outputs:
            return {"content": "No agent outputs to synthesise.", "cost": 0.0, "tokens_input": 0, "tokens_output": 0}

        parts = "\n\n---\n\n".join(
            f"**Agent {i + 1} findings:**\n{output[:2000]}" for i, output in enumerate(agent_outputs)
        )

        synth_prompt = (
            f"You are synthesising research from {len(agent_outputs)} parallel research agents.\n\n"
            f"Original query: {original_query}\n\n"
            f"Agent findings:\n{parts}\n\n"
            f"Create a comprehensive, unified research report that:\n"
            f"1. Integrates the best insights from all agents\n"
            f"2. Resolves any contradictions between agents\n"
            f"3. Identifies areas of agreement and disagreement\n"
            f"4. Provides a clear, structured final answer\n"
        )

        try:
            response = await self.client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": "Synthesise multi-agent research into a unified report."},
                    {"role": "user", "content": synth_prompt[:12000]},
                ],
                temperature=0.3,
            )
            content = response.choices[0].message.content or ""
            usage = response.usage
            prompt_tokens = usage.prompt_tokens if usage else 0
            completion_tokens = usage.completion_tokens if usage else 0
            cached_input_tokens = get_usage_detail_int(usage, "prompt_tokens_details", "cached_tokens")
            reasoning_tokens = get_usage_detail_int(usage, "completion_tokens_details", "reasoning_tokens")
            cost = self._calculate_cost(
                prompt_tokens,
                completion_tokens,
                model,
                reasoning_tokens,
                cached_input_tokens=cached_input_tokens,
            )
            return {
                "content": content,
                "cost": cost,
                "tokens_input": prompt_tokens,
                "tokens_output": completion_tokens,
            }
        except Exception as e:
            # Fallback: concatenate agent outputs
            return {
                "content": f"Synthesis failed ({e}). Raw agent outputs:\n\n{parts}",
                "cost": 0.0,
                "tokens_input": 0,
                "tokens_output": 0,
            }

    def _calculate_cost(
        self,
        prompt_tokens: int,
        completion_tokens: int,
        model: str,
        reasoning_tokens: int = 0,
        *,
        cached_input_tokens: int = 0,
    ) -> float:
        """Calculate cost for Grok models including reasoning tokens."""
        normalized_prompt_tokens = max(prompt_tokens, 0)
        normalized_cached_tokens = min(max(cached_input_tokens, 0), normalized_prompt_tokens)
        non_cached_prompt_tokens = normalized_prompt_tokens - normalized_cached_tokens

        # Resolve actual-usage rates at settlement time. Constructor snapshots
        # expose base prices for status output, but cannot price xAI's inclusive
        # 200K long-context boundary.
        from .registry_pricing import get_cached_input_pricing, get_resolved_token_pricing

        prices = get_resolved_token_pricing(model, input_tokens=normalized_prompt_tokens, provider=self.provider_key)
        cached_input_rate: float | None = None
        if prices is not None:
            cached_input_rate = get_cached_input_pricing(
                model, input_tokens=normalized_prompt_tokens, provider=self.provider_key
            )
        elif model in self.pricing:
            local_rates = self.pricing[model]
            prices = {"input": local_rates["input"], "output": local_rates["output"]}
            cached_input_rate = local_rates.get("cached_input")
        else:
            raise ValueError(
                f"No registry pricing for model {model!r}; unknown models cannot be billed at o4-mini rates"
            )
        if cached_input_rate is None:
            cached_input_rate = prices["input"]

        input_cost = (non_cached_prompt_tokens / 1_000_000) * prices["input"]
        cached_input_cost = (normalized_cached_tokens / 1_000_000) * cached_input_rate

        # Output cost (completion plus reasoning tokens).
        # Reasoning tokens are billed as output tokens.
        total_output_tokens = max(completion_tokens, 0) + max(reasoning_tokens, 0)
        output_cost = (total_output_tokens / 1_000_000) * prices["output"]

        return input_cost + cached_input_cost + output_cost

    async def _upload_document_accounted(self, file_path: str, purpose: str = "assistants") -> str:
        """
        Upload document to Grok collections.

        Document collections are not currently supported by this provider.
        Signature matches the base ``DeepResearchProvider`` contract.
        """
        raise NotImplementedError("Grok document upload not yet implemented")

    async def _create_vector_store_accounted(self, name: str, file_ids: list[str]) -> VectorStore:
        """
        Create Grok collection for document storage.

        Document collections are not currently supported by this provider.
        Signature matches the base ``DeepResearchProvider`` contract.
        """
        raise NotImplementedError("Grok vector store not yet implemented")

    async def delete_vector_store(self, store_id: str) -> bool:
        """Delete Grok collection."""
        raise NotImplementedError("Grok vector store not yet implemented")

    async def list_vector_stores(self, limit: int = 100) -> list[VectorStore]:
        """List Grok collections."""
        raise NotImplementedError("Grok vector store not yet implemented")

    async def wait_for_vector_store(self, vector_store_id: str, timeout: int = 900, poll_interval: float = 2.0) -> bool:
        """Wait for Grok collection to be ready."""
        raise NotImplementedError("Grok vector store not yet implemented")


# Grok's Capabilities (March 2026):
#
# 1. Grok 4.20 Flagship (grok-4.20-0309-reasoning/non-reasoning)
#    - Lowest hallucination rate, strict prompt adherence
#    - Full agentic tool calling, native vision
#    - $1.25/$2.50 per MTok (input/output), 1M context, 607 RPM
#
# 2. Grok 4.20 Multi-Agent (grok-4.20-multi-agent-0309)
#    - 4 or 16 parallel agents for deep research
#    - Server-side orchestration via Responses API
#    - Same pricing as flagship ($1.25/$2.50 per MTok)
#
# 3. Grok 4.1 Fast Budget (grok-4-1-fast-reasoning/non-reasoning)
#    - $0.20/$0.50 per MTok, cheapest option
#    - 2M context, good for high-volume factual tasks
#
# 4. Server-Side Tools (autonomous execution)
#    - web_search: Internet search + page browsing
#    - x_search: X posts, users, threads
#    - code_interpreter: Python sandbox
#    - collections_search: Uploaded docs/RAG
#
# 5. Cost Structure
#    - Token-based pricing
#    - Tool invocation costs ($10/1k calls for search/code)
#    - Reasoning tokens count as output tokens
#
# Unsupported params: logprobs (ignored on 4.20),
# presence_penalty/frequency_penalty/stop (reasoning models)
