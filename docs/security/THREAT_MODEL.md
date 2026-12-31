# Deepr Threat Model

Status: current with Deepr v2.51.38. Last reviewed: 2026-12-31.
Attended OpenRouter research rechecks the exact public route before a hold.
The metadata request receives only the model slug. No prompt or credential
is sent. The catalog can change after the check, so the hard stop, budget
reservation and request price filters remain necessary.

Specialist profiles treat model output as proposed content. The application
owns identity continuity and shift history. Research workers report evidence
that the coordinator checks against retained bytes and source metadata.
A lane digest binds an assignment to the host's retained input. It is
neither worker authentication nor a full record of worker activity. Wiki
generation checks study, brief and position ownership and uses indexed
source verification. A scoped comparison omits unrelated position records.
Local file locks serialize cooperating writers. Playbook hashes detect
inconsistent content, but a local writer able to replace the entire record
could also replace its history. These checks grant no execution authority.

Dashboard source requests select an indexed digest. Corpus reads reject
redirected paths and multiply linked files, and the dashboard verifies the
normalized digest before returning text. This protects against stale files
and static redirection. Concurrent replacement by a hostile process with
the same filesystem rights is outside this check.

The dashboard preserves saved accents. Optional DOCX imports happen on demand.
Stale-brief fallback and isolated research rereads check normalized content
hashes before presenting verified passages. This detects changed bytes, but
cannot establish source truth, speaker identity or completeness. Reading
Gemini model steps grants no authorization to continue or retry a request.

Compatible patch surface checked: 2026-10-22.
Compatible dependency and advisory surface checked: 2026-12-22 (dashboard npm
lock cleared `axios`, `es-toolkit`, and `postcss-selector-parser`; bandit `S`
ratchet paid down from `41` to `10`).
Transitive `pyasn1` decoder advisories patched in the lock on 2026-11-03
(0.6.5; CVE-2026-119194, CVE-2026-119195, CVE-2026-119196, CVE-2026-119197).
The dashboard lock uses `follow-redirects` 1.16.2 (CVE-2026-116689).
Experimental preparation boundary reviewed: 2026-10-25 (source and synthetic tests).

This document is the repository-scoped threat model for Deepr. It is intended
for security reviews, design reviews, and future bug discovery. It should stay
grounded in Deepr's actual product surface rather than generic model-security
concerns.

## Overview

Opt-in Python preparation admits only declared package/version coordinates to
fixed public PyPI endpoints. Private questions, captured expert context, source
bytes and delivered messages stay in an owner-scoped operation store; shared
receipts carry only bounded status and identity hashes. HTTP preparation requires
a scoped key even on loopback. Captured canonical inventory is checked before
dispatch and after finalization; concurrent legitimate changes cause refusal,
not rollback. These observational checks are not an atomic writer lock or an OS
sandbox. Source instructions remain untrusted evidence, and model interpretation
is not proof of support. Default consultation remains stored-context-only. See
[the preparation contract](../design/prepared-consultation.md).

Deepr is a local-first, multi-provider research and expert-memory system. It
routes research and expert-maintenance work through local models, explicit
plan-quota CLIs, or metered provider APIs, then persists reports, expert
profiles, beliefs, gaps, temporal edges, loop records, cost ledgers, MCP/A2A
handoff artifacts, and derived views.

Primary runtime surfaces:

- CLI commands under `src/deepr/cli/`.
- Web dashboard and API routes under `src/deepr/web/` and `src/deepr/api/`.
- MCP stdio and HTTP/SSE server under `src/deepr/mcp/`.
- A2A host-facing task and Agent Card surfaces under `src/deepr/a2a/`.
- Provider adapters under `src/deepr/providers/`.
- Local, plan-quota, and owned-capacity backends under `src/deepr/backends/`.
- Expert state, graph-commit, sync, consult, monitor, and memory-card flows
  under `src/deepr/experts/`.
- Local storage, reports, cost ledgers, quota ledgers, audit logs, schemas, and
  generated artifacts under the configured runtime data root.

