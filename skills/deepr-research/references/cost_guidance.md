# Cost and budget guidance

## Core rules

1. A budget is a hard ceiling, not a target or fixed quote.
2. Preview and dispatch must use the same finite request envelope.
3. Reserve the maximum before provider dispatch.
4. Durably mark the provider boundary before the call.
5. Settle exact reported usage when valid; otherwise settle the conservative
   reserved bound after an ambiguous provider outcome.
6. Write every spend source to the append-only canonical ledger.
7. Never retry or switch metered providers without a separate approved
   reservation.

MCP `deepr_research` and unattended metered API runs stay quarantined. The only
live paid path is attended interactive CLI `deepr research --provider openrouter`
after a stored key, owner monthly ceiling, wallet credits, and explicit
`deepr budget authorize openrouter`.

Do not use static "typical cost" tables as authorization. Pricing, context
limits, built-in tool charges, provider-request count, output ceilings, and
serialized payload size determine the current hard envelope.

## Capacity classes

| Capacity | Deepr dollar ledger | Important caveat |
|----------|---------------------|------------------|
| Local Ollama / pinned llama.cpp | `$0` | Consumes local hardware and may be busy |
| Plan-quota CLI adapters | Blocked in production | Dormant wiring only; managed-policy hooks prevent confinement |
| Attended OpenRouter CLI | Bounded user spend | Requires stored key, ceiling, credits, and `budget authorize openrouter` |
| MCP / scheduled metered API | Blocked | Fails closed even when positive budget flags are passed |

CLI presence is never proof of executable plan capacity.

## Inspect a metered preview

- Use `deepr research QUESTION --provider PROVIDER --model MODEL --preview`.
- State the selected provider, model, tools, and budget ceiling.
- Explain the maximum envelope and confirm the preview makes no paid request.
- Keep preview, authorization (`budget authorize`), and execution distinct.

If the current model/tool combination is unpriced or request-unbounded, stop.
Do not estimate from a similar model or remove a guard to make the call pass.

## Inspect recorded settlement

- Report actual settled cost and cumulative task spend.
- If the outcome is ambiguous, say that the conservative ceiling may have been
  charged in Deepr's ledger.
- Reconcile provider-reported usage when the adapter supports it.
- Do not call a fallback provider automatically.

## Multi-call work

Metered batch, campaign, team, continuation, prepared, and autonomous runs are
gated until one durable parent reservation covers every nested call and each
child settles exactly. `$0` previews do not authorize execution.

Hosted file upload, indexing, search, vector retention, retrieval, and cleanup
are also gated until those lifecycle costs fit the same reservation.

## Local waits

A scheduled local `busy` result costs `$0` and records the next action. Report
the retry time and stop. Do not wait in-process for hours and do not fall
through to plan or paid API capacity.
