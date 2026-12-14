"""Google Gemini provider implementation for Deep Research.

This provider supports two modes:
1. Deep Research Agent (Interactions API) - autonomous multi-step research with
   web search, citations, and structured reports. Equivalent to OpenAI's
   o3-deep-research. Uses background async jobs.
2. Regular generation (generate_content) - standard Gemini calls with thinking,
   Google Search grounding, and structured output. Used for expert chat,
   synthesis, and other non-research tasks.
"""

from __future__ import annotations

import asyncio
import logging
import os
from contextlib import suppress
from datetime import UTC, datetime
from enum import Enum
from types import SimpleNamespace
from typing import Any, cast

_GENAI_IMPORT_ERROR: Exception | None
try:
    from google import genai
    from google.genai import types
    from google.genai.errors import APIError as GenaiAPIError
except Exception as exc:  # pragma: no cover - depends on optional SDK state
    genai = None  # type: ignore[assignment]
    types = None  # type: ignore[assignment]
    GenaiAPIError = Exception  # type: ignore[assignment,misc]
    _GENAI_IMPORT_ERROR = exc
else:
    _GENAI_IMPORT_ERROR = None

from .base import (
    DeepResearchProvider,
    ProviderError,
    ResearchRequest,
    ResearchResponse,
    UsageStats,
    VectorStore,
    coerce_usage_int,
)
from .dispatch_authority import default_paid_endpoint
from .registry import MODEL_CAPABILITIES, ModelCapability, get_token_pricing

# Suppress experimental API warning for Interactions API.
if genai is not None:
    with suppress(ImportError, AttributeError):
        import google.genai.client as _genai_client

        cast(Any, _genai_client)._interactions_experimental_warned = True

logger = logging.getLogger(__name__)

# Current Interactions agents and text models. Older ids stay in the registry
# for settlement and are rejected before a provider call.
DEEP_RESEARCH_AGENT = "deep-research-max-preview-04-2026"
GEMINI_FLAGSHIP = "gemini-4-carbon"
GEMINI_DEFAULT = "gemini-3.8-flash"
GEMINI_BUDGET = "gemini-3.5-flash-lite"


class _FallbackThinkingConfig:
    """Minimal ThinkingConfig-compatible container for tests and degraded mode."""

    def __init__(self, **kwargs: Any) -> None:
        for key, value in kwargs.items():
            setattr(self, key, value)