The security goal is not to make model output "true" by rule. Deepr's security
goal is to keep attacker-controlled input, model-controlled output, provider
credentials, remote agent calls, local files, durable expert memory, and paid
capacity inside explicit trust boundaries. Deterministic code owns
authentication, authorization, schemas, path safety, rate limits, budget
gates, cost settlement, quota observation, audit logs, idempotency, locks, and
write boundaries. Human or calibrated-model judgment owns semantic meaning:
grounding, contradiction, deduplication, hallucination labels, synthesis
quality, and expert perspective quality.

## Threat Model, Trust Boundaries, and Assumptions

### Assets

Assets and privileges that matter:

- Provider API keys, plan CLI sessions, MCP scoped keys, web API tokens, and
  local environment variables.
- Metered provider budget, cumulative Deepr wallet state, per-job and calendar
  ceilings, durable paid holds, prepaid plan quota, local GPU time, and any
  quota-consuming external CLI calls.
- Expert memory: profiles, belief event logs, graph state, temporal edges,
  hypotheses, stances, original ideas, self-model records, consult traces, and
  loop records.
- Source material and generated artifacts: reports, source packs, handoff
  payloads, OKF bundles, memory cards, schema-versioned eval reports, and
  published MCP/A2A outputs.
- Local filesystem paths under the runtime data root and any configured
  reports, experts, documents, logs, or benchmark directories.
- Remote-call audit logs and cost/quota ledgers, which are security evidence as
  well as operational telemetry.
- Host-agent trust: MCP and A2A clients may use Deepr output to decide what to
  do next, so malformed, overbroad, or secret-bearing artifacts can become
  downstream security problems.

### Actors

- **Operator:** the human who installs Deepr, provides provider keys or plan CLI
  sessions, configures budgets, starts local or hosted endpoints, and approves
  paid or write-capable work.
- **Local user:** a user on the same workstation who can invoke the CLI or
  reach loopback services.
- **Remote host agent:** an MCP or A2A client that can read or call Deepr tools
  through stdio, loopback HTTP, or a TLS-proxied endpoint.
- **External content author:** a person or system controlling web pages, search
  snippets, uploaded docs, reports, source packs, prior artifacts, or tool
  outputs that Deepr ingests.
- **Provider or plan backend:** hosted model APIs and CLI tools that produce
  model output and may report usage, errors, quota state, or billing metadata.
- **Malicious reachable peer:** any network actor able to reach a public-bind
  web, MCP, or A2A endpoint.
- **Repository contributor:** a developer or dependency update that can change
  code, schemas, tests, configuration, or docs.

### Trust Boundaries

The main boundaries are:

- **Operator-controlled configuration to runtime behavior.** Environment
  variables, config files, local paths, provider keys, and CLI flags enter
  routing, provider construction, storage roots, and budget limits.
- **Untrusted content to prompts and expert memory.** Web results, scraped
  pages, uploaded docs, previous reports, first-party tool output, MCP tool
  output, and source-pack content are untrusted even when they are useful
  evidence. A captured Nemalo record can supply both text and quotation.
  Matching fields establish internal consistency only. They cannot certify
  origin or authorize a live read. Structured retention errors use fixed
  codes to avoid reflecting file content, local paths or native diagnostics.
- **Investigation inputs and retrieval.** Local plans do not construct a web
  search or page fetch. Online plans require `--allow-web-retrieval` at
  planning and again at execution or resume. The question, expert domains
  and requested URLs can then reach public services. A plan digest cannot
  grant that permission. Model admission and outbound containment remain
  separate checks.
- **Model output to durable writes.** Provider and plan outputs may propose
  claims, edges, gaps, hypotheses, stance, or self-model updates. They cannot
  directly mutate canonical memory without schema, verifier, review, budget,
  and apply gates. Proposed acquisition queries are string-only, deduplicated,
  and capped per search arm before execution; empty topics make no completion
  call, and fallback records omit provider exception messages.
- **Local-only surface to reachable network service.** Web, MCP HTTP, and A2A
  endpoints are low risk on loopback and high risk when reachable without
  scoped credentials, budgets, and rate limits.
- **Read-only host access to sensitive or mutating expert tools.** A host that
  can discover or query experts must not automatically gain permission to
  mutate memory, run paid research, execute tools, or read sensitive expert
  state.
- **Free-at-margin capacity to metered spend.** Local Ollama and explicit
  plan-quota capacity may be `$0` inside Deepr but still consume hardware,
  subscription quota, or external credits. API and metered-at-margin paths are
  premium and must remain explicit.
