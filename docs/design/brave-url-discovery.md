# Design: Explicitly Authorized Brave URL Discovery with Prepaid Hard Stops

Status: design and offline mock contract only (`LIVE_BRAVE_DISCOVERY_ENABLED = False`).
Live Brave Search execution remains disabled until separate owner approval,
verified customer plan terms, and written provider terms confirmation.

Issue reference: `#470` (follow-up discovery design alongside free discovery in `#468`).

## 1. Posture and Non-Negotiable Boundaries

- **Free-by-default web search remains untouched.** `WebSearchTool` in
  `src/deepr/tools/web_search.py` and `FreshContextConfig` in
  `src/deepr/backends/fresh_context.py` continue to execute only keyless direct
  DuckDuckGo (`ddgs 9.16.1`) and explicit public URL fetches. `WebSearchTool(backend="brave")`
  and `WebSearchTool(backend="tavily")` remain fail-closed.
- **Passive `BRAVE_API_KEY` remains inert.** Setting `BRAVE_API_KEY` in `.env`
  or process environment variables never enables Brave routing, autodetect, or
  fallback behavior.
- **Zero model or agent surface exposure.** No Brave discovery tool is
  registered in `src/deepr/mcp/` (`server.py`, `tool_allowlist.py`), queues,
  schedules, automatic expert formation, or context-builder bridges.
- **Hard `$0.00` incremental default.** This document and its mock-verified
  module authorize zero live network requests, zero paid calls, zero key reads,
  and zero policy relaxation.

## 2. Terms of Service (Sep 1, 2026) and Storage Restrictions

Under Brave Search API Terms of Service (updated Sep 1, 2026), section 3.2,
persistent storage of Search Results, derivative works, redistribution, and use
of Search Results or outputs to create, evaluate, train, fine-tune, benchmark,
or improve AI models or services (or reuse inside AgentCiv) are restricted.

Accordingly, this contract restricts the proposed surface to **ephemeral,
operator-attended URL discovery only**:

1. Discarded payload fields: titles, snippets, descriptions, raw JSON response
   bytes, and raw query text are discarded in memory and never persisted to
   disk, expert corpora, source notes, TKG beliefs, vector stores, traces,
   prompt fixtures, CI artifacts, or evaluations.
2. Transient URLs only: at most `MAX_TRANSIENT_URLS` (`20`) validated
   `http`/`https` destination URLs are returned transiently to the operator in
   memory (`persisted = False`).
3. Independent lawful follow-up fetch: if an operator manually selects one of
   those candidate URLs and publisher terms permit, Deepr's existing free fetch
   path retrieves publisher bytes independently with its own SHA-256 identity,
   provenance, and read-depth record without attributing page bytes to Brave.
4. No AI evaluation or benchmark training: neither Brave URLs nor raw snippets
   may feed automatic model judges, training sets, or benchmarks.

## 3. Pricing, Plan Attestation, and Prepaid Hard-Stop Contract

Published Brave documentation cites `$5 / 1,000` web requests (`$0.005` per
request) and mentions `$5` monthly credits and prepaid plans, but published
pricing is never treated as a free entitlement or an enforceable account cap.

Before a future live path could construct a preview, the caller must supply an
explicit `BravePlanAttestation` capturing verified account state:

- `plan_name`: explicit verified plan identifier.
- `unit_price_usd_per_request`: finite positive float (`> 0`); `None`, `0`, `NaN`,
  or negative prices fail closed (`unknown_unit_price`).
- `verified_prepaid_remaining_usd`: verified remaining prepaid balance; must be
  `>= unit_price_usd_per_request * max_requests`.
- `hard_spend_ceiling_usd`: finite float strictly `> 0` and
  `<= MAX_HARD_SPEND_CEILING_USD` (`$5.00`). Zero ceiling disables dispatch
  (`zero_spend_authority`).
- `auto_reload_enabled`: must be `False`. Any enabled auto-reload or postpaid
  overage risk refuses (`auto_reload_enabled`).
- `terms_attested`: must be `True` confirming permitted use under current plan
  terms.

## 4. Operator Preview Contract (`deepr search preview` example, not shipped)

Proposed future operator CLI shape (not yet exposed in CLI until Wave 1 terms
confirmation completes):

```bash
deepr search preview --backend brave --query "public technical specification" --max-requests 1
```

Properties enforced by `create_brave_discovery_preview` in
`src/deepr/tools/brave_discovery.py`:

- Deterministic local execution with zero network calls and zero `BRAVE_API_KEY`
  reads unless explicitly supplied.
- Binds fixed endpoint `https://api.search.brave.com/res/v1/web/search`, query
  SHA-256 digest (`query_sha256`), strict integer request cap (`1..5`, rejecting
  `bool`, `0`, negative, fractional, or `> 5` caps), estimated worst-case USD
  bound, prepaid availability summary, non-reversible PBKDF2-HMAC-SHA256
  credential fingerprint prefix (`16` hex chars), creation timestamp, and
  expiry (`TTL = 900s`).
