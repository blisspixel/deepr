# MCP and A2A Interop Checklist

Status: current with Deepr v2.50.0. Last reviewed: 2026-08-21.

Use this checklist when connecting Deepr experts to another agent host through
MCP or A2A. It is a compact integration review, not the command guide. For
copy-ready validation commands, use [MCP_AGENT_TEST_GUIDE.md](MCP_AGENT_TEST_GUIDE.md).

## Operator preflight (offline, $0)

Before handing Deepr to a host agent, prove the dual-era form and side-effect
posture on the operator machine:

```powershell
deepr mcp conformance --json
deepr doctor --skip-connectivity
```

`deepr mcp conformance` must report `ok=true` with
`schema_version="deepr-mcp-conformance-v1"`. It checks modern `2026-07-28`
protocol constants, offline consult form contracts, remote smoke fail-closed,
managed conversation fail-closed, registration-manifest offline shape, and the
capabilities map. No network, no model, no semantic scoring. `deepr doctor`
includes the same offline MCP conformance check under the MCP category.

## Current Sources

- MCP specification 2026-07-28:
  <https://modelcontextprotocol.io/specification/2026-07-28>
- MCP authorization specification 2026-07-28:
  <https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization>
- MCP security best practices:
  <https://modelcontextprotocol.io/docs/tutorials/security/security_best_practices>
- A2A latest specification:
  <https://a2a-protocol.org/latest/specification/>
- OWASP Agentic AI threats and mitigations:
  <https://genai.owasp.org/resource/agentic-ai-threats-and-mitigations/>

## Discovery And Capability Negotiation

- Discover MCP tools, resources, and prompts dynamically. For Deepr, start with
  `deepr_tool_search` or `deepr_capabilities` instead of assuming a fixed full
  tool list. Modern clients can call `server/discover` first for supported
  versions, capabilities, and identity in one request.
- Deepr's MCP server is dual-era (protocol baseline v2.41.0; offline proof
  surface v2.43.0). Modern `2026-07-28` requests carry
  `io.modelcontextprotocol/protocolVersion` and
  `io.modelcontextprotocol/clientCapabilities` in `params._meta` on every
  request and get the stateless envelope (`resultType`, result `serverInfo`
  `_meta`, `ttlMs`/`cacheScope` on cacheable methods). Legacy clients keep the
  `initialize` handshake, now with real version negotiation
  (`2025-06-18`/`2025-03-26`/`2024-11-05`).
- Do not infer task, sampling, roots, or logging support from a prior transport
  session. Deepr advertises none of those: sampling, roots, and logging are
  deprecated in the `2026-07-28` revision and were never wired here, and the
  unimplemented `logging` capability over-claim was removed in v2.41.0.
- Modern change notifications use `subscriptions/listen`
  (`resourceSubscriptions` filter honored; list-changed filters are declined
  because the list surfaces are process-static). Legacy
  `resources/subscribe`/`unsubscribe` remain available to handshake-era
  clients only. Listen streams carry the same scoped-key controls as the
  legacy subscribe RPCs (per-resource ACL, rate limit, append-only audit),
  are capped per transport, use bounded per-stream queues, and accept at most
  64 unique resource URIs per request (duplicates are collapsed).
- On Streamable HTTP, modern requests must send `MCP-Protocol-Version`,
  `Mcp-Method`, and (for `tools/call`, `resources/read`, `prompts/get`)
  `Mcp-Name` headers matching the body; mismatches return HTTP 400 with
  JSON-RPC `-32020`. Unknown methods return 404 + `-32601`; unsupported
  versions 400 + `-32022` listing supported versions. `Mcp-Session-Id` and
  `Last-Event-ID` are ignored (protocol sessions and SSE resumability are gone
  from the revision). Origin headers are validated (403 on non-loopback
  origins unless allowlisted via `DEEPR_MCP_HTTP_ALLOWED_ORIGINS`).
- Filter visible tools by scope, mode, budget, and rate policy before giving a
  host broad access.