- **Local label to remote model execution.** An Ollama-compatible URL, model
  tag, or SDK object is not proof of owned local inference. Local-only graph
  work requires literal loopback, stable config-level cloud disablement, exact
  materialized GGUF provenance, credential-free transport, and no proxy,
  redirect, retry, tool, retrieval, plan, or API fallback.
- **Generated artifacts to downstream agent action.** Handoff, OKF, report,
  A2A, and MCP artifacts are derived views. They may inform another agent but
  are not the canonical expert store and must carry schema, trace, cost, and
  provenance metadata.
- **Developer and CI tooling to production guarantees.** Tests, scripts,
  fixtures, docs, and local agent scratch are not production inputs, but they
  must not leak real keys, encourage unsafe commands, or silently rely on live
  provider access.

### Assumptions

- Deepr does not train, fine-tune, serve, or protect model weights. Model
  training-time poisoning, model extraction, membership inference, and serving
  enclave defenses are provider responsibilities.
- The operator controls the machine, the configured provider accounts, and any
  plan CLI credentials. Deepr should warn and gate dangerous use, but it cannot
  prove vendor billing policy beyond observed usage, official metadata, and
  configured auth mode.
- Deepr's hard ceiling governs calls admitted through Deepr. It cannot stop
  another application, a manual call, or a compromised shared credential from
  spending against the same provider account. Provider account controls and
  authoritative billing exports remain an independent trust boundary.
- Local filesystem state is trusted only within validated roots. User-supplied
  path segments, artifact IDs, report IDs, expert names, source paths, and URLs
  are attacker-controlled until validated.
- Remote MCP HTTP and A2A use are experimental unless deployed behind HTTPS
  with scoped keys, per-key budgets, rate limits, audit logs, and endpoint
  smoke validation.
- Unit tests must not need provider keys or outbound network access. Live
  integration tests require an explicit opt-in and should never be the default
  developer path.

## Attack Surface, Mitigations, and Attacker Stories

### Ingestion and Prompt-Injection Surface

Attacker-controlled inputs:

- Web search snippets and scraped pages.
- Uploaded local documents and report files.
- Source packs, source-note windows, and source-pack manifests.
- Prior reports, campaign contexts, first-party tool output, and MCP tool
  results.
- Host-supplied consult prompts, expert questions, and A2A task requests.

Relevant attacker stories:

- A malicious web page instructs the model to ignore system instructions,
  reveal secrets, call tools, or write a false belief.
- A source pack embeds tool-call or JSON snippets that look like trusted MCP or
  A2A results.
- A high-authority looking document tries to turn a citation into a durable
  belief without verifier support.
- A host passes a prompt that attempts to coerce an expert into disclosing
  sensitive internal state or remote bearer tokens.

Existing controls:

- `src/deepr/utils/prompt_security.py` wraps and sanitizes untrusted content
  before prompt use.
- `src/deepr/experts/source_directives.py` labels retained passages whose text
  matches instruction-override, prompt-extraction, jailbreak or tool-call
  patterns, in consult passage headings, consult warnings and stale-brief
  fallback passages, and `expert retain` warns when it keeps one. The text is
  not rewritten. This is a pattern match that routes attention; a paraphrased
  instruction passes unlabelled.
- Consult-quality and hallucination-risk surfaces treat semantic labels as
  human or calibrated-model review outputs, not deterministic truth.
- Graph commit and sync apply paths use schema-versioned envelopes and
  explicit apply results before durable memory writes.
- Source packs, handoff payloads, consult traces, memory cards, OKF bundles,
  and generated reports are derived views over canonical state, not authority
  by themselves.
- `docs/plans/AGENTIC_BALANCE.md` requires deterministic code to guard
  side effects and model/human judgment to own meaning.

Security invariant:

Untrusted content can influence model judgment inside a bounded prompt, but it
must not by itself authorize spend, reveal credentials, bypass schemas, mutate
expert state, or convince deterministic code that a semantic claim is true.

### MCP, A2A, and Host-Agent Surface

Attacker-controlled inputs:

- MCP JSON-RPC requests, tool names, tool arguments, bearer tokens, scoped key
  values, and HTTP headers.
- A2A Agent Card consumers, task requests, metadata, backend selection, and
  attached artifacts.
- Remote host prompts and result consumers that may treat Deepr output as an
  action plan.

