# MCP Integration Guide

**Status**: dynamic discovery, resource subscriptions, prompt templates, structured errors, structured JSON results

Deepr exposes research and expert capabilities via Model Context Protocol (MCP) for AI agents including OpenClaw, Claude Desktop, Cursor, VS Code, and Zed. For a no-surprise-cost agent test path, see [docs/MCP_AGENT_TEST_GUIDE.md](../docs/MCP_AGENT_TEST_GUIDE.md).

**Operator preflight (offline, $0):**

```powershell
deepr mcp conformance --json
```

This proves dual-era MCP `2026-07-28` host-interop form and side-effect posture
(no network, no model). Also covered by `deepr doctor --skip-connectivity`.
Interop review checklist: [docs/MCP_A2A_INTEROP_CHECKLIST.md](../docs/MCP_A2A_INTEROP_CHECKLIST.md).

---

## For the consuming agent (start here)

If you are an agent that just connected, this is how to use Deepr well. The
design follows current MCP guidance: outcome-oriented tools, a free discovery
path, explicit cost tiers, and structured errors so you never have to guess or
loop.

**Orient first, for free.** `deepr_status` returns version, active jobs, and the
day/month cost summary. `deepr_list_experts` returns the roster (each expert is a
named domain role, not a generic search box). Both are `cost_tier: free`. Read
the tool's `cost_tier` before calling: `free` ($0), `low` (owned/prepaid
capable), and `medium`/`high` (metered contract surfaces whose production
dispatch is frozen in v2.40).

**Pick the smallest tool that gets the outcome:**
- One expert or many experts, no-metered trial -> `deepr_consult_experts`.
  Pass one name in `experts` for a one-expert consult, or pass several names for
  a council. Set `synthesis_backend: "local"` and `budget: 0` (production
  plan-quota adapters are currently execution-blocked pending containment
  proof).
- A cross-domain question -> `deepr_consult_experts`: it routes to the relevant
  experts (or pass `experts`), fans out up to `max_experts` (<=10), and returns
  one synthesized `deepr-consult-v1` artifact (answer, each expert's perspective
  with confidence, agreements, dissent, cost). One call, aggregated result. Set
  `max_elapsed_seconds` when the default 600-second cumulative ceiling for
  cancellable setup, generation, and lifecycle checkpoints is not appropriate;
  the accepted range is greater than zero through 21,600. Durable writes are
  awaited off the event loop, while lock waits are bounded separately.
- Read-only single-expert query -> `deepr_query_expert` (defaults to
  `backend="local"`). It compiles stored expert context into one no-tool turn
  and never falls through to a metered API. Both `backend="api"` and production
  plan adapters fail closed before provider dispatch.
- Multi-turn follow-ups against frozen expert state ->
  `deepr_start_expert_conversation` then `deepr_continue_expert_conversation`
  with the opaque `conversation_id`, `expected_version`, and a unique
  `idempotency_key`. Local Ollama only, `$0`, no expert-memory writes. Close
  with `deepr_close_expert_conversation`. Prefer one-shot consult when a single
  answer is enough.
- "What changed since I last asked?" -> `deepr_what_changed`; a handoff snapshot
  -> `deepr_expert_handoff`; why a claim is held -> `deepr_explain_belief`;
  related memory candidates -> `deepr_semantic_recall`; time-scoped edge
  qualifiers -> `deepr_temporal_edges`. All `$0`, read-only, versioned.
- A deep autonomous investigation -> decompose it with the user into separately
  approved bounded jobs. `deepr_agentic_research` is visible for compatibility
  but execution-blocked in v2.40 before provider work.

**Spend $0 by default.** For cross-expert consults, pass
`synthesis_backend: "local"` (Ollama) to run synthesis on owned local capacity.
All production plan-quota adapters (including Claude Code) are currently
execution-blocked pending process-confinement proof; `plan` inputs remain in
schemas only for explicit opt-in or synthetic verification. In local mode Deepr
disables silent metered fallback, so a missing-context answer is an honest "no
context" rather than a surprise charge. Local consults allow a zero budget.
API contract inputs retain a positive budget field, but that field does not
authorize production dispatch. `deepr_query_expert` defaults to `backend="local"`
for `$0` read-only capacity. Its API backend and every other standalone metered
backend and every other standalone metered `ExpertChatSession` path are gated
in v2.40 pending durable per-call reserve, dispatch-mark, and settlement,
hard output ceilings, parent-budget accounting for auxiliary calls, and
per-session turn serialization. API council synthesis exposes preview and
contract inputs, but production metered dispatch also fails closed until Deepr
can prove current provider-account controls and credential identity.

