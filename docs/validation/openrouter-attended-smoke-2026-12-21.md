# OpenRouter Live Metadata and Key-Control Verification (2026-12-21)

This note records the exact commands executed on 2026-12-21 for OpenRouter
catalog currency and fail-closed attended dispatch verification.

## 1. Write-Free Live Endpoint Catalog Check (`$0`, No Key)

Command run:

```bash
deepr providers openrouter-check --json
```

Result saved to [openrouter-2026-12-21.json](openrouter-2026-12-21.json):

- `schema_version`: `deepr-openrouter-catalog-check-v2`
- `checked_count`: `13`
- `all_catalog_eligible`: `true`
- `paid_requests`: `0`
- `api_key_loaded`: `false`
- `dispatch_authorized`: `false`

Notes from live metadata:

- Added `/ultrafast` alongside `/fast`, `/flex`, and `/priority` in
  `openrouter_catalog_check.py` after `openai/gpt-6.2-sol` exposed an
  `openai/ultrafast` upstream tier alongside `openai` and `openai/fast`.
- Set conservative registered cache-write caps matching live `1h` cache-write
  and >100K overrides on Anthropic (`claude-haiku-5.5` at `$0.50/$2.50/$0.05/$1.00`,
  `claude-sonnet-5.5` `cw=$4.00`, `claude-opus-5.5` `cw=$8.00`), pinned
  `qwen/qwen4-max` to `alibaba/us-east-1`, and set `deepseek/deepseek-v4.1-flash-1214`
  to conservative UTC-override caps (`$0.30/$1.20/$0.006/$0.30`).

## 2. Attended Key and Budget Boundary Verification (`$0` Spent)

Commands run:

```bash
deepr keys check --provider openrouter
deepr budget status
```

Observed output:

- Key status: `valid openrouter limit $20.00 remaining $20.00 (total cap)`
- Wallet status: `Authorized credits: $20.00`, `Settled from wallet: $0.57`,
  `Wallet available: $19.43`
- Local spend posture: `Provider hard boundary: not verified; paid API remains blocked`,
  `Mode: Paid API blocked (a binding spend cap is $0)`,
  `Effective monthly ceiling: $0.00`

No live inference call was dispatched (`$0.00` spent) because the checkout's
effective monthly ceiling was `$0.00` and `deepr budget authorize openrouter` had
not bound the key's hard cap to attended dispatch authority. Bypassing the
owner's configured `$0.00` ceiling during development would violate repository
spend policy. Operators wishing to exercise one bounded attended call may
explicitly set a `<= $5` owner ceiling, authorize OpenRouter, and run:

```bash
deepr budget set 5
deepr budget authorize openrouter
deepr research "Confirm model route" --provider openrouter --model openai/gpt-6-luna --limit 0.05 --no-web --no-code
```