- Never embeds raw query strings from private corpora without explicit operator
  review (`operator_reviewed_public_query=True`) and never embeds plaintext keys.
- Emits both human-readable text (`format_preview_text`) and JSON showing
  request count cap and upper monetary bound.

## 5. Attended Execution, Ledger Reservation, and Freeze Semantics

Implemented for offline mock verification in `BraveDiscoveryExecutor`:

1. **Pre-dispatch gates (zero network attempts on failure):**
   - Refuses live dispatch whenever `LIVE_BRAVE_DISCOVERY_ENABLED` is `False`
     unless explicit `allow_mock_transport=True` and mock `BraveTransport` are
     supplied (even if `BRAVE_API_KEY` exists in environment variables).
   - Requires `operator_confirmed=True` and a valid, unexpired, unused preview
     whose `endpoint`, `query_sha256`, `credential_fingerprint`, and
     attestation match the execute call (`FileLock`-serialized single-use claim).
   - Refuses proxy env vars (`require_unproxied_paid_transport()` + `DDGS_PROXY`/`BRAVE_PROXY`).
   - Enforces single in-flight concurrency lock (`concurrent_limit_exceeded`).
   - Refuses all new reservations whenever any prior reservation has status
     `frozen_unsettled`.
2. **Atomic reservation and attempt accounting before send:**
   - Reserves worst-case USD (`unit_price * max_requests`) in durable JSON state
     with `atomic_write_text(..., fsync=True)` before invoking transport.
   - Records `preview_id` as consumed once (no replay or repeated grant).
   - Counts **attempts dispatched**, not successful hits, before sending. Zero
     automatic retries; HTTP `429 Retry-After` never grants extra attempts and
     never retries automatically.
3. **Strict transport and billing validation:**
   - Fixed HTTPS URL only (`https://api.search.brave.com/res/v1/web/search`);
     `3xx` redirects or alternate `final_url` values fail closed.
   - Bounded timeout (`<= 15.0s`), response payload (`<= 262,144` bytes), and
     transient URLs (`<= 20`).
   - `200` and error status codes require explicit finite non-negative billing
     settlement fields (`billing.charged_usd` / `x-brave-charged-usd`);
     timeouts after dispatch, cancellations, transport exceptions, redirects,
     malformed JSON, oversized bodies, or missing billing fields transition the
     reservation to `frozen_unsettled` (`settled_usd=None`) and block further
     dispatches until explicit `reconcile_frozen_reservation(...)`.
   - Settled executions append one sanitized event to canonical `CostLedger`
     recording reservation/receipt/attempt/status metadata without raw queries,
     raw snippets, or credentials.
4. **Credential protection:**
   - `redact_credential` scrubs explicit keys, header tokens, query params, and
     `BSA...` strings from all errors, receipts, JSON outputs, and ledger metadata.

## 6. Refusal and Offline Test Matrix

Covered in `tests/unit/test_tools/test_brave_discovery.py` with sockets
disabled except loopback:

- **Default / DDG isolation:** `WebSearchTool()` (`auto`, `duckduckgo`, `brave`)
  unchanged; `BRAVE_API_KEY` env var remains inactive.
- **Pre-dispatch refusals (zero transport sends):** missing credential,
  zero/negative/fractional/`bool`/out-of-range `max_requests`, `$0` ceiling,
  ceiling `> $5.00`, depleted prepaid balance, unknown/zero/negative unit price,
  `auto_reload_enabled=True`, unattested terms, proxy env vars, unconfirmed
  execution, expired/reused/mismatched preview, concurrent execution lock,
  active frozen unsettled reservation.
- **Mock transport behaviors:** `200` transient URLs + `CostLedger` settlement +
  zero disk persistence; `401`/`403`/`429` (`Retry-After` ignored)/`5xx`;
  timeout after dispatch -> freeze -> unlock after reconciliation; missing
  billing fields -> freeze; malformed JSON -> freeze; oversized body -> freeze;
  redirect/alternate URL -> freeze; exception containing key -> wrapped and
  redacted; `asyncio.CancelledError` -> freeze and re-raise.
- **Surface isolation:** zero Brave registrations in `MCP` allowlist/tools or
  `FreshContextConfig`.

## 7. Future Owner-Approved Smoke Gate (Blocked)

No live network call may run until:
1. Written owner approval references this contract and verified plan terms.
2. Live unit price, remaining prepaid balance, `auto_reload_enabled=False`, and
   terms section 3.2 compliance are independently confirmed.
3. One isolated single-request public query smoke runs with explicit `max_requests=1`
   and `$0.00`-by-default policy remaining intact afterward.
