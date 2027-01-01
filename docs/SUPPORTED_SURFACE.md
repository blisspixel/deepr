# Supported Surface

Status: v2.51.38 current main, 2026-12-31. This document defines what users and host
agents can rely on today, what is experimental, what is planned only, and what
data remains portable if development stops. Unattended metered dispatch remains
frozen until provider account-control adapters land. The narrow attended absorb
path is structurally complete but remains execution-blocked without verified
provider prepaid-no-overage or hard-stop evidence. Attended OpenRouter research
is the exception: one pinned no-tool completion after wallet credits and
`deepr budget authorize openrouter`. Offline design and fail-closed mock
contract verification for Brave URL discovery (`docs/design/brave-url-discovery.md`,
`src/deepr/tools/brave_discovery.py`) keep `LIVE_BRAVE_DISCOVERY_ENABLED = False`,
leaving live Brave Search execution disabled (`#470`). Post-quantum release
manifest verification and confidential hybrid-KEX transport classification
remain planning/offline contracts (`docs/design/post-quantum-release-and-transport.md`,
`src/deepr/security/pq_release_policy.py`, `PRODUCTION_PQ_SIGNING_ENABLED = False`)
tested exclusively with disposable keys (`#488`).

**v2.51.36** preserves historical belief links as recorded at the requested
cutoff and keeps exact source citations bound to the cited edition.

### Local evidence checks in v2.51.38

Formation coverage thresholds use complete readable records in the selected
reading budget. Work roots require identifiers recognized from the URL or
title. An identifier present only in an origin key can remain unknown.
One retained excerpt can fit in full even if the publication extends beyond
it. A plan measures selection, without proving model delivery or learning.

An offline investigation's `local-input-delivery` receipt describes prepared
packets, including templates for phases that may never run. The completed
dispatch events record prompt message hashes (`prompt_sha256`). Neither implies the
model used the evidence. Public retrieval requires explicit opt-in on a
new online plan and again on execution or resume.

Research team reports keep `elapsed_ms` as a compatibility field for
`projected_elapsed_ms`. Focused work sums lane durations. Isolated work sums
the longest lane in each batch, including each resumed batch.
`summed_lane_ms` counts cumulative lane work. Host admission, overlap,
queueing and review are unobserved, so `observed_wall_ms` remains null.

### Native llama.cpp admission

A pinned launch with an expiry must still be valid after artifact checks,
after the server probes and immediately before sending the encoded request.
At the deadline the backend refuses dispatch. Cancellation during artifact
verification can leave a worker finishing a local read. The worker cannot
send requests. A refusal before dispatch creates no completion ledger event
or slot check. An explicit `capacity smoke-text` test still saves its failed
diagnostic receipt. After dispatch, cancellation uses the existing slot check.

If a confirmed text probe is interrupted, `capacity smoke-text --json`
exits 1 with a `deepr-local-smoke-interruption-v1` notice on stdout.
Its `outcome` is `canceled`. The CLI cannot establish whether the server
stopped, so `cancellation_settled` is `null`. The notice itself writes
nothing. Check the server slot before retrying. A previous readiness
receipt cannot establish the outcome of this attempt.

The smoke receipt measures the whole probe including admission. The backend
run receipt measures the completion phase after admission and preparation.
The server's `predicted_per_second` describes decoding only.

### Nemalo retention

After option parsing, `expert retain-nemalo --json`
returns a `deepr-nemalo-handoff-v1` receipt on success. For v2 replay, repeat
the recorded `max_bytes` with the original asset, representation, unit
and offset. A short excerpt can fit several limits. The field is null
when a valid limit is unavailable. Captured values remain unverified.
Keep the original reference and request for each selection. Use the returned
`receipt_file` basename inside the expert's `corpus/nemalo/` directory.
Identical text shares one corpus entry. The first receipt keeps the original
filename. Other bindings or verification modes use separate files. A retry
returns current counters and leaves the first saved counters in place.
Never pick a receipt by text hash alone. Older receipts stay unchanged and
may lack the limit. Recover it from the original request, never from excerpt
length. Only v2 replay is supported. A damaged or conflicting receipt can
produce `io_error` without replacing the existing file.

Live reads require an integer byte limit equal to the request. A missing
or mismatched limit or a quotation exceeding it returns
`response_bounds_mismatch` before retention.

Handled failures emit one JSON object on stdout, for example
`{"schema_version":"deepr-nemalo-handoff-error-v1","status":"error","reason":"invalid_cursor"}`.
A native timeout reports `nemalo_timeout`. When both text and quotation
are present they must match. A captured file cannot assert a live error
code or prove source authenticity. Check the exit code first. Missing
experts exit 2. Other handled failures exit 1. Option parsing errors remain
CLI diagnostics. Selector, timeout and evidence refusals happen before
retention. Check local state before retrying a storage failure because
writes may have partially completed.

### Historical brief availability

`expert brief-freshness NAME --as-of TIMESTAMP --json` checks the loaded
brief. The completion time belongs to that exact synthesis, including a
revision on an unchanged study. The cutoff includes the completion instant.
An earlier cutoff returns `brief_postdates_cutoff`. A receipt without a
verifiable binding between synthesis and time, including older receipts
dated to study start, returns `unverified_brief_availability`. A missing
receipt returns `unbound_missing_receipt`. Use only evidence available at
the requested cutoff in these cases. No prior version is fetched or
backfilled. Current freshness checks still apply without an as-of cutoff.

### Earlier releases

**v2.51.35 highlights.** Ships the closed-loop practitioner and native local
runtime improvements across PRs `#499`-`#502` and Wave 3 demo/documentation polish:
adds the deterministic 7-layer `$0` practitioner context compiler
(`deepr.experts.consult_enrichment`), unified native `llama.cpp` runtime resolution
(`DEEPR_LLAMA_CPP_LAUNCH_RECEIPT`, `deepr capacity pin-llama-cpp`, strict JSON
schema `brief_json_schema`, and `cache_prompt: true` prefix reuse) in `#499`; fixes
exact `nemaloevidence2:` live replay and explicit `--unit` / `--text-offset` binding
qualified against published `nemalo v0.6.0` (`#498`, `#500`); aligns
`skills/deepr-research` and packaged Agent Plugin skills with live
`SkillCapabilityProjection` (`#497`, `#501`); adds outcome-grounded reflection and
review-gated draft playbooks (`deepr expert reflect-outcomes`), historical hash-only brief promotion (the legacy `deepr expert promote-beliefs --apply`
path is now held pending independently reviewed claim-level admission; no new beliefs or edges
are written and existing graphs remain unchanged), and continuous Nemalo `operations_sequence` library
watch and read-only public source discovery (`deepr expert sync-nemalo`,
`deepr expert discover-nemalo`) verified end-to-end at `$0.00` on a 24 GiB GPU
running `Qwen4-35B-A3B` (`UD-IQ4_XS`) in `#502`; and upgrades `scripts/create_demo_experts.py`
plus the `assets/` dashboard and CLI walkthrough screenshots to showcase full v2
practitioner state at `$0.00`. The historical CLI image and TKG portion of the December 26
receipt are superseded as promotion authority, not rewritten or result-revalidated. See
[Qwen4 practitioner ablation (2026-12-26)](validation/qwen4-35b-practitioner-ablation-2026-12-26.md)
and [Nemalo v0.6.0 PDF validation (2026-12-26)](validation/nemalo-v060-pdf-evidence-2026-12-26.md).

**v2.51.34 highlights.** Hardens Waves 0-3 + follow-up PRs across 24 source
modules (`#494`) for Windows PID path attestation, PQ pre-release downgrade/NaN/revocation
checks, Brave crash recovery & preview HMAC, MCP `expert_allowlist` validation,
scholarly resolver URL/path traversal safety, PNG decompression-bomb caps, and
canonical host-path stripping; fixes brief synthesis payload-ID collisions so
models cite Deepr's leading `<lens>-<hex>` IDs verbatim; verifies an end-to-end
`$0.00` RTX 4090 `Qwen4-35B-A3B-UD-IQ4_XS` run
([Qwen4 local validation report](validation/qwen4-local-specialist-validation-2026-12-25.md));
wires read-only `GET /api/experts/<name>/portrait-readiness` into Expert
Perspective; refreshes dark dashboard & CLI screenshots (`#495`).

**v2.51.33 highlights.** Ships local specialist quality and lifecycle reliability
across Waves 0-3 (`#466`-`#468`, `#471`, `#474`-`#484`), bounded `ROADMAP.md`
decision-entrypoint navigation with full archive in `docs/roadmap/HISTORY.md`
(`#490`), fail-closed Brave offline mock verification (`#470`,
`LIVE_BRAVE_DISCOVERY_ENABLED = False`), and offline disposable-key post-quantum
release verification and confidential transport classification (`#488`,
`PRODUCTION_PQ_SIGNING_ENABLED = False`). Adds exact-ID scholarly
alternate-route lookup (`deepr expert scholarly-lookup`, `scholarly_lookup`,
`scholarly_resolver`, `corpus_content_quality`, per-arm search quotas),
formation failure diagnostics + `--retry-resumable` (`formation_diagnostics`),
substantive `[F*]` citation groundedness auditing (`--check-citations`,
`citation_evidence_audit`), read-only multi-expert campaign receipts (`deepr fleet
campaign-status`, `campaign_receipt`), separate `$0` local text/image readiness
and GPU-busy deferral (`deepr capacity readiness`, `smoke-text`, `smoke-image`,
`GET /api/capacity/local-readiness`), pinned native single-model `llama.cpp`
admission and `$0` completion (`llama_cpp_admission`, `llama_cpp`), bounded
Nemalo library evidence handoff (`deepr expert retain-nemalo`,
`nemalo_handoff`), milestone personal identity reflection (`deepr expert
profile --preview|--milestone|--decline`, `GET /api/experts/<name>/identity-stage`),
qualified self-described `$0` portraits (`deepr expert portrait --preview`,
`GET /api/experts/<name>/portrait-readiness`, `portrait_lifecycle`, no hidden
auto-render on profile updates), explicit memory lifecycle separation (`deepr expert memory-status`, Web
`GET /api/experts/<name>/memory-status`, and `deepr_expert_memory_status`),
and read-only cross-project specialist discovery, scoped handoff, and
returning-vs-fresh comparison (`deepr expert discover`, `deepr expert brief-handoff`,
`deepr.experts.cross_project_reuse`, and 56th MCP tool `deepr_expert_discover`).
The [scoped handoff](EXPERTS.md) accepts repeatable `--source-sha256` pins for
active, verified retained text. The CLI returns metadata and scoped judgments
without exporting source bodies or granting another project access to memory.
See the
[December 25 local validation report](validation/local-specialist-waves-2026-12-25.md),
the
[cross-project reuse validation report](validation/cross-project-specialist-reuse-2026-12-25.md),
and the
[Qwen4-35B-A3B local specialist validation report](validation/qwen4-local-specialist-validation-2026-12-25.md).

**v2.51.32 highlights.** Pins `uv 0.14.0`, `Agent Plugins 1.1.0`, and full
`MCP 2026-07-28` (`Tasks`, `notifications/progress`, `idempotency_key`
deduplication, `notifications/cancelled`), sets `deepr_query_expert` default
`backend` to `"local"`, and ships packed concept-by-concept OKF ingestion
(`#457`), incremental study checkpoints (`deepr-study-chunk-cache-v2`, `#453`),
per-position brief freshness receipts and delta re-briefing (`#454`), opt-in
sentence-level consult citations (`--cite-sentences`) plus Granite Guardian
groundedness checks (`#456`, `#452`), returning specialist shift review, W3C PROV
provenance maps, S1-S4 reviewed learning loop helpers keeping S5 gated, and
transcript/defeater origin separation (`#417`, `#418`, `#419`, `#315`), bandit
`S` ratchet paydown (`41 -> 10`), and `#412` disposable `ExpertStore` rollback
checks in `scripts/check_stdio_image.py`. See the [changelog](CHANGELOG.md).

**v2.51.31 highlights.** Adds `$0` read-only ATMS source-retraction blast-radius
audits (`deepr expert retraction-impact` and MCP `deepr_check_retraction_impact`,
bringing the MCP catalog to 54 tools), hybrid BM25 + dense raw-span retrieval
with hard fail-closed `as_of` / `[valid_from, valid_until)` cutoffs before
scoring (`deepr.experts.bitemporal_retrieval`), Clopper-Pearson finite-sample
split-conformal selective abstention (`n >= 30`) and Murphy regime routing into
`deepr expert next`, offline `$0` four-probe counterfactual regression checks
(`deepr eval counterfactual-replay`), and EVPI crux sensitivity routing
(`deepr expert crux-audit`, `docs/schemas/crux-table-v1.json`). See the
[changelog](CHANGELOG.md).

**v2.51.30 highlights.** Adds `deepr expert independence-check` and MCP
`deepr_check_expert_independence` (bringing the MCP catalog to 53 tools) to
audit cross-expert source-origin overlap and version skew at `$0`, exports
session-start current positions with source hashes and replacement flags via
`deepr expert export-positions`, adds Pi-style conversation trees and priority
steering queues, adds tie-invariant PAVA and proper scoring rules to
calibration plus opt-in Okapi BM25 `--allow-corpus-tools` lookup, updates
Gemini (`gemini-helium`) and all 13 live-verified OpenRouter routes (`openai/gpt-6-luna`
default at `$0` public verification), and hardens export headers, HTML `<title>`
escaping, lockfiles (`docutils 0.23.2`, `parse5 8.1.1`), and CI ratchets
(`S=41`). See the [changelog](CHANGELOG.md).

**v2.51.29 highlights.** Local study and brief calls turn model thinking
off, so a local brief is produced instead of spending its budget on hidden
reasoning; a local brief keeps room for its answer, and a failure at the
limit records why. `deepr expert search-conversations` and MCP
`deepr_search_expert_conversations` return saved chat turns ($0,
read-only). Retained text that reads as instructions to a model is labelled
in consults and at retain time, and the Trace Explorer reads saved traces.
See the [changelog](CHANGELOG.md).