Relevant attacker stories:

- A remote host with read-only expectations calls a mutating tool or a paid API
  tool.
- A public MCP HTTP bind without credentials allows a network peer to read
  expert state or spend provider budget.
- A tool result spoofs another tool's output shape or hides a secret inside a
  returned artifact.
- A host asks for API synthesis while omitting an explicit budget or metered
  approval.
- A stale provider observation revives a completed, failed, or cancelled job,
  or lowers the accumulated cost after settlement.
- A malformed dependency graph leaves tasks waiting forever, while a status-only
  cancellation allows the underlying coroutine to continue producing effects.
- An overbroad wildcard resource URI receives events outside the intended
  campaign or expert resource.

Existing controls:

- `src/deepr/mcp/security/tool_allowlist.py` categorizes tools by read, write,
  execute, and sensitive behavior across `READ_ONLY`, `STANDARD`, `EXTENDED`,
  and `UNRESTRICTED` modes.
- `src/deepr/mcp/security/scoped_keys.py` stores scoped key hashes, supports
  revocation, expert allowlists, per-key budgets, rate limits, argument hashes,
  and remote audit records. Expert-scoped keys deny global discovery and
  generic research without an expert target. Key-store mutations serialize the
  complete read-modify-write transaction across processes.
- `src/deepr/mcp/transport/http.py` refuses unauthenticated public binds by
  default, accepts bearer or `X-Api-Key` auth, enforces concurrency limits,
  applies scoped-key authorization, applies rate and budget decisions, and
  records remote calls.
- `src/deepr/mcp/consult_validation.py` validates consult artifacts for schema,
  trace linkage, capacity posture, forbidden secrets, and no-metered fallback.
- `src/deepr/mcp/state/job_manager.py` rejects non-finite state values, prevents
  transitions out of terminal phases, clears terminal active-task state, and
  keeps accumulated cost monotonic. Status polling returns canonical terminal
  state without consulting a stale provider.
- `src/deepr/mcp/state/persistence.py` migrates legacy local schemas, updates
  parent rows without cascade-replacing nested state, validates related job
  identities before a transaction, and serializes access to the shared SQLite
  connection.
- `src/deepr/mcp/state/async_dispatcher.py` validates task identities,
  coroutines, dependency references, and acyclic ordering before execution.
  Cancellation reaches every tracked runner across concurrent batches.
- `src/deepr/mcp/state/subscriptions.py` accepts wildcard subscriptions only
  for canonical campaign and expert base URIs with safe identifiers.
- `src/deepr/a2a/consult_tasks.py` returns `METERED_API_DISABLED` for API-backed
  A2A consult synthesis before consult work. Positive budgets and legacy
  consent flags cannot lift the block.
- `src/deepr/a2a/output_contracts.py` validates published A2A envelope shape
  before host-facing output.

Security invariant:

Host-agent integration must be least privilege by default. Discovery is not
authorization, read access is not write access, and local or plan validation
must not silently fall through to provider APIs.

### Web Dashboard and API Surface

Attacker-controlled inputs:

- API request bodies, query strings, expert names, report IDs, uploaded files,
  provider/model selections, portrait-generation requests, benchmark
  preferences, and confirmation tokens.

Relevant attacker stories:

- A network peer reaches a web API intended for local use and submits paid
  research or deletes demo data.
- A request chooses an unsupported provider/model string to bypass routing or
  cost checks.
- A provider exception leaks internal cost-manager or API error details back to
  a caller.
- A user-triggered portrait request repeatedly calls a paid image API.

Existing controls:

- `src/deepr/web/app.py` requires `DEEPR_API_KEY` bearer or `X-Api-Key` checks
  for protected API routes and sanitizes `Content-Disposition` export filenames
  before writing HTTP response headers. Missing server authentication fails closed.
  Tokenless access requires a separate explicit compatibility flag and is
  accepted only from loopback.
- Web provider/model overrides are allowlisted before dispatch.
- `src/deepr/web/portrait_api.py` and related portrait helpers require
  explicit premium image provider intent, acknowledgement of the estimate, and
  create-once behavior unless regeneration is forced.
- `src/deepr/api/middleware/errors.py` returns generic unexpected errors and
  logs sanitized tracebacks.
