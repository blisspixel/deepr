"""MCP helper for expert council consultation."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Mapping
from dataclasses import replace
from math import isfinite
from typing import Any

from deepr.experts import consult as consult_core
from deepr.experts.consult_transaction import (
    DEFAULT_CONSULT_MAX_ELAPSED_SECONDS,
    MAX_CONSULT_MAX_ELAPSED_SECONDS,
    ConsultElapsedLimitError,
    ConsultStorageError,
    execute_consult_transaction,
    requested_consult_capacity,
)
from deepr.experts.preparation_contracts import PreparationRequest

CONSULT_EXPERTS_OUTPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": [
        "schema_version",
        "kind",
        "contract",
        "question",
        "answer",
        "experts_consulted",
        "perspectives",
        "agreements",
        "disagreements",
        "cost_usd",
        "capacity",
        "trace",
        "collaboration",
    ],
    "properties": {
        "schema_version": {"const": consult_core.CONSULT_SCHEMA_VERSION},
        "kind": {"const": consult_core.CONSULT_KIND},
        "synthesis_status": {"type": "string"},
        "synthesis_error_type": {"type": "string"},
        "synthesis_stop_reason": {"type": "string"},
        "response_form": {"type": "object"},
        "answer_citations": {"type": "object"},
        "cost_usd": {"type": "number", "minimum": 0},
        "capacity": {
            "type": "object",
            "required": ["synthesis_backend", "provider", "model", "live_metered_fallback"],
            "properties": {
                "synthesis_backend": {"type": "string", "enum": ["api", "local", "plan"]},
                "provider": {"type": "string"},
                "model": {"type": ["string", "null"]},
                "live_metered_fallback": {"type": "boolean"},
            },
            "additionalProperties": True,
        },
    },
    "additionalProperties": True,
}

CONSULT_EXPERTS_INPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "question": {"type": "string", "description": "The question to put to the expert team"},
        "experts": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Optional explicit expert names; omit to auto-select relevant experts",
        },
        "max_experts": {
            "type": "integer",
            "description": (
                "Max experts when auto-selecting (capped at 10). Default 3; pass a higher "
                "value for a wider cross-domain fan-out. Ignored when 'experts' is given."
            ),
            "default": 3,
            "minimum": 1,
            "maximum": 10,
        },
        "budget": {
            "type": "number",
            "minimum": 0,
            "description": (
                "USD ceiling. Retained for API contract preview, but it never authorizes "
                "production metered dispatch. Zero is valid for local or plan."
            ),
        },
        "synthesis_backend": {
            "type": "string",
            "enum": ["api", "local", "plan"],
            "description": (
                "Defaults to local. API is a compatibility value that returns METERED_API_DISABLED before a "
                "consult transaction or provider client is created."
            ),
            "default": "local",
        },
        "allow_metered_api": {
            "type": "boolean",
            "default": False,
            "description": "Legacy compatibility input. It cannot authorize metered API synthesis.",
        },
        "confirm_metered_cost": {
            "type": "boolean",
            "default": False,
            "description": "Legacy compatibility input. It cannot authorize metered API synthesis.",
        },
        "provider": {
            "type": "string",
            "enum": ["openai", "anthropic"],
            "description": "Compatibility input only. Metered API synthesis is disabled.",
        },
        "model": {
            "type": "string",
            "description": "Compatibility input only. Metered API synthesis is disabled.",
        },
        "local_model": {
            "type": "string",
            "description": "Explicit local model override. Otherwise one named local profile wins, then environment/inventory.",
        },
        "plan": {
            "type": "string",
            "description": (
                "Plan-quota backend id when synthesis_backend='plan'. No production plan "
                "adapter is execution-eligible. The fleet-seat profile accepts local only."
            ),
        },
        "plan_model": {
            "type": "string",
            "description": "Optional model hint for the plan-quota CLI.",
        },
        "max_elapsed_seconds": {
            "type": "number",
            "exclusiveMinimum": 0,
            "maximum": MAX_CONSULT_MAX_ELAPSED_SECONDS,
            "default": DEFAULT_CONSULT_MAX_ELAPSED_SECONDS,
            "description": (
                "Cumulative ceiling for cancellable consult work and lifecycle checkpoints. "
                "Durable writes are awaited off the event loop and lock waits are bounded separately; "
                "no backend fallback occurs."
            ),
        },
        "idempotency_key": {
            "type": "string",
            "description": (
                "Optional caller request key for retry deduplication on synchronous or Tasks calls "
                "(also accepted via _meta['io.modelcontextprotocol/requestKey'])."
            ),
        },
    },
    "required": ["question"],
}

PREPARATION_UNSET = object()
_PREPARATION_SCHEMA = PreparationRequest.model_json_schema()
CONSULT_EXPERTS_INPUT_SCHEMA["$defs"] = _PREPARATION_SCHEMA.pop("$defs", {})
_PREPARATION_SCHEMA["properties"]["enabled"]["const"] = True
CONSULT_EXPERTS_INPUT_SCHEMA["properties"]["preparation"] = _PREPARATION_SCHEMA


def _preparation_admission(value: object, experts: list[str], backend: str, budget: float) -> tuple[Any, list[str]]:
    from deepr.config import runtime_data_path
    from deepr.experts.preparation_service import PreparationAdmission
    from deepr.experts.profile_store import ExpertStore
    from deepr.mcp.request_context import current_mcp_request_identity, prepared_request_scope

    if backend != "local" or budget != 0 or len(experts) != 1 or not experts[0].strip():
        raise ValueError("Prepared consultation requires one explicit expert and zero-cost local capacity")
    identity = current_mcp_request_identity()
    # Validate actual transport authentication before profile lookup. Canonical
    # expert admission follows the read-only alias lookup, before private work.
    authority_probe = identity.expert_allowlist[0] if identity is not None and identity.expert_allowlist else experts[0]
    prepared_request_scope(authority_probe)
    if not isinstance(value, dict):
        raise ValueError("Preparation must be an object")
    request = PreparationRequest.from_json(json.dumps(value, allow_nan=False).encode("utf-8"))
    profile = ExpertStore(create=False).load(experts[0], persist_migration=False)
    if profile is None:
        raise ValueError("Prepared expert unavailable")
    canonical = profile.name
    owner = prepared_request_scope(canonical)
    return PreparationAdmission(request=request, owner=owner, root=runtime_data_path("preparation").absolute()), [
        canonical
    ]


def _error(code: str, message: str, *, retryable: bool = False, trace_id: str = "") -> dict[str, Any]:
    payload = {
        "error_code": code,
        "category": "internal",
        "retryable": retryable,
        "message": message,
    }
    if trace_id:
        payload["trace_id"] = trace_id
    return payload


def log_tool_execution_failure(logger: logging.Logger, name: str, arguments: dict[str, Any]) -> None:
    """Keep prepared exception bodies out of shared transport logs."""
    if name == "deepr_consult_experts" and "preparation" in arguments:
        logger.warning("Prepared consultation tool failed")
    else:
        logger.exception("Tool %s failed", name)


def _consult_exception(error: Exception, *, prepared: bool) -> dict[str, Any]:
    if prepared:
        if isinstance(error, consult_core.ConsultBackendError):
            return _error("PREPARATION_BACKEND_UNAVAILABLE", "Prepared local backend unavailable")
        if isinstance(error, ConsultElapsedLimitError):
            return _error("PREPARATION_ELAPSED_LIMIT", "Prepared consultation elapsed limit reached")
        if isinstance(error, ConsultStorageError):
            return _error("PREPARATION_STORAGE_FAILED", "Prepared consultation storage failed")
        return _error("PREPARATION_FAILED", "Prepared consultation failed")
    if isinstance(error, ConsultElapsedLimitError | ConsultStorageError):
        code = "CONSULT_ELAPSED_LIMIT" if isinstance(error, ConsultElapsedLimitError) else error.error_code
        return _error(code, str(error), retryable=error.retryable, trace_id=error.trace_id)
    code = "CONSULT_BACKEND_UNAVAILABLE" if isinstance(error, consult_core.ConsultBackendError) else "CONSULT_FAILED"
    return _error(code, str(error), trace_id=str(getattr(error, "consult_trace_id", "")))


def _runtime_type_error(
    *,
    question: object,
    synthesis_backend: object,
    experts: object,
    budget: object,
    max_elapsed_seconds: object,
    provider: object,
    model: object,
    local_model: object,
    plan: object,
    plan_model: object,
) -> dict[str, Any] | None:
    if not isinstance(question, str):
        return _error("INVALID_QUESTION", "question must be a string")
    if not isinstance(synthesis_backend, str):
        return _error("INVALID_BACKEND", "synthesis_backend must be one of: api, local, plan")
    if experts is not None and not isinstance(experts, list):
        return _error("INVALID_EXPERT_LIMIT", "experts must be an array of strings")
    if isinstance(experts, list) and any(not isinstance(expert, str) for expert in experts):
        return _error("INVALID_EXPERT_LIMIT", "experts must be an array of strings")
    if budget is not None and (isinstance(budget, bool) or not isinstance(budget, (int, float))):
        return _error("INVALID_BUDGET", "budget must be positive")
    if isinstance(max_elapsed_seconds, bool) or not isinstance(max_elapsed_seconds, (int, float)):
        return _error(
            "INVALID_ELAPSED_LIMIT",
            "max_elapsed_seconds must be finite, greater than zero, and no more than 21600",
        )
    optional_strings = (provider, model, local_model, plan, plan_model)
    if any(value is not None and not isinstance(value, str) for value in optional_strings):
        return _error(
            "INVALID_BACKEND",
            "provider, model, local_model, plan, and plan_model must be strings when provided",
        )
    return None


def _request_validation_error(
    *,
    backend_mode: str,
    experts: list[str] | None,
    max_experts: int,
    budget: float,
    provider: str | None,
    model: str | None,
    plan: str | None,
    max_elapsed_seconds: float,
) -> dict[str, Any] | None:
    if backend_mode not in {"api", "local", "plan"}:
        return _error("INVALID_BACKEND", "synthesis_backend must be one of: api, local, plan")
    if isinstance(max_experts, bool) or not isinstance(max_experts, int) or not 1 <= max_experts <= 10:
        return _error("INVALID_EXPERT_LIMIT", "max_experts must be an integer between 1 and 10")
    if len(experts or []) > 10:
        return _error("INVALID_EXPERT_LIMIT", "explicit expert roster cannot exceed 10")
    if isinstance(budget, bool) or not isfinite(budget) or budget < 0 or (budget <= 0 and backend_mode == "api"):
        return _error("INVALID_BUDGET", "budget must be positive")
    if (
        isinstance(max_elapsed_seconds, bool)
        or not isfinite(max_elapsed_seconds)
        or max_elapsed_seconds <= 0
        or max_elapsed_seconds > MAX_CONSULT_MAX_ELAPSED_SECONDS
    ):
        return _error(
            "INVALID_ELAPSED_LIMIT",
            "max_elapsed_seconds must be finite, greater than zero, and no more than 21600",
        )
    if backend_mode == "plan" and not plan:
        return _error("INVALID_BACKEND", "plan is required when synthesis_backend='plan'")
    if backend_mode != "api" and (provider or model):
        return _error("INVALID_BACKEND", "provider and model are only valid when synthesis_backend='api'")
    return None


def _requested_capacity(
    *,
    backend_mode: str,
    provider: str | None,
    model: str | None,
    local_model: str | None,
    plan: str | None,
    plan_model: str | None,
) -> dict[str, Any]:
    if backend_mode == "local":
        capacity_provider = "local"
        capacity_model = local_model or ""
    elif backend_mode == "plan":
        capacity_provider = f"plan_quota:{plan}"
        capacity_model = plan_model or ""
    else:
        capacity_provider = provider or "openai"
        capacity_model = model or ""
    return requested_consult_capacity(
        backend_mode=backend_mode,
        provider=capacity_provider,
        model=capacity_model,
    )


def _blocked_consult_backend(backend_mode: str) -> dict[str, Any] | None:
    """Refuse seat non-local backends and metered API synthesis before any client exists."""
    from deepr.mcp.seat_consumer import seat_local_only_error

    seat_error = seat_local_only_error(backend_mode, field="synthesis_backend")
    if seat_error is not None:
        return seat_error
    if backend_mode != "api":
        return None
    return _error(
        "METERED_API_DISABLED",
        "Metered API synthesis is disabled for expert consults. Use synthesis_backend='local' or an "
        "explicit safety-eligible plan. No consult transaction or provider client was created.",
    )


def _validate_consult_inputs(
    *,
    question: object,
    synthesis_backend: object,
    experts: object,
    budget: object,
    max_elapsed_seconds: object,
    provider: object,
    model: object,
    local_model: object,
    plan: object,
    plan_model: object,
    max_experts: int,
) -> tuple[dict[str, Any] | None, str, float]:
    runtime_error = _runtime_type_error(
        question=question,
        synthesis_backend=synthesis_backend,
        experts=experts,
        budget=budget,
        max_elapsed_seconds=max_elapsed_seconds,
        provider=provider,
        model=model,
        local_model=local_model,
        plan=plan,
        plan_model=plan_model,
    )
    if runtime_error is not None:
        return runtime_error, "", 0.0

    backend_mode = str(synthesis_backend).strip().lower()
    blocked = _blocked_consult_backend(backend_mode)
    if blocked is not None:
        return blocked, backend_mode, 0.0

    effective_budget = 0.0 if budget is None else float(budget)  # type: ignore[arg-type]
    validation_error = _request_validation_error(
        backend_mode=backend_mode,
        experts=list(experts) if isinstance(experts, list) else None,
        max_experts=max_experts,
        budget=effective_budget,
        provider=provider if isinstance(provider, str) or provider is None else None,
        model=model if isinstance(model, str) or model is None else None,
        plan=plan if isinstance(plan, str) or plan is None else None,
        max_elapsed_seconds=float(max_elapsed_seconds),  # type: ignore[arg-type]
    )
    return validation_error, backend_mode, effective_budget


def validate_consult_task_arguments(arguments: Mapping[str, Any]) -> dict[str, Any] | None:
    """Validate consult arguments using the same rules as synchronous execution."""
    max_experts_raw = arguments.get("max_experts", 3)
    err, _, _ = _validate_consult_inputs(
        question=arguments.get("question", ""),
        synthesis_backend=arguments.get("synthesis_backend", "local"),
        experts=arguments.get("experts"),
        budget=arguments.get("budget"),
        max_elapsed_seconds=arguments.get("max_elapsed_seconds", DEFAULT_CONSULT_MAX_ELAPSED_SECONDS),
        provider=arguments.get("provider"),
        model=arguments.get("model"),
        local_model=arguments.get("local_model"),
        plan=arguments.get("plan"),
        plan_model=arguments.get("plan_model"),
        max_experts=max_experts_raw,
    )
    return err


async def consult_experts_tool(
    *,
    question: str,
    experts: list[str] | None = None,
    max_experts: int = 3,
    budget: float | None = None,
    synthesis_backend: str = "local",
    provider: str | None = None,
    model: str | None = None,
    local_model: str | None = None,
    plan: str | None = None,
    plan_model: str | None = None,
    allow_metered_api: bool = False,
    confirm_metered_cost: bool = False,
    max_elapsed_seconds: float = DEFAULT_CONSULT_MAX_ELAPSED_SECONDS,
    idempotency_key: str | None = None,
    preparation: Any = PREPARATION_UNSET,
) -> dict[str, Any]:
    """Run the MCP expert council consult tool."""
    from deepr.mcp.consult_tasks import (
        build_consult_progress_callback,
        deduplicate_sync_consult,
        extract_consult_request_key,
    )

    request_key, key_err = extract_consult_request_key(idempotency_key)
    if key_err is not None:
        return _error("INVALID_IDEMPOTENCY_KEY", key_err)

    validation_error, backend_mode, effective_budget = _validate_consult_inputs(
        question=question,
        synthesis_backend=synthesis_backend,
        experts=experts,
        budget=budget,
        max_elapsed_seconds=max_elapsed_seconds,
        provider=provider,
        model=model,
        local_model=local_model,
        plan=plan,
        plan_model=plan_model,
        max_experts=max_experts,
    )
    if validation_error is not None:
        return validation_error

    requested_experts = list(experts or [])
    preparation_options: dict[str, Any] = {}
    if preparation is not PREPARATION_UNSET:
        try:
            admission, requested_experts = _preparation_admission(
                preparation, requested_experts, backend_mode, effective_budget
            )
        except Exception:
            return _error("PREPARATION_REFUSED", "Prepared consultation admission refused")
        preparation_options["preparation"] = admission
    capacity_request = _requested_capacity(
        backend_mode=backend_mode,
        provider=provider,
        model=model,
        local_model=local_model,
        plan=plan,
        plan_model=plan_model,
    )

    async def build_backend() -> consult_core.ConsultSynthesisBackend:
        resolved_local_model = local_model
        selection = ""
        if backend_mode == "local":
            resolved_local_model, selection = await consult_core.resolve_consult_local_model(
                requested_experts, local_model
            )
        backend = await asyncio.to_thread(
            consult_core.build_synthesis_backend,
            use_local=backend_mode == "local",
            local_model=resolved_local_model,
            plan_backend=plan if backend_mode == "plan" else None,
            plan_model=plan_model,
            api_provider=provider if backend_mode == "api" else None,
            api_model=model if backend_mode == "api" else None,
        )
        return replace(backend, model_selection=selection) if backend_mode == "local" else backend

    progress_cb = build_consult_progress_callback()
    progress_options: dict[str, Any] = {"on_heartbeat": progress_cb} if progress_cb is not None else {}

    async def _run_once() -> dict[str, Any]:
        try:
            return await execute_consult_transaction(
                question=question,
                requested_experts=requested_experts,
                max_experts=max_experts,
                budget=effective_budget,
                backend_mode=backend_mode,
                backend_factory=build_backend,
                requested_capacity=capacity_request,
                max_elapsed_seconds=max_elapsed_seconds,
                run_consult_fn=consult_core.run_consult,
                **progress_options,
                **preparation_options,
            )
        except Exception as exc:
            return _consult_exception(exc, prepared=preparation is not PREPARATION_UNSET)

    canonical_args = {
        "question": question,
        "experts": requested_experts,
        "max_experts": max_experts,
        "budget": effective_budget,
        "synthesis_backend": backend_mode,
        "provider": provider,
        "model": model,
        "local_model": local_model,
        "plan": plan,
        "plan_model": plan_model,
        "max_elapsed_seconds": max_elapsed_seconds,
        "preparation": preparation if preparation is not PREPARATION_UNSET else None,
    }
    return await deduplicate_sync_consult(
        request_key=request_key,
        canonical_args=canonical_args,
        runner=_run_once,
        conflict_error=lambda message: _error("IDEMPOTENCY_CONFLICT", message),
    )