`deepr_query_expert` and `deepr_consult_experts` are one-shot. Repeating either
call does not continue model history. For bounded follow-ups against the same
frozen expert snapshot, use the shipped local-only
`deepr_start_expert_conversation`, `deepr_continue_expert_conversation`,
`deepr_get_expert_conversation`, and `deepr_close_expert_conversation` tools.
They cost `$0`, cannot fall through to a metered provider, and do not write back
to expert memory. Pass the opaque `conversation_id`, `expected_version`, and a
unique `idempotency_key` on each continuation. See
[remote-expert-conversations.md](../docs/design/remote-expert-conversations.md).

**Errors are structured, not prose.** A failed call returns
`{error_code, category, retryable, message}` (e.g. `CONSULT_BACKEND_UNAVAILABLE`,
`INVALID_BUDGET`). An elapsed consult returns `CONSULT_ELAPSED_LIMIT` plus its
durable `trace_id`; it is retryable only before provider work could have run.
Bounded journal or trace contention returns `CONSULT_STORAGE_LOCK_TIMEOUT`, and
other durable I/O failures return `CONSULT_STORAGE_IO_ERROR`, without exposing a
local path. A possibly partial write and every post-work storage failure are
non-retryable until finalization-only resume exists. Branch on `error_code` and
respect `retryable`; do not retry a non-retryable error in a loop.

**Handoff is machine-validated.** Every artifact carries `schema_version` and
`kind`; JSON-object tool results also return MCP `structuredContent` while
retaining text JSON for older clients. Read those contracts instead of
pattern-matching prose. Deepr recommends and returns artifacts; your harness
decides and enacts. See [docs/MCP_AGENT_TEST_GUIDE.md](../docs/MCP_AGENT_TEST_GUIDE.md)
for a $0 end-to-end script.

**Validate the local contract before remote use.** `deepr mcp validate-consult`
proves the no-metered expert consult contract through an offline fixture or
explicit in-process local capacity:

```bash
deepr mcp validate-consult --json
deepr mcp validate-consult --live --synthesis-backend local --expert "AI Agent Harnesses" --json
```

Deepr's inbound HTTP server remains available to authenticated remote agent
clients. Deepr's own outbound `smoke-http`, URL-based `validate-consult`, and
URL-based `validate-conversation` commands fail closed before opening a network
connection because a remote endpoint cannot independently prove its cost
authority. Do not treat endpoint self-reports or a loopback address as proof of
`$0` execution.

---

## Setup by Runtime

For no-metered local or LAN tests, remove provider API keys from the MCP server
environment in every template below. Use `deepr_consult_experts` with
`synthesis_backend="local"` and verify `capacity.live_metered_fallback=false`
plus `cost_usd=0`.

### OpenClaw

Generate the pinned stable reference instead of copying a hand-maintained
template:

```bash
deepr mcp host-profile openclaw
deepr mcp host-profile openclaw --output data/openclaw-deepr-profile.json
```

Review `config_fragment`, define `DEEPR_HOST_DATA` to an operator-selected
directory, and merge the fragment into the OpenClaw configuration. The profile
uses the canonical stable `mcp.servers` and `toolFilter.include` fields, the
installed `deepr-mcp` entrypoint, the exact ten-tool read-only catalog,
contained runtime roots, and zero primary and legacy spend ceilings. It does
not include provider keys.

The generated artifact is `reference` only. It does not install OpenClaw,
change host configuration, prove that `deepr-mcp` is installed, validate the
OpenClaw parser, open a network route, or claim a successful MCP handshake or
tool call. The former `mcpServers` plus `autoAllow` OpenClaw templates were
removed because those fields do not match stable `v2026.7.1-2`. A Docker-hosted
OpenClaw recipe remains gated until its exact image, mount, network, and runtime
identity are independently validated.

### Claude Desktop

Edit `%APPDATA%\Claude\claude_desktop_config.json` (Windows) or `~/Library/Application Support/Claude/claude_desktop_config.json` (macOS).