class _FallbackThinkingLevel(str, Enum):
    """Thinking-level values used only when the optional SDK is unavailable."""

    MINIMAL = "MINIMAL"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class _FallbackGenerateContentConfig(dict[str, Any]):
    """Minimal GenerateContentConfig-compatible mapping for degraded mode."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)

    def model_dump(self, *, mode: str = "json", exclude_none: bool = True) -> dict[str, Any]:
        del mode
        out: dict[str, Any] = {}
        for key, value in self.items():
            if exclude_none and value is None:
                continue
            out[key] = vars(value) if isinstance(value, _FallbackThinkingConfig) else value
        return out


class _UnavailableGeminiClient:
    """Client shim that fails with a clear error when SDK is unavailable."""

    def __init__(self) -> None:
        def _unavailable(*_args: Any, **_kwargs: Any) -> Any:
            raise ImportError(
                "Gemini provider requires a compatible google-genai installation. "
                "Install with: pip install google-genai"
            ) from _GENAI_IMPORT_ERROR

        self.models = SimpleNamespace(
            generate_content=_unavailable,
            generate_content_stream=_unavailable,
        )
        self.interactions = SimpleNamespace(
            create=_unavailable,
            get=_unavailable,
        )
        self.files = SimpleNamespace(
            delete=_unavailable,
            get=_unavailable,
            upload=_unavailable,
        )
        self.file_search_stores = SimpleNamespace(
            create=_unavailable,
            upload_to_file_search_store=_unavailable,
            delete=_unavailable,
            documents=SimpleNamespace(
                list=_unavailable,
                delete=_unavailable,
            ),
        )


if types is None:
    types = SimpleNamespace(
        ThinkingConfig=_FallbackThinkingConfig,
        ThinkingLevel=_FallbackThinkingLevel,
        GenerateContentConfig=_FallbackGenerateContentConfig,
    )


def _is_deep_research_model(model: str) -> bool:
    """Check if a model string refers to the Deep Research Agent."""
    return "deep-research" in model or model == DEEP_RESEARCH_AGENT


_GEMINI_4_MODELS = frozenset({"gemini-4-carbon", "gemini-4-neon", "gemini-4-hydrogen", "gemini-4-argon"})
_GEMINI_3_THINKING_MODELS = frozenset({"gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite"})


class GeminiProvider(DeepResearchProvider):
    """Google Gemini implementation of the Deep Research provider.

    Supports dual-mode operation:
    - Deep Research Agent via Interactions API (background async)
    - Regular Gemini models via generate_content (synchronous streaming)
    """

    provider_key = "gemini"
    _THINKING_LEVEL_MODELS = _GEMINI_4_MODELS | _GEMINI_3_THINKING_MODELS

    def __init__(
        self,
        api_key: str | None = None,
        model_mappings: dict[str, str] | None = None,
    ):
        """
        Initialize Gemini provider.

        Args:
            api_key: Google Gemini API key (defaults to GEMINI_API_KEY env var)
            model_mappings: Custom model name mappings (optional)
        """
        if api_key in ("***", ""):
            api_key = None
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not self.api_key:
            raise ValueError("Gemini API key is required (set GEMINI_API_KEY)")

        self._paid_endpoint = default_paid_endpoint(self.provider_key)

        # Initialize real client when SDK is available, otherwise keep a safe
        # unavailable-client shim so unit tests can patch client behavior.
        if genai is not None:
            self.client = genai.Client(
                vertexai=False,
                api_key=self.api_key,
                http_options={
                    "api_version": "v1beta",
                    "base_url": self._paid_endpoint,
                    "retry_options": {"attempts": 1},
                    "client_args": {"trust_env": False, "follow_redirects": False},
                    "async_client_args": {"trust_env": False, "follow_redirects": False},
                },
            )
        else:
            self.client = _UnavailableGeminiClient()

        self._model_contracts = {
            capability.model: capability
            for capability in MODEL_CAPABILITIES.values()
            if capability.provider == "gemini"
        }

        # Canonical model coverage is derived from the registry so dispatch
        # cannot drift from admission and settlement. Deprecated contracts
        # remain available for historical cost records but are not dispatchable.
        default_model_mappings = {
            capability.model: capability.model
            for capability in self._model_contracts.values()
            if not capability.selection_blocked
        }
        default_model_mappings.update(
            {
                "gemini-3.1-pro": GEMINI_FLAGSHIP,
                "gemini-pro": GEMINI_FLAGSHIP,
                "gemini-flash": GEMINI_DEFAULT,
                "gemini-flash-lite": GEMINI_BUDGET,
                # Deep Research Agent
                "gemini-deep-research": DEEP_RESEARCH_AGENT,
                "deep-research": DEEP_RESEARCH_AGENT,
            }
        )
        self.model_mappings = model_mappings or default_model_mappings

        # This compatibility view is registry-derived. Cost calculation below
        # resolves the same typed contract directly and fails closed if absent.
        self.pricing = {
            capability.model: get_token_pricing(capability.model)
            for capability in self._model_contracts.values()
            if capability.input_cost_per_1m > 0
        }

        # Estimated cost per deep research job (varies by search query count)
        # Deep Research Max is about $3-7 per task. Reserve the middle of that range.
        self.deep_research_cost_estimate = 5.00

        # Job tracking for regular (synchronous) research
        self.jobs: dict[str, dict[str, Any]] = {}

        # Deep research interaction tracking
        self._deep_research_jobs: dict[str, dict[str, Any]] = {}

    def get_model_name(self, model_key: str) -> str:
        """Map generic model key to Gemini model name."""
        return str(self.model_mappings.get(model_key, model_key))

    def _require_model_contract(self, model: str) -> ModelCapability:
        """Return an active Gemini model contract or fail before metered work."""
        capability = self._model_contracts.get(model)
        if capability is None:
            raise ProviderError(
                message=f"Gemini model contract is unavailable for {model!r}",
                provider="gemini",
                category="configuration",
                retryable=False,
            )
        if capability.selection_blocked:
            successor = f"; use {capability.successor.split('/', 1)[-1]!r}" if capability.successor else ""
            message = (
                f"{capability.access_note} Dispatch blocked until account eligibility is proven."
                if capability.access_note
                else f"Gemini model {model!r} is deprecated{successor}"
            )
            raise ProviderError(message=message, provider="gemini", category="configuration", retryable=False)
        return capability

    def _calculate_cost(
        self,
        input_tokens: int,
        output_tokens: int,
        model: str,
        *,
        cached_input_tokens: int = 0,
    ) -> float:
        """Calculate token cost using canonical registry rates and tiers.

        Retired contracts still settle. Unknown ids fail closed. New work is
        refused earlier by ``_require_model_contract``.
        """
        resolved_model = self.get_model_name(model)
        capability = self._model_contracts.get(resolved_model)
        if capability is None:
            raise ProviderError(
                message=f"Gemini model contract is unavailable for {resolved_model!r}",
                provider="gemini",
                category="configuration",
                retryable=False,
            )
        if _is_deep_research_model(capability.model):
            if capability.selection_blocked:
                return capability.cost_per_query
            return self.deep_research_cost_estimate

        return UsageStats.calculate_cost_with_cached_input(
            input_tokens,
            output_tokens,
            capability.model,
            cached_input_tokens=cached_input_tokens,
        )

    def _get_thinking_config(self, model: str, complexity: str = "medium") -> types.ThinkingConfig | None:
        """Get thinking configuration based on model and task complexity."""
        if model in _GEMINI_4_MODELS:
            # Gemini 4 models reject minimal. Easy work uses low.
            return types.ThinkingConfig(
                thinking_level={"easy": types.ThinkingLevel.LOW, "hard": types.ThinkingLevel.HIGH}.get(
                    complexity, types.ThinkingLevel.MEDIUM
                )
            )

        if model in {"gemini-3.8-flash", "gemini-3.6-flash"}:
            return types.ThinkingConfig(
                thinking_level=types.ThinkingLevel.HIGH if complexity == "hard" else types.ThinkingLevel.MEDIUM
            )

        if model == "gemini-3.5-flash-lite":
            # Flash-Lite has no minimal level.
            return types.ThinkingConfig(
                thinking_level={"easy": types.ThinkingLevel.LOW, "hard": types.ThinkingLevel.HIGH}.get(
                    complexity, types.ThinkingLevel.MEDIUM
                )
            )

        if "3.1-pro" in model:
            return types.ThinkingConfig(
                thinking_budget={"easy": 1024, "hard": 24576}.get(complexity, -1), include_thoughts=True
            )

        if "2.5-flash" in model and "lite" not in model:
            return types.ThinkingConfig(
                thinking_budget={"easy": 0, "hard": 24576}.get(complexity, -1), include_thoughts=(complexity != "easy")
            )

        if "2.5-pro" in model or ("3-pro" in model and "3.1" not in model):
            return types.ThinkingConfig(thinking_budget=-1, include_thoughts=True)

        if "flash-lite" in model and complexity == "hard":
            return types.ThinkingConfig(thinking_budget=8192, include_thoughts=True)

        return None

    # =========================================================================
    # Submit research - dispatches to deep research or regular mode
    # =========================================================================

    async def _submit_research_impl(self, request: ResearchRequest) -> str:
        """
        Submit research job to Gemini.

        Routes to the Deep Research Agent (Interactions API) for deep-research
        models, or to regular generate_content for standard Gemini models.
        """
        model = self.get_model_name(request.model)
        self._require_model_contract(model)

        if _is_deep_research_model(model):
            return await self._submit_deep_research(request)
        else:
            return await self._submit_regular_research(request)

    async def _submit_deep_research(self, request: ResearchRequest) -> str:
        """
        Submit deep research via the Gemini Interactions API.

        This is a background async job - returns an interaction ID immediately.
        Poll with get_status() to check for completion.
        """
        # Build prompt combining system message and user prompt
        prompt_parts = []
        if request.system_message:
            prompt_parts.append(request.system_message)
        prompt_parts.append(request.prompt)
        prompt = "\n\n".join(prompt_parts)

        # Build tools list for file grounding
        tools: list[dict[str, Any]] = []
        file_store_name = None

        if request.document_ids:
            file_store_name = await self._create_file_search_store(
                name=f"deepr-research-{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}",
                file_ids=request.document_ids,
            )
            if file_store_name:
                tools.append({"type": "file_search", "file_search_store_names": [file_store_name]})

        create_kwargs: dict[str, Any] = {
            "input": prompt,
            "agent": DEEP_RESEARCH_AGENT,
            "background": True,
        }
        if tools:
            create_kwargs["tools"] = tools

        try:
            # Interactions creation has no documented idempotency token. Do not
            # retry an ambiguous POST at this layer; the caller conservatively
            # settles its maximum reservation when the outcome is unknown.
            interaction = await asyncio.to_thread(self._create_interaction, create_kwargs)
        except GenaiAPIError as exc:
            if file_store_name:
                await self._cleanup_file_search_store(file_store_name)
            raise ProviderError(
                message=f"Failed to start deep research: {exc}",
                provider="gemini",
                original_error=exc,
            ) from exc

        interaction_id = interaction.id
        self._deep_research_jobs[interaction_id] = {
            "status": "in_progress",
            "created_at": datetime.now(UTC),
            "model": DEEP_RESEARCH_AGENT,
            "file_store_name": file_store_name,
            "request": request,
        }
        logger.info("Gemini deep research started: %s", interaction_id)
        return str(interaction_id)

    def _create_interaction(self, create_kwargs: dict[str, Any]) -> Any:
        """Call the synchronous overloaded Interactions create method."""
        return self.client.interactions.create(**create_kwargs)

    async def _submit_regular_research(self, request: ResearchRequest) -> str:
        """Submit regular (non-deep-research) job using generate_content."""
        import uuid

        job_id = f"gemini-{uuid.uuid4().hex[:16]}"

        self.jobs[job_id] = {
            "status": "queued",
            "request": request,
            "created_at": datetime.now(UTC),
            "model": self.get_model_name(request.model),
        }

        await self._execute_regular_research(job_id)
        return job_id

    async def _execute_regular_research(self, job_id: str) -> None:
        """Execute regular research task with generate_content streaming."""
        job_data = self.jobs[job_id]
        request = job_data["request"]
        job_data["status"] = "in_progress"
        try:
            model = job_data["model"]

            prompt_length = len(request.prompt)
            if prompt_length < 200:
                complexity = "easy"
            elif prompt_length > 1000 or "analyze" in request.prompt.lower() or "research" in request.prompt.lower():
                complexity = "hard"
            else:
                complexity = "medium"

            config_params: dict[str, Any] = {}
            config_params["max_output_tokens"] = request.max_output_tokens

            thinking_config = self._get_thinking_config(model, complexity)
            if thinking_config:
                config_params["thinking_config"] = thinking_config

            if request.system_message:
                config_params["system_instruction"] = request.system_message

            if request.temperature is not None and model not in self._THINKING_LEVEL_MODELS:
                config_params["temperature"] = request.temperature

            enable_search = any(tool.type in ("web_search_preview", "google_search") for tool in request.tools)
            if enable_search:
                config_params["tools"] = [{"google_search": {}}]

            if request.metadata and request.metadata.get("structured_output"):
                schema = request.metadata.get("response_schema")
                if schema:
                    config_params["response_mime_type"] = "application/json"
                    config_params["response_schema"] = schema

            contents = [request.prompt]

            if request.document_ids:
                for doc_id in request.document_ids:
                    file_obj = await asyncio.to_thread(self.client.files.get, name=doc_id)
                    contents.insert(0, file_obj)

            config = types.GenerateContentConfig(**config_params) if config_params else None

            from deepr.services.research_bounds import validate_provider_payload_bytes

            serialized_config = config.model_dump(mode="json", exclude_none=True) if config is not None else None
            validate_provider_payload_bytes(
                {"model": model, "contents": [request.prompt], "config": serialized_config},
                request.max_request_bytes,
            )

            response_parts, thought_parts, last_usage = await asyncio.to_thread(
                self._consume_regular_stream,
                model=model,
                contents=contents,
                config=config,
            )

            full_response = "".join(response_parts)
            thoughts_summary = "".join(thought_parts) if thought_parts else None

            if last_usage is not None:
                prompt_tokens = coerce_usage_int(getattr(last_usage, "prompt_token_count", 0))
                cached_input_tokens = min(
                    coerce_usage_int(getattr(last_usage, "cached_content_token_count", 0)),
                    prompt_tokens,
                )
                candidates_tokens = coerce_usage_int(getattr(last_usage, "candidates_token_count", 0))
                thoughts_tokens = coerce_usage_int(getattr(last_usage, "thoughts_token_count", 0))
                total_tokens = coerce_usage_int(getattr(last_usage, "total_token_count", 0))
                input_tokens = prompt_tokens
                output_tokens = candidates_tokens + thoughts_tokens
                if total_tokens <= 0:
                    total_tokens = input_tokens + output_tokens
            else:
                input_tokens = len(request.prompt) // 4
                cached_input_tokens = 0
                output_tokens = len(full_response) // 4
                total_tokens = input_tokens + output_tokens

            job_data.update(
                {
                    "status": "completed",
                    "completed_at": datetime.now(UTC),
                    "output": full_response,
                    "thoughts": thoughts_summary,
                    "usage": {
                        "input_tokens": int(input_tokens),
                        "cached_input_tokens": int(cached_input_tokens),
                        "output_tokens": int(output_tokens),
                        "total_tokens": int(total_tokens),
                    },
                }
            )
        except GenaiAPIError as exc:
            # The API has no documented idempotency token for this streaming
            # generation call, so an ambiguous paid attempt is never replayed.
            job_data.update({"status": "failed", "error": str(exc), "completed_at": datetime.now(UTC)})
        except Exception as exc:
            job_data.update({"status": "failed", "error": str(exc), "completed_at": datetime.now(UTC)})

    def _consume_regular_stream(
        self,
        *,
        model: str,
        contents: list[Any],
        config: Any,
    ) -> tuple[list[str], list[str], Any]:
        """Create and consume one synchronous Gemini stream off the event loop."""
        kwargs: dict[str, Any] = {"model": model, "contents": contents}
        if config is not None:
            kwargs["config"] = config
        response_parts: list[str] = []
        thought_parts: list[str] = []
        last_usage: Any = None
        for chunk in self.client.models.generate_content_stream(**kwargs):
            if hasattr(chunk, "candidates") and chunk.candidates:
                candidate = chunk.candidates[0]
                if hasattr(candidate, "content") and candidate.content:
                    for part in candidate.content.parts or []:
                        if hasattr(part, "text") and part.text:
                            target = thought_parts if getattr(part, "thought", False) else response_parts
                            target.append(part.text)
            chunk_usage = getattr(chunk, "usage_metadata", None)
            if chunk_usage is not None:
                last_usage = chunk_usage
        return response_parts, thought_parts, last_usage

    # =========================================================================
    # Get status - handles both deep research and regular jobs
    # =========================================================================

    async def get_status(self, job_id: str) -> ResearchResponse:
        """Get research job status. Handles deep research and regular jobs."""
        # Deep research jobs are tracked by interaction ID
        if job_id in self._deep_research_jobs:
            return await self._get_deep_research_status(job_id)

        # Regular jobs tracked in self.jobs
        if job_id in self.jobs:
            return self._get_regular_job_status(job_id)

        raise ProviderError(message=f"Job {job_id} not found", provider="gemini")

    async def _get_deep_research_status(self, interaction_id: str) -> ResearchResponse:
        """Poll the Interactions API for deep research job status."""
        job_data = self._deep_research_jobs[interaction_id]

        # If already completed/failed, return cached result
        if job_data["status"] in ("completed", "failed"):
            return self._build_deep_research_response(interaction_id, job_data)

        try:
            interaction = await asyncio.to_thread(self.client.interactions.get, interaction_id)

            if interaction.status == "completed":
                # Extract content from outputs
                content = self._extract_interaction_content(interaction)
                citations = self._extract_interaction_citations(interaction)
                search_count = self._extract_search_query_count(interaction)

                job_data.update(
                    {
                        "status": "completed",
                        "completed_at": datetime.now(UTC),
                        "output": content,
                        "citations": citations,
                        "search_queries_count": search_count,
                    }
                )

                # Cleanup file search store
                file_store = job_data.get("file_store_name")
                if file_store:
                    await self._cleanup_file_search_store(file_store)

            elif interaction.status == "failed":
                error_msg = getattr(interaction, "error", "Deep research failed")
                job_data.update(
                    {
                        "status": "failed",
                        "error": str(error_msg),
                        "completed_at": datetime.now(UTC),
                    }
                )

                file_store = job_data.get("file_store_name")
                if file_store:
                    await self._cleanup_file_search_store(file_store)

            # else: still pending/in_progress

        except Exception as e:
            # Whitelist transient errors - anything else (401/403/404,
            # ``not found``) should promote the job to failed so the
            # orchestrator stops polling and cleans up the file_search
            # store (Gemini stores have no TTL). Bare ``except Exception``
            # previously kept ``in_progress`` forever on hard failures,
            # leaking the file store and burning poll budget.
            err_str = str(e).lower()
            transient = any(
                marker in err_str for marker in ("timeout", "timed out", "connection", "503", "504", "temporarily")
            )
            if transient:
                logger.warning(f"Transient error polling deep research {interaction_id}: {e}")
            else:
                logger.error(f"Fatal error polling deep research {interaction_id}: {e}")
                job_data.update(
                    {
                        "status": "failed",
                        "error": f"Polling failed: {e}",
                        "completed_at": datetime.now(UTC),
                    }
                )
                file_store = job_data.get("file_store_name")
                if file_store:
                    try:
                        await self._cleanup_file_search_store(file_store)
                    except Exception:
                        logger.debug("File store cleanup failed during poll-error cleanup")

        return self._build_deep_research_response(interaction_id, job_data)

    def _build_deep_research_response(self, interaction_id: str, job_data: dict[str, Any]) -> ResearchResponse:
        """Build a ResearchResponse from deep research job data."""
        usage = None
        if job_data["status"] == "completed":
            # Deep research doesn't return token counts; estimate cost from search queries
            search_count = job_data.get("search_queries_count", 0)
            # Each search query costs ~$0.035 after Jan 5, 2026
            estimated_cost = max(self.deep_research_cost_estimate, search_count * 0.035)
            usage = UsageStats(cost=estimated_cost)

        output: list[dict[str, Any]] | None = None
        if "output" in job_data:
            output = [{"type": "message", "content": [{"type": "output_text", "text": job_data["output"]}]}]

        return ResearchResponse(
            id=interaction_id,
            status=job_data["status"],
            created_at=job_data.get("created_at"),
            completed_at=job_data.get("completed_at"),
            model=DEEP_RESEARCH_AGENT,
            output=output,
            usage=usage,
            metadata={"citations": job_data.get("citations", [])},
            error=job_data.get("error"),
        )

    def _get_regular_job_status(self, job_id: str) -> ResearchResponse:
        """Get status for a regular (non-deep-research) job."""
        job_data = self.jobs[job_id]

        usage = None
        if "usage" in job_data:
            usage_data = job_data["usage"]
            usage = UsageStats(
                input_tokens=usage_data.get("input_tokens", 0),
                cached_input_tokens=usage_data.get("cached_input_tokens", 0),
                output_tokens=usage_data.get("output_tokens", 0),
                total_tokens=usage_data.get("total_tokens", 0),
                reasoning_tokens=0,
                cost=self._calculate_cost(
                    usage_data.get("input_tokens", 0),
                    usage_data.get("output_tokens", 0),
                    job_data["model"],
                    cached_input_tokens=usage_data.get("cached_input_tokens", 0),
                ),
            )

        output: list[dict[str, Any]] | None = None
        if "output" in job_data:
            output = [{"type": "message", "content": [{"type": "output_text", "text": job_data["output"]}]}]

            if job_data.get("thoughts"):
                output[0]["content"].insert(0, {"type": "reasoning", "text": job_data["thoughts"]})

        return ResearchResponse(
            id=job_id,
            status=job_data["status"],
            created_at=job_data.get("created_at"),
            completed_at=job_data.get("completed_at"),
            model=job_data["model"],
            output=output,
            usage=usage,
            metadata=job_data["request"].metadata if "request" in job_data else None,
            error=job_data.get("error"),
        )

    # =========================================================================
    # Deep Research - content extraction helpers
    # =========================================================================

    def _extract_interaction_content(self, interaction: Any) -> str:
        """Extract text content from a completed deep research interaction."""
        if hasattr(interaction, "outputs") and interaction.outputs:
            text_parts = []
            for output in interaction.outputs:
                if hasattr(output, "text") and output.text:
                    text_parts.append(str(output.text))
            return "\n".join(text_parts) if text_parts else ""
        return ""

    def _extract_interaction_citations(self, interaction: Any) -> list[dict[str, str]]:
        """Extract citation URLs from grounding metadata."""
        citations: list[dict[str, str]] = []
        if not hasattr(interaction, "outputs") or not interaction.outputs:
            return citations

        for output in interaction.outputs:
            metadata = getattr(output, "grounding_metadata", None)
            for chunk in getattr(metadata, "grounding_chunks", None) or ():
                web = getattr(chunk, "web", None)
                if web and (url := getattr(web, "uri", "")):
                    citations.append({"url": url, "title": getattr(web, "title", "")})
        return citations

    def _extract_search_query_count(self, interaction: Any) -> int:
        """Extract the number of web search queries executed."""
        count = 0
        if not hasattr(interaction, "outputs") or not interaction.outputs:
            return count
        for output in interaction.outputs:
            metadata = getattr(output, "grounding_metadata", None)
            count += len(getattr(metadata, "web_search_queries", None) or ())
        return count

    # =========================================================================
    # Deep Research - File Search Store support
    # =========================================================================

    async def _create_file_search_store(self, name: str, file_ids: list[str]) -> str | None:
        """
        Create a File Search Store for deep research grounding.

        Unlike simulated vector stores, this uses Gemini's native
        file_search_stores API for RAG during deep research.

        Args:
            name: Display name for the store
            file_ids: List of file IDs (from upload_document) to include

        Returns:
            Store name for use in tools, or None on failure
        """
        try:
            # Run synchronous SDK calls in thread pool to avoid blocking event loop
            def _create_store() -> str:
                store = self.client.file_search_stores.create(config={"display_name": name})
                store_name = str(store.name)

                for file_id in file_ids:
                    self.client.file_search_stores.upload_to_file_search_store(
                        file=file_id,
                        file_search_store_name=store_name,
                        config={"mime_type": "text/plain"},
                    )
                return store_name

            store_name = await asyncio.to_thread(_create_store)
            logger.info(f"Created file search store: {store_name} with {len(file_ids)} files")
            return store_name

        except GenaiAPIError as e:
            logger.warning(f"Failed to create file search store: {e}")
            return None

    async def _cleanup_file_search_store(self, store_name: str) -> None:
        """
        Delete a File Search Store and its documents.

        Important: Gemini file search stores have no TTL - they persist
        until manually deleted. Always clean up after use.
        """
        try:
            # Run synchronous SDK calls in thread pool to avoid blocking event loop
            def _cleanup_store() -> None:
                # Delete documents first. The installed google-genai stub
                # disagrees with the runtime kwarg name across versions, so the
                # call-arg is pinned with a scoped ignore.
                docs = self.client.file_search_stores.documents.list(file_search_store_name=store_name)  # type: ignore[call-arg]
                for doc in docs:
                    if doc.name:
                        self.client.file_search_stores.documents.delete(name=doc.name)

                # Delete the store itself
                self.client.file_search_stores.delete(name=store_name)

            await asyncio.to_thread(_cleanup_store)
            logger.info(f"Cleaned up file search store: {store_name}")

        except Exception as e:
            # Fire-and-forget cleanup; may fail for many reasons (already
            # deleted, network, auth expiry). Log and continue.
            logger.warning(f"Failed to cleanup file search store {store_name}: {e}")

    @staticmethod
    async def resolve_redirect_url(url: str, timeout: float = 10.0) -> str:
        """Resolve a Google grounding URL through a bounded, validated redirect chain."""
        from deepr.providers.grounding_redirect import resolve_grounding_redirect_url

        return await resolve_grounding_redirect_url(url, timeout=timeout)

    # =========================================================================
    # Adaptive polling interval
    # =========================================================================

    @staticmethod
    def get_poll_interval(elapsed_seconds: float) -> float:
        """
        Get adaptive poll interval based on elapsed time.

        Deep research typically takes 5-20 minutes. Polling strategy:
        - First 60s: every 5s (catch quick completions)
        - 60-300s: every 10s
        - 300s+: every 20s
        """
        if elapsed_seconds < 60:
            return 5.0
        elif elapsed_seconds < 300:
            return 10.0
        else:
            return 20.0

    # =========================================================================
    # Cancel, upload, vector store (existing interface)
    # =========================================================================

    async def cancel_job(self, job_id: str) -> bool:
        """Cancel a research job."""
        # Deep research jobs
        if job_id in self._deep_research_jobs:
            job_data = self._deep_research_jobs[job_id]
            if job_data["status"] in ("queued", "in_progress"):
                job_data["status"] = "cancelled"
                job_data["completed_at"] = datetime.now(UTC)
                # Cleanup file store
                file_store = job_data.get("file_store_name")
                if file_store:
                    await self._cleanup_file_search_store(file_store)
                return True
            return False

        # Regular jobs
        if job_id in self.jobs:
            job_data = self.jobs[job_id]
            if job_data["status"] in ["queued", "in_progress"]:
                job_data["status"] = "cancelled"
                job_data["completed_at"] = datetime.now(UTC)
                return True

        return False

    async def _upload_document_accounted(self, file_path: str, purpose: str = "assistants") -> str:
        """
        Upload document to Gemini File API.

        Supports: PDF, DOCX, TXT, MD, code files, images.
        Files stored for 48 hours, up to 50MB per file.
        """
        try:
            import mimetypes
            import pathlib

            path = pathlib.Path(file_path)

            mime_type, _ = mimetypes.guess_type(str(file_path))

            if file_path.endswith(".md") or file_path.endswith(".markdown"):
                mime_type = "text/markdown"
            elif file_path.endswith(".txt"):
                mime_type = "text/plain"
            elif not mime_type:
                mime_type = "text/plain"

            file_obj = await asyncio.to_thread(
                self.client.files.upload,
                file=path,
                config={"mime_type": mime_type},
            )

            return str(file_obj.name)

        except (OSError, GenaiAPIError) as e:
            raise ProviderError(message=f"Failed to upload document: {e!s}", provider="gemini", original_error=e) from e

    async def delete_document(self, file_id: str) -> bool:
        """Delete an uploaded Gemini file."""
        try:
            await asyncio.to_thread(self.client.files.delete, name=file_id)
            return True
        except GenaiAPIError as e:
            raise ProviderError(message=f"Failed to delete document: {e!s}", provider="gemini", original_error=e) from e

    async def _create_vector_store_accounted(self, name: str, file_ids: list[str]) -> VectorStore:
        """
        Create vector store for file grouping.

        For deep research, prefer _create_file_search_store() which uses
        Gemini's native file_search_stores API. This method maintains
        compatibility with the base class interface.
        """
        import uuid

        vs_id = f"gemini-vs-{uuid.uuid4().hex[:16]}"

        if not hasattr(self, "vector_stores"):
            self.vector_stores: dict[str, dict[str, Any]] = {}

        self.vector_stores[vs_id] = {
            "id": vs_id,
            "name": name,
            "file_ids": file_ids,
            "created_at": datetime.now(UTC),
        }

        return VectorStore(id=vs_id, name=name, file_ids=file_ids)

    async def wait_for_vector_store(self, vector_store_id: str, timeout: int = 900, poll_interval: float = 2.0) -> bool:
        """Wait for vector store ingestion. Gemini processes files immediately."""
        if not hasattr(self, "vector_stores"):
            return False

        if vector_store_id not in self.vector_stores:
            return False

        vs_data = self.vector_stores[vector_store_id]

        try:
            for file_id in vs_data["file_ids"]:
                await asyncio.to_thread(self.client.files.get, name=file_id)
            return True
        except GenaiAPIError:
            return False

    async def list_vector_stores(self, limit: int = 100) -> list[VectorStore]:
        """List all vector stores."""
        if not hasattr(self, "vector_stores"):
            return []

        stores = []
        for vs_data in list(self.vector_stores.values())[:limit]:
            stores.append(VectorStore(id=vs_data["id"], name=vs_data["name"], file_ids=vs_data["file_ids"]))

        return stores

    async def delete_vector_store(self, vector_store_id: str) -> bool:
        """Delete vector store."""
        if not hasattr(self, "vector_stores"):
            return False

        if vector_store_id in self.vector_stores:
            del self.vector_stores[vector_store_id]
            return True

        return False
