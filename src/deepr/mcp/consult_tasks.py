"""MCP Tasks runner, progress notifications, and sync request-key dedup for local consults."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import uuid
from collections import OrderedDict
from collections.abc import Awaitable, Callable, Iterator, Mapping
from contextlib import contextmanager, suppress
from contextvars import ContextVar, Token
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any
from weakref import WeakKeyDictionary

from deepr.experts.consult_lifecycle import LifecyclePhase
from deepr.experts.consult_transaction import (
    DEFAULT_CONSULT_MAX_ELAPSED_SECONDS,
    MAX_CONSULT_MAX_ELAPSED_SECONDS,
)
from deepr.mcp import protocol_modern as pm
from deepr.mcp.request_context import (
    MCPRequestIdentity,
    bind_mcp_request_identity,
    current_mcp_request_identity,
    reset_mcp_request_identity,
)
from deepr.mcp.tasks_protocol import AdmittedTaskSubmission, build_call_tool_result
from deepr.mcp.tasks_store import DEFAULT_POLL_INTERVAL_MS, DEFAULT_TASK_TTL_MS, MCPTaskRecord, MCPTaskStore

if TYPE_CHECKING:
    from deepr.mcp.server import DeeprMCPServer

logger = logging.getLogger(__name__)

MAX_CONCURRENT_LOCAL_CONSULT_TASKS = 2
MAX_SYNC_CONSULT_CACHE_ENTRIES = 256
MAX_CONSULT_REQUEST_KEY_LENGTH = 256

ProgressEmitter = Callable[[dict[str, Any]], Awaitable[None]]

_ALLOWED_CONSULT_ARGS = frozenset(
    {
        "question",
        "experts",
        "max_experts",
        "budget",
        "synthesis_backend",
        "provider",
        "model",
        "local_model",
        "plan",
        "plan_model",
        "allow_metered_api",
        "confirm_metered_cost",
        "max_elapsed_seconds",
        "preparation",
    }
)

_current_request_meta: ContextVar[dict[str, Any] | None] = ContextVar("deepr_mcp_request_meta", default=None)
_current_progress_emitter: ContextVar[ProgressEmitter | None] = ContextVar(
    "deepr_mcp_progress_emitter",
    default=None,
)


def current_mcp_request_meta() -> dict[str, Any] | None:
    """Return the active request's ``_meta`` mapping, if bound."""
    return _current_request_meta.get()


def bind_mcp_request_meta(meta: Mapping[str, Any] | None) -> Token[dict[str, Any] | None]:
    """Bind request ``_meta`` for progress tokens and request keys."""
    copied = dict(meta) if isinstance(meta, Mapping) else None
    return _current_request_meta.set(copied)


def reset_mcp_request_meta(token: Token[dict[str, Any] | None]) -> None:
    _current_request_meta.reset(token)


@contextmanager
def mcp_request_meta_scope(meta: Mapping[str, Any] | None) -> Iterator[None]:
    token = bind_mcp_request_meta(meta)
    try:
        yield
    finally:
        reset_mcp_request_meta(token)


def current_mcp_progress_emitter() -> ProgressEmitter | None:
    """Return the active transport callback for server notifications."""
    return _current_progress_emitter.get()


def bind_mcp_progress_emitter(emitter: ProgressEmitter | None) -> Token[ProgressEmitter | None]:
    return _current_progress_emitter.set(emitter)


def reset_mcp_progress_emitter(token: Token[ProgressEmitter | None]) -> None:
    _current_progress_emitter.reset(token)


@contextmanager
def mcp_progress_emitter_scope(emitter: ProgressEmitter | None) -> Iterator[None]:
    token = bind_mcp_progress_emitter(emitter)
    try:
        yield
    finally:
        reset_mcp_progress_emitter(token)


def extract_progress_token(meta: Mapping[str, Any] | None = None) -> str | int | None:
    """Extract a valid MCP ``progressToken`` (string or non-boolean integer)."""
    source = meta if meta is not None else current_mcp_request_meta()
    if not isinstance(source, Mapping):
        return None
    token = source.get("progressToken")
    if isinstance(token, str) and token.strip():
        return token
    if isinstance(token, int) and not isinstance(token, bool):
        return token
    return None


def build_consult_progress_callback() -> Callable[[LifecyclePhase], Awaitable[None]] | None:
    """Return a heartbeat callback that emits ``notifications/progress`` when requested."""
    token = extract_progress_token()
    emitter = current_mcp_progress_emitter()
    if token is None or emitter is None:
        return None

    tick = 0

    async def _on_heartbeat(phase: LifecyclePhase) -> None:
        nonlocal tick
        tick += 1
        await emitter(
            {
                "jsonrpc": "2.0",
                "method": "notifications/progress",
                "params": {
                    "progressToken": token,
                    "progress": float(tick),
                    "message": f"Consult phase: {phase.value}",
                },
            }
        )

    return _on_heartbeat


