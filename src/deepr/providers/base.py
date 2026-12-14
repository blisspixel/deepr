"""Abstract base classes for Deep Research providers."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, cast

from .dispatch_authority import (
    consume_paid_dispatch,
    require_consumed_paid_dispatch,
)

DEFAULT_RESEARCH_MAX_INPUT_TOKENS = 128_000
DEFAULT_RESEARCH_MAX_OUTPUT_TOKENS = 16_000
DEFAULT_RESEARCH_MAX_TOOL_CALLS = 16
DEFAULT_RESEARCH_MAX_PROVIDER_REQUESTS = 3
DEFAULT_RESEARCH_MAX_REQUEST_BYTES = 64 * 1024


@dataclass
class ToolConfig:
    """Configuration for research tools."""

    type: Literal["web_search_preview", "code_interpreter", "file_search", "google_search", "deep_research"]
    vector_store_ids: list[str] | None = None
    container: dict[str, Any] | None = None


@dataclass
class ResearchRequest:
    """Request object for research submission."""

    prompt: str
    model: str
    system_message: str
    tools: list[ToolConfig] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    webhook_url: str | None = None
    document_ids: list[str] | None = None
    temperature: float | None = None
    tool_choice: str = "auto"
    store: bool = True
    background: bool = True
    # GPT-5 specific parameters (Responses API)
    reasoning_effort: Literal["minimal", "low", "medium", "high"] | None = None
    text_verbosity: Literal["low", "medium", "high"] | None = None
    previous_response_id: str | None = None  # For reasoning persistence
    # Multi-agent parameters (Grok 4.20 multi-agent)
    agent_count: int | None = None  # Number of parallel agents (4-16)
    per_agent_budget: float | None = None  # Max cost per agent in USD
    # Trace correlation
    trace_id: str = ""  # Trace ID for distributed tracing across agent boundaries
    # Stable retry identity for provider POST requests
    idempotency_key: str = ""
    # Deterministic spend and payload ceilings. Providers must either enforce
    # these at their API boundary or fail before dispatch.
    max_input_tokens: int = DEFAULT_RESEARCH_MAX_INPUT_TOKENS
    max_output_tokens: int = DEFAULT_RESEARCH_MAX_OUTPUT_TOKENS
    max_tool_calls: int = DEFAULT_RESEARCH_MAX_TOOL_CALLS
    max_provider_requests: int = DEFAULT_RESEARCH_MAX_PROVIDER_REQUESTS
    max_request_bytes: int = DEFAULT_RESEARCH_MAX_REQUEST_BYTES


@dataclass
class UsageStats:
    """Token usage statistics."""

    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    reasoning_tokens: int = 0
    cached_input_tokens: int = 0
    cache_creation_input_tokens: int = 0
    cache_read_input_tokens: int = 0
    cost: float | None = 0.0  # Calculated cost in USD; None when the model identity is missing

    @classmethod
    def calculate_cost(
        cls,
        input_tokens: int,
        output_tokens: int,
        model: str,
        *,
        provider: str | None = None,
    ) -> float:
        """
        Calculate cost based on token usage and model.

        Pricing is sourced from the model registry (providers/registry.py).
        Passing input_tokens lets tiered-pricing models (Gemini 3.x Pro
        above 200K input tokens) settle at the rate the provider actually
        bills instead of the base rate.
        """
        from .registry import get_token_pricing

        prices = get_token_pricing(model, input_tokens=input_tokens, provider=provider)

        input_cost = (input_tokens / 1_000_000) * prices["input"]
        output_cost = (output_tokens / 1_000_000) * prices["output"]

        return input_cost + output_cost

    @classmethod
    def calculate_cost_with_cached_input(
        cls,
        input_tokens: int,
        output_tokens: int,
        model: str,
        *,
        cached_input_tokens: int = 0,
        provider: str | None = None,
    ) -> float:
        """Calculate cost when a provider reports discounted cached input."""
        from .registry import get_cached_input_pricing, get_token_pricing

        normalized_input = max(int(input_tokens), 0)
        normalized_output = max(int(output_tokens), 0)
        normalized_cached = min(max(int(cached_input_tokens), 0), normalized_input)
        non_cached_input = normalized_input - normalized_cached

        prices = get_token_pricing(model, input_tokens=normalized_input, provider=provider)
        cached_input_rate = get_cached_input_pricing(model, input_tokens=normalized_input, provider=provider)
        if cached_input_rate is None:
            cached_input_rate = prices["input"]

        input_cost = (non_cached_input / 1_000_000) * prices["input"]
        cached_input_cost = (normalized_cached / 1_000_000) * cached_input_rate
        output_cost = (normalized_output / 1_000_000) * prices["output"]

        return input_cost + cached_input_cost + output_cost


def coerce_usage_int(value: Any) -> int:
    """Convert provider SDK usage fields to non-negative integers."""
    if isinstance(value, bool) or value is None:
        return 0
    if isinstance(value, (int, float)):
        return max(int(value), 0)
    return 0


def get_usage_int(usage: Any, field: str) -> int:
    """Read a top-level usage integer from a provider SDK object."""
    return coerce_usage_int(getattr(usage, field, 0))


def get_usage_detail_int(usage: Any, detail_field: str, field: str) -> int:
    """Read a nested usage detail integer from a provider SDK object."""
    detail = getattr(usage, detail_field, None)
    if detail is None:
        return 0
    return coerce_usage_int(getattr(detail, field, 0))


@dataclass
class ResearchResponse:
    """Response object from research operations."""

    id: str
    status: Literal["queued", "in_progress", "completed", "failed", "cancelled", "expired"]
    created_at: datetime | None = None
    completed_at: datetime | None = None
    model: str | None = None
    output: list[dict[str, Any]] | None = None
    usage: UsageStats | None = None
    metadata: dict[str, Any] | None = None
    error: str | None = None


@dataclass
class VectorStore:
    """Vector store information."""

    id: str
    name: str
    file_ids: list[str] = field(default_factory=list)


class DeepResearchProvider(ABC):
    """
    Abstract base class for Deep Research providers.

    Implements the interface that all providers (OpenAI, Azure) must support.
    """

    provider_key: str

    def __init_subclass__(cls, **kwargs: Any) -> None:
        """Prevent adapters from replacing the fail-closed public boundaries."""
        super().__init_subclass__(**kwargs)
        protected = {"submit_research", "_submit_research_authorized", "upload_document", "create_vector_store"}
        overridden = protected.intersection(cls.__dict__)
        if overridden:
            names = ", ".join(sorted(overridden))
            raise TypeError(f"Provider adapters cannot override protected cost boundaries: {names}")
        implementation = cls.__dict__.get("_submit_research_impl")
        if implementation is not None:

            async def guarded_implementation(self: Any, request: ResearchRequest) -> str:
                require_consumed_paid_dispatch(self, self.provider_key, request)
                return str(await implementation(self, request))

            type.__setattr__(cls, "_submit_research_impl", guarded_implementation)
        upload_implementation = cls.__dict__.get("_upload_document_accounted")
        if upload_implementation is not None:

            async def blocked_upload(self: Any, file_path: str, purpose: str = "assistants") -> str:
                from deepr.services.research_bounds import require_research_storage_accounting

                require_research_storage_accounting()
                return str(await upload_implementation(self, file_path, purpose))

            type.__setattr__(cls, "_upload_document_accounted", blocked_upload)
        store_implementation = cls.__dict__.get("_create_vector_store_accounted")
        if store_implementation is not None:

            async def blocked_store(self: Any, name: str, file_ids: list[str]) -> VectorStore:
                from deepr.services.research_bounds import require_research_storage_accounting

                require_research_storage_accounting()
                return cast(VectorStore, await store_implementation(self, name, file_ids))

            type.__setattr__(cls, "_create_vector_store_accounted", blocked_store)

    async def submit_research(self, request: ResearchRequest) -> str:
        """
        Submit only under a task-local authority minted after durable marking.

        Args:
            request: Research request configuration

        Returns:
            Job ID for tracking

        Raises:
            ProviderError: If submission fails
        """
        consume_paid_dispatch(self, self.provider_key, request)
        return await self._submit_research_authorized(request)

    async def _submit_research_authorized(self, request: ResearchRequest) -> str:
        """Execute one provider submission after the public boundary authorizes it."""
        require_consumed_paid_dispatch(self, self.provider_key, request)
        return await self._submit_research_impl(request)

    @abstractmethod
    async def _submit_research_impl(self, request: ResearchRequest) -> str:
        """Adapter implementation behind both guarded dispatch boundaries."""
        raise NotImplementedError

    @abstractmethod
    async def get_status(self, job_id: str) -> ResearchResponse:
        """
        Get the current status and results of a research job.

        Args:
            job_id: The job identifier

        Returns:
            Current job status and results (if completed)

        Raises:
            ProviderError: If retrieval fails
        """
        raise NotImplementedError

    @abstractmethod
    async def cancel_job(self, job_id: str) -> bool:
        """
        Cancel a running or queued research job.

        Args:
            job_id: The job identifier

        Returns:
            True if cancellation was successful

        Raises:
            ProviderError: If cancellation fails
        """
        raise NotImplementedError

    async def upload_document(self, file_path: str, purpose: str = "assistants") -> str:
        """
        Upload a document for use in research.

        Args:
            file_path: Path to the document file
            purpose: Purpose of the upload (default: "assistants")

        Returns:
            File ID for reference

        Raises:
            ProviderError: If upload fails
        """
        from deepr.services.research_bounds import require_research_storage_accounting

        require_research_storage_accounting()
        raise AssertionError("unreachable")

    @abstractmethod
    async def _upload_document_accounted(self, file_path: str, purpose: str = "assistants") -> str:
        """Execute an upload once a future storage authority has approved it."""
        raise NotImplementedError

    async def delete_document(self, file_id: str) -> bool:
        """Delete a persistent provider file when the adapter supports it."""
        return False

    async def create_vector_store(self, name: str, file_ids: list[str]) -> VectorStore:
        """
        Create a vector store with the given files.

        Args:
            name: Name for the vector store
            file_ids: List of file IDs to include

        Returns:
            Vector store information

        Raises:
            ProviderError: If creation fails
        """
        from deepr.services.research_bounds import require_research_storage_accounting

        require_research_storage_accounting()
        raise AssertionError("unreachable")

    @abstractmethod
    async def _create_vector_store_accounted(self, name: str, file_ids: list[str]) -> VectorStore:
        """Create provider storage once a future storage authority approves it."""
        raise NotImplementedError

    @abstractmethod
    async def wait_for_vector_store(self, vector_store_id: str, timeout: int = 900, poll_interval: float = 2.0) -> bool:
        """
        Wait for vector store ingestion to complete.

        Args:
            vector_store_id: The vector store identifier
            timeout: Maximum seconds to wait
            poll_interval: Seconds between status checks

        Returns:
            True if ingestion completed successfully

        Raises:
            TimeoutError: If ingestion doesn't complete within timeout
            ProviderError: If ingestion fails
        """
        raise NotImplementedError

    @abstractmethod
    async def list_vector_stores(self, limit: int = 100) -> list[VectorStore]:
        """
        List all vector stores.

        Args:
            limit: Maximum number of vector stores to return

        Returns:
            List of vector store information

        Raises:
            ProviderError: If listing fails
        """
        raise NotImplementedError

    @abstractmethod
    async def delete_vector_store(self, vector_store_id: str) -> bool:
        """
        Delete a vector store.

        Args:
            vector_store_id: The vector store identifier

        Returns:
            True if deletion was successful

        Raises:
            ProviderError: If deletion fails
        """
        raise NotImplementedError

    @abstractmethod
    def get_model_name(self, model_key: str) -> str:
        """
        Map a generic model key to the provider-specific model/deployment name.

        Args:
            model_key: Generic model identifier (e.g., "o3-deep-research")

        Returns:
            Provider-specific model or deployment name

        Examples:
            OpenAI: "o3-deep-research" -> "o3-deep-research"
            Azure: "o3-deep-research" -> "my-o3-deployment"
        """
        raise NotImplementedError


class ProviderError(Exception):
    """Base exception for provider-related errors.

    Carries the agent-classification envelope (category / retryable /
    retry_after) so a caller can decide whether to back off and retry, fall
    back to another provider, or stop and escalate - without parsing the
    message. Mirrors the shape of deepr.core.errors.DeeprError.to_dict().
    """

    def __init__(
        self,
        message: str,
        provider: str,
        original_error: Exception | None = None,
        *,
        category: str | None = None,
        retryable: bool | None = None,
        retry_after: int | None = None,
    ):
        self.message = message
        self.provider = provider
        self.original_error = original_error

        # Auto-classify from the wrapped SDK exception when the caller did
        # not set the envelope explicitly. This means every existing
        # `raise ProviderError(..., original_error=e)` across all adapters
        # gets correct category/retryable for free, with no per-site edits.
        if original_error is not None and (category is None or retryable is None or retry_after is None):
            auto_category, auto_retryable, auto_retry_after = classify_provider_exception(original_error)
            category = auto_category if category is None else category
            retryable = auto_retryable if retryable is None else retryable
            retry_after = auto_retry_after if retry_after is None else retry_after

        self.category = category if category is not None else "provider"
        self.retryable = retryable if retryable is not None else False
        self.retry_after = retry_after
        super().__init__(self.message)

    def to_dict(self) -> dict[str, Any]:
        """Serialize to the agent-error envelope (RFC 9457 / agent pattern)."""
        payload: dict[str, Any] = {
            "error": True,
            "error_code": "PROVIDER_ERROR",
            "category": self.category,
            "retryable": self.retryable,
            "message": self.message,
            "details": {"provider": self.provider},
        }
        if self.retry_after is not None:
            payload["retry_after"] = self.retry_after
        return payload


def classify_provider_exception(exc: Exception) -> tuple[str, bool, int | None]:
    """Classify a raw provider-SDK exception into (category, retryable, retry_after).

    Uses the exception's class name so it works across provider SDKs
    (openai, anthropic, google-genai, xai, azure) without importing each.
    Transient failures (rate limit, timeout, connection, unavailable) are
    retryable; authentication is its own non-retryable category.
    """
    name = type(exc).__name__.lower()
    retry_after_attr = getattr(exc, "retry_after", None)
    retry_after = retry_after_attr if isinstance(retry_after_attr, int) else None

    if "ratelimit" in name:
        return ("provider", True, retry_after)
    if "timeout" in name or "connection" in name or "unavailable" in name or "serviceunavailable" in name:
        return ("provider", True, retry_after)
    if "authentication" in name or "permission" in name or "apikey" in name:
        return ("auth", False, None)
    return ("provider", False, retry_after)