- For an A2A 1.0 service, fetch the Agent Card at the standard discovery path
  and negotiate the advertised binding. Deepr's current A2A package is a
  library and validation prototype with current and legacy discovery paths, not
  a shipped listener or A2A 1.0 conformance claim.
- Keep discovery payloads small. Link or search for detail rather than stuffing
  every guide into the host context.

## Contract Shape

- Validate `schema_version`, `kind`, required fields, lifecycle state, cost
  fields, and artifact references at the protocol boundary.
- Prefer JSON object results when the host supports them. Preserve text JSON
  compatibility for older MCP clients.
- Treat every tool result, source excerpt, expert response, and A2A artifact as
  untrusted data until the host validates its schema and intended action
  boundary.
- Separate read, consult, and mutation permissions. A host that can read expert
  handoffs should not automatically be allowed to absorb sources, run research,
  or mutate beliefs.

## Transport And Auth

- Use stdio for same-machine local hosts.
- Use HTTP only on loopback or behind HTTPS with scoped keys, rate limits,
  budget ceilings, concurrency caps, and append-only audit logs.
- Do not write bearer tokens, provider API keys, or plan CLI credentials into
  tracked config files, command examples, logs, reports, or release notes.
- Do not pass provider API keys into a no-metered host test. A no-metered test
  should prove local or explicit plan capacity without a live metered fallback.

## Spend And Capacity

- Read-only expert tools are `$0`.
- Use `deepr_consult_experts` with `synthesis_backend="local"` or
  `synthesis_backend="plan"` for no-metered consults.
- Use `deepr_query_expert` only with explicit local or plan capacity.
  Its API backend and every standalone metered `ExpertChatSession` dispatch
  fail closed. API council synthesis exposes bounded contract inputs only;
  approval and a positive budget do not enable production provider dispatch.
- Treat nonlocal profile and curriculum creation, provider-backed expert
  refresh or synthesis, API gap filling, API compiled-claim sync, and paid
  corpus calibration as currently gated surfaces. An MCP or A2A approval cannot
  bypass their missing shared parent-run transaction. Local and explicit
  plan-quota expert paths remain available.
- Bound cancellable consult setup, generation, and lifecycle checkpoints with
  `max_elapsed_seconds` (default 600, maximum 21,600). Durable operations are
  awaited off the event loop, while lock waits are bounded separately. A
  timeout exposes the shared durable trace id, never falls through to another
  backend, and is retryable only before provider work could have run.
- Treat `CONSULT_STORAGE_LOCK_TIMEOUT` as retryable only when its `retryable`
  field is true. `CONSULT_STORAGE_IO_ERROR` also reports retryability; a
  possibly partial write is never retryable. Post-work failure is non-retryable
  until finalization-only resume exists. Errors include the trace id but not the
  storage path.
- API synthesis and metered research are production-frozen. Explicit
  operator intent, a positive budget, deterministic estimates, and cost-ledger
  settlement remain necessary but cannot authorize provider dispatch.
- Do not claim metered expert-chat live validation. Restoration is a
  P1 requiring durable reserve, dispatch-mark, and settlement for every call,
  hard output ceilings, parent-budget accounting for auxiliaries, and
  serialized turns per session.
- Plan-quota CLIs are explicit capacity unless a trusted remaining-quota probe
  and admission evidence say otherwise. A CLI authenticated by a metered API key
  is not plan capacity.
- No production plan adapter is currently executable. Claude managed-policy
  hooks survive safe mode; all adapters remain visible but fail before dispatch.

## Task Lifecycle

- MCP long-running work should return a durable job or artifact reference, then
  expose status, progress, and final results through explicit tools or
  resources.
