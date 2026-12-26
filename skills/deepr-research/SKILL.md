---
name: deepr-research
description: |
  Use Deepr for bounded deep research, async cited reports, and consultation
  with persistent domain experts. Trigger when a user asks for current sourced
  analysis, a research cost preview, a domain expert or expert council, or
  inspection of durable beliefs, gaps, confidence, and provenance.
metadata:
  deepr-version: "2.51.34"
  deepr-mcp-server: "deepr"
---

# Deepr research

Use Deepr as a bounded research and persistent-expert service. Preserve
citations, budget posture, capacity provenance, uncertainty, and dissent.
Schema-valid frontmatter and scope declarations aid review only and are not
runtime enforcement; the running CLI, MCP server, and budget gates enforce
all authority checks.

## Authority tiers and works-now surfaces

Separate install checks, workspace reads, local `$0` mutation, and explicit
budget authorization clearly:

1. **Install and diagnostics (read-only):** `deepr --version`, `deepr --help`,
   `deepr doctor --skip-connectivity --json`, `deepr capacity --json`, and
   `deepr mcp conformance --json`.
2. **Selected workspace reads (read-only):** Read-only MCP tools (`deepr_capabilities`,
   `deepr_tool_search`, `deepr_status`, `deepr_list_experts`, `deepr_get_expert_info`,
   `deepr_list_skills`), `deepr_check_status` / `deepr_get_result` on existing jobs,
   and read-only expert handoffs, memory lifecycle status, and reports.
3. **Local `$0` mutation and consultation (owned hardware):** Local Ollama or
   pinned native `llama.cpp` (`DEEPR_LLAMA_CPP_LAUNCH_RECEIPT`) for
   `expert make/sync/absorb --local`, `deepr eval local`, and read-only
   local consultation (`deepr_query_expert backend="local"` and
   `deepr_consult_experts synthesis_backend="local"`).
4. **Explicit budget authorization (attended CLI only):** Write-free API
   previews (`deepr research QUESTION --provider PROVIDER --model MODEL --preview`),
   plus one single attended interactive CLI completion via
   `deepr research --provider openrouter` after stored key, owner ceiling,
   wallet credits, and `deepr budget authorize openrouter`.

Treat these as execution-blocked, even if a tool or flag remains visible:

- All production plan-quota adapters (dormant wiring only; managed-policy
  hooks prevent safe confinement today).
- `deepr_agentic_research` and autonomous multi-round metered work.
- MCP `deepr_research` execution and metered API council synthesis.
- Automatic cross-provider metered fallback.
- Metered batch, campaign, team, prepared, or continuation execution.
- Hosted upload, file-search, or vector-store attachment to research.
- Generic metered expert creation, learning, resume, refresh, gap fill,
  reflection, portrait generation, or corpus calibration.

Do not retry a blocked surface with a larger budget or another provider. A
capacity gate means the accounting contract or runtime containment is
unavailable, not that the user asked a bad question.

## Select capacity explicitly

1. Prefer existing expert state when it already covers the question.
2. Prefer local `$0` capacity (`backend="local"` with admitted Ollama or pinned
   `llama.cpp` launch receipt) when local hardware is available.
3. Do not treat plan-quota CLIs as executable today. CLI presence is visibility
   only, and every production plan adapter fails closed before execution.
4. Use write-free API CLI previews to inspect finite envelopes, or attended CLI
   `deepr research --provider openrouter` after `deepr budget authorize openrouter`.
5. Never fall back silently between local, plan, and metered capacity classes.

## Preview one bounded research job

Use this sequence:

1. State that the budget is a maximum, not a predicted final charge.
2. Inspect the live tool schema with `deepr_tool_search`; MCP `deepr_research`
   is execution-blocked in current releases. Use CLI
   `deepr research QUESTION --provider PROVIDER --model MODEL --preview` at `$0`.
3. Keep hosted files, paid tools, automatic fallback, and inference disabled.
4. Report the estimated maximum and any dispatch block separately.
5. Inspect existing accepted jobs with `deepr_check_status` and `deepr_get_result`.
6. Execute a live `$` completion only in attended interactive CLI mode against
   OpenRouter after explicit `deepr budget authorize openrouter` approval.