**v2.51.28 highlights.** The install scripts and `deepr upgrade` check the
release wheel against the published SHA-256 before any change. The MCP HTTP
and A2A servers refuse cross-site requests and, on an open loopback
listener, requests whose `Host` names another machine. `expert retain
--replaces` records that a source replaces an earlier one, and the
knowledge view names a replaced source as replaced. The dashboard batch
route refuses instead of queueing jobs nothing runs. See the
[changelog](CHANGELOG.md).

**v2.51.27 highlights.** A history view includes a relationship only if
the expert had recorded it by the cutoff. A new expert name that maps to
another expert's folder is refused. A second source counts only for the
same wording. The MCP absorb tool refuses metered work outright. The
dashboard confirms before lowering a limit, reports a missing record as
missing and shows an expert's recorded claim history. Loading demo data
no longer writes to the cost ledger. See the [changelog](CHANGELOG.md).

**v2.51.26 highlights.** See [the expert guide](EXPERTS.md) for profile
continuity. The experimental team helper checks source details against
retained records, counts earlier work on resume and restricts retries to
unfinished lanes in the same corpus. Playbooks remain non-executable.
The store checks ownership, lifecycle and any recorded content hashes.
Legacy reviews without hashes cannot establish byte integrity.
The Python store permits a filed-name change only on an idle profile
without separate records. A display name never changes the storage key.

When the host passes the original lane inputs, the helper checks each
assignment digest, role, question, scope, cutoff and permitted source list
on synthesis and retry. Check `metrics.assignments_checked`. Legacy calls
without assignments still recheck citations but cannot prove source scope.
These are in-memory controls. They cannot authenticate a worker, establish
what it read elsewhere or filter all private content from free text.

`history-diff` reads one set of events for both cutoffs. Relationship totals
cover all matched identities. Details are bounded to 200 per direction.
A belief filter excludes unrelated beliefs and omits the separate position
ledger. The linked wiki shows dated ledger entries when available. A
revision records a change of view. It cannot establish its correctness.