Use the template from `mcp/mcp-config-claude-desktop.json`:

```json
{
  "mcpServers": {
    "deepr-research": {
      "command": "python",
      "args": ["-m", "deepr.mcp.server"],
      "env": {
        "OPENAI_API_KEY": "your-openai-key-here"
      }
    }
  }
}
```

Restart Claude Desktop after saving.

### Cursor

Edit Cursor MCP settings. Use the template from `mcp/mcp-config-cursor.json` (same format as Claude Desktop).

### VS Code

Add to your VS Code MCP settings (`.vscode/mcp.json` or user settings). Use the template from `mcp/mcp-config-vscode.json`:

```json
{
  "servers": {
    "deepr-research": {
      "type": "stdio",
      "command": "python",
      "args": ["-m", "deepr.mcp.server"],
      "env": {
        "OPENAI_API_KEY": "your-openai-key-here"
      }
    }
  }
}
```

### Zed

Add to `~/.config/zed/settings.json` under `"language_models"` -> `"mcp"`:

```json
{
  "language_models": {
    "mcp": {
      "deepr-research": {
        "command": "python",
        "args": ["-m", "deepr.mcp.server"],
        "env": {
          "OPENAI_API_KEY": "your-openai-key-here"
        }
      }
    }
  }
}
```

---

## Available Tools

### System Tools

| Tool | Purpose | Cost |
|------|---------|------|
| `deepr_capabilities` | Discovery: versioned capability map (roster, key tools + cost tiers, $0 paths, error contract). Call first | Free |
| `deepr_tool_search` | Dynamic tool discovery via BM25 search | Free |
| `deepr_status` | Health check (version, uptime, active jobs, spending) | Free |

### Research Tools

| Tool | Purpose | Cost |
|------|---------|------|
| `deepr_research` | Compatibility contract; production provider dispatch is blocked in v2.40 | Preview-only |
| `deepr_check_status` | Check job progress | Free |
| `deepr_get_result` | Get completed report | Free |
| `deepr_cancel_job` | Cancel running job | Free |
| `deepr_agentic_research` | Compatibility adapter; fails closed before provider work in v2.40 | Blocked |

### Expert Tools

