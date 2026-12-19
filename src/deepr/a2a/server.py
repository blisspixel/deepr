"""Lightweight A2A HTTP server with agent discovery and task endpoints.

Uses Python's built-in asyncio and a minimal ASGI-like handler pattern.
No heavy framework dependency - just async request/response handling.

Feature: mcp-client-agent-interop
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
from typing import Any

from deepr.a2a.agent_card import AgentCardGenerator
from deepr.a2a.constants import A2A_AGENT_CARD_PATH, A2A_LEGACY_AGENT_CARD_PATH
from deepr.a2a.consult_tasks import is_consult_skill, run_consult_task
from deepr.a2a.models import Task, TaskRequest, TaskState
from deepr.a2a.output_contracts import (
    A2A_TASK_OUTPUT_CONTRACT,
    schema_validation_error,
    validate_a2a_output,
)
from deepr.a2a.task_manager import (
    InvalidTransitionError,
    TaskCapacityError,
    TaskManager,
    TaskNotFoundError,
)
from deepr.security.http_auth import (
    SharedSecretDecision,
    check_shared_secret,
    env_flag,
    local_agent_source_error,
    presented_http_secret,
)
from deepr.utils.security import is_loopback_bind_host

logger = logging.getLogger(__name__)

# Caller-supplied request bodies are capped to prevent a single malicious
# Content-Length from buffering arbitrary memory.
_MAX_REQUEST_BODY_BYTES = 1 * 1024 * 1024  # 1 MiB

# Connection and header limits to prevent unauthenticated resource exhaustion.
_MAX_CONCURRENT_CONNECTIONS = 64
_MAX_HEADER_PHASE_TIMEOUT_S = 10.0
_MAX_HEADER_COUNT = 64
_MAX_TOTAL_HEADER_BYTES = 16 * 1024  # 16 KiB
_MAX_HEADER_LINE_BYTES = 4096

# Minimal reason phrases for the lightweight transport. Unknown codes fall
# back to a safe generic token so clients never see "200 OK" on errors.
_HTTP_REASON: dict[int, str] = {
    200: "OK",
    201: "Created",
    400: "Bad Request",
    401: "Unauthorized",
    403: "Forbidden",
    404: "Not Found",
    408: "Request Timeout",
    409: "Conflict",
    413: "Payload Too Large",
    429: "Too Many Requests",
    431: "Request Header Fields Too Large",
    500: "Internal Server Error",
    503: "Service Unavailable",
}


class A2AServer:
    """Lightweight A2A HTTP server.

    Endpoints:
    - GET  /.well-known/agent-card.json  - Agent card
    - GET  /.well-known/agent.json       - Legacy Agent Card alias
    - POST /tasks                   - Create task
    - GET  /tasks/{id}              - Get task status
    - POST /tasks/{id}/cancel       - Cancel task
    - GET  /tasks/{id}/stream       - SSE progress stream

    Usage::

        server = A2AServer(card_generator=gen, task_manager=mgr)
        await server.start("localhost", 8080)
        # ... serve requests ...
        await server.stop()
    """

    def __init__(
        self,
        card_generator: AgentCardGenerator,
        task_manager: TaskManager,
        auth_token: str | None = None,
        *,
        allow_unauthenticated_loopback: bool | None = None,
    ) -> None:
        self._card_generator = card_generator
        self._task_manager = task_manager
        self._server: asyncio.Server | None = None
        self._running = False
        self._progress_queues: dict[str, list[asyncio.Queue[dict[str, Any]]]] = {}
        # Agent-card discovery remains public. Every task operation requires
        # a bearer token unless the operator explicitly opts into the unsafe
        # loopback compatibility mode.
        self._auth_token = auth_token if auth_token is not None else os.getenv("DEEPR_A2A_TOKEN", "")
        if allow_unauthenticated_loopback is None:
            allow_unauthenticated_loopback = env_flag("DEEPR_A2A_ALLOW_UNAUTHENTICATED_LOOPBACK")
        self._allow_unauthenticated_loopback = allow_unauthenticated_loopback
        self._active_runs: dict[str, asyncio.Task[Any]] = {}
        self._connection_semaphore = asyncio.Semaphore(_MAX_CONCURRENT_CONNECTIONS)

    async def start(self, host: str = "localhost", port: int = 8080) -> None:
        """Start the A2A HTTP server."""
        # Refuse to start on a non-loopback bind without an auth token -
        # ``POST /tasks`` triggers paid expert work via the underlying
        # task manager, so an anonymous reachable endpoint is a
        # spend-amplification primitive.
        #
        # NB: ``asyncio.start_server(host='')`` (and ``host=None``) bind
        # to ALL interfaces, not loopback only. The earlier guard
        # mistakenly listed ``""`` alongside ``localhost`` / ``127.0.0.1``
        # / ``::1``, so a caller passing ``host=''`` bypassed the
        # public-bind refusal entirely. Empty/None hosts must be treated
        # as public binds.
        loopback = is_loopback_bind_host(host)
        if not self._auth_token and (not loopback or not self._allow_unauthenticated_loopback):
            raise RuntimeError(
                "A2A task endpoints require DEEPR_A2A_TOKEN. "
                "For an explicitly accepted loopback-only compatibility mode, "
                "set DEEPR_A2A_ALLOW_UNAUTHENTICATED_LOOPBACK=1 "
                f"(host={host!r})."
            )

        self._running = True
        self._server = await asyncio.start_server(self._handle_connection, host, port)
        logger.info(
            "A2A server started on %s:%d (auth=%s)",
            host,
            port,
            "required" if self._auth_token else "unsafe loopback compatibility",
        )

    async def stop(self) -> None:
        """Gracefully stop the server."""
        self._running = False
        active_runs = list(self._active_runs.values())
        for run in active_runs:
            run.cancel()
        if active_runs:
            await asyncio.gather(*active_runs, return_exceptions=True)
        self._active_runs.clear()
        if self._server:
            self._server.close()
            await self._server.wait_closed()
            self._server = None
        logger.info("A2A server stopped")

    def get_agent_card(self) -> dict[str, Any]:
        """Generate the agent card as a dict."""
        return self._card_generator.to_dict()

    async def handle_request(
        self,
        method: str,
        path: str,
        body: str = "",
        auth_header: str = "",
    ) -> tuple[int, dict[str, Any]]:
        """Route and handle an HTTP request.

        Returns (status_code, response_body_dict). ``auth_header`` is the
        raw value of the ``Authorization`` header (``"Bearer …"``); when
        an auth token is configured it must match for any state-changing
        endpoint (``POST /tasks``, ``POST /tasks/{id}/cancel``).
        """
        # Public endpoints - discovery and read-only status.
        if method == "GET" and path in {A2A_AGENT_CARD_PATH, A2A_LEGACY_AGENT_CARD_PATH}:
            return self._handle_agent_card()

        auth_error = self._task_auth_error(auth_header)
        if auth_error is not None:
            return auth_error

        return await self._route_task_request(method, path, body)

    def _task_auth_error(self, auth_header: str) -> tuple[int, dict[str, Any]] | None:
        """Return a task-endpoint auth error, or None for an admitted caller."""
        if not self._auth_token:
            if self._allow_unauthenticated_loopback:
                return None
            return 503, {
                "error": "A2A authentication is not configured",
                "error_code": "AUTH_NOT_CONFIGURED",
            }
        decision = check_shared_secret(
            configured_secret=self._auth_token,
            presented_secret=presented_http_secret(auth_header).strip(),
            allow_unauthenticated_loopback=False,
            remote_addr=None,
        )
        return None if decision is SharedSecretDecision.ALLOW else (401, {"error": "Unauthorized"})

    async def _route_task_request(self, method: str, path: str, body: str) -> tuple[int, dict[str, Any]]:
        """Route an authenticated task request."""

        if method == "POST" and path == "/tasks":
            return await self._handle_create_task(body)

        if method == "GET" and path.startswith("/tasks/"):
            parts = path.split("/")
            if len(parts) == 3:
                return self._handle_get_task(parts[2])
            if len(parts) == 4 and parts[3] == "stream":
                return self._handle_stream_info(parts[2])

        if method == "POST" and path.endswith("/cancel"):
            parts = path.split("/")
            if len(parts) == 4 and parts[1] == "tasks":
                return self._handle_cancel_task(parts[2])

        return 404, {"error": "Not found"}

    def _handle_agent_card(self) -> tuple[int, dict[str, Any]]:
        """GET /.well-known/agent.json"""
        return 200, self.get_agent_card()

    async def _handle_create_task(self, body: str) -> tuple[int, dict[str, Any]]:
        """POST /tasks"""
        try:
            data = json.loads(body) if body else {}
        except json.JSONDecodeError:
            return 400, {"error": "Invalid JSON"}

        if not data.get("skill"):
            return 400, {"error": "Missing required field: skill"}
        if not data.get("input"):
            return 400, {"error": "Missing required field: input"}

        request = TaskRequest(
            skill=data["skill"],
            input=data["input"],
            input_mode=data.get("input_mode", "text/plain"),
            budget=data.get("budget"),
            metadata=data.get("metadata", {}),
        )

        try:
            task = self._task_manager.create_task(request, budget=request.budget)
        except TaskCapacityError as exc:
            return exc.status_code, {
                "error": str(exc),
                "error_code": "TASK_CAPACITY_EXCEEDED",
            }
        if is_consult_skill(request.skill):
            return await self._execute_consult_task(request, task)
        return self._task_response(201, task)

    async def _execute_consult_task(self, request: TaskRequest, task: Task) -> tuple[int, dict[str, Any]]:
        """Run one cancellable consult and commit its terminal task state."""
        task = self._task_manager.transition(task.id, TaskState.WORKING)
        run = asyncio.create_task(run_consult_task(request))
        self._active_runs[task.id] = run
        try:
            outcome = await run
        except asyncio.CancelledError:
            cancelled = self._task_manager.get_task(task.id)
            if cancelled is not None and cancelled.state != TaskState.CANCELLED:
                cancelled = self._task_manager.transition(task.id, TaskState.CANCELLED)
            if cancelled is None:
                return 404, {"error": f"Task not found: {task.id}"}
            return self._task_response(200, cancelled)
        finally:
            if self._active_runs.get(task.id) is run:
                self._active_runs.pop(task.id, None)
        terminal_state = TaskState.COMPLETED if outcome.ok else TaskState.FAILED
        task = self._task_manager.transition(
            task.id,
            terminal_state,
            result=outcome.result,
            error=None if outcome.ok else outcome.error,
            cost=outcome.cost,
            trace_id=outcome.trace_id,
            artifacts=outcome.artifacts or [],
        )
        return self._task_response(201, task)

    def _handle_get_task(self, task_id: str) -> tuple[int, dict[str, Any]]:
        """GET /tasks/{id}"""
        task = self._task_manager.get_task(task_id)
        if task is None:
            return 404, {"error": f"Task not found: {task_id}"}
        return self._task_response(200, task)

    def _handle_cancel_task(self, task_id: str) -> tuple[int, dict[str, Any]]:
        """POST /tasks/{id}/cancel"""
        try:
            active_run = self._active_runs.get(task_id)
            if active_run is not None and not active_run.done():
                active_run.cancel()
            task = self._task_manager.transition(task_id, TaskState.CANCELLED)
            return self._task_response(200, task)
        except TaskNotFoundError:
            return 404, {"error": f"Task not found: {task_id}"}
        except InvalidTransitionError as e:
            return 409, {"error": str(e)}

    def _task_response(self, status: int, task: Task) -> tuple[int, dict[str, Any]]:
        payload = task.to_dict()
        errors = validate_a2a_output(payload, A2A_TASK_OUTPUT_CONTRACT)
        if errors:
            return 500, schema_validation_error(A2A_TASK_OUTPUT_CONTRACT, errors)
        return status, payload

    def _handle_stream_info(self, task_id: str) -> tuple[int, dict[str, Any]]:
        """GET /tasks/{id}/stream - returns stream metadata."""
        task = self._task_manager.get_task(task_id)
        if task is None:
            return 404, {"error": f"Task not found: {task_id}"}
        return 200, {
            "task_id": task_id,
            "state": task.state.value,
            "stream": "text/event-stream",
        }

    def emit_progress(self, task_id: str, progress: dict[str, Any]) -> None:
        """Emit a progress event for SSE subscribers."""
        queues = self._progress_queues.get(task_id, [])
        for queue in queues:
            queue.put_nowait(progress)

    @staticmethod
    async def _read_request_target(
        reader: asyncio.StreamReader,
        deadline: float | None = None,
    ) -> tuple[str, str] | None:
        loop = asyncio.get_running_loop()
        timeout = 10.0 if deadline is None else max(deadline - loop.time(), 0.0)
        if timeout <= 0:
            return None
        try:
            request_line = await asyncio.wait_for(reader.readline(), timeout=timeout)
        except TimeoutError:
            return None
        if not request_line or len(request_line) > _MAX_HEADER_LINE_BYTES:
            return None
        parts = request_line.decode(errors="replace").strip().split(" ")
        if len(parts) < 2:
            return None
        return parts[0], parts[1]

    async def _read_headers(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        deadline: float | None = None,
    ) -> tuple[int, str, dict[str, str]] | None:
        """Read the bounded headers used by the minimal A2A transport.

        The third value holds the ``host`` and ``origin`` headers when present.

        Returns None after a response has been written (or attempted) so the
        caller does not double-send. Timeouts and malformed lengths fail closed
        with an explicit JSON error instead of a silent TCP close.
        """
        content_length = 0
        auth_header = ""
        source: dict[str, str] = {}
        header_count = 0
        total_header_bytes = 0
        loop = asyncio.get_running_loop()

        while True:
            remaining = _MAX_HEADER_PHASE_TIMEOUT_S if deadline is None else max(deadline - loop.time(), 0.0)
            if remaining <= 0:
                await self._send_simple(
                    writer,
                    408,
                    {"error": "Timed out reading HTTP headers"},
                )
                return None
            try:
                line = await asyncio.wait_for(reader.readline(), timeout=remaining)
            except TimeoutError:
                await self._send_simple(
                    writer,
                    408,
                    {"error": "Timed out reading HTTP headers"},
                )
                return None
            if line in (b"\r\n", b"\n", b""):
                return content_length, auth_header, source

            header_count += 1
            total_header_bytes += len(line)
            if header_count > _MAX_HEADER_COUNT or total_header_bytes > _MAX_TOTAL_HEADER_BYTES:
                await self._send_simple(
                    writer,
                    431,
                    {"error": "Request header fields too large"},
                )
                return None

            raw = line.decode(errors="replace").strip()
            header_lower = raw.lower()
            if header_lower.startswith("content-length:"):
                try:
                    content_length = int(header_lower.split(":", 1)[1].strip())
                except ValueError:
                    await self._send_simple(writer, 400, {"error": "Invalid Content-Length"})
                    return None
                if content_length < 0 or content_length > _MAX_REQUEST_BODY_BYTES:
                    await self._send_simple(
                        writer,
                        413,
                        {"error": f"Request body exceeds {_MAX_REQUEST_BODY_BYTES} bytes"},
                    )
                    return None
            elif header_lower.startswith("authorization:"):
                auth_header = raw.split(":", 1)[1].strip()
            else:
                self._note_source_header(source, raw)

    @staticmethod
    def _note_source_header(source: dict[str, str], raw: str) -> None:
        """Keep the Host and Origin headers. A repeated one is ambiguous, so no check accepts it."""
        name, _, value = raw.partition(":")
        key = name.strip().lower()
        if key in {"host", "origin"}:
            source[key] = "invalid repeated header" if key in source else value.strip()

    @staticmethod
    async def _read_body(reader: asyncio.StreamReader, content_length: int) -> str | None:
        if content_length <= 0:
            return ""
        try:
            body_bytes = await asyncio.wait_for(reader.readexactly(content_length), timeout=30.0)
        except (TimeoutError, asyncio.IncompleteReadError):
            return None
        return body_bytes.decode(errors="replace")

    @staticmethod
    async def _close_writer(writer: asyncio.StreamWriter) -> None:
        try:
            writer.close()
            await writer.wait_closed()
        except Exception as exc:
            logger.debug("Closing A2A client connection failed: %s", exc)

    async def _handle_connection(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
    ) -> None:
        """Handle a raw TCP connection (minimal HTTP parsing)."""
        if self._connection_semaphore.locked():
            await self._send_simple(
                writer,
                503,
                {"error": "Maximum concurrent connections reached"},
            )
            await self._close_writer(writer)
            return

        async with self._connection_semaphore:
            try:
                deadline = asyncio.get_running_loop().time() + _MAX_HEADER_PHASE_TIMEOUT_S
                target = await self._read_request_target(reader, deadline=deadline)
                if target is None:
                    # Incomplete or empty request line: answer so clients do not
                    # hang on a silent TCP close.
                    await self._send_simple(
                        writer,
                        400,
                        {"error": "Malformed or incomplete HTTP request line"},
                    )
                    return
                headers = await self._read_headers(reader, writer, deadline=deadline)
                if headers is None:
                    # Header path may already have sent 400/413/431; otherwise bail.
                    return
                content_length, auth_header, source = headers
                source_error = local_agent_source_error(
                    host_header=source.get("host"),
                    origin=source.get("origin"),
                    open_loopback=not self._auth_token,
                )
                if source_error is not None:
                    await self._send_simple(writer, 403, {"error": source_error})
                    return
                body = await self._read_body(reader, content_length)
                if body is None:
                    await self._send_simple(
                        writer,
                        408,
                        {"error": "Request body timed out or was incomplete"},
                    )
                    return
                method, path = target
                status, response = await self.handle_request(method, path, body, auth_header=auth_header)
                await self._send_simple(writer, status, response)
            except Exception:
                logger.exception("Error handling A2A connection")
                # Intent: one bad A2A connection or request must not crash the server
                # process; still try to return a structured 500 before close.
                try:
                    await self._send_simple(
                        writer,
                        500,
                        {"error": "Internal server error handling A2A request"},
                    )
                except Exception:
                    logger.exception("Failed to send A2A 500 response")
            finally:
                await self._close_writer(writer)

    @staticmethod
    async def _send_simple(writer: asyncio.StreamWriter, status: int, body: dict[str, Any]) -> None:
        response_json = json.dumps(body)
        reason = _HTTP_REASON.get(int(status), "Response")
        http_response = (
            f"HTTP/1.1 {status} {reason}\r\n"
            f"Content-Type: application/json\r\n"
            f"Content-Length: {len(response_json.encode('utf-8'))}\r\n"
            f"\r\n"
            f"{response_json}"
        )
        writer.write(http_response.encode())
        try:
            await writer.drain()
        except ConnectionError:
            pass
