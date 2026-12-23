# Long Local MCP Consults Outliving 60-Second Host Deadlines

Status: Implemented (#455)
Date: 2026-12-22

## Problem

Local council consults (`deepr_consult_experts`) default to local Ollama with
a 600-second transaction ceiling (`max_elapsed_seconds` up to `21,600`), while
common MCP host defaults expire sooner:

- Codex CLI `tool_timeout_sec`: 60 seconds by default.
- MCP TypeScript SDK `DEFAULT_REQUEST_TIMEOUT_MSEC`: 60,000 ms, resetting on
  progress notifications only when `resetTimeoutOnProgress` is enabled.
- Claude Code: fails calls with no response or progress after 30 minutes on
  stdio and 5 minutes on Streamable HTTP.

Without task durability, progress forwarding, cancellation routing, and
synchronous request keys, an unconfigured host times out, drops the response,
or re-issues a second full local generation.

## Architecture and Contracts

1. **MCP Tasks support for local `deepr_consult_experts` (`tasks_protocol.py`, `consult_tasks.py`):**
   - `TASK_ELIGIBLE_TOOLS` includes `"deepr_consult_experts"`.
   - `register_consult_task_runner(server)` attaches a local-only runner for
     `"deepr_consult_experts"`.
   - Only `synthesis_backend="local"` (including default omission) returns an
     `AdmittedTaskSubmission`. `synthesis_backend="api"` returns `None` so it
     falls through unchanged to synchronous `_blocked_consult_backend`
     (`METERED_API_DISABLED`), and `synthesis_backend="plan"` remains outside
     task detachment.
   - Concurrency is bounded to `MAX_CONCURRENT_LOCAL_CONSULT_TASKS = 2` active
     local consult tasks per server (`-32006` JSON-RPC error above the bound).
   - Task TTL is `max(DEFAULT_TASK_TTL_MS, int(max_elapsed_seconds * 1000) + 60_000)`
     so tasks outlive long consult ceilings up to `21,600` seconds.
   - Detached consult execution runs inside `unattended_paid_api_scope()` with
     preserved `MCPRequestIdentity`, updates job phase, finalizes via
     `complete_task`/`fail_task`/`finalize_cancelled`, and notifies subscribers.
   - Cooperative cancellation (`tasks/cancel`) cancels the running consult
     `asyncio.Task` and settles the durable lifecycle journal cleanly.

2. **Progress notifications on consult heartbeats (`consult_transaction.py`, `consult_tool.py`):**
   - `execute_consult_transaction` accepts optional `on_heartbeat(phase)`.
   - When the MCP request carries `_meta.progressToken` (`str` or non-bool
     `int`), each consult heartbeat emits a `notifications/progress` message
     over stdio with strictly increasing numeric `progress` and
     `message=f"Consult phase: {phase.value}"`.

3. **Synchronous request-key deduplication (`consult_tool.py`, `consult_tasks.py`):**
   - `CONSULT_EXPERTS_INPUT_SCHEMA` and `consult_experts_tool` accept optional
     `idempotency_key: str | None = None`, and read
     `_meta["io.modelcontextprotocol/requestKey"]` / `_meta["idempotencyKey"]`
     when present.
   - Repeated or re-issued synchronous calls carrying the same principal scope,
     request key, and canonical argument digest attach to the active task via
     waiter-counted shielding or return the recorded terminal payload (including
     recorded failure payloads, never auto-retrying a failed consult).
   - Reusing the same key with different arguments fails closed with
     `IDEMPOTENCY_CONFLICT`.

4. **Stdio request cancellation routing (`transport/stdio.py`):**
   - In-flight stdio requests are tracked by raw JSON-RPC `message.id`
     (distinguishing `str` vs `int`).
   - `notifications/cancelled` cancels both open streaming sessions and active
     non-streaming request tasks, suppressing any late response for the
     cancelled request id per the MCP specification.

5. **`deepr_query_expert` safe local default (`query_expert_tool.py`, `scoped_keys.py`):**
   - Aligns `deepr_query_expert` with `deepr_consult_experts`: `backend` now
     defaults to `"local"` (`$0` compiled-context read-only turn). Explicit
     `backend="api"` remains blocked before provider dispatch.

## Non-Goals

- Does not detach expert conversation turns (`deepr_start_expert_conversation`,
  `deepr_continue_expert_conversation`), which stay synchronous with
  required per-turn idempotency keys.
- Does not authorize metered API or production plan-quota execution.