| Tool | Purpose | Cost |
|------|---------|------|
| `deepr_list_experts` | List domain experts | Free |
| `deepr_query_expert` | Read-only single-expert query defaulting to `backend="local"` ($0); API and production plan backends gated | Free |
| `deepr_consult_experts` | Consult one or more experts and synthesize a versioned `deepr-consult-v1` artifact; supports `synthesis_backend=local` to avoid live metered fallback | Free to low |
| `deepr_start_expert_conversation` | Start a local-only conversation against a frozen expert snapshot | Free |
| `deepr_continue_expert_conversation` | Continue a local-only conversation with optimistic version and idempotency checks | Free |
| `deepr_get_expert_conversation` | Inspect durable conversation state | Free |
| `deepr_close_expert_conversation` | Close a durable expert conversation | Free |
| `deepr_compact_expert_conversation` | Build a read-only 9-section structured episode compaction card for an owned conversation | Free |
| `deepr_propose_expert_take` | Record a conversation-proposed research take without dispatching any job or reserving spend | Free |
| `deepr_list_expert_takes` | List proposed, admitted, settled, absorbed, or declined takes and return posts for an owned conversation | Free |
| `deepr_decline_expert_take` | Decline a proposed research take in an owned conversation | Free |
| `deepr_fork_expert_conversation` | Fork an owned conversation at a completed turn prefix preserving frozen snapshot, consumed capacity bounds, and immutable parent lineage | Free |
| `deepr_expert_conversation_tree` | Inspect parent/child branch and turn tree rooted at an owned conversation family (`$0`) | Free |
| `deepr_queue_conversation_message` | Enqueue a durable `steer` or `follow_up` message onto an owned conversation without running a turn (`$0`) | Free |
| `deepr_list_conversation_queue` | List queued `steer` and `follow_up` messages in dispatch order for an owned conversation (`$0`) | Free |
| `deepr_get_expert_info` | Expert details and stats | Free |
| `deepr_expert_manifest` | Expert manifest (policy + knowledge snapshot) | Free |
| `deepr_expert_validate` | Paid validation contract; production provider dispatch is blocked | Gated |
| `deepr_rank_gaps` | Rank an expert's knowledge gaps by value | Free |
| `deepr_expert_health_check` | Read-only knowledge-state audit (freshness, contradictions, provenance, gaps) | Free |
| `deepr_expert_loop_status` | Durable expert loop-run status, stop reasons, and next actions | Free |
| `deepr_semantic_recall` | Candidate belief recall for verifier or host-agent routing | Free |
| `deepr_expert_handoff` | Versioned read-only expert handoff payload for downstream agents | Free |
| `deepr_route_explain` | `$0` route card for an external harness. Overlap is a hint, not authority | Free |
| `deepr_route_gaps` | Route an expert's gaps to the best fill instrument (recon/distillr/primr/research) | Free |
| `deepr_expert_absorb` | Metered absorb contract; production provider dispatch is blocked | Gated |
| `deepr_reflect` | Metered evaluation is gated in v2.40; use scheduled CLI reflection on local capacity | Gated |
| `deepr_what_changed` | Perspective delta since a timestamp (added/revised/contested/archived) | Free |
| `deepr_contested` | Open contradiction pairs with both sides' claims and provenance | Free |
| `deepr_explain_belief` | Why the expert believes something (evidence, history, support chains) | Free |
| `deepr_temporal_edges` | Temporal edge qualifiers filtered by valid or observed time | Free |
| `deepr_lint_expert` | Read-only `$0` structural, temporal, and provenance lint checks with reviewable diff pack | Free |
| `deepr_search_expert_conversations` | Find past turns in an expert's saved conversations; every query word must appear; raw turns with dates | Free |
| `deepr_expert_history_pack` | Strict S2 point-in-time historical evidence packet reconstructed strictly from retained history at or before `observed_until` | Free |
| `deepr_expert_history_diff` | Strict S2 historical diff between two ISO 8601 cutoffs (`from_as_of` -> `to_as_of`) reconstructed strictly from retained history | Free |
| `deepr_list_expert_playbooks` | List S3 review-gated non-executable procedural playbooks for an expert | Free |
| `deepr_propose_expert_playbook` | Stage a draft S3 non-executable procedural playbook (`$0`, operator CLI `--yes` required to approve) | Free |
| `deepr_export_expert_positions` | Export a capped current-positions view with retained source hashes and replacement flags for session start | Free |
| `deepr_check_expert_independence` | Analyze cross-expert source origin independence, echo corroboration, and version skew (`$0`, read-only) | Free |
| `deepr_check_retraction_impact` | Compute deterministic ATMS source-retraction blast radius across beliefs, edges, and positions (`$0`, read-only) | Free |
| `deepr_expert_memory_status` | Read-only `$0` separation of retained corpus, study coverage, draft brief/graph, canonical TKG, and derived wiki state | Free |
| `deepr_expert_discover` | Read-only `$0` discovery of reusable specialists by declared field, scope, open questions, and deliverables (never by display name or portrait) | Free |

### Task Management Tools

| Tool | Purpose | Cost |
|------|---------|------|
| `deepr_get_task_progress` | Progress of a durable task | Free |
| `deepr_list_recoverable_tasks` | List resumable tasks for a job | Free |
| `deepr_resume_task` | Resume an interrupted task | Varies |
| `deepr_pause_task` | Pause a running task | Free |

### Skill Tools

| Tool | Purpose | Cost |
|------|---------|------|
| `deepr_list_skills` | List skills available to an expert | Free |
| `deepr_install_skill` | Install a skill into an expert | Free |

### Dynamic Discovery

Deepr uses a gateway pattern for context efficiency. By default, `tools/list` returns only `deepr_tool_search`. Agents search for capabilities by description:

```
deepr_tool_search(query="submit research job")  -> returns deepr_research schema
deepr_tool_search(query="expert knowledge")     -> returns expert tool schemas
```

This reduces initial context by ~85%.

---

## Resource URIs

Subscribe to resources for push notifications instead of polling (70% token savings):

### Campaign Resources (live)
| URI | Content |
|-----|---------|
| `deepr://campaigns/{id}/status` | Job phase, progress, cost |
| `deepr://campaigns/{id}/plan` | Research plan |
| `deepr://campaigns/{id}/beliefs` | Accumulated findings |