- `src/deepr/utils/security.py` centralizes path validation, SSRF validation,
  safe path joining, identifier validation, and log redaction.

Security invariant:

Web/API callers must not reach paid calls, destructive demo actions, arbitrary
file paths, or internal exception details without explicit local deployment
intent and the same budget/write gates used by CLI and MCP.

### Provider API, Plan-Quota, and Cost Surface

Attacker-controlled inputs:

- Provider/model selections, user prompts, budgets, batch files, plan backend
  IDs, API-key environment variables, plan CLI output, provider usage payloads,
  and quota probe outputs.

Relevant attacker stories:

- A prompt or compromised host induces repeated premium API calls.
- A plan CLI authenticated by an API key is mistaken for subscription capacity.
- Untrusted research content induces a coding CLI to read local files or invoke
  native shell tools outside Deepr's intended answer-only capability.
- A provider returns missing usage data and Deepr settles a metered call as
  `$0`.
- A direct adapter or internal implementation call bypasses the durable paid
  reservation, substitutes another provider object, mutates the request, or
  reuses a prior dispatch grant.
- A caller injects an arbitrary model client and labels it local, plan quota,
  or zero dollars without proving the capacity source.
- A cache pre-warm or image-generation path causes silent recurring cost.
- A metered-at-margin CLI is auto-routed as if it were free quota.
- A subscription CLI has paid extra usage enabled, so a request that appears
  to consume only included quota becomes a billed call.
- Another application or compromised shared credential creates provider spend
  that is absent from Deepr's local ledger.
- A caller treats a funded local wallet as proof that an open postpaid provider
  account cannot exceed that amount.
- Concurrent requests reserve more than the remaining wallet, a calendar reset
  recreates wallet authority, or a top-up silently discards earlier drawdown.
- A locally constructed account-control file claims a hard provider limit or
  disabled overage without authenticated provider evidence.
- A forged, oversized, or secret-bearing provider identifier enters cost
  metadata and frustrates invoice joins or leaks sensitive state.
- A legacy ledger, reservation database, checkout cap, or canonical source
  registry is truncated or restored to an older state so past exposure
  disappears.
- A malformed quota observation crashes free-capacity selection, reports
  non-finite usage, makes an unavailable plan look empty, or restores a stale
  cached snapshot after a failed forced refresh.
- A model gateway silently falls back to another model or upstream provider,
  exceeds a dated price override, or bills a cache write outside its advertised
  prompt and completion ceiling.
- A caller mistakes a public route observation or sanitized current-key limit
  observation for authority to make an inference request.

Existing controls:

- `src/deepr/core/research.py` validates explicit per-job budgets and reserves
  cost before provider calls, then settles reported usage and refunds failed
  reservations where supported.
- `src/deepr/observability/cost_ledger.py` writes new append-only cost events
  under one stable per-user cost root and strictly includes legacy source-
  checkout cost state during migration.
- The canonical cost root has a durable random identity, monotonic registry
  prefix, ledger and reservation high-water evidence, strict duplicate-key
  parsing, and monotonic checkout `.env` caps. Missing, replaced, truncated, or
  widened registered state blocks paid authority. Whole-root rollback still
  requires explicit frozen-state reauthorization because there is no
  independent rollback oracle.
- Strict budget and cost views include canonical settled spend plus durable
  active holds and report zero authorizable headroom when money state cannot be
  read. Central metered wrappers preserve bounded provider HTTP request and
  object identifiers without recording prompts, responses, credentials, or
  endpoints.
- `src/deepr/core/spend_wallet.py` stores exact integer-cent cumulative local
  authority. Funding is additive, settlement and active holds draw down one
  wallet across provider and calendar boundaries, and there is no overdraft,
  automatic refill, or rollover. Reservation admission is serialized with
  wallet state and binds each hold to the wallet identity. Missing, corrupt,
  replaced, exhausted, or rollback-inconsistent wallet state authorizes zero.
- `src/deepr/backends/plan_quota/safety.py` and plan-quota adapters enforce
  auth-mode, stored-provider provenance, native-tool posture, marginal-cost,
  and no-surprise-bills decisions before explicit plan launches. Claude is the
  only current auto-routable adapter. Its client repeats a live metadata check
  before every model call, durably records the provider's paid-extra-usage
  state, and refuses unknown or enabled overage. It also runs in safe mode with
  empty tool and MCP surfaces, no session persistence, no slash commands, the
  included `sonnet` alias, and no API credential. Every other detected adapter fails
  before process construction.
