"""OpenAI provider implementation for Deep Research."""

import asyncio
import logging
import os
from typing import Any

import httpx2
import openai

logger = logging.getLogger(__name__)
from datetime import UTC, datetime
from uuid import uuid4

from openai import AsyncOpenAI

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
from .openai_params import accepts_sampling_params


class OpenAIProvider(DeepResearchProvider):
    """OpenAI implementation of the Deep Research provider."""

    provider_key = "openai"

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        organization: str | None = None,
        model_mappings: dict[str, str] | None = None,
    ):
        """
        Initialize OpenAI provider.

        Args:
            api_key: OpenAI API key (defaults to OPENAI_API_KEY env var)
            base_url: Custom base URL (optional)
            organization: OpenAI organization ID (optional)
            model_mappings: Custom model name mappings (optional)
        """
        # load_config() and legacy dicts redact api_key to "***"; treat as absent
        # so env var fallback applies (same guard as create_provider).
        if api_key in ("***", ""):
            api_key = None
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError("OpenAI API key is required")

        self._paid_endpoint = require_official_paid_endpoint(
            self.provider_key,
            base_url or default_paid_endpoint(self.provider_key),
            source="OpenAIProvider.base_url",
        )
        self.client = AsyncOpenAI(
            api_key=self.api_key,
            base_url=self._paid_endpoint,
            organization=organization,
            max_retries=0,
            http_client=httpx2.AsyncClient(
                timeout=httpx2.Timeout(600.0, connect=5.0),
                trust_env=False,
                follow_redirects=False,
            ),
        )

        # Default model mappings (can be overridden)
        self.model_mappings = model_mappings or {
            # Live defaults. Retired ids keep their historical wire names so a
            # reserved priced contract still matches the outbound model.
            # Deprecation entries warn and migrate those ids before selection.
            # The bare "o3" and "o4-mini" ids are their own (retiring) models
            # and are never expanded to a shut-down deep-research id; that
            # expansion also mismatched the reserved price.
            "gpt-6.3-astra": "gpt-6.3-astra",
            "gpt-6.2-sol": "gpt-6.2-sol",
            "gpt-6.2-astra": "gpt-6.2-astra",
            "gpt-6.1-sol": "gpt-6.1-sol",
            "gpt-6.1-terra": "gpt-6.1-terra",
            "gpt-6-luna": "gpt-6-luna",
            "gpt-6-astra": "gpt-6-astra",
            "gpt-5.6-sol": "gpt-5.6-sol",
            "gpt-5.6-terra": "gpt-5.6-terra",
            "o3-deep-research": "o3-deep-research-2025-06-26",
            "o4-mini-deep-research": "o4-mini-deep-research",
        }

    def get_model_name(self, model_key: str) -> str:
        """Map generic model key to OpenAI model name."""
        return str(self.model_mappings.get(model_key, model_key))

    async def _submit_research_impl(self, request: ResearchRequest) -> str:
        """Submit research job to OpenAI with retry logic."""
        import asyncio

        from openai import APIConnectionError, APITimeoutError, RateLimitError

        max_retries = request.max_provider_requests
        retry_delay = 1  # seconds
        idempotency_key = request.idempotency_key or f"deepr-provider-{uuid4().hex}"

        for attempt in range(max_retries):
            try:
                # Map model name
                model = self.get_model_name(request.model)

                # Convert tools to OpenAI format
                tools = []
                for tool in request.tools:
                    tool_dict: dict[str, Any] = {"type": tool.type}
                    if tool.type == "file_search" and tool.vector_store_ids:
                        tool_dict["vector_store_ids"] = tool.vector_store_ids
                    elif tool.type == "code_interpreter":
                        # Code interpreter requires container parameter per OpenAI docs
                        tool_dict["container"] = {"type": "auto", "memory_limit": "1g"}
                    # Note: web_search_preview does NOT require a container parameter
                    tools.append(tool_dict)

                # Build request payload
                payload: dict[str, Any] = {
                    "model": model,
                    "input": [
                        {
                            "role": "developer",
                            "content": [{"type": "input_text", "text": request.system_message}],
                        },
                        {"role": "user", "content": [{"type": "input_text", "text": request.prompt}]},
                    ],
                    "tools": tools if tools else None,
                    "tool_choice": request.tool_choice,
                    "max_output_tokens": request.max_output_tokens,
                    "max_tool_calls": request.max_tool_calls if tools else None,
                }

                # Add reasoning parameters (GPT-5, GPT-6, and o-series models)
                if request.reasoning_effort or model.startswith(("gpt-5", "gpt-6", "o3", "o4")):
                    reasoning = {"summary": "auto"}
                    if request.reasoning_effort:
                        reasoning["effort"] = request.reasoning_effort
                    payload["reasoning"] = reasoning

                # Add text verbosity (GPT-5 models only)
                if request.text_verbosity:
                    payload["text"] = {"verbosity": request.text_verbosity}

                # Add previous_response_id for reasoning persistence (Responses API)
                if request.previous_response_id:
                    payload["previous_response_id"] = request.previous_response_id

                # Only include optional parameters if set
                if request.background:
                    payload["background"] = True
                if request.store:
                    payload["store"] = True
                if request.metadata:
                    payload["metadata"] = request.metadata

                # Add webhook if provided
                extra_headers = {}
                if request.webhook_url:
                    extra_headers["OpenAI-Hook-URL"] = request.webhook_url
                extra_headers["Idempotency-Key"] = idempotency_key
                if extra_headers:
                    payload["extra_headers"] = extra_headers

                # Add temperature if specified (but NOT for GPT-5 models - they don't support it)
                if request.temperature is not None and accepts_sampling_params(model):
                    payload["temperature"] = request.temperature

                # Submit request
                from deepr.services.research_bounds import validate_provider_payload_bytes

                validate_provider_payload_bytes(payload, request.max_request_bytes)
                response = await self.client.responses.create(**payload)
                return str(response.id)

            except RateLimitError as e:
                # 429 means the server rejected the request without creating
                # a job - the only submission error that is safe to retry at
                # this layer.
                if attempt < max_retries - 1:
                    wait_time = retry_delay * (2**attempt)
                    logger.warning("Provider error (attempt %d/%d): %s", attempt + 1, max_retries, e)
                    logger.warning("Retrying in %ss...", wait_time)
                    await asyncio.sleep(wait_time)
                    continue
                else:
                    raise ProviderError(
                        message=f"Failed after {max_retries} retries: {e}",
                        provider="openai",
                        original_error=e,
                    ) from e

            except (APIConnectionError, APITimeoutError) as e:
                # Ambiguous POST outcome: the server may have accepted and
                # billed a background job whose id was lost with the response.
                # Re-POSTing here mints a SECOND billed job invisible to every
                # accounting layer (the Idempotency-Key header is not honored
                # by the Responses API), so surface the ambiguity instead -
                # callers settle the reservation conservatively. Same
                # invariant as gemini_provider: never retry an ambiguous POST
                # at this layer.
                raise ProviderError(
                    message=f"Submission outcome ambiguous (network failure mid-POST): {e}",
                    provider="openai",
                    original_error=e,
                ) from e

            except openai.OpenAIError as e:
                # Non-retryable API errors (auth, invalid request, etc.);
                # ProviderError auto-classifies auth vs generic from `e`.
                raise ProviderError(
                    message=f"Failed to submit research: {e!s}",
                    provider="openai",
                    original_error=e,
                ) from e

        # If we exhausted all retries
        raise ProviderError(message="Failed to submit research after all retries", provider="openai")

    async def get_status(self, job_id: str) -> ResearchResponse:
        """Get research job status from OpenAI."""
        try:
            response = await self.client.responses.retrieve(job_id)

            # Parse usage stats
            usage = None
            if hasattr(response, "usage") and response.usage:
                input_tokens = get_usage_int(response.usage, "input_tokens")
                output_tokens = get_usage_int(response.usage, "output_tokens")
                cached_input_tokens = get_usage_detail_int(
                    response.usage,
                    "input_tokens_details",
                    "cached_tokens",
                )
                reasoning_tokens = get_usage_detail_int(
                    response.usage,
                    "output_tokens_details",
                    "reasoning_tokens",
                ) or get_usage_int(response.usage, "reasoning_tokens")
                # If response.model is missing, log a warning rather than
                # silently defaulting to o4-mini pricing - for an
                # o3-deep-research job (10x more expensive: $11/$44 per
                # MTok vs $1.10/$4.40) that mis-attribution would
                # massively under-bill the user.
                model = getattr(response, "model", None)
                if not model:
                    logger.warning(
                        "OpenAI response missing model field for job %s; leaving usage.cost unset",
                        job_id,
                    )
                    priced_cost = None
                else:
                    priced_cost = UsageStats.calculate_cost_with_cached_input(
                        input_tokens,
                        output_tokens,
                        model,
                        cached_input_tokens=cached_input_tokens,
                    )

                usage = UsageStats(
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    total_tokens=get_usage_int(response.usage, "total_tokens"),
                    reasoning_tokens=reasoning_tokens,
                    cached_input_tokens=cached_input_tokens,
                    cost=priced_cost,
                )

            # Parse output
            output = None
            if hasattr(response, "output") and response.output:
                output = [
                    {
                        "type": block.type,
                        "content": [{"type": item.type, "text": getattr(item, "text", "")} for item in block.content]
                        if hasattr(block, "content") and block.content
                        else [],
                    }
                    for block in response.output
                ]

            # Parse timestamps
            created_at = None
            if hasattr(response, "created_at") and response.created_at:
                created_at = datetime.fromtimestamp(response.created_at, tz=UTC)

            completed_at = None
            if hasattr(response, "completed_at") and response.completed_at:
                completed_at = datetime.fromtimestamp(response.completed_at, tz=UTC)

            return ResearchResponse(
                id=response.id,
                # Responses API status vocabulary (incl. "incomplete") is a
                # superset of the ResearchResponse contract Literal.
                status=response.status,  # type: ignore[arg-type]
                created_at=created_at,
                completed_at=completed_at,
                model=getattr(response, "model", None),
                output=output,
                usage=usage,
                metadata=getattr(response, "metadata", None),
                error=getattr(response, "error", None),
            )

        except openai.OpenAIError as e:
            raise ProviderError(message=f"Failed to get status: {e!s}", provider="openai", original_error=e) from e

    async def cancel_job(self, job_id: str) -> bool:
        """Cancel OpenAI research job."""
        try:
            await self.client.responses.cancel(job_id)
            return True
        except openai.OpenAIError as e:
            raise ProviderError(message=f"Failed to cancel job: {e!s}", provider="openai", original_error=e) from e

    async def _upload_document_accounted(self, file_path: str, purpose: str = "assistants") -> str:
        """Upload document to OpenAI."""
        try:
            with open(file_path, "rb") as f:
                file_obj = await self.client.files.create(file=f, purpose=purpose)  # type: ignore[arg-type]
            return str(file_obj.id)
        except (OSError, openai.OpenAIError) as e:
            raise ProviderError(
                message=f"Failed to upload document: {e!s}",
                provider="openai",
                original_error=e,
            ) from e

    async def delete_document(self, file_id: str) -> bool:
        """Delete an uploaded OpenAI file."""
        try:
            await self.client.files.delete(file_id)
            return True
        except openai.OpenAIError as e:
            raise ProviderError(
                message=f"Failed to delete document: {e!s}",
                provider="openai",
                original_error=e,
            ) from e

    async def _create_vector_store_accounted(self, name: str, file_ids: list[str]) -> VectorStore:
        """Create vector store in OpenAI."""
        try:
            # Create vector store
            vs = await self.client.vector_stores.create(
                name=name,
                expires_after={"anchor": "last_active_at", "days": 1},
            )

            # Attach files
            for file_id in file_ids:
                await self.client.vector_stores.files.create(vector_store_id=vs.id, file_id=file_id)

            return VectorStore(id=vs.id, name=name, file_ids=file_ids)

        except openai.OpenAIError as e:
            raise ProviderError(
                message=f"Failed to create vector store: {e!s}",
                provider="openai",
                original_error=e,
            ) from e

    async def wait_for_vector_store(self, vector_store_id: str, timeout: int = 900, poll_interval: float = 2.0) -> bool:
        """Wait for OpenAI vector store ingestion."""
        try:
            start_time = asyncio.get_event_loop().time()

            while True:
                # Check timeout
                elapsed = asyncio.get_event_loop().time() - start_time
                if elapsed > timeout:
                    raise TimeoutError(f"Vector store ingestion timeout after {timeout} seconds")

                # Get file statuses
                listing = await self.client.vector_stores.files.list(vector_store_id=vector_store_id)

                # Check if all files are completed
                all_completed = all(getattr(item, "status", "completed") == "completed" for item in listing.data)

                if all_completed:
                    return True

                # Wait before next poll
                await asyncio.sleep(poll_interval)

        except TimeoutError:
            raise
        except openai.OpenAIError as e:
            raise ProviderError(
                message=f"Failed to wait for vector store: {e!s}",
                provider="openai",
                original_error=e,
            ) from e

    async def list_vector_stores(self, limit: int = 100) -> list[VectorStore]:
        """List all OpenAI vector stores."""
        try:
            vector_stores = []
            response = await self.client.vector_stores.list(limit=limit)

            for vs in response.data:
                # Get file IDs for this vector store
                files_response = await self.client.vector_stores.files.list(vector_store_id=vs.id)
                file_ids = [f.id for f in files_response.data]

                vector_stores.append(VectorStore(id=vs.id, name=vs.name, file_ids=file_ids))

            return vector_stores

        except openai.OpenAIError as e:
            raise ProviderError(
                message=f"Failed to list vector stores: {e!s}",
                provider="openai",
                original_error=e,
            ) from e

    async def delete_vector_store(self, vector_store_id: str) -> bool:
        """Delete OpenAI vector store."""
        try:
            await self.client.vector_stores.delete(vector_store_id)
            return True
        except openai.OpenAIError as e:
            raise ProviderError(
                message=f"Failed to delete vector store: {e!s}",
                provider="openai",
                original_error=e,
            ) from e
