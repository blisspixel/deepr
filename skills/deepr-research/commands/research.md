# /research command

Preview a bounded research envelope at `$0`, or run a single attended interactive
CLI completion on OpenRouter after explicit budget authorization. Metered MCP
execution, autonomous multi-round research, batch, campaign, and continuation
paths stay blocked.

## Syntax

```bash
# Write-free envelope preview ($0)
deepr research "QUESTION" --provider PROVIDER --model MODEL --preview

# Explicit budget authorization + single attended OpenRouter CLI completion
deepr budget authorize openrouter
deepr research "QUESTION" --provider openrouter --model MODEL
```

## Authority separation

1. **Preview (`--preview`):** Inspects finite pricing, model, tools, and
   token bounds without spending or submitting a job.
2. **Budget authorization (`budget authorize openrouter`):** Separate explicit
   approval step required alongside stored key, owner monthly ceiling, and
   wallet credits.
3. **Attended CLI only:** Interactive terminal execution only; `--non-interactive`,
   `--yes`, `--json`, `--quiet`, schedules, and MCP `deepr_research` stay blocked.
4. **Existing jobs:** Inspect already accepted jobs read-only via
   `deepr_check_status` and `deepr_get_result`.

Do not pass hosted files and do not enable automatic cross-provider fallback. Do
not invoke `deepr_agentic_research` or MCP `deepr_research`; both fail closed in
the active capability registry.

## Errors

| Error | Resolution |
|-------|------------|
| `BUDGET_EXCEEDED` | Return the denial and ask before changing the ceiling |
| `BUDGET_INSUFFICIENT` | Show the required bound; do not weaken it |
| `PROVIDER_NOT_CONFIGURED` | Identify the missing explicit capacity without switching providers |
| Capacity/accounting unavailable | Stop or choose an explicit `$0` local expert consultation |

Related read-only commands: `/check`, `/costs`, and `/expert`.
