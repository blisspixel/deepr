# Research capacity reference

## Works now

| Capacity | Supported use | Cost posture |
|----------|---------------|--------------|
| Local Ollama / pinned llama.cpp | Expert setup, sync, absorb (`--local`), local eval, read-only query/consult (`backend="local"`) | `$0` Deepr marginal cost; uses local hardware |
| API preview | Write-free CLI `--preview` envelope and OpenRouter metadata checks | `$0`; preview makes no provider call |
| Attended OpenRouter CLI | One pinned no-tool interactive CLI completion after key, owner ceiling, wallet credits, and `budget authorize openrouter` | Explicit bounded user spend; MCP/schedules stay blocked |
| Stored state | Expert reads, handoffs, memory lifecycle status, reports | `$0` and no provider dispatch |

All production plan-quota adapters are currently execution-blocked (dormant
wiring and synthetic test coverage only). Managed Gemini Deep Research, xAI
multi-agent research, Azure Foundry agents, MCP `deepr_research`, hosted
file/vector context, automatic metered fallback, and multi-call metered runs
are gated.

## Choose a path

```text
Does stored expert state already answer the question?
  YES -> Inspect or consult with backend="local" ($0) if admitted local capacity exists.
  NO  -> Need a paid preview or single attended CLI query?
          PREVIEW -> deepr research ... --preview ($0).
          PAID CLI -> Attended OpenRouter CLI after `deepr budget authorize openrouter`.
          NO CAPACITY -> Report missing capacity cleanly; never substitute plan or unapproved API paths.
```

For scheduled expert maintenance, choose only admitted local capacity. A busy
local GPU produces a waiting outcome with retry guidance and never falls
through to plan or paid API capacity.

## Existing-job async inspection

```text
1. Use an existing accepted job id; do not dispatch blocked MCP paid runs.
2. Retain job_id, trace_id, and returned resource URIs.
3. Subscribe to the returned status URI or call deepr_check_status.
4. Retrieve the final report with deepr_get_result.
5. Preserve citations and report actual settled cost.
```

The returned resource URI is authoritative. Do not assume every job has a
multi-phase campaign plan or intermediate belief stream.

## Gated adapters

The following may remain discoverable for compatibility but fail closed before
provider work:

- all production plan-quota CLI adapters (`backend="plan"`, `synthesis_backend="plan"`);
- MCP `deepr_research` and `deepr_agentic_research`;
- metered API council synthesis;
- metered batch, team, campaign, continuation, or prepared execution;
- automatic cross-provider retry or fallback;
- hosted upload, file search, or vector-store research attachment;
- standalone metered expert chat and metered expert lifecycle mutation.

Do not work around these gates with repeated single calls, hidden retries, or a
larger budget.
