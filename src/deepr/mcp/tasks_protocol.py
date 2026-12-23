"""Protocol dispatch bridge for the MCP Tasks extension (2026-07-28).

Connects ``tasks/get``, ``tasks/update``, ``tasks/cancel``, and task-augmented
``tools/call`` execution to ``MCPTaskStore`` and ``DeeprMCPServer``.

Safety and compatibility invariants:
- Non-declaring clients (legacy or modern without ``io.modelcontextprotocol/tasks``
  in per-request ``_meta``) never receive ``CreateTaskResult`` and receive
  ``-32021`` when invoking ``tasks/*``.
- Task augmentation never bypasses tool allowlists, scoped-key checks, or
  metered API blocks: validation and admission run before any durable task row
  is committed, and the task row is committed before ``CreateTaskResult`` is
  returned.
- Reading a task, answering an elicitation, or resuming a task grants no new
  metered dispatch or canonical write authority.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from deepr.mcp import protocol_modern as pm
from deepr.mcp.request_context import MCPRequestIdentity, current_mcp_request_identity
from deepr.mcp.tasks_store import (
    DEFAULT_POLL_INTERVAL_MS,
    DEFAULT_TASK_TTL_MS,
    MAX_TASK_ID_LENGTH,
    MCPTaskRecord,
    MCPTaskStore,
    TaskAccessDeniedError,
    TaskConflictError,
    TaskExpiredError,
    TaskUpdateOutcome,
)

if TYPE_CHECKING:
    from deepr.mcp.server import DeeprMCPServer

TASK_ELIGIBLE_TOOLS: frozenset[str] = frozenset({"deepr_research", "deepr_agentic_research", "deepr_consult_experts"})


@dataclass
class AdmittedTaskSubmission:
    """Validated, admitted task specification returned by a task runner before commit."""

    job_id: str
    bounds: dict[str, Any]
    trace_id: str = ""
    artifact_refs: dict[str, Any] = field(default_factory=dict)
    expert_scope: tuple[str, ...] = ()
    request_key: str | None = None
    status_message: str = "Research task admitted and working."
    ttl_ms: int | None = DEFAULT_TASK_TTL_MS
    poll_interval_ms: int | None = DEFAULT_POLL_INTERVAL_MS
    goal: str = ""
    model: str = ""
    estimated_cost: float = 0.0
    on_start: Callable[[MCPTaskRecord, MCPTaskStore], Awaitable[None]] | None = None
    on_resume: Callable[[MCPTaskRecord, TaskUpdateOutcome, MCPTaskStore], Awaitable[None]] | None = None
    on_cancel: Callable[[MCPTaskRecord, MCPTaskStore], Awaitable[bool]] | None = None


TaskAdmissionHandler = Callable[
    ["DeeprMCPServer", str, dict[str, Any], MCPRequestIdentity | None],
    Awaitable[AdmittedTaskSubmission | None],
]


def client_supports_tasks(context: pm.ModernRequestContext | None) -> bool:
    """True when the current modern request declares ``io.modelcontextprotocol/tasks``."""
    if context is None:
        return False
    extensions = context.client_capabilities.get("extensions")
    return isinstance(extensions, dict) and pm.TASKS_EXTENSION in extensions


def require_tasks_capability(context: pm.ModernRequestContext | None) -> None:
    """Raise ``-32021`` when the request omitted the Tasks client capability."""
    if not client_supports_tasks(context):
        raise pm.missing_client_capability_error({pm.TASKS_EXTENSION: {}})


def _require_task_id(params: dict[str, Any]) -> str:
    task_id = params.get("taskId")
    if not isinstance(task_id, str) or not task_id.strip() or len(task_id.strip()) > MAX_TASK_ID_LENGTH:
        raise pm.JsonRpcProtocolError(pm.INVALID_PARAMS_CODE, "taskId must be a bounded non-empty string")
    return task_id.strip()


def build_call_tool_result(payload: dict[str, Any], *, is_error: bool | None = None) -> dict[str, Any]:
    """Build a standard MCP ``CallToolResult`` matching ``_handle_tools_call``."""
    detected_error = is_error if is_error is not None else bool(payload.get("error") or payload.get("error_code"))
    return {
        "content": [{"type": "text", "text": json.dumps(payload, default=str)}],
        "isError": detected_error,
        "structuredContent": payload,
    }


def _extract_request_key(params: dict[str, Any], arguments: dict[str, Any]) -> str | None:
    meta = params.get("_meta")
    if isinstance(meta, dict):
        raw_meta_key = meta.get("io.modelcontextprotocol/requestKey") or meta.get("idempotencyKey")
        if isinstance(raw_meta_key, str) and raw_meta_key.strip():
            return raw_meta_key.strip()
    raw_arg_key = arguments.get("idempotency_key")
    if isinstance(raw_arg_key, str) and raw_arg_key.strip():
        return raw_arg_key.strip()
    return None


def _admit_tool_call_policy(server: DeeprMCPServer, tool_name: str, arguments: dict[str, Any]) -> None:
    """Run existing allowlist, confirmation, and argument checks before task creation."""
    import os

    from deepr.mcp.tool_call_admission import invalid_argument_response

    if tool_name not in server.available_tool_names():
        raise pm.JsonRpcProtocolError(pm.INVALID_PARAMS_CODE, f"Tool '{tool_name}' is not available in current mode")
    validation = server.tool_allowlist.validate_tool_call(tool_name)
    if not validation["allowed"]:
        raise pm.JsonRpcProtocolError(pm.INVALID_PARAMS_CODE, str(validation.get("reason") or "Tool call blocked"))
    if invalid_argument_response(tool_name, arguments) is not None:
        raise pm.JsonRpcProtocolError(pm.INVALID_PARAMS_CODE, f"Invalid arguments for tool '{tool_name}'")
    if validation.get("requires_confirmation"):
        identity = current_mcp_request_identity()
        trusted_stdio = (
            identity is not None
            and identity.transport == "stdio"
            and identity.authenticated
            and identity.authentication == "stdio"
        )
        operator_opt_in = os.environ.get("DEEPR_MCP_AUTO_APPROVE", "").strip().lower() in ("1", "true", "yes")
        if not (trusted_stdio and operator_opt_in):
            raise pm.JsonRpcProtocolError(
                pm.INVALID_PARAMS_CODE,
                str(validation.get("reason") or f"Tool '{tool_name}' requires confirmation"),
            )


async def _start_created_task(
    server: DeeprMCPServer,
    tool_name: str,
    record: MCPTaskRecord,
    submission: AdmittedTaskSubmission,
) -> MCPTaskRecord:
    """Register job state and invoke any startup hook for a newly created task."""
    from deepr.core.cost_caps import unattended_paid_api_scope
    from deepr.mcp.state.job_manager import JobPhase

    await server.resource_handler.jobs.create_job(
        job_id=record.job_id,
        goal=submission.goal or f"{tool_name}:{record.job_id}",
        model=submission.model or "synthetic",
        estimated_cost=submission.estimated_cost,
        estimated_time="async",
        owner_id=record.owner_id if record.authentication == "scoped_key" else None,
    )
    await server.resource_handler.jobs.update_phase(record.job_id, JobPhase.EXECUTING)
    state = server.resource_handler.jobs.get_state(record.job_id)
    if state is not None:
        state.metadata["trace_id"] = record.trace_id
        state.metadata["mcp_task_id"] = record.task_id
    server.resource_handler.persist_job(record.job_id)

    server._task_hooks[record.task_id] = {
        "on_resume": submission.on_resume,
        "on_cancel": submission.on_cancel,
    }
    if submission.on_start is None:
        return record
    try:
        with unattended_paid_api_scope():
            await submission.on_start(record, server.task_store)
    except Exception as exc:
        server._task_hooks.pop(record.task_id, None)
        server.task_store.fail_task(
            record.task_id,
            error={"code": -32603, "message": f"Task startup failed: {type(exc).__name__}"},
            status_message="Task startup failed safely.",
        )
        await server.resource_handler.jobs.update_phase(record.job_id, JobPhase.FAILED)
        server.resource_handler.persist_job(record.job_id)
        raise
    latest = server.task_store.get_task_internal(record.task_id)
    if latest is None:
        return record
    if latest.is_terminal:
        server._task_hooks.pop(record.task_id, None)
    return latest


async def maybe_dispatch_task_tool_call(
    server: DeeprMCPServer,
    params: dict[str, Any],
    context: pm.ModernRequestContext | None,
) -> dict[str, Any] | None:
    """Optionally materialize a durable task for a Tasks-capable ``tools/call``.

    Returns a ``CreateTaskResult`` dict (``resultType: "task"``) only when:
    1. The request is modern and explicitly declared ``io.modelcontextprotocol/tasks``.
    2. The tool has a registered admitted task runner on ``server._task_runners``.
    3. The runner validates and admits the request without bypassing spend/policy gates.

    Returns ``None`` to fall through to normal synchronous ``_handle_tools_call``.
    """
    if not client_supports_tasks(context):
        return None
    tool_name = str(params.get("name", ""))
    runner = server._task_runners.get(tool_name)
    if runner is None and tool_name == "deepr_consult_experts":
        from deepr.mcp.consult_tasks import admit_local_consult_task

        runner = admit_local_consult_task
    if runner is None:
        return None
    raw_args = params.get("arguments")
    if raw_args is not None and not isinstance(raw_args, dict):
        raise pm.JsonRpcProtocolError(pm.INVALID_PARAMS_CODE, "arguments must be an object")
    arguments = dict(raw_args) if isinstance(raw_args, dict) else {}
    _admit_tool_call_policy(server, tool_name, arguments)

    from deepr.core.cost_caps import unattended_paid_api_scope

    identity = current_mcp_request_identity()
    with unattended_paid_api_scope():
        submission = await runner(server, tool_name, arguments, identity)
    if submission is None:
        return None

    request_key = submission.request_key or _extract_request_key(params, arguments)
    trace_id = submission.trace_id or uuid.uuid4().hex[:16]
    try:
        record, created = server.task_store.create_or_reconcile_task(
            job_id=submission.job_id,
            tool_name=tool_name,
            arguments=arguments,
            identity=identity,
            bounds=submission.bounds,
            trace_id=trace_id,
            artifact_refs=submission.artifact_refs,
            expert_scope=submission.expert_scope,
            request_key=request_key,
            status_message=submission.status_message,
            ttl_ms=submission.ttl_ms,
            poll_interval_ms=submission.poll_interval_ms,
        )
    except (TaskAccessDeniedError, TaskConflictError, TaskExpiredError) as exc:
        raise pm.JsonRpcProtocolError(pm.INVALID_PARAMS_CODE, str(exc)) from exc

    result_record = await _start_created_task(server, tool_name, record, submission) if created else record
    return result_record.to_create_task_result()


async def handle_tasks_get(server: DeeprMCPServer, params: dict[str, Any]) -> dict[str, Any]:
    """Handle ``tasks/get`` under the 2026-07-28 Tasks specification."""
    context = pm.modern_request_context(params)
    require_tasks_capability(context)
    task_id = _require_task_id(params)
    identity = current_mcp_request_identity()
    try:
        record, pending = server.task_store.get_task_authorized(task_id, identity)
    except (TaskAccessDeniedError, TaskExpiredError) as exc:
        raise pm.JsonRpcProtocolError(pm.INVALID_PARAMS_CODE, str(exc)) from exc
    return record.to_detailed_task(pending)


async def handle_tasks_update(server: DeeprMCPServer, params: dict[str, Any]) -> dict[str, Any]:
    """Handle ``tasks/update`` with durable one-time input handling."""
    context = pm.modern_request_context(params)
    require_tasks_capability(context)
    task_id = _require_task_id(params)
    input_responses = params.get("inputResponses")
    if not isinstance(input_responses, dict):
        raise pm.JsonRpcProtocolError(pm.INVALID_PARAMS_CODE, "inputResponses must be an object")
    identity = current_mcp_request_identity()
    try:
        outcome = server.task_store.apply_input_responses(task_id, identity, input_responses)
    except (TaskAccessDeniedError, TaskExpiredError, TaskConflictError) as exc:
        raise pm.JsonRpcProtocolError(pm.INVALID_PARAMS_CODE, str(exc)) from exc

    from deepr.core.cost_caps import unattended_paid_api_scope

    hooks = server._task_hooks.get(task_id, {})
    on_resume = hooks.get("on_resume")
    if outcome.resumed_working and on_resume is not None:
        try:
            with unattended_paid_api_scope():
                await on_resume(outcome.task, outcome, server.task_store)
        except Exception as exc:
            from deepr.mcp.state.job_manager import JobPhase

            server._task_hooks.pop(task_id, None)
            server.task_store.fail_task(
                task_id,
                error={"code": -32603, "message": f"Task resume failed: {type(exc).__name__}"},
                status_message="Task resume failed safely.",
            )
            await server.resource_handler.jobs.update_phase(outcome.task.job_id, JobPhase.FAILED)
            server.resource_handler.persist_job(outcome.task.job_id)
            await server.task_store.notify_task(task_id)
            raise
    cancelled = outcome.task.status == "cancelled" or bool(outcome.declined_keys)
    if cancelled or outcome.resumed_working:
        if cancelled:
            from deepr.mcp.state.job_manager import JobPhase

            await server.resource_handler.jobs.update_phase(outcome.task.job_id, JobPhase.CANCELLED)
            server.resource_handler.persist_job(outcome.task.job_id)
        await server.task_store.notify_task(task_id)
    latest = server.task_store.get_task_internal(task_id)
    if latest is not None and latest.is_terminal:
        server._task_hooks.pop(task_id, None)
    return {}


async def handle_tasks_cancel(server: DeeprMCPServer, params: dict[str, Any]) -> dict[str, Any]:
    """Handle cooperative ``tasks/cancel`` without clobbering terminal wins."""
    context = pm.modern_request_context(params)
    require_tasks_capability(context)
    task_id = _require_task_id(params)
    identity = current_mcp_request_identity()
    try:
        record, should_stop = server.task_store.request_cancel(task_id, identity)
    except (TaskAccessDeniedError, TaskExpiredError) as exc:
        raise pm.JsonRpcProtocolError(pm.INVALID_PARAMS_CODE, str(exc)) from exc

    if should_stop:
        from deepr.mcp.state.job_manager import JobPhase

        hooks = server._task_hooks.get(task_id, {})
        on_cancel = hooks.get("on_cancel")
        stopped = True
        if on_cancel is not None:
            from deepr.core.cost_caps import unattended_paid_api_scope

            with unattended_paid_api_scope():
                stopped = bool(await on_cancel(record, server.task_store))
        if stopped:
            final = server.task_store.finalize_cancelled(
                task_id,
                status_message="Task cancelled by client request.",
            )
            if final.is_terminal:
                server._task_hooks.pop(task_id, None)
            if final.status == "cancelled":
                await server.resource_handler.jobs.update_phase(record.job_id, JobPhase.CANCELLED)
                server.resource_handler.persist_job(record.job_id)
                await server.task_store.notify_task(task_id)
    return {}


__all__ = [
    "TASK_ELIGIBLE_TOOLS",
    "AdmittedTaskSubmission",
    "TaskAdmissionHandler",
    "build_call_tool_result",
    "client_supports_tasks",
    "handle_tasks_cancel",
    "handle_tasks_get",
    "handle_tasks_update",
    "maybe_dispatch_task_tool_call",
    "require_tasks_capability",
]
