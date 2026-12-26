# /expert command

Inspect, create, maintain, and consult persistent experts through explicit
works-now `$0` local capacity.

## Read-only workspace inspection

```bash
deepr expert list
deepr expert info "Security Analyst"
deepr expert health-check "Security Analyst"
deepr expert loop-status "Security Analyst" --json
deepr expert memory-status "Security Analyst" --json
```

These surfaces inspect structured expert state. A health or validation pass is
not a semantic truth certificate.

## Provider-free local creation and maintenance

```bash
deepr expert make "Security Analyst" --local -d "Application security"
deepr expert sync "Security Analyst" --local --fresh-context -y
deepr expert absorb "Security Analyst" report.md --local
```

All production plan-quota adapters are currently execution-blocked (dormant
wiring only). Do not infer plan capacity from CLI presence or pass `--plan` as
a live workflow; visible plan backends refuse execution fail-closed.

Scheduled local work may return a durable `busy`/waiting result with a retry
time. Preserve that outcome and do not fall through to plan or paid API capacity.

## Consultation

Use `deepr_query_expert` only with:

- `backend="local"`, `agentic=false`, and budget `0` (admitted Ollama or pinned
  `DEEPR_LLAMA_CPP_LAUNCH_RECEIPT`).

Use `deepr_consult_experts` for one or several experts with
`synthesis_backend="local"`, keep the roster at 10 or fewer, preserve
disagreements, and keep live metered fallback disabled.

## Derived portability

Expert handoffs, memory cards, digests, OKF bundles, and skill exports are
regenerable views over structured state. Do not hand-edit them as authority.
Import and absorb must pass verification and explicit apply boundaries before
canonical belief state changes.

## Gated surfaces

Do not advertise or retry these as live workflows:

- all production plan-quota adapters (`--plan`, `backend="plan"`, `synthesis_backend="plan"`);
- generic nonlocal `expert make` or `--learn`;
- API curriculum planning, resume, refresh, synthesis, or council synthesis;
- metered `fill-gaps`, route-gaps, reflection, or sync/sync-all;
- paid portrait generation or API consult-quality judging;
- standalone metered `expert chat`;
- `deepr_query_expert backend="api"` or `agentic=true`.

Use local `$0`, dry-run, history-only, or read-only inspection alternatives. A
larger budget does not unlock a gated transaction.