- `src/deepr/backends/plan_quota/client.py` records `$0` Deepr cost events and
  quota observations for plan CLI calls and probes.
- Optional quota-tool observations accept only object-shaped provider and
  window records with finite percentages and reset times. Percentages are
  clamped, unavailable plans have no headroom, missing windows remain neutral,
  and forced refresh failure clears the prior cache without dispatching work.
- Registry pricing and provider-specific usage settlement account for cached
  token buckets, canonical queued-model rates, and provable paid-tool calls.
  Missing or inconsistent response model, token, tool, or settlement evidence
  consumes the full reservation or freezes paid dispatch.
- OpenRouter catalog entries are excluded from automatic routing, expert
  routing, and evaluation. Their no-key catalog check requires one currently
  matched standard endpoint metadata tag, rejects another non-tier variant
  under a base route, rejects fallback, bounds every reachable text-inference
  price class and discount, disables response caching, requests router
  metadata, and forbids paid request features. The current-key check uses a
  hidden prompt by default. Explicit `--from-env` uses the quarantined process
  copy when available or parses only the bounded checkout-local key without
  exporting it. It does not unquarantine or export the value or pass it to a
  child process. It makes one bounded read-only request without ambient proxy
  or redirects, and returns only sanitized limit evidence. Nullable provider
  controls are preserved as `null` and fail policy eligibility without being
  rendered as zero or rejected before the actual posture can be assessed. Both
  checks explicitly deny dispatch authority and do not fire inference.
  Attended `deepr research --provider openrouter` may construct one pinned
  inference client after wallet credits and `deepr budget authorize
  openrouter`. MCP, schedules, and automatic fallback stay denied. A future
  unattended adapter also needs authenticated proof of no applicable BYOK or
  enforced paid workspace defaults. It must reject cache HIT/MISS, non-default
  service tiers, BYOK, pipeline stages, searches, fetches, media, presets, and
  conflicting or missing total-cost evidence.
- Paid research persists an internal random binding plus provider, model, job,
  ceiling, and frozen request digest. Only the durable dispatch transition can
  mint the opaque one-use task-local grant accepted by the non-overridable
  provider base. Public queue metadata strips the binding.
- Local and plan-quota model factories mint private process-local zero-dollar
  proof only after admission. Arbitrary client types, capacity labels, and
  numeric zero estimates are not dispatch authority.
- Offline provider-billing reconciliation validates bounded normalized input,
  separates capacity classes, joins exact receipt identities, stores immutable
  applied evidence, and freezes on non-clean or failed apply. Paid account
  evidence is non-authoritative unless a provider-specific authenticated source
  verifier and current account, scope, and credential resolver both succeed.
  No generic production provider account-control adapter is installed in
  v2.50. OpenRouter attended one-shot uses the current-key limit as the
  provider hard stop. Other metered dispatch remains blocked. A funded Deepr
  wallet cannot enable those other paths: it is local spend authority, not
  proof that provider overage is impossible.
- Image generation auto-selects only local `$0` image endpoints by default.
  Premium image APIs require explicit provider choice or the single premium
  auto opt-in.

Security invariant:

Budgets and wallet credits are hard ceilings, not suggestions. Any path that can spend money or
consume scarce external quota must estimate before dispatch, require explicit
operator intent for premium paths, record usage afterward, and fail closed when
cost cannot be bounded. A local wallet is necessary authorization for the
attended metered path but never proof of provider funds or provider-side safety.
Production paid dispatch also requires authenticated provider-side prepaid or
hard-stop control bound to the active credential. The tighter boundary wins.
This invariant applies to Deepr-controlled dispatch; a
provider-side hard limit, disabled paid overage, scoped credential, monitored
alert, and billing reconciliation are required for account-wide protection.

### Local Filesystem, Storage, and Artifact Surface

Attacker-controlled inputs:

- Expert names, report IDs, job IDs, filenames, upload names, sandbox IDs,
  source paths, output paths, and generated artifact IDs.

Relevant attacker stories:

