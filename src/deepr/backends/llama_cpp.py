"""Optional physically local native llama.cpp inference backend (#474).

Uses direct loopback HTTP via ``httpx.AsyncClient(trust_env=False,
follow_redirects=False)`` against a server attested by a pinned
``deepr-llama-cpp-launch-v1`` receipt. Explicitly never substitutes metered
endpoints, disables tools and redirects, validates strict JSON when requested,
tracks slot release on cancellation, writes $0.00 cost-ledger events, and
emits sanitized operational receipts (``deepr-llama-cpp-run-v1``).
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import time
import uuid
from collections.abc import AsyncIterator, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

from deepr.backends.llama_cpp_admission import (
    DEFAULT_LLAMA_CPP_TIMEOUT_S,
    LlamaCppAdmissionError,
    LlamaCppLaunchReceipt,
    ProcessVerifier,
    check_receipt_expiry,
    verify_llama_cpp_admission_async,
)
from deepr.experts.chat_backends import (
    ExpertChatRequest,
    ExpertChatResult,
    ExpertChatStreamChunk,
    ExpertChatUnsupportedFeature,
)
from deepr.observability.cost_ledger import CostLedger
from deepr.security.output_safety import sanitize_host_facing_payload

LLAMA_CPP_RUN_RECEIPT_SCHEMA_VERSION = "deepr-llama-cpp-run-v1"


@dataclass(frozen=True)
class LlamaCppResponseMessage:
    """Minimal chat message object matching ExpertChatResult."""

    role: str
    content: str


@dataclass(frozen=True)
class LlamaCppUsage:
    """Token and timing counters parsed from native llama-server responses."""

    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    prompt_ms: float | None = None
    predicted_ms: float | None = None
    predicted_per_second: float | None = None


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _normalize_messages(messages: list[Any]) -> list[dict[str, str]]:
    normalized: list[dict[str, str]] = []
    for item in messages:
        if not isinstance(item, Mapping):
            continue
        role = str(item.get("role") or "user")
        content = item.get("content", "")
        normalized.append({"role": role, "content": content if isinstance(content, str) else json.dumps(content)})
    return normalized


def _extract_usage(payload: Mapping[str, Any]) -> LlamaCppUsage | None:
    raw_usage = payload.get("usage")
    if not isinstance(raw_usage, Mapping):
        return None
    timings = payload.get("timings")
    p_tok = int(raw_usage.get("prompt_tokens") or 0)
    c_tok = int(raw_usage.get("completion_tokens") or 0)
    p_ms = (
        float(timings["prompt_ms"])
        if isinstance(timings, Mapping) and isinstance(timings.get("prompt_ms"), (int, float))
        else None
    )
    g_ms = (
        float(timings["predicted_ms"])
        if isinstance(timings, Mapping) and isinstance(timings.get("predicted_ms"), (int, float))
        else None
    )
    tps = (
        float(timings["predicted_per_second"])
        if isinstance(timings, Mapping) and isinstance(timings.get("predicted_per_second"), (int, float))
        else None
    )
    return LlamaCppUsage(
        prompt_tokens=p_tok,
        completion_tokens=c_tok,
        total_tokens=p_tok + c_tok,
        prompt_ms=p_ms,
        predicted_ms=g_ms,
        predicted_per_second=tps,
    )


def _parse_completion_payload(
    payload: Mapping[str, Any],
    *,
    expected_model: str,
    require_json: bool,
) -> tuple[str, str, LlamaCppUsage | None]:
    usage = _extract_usage(payload)
    choices = payload.get("choices")
    if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], Mapping):
        raise LlamaCppAdmissionError(
            "llama-server completion returned malformed or multi-choice payload", reason="malformed_response"
        )

    choice = choices[0]
    finish_reason = str(choice.get("finish_reason") or "").strip().lower()
    if finish_reason == "length":
        raise LlamaCppAdmissionError("llama-server output truncated at length bound", reason="output_truncated")

    msg = choice.get("message")
    if not isinstance(msg, Mapping):
        raise LlamaCppAdmissionError("llama-server choice missing message object", reason="malformed_response")
    text = str(msg.get("content") or "")
    if require_json:
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError as exc:
            raise LlamaCppAdmissionError(
                "llama-server did not return valid JSON under strict JSON constraint", reason="invalid_json_output"
            ) from exc
        if not isinstance(parsed, (dict, list)):
            raise LlamaCppAdmissionError(
                "Structured JSON response must be an object or array", reason="invalid_json_output"
            )

    returned_model = str(payload.get("model") or expected_model)
    if returned_model and returned_model != expected_model and Path(returned_model).name != Path(expected_model).name:
        raise LlamaCppAdmissionError(
            f"Completion returned unexpected model {returned_model!r} (expected {expected_model!r})",
            reason="model_mismatch",
        )

    return text, finish_reason or "stop", usage


@dataclass
class _CompletionAttempt:
    """Per-call state. Only a dispatched request can own a slot or incur usage."""

    body: dict[str, Any]
    dispatched: bool = False


class LlamaCppBackend:
    """Opt-in physically local native llama.cpp chat backend (no paid fallback)."""

    provider = "local_llama_cpp"
    capacity_source = "local:llama_cpp"
    metered = False
    supports_tools = False
    supports_streaming = False
    supports_prompt_cache = False

    def __init__(
        self,
        receipt: LlamaCppLaunchReceipt,
        *,
        timeout: float = DEFAULT_LLAMA_CPP_TIMEOUT_S,
        max_tokens: int = 2048,
        verify_hashes: bool = True,
        process_verifier: ProcessVerifier | None = None,
        transport: Any | None = None,
        ledger: CostLedger | None = None,
    ) -> None:
        self.receipt = receipt
        self.model = receipt.model_id
        self.timeout = float(timeout)
        self.max_tokens = int(max_tokens)
        self.verify_hashes = verify_hashes
        self.process_verifier = process_verifier
        self.transport = transport
        self.ledger = ledger
        self.unsettled_cancellation = False
        self.receipts: list[dict[str, Any]] = []

    async def _verify_slots_idle(self) -> bool:
        import httpx

        with_transport: dict[str, Any] = {"transport": self.transport} if self.transport is not None else {}
        try:
            async with httpx.AsyncClient(
                timeout=3.0, trust_env=False, follow_redirects=False, **with_transport
            ) as client:
                resp = await client.get(f"{self.receipt.base_url}/slots")
                if resp.status_code == 404:
                    return True
                if resp.status_code != 200:
                    return False
                slots = resp.json()
                if not isinstance(slots, list):
                    return False
                return not any(isinstance(s, Mapping) and s.get("is_processing") is True for s in slots)
        except Exception:
            return False

    def _record_zero_cost(self, *, request_id: str, usage: LlamaCppUsage | None, outcome: str) -> None:
        target = self.ledger if self.ledger is not None else CostLedger()
        target.record_event(
            operation="local_llama_cpp_completion",
            provider=self.provider,
            cost_usd=0.0,
            model=self.receipt.model_id,
            tokens_input=usage.prompt_tokens if usage else 0,
            tokens_output=usage.completion_tokens if usage else 0,
            request_id=request_id,
            source="local_llama_cpp",
            idempotency_key=f"llama_cpp:{request_id}",
            metadata={
                "backend": "llama_cpp",
                "outcome": outcome,
                "context_tokens": self.receipt.context_tokens,
            },
            require_fsync=True,
        )

    def _emit_run_receipt(
        self,
        *,
        request_id: str,
        prompt_sha256: str,
        schema_sha256: str,
        response_sha256: str,
        elapsed_seconds: float,
        outcome: str,
        usage: LlamaCppUsage | None,
        slot_released: bool,
        reason: str = "",
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "schema_version": LLAMA_CPP_RUN_RECEIPT_SCHEMA_VERSION,
            "request_id": request_id,
            "timestamp": datetime.now(UTC).isoformat(),
            "backend": "llama_cpp",
            "model_id": self.receipt.model_id,
            "quantization": self.receipt.quantization,
            "binary_sha256_prefix": self.receipt.executable_sha256[:12],
            "shard_sha256_prefixes": [s.sha256[:12] for s in self.receipt.shards],
            "context_tokens": self.receipt.context_tokens,
            "prompt_sha256": prompt_sha256,
            "schema_sha256": schema_sha256,
            "response_sha256": response_sha256,
            "elapsed_seconds": round(elapsed_seconds, 4),
            "cost_usd": 0.0,
            "outcome": outcome,
            "slot_released": slot_released,
            "reason": reason,
            "tokens_input": usage.prompt_tokens if usage else None,
            "tokens_output": usage.completion_tokens if usage else None,
            "predicted_per_second": usage.predicted_per_second if usage else None,
        }
        sanitized = cast(dict[str, Any], sanitize_host_facing_payload(payload))
        self.receipts.append(sanitized)
        return sanitized

    def _build_completion_body(self, request: ExpertChatRequest) -> tuple[dict[str, Any], bool, str]:
        extra = dict(request.extra)
        response_format = extra.get("response_format")
        if response_format is not None and not isinstance(response_format, Mapping):
            raise LlamaCppAdmissionError("response_format must be a JSON object mapping", reason="invalid_request")
        require_json = isinstance(response_format, Mapping) and response_format.get("type") in {
            "json_object",
            "json_schema",
        }
        raw_temp = extra.get("temperature")
        try:
            temperature = 0.1 if raw_temp is None else float(raw_temp)
        except (TypeError, ValueError) as exc:
            raise LlamaCppAdmissionError("temperature must be numeric", reason="invalid_request") from exc
        body: dict[str, Any] = {
            "model": self.receipt.model_id,
            "messages": _normalize_messages(request.messages),
            "stream": False,
            "temperature": temperature,
            "max_tokens": int(extra.get("max_tokens") or self.max_tokens),
            "cache_prompt": bool(extra.get("cache_prompt", True)),
        }
        if isinstance(extra.get("seed"), int) and not isinstance(extra.get("seed"), bool):
            body["seed"] = int(extra["seed"])
        if isinstance(response_format, Mapping):
            body["response_format"] = dict(response_format)
        schema_sha = (
            _sha256_text(json.dumps(dict(response_format), sort_keys=True))
            if isinstance(response_format, Mapping)
            else ""
        )
        return body, require_json, schema_sha

    async def _post_completion(self, attempt: _CompletionAttempt) -> dict[str, Any]:
        import httpx

        with_transport: dict[str, Any] = {"transport": self.transport} if self.transport is not None else {}
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout, trust_env=False, follow_redirects=False, **with_transport
            ) as client:
                request = client.build_request(
                    "POST", f"{self.receipt.base_url}/v1/chat/completions", json=attempt.body
                )
                # Service cancellation queued during synchronous encoding before
                # taking the last clock reading and handing off to the transport.
                await asyncio.sleep(0)
                check_receipt_expiry(self.receipt)
                attempt.dispatched = True
                response = await client.send(request)
        except httpx.HTTPError as exc:
            raise LlamaCppAdmissionError(
                f"llama-server transport failure: {type(exc).__name__}", reason="transport_failed"
            ) from exc
        if 300 <= response.status_code < 400:
            raise LlamaCppAdmissionError("llama-server redirect refused", reason="redirect_blocked")
        if response.status_code != 200:
            raise LlamaCppAdmissionError(
                f"llama-server returned HTTP {response.status_code}", reason="completion_failed"
            )
        try:
            payload = response.json()
        except ValueError as exc:
            raise LlamaCppAdmissionError(
                "llama-server completion returned malformed JSON", reason="malformed_response"
            ) from exc
        if not isinstance(payload, dict):
            raise LlamaCppAdmissionError(
                "llama-server completion returned non-object JSON", reason="malformed_response"
            )
        return payload

    async def complete(self, request: ExpertChatRequest) -> ExpertChatResult:
        """Execute one bounded completion after revalidating pinned server admission."""
        if self.unsettled_cancellation:
            raise LlamaCppAdmissionError(
                "Prior cancelled llama.cpp generation left an unsettled slot; verify server slots before retrying",
                reason="unsettled_cancellation",
            )
        if request.tools:
            raise ExpertChatUnsupportedFeature("local_llama_cpp backend explicitly prohibits model tool calls")
        if request.model and request.model != self.receipt.model_id:
            raise LlamaCppAdmissionError(
                f"Requested model {request.model!r} differs from pinned {self.receipt.model_id!r}",
                reason="model_mismatch",
            )

        await verify_llama_cpp_admission_async(
            self.receipt,
            verify_hashes=self.verify_hashes,
            process_verifier=self.process_verifier,
            transport=self.transport,
        )

        body, require_json, schema_sha = self._build_completion_body(request)
        request_id = uuid.uuid4().hex
        prompt_sha = _sha256_text(json.dumps(body["messages"], sort_keys=True))
        started = time.monotonic()
        usage: LlamaCppUsage | None = None
        response_text = ""
        attempt = _CompletionAttempt(body)
        try:
            payload = await self._post_completion(attempt)
            usage = _extract_usage(payload)
            response_text, finish_reason, usage = _parse_completion_payload(
                payload,
                expected_model=self.receipt.model_id,
                require_json=require_json,
            )
            self._record_zero_cost(request_id=request_id, usage=usage, outcome="passed")
            self._emit_run_receipt(
                request_id=request_id,
                prompt_sha256=prompt_sha,
                schema_sha256=schema_sha,
                response_sha256=_sha256_text(response_text),
                elapsed_seconds=time.monotonic() - started,
                outcome="passed",
                usage=usage,
                slot_released=True,
            )
            return ExpertChatResult(
                message=LlamaCppResponseMessage(role="assistant", content=response_text),
                usage=usage,
                raw_response=payload,
                provider_request_id=request_id,
                stop_reason=finish_reason,
            )
        except asyncio.CancelledError:
            if not attempt.dispatched:
                raise
            idle = await self._verify_slots_idle()
            self.unsettled_cancellation = not idle
            self._record_zero_cost(request_id=request_id, usage=usage, outcome="canceled")
            self._emit_run_receipt(
                request_id=request_id,
                prompt_sha256=prompt_sha,
                schema_sha256=schema_sha,
                response_sha256="",
                elapsed_seconds=time.monotonic() - started,
                outcome="canceled",
                usage=usage,
                slot_released=idle,
                reason="canceled_by_caller",
            )
            raise
        except LlamaCppAdmissionError as exc:
            if not attempt.dispatched:
                raise
            self._record_zero_cost(request_id=request_id, usage=usage, outcome="refused_or_failed")
            self._emit_run_receipt(
                request_id=request_id,
                prompt_sha256=prompt_sha,
                schema_sha256=schema_sha,
                response_sha256=_sha256_text(response_text) if response_text else "",
                elapsed_seconds=time.monotonic() - started,
                outcome="failed",
                usage=usage,
                slot_released=True,
                reason=exc.reason,
            )
            raise

    async def stream(self, request: ExpertChatRequest) -> AsyncIterator[ExpertChatStreamChunk]:
        raise ExpertChatUnsupportedFeature(
            "local_llama_cpp backend does not enable streaming without slot cancellation proof"
        )
        yield  # pragma: no cover


__all__ = [
    "LLAMA_CPP_RUN_RECEIPT_SCHEMA_VERSION",
    "LlamaCppBackend",
    "LlamaCppResponseMessage",
    "LlamaCppUsage",
]