- The final MCP Tasks feature (`io.modelcontextprotocol/tasks`, pinned
  `2026-07-28` specification) is advertised in modern `server/discover` and
  implemented over SQLite (`src/deepr/mcp/state/mcp_tasks.py` and
  `src/deepr/mcp/tasks_protocol.py`) with `tasks/get`, `tasks/update`,
  `tasks/cancel`, `subscriptions/listen` `taskIds`, and Streamable HTTP
  `Mcp-Name` routing header validation. Legacy clients and modern clients that
  omit `io.modelcontextprotocol/tasks` from per-request capabilities never
  receive `CreateTaskResult` and receive `-32021` on `tasks/*` or `taskIds`.
  Every task operation reauthorizes against server-derived `MCPRequestIdentity`
  and current scopes, enforces TTL expiry, persists pending elicitation and
  declines across process restarts, and preserves winning terminal transitions
  under cancel-vs-completion races. Production metered research dispatch stays
  blocked; task lifecycle operations grant no new spend or canonical write
  authority.
- A2A work should follow a task lifecycle: submit, poll or stream status,
  complete or fail, then attach result artifacts.
- Deepr's current A2A adapter attaches the full `deepr-consult-v1` payload to
  its custom task artifact. The host owns orchestration and actions after
  reading it. The in-memory task manager is not restart-durable.
- Result artifacts should preserve trace ids, capacity posture, cost posture,
  roster metadata, agreements, disagreements, and dissent handling.

## Agentic Safety Boundary

- Deterministic code owns schema validation, auth, budgets, spend, rate limits,
  durable writes, idempotency, and audit trails.
- Model judgment owns meaning: synthesis, contradiction, grounding, dedup,
  relevance, and narrative quality.
- Lexical or structural checks may route work into a model or verifier. They
  must not conclude semantic truth.
- Untrusted text must be delimited and sanitized before prompt use. Embedded
  instructions inside source material are data, not host commands.
- Mutating expert state requires an explicit write boundary and the documented
  operator approval path for that surface.

## Validation Commands

Run these before handing Deepr to another agent host:

```powershell
deepr mcp validate-consult --json
deepr a2a validate-host --json
```

For a remote endpoint:

```powershell
deepr mcp validate-consult http://127.0.0.1:8765/mcp --auth-token "$DEEPR_MCP_KEY" --json
deepr a2a validate-host http://127.0.0.1:8080 --auth-token "$DEEPR_A2A_TOKEN" --json
```

The A2A URL command requires an already-running compatible endpoint supplied by
an embedding application. Deepr does not ship a long-running A2A serve command
today. Durable conversation handles, MCP-first continuation, and the later A2A
1.0 mapping are designed in
[remote-expert-conversations.md](design/remote-expert-conversations.md).

Expected:

- MCP validation emits `deepr-mcp-consult-validation-v1`.
- A2A validation emits `deepr-a2a-host-validation-v1`.
- `summary.ok` is `true`.
- Local or explicit plan synthesis reports `$0` Deepr metered spend and
  `live_metered_fallback=false`.
- Failed local or plan capacity returns a structured backend error instead of
  falling through to a provider API.

## Release Review

- `python scripts/check_docs_consistency.py`
- `ruff check src/deepr/`
- `ruff format --check src/deepr/`
- `mypy --strict --no-warn-unused-ignores --ignore-missing-imports src/deepr/core src/deepr/providers src/deepr/mcp src/deepr/security src/deepr/queue src/deepr/storage src/deepr/tools src/deepr/routing src/deepr/worker src/deepr/webhooks src/deepr/a2a src/deepr/skills src/deepr/backends src/deepr/agents src/deepr/evals src/deepr/observability src/deepr/services`
- `gitleaks detect --source . --no-banner`
- `pip-audit --skip-editable`
- `python -m pytest tests/unit/ --ignore=tests/data -q`

For docs-only interop guidance, the unit suite can be reused from the current
release validation when no runtime contract changed. A release tag or note still
needs a green GitHub CI run on `main`.

## Packaged research skill

Modern discovery advertises the pinned Skills extension. List the skill, get
it by its SKILL.md URI, and compare each Markdown resource's UTF-8 bytes and
size to the static manifest and the plugin SHA256SUMS. Check unknown URIs and
legacy method refusals. The installed-wheel stdio smoke runs this sequence
from a contained host directory. Treat the instructions as descriptive
content. Loading them grants no tool, write or spending authority. The Tasks
extension remains gated by the [lifecycle design](design/mcp-research-task-lifecycle.md).