- A crafted report ID or filename escapes the configured reports root.
- A document path references files outside an expert's document directory.
- A generated guide or manifest writes bearer tokens into tracked files.
- A local artifact overwrites existing paid output without warning.
- A sandbox ID uses path traversal to read or write outside its workspace.
- Two report IDs share a shortened readable suffix and one job reads,
  overwrites, or deletes the other's files.
- Retention mistakes the campaign container for an old report directory and
  removes fresh campaign data.

Existing controls:

- `src/deepr/utils/security.py` provides `validate_path`,
  `safe_path_within`, `validate_path_segment`, file-size limits, file-extension
  checks, URL safety, and log redaction.
- `src/deepr/mcp/state/sandbox.py` validates sandbox paths, file names, token
  limits, and artifact write locations.
- Local storage and report storage validate job IDs and filenames before
  constructing local or blob-backed paths.
- Readable report lookup verifies the complete job ID stored in authoritative
  metadata. Trusted metadata fields cannot be overridden, the internal sidecar
  name is reserved, report replacement is atomic, and retention evaluates
  individual report ages without deleting the campaign container.
- MCP guide and registration-manifest flows redact bearer secrets from
  generated files.
- Portrait writes default to the runtime data root and archive the existing
  portrait before forced replacement.
- Generated HTML documentation escapes `<title>` values (`html.escape(..., quote=True)`),
  template submission invokes `sys.executable` instead of relying on bare `PATH`
  `python` resolution, and MCP/embedding loader helpers raise explicit `RuntimeError`
  guards instead of Python `-O`-strippable `assert` statements.

Security invariant:

Generated or user-supplied identifiers are path data, not filesystem authority.
They must resolve under the intended root, and generated artifacts must never
become a secret-storage mechanism.

### Expert Memory, Graph Commit, and Self-Improvement Surface

Attacker-controlled inputs:

- Source text, extracted claims, verifier outputs, recall candidates,
  consult-quality reviews, monitor proposals, self-model proposals, accepted
  records, graph commit envelopes, and replayed sidecars.

Relevant attacker stories:

- A poisoned source causes a false claim to become a high-confidence durable
  belief.
- A model marks its own output complete and pushes a self-model update that
  grants more authority.
- A lexical or structural signal is treated as proof that a claim is
  hallucinated or true.
- A replayed graph commit writes duplicate state or bypasses idempotency.

Existing controls:

- Graph commit envelopes and apply results are schema-versioned and idempotent.
- Claim verification can carry read-only recall context, but recall remains
  `candidate_only` and cannot itself write graph state.
- Original ideas, hypotheses, concepts, and stance are labeled perspective
  state, not verified external facts.
- Metacognitive monitor proposals preview by default, and accepted self-model
  records require explicit evidence and review before entering learning
  transactions as read-only guidance.
- Consult-quality and hallucination-risk reports are read-only unless a
  separate reviewed promotion command writes an eval or gap artifact.

Security invariant:

Model output may propose knowledge changes, but one explicit, replayable,
auditable write boundary must decide whether state changes. No model should be
able to upgrade its own authority, spend budget, or mark itself trustworthy
without external verification and deterministic gates.

### CI, Dependency, and Developer Workflow Surface

Attacker-controlled inputs:

- Pull requests, dependency updates, fixtures, docs examples, local `.env`
  files, generated logs, release notes, agent scratch files, and CI artifacts.

Relevant attacker stories:

- A fixture contains a key pattern and trains contributors to ignore secret
  scans.
- A test performs a live provider call when no live-test opt-in was intended.
- A doc example encourages a public bind without scoped auth.
- Agent scratch or logs are committed with local state, secrets, or provider
  responses.

Existing controls:

- `.agent/` and `logs/` are ignored. Agent scratch must stay in root `.agent/`.
- Unit tests block outbound network access by default and allow loopback only.
- CI runs ruff, file-size and complexity/security ratchets, strict mypy
  islands, docs consistency checks, Gitleaks history scanning, dependency
  audit, SBOM generation, and GitHub code scanning.
- Integration tests require explicit live-test opt-in.
- Docs require no AI-tool attribution, no emojis, no em dashes, and versioned
  command/schema claims that match CI-derived counts.

Security invariant:

The developer path must be keyless, offline, repeatable, and safe by default.
Anything requiring live provider access or external spend must be explicit and
segregated from the unit gate.

## Severity Calibration

### Critical