### Report Artifacts (completed)
| URI | Content |
|-----|---------|
| `deepr://reports/{id}/final.md` | Full research report |
| `deepr://reports/{id}/summary.json` | Report metadata |

### Log Artifacts (provenance)
| URI | Content |
|-----|---------|
| `deepr://logs/{id}/search_trace.json` | Search query history |
| `deepr://logs/{id}/decisions.md` | Decision log |

### Expert Resources (persistent)
| URI | Content |
|-----|---------|
| `deepr://experts/{id}/profile` | Expert metadata |
| `deepr://experts/{id}/beliefs` | Knowledge with confidence |
| `deepr://experts/{id}/gaps` | Known knowledge gaps |

---

## Prompt Templates

Three prompt templates available via `prompts/list`:

| Prompt | Description |
|--------|-------------|
| `deep_research_task` | Comprehensive research with executive summary |
| `expert_consultation` | Domain expert Q&A with gap handling |
| `comparative_analysis` | Multi-option comparison with decision matrix |

---

## Structured Errors

All tools return structured errors for agent retry/fallback:

```json
{
  "error_code": "BUDGET_EXCEEDED",
  "message": "Research blocked by cost safety: daily limit reached",
  "retry_hint": "Wait for daily limit reset",
  "fallback_suggestion": "Daily spent: $45.00"
}
```

Common error codes: `BUDGET_EXCEEDED`, `JOB_NOT_FOUND`, `EXPERT_NOT_FOUND`, `PROVIDER_NOT_CONFIGURED`, `BUDGET_INSUFFICIENT`, `EXPERT_REQUIRED`, `TOOL_NOT_FOUND`.

---

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `OPENAI_API_KEY` | Yes | OpenAI API key for research |
| `XAI_API_KEY` | No | xAI/Grok API key |
| `GEMINI_API_KEY` | No | Google Gemini API key |
| `AZURE_OPENAI_API_KEY` | No | Azure OpenAI API key |
| `DEEPR_LOG_LEVEL` | No | Logging level (default: INFO) |
| `DEEPR_LOG_FORMAT` | No | `text` or `json` (default: text) |
| `DEEPR_MCP_KEYS_PATH` | No | Experimental scoped-key store for HTTP MCP auth; enables per-key mode, expert-scope, budget, and rate-limit checks before `tools/call` dispatch |
| `DEEPR_MCP_AUTH_TOKEN` | No | Shared-token fallback for HTTP MCP auth |

---

## Scoped HTTP Keys

Experimental HTTP MCP keys are local records used by the HTTP transport when
`DEEPR_MCP_KEYS_PATH` points at a key store:

```bash
deepr mcp keys create --mode read_only --expert "AI Strategy Expert" --rate-limit 30
deepr mcp keys list
deepr mcp keys revoke <key-id>
deepr mcp audit list
deepr mcp audit summary
```

Created secrets are shown once. `list` never prints secrets or stored hashes.
Scoped HTTP calls enforce the stored budget ceiling before dispatch from prior
audited spend and deterministic tool estimates. Metered tools without an
estimate are denied before handler dispatch. Scoped HTTP calls also enforce the
optional per-key calls-per-minute limit from recent audited calls, return retry
metadata on rate-limit denials, and write successful response costs back to the
remote audit log. `deepr mcp audit list` reads that local append-only audit log
with optional `--key-id`, `--tool`, `--outcome`, `--limit`, and `--json`
filters.
`deepr mcp audit summary` aggregates the same records by key, tool, and outcome.
HTTP POST concurrency is capped at 32 by default. Override it with
`DEEPR_MCP_HTTP_MAX_CONCURRENCY` or `deepr mcp serve --http --max-concurrency`.

To create a trial key and a copy-ready handoff for another agent, use:

```bash
deepr mcp agent-guide --host 0.0.0.0 --public-host 192.168.44.62 --key-id agent-trial --budget 0 --rate-limit 30
```

The guide includes the server command, endpoint, bearer token, allowed tool
rules, and a no-metered `deepr_consult_experts` example. Use `--expert "Name"`
once for a single-expert consult or repeat it for a fixed expert council. Use
`--synthesis-backend local` for an explicit local-capacity consult,
or `--output data/security/agent-guide.md` to write a file. Because the guide
contains a bearer token, repo-local output paths must be git-ignored unless
`--allow-tracked-output` is passed intentionally.

