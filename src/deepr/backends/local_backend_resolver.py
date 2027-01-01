"""Shared local backend resolution honoring pinned native llama.cpp receipts.

Allows study, brief synthesis, and consult flows to execute against one
admitted local ``llama-server`` runtime via ``DEEPR_LLAMA_CPP_LAUNCH_RECEIPT``
without re-probing external endpoints or bypassing fail-closed admission.
"""

from __future__ import annotations

import os
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from deepr.backends.llama_cpp import LlamaCppBackend, validate_native_reasoning_budget
from deepr.backends.llama_cpp_admission import (
    DEFAULT_LLAMA_CPP_TIMEOUT_S,
    LlamaCppAdmissionError,
    LlamaCppLaunchReceipt,
    ProcessVerifier,
    load_launch_receipt,
    verify_llama_cpp_admission_sync,
)
from deepr.experts.chat_backends import ExpertChatRequest, ExpertChatResult
from deepr.observability.cost_ledger import CostLedger

LLAMA_CPP_LAUNCH_RECEIPT_ENV = "DEEPR_LLAMA_CPP_LAUNCH_RECEIPT"
_DEFAULT_MAX_TOKENS = 4096


@dataclass(frozen=True)
class ResolvedLlamaCppRuntime:
    """Validated pinned local llama.cpp receipt paired with a ready backend."""

    receipt_path: Path
    receipt: LlamaCppLaunchReceipt
    backend: LlamaCppBackend


class _StudyLlamaCppCompletion:
    """Study/brief async completion callable bound to an admitted ``LlamaCppBackend``."""

    def __init__(
        self,
        *,
        backend: LlamaCppBackend,
        max_tokens: int = _DEFAULT_MAX_TOKENS,
        json_schema: Mapping[str, Any] | None = None,
        reasoning_budget_tokens: int | None = None,
    ) -> None:
        self._backend = backend
        self._reasoning_budget_tokens = (
            validate_native_reasoning_budget(reasoning_budget_tokens, max_tokens)
            if reasoning_budget_tokens is not None
            else None
        )
        self._max_tokens = max_tokens if self._reasoning_budget_tokens is not None else max(256, int(max_tokens))
        self._json_schema = dict(json_schema) if json_schema is not None else None

    def with_json_schema(self, schema: Mapping[str, Any]) -> _StudyLlamaCppCompletion:
        """Return a shallow copy configured with strict JSON schema enforcement."""
        return _StudyLlamaCppCompletion(
            backend=self._backend,
            max_tokens=self._max_tokens,
            json_schema=schema,
            reasoning_budget_tokens=self._reasoning_budget_tokens,
        )

    async def __call__(self, prompt: str) -> str:
        extra: dict[str, Any] = {
            "max_tokens": self._max_tokens,
            "cache_prompt": True,
        }
        if self._reasoning_budget_tokens is not None:
            extra["reasoning_budget_tokens"] = self._reasoning_budget_tokens
        if self._json_schema is not None:
            extra["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": "deepr_structured_output",
                    "strict": True,
                    "schema": self._json_schema,
                },
            }
        request = ExpertChatRequest(
            model=self._backend.receipt.model_id,
            messages=[{"role": "user", "content": prompt}],
            extra=extra,
        )
        result = await self._backend.complete(request)
        return result.text


class LlamaCppConsultClient:
    """Consult synthesis adapter matching ``NativeOllamaInvestigationBackend.complete``."""

    def __init__(
        self,
        *,
        backend: LlamaCppBackend,
        default_max_tokens: int = _DEFAULT_MAX_TOKENS,
    ) -> None:
        self._backend = backend
        self._raw_default_max_tokens = default_max_tokens
        self._default_max_tokens = max(256, int(default_max_tokens))
        self.model = backend.receipt.model_id

    async def complete(self, request: ExpertChatRequest) -> ExpertChatResult:
        extra = dict(request.extra or {})
        extra.setdefault("cache_prompt", True)
        extra.setdefault(
            "max_tokens",
            self._raw_default_max_tokens if "reasoning_budget_tokens" in extra else self._default_max_tokens,
        )
        forwarded = ExpertChatRequest(
            model=self._backend.receipt.model_id,
            messages=list(request.messages),
            tools=request.tools,
            tool_choice=request.tool_choice,
            reasoning_effort=request.reasoning_effort,
            extra=extra,
        )
        return await self._backend.complete(forwarded)

    async def __call__(self, request: ExpertChatRequest) -> ExpertChatResult:
        return await self.complete(request)


def resolve_launch_receipt_path(receipt_path: str | Path | None = None) -> Path | None:
    """Return the configured llama.cpp launch receipt path, if any."""
    if receipt_path is not None:
        cleaned = str(receipt_path).strip()
        return Path(cleaned) if cleaned else None
    env_value = os.environ.get(LLAMA_CPP_LAUNCH_RECEIPT_ENV, "").strip()
    return Path(env_value) if env_value else None


def resolve_llama_cpp_runtime(
    receipt_path: str | Path | None = None,
    *,
    verify_hashes: bool = True,
    process_verifier: ProcessVerifier | None = None,
    transport: Any | None = None,
    ledger: CostLedger | None = None,
    timeout_seconds: int | None = None,
) -> ResolvedLlamaCppRuntime | None:
    """Resolve and verify an admitted native llama.cpp runtime when pinned.

    Returns ``None`` only when no launch receipt is configured. When a receipt
    path is configured, admission failures raise fail-closed rather than falling
    back silently to another backend.
    """
    if timeout_seconds is not None and (type(timeout_seconds) is not int or not 30 <= timeout_seconds <= 1800):
        raise LlamaCppAdmissionError("Native timeout must be 30–1800 seconds", reason="invalid_request")
    path = resolve_launch_receipt_path(receipt_path)
    if path is None:
        return None
    receipt = load_launch_receipt(path)
    verify_llama_cpp_admission_sync(
        receipt,
        verify_hashes=verify_hashes,
        process_verifier=process_verifier,
        transport=transport,
    )
    backend = LlamaCppBackend(
        receipt,
        process_verifier=process_verifier,
        transport=transport,
        ledger=ledger,
        timeout=float(timeout_seconds) if timeout_seconds is not None else DEFAULT_LLAMA_CPP_TIMEOUT_S,
    )
    return ResolvedLlamaCppRuntime(receipt_path=path, receipt=receipt, backend=backend)


def make_llama_cpp_study_completion(
    runtime: ResolvedLlamaCppRuntime,
    *,
    max_tokens: int = _DEFAULT_MAX_TOKENS,
    reasoning_budget_tokens: int | None = None,
) -> Callable[[str], Awaitable[str]]:
    """Build a study/brief completion callable backed by an admitted llama.cpp runtime."""
    return _StudyLlamaCppCompletion(
        backend=runtime.backend, max_tokens=max_tokens, reasoning_budget_tokens=reasoning_budget_tokens
    )


def make_llama_cpp_consult_client(
    runtime: ResolvedLlamaCppRuntime,
    *,
    default_max_tokens: int = _DEFAULT_MAX_TOKENS,
) -> LlamaCppConsultClient:
    """Build a consult synthesis client backed by an admitted llama.cpp runtime."""
    return LlamaCppConsultClient(backend=runtime.backend, default_max_tokens=default_max_tokens)