A finding is critical when it enables unauthenticated or weakly authenticated
remote access to secrets, durable writes, arbitrary execution, or unbounded
spend.

Examples:

- Public MCP HTTP or web API exposure that lets a reachable peer call mutating
  or paid tools without scoped credentials.
- A budget bypass that allows repeated metered provider or image API calls
  without explicit operator approval and cost-ledger settlement.
- A path traversal that writes executable or configuration content outside the
  configured runtime root.
- A generated MCP registration, guide, log, or release artifact that exposes a
  live bearer token or provider API key.
- A graph-commit or self-model path that lets untrusted model output mutate
  canonical memory or authority without schema and apply gates.

### High

A finding is high when it exposes sensitive expert state, enables a bounded but
material spend path, bypasses host-agent permissions, or lets untrusted content
cross into downstream agent action without contract validation.

Examples:

- A READ_ONLY scoped MCP key can call a sensitive, write, or execute tool.
- A remote A2A consult can select API synthesis without both explicit consent
  booleans and a positive finite budget.
- Provider usage settlement records a real metered call as `$0` because of
  missing registry pricing or missing usage buckets.
- An MCP/A2A output validation gap allows malformed consult artifacts with
  spoofed trace IDs, hidden secrets, or incorrect cost posture.
- An SSRF bypass lets hosted Deepr fetch cloud metadata or internal services
  through a web-search or scrape path.

### Medium

A finding is medium when it weakens auditability, reliability, provenance,
least privilege, or local data isolation, but does not by itself create
unbounded spend, remote code execution, or credential disclosure.

Examples:

- A prompt-injection wrapper is missing around one source-ingestion path, but
  later verifier and write gates still prevent direct memory mutation.
- A cost or quota event is missing for a `$0` plan-quota call, reducing volume
  visibility but not causing dollar spend.
- A generated artifact omits schema version, trace ID, or provenance fields
  required for downstream validation.
- A local-only endpoint gives overbroad data to same-machine callers while
  still requiring local access.
- A denial or exception path logs too much operational context after secret
  redaction but does not expose credentials.

### Low

A finding is low when it affects developer ergonomics, docs safety, local-only
observability, or advisory semantic quality without crossing a security trust
boundary.

Examples:

- A doc example omits a recommended validation command but does not encourage
  unsafe public deployment.
- A local read-only report includes a stale status label while canonical state
  remains intact.
- A hallucination-risk signal is incomplete or noisy but remains advisory,
  read-only, and non-blocking.
- A local test fixture needs clearer fake-key naming but is not a live secret.

### Out Of Scope Or Lower Severity By Design

These are not primary Deepr security findings unless repository code creates a
specific local failure mode:

- Model training data poisoning, model inversion, membership inference, model
  watermarking, confidential GPU serving, and model-weight protection. Deepr
  calls external models; it does not train or host them.
- Generic model hallucination as a standalone security vulnerability. It
  becomes security-relevant only when a Deepr boundary treats model output as
  authority for spend, writes, secrets, permissions, or downstream host action.
- Provider-side outage, billing change, model deprecation, or terms-of-service
  change by itself. Deepr's responsibility is honest detection, explicit
  opt-in, conservative pricing, safe fallback, and clear docs.
- Local operator misuse after explicit warnings, budget confirmations, and
  credentials are intentionally supplied. Deepr should make risky choices
  visible, but it cannot stop an authorized operator from spending their own
  budget.

## Guidance Checked

The following current guidance was checked on 2026-06-30 and used to calibrate
this threat model:

- OWASP Top 10 for LLM Applications 2025:
  <https://genai.owasp.org/llm-top-10/>
- OWASP Agentic AI Threats and Mitigations:
  <https://genai.owasp.org/resource/agentic-ai-threats-and-mitigations/>
- MITRE ATLAS:
  <https://atlas.mitre.org/>
- NIST AI 600-1, Artificial Intelligence Risk Management Framework,
  Generative Artificial Intelligence Profile:
  <https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf>
- Model Context Protocol specification 2025-11-25:
  <https://modelcontextprotocol.io/specification/2025-11-25>
- Model Context Protocol security best practices:
  <https://modelcontextprotocol.io/docs/tutorials/security/security_best_practices>
- A2A latest specification:
  <https://a2a-protocol.org/latest/specification/>
