# Cross-Project Specialist Reuse Validation (2026-12-25)

## Summary

Validated the end-to-end `#484` cross-project specialist discovery, scoped
handoff, and `$0.00` local inference flow inside an isolated temporary expert
store (`%TEMP%`) using a local native `llama.cpp` server running
`Hy-MT3-7B-Q4_K_M.gguf` (`-ngl 0 -c 2048` on loopback `127.0.0.1`) with
zero modifications to real operator `data/experts` and `$0.00` API spend.

## Pre-Check Conditions and Constraints

- Disposable temporary workspace created under the OS temp directory and deleted
  after receipt capture. Real repository `data/experts/` remained untouched.
- Synthetic Project A and Project B retained evidence fixtures seeded only inside
  the temporary expert directory (`archive_specialist`), with a Project A
  private marker excluded from Project B handoffs.
- Local inference bound strictly to `deepr-llama-cpp-launch-v1`
  (`LlamaCppAdmission` + `LlamaCppBackend` on loopback) with server shutdown
  and slot-idle cleanup verified.
- Paid APIs disabled; total recorded spend across all steps and canonical
  `CostLedger` events: `$0.00`.

## Observed Smoke Receipts

### 1. Discovery (`deepr expert discover`)

- Method-terms match (`"idempotency retry webhook"`):
  - `status`: `matched`
  - `count`: `1`
  - `cost_usd`: `0.0`
- Display-name-only non-match (`"MapleLeafSpecialist"`):
  - `status`: `no_relevant_specialist`
  - `auto_created`: `false`
  - `fallback`: `false`

### 2. Scoped Cross-Project Brief Handoff (`deepr expert brief-handoff`)

- Unauthorized Project B call (without explicit `--authorize-scope`):
  - `abstained`: `true`
  - `host_grants_authority`: `false`
- Authorized Project B call (`--authorize-scope` with `--allowed-origin` and `--private-marker`):
  - `stable_expert_id`: `archive_specialist`
  - `equal_request_digest` across independent replay hosts: `true`
  - `request_digest`: `c40215eeb30bdf48`
  - `claims_count`: `1`
  - `revisions_count`: `1`
  - `excluded_private`: `1`
  - `canonical_unchanged` (SHA-256 tree hash before vs after handoff): `true`
  - `cost_usd`: `0.0`

### 3. Local Native `llama.cpp` Reasoning Over Scoped Brief

- Schema: `deepr-llama-cpp-run-v1`
- Request ID: `e748fb4b24a84c36b316d8235e08bc74`
- Timestamp: `2026-12-25T20:24:35.858228+00:00`
- Backend: `llama_cpp`
- Model: `Hy-MT3-7B-Q4_K_M.gguf` (`quantization`: `Q4_K_M`)
- Binary SHA-256 prefix: `8f3d4c007ce1`
- Model shard SHA-256 prefix: `e08a5098918c`
- Context tokens: `2048` (`tokens_input`: `373`, `tokens_output`: `47`)
- Elapsed seconds: `10.0775` (`predicted_per_second`: `4.99`)
- Prompt SHA-256: `a99688ca7324c09cc9a2925d051613340974bb2bb11f38bbffd72ab306f544b9`
- Schema SHA-256: `9e0e56f7ae15121c5d8b9569010f94a86f0132f131145e8f13a5174e3c79d23b`
- Response SHA-256: `e5fecee60f6cdf47b17d12192f4bee03dd73e5190e2b574ed9afceac446531f1`
- Parsed output fields:
  - `recommendation`: `"Enforce deterministic idempotency keys on retried mutations."`
  - `cited_locator`: `"https://docs.method.example/protocol-v2"`
  - `private_marker_present`: `false`
- Outcome & Ledger:
  - `outcome`: `passed`
  - `slot_released`: `true`
  - `cost_usd`: `0.0`
  - `ledger_events`: `1`
  - `ledger_total_usd`: `0.0`
  - `unsettled_cancellation`: `false`

## Scope and Material Limits

- This smoke validates deterministic discovery, fail-closed project boundary
  enforcement, cross-host replay digest determinism, canonical store immutability,
  and single-turn structured `$0.00` local inference over the permitted brief on
  synthetic fixtures.
- It does not claim general benchmark superiority over focused single-context
  readers on held-out real-world tasks; comparative metrics remain recorded via
  `evaluate_returning_vs_fresh_study` without conflating recall or stale claims
  with competence.