def extract_consult_request_key(idempotency_key: Any = None) -> tuple[str | None, str | None]:
    """Return ``(key, validation_error)`` from argument or ``_meta`` request key."""
    if idempotency_key is not None and not isinstance(idempotency_key, str):
        return None, "idempotency_key must be a string"
    raw: Any = idempotency_key
    if raw is None:
        meta = current_mcp_request_meta()
        if isinstance(meta, Mapping):
            raw = meta.get("io.modelcontextprotocol/requestKey") or meta.get("idempotencyKey")
            if raw is not None and not isinstance(raw, str):
                return None, "requestKey must be a string"
    if raw is None:
        return None, None
    cleaned = raw.strip()
    if not cleaned:
        return None, "idempotency_key must be non-empty when provided"
    if len(cleaned) > MAX_CONSULT_REQUEST_KEY_LENGTH:
        return None, f"idempotency_key cannot exceed {MAX_CONSULT_REQUEST_KEY_LENGTH} characters"
    return cleaned, None


def _sync_scope_key(request_key: str) -> tuple[str, str, str]:
    identity = current_mcp_request_identity()
    owner = identity.owner_id if identity is not None else "local:stdio"
    auth = identity.authentication if identity is not None else "stdio"
    return (owner, auth, request_key)


def _canonical_consult_digest(payload: Mapping[str, Any]) -> str:
    encoded = json.dumps(dict(payload), sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


@dataclass
class _SyncConsultEntry:
    digest: str
    task: asyncio.Task[dict[str, Any]] | None = None
    waiters: int = 0
    done_result: dict[str, Any] | None = None
    cancelled: bool = False


_sync_entries: OrderedDict[tuple[str, str, str], _SyncConsultEntry] = OrderedDict()
_sync_lock = asyncio.Lock()


def clear_sync_consult_cache_for_tests() -> None:
    """Clear in-memory sync consult deduplication entries between isolated tests."""
    _sync_entries.clear()


def _trim_completed_sync_entries() -> None:
    while len(_sync_entries) > MAX_SYNC_CONSULT_CACHE_ENTRIES:
        for key, entry in list(_sync_entries.items()):
            if entry.task is not None and entry.task.done() and entry.waiters <= 0:
                _sync_entries.pop(key, None)
                break
        else:
            break


async def _run_sync_entry(
    key: tuple[str, str, str],
    entry: _SyncConsultEntry,
    runner: Callable[[], Awaitable[dict[str, Any]]],
) -> dict[str, Any]:
    try:
        result = await runner()
        entry.done_result = dict(result)
        return result
    except asyncio.CancelledError:
        entry.cancelled = True
        raise
    finally:
        async with _sync_lock:
            _sync_entries.move_to_end(key)
            _trim_completed_sync_entries()


async def _await_sync_entry(key: tuple[str, str, str], entry: _SyncConsultEntry) -> dict[str, Any]:
    task = entry.task
    if task is None:
        raise RuntimeError("Sync consult entry has no active task")
    decremented = False
    try:
        result = await asyncio.shield(task)
        return dict(result)
    except asyncio.CancelledError:
        cancel_owner = False
        async with _sync_lock:
            if not decremented:
                entry.waiters = max(0, entry.waiters - 1)
                decremented = True
            if entry.waiters == 0 and not task.done():
                cancel_owner = True
        if cancel_owner:
            task.cancel()
            with suppress(asyncio.CancelledError, Exception):
                await task
            async with _sync_lock:
                _sync_entries.pop(key, None)
        raise
    finally:
        async with _sync_lock:
            if not decremented:
                entry.waiters = max(0, entry.waiters - 1)
                decremented = True


async def deduplicate_sync_consult(
    *,
    request_key: str | None,
    canonical_args: Mapping[str, Any],
    runner: Callable[[], Awaitable[dict[str, Any]]],
    conflict_error: Callable[[str], dict[str, Any]],
) -> dict[str, Any]:
    """Run or attach to an existing keyed synchronous consult without re-running failures."""
    if request_key is None:
        return await runner()

    scope_key = _sync_scope_key(request_key)
    digest = _canonical_consult_digest(canonical_args)

    async with _sync_lock:
        existing = _sync_entries.get(scope_key)
        if existing is not None:
            if existing.digest != digest:
                return conflict_error("Idempotency key already bound to different request arguments")
            if existing.done_result is not None:
                return dict(existing.done_result)
            if existing.cancelled or (existing.task is not None and existing.task.cancelled()):
                return conflict_error("Consult for this idempotency_key was cancelled; supply a new key to retry")
            entry = existing
        else:
            entry = _SyncConsultEntry(digest=digest)
            entry.task = asyncio.create_task(_run_sync_entry(scope_key, entry, runner))
            _sync_entries[scope_key] = entry
        entry.waiters += 1

    return await _await_sync_entry(scope_key, entry)


@dataclass
class _ConsultServerRuntime:
    active_tasks: dict[str, asyncio.Task[None]] = field(default_factory=dict)


_server_runtimes: WeakKeyDictionary[Any, _ConsultServerRuntime] = WeakKeyDictionary()


def _runtime_for(server: DeeprMCPServer) -> _ConsultServerRuntime:
    runtime = _server_runtimes.get(server)
    if runtime is None:
        runtime = _ConsultServerRuntime()
        _server_runtimes[server] = runtime
    return runtime


def _normalized_consult_ttl_ms(arguments: Mapping[str, Any]) -> int:
    raw = arguments.get("max_elapsed_seconds", DEFAULT_CONSULT_MAX_ELAPSED_SECONDS)
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return DEFAULT_TASK_TTL_MS
    clamped = min(max(float(raw), 1.0), float(MAX_CONSULT_MAX_ELAPSED_SECONDS))
    return max(DEFAULT_TASK_TTL_MS, int(clamped * 1000) + 60_000)


def _extract_expert_scope(arguments: Mapping[str, Any]) -> tuple[str, ...]:
    raw = arguments.get("experts")
    if not isinstance(raw, list):
        return ()
    return tuple(item.strip() for item in raw if isinstance(item, str) and item.strip())


def _filtered_consult_kwargs(arguments: Mapping[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in arguments.items() if k in _ALLOWED_CONSULT_ARGS}


async def _finalize_task_failure(
    server: DeeprMCPServer,
    task_store: MCPTaskStore,
    record: MCPTaskRecord,
    *,
    code: int,
    message: str,
    status_message: str,
) -> None:
    from deepr.mcp.state.job_manager import JobPhase

    task_store.fail_task(
        record.task_id,
        error={"code": code, "message": message},
        status_message=status_message,
    )
    await server.resource_handler.jobs.update_phase(record.job_id, JobPhase.FAILED)
    server.resource_handler.persist_job(record.job_id)


async def _execute_detached_local_consult(
    server: DeeprMCPServer,
    task_store: MCPTaskStore,
    record: MCPTaskRecord,
    kwargs: dict[str, Any],
    identity: MCPRequestIdentity | None,
    meta: dict[str, Any] | None,
    emitter: ProgressEmitter | None,
) -> None:
    from deepr.core.cost_caps import unattended_paid_api_scope
    from deepr.mcp.state.job_manager import JobPhase

    runtime = _runtime_for(server)
    identity_token = bind_mcp_request_identity(identity) if identity is not None else None
    meta_token = bind_mcp_request_meta(meta)
    emitter_token = bind_mcp_progress_emitter(emitter)
    try:
        with unattended_paid_api_scope():
            result = await server.consult_experts(**kwargs)
        is_error = isinstance(result, dict) and bool(result.get("error") or result.get("error_code"))
        call_result = build_call_tool_result(result, is_error=is_error)
        status_msg = (
            str(result.get("message") or result.get("error_code") or "Local consult completed with error.")
            if is_error
            else "Local consult completed."
        )
        phase = JobPhase.FAILED if is_error else JobPhase.COMPLETED
        trace_id = str(result.get("trace", {}).get("trace_id", "") if isinstance(result, dict) else "")
        artifacts = {"trace_id": trace_id} if trace_id else {}
        task_store.complete_task(
            record.task_id,
            result=call_result,
            status_message=status_msg,
            consumed={"cost_usd": 0.0},
            artifact_refs=artifacts,
        )
        await server.resource_handler.jobs.update_phase(record.job_id, phase)
        server.resource_handler.persist_job(record.job_id)
        await task_store.notify_task(record.task_id)
    except asyncio.CancelledError:
        task_store.finalize_cancelled(
            record.task_id,
            status_message="Local consult task cancelled.",
        )
        await server.resource_handler.jobs.update_phase(record.job_id, JobPhase.CANCELLED)
        server.resource_handler.persist_job(record.job_id)
        await task_store.notify_task(record.task_id)
    except Exception as exc:
        logger.exception("Detached local consult task %s failed", record.task_id)
        await _finalize_task_failure(
            server,
            task_store,
            record,
            code=-32603,
            message=f"Consult task failed: {type(exc).__name__}",
            status_message="Local consult task failed safely.",
        )
        await task_store.notify_task(record.task_id)
    finally:
        runtime.active_tasks.pop(record.task_id, None)
        server._task_hooks.pop(record.task_id, None)
        reset_mcp_progress_emitter(emitter_token)
        reset_mcp_request_meta(meta_token)
        if identity_token is not None:
            reset_mcp_request_identity(identity_token)


async def admit_local_consult_task(
    server: DeeprMCPServer,
    tool_name: str,
    arguments: dict[str, Any],
    identity: MCPRequestIdentity | None,
) -> AdmittedTaskSubmission | None:
    """Admit local ``deepr_consult_experts`` calls for MCP Tasks execution."""
    if tool_name != "deepr_consult_experts":
        return None
    raw_backend = arguments.get("synthesis_backend")
    if raw_backend is not None and not isinstance(raw_backend, str):
        return None
    backend_mode = (str(raw_backend) if raw_backend is not None else "local").strip().lower() or "local"
    if backend_mode != "local":
        return None

    from deepr.mcp.consult_tool import validate_consult_task_arguments

    if validate_consult_task_arguments(arguments) is not None:
        return None

    runtime = _runtime_for(server)
    if len(runtime.active_tasks) >= MAX_CONCURRENT_LOCAL_CONSULT_TASKS:
        raise pm.JsonRpcProtocolError(
            -32006,
            f"Too many active local consult tasks (limit {MAX_CONCURRENT_LOCAL_CONSULT_TASKS})",
        )

    captured_identity = identity
    captured_meta = dict(current_mcp_request_meta() or {}) or None
    captured_emitter = current_mcp_progress_emitter()
    kwargs = _filtered_consult_kwargs(arguments)

    async def _on_start(record: MCPTaskRecord, task_store: MCPTaskStore) -> None:
        if len(runtime.active_tasks) >= MAX_CONCURRENT_LOCAL_CONSULT_TASKS:
            raise pm.JsonRpcProtocolError(
                -32006,
                f"Too many active local consult tasks (limit {MAX_CONCURRENT_LOCAL_CONSULT_TASKS})",
            )
        task = asyncio.create_task(
            _execute_detached_local_consult(
                server,
                task_store,
                record,
                kwargs,
                captured_identity,
                captured_meta,
                captured_emitter,
            )
        )
        runtime.active_tasks[record.task_id] = task

    async def _on_cancel(record: MCPTaskRecord, _task_store: MCPTaskStore) -> bool:
        task = runtime.active_tasks.get(record.task_id)
        if task is not None and not task.done():
            task.cancel()
            with suppress(asyncio.CancelledError, Exception):
                await asyncio.wait_for(asyncio.shield(task), timeout=5.0)
        return True

    job_id = f"consult_{uuid.uuid4().hex[:12]}"
    model_hint = str(arguments.get("local_model") or "local").strip() or "local"
    return AdmittedTaskSubmission(
        job_id=job_id,
        bounds={"budget": 0.0, "synthesis_backend": "local"},
        expert_scope=_extract_expert_scope(arguments),
        status_message="Local consult task admitted and running.",
        ttl_ms=_normalized_consult_ttl_ms(arguments),
        poll_interval_ms=DEFAULT_POLL_INTERVAL_MS,
        goal=str(arguments.get("question", ""))[:200],
        model=model_hint,
        estimated_cost=0.0,
        on_start=_on_start,
        on_cancel=_on_cancel,
    )


def register_consult_task_runner(server: DeeprMCPServer) -> None:
    """Register the local-only Tasks runner for ``deepr_consult_experts``."""
    server._task_runners.setdefault("deepr_consult_experts", admit_local_consult_task)


__all__ = [
    "MAX_CONCURRENT_LOCAL_CONSULT_TASKS",
    "admit_local_consult_task",
    "bind_mcp_progress_emitter",
    "bind_mcp_request_meta",
    "build_consult_progress_callback",
    "clear_sync_consult_cache_for_tests",
    "current_mcp_progress_emitter",
    "current_mcp_request_meta",
    "deduplicate_sync_consult",
    "extract_consult_request_key",
    "extract_progress_token",
    "mcp_progress_emitter_scope",
    "mcp_request_meta_scope",
    "register_consult_task_runner",
    "reset_mcp_progress_emitter",
    "reset_mcp_request_meta",
]