Do not invent fixed prices or promise a completion time. Model rates, tool
charges, provider latency, and the hard request envelope determine the
admission result. If local capacity or an executable is absent, fail closed and
do not switch to plan or paid capacity.

## Consult persistent experts

Start by calling `deepr_list_experts` and, when useful,
`deepr_get_expert_info`. Then run one `$0` local read-only query:

```text
deepr_query_expert(
  expert_name="Security Analyst",
  question="What evidence should guide this decision?",
  backend="local",
  agentic=false,
  budget=0
)
```

No production plan adapter is execution-eligible. Never send plan-backed flags
as a zero-cost path. A fleet seat running with `DEEPR_RESEARCH_MODE=seat`
refuses blocked backends before any provider work.

For several experts, use `deepr_consult_experts` with
`synthesis_backend="local"`. Keep the roster at 10 or fewer, preserve
disagreements, and verify that `capacity.live_metered_fallback` is `false`.
`deepr_route_explain` is the `$0` card an external router inspects before
consulting; overlap hints never authorize execution.

An expert answer is a perspective over stored state, not ground truth. Surface
confidence, contested beliefs, stale evidence, missing sources, and known gaps.
Do not claim that a fresh research report was permanently absorbed unless a
separate verified write workflow actually completed.

## Handle local capacity defensively

For scheduled local maintenance, treat `busy` as a waiting outcome. Preserve
the returned retry time and do not fall through to plan or paid API capacity.
Expected retry guidance uses bounded 30-minute, 2-hour, then 6-hour cadence.
Explicit unscheduled local work is an operator override; do not simulate that
override on the user's behalf.

## Present results

- Lead with the answer.
- Preserve every citation marker and source URL returned by Deepr.
- Separate research-derived claims from your own inference.
- Include provider/capacity, actual settled cost, and important limits.
- Preserve council dissent instead of flattening it into false consensus.
- Say when semantic quality is unreviewed. Structural eval success is not proof
  that an answer is true or wise.

## Tool guide

| Tool | Use |
|------|-----|
| `deepr_capabilities` | Inspect active server protocol, limits, and advertised mode |
| `deepr_tool_search` | Discover a current tool schema before calling it |
| `deepr_status` | Inspect service readiness and spending posture |
| `deepr_list_skills` | Discover packaged read-only skill resources |
| `deepr_research` | Visible metered tool; MCP paid dispatch is blocked |
| `deepr_check_status` | Inspect an accepted job |
| `deepr_get_result` | Retrieve a completed cited report |
| `deepr_cancel_job` | Request cancellation and retain accounting state |
| `deepr_list_experts` | List persistent experts |
| `deepr_get_expert_info` | Inspect expert profile and gaps |
| `deepr_query_expert` | Run one local `$0` read-only expert turn |
| `deepr_consult_experts` | Produce a bounded one- or multi-expert consult artifact (`local`) |

## Error handling

- `BUDGET_EXCEEDED` or `BUDGET_INSUFFICIENT`: report the ceiling and capacity
  block; a larger budget cannot enable quarantined dispatch.
- `PROVIDER_NOT_CONFIGURED`: identify the missing explicit capacity without
  switching providers.
- `metered_expert_chat_accounting_unavailable` or another capacity block: use
  local `$0` read-only consultation or stop.
- Busy local capacity: report the durable wait and retry time.
- Ambiguous provider failure: do not resubmit automatically. The reservation
  may have been conservatively settled.

Read these only when needed:

- [Research modes](references/research_modes.md) for the exact works-now and
  gated research boundary.
- [Expert system](references/expert_system.md) for read-only consultation and
  verified update boundaries.
- [Cost guidance](references/cost_guidance.md) for ceilings and ledger rules.
- [MCP patterns](references/mcp_patterns.md) for discovery, resources, and
  host-agent contracts.
- [Troubleshooting](references/troubleshooting.md) for typed failure handling.
- [Prompt patterns](references/prompt_patterns.md) for bounded research prompts.