## HTTP Serve Mode

Stdio remains the default MCP transport. For a remote-capable local endpoint,
run the same server over Streamable HTTP:

```bash
deepr mcp keys create --mode read_only --rate-limit 30 --keys-path data/security/mcp_keys.json
deepr mcp serve --http --host 127.0.0.1 --port 8765 --max-concurrency 32 --keys-path data/security/mcp_keys.json
```

The HTTP listener binds to loopback by default. A reachable bind such as
`--host 0.0.0.0` must have a shared token or at least one active scoped key,
otherwise startup is refused.

### Reaching experts from another machine on your LAN

An agent on a different machine on the same network can consult your experts.
Bind to a reachable interface with auth, then point the agent at this host's LAN
IP:

```bash
# On the host that has the experts (find its LAN IP, e.g. 192.168.44.62):
deepr mcp serve --http --host 0.0.0.0 --port 8765 --auth-token "$DEEPR_MCP_TOKEN"

# Configure the other machine's MCP client with this endpoint and token.
```

The inbound server accepts authenticated initialize, tools/list, and authorized
tools/call requests; the same endpoint without the token is rejected
`Unauthorized` on every call except the unauthenticated health ping.
Two operational notes: open the chosen port in the host firewall (Windows will
prompt on first bind), and prefer scoped keys (`--keys-path`) over a shared
`--auth-token` so you can scope an agent to specific experts and a budget and
revoke it independently. For anything beyond a trusted LAN, terminate TLS at a
reverse proxy (see [deploy/mcp-http.md](../deploy/mcp-http.md)) rather than
exposing plaintext HTTP.

For remote host setup, emit a token-redacted registration manifest without
probing the endpoint:

```bash
deepr mcp registration-manifest https://mcp.example.com/mcp \
  --agent-name planner \
  --output mcp-registration.json
```

The manifest uses `deepr-mcp-registration-manifest-v1`, includes endpoint,
auth-header, scoped-key, and audit-schema metadata, and never serializes a
bearer token. It records remote smoke as blocked pending cost authority.
`--skip-smoke` is the default. Explicit `--smoke` still opens no connection,
embeds the fail-closed report, and exits nonzero.

For a hosted reverse-proxy recipe with TLS and scoped-key guidance, see
[deploy/mcp-http.md](../deploy/mcp-http.md). For a repeatable containerized
local service, use [deploy/mcp-http/](../deploy/mcp-http/) and bootstrap a
scoped key before `docker compose up`.

---

## Architecture

```
StdioServer (JSON-RPC transport)
    -> Method dispatch (initialize, tools/*, resources/*, prompts/*)
        -> DeeprMCPServer (business logic)
            -> MCPResourceHandler (resource reads, subscriptions)
            -> JobManager (job lifecycle, notifications)
            -> GatewayTool + ToolRegistry (BM25 dynamic discovery)
            -> ResearchOrchestrator (research execution)
            -> ExpertStore (expert management)
```

**Transport**: stdio (JSON-RPC 2.0 over stdin/stdout)
**Job Tracking**: In-memory with SQLite persistence (`data/mcp_jobs.db`)
**Logging**: Structured JSON to stderr (for OpenClaw log aggregation)

---

## Troubleshooting

**Server not starting:**
- Verify Python 3.11.5+: `python --version`
- Verify Deepr installed: `pip show deepr` or `deepr --version`
- Try absolute Python path in config
- Check logs in your runtime (Claude Desktop: Help -> View Logs)

**API key issues:**
- Verify key in config JSON (no extra quotes/spaces)
- The OpenClaw reference profile intentionally contains no provider keys. Adding
  credentials is a separate, explicitly authorized configuration outside that
  zero-spend reference.
- Test with `deepr doctor` from CLI

**"No tools found":**
- Deepr uses dynamic discovery. Ask: "Search for research tools" to trigger `deepr_tool_search`
- Or use `deepr_status` to verify the server is running

**Job not found after restart:**
- Jobs are persisted in SQLite but provider instances are lost
- Check `data/mcp_jobs.db` for job history
- Re-submit if needed

---

**Tools:** 56 (3 system + 5 research + 42 expert + 4 task management + 2 skills)
**Resources:** 10 URI schemes across 4 resource types
**Prompts:** 3 templates