**v2.51.25 highlights.** The non-root Linux amd64 stdio image keeps its
home and canonical cost state on the data mount. The [container guide](INSTALL.md#docker-installation-optional)
describes a local build and rollback. Registry publishing is off by default.

**v2.51.24 highlights.** A base install reaches expert lookup without DOCX
dependencies. Missing names return exit code 2 and recovery steps on stderr.
New dashboard sessions use blue. Existing accent choices are preserved.
A stale brief can deliver a recorded replacement and its literal passage
within the same four-source limit. Inspect the [local comparison](validation/evidence-comparison-2026-12-17.md)
before relying on this behavior. There is no new index, automatic revision,
research team default or authority to spend. The [Gemini reader](design/model-currency-2026-12-17.md)
supports final model steps and their citations offline.

**v2.51.23 highlights.** Adds `$0` portable evidence brief export in Markdown
and optional JSON Canvas 1.0 (`deepr expert export-brief`,
`src/deepr/experts/portable_brief.py`, `portable_brief_canvas.py`,
`export_validation.py`, #399) with dry-run preview, overwrite refusal,
permitted export-scope filtering, and explicit separation of JSON Canvas 1.0
conformance from tested consumer support. Adds `$0` deterministic freshness
guards for synthesized expert briefs (`src/deepr/experts/brief_freshness.py`,
`deepr expert brief-freshness`, stale fallback in `briefed_perspective.py`,
`stale_brief_evidence` lint warning, 3-arm offline and live `$0` study, #398).
Adds evidence-isolated research lane packets and durable handle synthesis built
on `#386` takes and `#367` MCP Tasks (`src/deepr/experts/research_team.py`,
`src/deepr/evals/research_team_eval.py`, offline and live `$0` study keeping
`focused` as default, #394). Publishes live `$0` Collection 011 (`P-H6`,
`packaging 26.3`), where both blind reviewers strictly preferred preparation ON
under the frozen decision rule on both randomized pairs with zero false
classifier-omission claims (model-reviewed only; default consultation remains
stored-context-only), and clarifies the whole-lockfile SHA-256 label in
`preparation_context.py`.

**v2.51.22 highlights.** Adds strict S2 historical diff (`diff_historical_evidence`,
`deepr-historical-diff-v1`, `deepr expert history-diff`, Web v2
`GET /api/experts/<name>/history-diff`) and pre-cutoff provenance-capped trust
ceilings (`trust_class`, `independent_source_count`, `trust_ceiling`,
`effective_confidence`, excluding `attribution:` metadata refs from independent
source counts). Adds Pi-style durable conversation branching
(`deepr.experts.conversation.branching`, inheriting consumed parent capacity so
branching never widens `ConversationBounds`), exposes 4 new `$0`
`ToolCategory.SENSITIVE` MCP tools (47 tools total: `deepr_expert_history_diff`,
`deepr_list_expert_playbooks`, `deepr_propose_expert_playbook`,
`deepr_fork_expert_conversation`), and adds the read-only `$0` Knowledge Audit
dashboard tab (`ExpertProfile` -> `Knowledge Audit`) surfacing structural lint,
S3 playbooks, and S2 point-in-time replay and diff. Publishes live `$0`
Collection 010 (`P-H5`, `click 8.4.2`, stale pin, `P-H5` retired as exposed)
and dependability acceptance diagnostics (`Kestrel Protocol` contrary evidence,
weak control, misleading premise, and sound premise control), and adds inline
Deepr-derived labels in `preparation_context.py` for `listing_at_observation`,
`python_classifiers`, and non-Python `omitted_source_keys.info.classifiers`.

**v2.51.21 highlights.** Wires 9-section structured episode compaction into
evicted long-conversation turns, exposes 6 new `$0` MCP tools (43 tools total:
`deepr_lint_expert`, `deepr_expert_history_pack`,
`deepr_compact_expert_conversation`, `deepr_propose_expert_take`,
`deepr_list_expert_takes`, `deepr_decline_expert_take`) and read-only Web v2
routes (`GET /api/experts/<name>/lint`, `GET /api/experts/<name>/history-pack`,
`GET /api/experts/<name>/playbooks`), and adds the S3 review-gated
non-executable procedural playbook store (`deepr.experts.playbooks`,
`deepr expert playbooks list|propose|approve|deprecate`, linter checks, and
derived wiki pages). Routes `ollama_chat_client()` through native Ollama
`/api/chat` with `options.num_ctx=16384` and `think=False` default, passes
bounded real source passages into `ReportAbsorber._check_grounding()`, preserves
#315 Distillr verification limits on `AbsorbedFinding.verification` and
`.lineage`, documents live `$0` multi-speaker attribution (`Alder`/`Bramble`/`Cedar`)
and Collection 009 (`P-H4`, `attrs 26.1.0`, zero regressions, `P-H4` retired as
exposed), and adds `pypi-field-semantics-v3` to prevent internal projection keys
from being attributed to raw PyPI API schemas.

**v2.51.20 highlights.** Registers and promotes `openai/gpt-6.3-astra` (1M
context, 272K long-context tier), corrects Azure Foundry `gpt-4o`
(`2024-05-13`) retirement to `2027-01-14`, updates benchmark and discovery
scripts off retiring OpenAI-direct IDs while recording `judge_model` (#388),
and adds the strict S2 point-in-time historical evidence boundary
(`deepr.experts.historical_evidence.pack_historical_evidence`,
`deepr expert history-pack --as-of`, MCP `deepr_expert_history_pack`, and HTTP
`GET /api/experts/<name>/history-pack`, #387). Adds durable protocol-neutral
expert-conversation takes and 9-section structured episode compaction wired into
long-conversation turn eviction and `$0` MCP tools
(`deepr_compact_expert_conversation`, `deepr_propose_expert_take`,
`deepr_list_expert_takes`, `deepr_decline_expert_take`, #386), adds the `$0`
read-only diff-oriented knowledge linter (`deepr expert lint`, MCP
`deepr_lint_expert`, and HTTP `GET /api/experts/<name>/lint`), repairs live-validated belief attribution delivery and `source_count` in
consultation (#315), and hardens provider pricing/payloads, security `NaN`
guards, quarantined read-only key inventory, SQLite queue/FTS5/FindingsStore
locking, MCP Tasks lifecycle and revocation, CLI/web priority alignment, and
expert temporal/corpus seams.

**Opus 4.5 retirement:** `claude-opus-4-5` retires on 2027-01-22, including
the dated snapshot `claude-opus-4-5-20251101`. The successor is
`claude-opus-5-5`. Explicit requests stay on the requested id. From that
date the API returns `model_shut_down`. Haiku 4.5 has no recorded sunset.
The v2.51.7 note below records what that release shipped for Sonnet 4.5.

**v2.51.19 highlights.** Registers `gpt-6.2-sol` (default OpenAI and Azure
Foundry new-request target), `gpt-6.2-astra`, `gemini-4-neon`, and
`gemini-4-hydrogen`, and marks `gemini-4-argon` deprecated effective 2026-12-15
with successor `gemini-4-carbon` (#377). Ships the pinned `2026-07-28` MCP Tasks
extension (`io.modelcontextprotocol/tasks`) with SQLite WAL durability, server-derived
identity and scope checks, TTL expiry, cancellation safety, and offline conformance
without widening metered dispatch or canonical write authority (#367). Fixes S2
historical evidence packing so `temporal_edges(..., observed_until=...)` and
`PositionLedger.as_of(...)` match byte-for-byte across later restatements, preserves
structured speaker/timestamp/locator attribution and `checker_trace` diagnostics
(#315), updates `deepr providers list` with untruncated IDs and `--json` (#376),
and applies two rounds of MCP/web/core security hardening and CLI/dashboard polish.

**Retained source kinds in v2.51.18.** `expert retain --kind transcript`
records a caller-supplied label on the first retention of a file. The corpus
receipt exposes the recorded value. Source kind, trust class, and a passage's
support for a particular statement remain distinct. [Walkthrough](QUICK_START.md#retain-a-passage-for-attribution).

**Replacing a retained source.** `expert retain FILE --replaces SHA` retains
the file and marks the named earlier source as replaced by it. The earlier
text stays in the corpus and is no longer read as current by the brief
freshness check, the perspective guard, or the linter. A consult withholds
passages from the earlier source, warns that findings read from it may be
out of date, and supplies the current source.

**Distillr handoffs in v2.51.17.** The in-memory parser distinguishes search
previews, supplied source material and operation metadata. It preserves declared
source kinds and leaves claim confidence unassessed. The built-in inventory
describes digest-bound reads. External skill execution and canonical writes
retain their existing admission requirements. A stored belief can cite a
local file whose name contains spaces. [Handoff details](design/distillr-source-handoff.md).

**Consultation provenance in v2.51.16.** Stored passage headings include the
source kind when the corpus records one. The fetch-date summary covers the
distinct retained sources shown in the bounded reader packet. A fetch date
records when Deepr observed a copy. Historical applicability and the support
for a particular statement still need evidence.

**MCP Tasks (`io.modelcontextprotocol/tasks`, #367).** Modern hosts that
declare `io.modelcontextprotocol/tasks` in per-request capabilities discover
the extension in `server/discover` and can exercise durable `tasks/get`,
`tasks/update`, `tasks/cancel`, `subscriptions/listen` `taskIds`, and
Streamable HTTP `Mcp-Name` routing headers backed by SQLite
(`mcp_tasks.db`). Legacy clients and modern clients that omit the extension
keep the standard synchronous result shape and receive `-32021` on `tasks/*`.
Every task binds to server-derived `MCPRequestIdentity`, reauthorizes scopes on
each operation, enforces TTL expiry, persists pending input requests and
declines across process restarts, and preserves winning terminal transitions in
cancel-vs-completion races. Production metered dispatch and canonical expert
writes retain their existing gates.

**MCP Skills in v2.51.15.** Modern hosts discover `io.modelcontextprotocol/skills`
and read one packaged skill. `skills/list` enumerates it and `skills/get`
accepts `skill://deepr-research/SKILL.md`. Each manifest entry has a digest
and byte size for the Markdown returned by `resources/read`. The publication
contains static instructions and the capability reference. Tool execution,
operator confirmation and spending retain their existing admission paths.

**v2.51.14 MCP confirmation:** operators can preauthorize gated local stdio tools using `DEEPR_MCP_AUTO_APPROVE=1` in a trusted host launch configuration. The default refuses gated calls and refers the caller to the operator.

**v2.51.13 source-bundle coverage:** a consult finding that cites more
than one retained source delivers each selected window, or names the
window that did not fit. One read passage still resolves the citation.
Source-bundle coverage is separate from that label and does not claim
the relationship holds (#323). The synthesis prompt limit stays 16,000
characters.

**v2.51.12 worker recovery and orchestrator boundary:** a restarted
polling worker runs reservation reconciliation on every cycle. A
processing claim with no provider id stays in place during the grace
period, then reaches the unresolved outcome. The worker does not
submit another job or refund that hold (#325). CI does not cancel an
older run when a newer commit is pushed (#324). An outside orchestrator
is optional. A fleet-seat consultation grants no spend, mutation, or
workflow authority, and a listed seat consumer is not certified (#321).

**v2.51.2 delivery priority:** under a tight synthesis prompt, room for the
expert's positions is reserved before uncited reference passages; concurrent
first use of the reservation store no longer refuses spuriously.

**v2.51.3 stored context beside preparation:** with opt-in preparation, the
local synthesis prompt is 20,000 characters and the expert's stored context
keeps at least 4,000 of them; a prepared view that would breach that floor is
refused before any answer call (#299). Brief excerpts are keyed by a corpus
sha prefix that resolves without the prompt.

**v2.51.9 release assets on an immutable release:** the tag workflow creates
the GitHub Release in one step with the wheel, sdist, plugin archive, and
SHA256SUMS attached, and uses that version's changelog section as the notes.
A published release cannot take new assets, so a new patch tag is required
instead of uploading. v2.51.8 shipped without assets; the README installer
works again when this release is published.

**v2.51.11 lifecycle and Anthropic preview:** `gemini-2.5-pro` and
`gemini-2.5-flash` shut down on 2026-12-01. Deepr records that date and
does not silently substitute either id. `gemini-2.5-flash-lite` stays
prior-users-only with no shutdown date (#337). `deepr research --provider
anthropic --preview` reports that Anthropic is registered, not admitted.
A run without `--preview` refuses before a provider call (#329). No
Anthropic research route is admitted.

**v2.51.10 model currency:** new-request defaults and reference deploy
allowlists are `gpt-6.1-sol`, `gpt-6.1-terra`, `gpt-6-luna`, and
`gpt-6-astra`. Saved benchmark routing preferences cannot install a model
that automatic routing already refuses. Historical price rows remain.
The v2.51.7 note below records what that release shipped.

**v2.51.8 release assets and init reports path:** a version tag publishes the
wheel, sdist, plugin archive, and SHA256SUMS. The installers still stop
before any install when the latest release has no supported wheel (#326).
`deepr init --yes` stores the default reports path as an absolute
`data/reports` directory and leaves an existing path unchanged (#327).

**v2.51.7 model sunset:** `claude-sonnet-4-5` retires on 2026-11-30, including
the dated snapshot `claude-sonnet-4-5-20250929`. The API returns
`model_shut_down`. Explicit requests stay on the requested id. Opus 4.5 and
Haiku 4.5 have no recorded sunset. That release's reference deploy
allowlists were `gpt-5.6-sol` and `gpt-5.6-terra`.

**v2.51.6 locked decoder dependency:** transitive `pyasn1` is 0.6.5. Version
0.6.4 is affected by CVE-2026-119194, CVE-2026-119195, CVE-2026-119196, and
CVE-2026-119197 (high-severity denial of service while decoding BER, CER, or
DER). `rsa` 4.7.2 and `pyasn1-modules` 0.4.2 are unchanged. The dashboard
lock uses `follow-redirects` 1.16.2 (CVE-2026-116689). This does not
change spend, provider, or consultation behavior.

**v2.51.5 declared runtime imports:** opt-in preparation imports `packaging`,
now a declared dependency; before v2.51.5, `--prepare` failed with
`ModuleNotFoundError` on a clean public install (#309).

**v2.51.4 preparation completion and view repairs:** opt-in preparation
judges planned assumptions by id, so its interpretation fits the 1,024-token
allowance (#304); the prepared view carries the release's Python classifiers
and marks `advisory_coverage` as a Deepr label, and every synthesis prompt
states the answer date (#306). A blind model-reviewed matched comparison found
preparation a regression before these repairs; preparation remains opt-in and
unqualified.

**v2.51.1 lifecycle and evidence representation repairs:** automatic
routing and registry selectors no longer select shut-down or retiring models,
and executable defaults use current registered models (GPT-5.6 tiers, Gemini
3.8 Flash); newer provider releases stay preview-only. Consult evidence names
retained-copy fetch times and publishers, brief synthesis sees source-verified
excerpts, and opt-in preparation delivers PyPI metadata with provenance,
fixed meanings and a NOT CHECKED list. A small model-reviewed local diagnostic
established no improvement claim; see the
[2026-10-27 record](validation/advice-representation-2026-10-27.md).

**v2.51.0 baseline and opt-in preparation:** the 48-cell model-reviewed pilot
completed without establishing practical memory benefit. Explicit CLI/MCP Python
preparation uses bounded PyPI release/index metadata and private operation state.
One live trial failed safely; its schema-communication repair completed a separate
trial with known usage and unchanged canonical bytes. Independent whole-answer
reviews retain material advice defects. Default preparation stays off; neither
operational success nor matching evidence hashes qualifies advice. See the
[baseline](validation/expert-baseline-2026-10-25.md),
[preparation record](validation/prepared-consultation-2026-10-25.md) and
[brief replay](validation/brief-clarification-2026-10-25.md).

**v2.50.46 installer trust repair:** that release pinned uv 0.13.5 and managed
CPython 3.15.1. Current acquisition uses uv 0.14.0 and CPython 3.15.3. The
dev-only pip floor is 26.2.2. Old or unknown
uv is refused before managed acquisition; uninstall and manager ownership stay
intact. All container stages use the refreshed base and cold builds. Existing
pip/pipx environments and deployed images require owner repair; application
certifi alone does not update these independent bundles. See
[the repair record](validation/toolchain-trust-repair-2026-10-22.md).

**v2.50.45 rehearsal identity repair:** new runs retain a complete Deepr Python
source inventory, runtime/dependency versions and checkout lock identity when
present. Resume checks identity before runtime probes and warm-up. Workers check
the frozen identity before generation; invalid receipts cannot admit checkpoints.
Identity failures survive source restoration and block resume. Older runs remain
readable with their original pins and cannot resume under this contract. Existing
summary, assignment and binding artifacts retain mixed terminal outcomes; strict
workbook v1 still refuses absent answers. No S0 or advice-quality claim follows.

**v2.50.43 dashboard guidance repair:** Research Studio keeps its preview,
drafts and estimates without recommending an API key as a way to submit.
Keys and funded local accounting do not admit dashboard paid dispatch; the
existing unavailable state and local CLI guidance remain in effect (#278).

**v2.50.43 routing repair:** opt-in embedding routing pins one digest,
resolved profile and vector dimension across query/document calls and later
rankings. Identity changes use disclosed lexical fallback. Correction-survival
attempts retain configured/effective routes, canonical local attempt references,
unknown usage and separate routing, answer and total-attempt times. These are
identity/accounting checks; answer review and default promotion remain open.

**v2.50.43 absorption repair:** every report-absorption merge requires an
explicit SAME model verdict, including near-identical wording. Disabled,
unavailable or malformed verification preserves separate claims. The commit
checks the actual target id/text under the existing store lock. Existing cost
ceilings still bound verification; model accuracy and historical data repair
are not established. See [the contract](design/absorption-dedup-admission.md).

**v2.50.44 evidence closeout:** committed repairs admit complete
brief findings under a declared prompt-character ceiling, retain content hashes
and omission reasons, report narrow literal consult word-cap failures with the
full draft and accounting, and avoid an invented missing-likelihood warning for
ordinary advice. The shipped dependency packer remains. No extra query-group
ordering/reservation, soft drafting target or added advice-strength instruction
is adopted from the rejected V6-V8 candidate. The four-call placement pilot was
also rejected for unresolved whole-answer tradeoffs. The
[original measurement](validation/evidence-review-2026-10-20.md) and
[follow-up](validation/evidence-followup-2026-10-21.md) complete the bounded
measurement and evaluated/rejected comparison; they establish no memory win,
general answer quality or S0 acceptance. The task retains 208 native attempts
at `$0` direct provider API cost, with review-service cost unknown. Word
adherence and brief judgment metadata remain active findings. Exact-main CI
and public-install evidence belong to the matching release and issue acceptance
records.

**v2.50.43 rehearsal reporting repair:** JSON and final CLI output disclose
failed workers and calls with unobserved token usage. Phase resources retain
known token subtotals and returned-call counts. Totals explicitly cover workers;
warm-up stays in the run metadata and native ledger. Operational completion
means all terminal outcomes were recorded, including failures. It does not
qualify answers or accept S0. See [the contract](design/local-four-arm-rehearsal.md).

**v2.50.42 additions:** `consult.embedding_model` optionally fuses lexical
finding routing with local embedding similarity at `$0` (off by default,
disclosed, lexical fallback). `deepr eval correction-survival --local-model`
answers through the production consult prompt, digest-pinned.

**v2.50.41 corrections:** Brief synthesis selects whole findings one lens at a
time and records presented, omitted and shortened findings with the prompt
hash. Consult packs each position with the findings it cites, names missing or
unresolved support per position, keeps the omission notice inside its bound
and stores a per-position delivery manifest. `deepr eval correction-survival`
is new and `$0`.

**v2.50.40 corrections:** Belief mutations from any CLI, MCP or web writer run
in one cross-process transaction that reloads current state and refuses to
overwrite an unseen snapshot. Interactive local consult, absorb and sync report
phase, elapsed time and trace id on stderr. Local KV fit uses attention
metadata and never exceeds the previous estimate. Consult length adherence is
improved, not resolved.

**v2.50.39 interface repairs:** CLI roles/status, startup signature, narrow
terminal output and optional workflow companion retain existing execution and
evidence authority. Production dashboard initialization and fonts comply with
unchanged CSP; real-backend light/dark captures join the CI gate. Exact-main CI
and public installer acceptance are separate publication requirements.

**v2.50.38 maintenance:** Maintained ordinary CPython 3.11 through 3.15 is
supported; development, managed uv installation and single-version CI use 3.15.
The 3.11 export boundary uses the native mount-point tag without following
junctions. Native Windows/macOS wheel checks and all three container builds
join the existing full-suite gates. Dashboard CI pins Node 26.14.0 LTS. No provider
eligibility, research, spend or expert-quality gate changes.

**v2.50.37 maintenance:** Explicit local embedding profiles distinguish query
and document inputs, bind vector index identity and require matching dimensions.
Gemma truncation normalizes vectors; raw defaults and unknown-model behavior
remain unchanged. Embedding attempts require current owned-local proof and
canonical `$0` accounting. The retained subset comparison qualifies no advice.

**v2.50.36 maintenance:** Native local completions now record durable intent,
dispatch and terminal events at `$0`, including refusals, failures and
cancellation. Rehearsal workers use the same recorder, count distinct attempts
and mirror events idempotently; old trial records remain readable. Inspection
preflight stays read-only. These receipts do not qualify advice or advance S0.

**v2.50.34 maintenance:** Setup refuses unavailable interaction before writing
config, storage inspection resolves paths, and generated review/currentness
pages describe produced artifacts and the provenance of recorded notes.

**v2.50.33 maintenance:** Advertised model choices exclude recorded shutdowns;
explicit historical IDs keep lifecycle notices and wire identity. Gemini 2.5
prior-user access is separate from deprecation and still cannot dispatch
without account verification. Model help uses retained defaults and reviewed
candidates. Local setup checks estimated fit; it does not download a model.

**v2.50.32 maintenance:** Research previews explain why web search is disabled. Capacity quota inspection creates no files; partial final records refuse inspection. Doctor and expert list expose JSON, and doctor separates capacity proof from generation. Consultation pre-result refusals expose structured errors. These repairs add no execution or learning authority.

**v2.50.31 maintenance:** Knowledge pages show excerpts, recorded match counts and position support labels. New brief statements record studied, broader-knowledge or reasoning origins; older prose remains unattributed. Statement links require matching study identity. Consult displays full answers with grounds, support, stored-only currency and pushback. Failed first-build studies remain inspectable and share a formation-first next step; one-expert local consult prefers the completed formation model while the recorded artifacts still match, after an explicit override. These are structural disclosure repairs, not advice qualification or a completed S0 baseline.

**v2.50.29 maintenance:** Consult coverage is grounded only when every selected position's citations match the loaded study and each cited finding has an anchored retained passage. Older briefs without a study fingerprint stay unbound. Local synthesis uses the native Ollama runtime at `num_ctx` 16384 with `think: false` and does not use the OpenAI-compatible endpoint. Plan-quota synthesis is unchanged. Recorded live items, unknowns, and dissent are delivered or named in the omission line. `dissent_preserved` is that structural delivery check. Semantic preservation stays unassessed. No spend authority changes. S0 remains open.

**v2.50.28 maintenance:** `deepr expert currency` is a read-only report of unknown, explicitly in-force, and closed belief ends, plus corpus fetch times and the position ledger's record clock. It does not certify currentness. `close-claim` and `affirm-claim` are explicit operator CLI writes and require `--yes`. MCP, schedules, and consult cannot close or affirm a claim. `archive-stale` still does not invent a world end. Consult remains stored-only. Selectable Gemini models are gemini-4-argon, gemini-3.8-flash, and gemini-3.5-flash-lite. Deep Research Max stays gated. No spend authority changes.

**v2.50.27 maintenance:** deep-research defaults follow the live OpenAI substitutes. Retired ids still validate and keep their historical wire names. Built-in web search stays off above the reserved 128k input ceiling. Cost gates and metered dispatch limits are unchanged.

**v2.50.26 maintenance:** core installations use canonical PyYAML on ordinary
Python 3.12, 3.13 and 3.14, matching the existing safe configuration and
frontmatter imports. Core-install checks include offline MCP conformance and
YAML loading without development or full extras. Free-threaded Python remains
experimental; cost and dispatch authority remain unchanged.

**v2.50.25 maintenance:** local readiness and persistent-cloud refusals are
reported before formation starts. Durable matching study chunks survive retry;
operation progress exposes the remaining bounds. Installed configuration uses
one bound selection, and release installers preserve their owning manager and
supported interpreter. Research failures return actionable nonzero results.
These repairs do not widen spend, mutation or remote-control authority, and do
not qualify model-answer accuracy or detached execution.

**v2.50.24 maintenance:** security hardening across A2A connections, MCP scoped
keys, transport concurrency, dashboard auth, and scraping logs.

**v2.50.23 maintenance:** current provider SDKs use guarded transports. Eight
reviewed public model candidates remain preview-only, with defaults pinned.
Pricing resolves exact identities, finite aliases and numeric snapshots;
unknown variants are refused. Attended OpenRouter sends `provider.max_price`
and settles full reported charges, freezing paid work after an overrun.
Preparation and explainable revision are documented acceptance gates; this
release does not claim improved expert judgment.

**v2.50.19 local foundation:** local creation now starts bounded source
research, study, briefing, a graph, and linked Markdown by default. `--profile-only`
keeps empty setup explicit. Dashboard progress and `expert build` expose failed
work and retries; `expert knowledge` regenerates derived views. Original-text
lookup and exact context receipts improve inspectability. The release wheel
includes these repairs. Practical guidance qualification remains experimental;
automatic current-source preparation is planned and is not enabled.

**v2.50.20 keeps unattended metered dispatch frozen and spend gates fail-closed.** MCP
research and expert validation never construct a paid client. OpenRouter catalog
entries stay excluded from automatic routing. Explicit attended OpenRouter
research can run one pinned completion. Unknown models no longer inherit o4-mini prices.
Host-header CORS, empty bind hosts, and IPv4-mapped SSRF fail closed.
Source-world preflight remains write-free. Explicit `--world --copy-root` checks
a prepared copy against its selected world, including exact inventory and
independent source files. It neither creates inputs nor proves process confinement.
Briefing supports historical cutoffs.
The next product gate is v2.51 value evidence, not paid dispatch or a
generic agent runtime. See [what's next and why](../ROADMAP.md#active-release-plan).

**Experimental opt-in Python preparation:** default consultation remains
`stored_context_only`. CLI `expert consult -e NAME --prepare-python PATH` and
MCP `deepr_consult_experts(preparation=...)` admit the strict
`deepr-python-preparation-request-v1` object with enabled true, request identity,
declared interpreter/platform and one to three package/version coordinates.
One explicit formed expert, local synthesis and zero budget are required.
Release-specific PyPI JSON and project-index metadata are the only source
classes; coordinates alone leave the machine. Model assumption/interpretation
calls and acquisition have cumulative bounded allowances, retained evidence
and explicit omissions. This is not installed-environment discovery, complete
advisory coverage or proof of API compatibility. HTTP requires an authenticated
scoped key even on loopback, with canonical expert allowlist admission; stdio
uses process-scoped OS authority. Private packets, sources, captured context
and final-message/answer receipts are owner-bound; shared traces contain hashes
and fixed operational fields. Failed, cancelled, partial, unchecked and duplicate
work remain distinguishable, without automatic stored-only fallback or canonical
profile/belief/corpus/history writes. Fixture-backed integration is implemented;
paired answer review, bounded authorized live-source smoke and default-on
promotion remain open. See the [contract](design/prepared-consultation.md) and
[S1 exit gate](plans/living-expertise.md#s1-prepare-before-consultation-with-bounded-temporary-evidence).

The [October 25 model-reviewed S0 pilot](validation/expert-baseline-2026-10-25.md)
completed 48/48 cells but did not establish practical memory benefit,
human-calibrated acceptance or improved expertise.

**v2.50.15: Claude plan execution is blocked.** Managed-policy
hooks can survive safe mode and execute independently of the model tool list.
No production plan adapter currently passes the complete confinement gate.
Local Ollama remains usable after its existing ownership and cloud-disable
proofs. [Decision and restoration requirements](design/claude-managed-policy-containment.md).

**Current compatibility behavior:** legacy MCP ping is supported;
modern-era removal remains enforced. Malformed JSON-RPC envelopes fail at the
shared boundary. Agent Plugins 1.1.0 package validation rejects null optional
metadata, and installation checks use single-pass placeholders and contained
plugin-relative cwd. These fixes preserve the existing read-only package and
add no tools, provider dispatch, or host-control authority.

**v2.50.13 aligns the dashboard with the local workflow.** Expert creation
uses local defaults, profiles preserve study metadata, and keyboard and mobile
navigation expose supported actions. Longitudinal reports reverify current
artifacts, preserve exact paths and cumulative stale-memory applicability, and
compare world execution order using actual timestamps. Paid dispatch remains
quarantined.

**v2.50.12 preserves cited evidence and measurement periods.** Consult source
excerpts use exact study anchors to retain passages beyond the opening text,
with existing source and character limits. First-world hard-negative cases
remain in false-support measures and stay out of negative-transfer measures.
OpenRouter key checks use current-month counters for monthly headroom while
preserving lifetime usage separately. No semantic or dispatch authority widens.

**v2.50.9 added bounded OpenRouter comparison without paid dispatch.** Seven
exact cross-family model slugs support write-free research previews. A no-key
public route check and a hidden-prompt current-key control check produce
sanitized, non-authorizing evidence without inference. Automatic routing,
expert routing, evaluation, reservation, and provider construction remain
blocked. Exact response identity, parent settlement, complete usage evidence,
and final billing reconciliation remain required before execution can ship.

**v2.50.8 makes the first local expert path complete and testable.** README,
Quick Start, root help, research help, and local profile creation now direct an
operator through profile creation, trusted source retention, local study,
grounded brief creation, and local consultation. The path constructs no paid
provider and retains the cited source passage in the consult context. Gated
metered research, team, agentic, and chat help no longer present blocked
invocations as runnable examples. No execution authority widened in this
release.

**v2.50.7 keeps MCP job state and task execution monotonic.** SQLite persistence
migrates legacy databases in place and preserves plans, active tasks, temporal
findings, and hypothesis history when a caller saves only one part of a job.
Finished jobs cannot be revived by a stale provider observation, accumulated
cost cannot decrease, and progress, cost, confidence, and estimates reject
non-finite JSON values before mutation. Task dispatch validates identities,
coroutines, dependency references, and dependency cycles before work starts;
global cancellation stops running work across concurrent batches. Wildcard
subscriptions are limited to canonical campaign and expert base resources.

**v2.50.6 keeps local report identity and retention deterministic.** Readable
directory lookup verifies the complete stored job ID, trusted metadata fields
cannot be replaced by caller metadata, and report files are replaced atomically.
Listing includes campaign reports without exposing internal metadata sidecars.
Retention operates per report, preserves fresh campaigns, and rejects negative
thresholds. Optional quota observations treat malformed or non-finite values as
unavailable and cannot restore a stale snapshot after a failed forced refresh.

**v2.50.5 bounds acquisition proposals before execution.** Model-proposed
search plans accept only strings, remove case-insensitive duplicates, and run
at most four queries per arm. An empty topic makes no completion call. REST
rate-limit responses use a positive numeric retry delay, and release builds
verify that local frontend dependencies do not enter either distribution.

**v2.48.0 makes expert consultation local or plan-only.** CLI consultation
uses confined local Ollama by default. An explicit plan may execute only after
the existing no-surprise-bills gate proves it safe. CLI, MCP, and A2A requests
for metered consult synthesis are blocked before transaction and paid-client
construction; budget and legacy consent flags cannot enable them.

**v2.49.0 separates cumulative credits from each paid job ceiling.** A person
at the CLI may explicitly add any exact-cent amount to one persistent local
metered-spend wallet. Every later settled API dollar and active hold draws down
that pool across providers, while every paid job still requires a separate
finite confirmed ceiling and durable reservation. There is no overdraft,
automatic refill, or metered fallback. Wallet funding does not transfer or
verify provider funds. Provider-side prepaid credits or a provider-enforced
hard stop with overage disabled are also mandatory for dispatch. An open
postpaid account remains blocked even with wallet credits. MCP,
schedules, loops, and automatic fallback ignore the local wallet.

The Expert Hub has a user-curated flagship tier and a complete standard tier.
The pictured maintainer reference fleet currently selects 25 flagship experts;
a clean install does not seed that roster or guarantee that count. Its readiness
field reports only whether durable presentation structure exists: a portrait,
standpoint, position, studied finding, and retained source. It does not certify
correctness, importance, or expert quality.

**Historical v2.47.0 attended authority is superseded by the v2.49.0 wallet.** A person at the CLI could issue a typed,
expiring grant with a non-configurable $2 total maximum, then run the supported
API-backed absorb path under its own narrower call reservation and consent.
Settled API cost and active holds share one drawdown from grant issuance. Local
and admitted prepaid-plan work records $0 and does not consume it. MCP,
schedules, loops, automatic fallback, and other metered surfaces cannot use the
grant. Existing grant files do not migrate into wallet authority.

**v2.46.0 renames the files inside an expert directory.** They were named
after the commands that wrote them; they are now named for what they are:
`self.json`, `noticed/`, `hold/current.json` and `hold/history.json`,
`became/`, `attend/`, `met/`. `corpus/` is unchanged.

This matters to the portability contract below, so it is stated here rather
than only in the changelog. Nothing is lost and nothing needs converting by
hand: `deepr expert migrate` moves an expert in place, dry run by default, and
every reader resolves the old path when only the old path exists, so an
un-migrated expert stays fully readable. The maintainer's 57-expert reference
fleet was migrated and verified field by field against a pre-migration backup
with zero differences; that count is evidence from one local fleet, not an
installed product invariant. `beliefs/` and `knowledge/` are v1 storage and are
untouched.

**Development later shipped in v2.45.0 added the expert study surface as
experimental**: retained corpus
(`corpus/index.jsonl` plus content-addressed sources), the multi-lens study pass,
coverage reporting, and the notebook render. These are additive; existing belief
stores are untouched and keep working. The study pass proposes findings and never
writes to the belief store, so nothing here can alter an expert's beliefs without
a separate, explicit absorb. Perspective lenses are provisional pending a
matched-spend evaluation (see [expert-evidence-base.md](design/expert-evidence-base.md)).

## Persistent expert agent direction, 2026-10-29

This is the support boundary for a continuing domain specialist, not just
a source retrieval service. Separate the expert's personal presentation and
working perspective, retained corpus and temporal graph, experience and
reviewed methods, scoped conversations and investigations, and host-controlled
capacity and scheduling. These components can contribute to the goal of
persistent digital minds without establishing consciousness, personhood,
general autonomy, or independently verified expertise.

**Team boundary checked 2026-12-17.** Each expert can have a chosen name,
described appearance, voice, linked knowledge view and recorded standpoint.
A profile pass can preserve its name even when the model proposes another.
The [two-specialist trial](validation/returning-specialists-2026-12-17.md)
tested these components on synthetic inputs. A stored council reads existing
perspectives for synthesis. Isolated research lanes verify evidence packets.
Neither operation establishes an ongoing conversation between independent
specialists. [Persistent referrals and reviewed transfer](research/returning-expert-teams.md)
remain development work.

**Historical support.** New claim events preserve the applicable source
references and trust class. CLI, MCP and web history packets separate raw
confidence from the support ceiling and effective value. An earlier event
without enough trust information returns a null effective score. A bounded
legacy window can leave the earlier state unknown. Existing events are
unchanged. Under the default confidence policy, a different claim that
loses or ties cannot add support if either text contains digits or the
source classes differ. A verified same-claim report retains both sources on
the exact checked pair. Other similar wording can still merge. Reference counts group URL aliases by host. Two hosts can
still repeat one source. Check the actual passages before advising.

The [persistent expert design](design/persistent-expert-agent.md) and
[ADR 0008](decisions/0008-persistent-domain-agent-boundary.md) define the
continuing-agent target
connecting identity, temporal/conceptual knowledge, readable wiki, experience,
procedures, and bounded research sessions. No integrated adaptive expert
session, automatic outcome-driven learning, new procedure authority, or general
TKG historical-query guarantee is added by that documentation. Current local
formation/maintenance, stored consult, scoped experimental preparation, history
views, and bounded investigation behavior remain as documented below. Skill
execution and production plan adapters remain blocked.

## Support Levels

**Stable** means the surface is part of the supported contract. Changes should
be additive, backward compatible, or documented with a migration note.

**Experimental** means the surface works and is tested, but command names,
payload details, or operational guidance may still change before 3.0.

**Visible/read-only** means Deepr can inspect or model the capacity source, but
does not yet execute work through it.

**Planned** means the roadmap describes intent only. It is not shipped UX and
must not be described as usable capacity.

## Stable Today

- `doctor --json` and `expert list --json` expose stored inspection results;
  doctor progress goes to stderr and optional details are available with
  `--all`. Local cloud/model proof is distinct from a generation test.
  Consultation pre-result refusals preserve exit codes and expose structured
  error classification and next-step hints. Capacity inspection creates no
  quota directory or lock, and refuses partial final records without writing.
  Research previews explain the effective web-search posture without opening
  new tool or provider execution.

- Write-free bounded research preview through `deepr research --preview` for
  provider/model/tool combinations with a complete finite cost envelope.
  Unattended metered dispatch remains blocked until authenticated provider
  account-control and current credential-identity adapters are installed.
- Attended OpenRouter research: explicit
  `deepr research --provider openrouter` after a stored key, owner ceiling,
  wallet credits, and `deepr budget authorize openrouter`. Omitting `--model`
  defaults to `openai/gpt-6-luna`. All 13 active catalog slugs passed the
  [December 21 public check](validation/openrouter-2026-12-21.json) at `$0`
  (see also the
  [$0 attended smoke posture](validation/openrouter-attended-smoke-2026-12-21.md);
  seven historical slugs remain deprecated).
  Each confirmed request now checks public metadata for the exact slug.
  Failure stops before reservation. Other catalog slugs stay explicit. One
  pinned no-tool completion, cache off, no fallbacks, settlement from
  `usage.cost`. MCP, schedules, automatic routing, and automatic fallback
  stay blocked.
  Execution requires an interactive terminal and confirmation on every invocation;
  JSON, quiet, `-y`, and noninteractive execution are refused even with stored
  authority. `--preview --json` stays keyless and never dispatches.
- Budget ceilings, cost estimates, and the canonical append-only cost ledger.
  The metered transaction substrate uses cross-process maximum-cost
  reservations, conservative ambiguous-outcome settlement, terminal-state
  reconciliation, disabled hidden SDK retries, and provider receipt IDs.
  Strict CLI and web views expose settled spend, active and unresolved holds,
  effective authority, and maximum new-call headroom. Offline provider-billing
  preview and explicit fail-closed apply are stable. Attended status reports a
  single cumulative wallet drawdown rather than misleading day, week, or month
  balances. Provider hard-stop status is reported separately.
- Explicit local and safety-eligible plan selection. Automatic cross-provider
  metered fallback is disabled.
- Local report storage under the configured reports root.
- Local expert creation, expert import/export, profile storage, and bounded
  local or explicit plan consult/query surfaces.
- Unreviewed blueprint drafts, zero-call structural preflight, and
  operator-attested expert blueprints and decision outcomes. Drafts and
  preflight artifacts are non-authoritative. Applied revisions and outcome
  observations are local append-only records with published v1 schemas. Deepr
  does not verify reviewer identity or claim human authorship. These artifacts
  make purpose and later results inspectable but never authorize spend,
  knowledge writes, routing changes, or external actions.
- Brief positions may register prospective predictions with an observable
  falsifier criterion and ISO check date. The position ledger preserves each
  prediction with the exact position version that made it. `deepr expert
  experience NAME` builds a bounded `$0`, read-only derived view over position
  history, consult trace metadata, and corrected outcome observations. It does
  not accept a ledger or outcome from another expert and does not expose trace
  content unless the stored expert roster matches. It does not decide whether
  a prediction fired, infer whether advice was good, link an outcome to a
  prediction by meaning, or apply a learning change.
- `deepr expert review-decision NAME` drills into an explicit outcome or
  decision ID as dated Markdown or JSON. It retains original answers, context,
  prompt receipts and superseded outcome observations, with missing or ambiguous
  links explicit. An optional second trace compares recorded inputs only.
  Inspection creates no files, migrates no profiles, calls no model and makes
  no semantic verdict. See the [decision review design](design/decision-review.md).
- `deepr expert export-positions NAME` and MCP `deepr_export_expert_positions`:
  read-only `$0` capped current-positions view with resolved retained source
  SHA-256 hashes and belief replacement flags for session start.
- `deepr expert independence-check` and MCP `deepr_check_expert_independence`:
  read-only `$0` epistemic source-origin audit reporting canonical URL origin
  deduplication, replacement-chain resolution, echo corroboration, pairwise
  Jaccard overlap, and source version skew across experts (`writes_canonical_state: false`,
  `semantic_verdict: false`).
- `deepr expert retraction-impact NAME --source ... [--json]` and MCP
  `deepr_check_retraction_impact`: read-only `$0` ATMS-style dependency
  blast-radius analysis across belief justification edges, cycle-safe
  well-foundedness checks, trust-ceiling drops, affected `contradicts` edges,
  and brief positions (`writes_canonical_state: false`, `semantic_verdict: false`).
- `deepr.experts.conformal_abstention` and additive `CalibrationReport` /
  `deepr expert next` routing: finite-sample split-conformal selective
  abstention with exact Clopper-Pearson upper bounds (`n >= 30` guard) and
  Murphy (1973) reliability/resolution regime actions at `$0`.
- `deepr.experts.bitemporal_retrieval`: `$0` read-only raw-span hybrid BM25
  and dense RRF retrieval enforcing hard `observed_at <= as_of` and
  `[valid_from, valid_until)` bounds before index scoring (`writes_canonical_state: false`,
  `semantic_verdict: false`).
- `deepr eval counterfactual-replay [--json] [--output PATH]`: offline `$0`
  synthetic probe suite checking cutoff isolation, defeater retraction
  cascades, echo origin collapse, and irrelevant memo stability in isolated
  temp storage with zero production store mutations.
- `deepr expert crux-audit NAME --from-file SPEC.json [--json]` and
  `docs/schemas/crux-table-v1.json`: `$0` read-only EVPI crux sensitivity table
  and Value-of-Information inquiry routing toward `--local --allow-corpus-tools`
  with `authorizes_spend: false`.
- `deepr expert consult ... --local --allow-corpus-tools`: opt-in single-expert
  local lookup loop using Okapi BM25 passage search, SHA-256 verified corpus
  reads, directive warnings, and duplicate-tool-call guards within finite
  round and character caps at `$0`. Lexical search normalizes matching keys
  while preserving accents and original offsets. It does not translate text
  or segment unspaced scripts. A search hit can supply a snippet. Opening
  a passage and explicitly citing delivered evidence are separate actions.
  Citation selection alone cannot establish that a claim is supported.
- `deepr eval expert-value` template generation and review aggregation. The
  evaluator binds a complete four-arm matrix to the exact operator-attested
  blueprint and frozen source-world hashes, reports separate quality, risk,
  transfer, effort, cost, and outcome-link measures, makes no external calls,
  and selects no winner. Trial semantic and protocol assertions are operator
  attestations with unverified identity and no human-authorship claim.
  Operator-attested mode does not open referenced files. Explicit
  `--artifact-root` mode recomputes every declared local SHA-256 digest under a
  root-confined path policy with no network access during report construction.
  References retain significant whitespace. Stale-reuse applicability includes
  predecessor-world invalidations, and declared execution order must advance
  per arm. Nested manifest entries and reviewer-assignment semantics remain
  operator responsibilities. It does not execute the four
  arms; those runs use separately governed capacity and may incur the costs
  recorded by the review.
- **Available in the release:**
  `deepr eval expert-value-sources --from-file INDEX --artifact-root ROOT`
  separately checks a strict preparation index, its nested source manifests,
  source byte sizes and SHA-256 digests, explicit availability cutoffs, and
  stable source-version identity across worlds. It rejects duplicate JSON
  keys and unknown organizer fields; local reads have manifest, source,
  aggregate-byte, and reference ceilings. References use forward slashes and
  cannot traverse links, junctions, or parent paths. No provider is called and
  no file is written by default. An explicit report output must be outside the
  evidence root. Declared historical availability, semantic quality, process
  isolation, and blinding remain unproven; a passing report is not execution
  authority. This command does not change the older workbook verifier or
  automatically migrate unreviewed rehearsal drafts.
- Relocatable data through coordinated roots written by `deepr init --data-dir`.
  `DEEPR_DATA_DIR` covers expert, queue, trace, benchmark, observability, and
  selected MCP state; reports use `DEEPR_REPORTS_PATH`. Synced-folder portability supports
  sequential device use only: one Deepr writer or service at a time, then wait
  for sync before switching devices. Concurrent multi-device mutation is
  planned, not shipped.
- CLI output modes: `--json`, `--quiet`, `--verbose`, and trace flags where
  documented. The shared `OperationResult` JSON envelope is versioned as
  `deepr-cli-operation-result-v1`.
  Research validation, missing credentials, bounded admission, and unconfirmed
  budgets exit nonzero. Human refusals use stderr and JSON refusals emit one
  operation-result envelope without prompting. Ordinary research preserves its
  resolved provider/model from preview through execution.
  An optional Brim companion shows recorded workflow states on TTYs of at least
  80 columns. Root `--no-companion`, `DEEPR_COMPANION=off` and
  `config set cli.companion off` provide opt-outs. JSON, CI, dumb terminals and
  screen readers hide it. Idle has no refresh timer; active motion is bounded
  and respects reduced motion. Consult Pushback and completion retain their
  existing meanings and authority.
- The published schema registry under `docs/schemas/`. Descriptive fields are
  additive inside v1 by default. Entries labeled as closed authority accept
  additions only under their ignored `extensions` object; changing tools,
  credentials, spend, transport, identity, validation, or other authority
  requires a new schema version.

## Experimental But Usable

- Web dashboard and dashboard APIs. Create Expert starts a bounded local research
  build by default, using the same formation service as `expert make --local`.
  An explicit profile-only option saves an empty profile. One dashboard build
  can run at a time; no hidden queue or paid fallback is created. Progress and
  incomplete results remain visible in the profile, with an attended retry.
  The build writes retained sources, study, a brief, graph and linked Markdown;
  research completion remains distinct from practical qualification.
  Profiles open on Perspective, showing the retained briefing, positions,
  reasoning, revision conditions, study findings, and source links. Absent
  records and failed reads remain distinct. Claim support estimates remain
  inspectable with their interpretation, and no overall expertise probability
  is inferred. Opening a profile does not check for current developments.
  Saved chat remains inspectable and local
  consultation is an explicit CLI handoff. Browser chat and paid research
  retain their execution gates even when a wallet is funded.
  Production dashboard appearance uses a blocking self-hosted theme initializer
  and self-hosted fonts under the existing CSP. CI captures twelve routes in light
  and dark against isolated zero-cost synthetic canonical state; this validates
  rendering and initialization, not expert quality or currency. See the
  [theme validation](validation/dashboard-themes-2026-10-18.md).
- Expert councils, task planning contracts, and approval flows. Standalone
  metered expert chat is gated as described under Visible Or Planned Only.
- Expert investigation plans default to hash-bound local caller inputs and
  frozen expert snapshots; external search/page retrieval is not constructed or
  attempted. No URL fetch inputs are accepted in this mode; retain or export
  lawful source excerpts as explicit files. Learning remains off for this mode
  until retained-source learning staging is separately qualified. A deliberately
  online investigation must specify `--allow-web-retrieval` both when planning
  and when executing or resuming, in addition to ordinary execution confirmation.
  This may send the question, frozen expert domain and requested URLs to public
  retrieval. Legacy pre-opt-in plan artifacts remain inspectable but must be
  replanned before execution. A local model endpoint is still separately
  admitted per native backend controls; offline here means no public retrieval,
  not proof of an OS-level no-egress sandbox. Local-inputs-only source packets
  record intentional no-retrieval, not fabricated external source evidence.

- `deepr eval expert-value-rehearsal plan|run|blind|bind-labels|workbook`
  runs the local four-arm operational rehearsal on the owned local Ollama model
  at `$0`. `plan` copies only case questions. `run` refuses before any work
  unless the installed model digest, cloud-disabled status, a recorded warm-up
  throughput floor and a new run root all pass. Each construct, maintain or
  answer phase runs in its own worker process with a newly materialized and
  verified source copy, an allowlisted environment without credentials or
  dotenv loading, and its own data and cost roots. Construction and maintenance
  never receive a question. Answers use identical instructions for every arm,
  read a private copy of a frozen checkpoint hashed before and after, and are
  bound to their question digest. Every cell ends answered, failed or blocked,
  and every attempt is recorded in the worker and canonical ledgers.
  One OS-level lock admits a single writer per run root. `run --resume`
  continues an interrupted run only with the same policy, plan and code,
  after re-verifying recorded cells and checkpoints; unfinished phases are
  kept as abandoned evidence and rerun.
  `operationally_complete` requires every planned cell and no failed integrity
  check. `blind` checks each recorded cell against its plan and location.
  Answered cells require the original question digest, worker ID and answer
  path. Duplicate or conflicting assignments and legacy answers missing the
  digest stop packet creation. Missing and blocked cells stay in the planned
  total. The packet hides arm identity and masks echoed harness markers.
  The private key stays outside the packet directory. `bind-labels` checks one
  label per answer against exact answer bytes. `workbook` assembles the strict
  `deepr eval expert-value` workbook from
  recorded execution and bound labels, and fills the protocol attestation only
  when the operator supplies their identity. Loopback network access remains
  available to workers, so this is not an OS sandbox. No score, reviewer
  identity, winner or value claim is produced.
- `deepr eval consult --structured-local` is an eval-only owned-local graph. It
  freezes selected expert packets, generates independent question-specific
  positions, requires every branch, and performs one local synthesis under
  fixed call, token, context, artifact, elapsed-time, concurrency, transport,
  and `$0` accounting contracts. It is not an MCP tool or a replacement for
  `deepr expert consult`.
- Expert skill inventory, metadata, installation, and scaffolding. Python and
  MCP tool execution is quarantined before module import, process creation, or
  network dispatch; legacy `run-skill` validates and exits blocked.
- MCP stdio server and MCP HTTP serve mode. Dual-era protocol support for the
  MCP `2026-07-28` revision (modern per-request `_meta` negotiation,
  `server/discover`, `subscriptions/listen`, Streamable HTTP header/Origin
  rules) while continuing to serve legacy `initialize`-era clients
  (`2025-06-18`, `2025-03-26`, `2024-11-05`) on both transports.
  The plugin manifest uses the Agent Plugins 1.1.0 schema. The package
  tests validate both manifests against the pinned schemas.
  Local job persistence migrates legacy schemas without replacing parent rows,
  retains nested plans and belief history across partial saves, and marks
  interrupted jobs failed with no active tasks after restart. Terminal job
  state is monotonic against stale provider polling. Dependency dispatch
  rejects unknown references and cycles before execution, and cancellation
  stops tracked running coroutines rather than changing status alone.
- Agent Plugins 1.1.0 package under
  `packages/deepr-agent-plugin`. The package uses an installed `deepr-mcp`
  stdio executable, a spec-conformant Agent Skill, explicit state roots beneath
  `PLUGIN_DATA`, and zero primary and legacy spend ceilings. Its `read_only`
  profile is capability-read-only, not filesystem-immutable: runtime and audit
  databases are expected beneath plugin data, while the installed package must
  remain unchanged. Clean-install and byte-reproducibility checks are blocking,
  including manifest-driven executable search, both MCP protocol eras, paths
  with spaces, and preserved data after package replacement. The ten-tool
  profile inspects existing expert metadata and results; generative consult is
  absent. `deepr mcp seat-profile` is a separate unvalidated consumer contract
  for fleet seats and host-side routers: local consult, handoff, and
  `deepr_route_explain`, with plan and API synthesis refused before provider
  work. It does not certify OpenRig, Herdr, OpenCode, Goose, Pi, Hermes,
  DeepSeek Harness, Claude Code, Codex, Cursor, or Grok Build. A new plugin
  workspace starts with no experts. Follow the
  [Agent Plugins install guide](INSTALL.md#agent-plugins-hosts) for prerequisites
  and explicit workspace provisioning. External host versions need separate
  validation.
- Offline machine-checkable MCP host-interop rollup via
  `deepr mcp conformance` (`deepr-mcp-conformance-v1`): dual-era constants,
  offline consult form checks, remote smoke fail-closed posture, managed
  conversation fail-closed posture, registration-manifest offline shape, and
  the capabilities map. No network, no model, `$0`. Does not score semantic
  answer quality. `deepr doctor` surfaces the same offline rollup under the MCP
  category so host preflight is one command.
- Offline and live no-metered consult validation (`deepr mcp validate-consult`,
  `validate-consult-fleet`) and fail-closed remote smoke / conversation
  validation commands. Remote HTTP tool calls remain blocked until an
  independently enforced cost authority exists.
- MCP durable local expert conversations through
  `deepr_start_expert_conversation`, `deepr_continue_expert_conversation`,
  `deepr_get_expert_conversation`, and `deepr_close_expert_conversation`.
  Opaque application handles, scoped ownership, optimistic concurrency,
  idempotency, frozen expert snapshots, retention, and no metered fallback are
  enforced by the shared conversation core. Managed and remote conversation
  validation currently fail closed before dispatch without cost authority.
- Scoped MCP keys, per-key budgets, per-key rate limits, HTTP concurrency caps,
  HTTP smoke checks, registration manifests, and remote-call audit review.
- Durable spend dispositions for settled cost events without report artifacts
  (`deepr costs dispose`, `dispose-unexplained`, `dispositions`) and
  `deepr costs doctor` matched / disposed / unexplained buckets. The
  append-only cost ledger is never rewritten. Parent-budget transaction
  substrate and offline maximum-charge contract evaluators are present for
  future metered lifecycle re-enable; paid dispatch outside the attended absorb
  path stays blocked.
- `deepr_expert_handoff`, `deepr_expert_loop_status`, and adjacent versioned
  handoff contracts. The MCP loop-status tool, the CLI JSON loop-status command,
  and `/api/experts/{name}/loop-status` share the `deepr-loop-status-v1` rollup
  contract. MCP handoff and loop-status outputs fail closed if the published
  schema version, kind, or required envelope fields drift before dispatch.
- A2A library and validation contracts, not a shipped network service. The
  `A2AServer` class, generated Agent Card, in-memory task manager, consult-task
  adapter, and `deepr a2a validate-host` are tested. Within that prototype,
  `deepr-a2a-task-v1` fails closed if schema version, kind, lifecycle state,
  cost, timestamps, or metadata drift before dispatch. The generated Agent Card
  uses `/.well-known/agent-card.json` with `/.well-known/agent.json` as a
  compatibility alias and advertises `deepr_consult_experts`; completed consult
  tasks attach the full `deepr-consult-v1` payload. The adapter defaults to
  local no-metered synthesis. API synthesis is production-frozen.
  Legacy consent flags and a positive budget remain necessary contract inputs
  but cannot authorize provider dispatch. No `deepr a2a serve` command is
  shipped, task state is not restart-durable, and the custom model is not an
  A2A 1.0 conformance claim.
- Scheduled expert maintenance JSON contracts for sync capacity gates, gap-fill
  waits, reflection waits, health-check action plans, and health-check archive
  confirmations. These are experimental but schema-versioned and additive.
- Durable `ExpertLoopRun` records.
- Fleet self-maintenance: `deepr fleet status` (read-only `$0` roster-health
  rollup, `deepr-fleet-status-v2`, non-creating profile discovery, explicit
  completeness and typed profile, loop-run, and subscription read errors,
  nullable unknown row and aggregate metrics, explicitly labeled observed lower
  bounds, bounded relative-source repair posture, literal single-line stored
  terminal text, and non-zero exit on a failed latest run or unreadable durable
  state),
  `deepr expert sync-all` (one capacity-aware roster pass, `deepr-library-sync-v1`
  roll-up, overlap-locked, finite per-expert budgets, continue-on-error roster
  execution with non-zero final status for full or partial expert failure, fixed
  public failure copy, safe loop-status inspection argv, explicit non-metered
  `--plan <id>` override, and admitted quota-observed plan dispatch when the
  waterfall selects one). Automatic and explicit metered sync-all execution is
  gated; dry-run remains available. The command also preserves
  `would_sync` as a distinct preview state and returns a versioned empty-roster
  completion with a structured local create-expert action. Read-only preflight
  blocks unreadable profile or subscription state before capacity selection,
  and a no-due roster completes without backend lookup. Completed and expected
  early machine outcomes share the additive versioned envelope with explicit
  process status, safe next actions, bounded heartbeat disposition, invariant
  aggregate counts, and a separate `roster_experts` snapshot count. Stored
  expert-name control characters are rendered visibly on one human-output row.
  Dry-run uses the preflight subscription snapshot directly, constructs no
  write-capable maintenance dependency, and reports `dry_run: true` plus
  `state_changes: 0`; its human heading and footer identify it as a preview.
  Experts without subscriptions are not dispatched under `--all`. Fleet
  maintenance also includes
  `deepr fleet install-schedule` (previews or writes root-confined Windows, cron,
  or systemd recipes with atomic per-file replacement; existing files require `--force`; never
  auto-installs). Auto-selection uses cron on macOS with explicit no-catch-up and
  no-jitter limits because native launchd emission is not shipped. The off-box
  heartbeat (`DEEPR_HEARTBEAT_URL`) is configuration-visible and locally
  validated during scheduled dry-run without sending. Real delivery is blocked
  before DNS or HTTP because Deepr cannot prove the external service's marginal
  cost or billing posture. Typed output reports
  `blocked_unmetered_external_service` with failure kind
  `unmetered_external_service`; `attempted` and `delivered` stay false. The URL
  is never logged.
- Pre-sync content-hash change-detection gate, the per-(expert, verb) overlap
  guard + startup jitter, budget degradation tiers + value-of-spend gate, and the
  reservation TTL sweep - deterministic spend/side-effect guards.
- Cross-vendor maker-checker grounding assurance on absorbed beliefs
  (`Belief.grounding_assurance`). `deepr expert absorb` and `deepr expert sync`
  can opt into the checker with `--check-grounding`; `--checker-plan <id>` uses
  a different plan CLI as the checker. On both `deepr expert absorb` and
  `deepr expert sync`, `--second-checker-plan <id>` additionally escalates a weak
  first verdict to a genuinely independent third-vendor checker (built lazily, so
  a clean run never pays for it); two independent refutations leave the claim
  unverified (never assurance-stamped) and flag it, rather than promoting it to
  trusted knowledge. Grounding stays advisory throughout - it never blocks
  storage. The checker is off by default, dry runs
  do not check, and metered API checking is not automatic. Expert handoff
  payloads preserve per-claim `grounding_assurance` and include verified-claim
  counts by assurance level. The verdict is model judgment; vendor diversity and
  spend gates are deterministic routing requirements.
- Deepr OKF 0.2 profile export and absorb paths. Export targets the published
  hard bundle rules through `deepr-okf-profile-v2`: concept frontmatter starts
  on the first line with a non-empty `type`, the root index declares
  `okf_version: "0.2"`, and the reserved log is frontmatter-free and grouped
  newest first. The `$0` validator uses pinned offline fixtures and accepts
  unknown concept types, unknown extension keys, omitted optional fields, and
  broken links as the specification requires. Generated bundles remain
  derived views over canonical expert state. `sources` comes from stored
  evidence references, and `verified` appears only for recorded grounding
  assurance that reflects an actual checker. Absorb treats every non-reserved
  Markdown file as an untrusted concept ingestion source and still passes each
  candidate through verified extraction. OKF computation execution and runtime
  attestation are not shipped.
- Indirect prompt-injection boundaries for fresh retrieval context, report
  absorption, first-party tool findings, local document review previews,
  campaign context summarization, completed-research review, company-intelligence
  reuse, and team-result synthesis. These delimit and sanitize untrusted source
  text before model prompts, while semantic acceptance still depends on the
  existing verification and trust-floor gates.
- Host-facing MCP expert handoff and loop-status payloads sanitize derived
  string fields before downstream host consumption. The structured expert store
  remains canonical.
- MCP `deepr_consult_experts` can synthesize through local Ollama or an
  explicit plan-quota CLI with live metered fallback disabled. Local is the
  default for both CLI and MCP. API consult synthesis retains explicit
  `provider=openai|anthropic` and `model` inputs for compatibility, but returns
  `METERED_API_DISABLED` before a consult transaction, provider client, or
  request exists. A positive budget and legacy consent flags cannot lift this
  quarantine. The
  returned `deepr-consult-v1` artifact includes a `capacity` block describing
  the selected synthesis backend. Each council perspective's `context` also
  discloses its selected beliefs' grounding assurance: an inline
  `cross-vendor verified` or `same-vendor verified` label on the belief line and
  a `beliefs_verified` count. This is additive disclosure within
  `deepr-consult-v1`; it does not reorder selection or drop unverified beliefs.
  Passing one explicit expert gives a focused
  no-metered single-expert consult; `deepr_query_expert` also supports explicit
  `backend=local|plan` as a read-only compiled-context chat turn with
  `readonly_chat_artifact`, `research_triggered=0`, and no live metered fallback.
  `deepr_query_expert backend=api` and every other standalone
  metered `ExpertChatSession` path fail closed before provider dispatch. Local
  and explicit plan read-only query turns are unchanged. API council synthesis
  is a separate compatibility surface whose final synthesis is also blocked.
  Live metered perspective fallback remains gated when a selected expert has no
  stored context.
  Passing several experts gives a bounded one-shot council with preserved
  dissent. Each expert contributes a deterministic stored-state selection, not
  a model-generated turn, and experts do not exchange messages. One synthesis
  call produces the proposal on local or eligible plan capacity. The generated
  contract exposes zero expert generation calls, zero peer turns, and no belief
  or graph write authority. The dormant API contract retains a complete
  transaction ceiling and a 10 percent synthesis sub-ceiling, but production API
  council synthesis is blocked by the authenticated provider-account authority
  gate. This contract does not authorize dispatch. CLI
  `--output` explicitly saves the full artifact; no separate full artifact path
  is written by default.
  Experimental CLI `deepr expert investigate` is a distinct local-only
  surface. It uses local caller input and frozen snapshots by default; explicit
  online opt-in enables independent free-web research. It records one position
  per explicit expert, permits one blinded targeted challenge in `discuss` or
  `deep` mode, optionally revises privately, then checks and synthesizes. Its
  hash-bound plan owns aggregate call, search, page, prompt, output, context,
  elapsed, disk, and `$0` cost ceilings. It supports durable status, inspect,
  pause, resume, and cancel operations with no provider fallback.
  In an explicitly online investigation, optional `--learning stage` builds
  separate source-only verified graph commit envelopes after synthesis. Each compiler retains at most five ordered
  candidates before separate verification. Extraction receives the target
  expert domain, and deterministic code requires a positive material relevance
  verdict from the verifier model before commit compilation. It never writes
  expert state automatically and never treats peer or synthesis text as
  evidence. Completed results remain semantically unreviewed. Plan-quota, API,
  MCP, A2A, and automatic-apply investigation surfaces are not shipped.
  CLI and MCP consults append local
  `deepr-consult-trace-v1` records with selected context metadata, checks run,
  capacity posture, and synthesis failure events. Before cancellable local
  discovery or backend dispatch they open a separate append-only
  `deepr-consult-lifecycle-event-v1` journal under the same trace id. It records
  phase heartbeats, process ownership, finite logical-work, elapsed-time, and
  spend ceilings, observed and remaining spend, one-way capacity resolution,
  and typed cancellation or failure state. The current one-shot wrapper does
  not measure aggregate provider token or context totals and omits those
  optional lifecycle counters. It never stores answers or private reasoning.
  CLI and MCP accept a cumulative ceiling for
  cancellable setup and generation plus lifecycle checkpoints. Durable
  lifecycle and final-trace operations run off the event loop and are awaited
  through cancellation; cancellation never selects another backend. Every
  journal or trace lock wait is capped at five seconds. Active-attempt writes
  also use the smaller remaining allowance. Pre-dispatch elapsed or storage
  contention is retryable; post-dispatch failure and any possibly partial write
  are not. Lock and I/O errors are typed separately and neither discloses the
  local path. Canonically settled cancellation cost is checkpointed into the
  lifecycle before its terminal event. CLI `deepr expert consult-traces` is a
  read-only local review surface that emits sanitized
  `deepr-consult-trace-candidates-v1` gap/eval candidates with embedded
  `deepr-consult-quality-eval-case-v1` semantic review packets. The review
  packets are `$0`, read-only, non-verdict artifacts for human or calibrated
  model judging; they cannot commit beliefs. Successful council output is not
  automatically converted into a gap or graph candidate and must not be
  absorbed as factual evidence. `deepr mcp validate-consult`
  emits `deepr-mcp-consult-validation-v1` reports for offline fixtures,
  in-process local or plan validation, and HTTP endpoint validation.
  `deepr capacity validate-fleet` emits `deepr-plan-fleet-validation-v1` as the
  preferred plan-fleet operator health check: it runs selected plan CLI
  transport probes, records quota observations, then validates the no-metered
  consult contract only for transports that succeeded. It fails selected
  backends that are skipped, missing, exhausted, timed out, or return failed
  synthesis status.
  `deepr mcp validate-consult-fleet` emits
  `deepr-mcp-consult-fleet-validation-v1` for bounded concurrent no-metered
  validation across selected plan backends. MCP JSON-object tool results
  include `structuredContent` while retaining text JSON compatibility. A2A
  consult tasks reuse the same consult artifact contract
  instead of creating a parallel answer shape. `deepr a2a validate-host` emits
  `deepr-a2a-host-validation-v1` reports for offline fixtures and remote A2A
  endpoint checks.
- `deepr eval deliberation` emits `deepr-deliberation-eval-v1` from eleven
  built-in frozen-fixture checks at `$0`. It checks round-one independence,
  lineage, targeted-question cardinality, dissent and original-position
  preservation, typed stops, provider-call ceilings, proposal-only authority,
  the default evidence-seeking skeptic, inert adversarial text, and the no-write
  and no-fallback boundaries. It makes no semantic verdict and reports semantic
  review as `unreviewed`. This evaluator does not enable a generic deliberation
  runtime. The separate experimental local CLI investigation has its own
  bounded contract; remote multi-expert CLI, MCP, and A2A chat remains gated.
- Optional consult finding routing: `deepr config set consult.embedding_model
  MODEL` fuses lexical overlap with local Ollama embedding similarity when
  offering study findings, for CLI and MCP consult alike, at `$0` with durable
  local receipts. Unset is lexical only; a routing failure falls back to
  lexical and is disclosed in the packet. Similarity is never a relevance
  verdict. The unreleased repair pins the first attested embedding digest,
  resolved profile and dimension across calls using the same router.
- `deepr eval correction-survival` runs the frozen `correction-survival-v1`
  diagnostic at `$0` with a fixed mock answer and no model call, or with
  `--local-model MODEL [--model-digest DIGEST]` one owned local Ollama answer
  per attempt through the production consult prompt, digest-pinned. Eleven cases
  over three dated synthetic source worlds pass through the production study,
  brief, consult retrieval and synthesis-packing path, an oracle evidence
  packet and a fresh source read under one prompt bound. Each obligation gets
  mechanical stage receipts (source, study, briefing, retrieval, delivery);
  answer use stays `unreviewed` until a blinded reviewer label is bound to the
  exact answer hash. `--distractors N` adds on-topic filler so retrieval and
  packing bounds are exercised. A run is never reused without its completion
  marker, matching case-set hash and recipe hash. It is not S0 and makes no
  answer-quality claim. The unreleased routing repair records configured and
  effective routes, local embedding receipt references and unknown usage per
  attempt; reports separate answer-only, routing and total-attempt latency.
  Shared world/study/brief setup and artifact writes are outside that total.
- v2.50.43: `deepr eval correction-survival-report --run-dir DIR
  --recipe-sha256 SHA [--json]` verifies and reports retained diagnostic
  artifacts without generation or writes. The required full recorded recipe
  pin permits historical inspection while the default Python loader still
  requires current code. Completion, current case-set, denominator and
  prompt/answer file checks remain mandatory. Reports retain original code
  and recipe identity and separately compare current recipe bytes. A changed
  case set still needs the original implementation. No labels or quality
  verdicts are created.
- `deepr eval conversation` emits `deepr-conversation-eval-v1` from twelve
  built-in frozen-fixture checks at `$0`. The five conversation contracts and
  evaluator report cover protocol-neutral identity, optimistic concurrency,
  idempotent replay, typed lifecycle state, bounded frozen context, finite
  retention, content-free audit events, owner isolation, local-only capacity,
  and proposal-only advice. The protocol-neutral SQLite store and injected
  executor service are implemented as an internal core with durable leases,
  conservative ambiguous-attempt accounting, restart recovery, bounded exact
  replay, finite content retention, and append-only content-free events. Its
  repeated-one-shot comparison is structural; no MCP multi-turn service or
  semantic superiority claim is enabled.
- `deepr expert self-model` emits a read-only `deepr-expert-self-model-v1`
  record with expert capabilities, limits, goals, calibration, learning
  strategy, continuity, blockers, risks, and a bounded current-focus packet.
  It is a derived view and does not mutate expert state. Consult perspective
  context includes this bounded self-model focus metadata when the expert
  profile is available. Sync learning loop records expose it under
  `run_context.self_model`, and sync capacity wait/block payloads expose the
  same compact block as read-only scheduler context.
- `deepr expert next` emits `deepr-expert-next-v1`, a `$0`, read-only plan of
  at most three actions derived from claims, freshness, gaps, contradictions,
  and durable loop outcomes. Its stage is operational navigation, not a
  semantic maturity score, and it cannot change policy or run the commands it
  recommends.
- `deepr expert memory-card` emits or writes a generated
  `deepr-expert-memory-card-v1` / `EXPERT.md` orientation view over profile,
  manifest, belief events, and self-model state. It includes identity policy,
  current stance, explicitly tagged theories and insights, self-research agenda,
  what would change the expert's mind, agency scope, calibration, goals,
  beliefs, gaps, contradictions, collaboration guidance, and update policy. It
  is `$0`, derived, preview-first, and never canonical memory.
- Local semantic recall over beliefs, concepts, and original ideas emits
  `candidate_only` routing metadata only. Original-idea candidates are labeled
  as `perspective_state`, include the non-factual promotion policy, and do not
  imply external verification, support, contradiction, deduplication, or graph
  writes. Belief recall can use a persisted local vector index when a caller
  supplies an already-gated query embedding; stale claim vectors are ignored,
  and embedding generation is not automatic. Claim-verification decisions can
  carry these hits in a `recall_context` packet for verifier routing only; the
  packet is read-only and does not affect commit readiness. `deepr expert
  semantic-recall NAME QUERY` exposes the same `candidate_only` boundary to
  operators at `$0`, and MCP `deepr_semantic_recall` exposes the same read-only
  surface to host agents with host-facing payload sanitization. Indexed vector
  recall requires a caller-supplied `--query-embedding` and `--embedding-model`
  on CLI, an explicit `--local-embedding-model` for a local Ollama `$0` query
  embedding on CLI, or `query_embedding` and `embedding_model` over MCP.
  `deepr expert refresh-semantic-recall NAME --embedding-model MODEL
  --embeddings-json PATH` refreshes missing or stale belief vectors from
  precomputed embeddings; it never calls an embedding provider and keeps the
  declared upstream estimate separate from Deepr spend. `deepr expert
  refresh-semantic-recall NAME --local-embedding-model MODEL` computes those
  vectors through a local Ollama embedding model at `$0` with no metered
  fallback. `deepr expert sync --compile-claims --recall-embedding-model MODEL`
  embeds ready claim statements through the same local `$0` embedder so
  verifier recall context can use the indexed belief vectors, degrading to
  lexical routing instead of blocking verification when the local embedder
  fails. `deepr eval recall-libraries` emits a read-only
  `deepr-recall-library-inventory-v1` inventory so operators can see which
  accumulated case libraries have enough labels for route-evidence evals, and
  `deepr eval recall-libraries --validation-plan --local-embedding-model MODEL`
  emits `deepr-recall-library-validation-plan-v1` command argv for ready
  libraries without executing retrieval or changing routing.
  `deepr eval recall NAME` can rerun accumulated operator-labeled recall case
  libraries and emits `deepr-recall-eval-report-v2` with hit@k, MRR,
  precision@k, recall@k, MAP@k, NDCG@k, and deterministic paired bootstrap
  intervals. Explicit vector preference needs at least 30 paired cases,
  complete current vectors, required point-estimate wins, and 95 percent
  interval lower bounds above zero. Sync recomputes case metrics, route
  summaries, paired intervals, preference, and the live belief/vector state
  digest before accepting eligible evidence. The source-pack recall path checks
  the digest again at use time and requires an exact evaluated top-k, expert
  domain, and minimum-score match, falling back lexically after any drift. The report
  remains routing evidence only: default sync routing is
  lexical-first unless the operator supplies a vetted report with
  `--recall-preference-report`. All of these remain explicit operator choices,
  and recall stays `candidate_only` routing in every mode.
- `deepr expert monitor` emits a read-only `deepr-metacognitive-monitor-v1`
  artifact with review-required proposals derived from self-model risks, failed
  loop runs, capacity waits, and sanitized consult trace candidates. It does
  not mutate goals, strategy, prompts, tools, skills, gaps, or eval suites.
- `deepr expert promote-monitor` emits `deepr-metacognitive-promotion-v1`
  preview or apply results. It previews by default and requires `--apply` before
  promoting a reviewed gap/eval proposal into the metacognition gap backlog or
  a local eval-case artifact.
- `deepr expert review-consult-quality` emits and can write
  `deepr-consult-quality-review-v1` artifacts. The semantic scores come from a
  human or calibrated-model judge; Deepr validates score shape, known labels,
  acceptance gates, and write boundaries. Accepted reviews can promote only gap
  or eval artifacts, never beliefs.
- `deepr expert judge-consult-quality NAME TRACE_ID --local-judge-model MODEL`
  runs consult-quality review with an explicit local Ollama judge at `$0`.
  `--plan BACKEND` with optional `--plan-model MODEL` runs the same path through
  an explicit plan-quota CLI. The judge prompt uses the local trace answer at
  command time, validates returned scores and labels against the review rubric,
  and stores only the review artifact plus calibrated judge metadata. Plan
  judges consume subscription quota, write `$0` Deepr cost metadata through the
  plan-quota path, and do not silently fall back to metered capacity. The
  premium `--api-provider` implementation is gated under Visible Or Planned
  Only. The command does not write beliefs, expose trace paths, or store the raw
  judge response.
- `deepr expert consult-quality-trends NAME` emits
  `deepr-consult-quality-trend-v1`, a `$0` read-only trend report over reviewed
  consult-quality artifacts. It summarizes score dimensions, review statuses,
  and deterministic consult prompt regression candidates selected from
  reviewer scores and review status only; it does not judge answer meaning,
  write beliefs, or expose local artifact paths.
- `deepr eval hallucination-risks` emits
  `deepr-hallucination-risk-report-v1`, a `$0` read-only advisory report over
  consult traces, reviewed consult-quality artifacts, optional expert handoff
  artifacts, and optional source-pack manifest artifacts. It routes observed
  unsupported-claim, citation/provenance, temporal, overconfidence,
  context-loss, grounding-assurance, handoff-contestation, and high-stakes
  review signals into regression selection or review queues, and records
  remaining coverage gaps. The labels inform only; they do not block answers,
  write beliefs, or claim semantic truth from deterministic rules.
  False-premise compliance, template-order sensitivity, and long-context
  middle-loss are available as consult-quality semantic review labels only
  after a human or calibrated-model judge marks them. Consult traces with
  selected middle context create review-only middle-context candidates, and
  consult-quality review signals can produce read-only prompt-regression
  candidates for prompt-variant selection. Consult traces preserve
  selected-order context-position metadata, but the report does not claim
  middle-context-loss detection from position alone.
- Local Ollama expert maintenance, local evals, local context evals, local
  red-team attack-success-rate metrics including MCP read-path canaries and
  saved trend artifacts, and scored local admission. `deepr eval
  grounding-correctness` is a `$0` local eval that scores whether a SUPPORTED
  grounding verdict is actually correct over a curated golden set of labeled
  entailment triples (`--set baseline|hard|all`), emitting
  `deepr-grounding-correctness-v1`; the report discloses that agreement on a
  bounded set is not proof of world-truth.
- `deepr route explain "<query>"` is a `$0`, no-model routing view: which experts
  a consult would fan out to (a deterministic keyword-overlap selection router,
  never a quality verdict) plus the non-probing next-run capacity outlook, as
  `deepr-route-explanation-v1`.
- `deepr route collapse` is a `$0`, no-model load report over automatic consult
  traces (`deepr-route-collapse-v1`). It measures concentration, recency
  fallback, and current-router replay disagreement. It does not conclude
  quality, importance, or that routing defaults should change. Flagship is a
  presentation label on the report, not a routing prior.
- Explicit plan-quota CLI execution for expert maintenance and bootstrap:
  `deepr expert sync --plan <id>`, `deepr expert sync-all --plan <id>`,
  `deepr expert route-gaps --execute --plan <id>`,
  `deepr expert absorb --plan <id>`, topic learning via
  `deepr expert learn --plan <id>`, the explicit
  `deepr expert learn-web --plan <id>` alias, and
  `deepr capacity probe-plan <id>` run through deterministic auth-mode and
  no-surprise-bills guards. All production adapters are now execution-blocked.
  Claude safe mode preserves managed-policy hooks; empty model tools, a trusted
  quota observation, and disabled paid overage do not prove process confinement.
  The dormant transport retains its Sonnet, empty-tools/MCP, no-persistence,
  sanitized-environment, and live-overage requirements. Codex, OpenCode, Kiro,
  Grok Build, and Antigravity
  are visible/read-only because
  Deepr cannot yet prove their native-tool confinement, stored provider
  provenance, prepaid overage posture, or transcript side-effect confinement.
  GitHub Copilot is visible/read-only
  because it is metered at the margin and lacks deterministic estimation,
  reservation, usage settlement, and canonical cost-ledger support.
- Quota metadata refresh:
  `deepr capacity refresh-quota codex` reads local Codex session `rate_limits`
  metadata, and `deepr capacity refresh-quota claude` reads Claude Code OAuth
  usage metadata when the current user has Claude Code configured.
  `deepr capacity refresh-quota grok` reads the Grok CLI auth file, calls the
  Grok billing metadata endpoint, and records a monthly quota window when
  available. These refreshes record conservative quota-ledger events without
  running a model call or storing credential material.
- Hosted MCP deployment recipes, including the local container, Azure Container
  Apps template, AWS ECS Fargate template, GCP Cloud Run template, and
  Cloudflare Worker edge ingress recipe.
- Research-processing compiler artifacts through source-pack manifests, source
  notes, semantic claim extraction, claim verification, graph commit envelopes,
  and graph commit apply results are experimental but schema-versioned.
  `--compile-claims` writes claim extraction, claim-verification,
  graph-commit envelope, and graph-commit apply sidecars while bypassing the
  legacy absorber for that topic. `--stage-compiled-claims` preserves the
  no-write compiler sidecar path. `--apply-compiled-claims` is accepted as a
  compatibility alias for the default compiled apply behavior.
  Claim-verification envelopes record verifier
  decisions, optional candidate-to-candidate typed edge decisions with
  structured temporal qualifiers, and
  `candidate_only` recall
  context packets; graph commit envelopes plan
  idempotent writes without mutating state. `deepr-graph-commit-envelope-v1`
  is belief-only; `deepr-graph-commit-envelope-v2` adds verifier-gated
  `promote_gap` operations for the metacognition gap backlog;
  `deepr-graph-commit-envelope-v3` adds verifier-gated
  `promote_exploration_agenda` operations for the metacognition exploration
  agenda backlog; `deepr-graph-commit-envelope-v4` adds verifier-gated
  `promote_hypothesis` operations for the metacognition hypothesis backlog;
  `deepr-graph-commit-envelope-v5` adds verifier-gated `promote_concept`
  operations for the metacognition concept backlog;
  `deepr-graph-commit-envelope-v6` adds verifier-gated `promote_stance`
  operations for the metacognition stance backlog; and
  `deepr-graph-commit-envelope-v7` adds verifier-gated
  `promote_original_idea` operations for the metacognition original-idea
  backlog. `deepr-graph-commit-envelope-v8` adds structured temporal
  qualifiers to typed edge operations.
  `deepr expert apply-graph-commit NAME ENVELOPE --yes` is the explicit write
  boundary for verified factual add-belief operations, typed-edge operations,
  typed-edge temporal qualifiers,
  verified gap promotions, verified exploration agenda promotions, and verified
  hypothesis, concept, stance, and original-idea promotions.

## Visible Or Planned Only

- OpenRouter has 13 active exact model slugs (plus 7 retained historical
  deprecated slugs) across OpenAI, Anthropic, Google, xAI, Qwen, DeepSeek,
  and MoonshotAI. Use
  `deepr research --provider openrouter --model openai/gpt-6-luna --preview`
  for a write-free bounded request envelope. These entries are excluded from
  automatic routing, expert routing, and eval targets. Omitting `--preview`
  on an explicit catalog slug can run the attended one-shot path documented
  under Stable Today. `deepr providers openrouter-check` uses bounded public
  metadata and no key to verify one selected endpoint metadata tag, reject
  additional non-tier variants matched by a base tag (excluding `/fast`,
  `/flex`, `/priority`, and `/ultrafast` service tiers), and bound reachable
  text-inference price classes, required parameters, and context limits for
  each route. It proposes response caching off, router metadata on, and
  forbids explicit prompt-cache controls, fallbacks, service tiers, media,
  plugins, presets, server tools, and background execution. Preview
  estimates reserve a full-input cache write as an additional maximum charge.
  `deepr providers openrouter-key-check` accepts a credential through a hidden
  prompt by default. Explicit `--from-env` uses the quarantined process copy
  when available or parses only `OPENROUTER_API_KEY` from the bounded
  checkout-local `.env` without exporting it. It returns a sanitized limit
  observation with zero inference requests. Official nullable limit and reset
  fields remain visible as `null` and produce specific ineligibility reasons
  instead of a malformed-response error or a false `$0.00` limit. It never
  reads the local source without that flag, unquarantines or exports the key,
  or passes it to a child. `deepr keys check --provider openrouter` uses the
  stored or quarantined key and reports limit, remaining, and total-cap
  cadence. `deepr budget set 20` persists `DEEPR_MAX_SPEND_CEILING_USD` when
  the operator raises the ceiling. `deepr budget authorize openrouter` binds
  a control-eligible current-key limit as OpenRouter-only hard-stop evidence
  without a billing import, because a final invoice cannot exist before the
  first Deepr spend. MCP, schedules, and automatic fallback stay blocked.
  Account-level BYOK and plugin controls, endpoint-tag response proof,
  generation-id post-mortem, and final billing-export join remain missing for
  automatic routing. See
  [openrouter-metered-gateway.md](design/openrouter-metered-gateway.md).
- Attended OpenAI report absorption through `deepr expert absorb --api` has a
  complete wallet, job reservation, exact-client, dispatch, and settlement
  transaction, but no production provider account-control verifier ships in
  v2.49. It therefore fails before provider construction even after
  `deepr budget credits add`, typed amount confirmation, and explicit per-call
  consent. Reclassify it as experimental only after authenticated evidence can
  prove prepaid-no-overage or a provider hard stop for the active credential.
  The local wallet is ignored by MCP and refused by scheduled or loop execution.
- `deepr eval local` retains `--judge-cli`, `--judge-command`, and
  `--allow-cli-judge` for compatibility, but every CLI judge request exits
  before process creation. Deepr cannot prove the external CLI's billing source,
  overage posture, or total cost. Use a local Ollama judge.
- `DEEPR_SEARXNG_URL` is configuration-readable and visible in diagnostics, but
  SearXNG search dispatch is blocked because Deepr cannot prove that every
  configured upstream engine has zero marginal cost. Explicit URL retrieval and
  the bounded direct DuckDuckGo path remain available.
- Hosted file upload, file search, and vector-store creation or attachment fail
  before provider work with `research_file_storage_unbounded`. Existing provider
  vector stores can still be listed, inspected, and explicitly deleted. Re-enable
  creation and research attachment only when upload, indexing, retention,
  retrieval, and cleanup costs share the same reservation.
- Metered auto-batch, multi-phase campaign, dream-team, prepared campaign,
  continuation, and autonomous multi-round execution fail before paid work with
  `research_parent_budget_unavailable`. Routing and plan previews remain
  available. Re-enable only after every nested call belongs to one durable
  parent reservation with exact per-call settlement and cancellation handling.
- Automatic cross-provider metered fallback is disabled. A definite or
  ambiguous provider failure closes the current reservation according to its
  durable state and does not spend through another provider. Re-enable only
  when each attempt owns a separate reservation and the user approves the full
  retry envelope.
- Legacy metered `deepr check`, `deepr make docs`, `deepr make strategy`, and
  `deepr agentic research` fail before provider construction. MCP sampling also
  never falls through from host capacity to Deepr-owned provider capacity.
  Re-enable these only after their calls use durable reservation, bounded
  output, canonical settlement, and one parent ceiling where multiple calls are
  possible.
- Standalone metered expert chat is hard-disabled with no runtime or
  environment override. Browser, CLI, MCP API, and
  direct API chat fail before provider work with
  `metered_expert_chat_accounting_unavailable`. Re-enable only after one
  provider-enforceable maximum charge covers serialized input, output,
  reasoning, every tool loop, streaming, research, compaction, follow-up,
  synthesis, cache, embedding, vector, storage, retry, redirect, fallback, and
  metered-skill call under one parent reservation. The acceptance gate also
  requires a Deepr-owned attested client, official endpoint, exact model,
  authenticated account and billing scope, provider hard limit or overage-off
  proof, conservative identity mismatch handling, cancellation settlement,
  canonical-ledger idempotency, concurrency, and ledger-failure regressions.
  Local and explicit plan read-only query is shipped and unaffected.
  **Available in the release:** shared `/tools` and command help describe
  configured inventory, explicitly mark skill execution blocked, and omit
  unbound free-search and price claims. A mode switch does not grant capacity;
  `/model` reports the current model without switching it. These corrections
  do not enable the retained interactive chat design.
- Unsafe metered expert lifecycle surfaces also fail closed:
  nonlocal `expert make` and `--learn`, API curriculum `expert plan`,
  provider-backed `expert refresh` and `--synthesize`, `expert resume`, normal
  metered `expert reflect` and MCP `deepr_reflect`, API `fill-gaps` including
  consensus and deep modes, explicit API sync and sync-all, paid portraits,
  API consult-quality judging, live provider benchmarks, and paid
  `deepr eval calibrate --corpus`. Re-enable each only after it uses the
  shared durable per-call and parent-run budget transaction, including storage
  and tool pricing. Local, scheduled, dry-run, history-only, and explicit
  plan-quota expert paths where available, plus `$0`
  `deepr eval calibrate --from`, remain
  shipped.
- Automatic routing to plan-quota CLIs remains gated until Deepr has trusted
  live remaining-quota signals for the candidate backend. `expert sync-all` and
  scheduled `route-gaps --execute` consume admitted, quota-observed plan
  selections from that gate when an adapter is eligible. There is currently no
  eligible production plan adapter: Claude managed-policy confinement is
  unproven, and Codex, OpenCode, Kiro, Grok, Antigravity, and Copilot retain
  their existing execution blocks. Explicit `--plan`
  selects an adapter but never bypasses auth, tool, side-effect, live-overage,
  marginal-cost, or process-safety gates.
- Multi-account capacity pools are planned after a single-account mechanism is
  complete.
- One experimental host-specific reference now ships:
  `deepr mcp host-profile openclaw` deterministically emits a closed,
  config-only `deepr-mcp-host-profile-v1` artifact for OpenClaw stable
  `v2026.7.1-2`. The profile pins the signed tag object, target commit, package
  version, exact configuration source blobs, local stdio transport, the ten
  policy-filtered read-only tools, explicit contained roots, and zero primary
  and legacy spend ceilings. It remains `reference`, not fixture-validated or
  live-validated. It does not install a host, edit host configuration, inspect
  credentials, open a network route, or prove OpenClaw parser, handshake,
  discovery, tool-call, sandbox, or Agent Plugins behavior.
- Experimental investigation projection contracts now exist as local `$0`
  builders over one run: status, event cursor pages, and artifact metadata
  pages, plus preview-only follow-up and fork lineage. They cannot mutate a
  run, return artifact bodies, include local paths, or imply semantic
  acceptance. MCP observer tools, remote start, and control remain planned.
- Additional host profiles, remote MCP routes, steering, and external computer
  control remain planned. The next local fixtures target DeepSeek Harness
  `dsh-v0.1.1-rc.2`, and Grok Build 1.0.6. OpenClaw Agent Plugins are stable in
  upstream `v2026.8.2`, but Deepr has not fixture-validated that host. The
  packaged server now exposes its exact ten policy-filtered read-only tools to
  ordinary MCP discovery; this is package correctness, not an OpenClaw support
  claim. Manual Grok Bot installation is a valid future host path, but no
  public Bot lifecycle API
  is claimed. NemoClaw `v0.0.113` with its pinned OpenShell 0.0.106 remains a
  reference-only remote profile. Every path requires independently validated
  host capability evidence and cannot widen the shipped local read-only package
  boundary. See
  [external-harness-investigation-bridge.md](design/external-harness-investigation-bridge.md).
- OKF 0.2 export and offline form validation ship under
  `deepr-okf-profile-v2`. Import remains permissive, untrusted, and
  verification-gated. Runtime computation execution and attestation do not
  ship.
- Live hosted-agent registration smoke against a real third-party platform is
  still open.
- A long-running A2A conversation mapping is not shipped. MCP query and consult
  remain intentionally one-shot; callers that need continuation use the
  separate durable local MCP conversation tools. See
  [remote-expert-conversations.md](design/remote-expert-conversations.md).
- A long-running A2A service is planned only after the current in-memory custom
  substrate is migrated or versioned against A2A 1.0, tasks and contexts survive
  restart, authorization is caller-scoped on every request, and a separate A2A
  client passes live conformance-oriented validation.
- OAuth/OIDC, team RBAC, and workspace isolation are planned team features.
- Hosted-by-Deepr SaaS, SLAs, and enterprise SSO are non-goals for this project
  shape.

## Export Guarantees

If development stops, users keep these portable artifacts:

- Markdown research reports and their adjacent metadata under the configured
  reports root.
- Expert profiles, belief stores, event logs, edge stores, gap manifests, and
  loop-run records under the configured data root.
- An expert's own account of itself (`self.json`), what it noticed in what it
  read (`noticed/`), the view it currently holds and every view it has held
  (`hold/`), what changed it (`became/`), what it is chasing (`attend/`), and
  what has been put to it (`met/`). All plain JSON and Markdown under the
  expert's directory, readable without Deepr.
- Generated expert memory cards (`EXPERT.md`) when written. These are derived
  orientation views over canonical state, including labeled original-idea
  perspective state, and can be regenerated.
- Deepr OKF-profile bundles from `deepr expert export-okf`, including
  `index.md`, `log.md`, concept pages, citations, gaps, and contested claims.
  They are portable Markdown/YAML derived views. v2.50 ships a mechanical OKF
  0.2 form check; it does not claim full specification conformance.
- Published JSON Schemas under `docs/schemas/` for handoff, expert self-models,
  metacognitive monitor proposals, reviewed monitor promotion, loop status, OKF
  profile mapping, expert memory cards, compiler envelopes, A2A task envelopes,
  A2A host validation, remote audit events, MCP registration manifests,
  capacity guidance, sync capacity gates, scheduled maintenance payloads, and
  the shared CLI operation-result envelope.
- Cost ledger JSONL and remote MCP audit JSONL records.
- Scoped MCP key metadata, excluding plaintext secrets. Created key secrets are
  shown once and cannot be recovered from stored hashes.

Generated digests, memory cards, OKF bundles, reports, and registration
manifests are derived views or handoff artifacts. The structured store remains
authoritative unless a specific command explicitly says it is importing external
source text through the verified absorb path.

## Compatibility Rules

- Published v1 schemas are additive within the same schema version by default.
  A registry entry labeled as closed authority may add ignored descriptive
  extensions only; any authority change requires a new schema version.
- Removing a required field, changing required semantics, or changing the kind
  of a record requires a new schema file and schema version.
- Stable commands should keep existing flags working or document a migration in
  `docs/CHANGELOG.md`.
- Experimental commands may change, but changes should preserve data safety:
  no silent spend, no silent mutation, and no secret disclosure.
- Planned capacity must stay labeled as planned or visible/read-only until the
  adapter, quota probe, budget guard, and tests are present.

## Operator Responsibilities

- Provider API keys are user-owned credentials. Deepr's metered transaction
  substrate enforces budget ceilings, but production dispatch is currently
  blocked because local assertions cannot prove account-side controls. Use a
  dedicated provider project, the smallest available account hard limit or
  disabled paid overage, monitored provider alerts, and regular billing-export
  reconciliation. Deepr imports bounded normalized statements offline
  and freezes on non-clean applied evidence. It does not yet ship an
  authenticated provider verifier or current credential-identity resolver and
  cannot govern another application using the same credential.
- Local Ollama capacity is only as available as the local machine and admitted
  model evidence.
- Remote MCP endpoints must use HTTPS outside loopback, scoped keys per agent,
  budget ceilings, deterministic estimates for metered tools, rate limits, and
  concurrency caps, plus audit review before widening key mode.
- An expert allowlist is a hard data and execution boundary. It denies global
  expert and skill discovery and generic research that has no expert target;
  expert-targeted calls must name only allowlisted experts. Key creation,
  authentication timestamps, and revocation are serialized across processes.
- Edge ingress recipes must stay stateless pass-through guards. Scoped-key
  enforcement, budgets, rate limits, audit logs, and provider credentials stay
  on the Deepr origin.
- Cloud templates are deployment artifacts. Creating cloud resources can incur
  infrastructure cost even when Deepr itself makes no provider API calls.
