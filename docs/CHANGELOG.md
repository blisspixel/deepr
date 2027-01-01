# Changelog

All notable changes to Deepr will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Fixed

- `expert brief-handoff` checks authorization before opening a profile, matches
  whole origins and verifies retained text before sharing a source. Repeat
  `--source-sha256` to require an exact set of active sources. A missing or
  changed version makes the handoff abstain. New position versions retain
  their source digests so a reused finding ID cannot change the evidence
  attributed to a prior judgment.
- History requests filtered by belief skip unrelated positions and their
  source references in the CLI, MCP and dashboard API.

## [2.51.38] - 2026-12-31

### Security

- Update the frontend development dependency `minimatch` to 11.0.31
  (GHSA-p9q2-3w37-w9wr). Frontend CI uses Node 26.15.1.

### Fixed

- Nemalo v2 replay checks the requested byte limit and keeps separate
  receipts for different selections of identical text. Historical brief
  checks require a completed synthesis at or before the cutoff (#508).

- Local corpus inspection separates search results, delivered text and
  explicit citations. Bounded observations preserve Unicode and complete
  JSON. Search uses Unicode lexical keys with original offsets (#511, #513).
- Formation checks the records selected for reading and retains coverage
  requirements on retry (#519). Pinned llama.cpp studies avoid Ollama
  status probes and cleanup (#517).
- Investigations default to local inputs. Online plans need explicit
  `--allow-web-retrieval` again on run and resume. Replan older investigations
  before execution. Local preparation and completed requests are distinct.
- Team reports label duration projections and leave unmeasured wall time
  unknown (#510).
- Blinded rehearsal review now refuses duplicate or misassigned records
  before writing a packet or key. Answered cells require the original question
  digest and the expected worker and answer path. Missing and blocked cells
  stay in the planned total (#522).
- Concurrent tasks sharing a trace now keep sibling spans under their live
  parent. Cancelled spans close with the cancelled status, and copied contexts
  skip finished parents. Error reporting can inspect the trace without blocking
  the operation that failed (#521).

## [2.51.37] - 2026-12-28

### Fixed

- Native llama.cpp checks launch expiry after file verification, after the
  server probes and again after encoding a completion request. A refusal or
  cancellation before dispatch leaves the completion ledger untouched.
- An interrupted `capacity smoke-text --confirm --json` probe returns a
  cancellation notice and exits 1. The notice does not claim the server
  slot is free or replace a saved readiness receipt.

## [2.51.36] - 2026-12-28

### Fixed

- Historical raw-span retrieval now reconstructs belief links at the requested
  observation cutoff and keeps exact citations on their own editions. A later
  correction or archive no longer rewrites the links on an earlier result.
  A source replacement date stays hidden until the replacement is recorded.

- `deepr expert retain-nemalo --json` emits a structured error for failed
  handoffs, including a mismatched page or a native read timeout. Refused
  reads leave legacy profiles untouched. If returned text and its evidence
  quotation disagree, retention stops even without a supplied digest.
  Valid receipts and nonzero failure exits keep their existing behavior.

## [2.51.35] - 2026-12-26

### Added

- Deterministic 7-layer practitioner context compiler (`src/deepr/experts/consult_enrichment.py`)
  wiring approved procedural playbooks with counterexamples, active operator outcomes,
  canonical perspective shifts, belief-graph neighborhoods, self-identified limits, and
  standing orientation into live consultation context (`consult_context.py`,
  `consult_prompt.py`, `briefed_perspective.py`, `expert_perspective.py`) while keeping
  frozen S1 preparation hashes intact (`#499`).
- Unified native `llama.cpp` runtime resolver (`src/deepr/backends/local_backend_resolver.py`,
  `DEEPR_LLAMA_CPP_LAUNCH_RECEIPT`, `deepr capacity pin-llama-cpp`), `cache_prompt` slot
  reuse forwarding in `LlamaCppBackend`, and strict JSON schema brief synthesis via
  `brief_json_schema()` (`#499`).
- Closed-loop outcome reflection and review-gated playbook drafting
  (`src/deepr/experts/outcome_learning.py`, `deepr expert reflect-outcomes [--stage-playbooks]`),
  grounded brief promotion into canonical `BeliefStore` + typed `contradicts`/`supports` edges
  (`src/deepr/experts/tkg_promotion.py`, `deepr expert promote-beliefs [--apply]`), and
  continuous Nemalo `operations_sequence` library watching + read-only public source discovery
  (`src/deepr/experts/nemalo_watch.py`, `deepr expert sync-nemalo`,
  `deepr expert discover-nemalo`) via modular `expert_learning_cmd.py` and
  `expert_command_registry.py` (`#502`).
- Live skill capability projection (`src/deepr/skills/capability_projection.py`) deriving skill
  boundary conformance directly from `DEEPR_VERSION`, `V1_READ_ONLY_TOOLS`, and
  `auto_routable_adapters()` (`#497`, `#501`).

### Fixed

- Preserved validated `nemaloevidence2:` tokens in `src/deepr/experts/nemalo_handoff.py`,
  required explicit `--unit` and `--representation` on live reads/replays (adding
  `--text-offset`), separated `provenance_mode` (`from_json`, `live_read`, `live_replay`)
  with `live_bytes_verified` and `byte_status: "not_revalidated"`, and verified offline
  against published `nemalo v0.6.0` (`#498`, `#500`,
  `docs/validation/nemalo-v060-pdf-evidence-2026-12-26.md`).
- Aligned `skills/deepr-research/` command docs (`SKILL.md`, `commands/*.md`,
  `references/*.md`) with the 4 authority tiers and live capacity posture (`#497`, `#501`).
- Validated combined Wave 1 + Wave 2 practitioner loop end-to-end at `$0.00` on a 24 GiB
  GPU running `Qwen4-35B-A3B` (`UD-IQ4_XS`): `3/3` grounded falsifiable brief positions under
  `brief_json_schema`, `3` TKG beliefs + `2` edges promoted, `Incident INC-412` outcome
  reflection & playbook approval, and warm KV slot reuse (`2,079 -> 29` evaluated prompt
  tokens, `131.02 tok/s`) in `docs/validation/qwen4-35b-practitioner-ablation-2026-12-26.md`.

### Documentation & UI

- Upgraded `scripts/create_demo_experts.py` (with idempotent `$0.00` regression test
  `tests/unit/test_web/test_create_demo_experts.py`) to populate canonical v2 practitioner
  layers (`CorpusStore`, `StudyResult`, `ExpertBrief`, `EvidenceGraph`, TKG `BeliefStore`,
  operator outcomes, reviewed playbooks, `self.json` perspective shifts, and linked Markdown
  views), regenerated `assets/cli-demo.png` and all 11 dark-theme `1440x900` `assets/*.png`
  screenshots after passing light/dark theme QA at `$0.00`, and updated `README.md`,
  `ROADMAP.md`, `docs/SUPPORTED_SURFACE.md`, and `docs/security/THREAT_MODEL.md` for `2.51.35`.

## [2.51.34] - 2026-12-25

### Security

- Hardened Wave 0-3 and follow-up runtime boundaries across 24 modules (`#494`):
  enforced Windows PID executable path attestation, PQ pre-release version downgrade
  and NaN/revocation/SPKI checks, Brave crash recovery & preview HMAC binding,
  MCP scalar `expert_allowlist` validation, Crossref/Europe PMC traversal & DOI
  guards, PNG decompression-bomb bounds, canonical host-path scrubbing via shared
  `strip_host_paths`, Nemalo path/hash validation, and parent-dir symlink traversal
  refusal across expert and formation workflows.

### Fixed

- Excluded model-authored `"id"`, `"finding_id"`, and `"item_id"` slug keys from
  `render_payload_fields()` (`src/deepr/experts/brief_selection.py`) and clarified
  leading `<lens>-<hex>` citation instructions in `src/deepr/experts/brief.py`
  so local models (verified with `Qwen4-35B-A3B-UD-IQ4_XS`) cite verifiable
  finding IDs instead of competing payload slugs (`#495`).
- Verified real `$0.00` RTX 4090 specialist lifecycle end-to-end across 2-shard
  `llama.cpp` admission, `loadable -> exercised` smoke probe, grounded formation
  (`20` findings, `6` positions, `48` edges), canonical TKG vs draft graph
  separation, cross-project discovery & scoped handoff, and bounded consultation
  in `docs/validation/qwen4-local-specialist-validation-2026-12-25.md`.

### Documentation & UI

- Wired read-only `GET /api/experts/<name>/portrait-readiness` into `ExpertPerspective`,
  expanded `src/deepr/web/frontend/qa/local-ui.mjs` assertions across Optional identity
  stage, Memory Separation, and Local Text & Image Readiness, rebuilt `frontend-dist.zip`,
  removed duplicate `assets/benchmarks.png`, refreshed dark UI & CLI screenshots,
  and fixed broken anchors, SDK lock documentation, built-in skill inventory, and
  local-first MCP client snippets (`#495`).

## [2.51.33] - 2026-12-25

### Added

- Read-only cross-project specialist discovery, fail-closed scoped brief handoff,
  and returning-vs-fresh baseline comparison (`src/deepr/experts/cross_project_reuse.py`,
  `deepr expert discover`, `deepr expert brief-handoff`, and 56th MCP tool
  `deepr_expert_discover` with `ToolCategory.SENSITIVE` and `expert_allowlist`
  isolation) enabling single-specialist reuse across harnesses without duplicating
  experts or mutating canonical state (#484).
- Offline Brave URL discovery design and fail-closed mock verification contract
  (`docs/design/brave-url-discovery.md`, `src/deepr/tools/brave_discovery.py`,
  `LIVE_BRAVE_DISCOVERY_ENABLED = False`) covering prepaid hard stops, durable
  reservation freeze/reconciliation, credential redaction, zero-retry attempt
  caps, and transient URL-only delivery while keeping live Brave execution disabled
  (#470).
- Post-quantum release verification (`deepr-release-manifest-v1` with FIPS 204
  `ML-DSA-65` and optional hybrid `ML-DSA-65 + Ed25519`, anti-downgrade, and
  revocation) and confidential transport qualification (`X25519MLKEM768` /
  `SecP256r1MLKEM768` vs classical fallback) contract tested offline with
  disposable keys (`docs/design/post-quantum-release-and-transport.md`,
  `src/deepr/security/pq_release_policy.py`, `PRODUCTION_PQ_SIGNING_ENABLED = False`,
  #488).
- Local readiness probes and bounded `$0` smoke commands (`deepr capacity readiness`,
  `smoke-text`, `smoke-image`, and read-only Web `GET /api/capacity/local-readiness`
  omitting private host paths) separating text, image, and GPU occupancy state
  (#482).
- Fail-closed native `llama.cpp` admission and `$0` local backend
  (`src/deepr/backends/llama_cpp_admission.py`, `llama_cpp.py`) with pinned
  `deepr-llama-cpp-launch-v1` SHA-256 verification across binaries and split GGUF
  shards, single-model `/props` and `/v1/models` checks, slot-idle cancellation,
  and `CostLedger` accounting (#474).
- Bounded Nemalo library evidence handoff (`deepr expert retain-nemalo --from-json`,
  `src/deepr/experts/nemalo_handoff.py`) supporting `nemalo-evidence/1`,
  `nemalo 0.5.1` CLI envelopes, edition identity extraction, `not_revalidated`
  preservation, and same-work origin deduplication (#478).
- Milestone personal identity reflection (`deepr expert profile --preview|--milestone|--decline`,
  `src/deepr/experts/milestone_identity.py`, `PortraitBrief`, Web
  `GET /api/experts/<name>/identity-stage`) gated on usable research foundations
  (#479).
- Self-described `$0` portrait lifecycle (`src/deepr/experts/portrait_lifecycle.py`,
  `deepr expert portrait --preview`, Web `GET /api/experts/<name>/portrait-readiness`)
  with pure-stdlib PNG verification, atomic card-hash binding, and archived
  replacements (#480).
- Read-only memory lifecycle separation (`deepr expert memory-status`, Web
  `GET /api/experts/<name>/memory-status`, and 55th MCP tool
  `deepr_expert_memory_status`) plus UI surfacing on `ExpertProfile` and
  `KnowledgeAudit` (#481).
- Read-only multi-expert campaign status handoff (`deepr fleet campaign-status`,
  `src/deepr/experts/campaign_receipt.py`, #477), substantive `[F*]` citation
  groundedness auditing (`citation_evidence_audit.py`, #476), and formation
  failure diagnostics with `--retry-resumable` (`formation_diagnostics.py`, #475).
- Bounded exact-ID scholarly alternate-route discovery (`deepr expert scholarly-lookup`,
  `scholarly_resolver.py`, `scholarly_identifiers.py`) and PDF/navigation/XML
  content-quality guards (`corpus_content_quality.py`, `<!DOCTYPE`/`<!ENTITY`
  rejection before XML parsing) plus per-arm search quotas (#468).

### Changed

- Consolidated `ROADMAP.md` into a 149-line active decision entrypoint while
  preserving dated trial logs, superseded `v2.43.1` status, promotion checklists,
  and Phase 1-6 execution plans verbatim in `docs/roadmap/HISTORY.md` with
  `docs/validation/roadmap-entrypoint-check-2026-12-25.md` (#490).
- Updated the pinned managed CPython default and container base images
  (`python:3.15.3-slim`) from `3.15.2` to `3.15.3` (#466).
- Removed hidden portrait auto-rendering side effects from `deepr expert profile`;
  portraits render only via explicit `deepr expert portrait` confirmation (#480).
- Defaulted unreviewed web/URL corpus acquisition to `trust_class="tertiary"` (#471)
  and updated `deepr capacity` `Local readiness:` output to wrap cleanly within
  60-column terminals via `capacity_inventory._print_local_readiness` (#467).

### Security

- Rejected `<!DOCTYPE` and `<!ENTITY` declarations across both Europe PMC OA
  full-text XML and arXiv Atom XML feeds before ElementTree parsing (#468).
- Mapped `httpx` transport/malformed JSON errors in `LlamaCppBackend` cleanly to
  `LlamaCppAdmissionError` with `$0.00` failed `CostLedger` events (#474), and
  blocked generic loopback `DEEPR_LOCAL_IMAGE_URL` rendering in `portrait_lifecycle`
  without explicit `$0` backend qualification (#480).

## [2.51.32] - 2026-12-22

### Added

- Packed concept-by-concept OKF ingestion (`build_okf_ingestion_units` in
  `deepr.experts.okf_ingestion`, `DEFAULT_OKF_UNIT_MAX_CHARS=14000`,
  `DEFAULT_OKF_UNIT_MAX_CONCEPTS=8`) with replayable frontmatter `sources`
  catalogs (`okf:<bundle_digest>:<concept_digest>#<id>`), `no_body` and
  cumulative `over_budget` skips, single-bundle origin collapse for tertiary
  trust ceilings (`0.60`), and `--json` `coverage` metrics (#457).
- Incremental study cache (`deepr-study-chunk-cache-v2` in `study_checkpoint.py`),
  `append_stable` packing with predecessor slot pinning on `replace_active`
  (`corpus_store.py`), CLI flags `--incremental/--full-restudy`, `--repack`,
  `--card-pass` (`run_cross_source_card_pass` in `card_pass.py`), Ollama
  `cached_prompt_tokens`/`load_duration_ns` accounting, and extracted
  `expert_corpus_cmd.py` CLI module (#453).
- Per-position brief freshness receipts (`position_source_shas` shared with
  `belief_retraction.py`, `BriefFreshnessReceipt.position_sources`,
  `BriefFreshnessVerdict.position_statuses`), `--per-position-freshness` scoped
  consult demotion, delta re-brief reconciliation (`brief_delta.py`,
  `deepr expert brief --delta`), and ledger `REASON_RETIRED`, `change_reason`,
  and `corroboration_events[*]["mode"]` (`"delta_kept"` vs `"independent"`) (#454).
- Opt-in sentence-level consult citations (`deepr.experts.consult_citations`,
  `citation_aliases_scope`, `[P*]`/`[F*]`/`[S*]` block aliases in
  `consult_prompt.py`, deterministic `answer_citations` form audit,
  alias-excluding word-cap counting in `admit_response_form`, terminal
  `--cite-sentences`, `--citation-style footnotes|hidden|inline`, and advisory
  `--check-citations` on `deepr expert consult`) plus Granite Guardian
  groundedness template support (`--checker-template` on
  `deepr eval grounding-correctness`, `local_fit.py` `"guardian"` hygiene class
  guard) (#456, #452).
- Returning specialist shift review (`ShiftProposal`, `stage_shift_proposal`,
  `review_shift_proposal` separating style from substantive advice), ambiguous
  display-name guard (`resolve_specialist_mention`), collision-checked
  `rename_chosen_name`, wiki shift history (`## Identity and perspective shifts`),
  and non-overwriting `knowledge/authored_notes.md` preservation (#417).
- Authorized read-only returning specialist provenance map (`deepr.experts.specialist_map`,
  W3C PROV attribution/derivation roles, origin dedup, private-marker stripping,
  before/after map diff) and bounded peer handoff validation
  (`PeerHandoffQuestion`, `PeerHandoffReply`, `validate_peer_handoff` in
  `research_team.py`, keeping `DEFAULT_RESEARCH_MODE="focused"`) (#418).
- S1-S4 reviewed learning loop helpers (`deepr.experts.learning_loop`:
  `classify_upstream_change`, `register_prediction`, `record_prediction_outcome`,
  `evaluate_playbook_transfer` built on `playbooks.py`, and 5-gate
  `build_maturity_gate_report` keeping S5 unattended gated) (#419).
- Video/comment discovery vs transcript speaker/timestamp separation, missing
  transcript demotion (`"missing_transcript_evidence"`), and
  `summarize_distillr_evidence_origins` origin deduplication in
  `knowledge_absorber.py` plus 3-world defeater retraction test (#315).
- Local MCP `deepr_consult_experts` support for long runs outliving 60-second
  host deadlines (#455):
  - MCP `2026-07-28` Tasks runner (`TASK_ELIGIBLE_TOOLS`, bounded to `2` active
    local consult tasks, elapsed-scaled TTL, cooperative `tasks/cancel`, and
    `unattended_paid_api_scope()` execution; `api` and `plan` stay excluded).
  - `notifications/progress` emission on consult heartbeats whenever
    `_meta.progressToken` is supplied.
  - Synchronous `idempotency_key` / `_meta["io.modelcontextprotocol/requestKey"]`
    deduplication (attaching to in-flight runs or cached terminal payloads
    without retrying failures).
  - `StdioTransport` / `StdioServer` `notifications/cancelled` cancellation for
    active JSON-RPC requests without sending a late response.

### Changed

- Changed `deepr_query_expert` default `backend` from `"api"` to `"local"` ($0
  read-only compiled-context chat turn) in schema, server method, tool
  registry description, and scoped-key cost estimation; explicit
  `backend="api"` remains blocked before provider dispatch.
- Updated `docs/MCP_AGENT_TEST_GUIDE.md` with host timeout configuration for
  Codex (`tool_timeout_sec`), Claude Code (`timeout` /
  `CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT`), and MCP TypeScript SDK
  (`resetTimeoutOnProgress`), and refreshed `ROADMAP.md` MCP Tasks status.

- Updated the pinned `uv` toolchain version from `0.13.8` to `0.14.0` across
  CI workflows, release/mutation workflows, container Dockerfiles,
  `pyproject.toml`, and runtime docs, with a lockstep drift test in
  `tests/unit/test_deploy/test_container_dependency_locks.py` (#458).
- Updated pinned external interoperability standards to 2026-12-22: Agent
  Plugins `1.1.0` (`3d00b03a`, vendored schemas, package manifests, `SHA256SUMS`,
  and `deepr.skills.agent_plugin` optional string metadata validation), Agent
  Skills (`83021e2b`), MCP `2026-07-28` (`2bbace55`), MCP Skills (`1556add7`),
  and MCP Tasks (`09781e83`).
- Updated compatible Python and frontend dependencies in `uv.lock` and
  `src/deepr/web/frontend/package-lock.json` (clearing npm advisories on
  `axios`, `es-toolkit`, and `postcss-selector-parser`, keeping `anthropic` at
  `1.13.0` while `1.14.0+`/`2.x` mandate `opentelemetry-api`, keeping
  `typescript` at `^6.0.3` while `@typescript-eslint/parser` requires
  `<6.1.0`, and reviewing `ddgs` at `9.16.1` which uses `primp` and removes
  `brotli`/`brotlicffi` from `uv.lock`; updated `AzureFoundryProvider` return
  narrowing for `mypy 2.5.0`, #335).
- Updated `scripts/check_stdio_image.py` to exercise disposable `ExpertStore`
  persistence and reopen verification across `--rollback` container smoke runs,
  and documented opt-in GHCR publishing (`DEEPR_STDIO_FIRST_TAG`) and `/app/data`
  rollback steps in `docs/INSTALL.md` (#412).

### Fixed

- Replaced dynamic column interpolation in `SQLiteQueue` (`local_queue.py`)
  migration checks with `PRAGMA table_info(research_queue)`, resolved external
  `pandoc` via `shutil.which` (`artifacts.py`), and replaced silent `except ...: pass`
  or `continue` suppression with `logger.debug` across CLI, expert, and
  `doc_reviewer` helpers.

### Security

- Switched non-test fallback and selection jitter helpers in
  `provider_router.py`, `utils/scrape/fetcher.py`, and `web/app.py` to
  `secrets.SystemRandom()`, lowering the `S` (bandit) ratchet ceiling in
  `scripts/check_ratchets.py` from `41` to `10`.

## [2.51.31] - 2026-12-21

### Added

- `deepr expert retraction-impact` and MCP `deepr_check_retraction_impact` (54th
  registered MCP tool, `$0`, read-only) compute dependency-directed ATMS source
  retraction blast radii across canonical URLs, multi-hop corpus supersession
  chains, cycle-safe `supports`/`enables`/`derived_from` justification graphs,
  trust-ceiling drops, affected `contradicts` edges, and brief positions
  (`writes_canonical_state: false`, `semantic_verdict: false`).
- `deepr.experts.conformal_abstention` adds exact pure-stdlib one-sided
  Clopper-Pearson bounds (`clopper_pearson_upper`), finite-sample `n >= 30`
  split-conformal selective abstention (`compute_split_conformal_abstention`),
  and Murphy (1973) reliability/resolution regime classification
  (`classify_murphy_regime`), integrated into additive `CalibrationReport`
  fields and `build_expert_next_actions` calibration routing (with finite-float
  input validation).
- `deepr.experts.bitemporal_retrieval` adds deterministic `$0` hybrid Okapi
  BM25 and optional dense cosine Reciprocal Rank Fusion over verified raw
  corpus chunks with hard fail-closed `observed_at <= as_of` and
  `[valid_from, valid_until)` boundary filtering prior to index scoring.
- `deepr eval counterfactual-replay` adds an offline `$0` four-probe synthetic
  regression suite (cutoff isolation, defeater retraction cascade, echo origin
  invariance, irrelevant memo stability) running strictly in isolated temp
  directories with zero production store writes.
- `deepr expert crux-audit` (`deepr.experts.crux_voi`, `docs/schemas/crux-table-v1.json`)
  adds deterministic `$0` pre-advice EVPI crux sensitivity analysis and
  Value-of-Information inquiry routing toward local corpus lookup with
  `authorizes_spend: false`.

## [2.51.30] - 2026-12-21

### Added

- `deepr expert independence-check` and MCP `deepr_check_expert_independence`
  provide `$0` read-only cross-expert epistemic independence audits: canonical
  URL origin deduplication, replacement-chain resolution, `effective_independent_origins`,
  echo corroboration detection, pairwise Jaccard source overlap, and source
  version skew (`writes_canonical_state: false`, `semantic_verdict: false`), also
  surfaced as an optional `evidence_independence` section on multi-expert
  consult contracts.
- `deepr expert export-positions` and MCP `deepr_export_expert_positions`
  export capped `$0` current-positions packets with source SHA-256 hashes and
  replacement warnings (`belief_replacement_guard`) for session start, with
  knowledge-linter replacement-chain following.
- Pi-style durable conversation trees (`deepr expert conversation-tree`, MCP
  `deepr_expert_conversation_tree`), revision-pinned branch handoffs, and
  durable priority `steer`/`follow_up` conversation queues (`deepr_queue_conversation_message`,
  `deepr_list_conversation_queue`).
- Opt-in `--allow-corpus-tools` for single-expert `--local` consultations with
  Okapi BM25 (`k1=1.5`, `b=0.75`) passage ranking, sliding-window proximity
  snippets, SHA-256 verified reads, directive warnings, and a `duplicate_tool_call`
  guard (`$0`).
- Proper scoring rules in `deepr.experts.calibration` (`brier_score`, Murphy
  1973 `brier_decomposition`, `brier_skill_score`, `log_loss`, `adaptive_ece`)
  plus additive `CalibrationReport` fields.
- Model currency updates: registered `gemini/gemini-helium` and all 13 live-verified
  2026-12-21 OpenRouter catalog routes (`all_catalog_eligible: true`,
  `paid_requests: 0` in `docs/validation/openrouter-2026-12-21.json`), moved the
  OpenRouter default slug to `openai/gpt-6-luna`, retained 7 earlier OpenRouter
  slugs with `deprecated=True`, and added `/ultrafast` service-tier exclusion
  in `openrouter_catalog_check`.

### Fixed

- Fixed tie-handling order dependence in `IsotonicCalibrator.fit()` by pre-aggregating
  identical predicted-confidence ties before running interval-preserving Barlow
  PAVA pooling.
- Exposed Trace Explorer links reliably from web `/api/jobs` and `/api/results`
  views alongside rebuilt static frontend assets.
- Hardened `Content-Disposition` filename handling in `web/app.py`, HTML `<title>`
  escaping in `artifacts.py`, `sys.executable` subprocess invocation in
  `templates.py`, `ExpertNotFound` (exit code 2) alignment in
  `expert_conversation_search.py`, explicit `RuntimeError` guards replacing
  `assert` in `mcp/server.py` and `services/context_index.py`, and targeted
  exception-suppression hygiene (lowering the Bandit/S ratchet from 47 to 41).
- Updated frontend `package-lock.json` (`hast-util-from-html` -> `2.1.0`,
  `parse5` -> `8.1.1`) to resolve `GHSA-wp8c-jm64-5g84` with zero `npm audit`
  vulnerabilities.
- Upgraded `docutils` to `>=0.23.1` in `uv.lock` (removing unused `awscli`
  from the `aws` optional extra) to resolve `CVE-2026-144963` and
  `CVE-2026-144966`.

## [2.51.29] - 2026-12-19

### Added

- `deepr expert search-conversations NAME QUERY` and the MCP tool
  `deepr_search_expert_conversations` find past turns in an expert's saved
  chats. Every query word must appear in a turn. Results are the turns as
  recorded, newest session first, with session id, turn index, role and
  dates. Unreadable files are counted and left alone. Read-only and $0. The
  MCP tool is blocked in read-only mode like the other sensitive expert
  reads, and a scoped key must cover the expert.

### Fixed

- When a brief's synthesis call stopped at its context or output limit,
  the brief recorded only "Synthesis call failed (StudyBackendError)", which
  did not say what failed or what to change. It now records the limit, the
  token counts and the suggested change. Other failures still record only
  their type, so private exception text stays out of the brief.
- A local brief could fill its whole context with the prompt. Measured on
  qwen3.6:27b at 16,384 tokens, 36 findings made a 14,202-token prompt and the
  answer stopped after 2,182 tokens, so no brief was produced. A local backend
  now gives the brief a prompt allowance that keeps 6,000 tokens free for the
  answer, and the build and `expert brief` both use it. Findings that do not
  fit are left out and recorded by the existing selection.
- Local study and brief calls left `think` unset, so a reasoning model such as
  qwen3.6 thought by default and spent the answer's budget. A brief that
  failed after 8,498 generated tokens now completes: the same prompt answers
  in 2,902 tokens and about 70 seconds, and `deepr expert brief` on the trial
  expert produced four cited positions. Thinking is now off explicitly and is
  recorded in the model contract, so a study checkpoint made with the old
  settings is not resumed under the new ones.
- The dashboard Trace Explorer could not show any trace Deepr saves. It
  looked for a file name no writer used and expected a different format.
  It now finds the saved trace under each name a writer has used and maps
  spans, tokens, prompt, model and findings into the page's form. An
  inference is shown as a hypothesis, never as a fact.
- `deepr run --full-trace` wrote to `data/traces` under the current
  directory. It now writes to the configured data folder.
- Every expert chat session in one process shared a single trace, so in a
  long-running MCP server spans grew without bound and unrelated sessions
  reported the same trace id. Each session now keeps its own.
### Security

- A scoped MCP key with a per-minute limit could call `tools/list`,
  `prompts/list`, `prompts/get` and `server/discover` without bound. These
  now count against the key's limit and are written to the remote audit
  log. `initialize` and `ping` stay outside it so a throttled client can
  still open and check a session. Keys without a limit are unaffected.
- `deepr mcp serve --http --auth-token` now warns on stderr that the token
  is visible to other processes on the machine, and its help points to
  `DEEPR_MCP_AUTH_TOKEN`, which the server already read.
- Retained source text that reads as instructions to a model (overriding
  instructions, asking for the system prompt, jailbreak modes, or tool-call
  markers) is now labelled where it reaches a consult. The passage heading
  carries a notice, the answer's warnings name the source, and the
  stale-brief fallback passages are labelled the same way. `deepr expert
  retain` warns when it keeps such a source and reports the matched kinds
  in a `directives` field of its JSON. The text is kept unchanged: this is
  a pattern match that routes attention, not a verdict on the source.

### Fixed

- Generating an expert portrait saved the profile copy loaded before
  generation, which can take minutes, so a change written in between was
  lost. The profile is now read again just before the portrait is attached.
- A consult no longer quotes a source that was replaced. Before the next
  study, a finding read from a replaced source still reached the answer
  with the old passage. The old passage is now withheld, the finding is
  named in a warning as read from a replaced source, and the current
  source is supplied as a labelled reference passage.
- A brief with no freshness receipt skipped the freshness guard. It now
  gets the guard notice and current sources from the whole corpus, as the
  `unbound_missing_receipt` verdict already asked.

## [2.51.28] - 2026-12-18

### Security

- The install scripts and `deepr upgrade` check the release wheel against
  the SHA-256 published in that release's `SHA256SUMS`. The scripts
  download and hash the wheel before any install, repair or uninstall, so
  a wheel whose bytes differ leaves the existing installation untouched.
  uv installs the checked file, because `uv tool install` does not check
  a hash in a URL. pipx and pip receive the URL with the digest and check
  it themselves. A release with a missing, malformed or conflicting
  digest for its wheel is refused. This detects a damaged or substituted
  download. It does not prove who published the release.
- The MCP HTTP server and the A2A server refuse a request whose `Origin`
  is not a loopback address or an allowed origin. When either listens on
  loopback without a token or scoped keys, it also refuses a request
  whose `Host` names another machine, which is how a web page that
  re-points its own name at `127.0.0.1` would arrive. A repeated `Host`
  or `Origin` header on the A2A server is refused.

### Added

- `deepr expert retain --replaces SHA` marks an earlier retained source as
  replaced by the one being retained. The earlier text is kept. The brief
  freshness check, the perspective guard and the linter already treated a
  replaced source as no longer current, but no command recorded one. The
  time of replacement is stored, so a view as of an earlier date still
  sees the earlier source as current. If the new source is retained and
  the mark fails, the command exits nonzero and says both are current.

### Fixed

- The dashboard batch route accepted jobs and queued them where nothing
  runs them. It now validates the request and answers 501 with
  `BATCH_DISPATCH_UNAVAILABLE`, and queues nothing.
- `deepr expert corpus` counts only current sources per origin and shows
  how many were replaced.
- The knowledge view named a replaced source cited by a finding as a
  missing retained source. It now says the source was replaced, that its
  text is kept, and links the current source when one is recorded.
- When a replacement is itself replaced, the perspective guard now
  prefers the source at the end of the chain instead of the middle one.

### Known limits

- Passages from a replaced source can still reach a consult until the
  expert is studied again, and a brief without a freshness receipt skips
  the guard. A stored belief that cites a replaced source stays current
  until it is re-verified; the linter reports it.

## [2.51.27] - 2026-12-18

### Fixed

- Loading dashboard demo data no longer writes its sample job costs to
  the cost ledger. Sample figures stay on the demo rows. Clearing demo
  data now removes the demo reports as well, and leaves every other
  report in place.
- A dashboard request with a malformed, non-object or wrongly typed JSON
  body now gets a clear client error instead of a server error. A prompt
  or council question that is not text is refused before any cost is
  reserved.
- Job, result and activity lists ignore zero and negative page sizes.
  The job total now matches the status filter in use.
- Live dashboard updates connect when the browser sends an `Origin`
  header. Allowed origins connect and others are refused.
- Dashboard settings reject values of the wrong type, and a limit change
  reports that cost controls are unavailable instead of appearing to
  succeed. A missing portrait returns not found. Creating an expert whose
  name has no usable letters or numbers is refused, and two simultaneous
  requests for one name can no longer both succeed.
- The average cost per job is computed from the jobs' own recorded costs.
- A history view now includes a relationship only if the expert had
  recorded it by the cutoff. A relationship written later with an earlier
  observation date no longer appears in the past.
- A history comparison reports a claim that was added and archived
  between the two cutoffs, instead of leaving it out.
- A new expert whose name maps to the folder of a differently named
  expert is refused, in the CLI and the dashboard, instead of replacing
  that expert's profile.
- A study result is applied only to the expert it was written for.
- A second source raises a claim's support ceiling only when it backs
  the same wording. A near match such as "uploads" against "downloads"
  no longer counts.
- Several revisions of one document count as one origin in research
  team results.
- A reviewed playbook cannot lose the record of what was reviewed, and
  its revisions must be in the order they were written.
- The linked knowledge view regenerates when its text contains carriage
  returns, and recorded titles can no longer add headings to a page. The
  view format moved to a new version, so existing views are kept and a
  new one is written beside them.
- Saving a profile card after a long standpoint no longer reports a
  change of standpoint that did not happen.
- The MCP `deepr_expert_absorb` tool refuses metered work outright, as
  documented, including dry runs.
- Error text returned to MCP clients and written to logs no longer
  carries Google, GitHub or unprefixed `sk-` keys, bearer values, or the
  account name inside a home folder path.
- Dashboard: moving the monthly limit slider no longer saves by itself.
  It proposes a lower limit and asks for confirmation, because the page
  cannot raise the limit again. Settings refuses a higher value with an
  explanation instead of sending it.
- Dashboard: a job, result or expert that does not exist now says it was
  not found. A refused request shows the server's reason. Only an
  unreachable server is reported as a connection problem.
- Dashboard: the expert History tab lists the claims the expert added,
  revised, archived and restored. It was always empty.
- Dashboard: the failed-jobs badge shows the server's count instead of a
  tally of one page plus live events, and live updates keep reconnecting
  after a server restart.
- Dashboard: adding or removing an attached file, or changing the mode,
  withdraws a cost approval given before the change.
- Dashboard: the default priority and web search saved in Settings now
  apply to new research requests. Settings says they last until the
  server restarts.
- Dashboard: results show a count of distinct links instead of counting
  the letters "http". Long prompts no longer stretch result titles, the
  current page stays on screen while the next one loads, and a page that
  no longer exists steps back to the last one.
- Dashboard: a saved conversation shows the time each message was sent
  when it was recorded, instead of the time it was opened.

### Changed

- Dashboard: the command palette can jump to an expert by name, a new
  expert offers an Open action, each page opens at its top, and a marker
  shows when the server was started in demo mode.

## [2.51.26] - 2026-12-17

### Fixed

- Historical evidence now keeps each claim's references and trust class
  with its version. Missing legacy support stays unknown. CLI, web and
  MCP readers agree before and after a correction (#416).
- Compare relationships before limiting details to 200 per direction.
  An addition can no longer push an unchanged edge onto the removal list.
  Scoped comparisons follow the same claim through a wording change.
  Both cutoffs use one event read (#415).
- Each generated wiki can show a dated position history. It distinguishes
  a revision from an omission, checks source ownership and keeps earlier
  citations separate from current reasoning (#417).
- Profile refresh keeps an established name and appearance, checks new
  names for collisions and requires a reason tied to the prior standpoint
  before saving a change. Unreadable history stops a refresh (#417).
- Prevent a filed-name change from separating an expert from its saved
  history and reviewed methods. A registration with no separate records
  can still be renamed (#417).
- Research handoffs recheck source metadata and retain earlier effort
  when retrying unfinished work in the same corpus. When a host supplies
  the original assignments, retries check the same source list (#418).
- Playbook writes serialize concurrent edits and check reviewed content
  against its recorded history. Playbooks remain non-executable (#419).

## [2.51.25] - 2026-12-17

### Packaging

- Fix startup of the non-root MCP server in the root Docker image. Its
  private home and cost state now live on the writable data mount.
- Test offline initialization and tool discovery on Linux amd64. Correct
  the Docker install example to start the MCP server. The optional registry
  workflow stays disabled until a maintainer opts in (#412).

## [2.51.24] - 2026-12-17

### Fixed

- Core imports no longer require the optional `docs` extra: `deepr.core.reports`
  and `deepr.experts.learner` load python-docx only when DOCX output is
  requested. Missing conversion support points to the release wheel's
  `docs` extra (#405, #407).
- Missing expert names now exit with code 2 and list recovery commands on
  stderr, including on the base Windows wheel (#406). Direct API resume
  remains blocked.
- Declare the existing Windows ACL dependency directly in the optional
  `preparation` extra. Private preparation no longer relies on a transitive
  document dependency. Core installs keep their existing footprint.
- Stale briefs prioritize recorded replacements, locate literal passages
  inside long sources and report missing or changed bytes. Research lane
  quotation checks reject content that no longer matches its hash (#404,
  #408). Dashboard source views require an indexed, matching digest.
  Redirected paths and multiply linked files are refused. The focused
  researcher stays the default.
- Read final Gemini Interactions reports and URL citations from model steps.
  Count reported search queries separately and stop on terminal states.
  Keep deprecated Argon unavailable for new requests.
- Require a fresh public route and price check for each confirmed OpenRouter
  completion before opening a budget transaction. Reject unavailable metadata,
  ambiguous routes and price increases above the existing caps. The default
  Qwen route failed this check on December 17. Preview remains offline.

### Changed

- New dashboard sessions use blue. Saved accents, including teal, still
  work. Perspective separates reasoning with a neutral Why label (#409,
  #410). The dashboard now describes plan quota as read-only.
- Refresh provider SDK locks and the frontend dependency audit. Remove two
  unused frontend dependencies (#335). No new provider, spend permission
  or automatic fallback.

## [2.51.23] - 2026-12-15

- Add `$0` portable evidence brief export in Markdown and optional JSON Canvas
  1.0 (`src/deepr/experts/portable_brief.py`,
  `src/deepr/experts/portable_brief_canvas.py`, `deepr expert export-brief`,
  `export_validation.py` `portable_brief_bundle`, #399) with `--dry-run`
  preview, overwrite refusal without `--force`, permitted export-scope privacy
  filtering, quoted-vs-inferred labeling, historical `--as-of` isolation, and
  frozen disagreement/stale-source comparison
  (`docs/validation/portable-brief-export-2026-12-15.md`).
- Add deterministic `$0` freshness guards for synthesized expert briefs
  (`src/deepr/experts/brief_freshness.py`, `deepr-brief-freshness-v1`,
  `ExpertBrief.freshness_receipt`, `deepr expert brief-freshness`,
  `briefed_perspective.py` active-source fallback on stale briefs,
  `knowledge_linter.py` `stale_brief_evidence` warning, and `brief.py`
  current-version thread guidance, #398) plus deterministic and live `$0`
  3-arm comparison (`src/deepr/evals/brief_freshness_eval.py`,
  `docs/validation/brief-freshness-2026-12-15.md`: `guarded_reuse` 6/6 exact
  vs `always_rebuild` 6/6 with 50% fewer model calls and 64.6% lower wall time).
- Add evidence-isolated research lane packets and durable handle synthesis
  (`src/deepr/experts/research_team.py`, `deepr-research-lane-packet-v1`,
  `deepr-research-team-result-v1`, `src/deepr/evals/research_team_eval.py`,
  #394) built on `#386` takes and `#367` MCP Tasks with verbatim source re-read
  verification, canonical content-hash deduplication of syndicated URLs,
  structured `in_progress`/`partial`/`final` handle state, same-handle resume,
  and offline + live `$0` study (`docs/validation/research-team-study-2026-12-15.md`,
  keeping `DEFAULT_RESEARCH_MODE = "focused"`).
- Publish live `$0` Collection 011 (`P-H6`, `packaging 26.3`, CPython 3.15.2
  Windows x64) blind-reviewed validation
  (`docs/validation/collection-011-2026-12-15.md`, frozen decision rule met on
  both randomized pairs by both blind reviewers with zero false
  classifier-omission claims; model-reviewed only, default consultation stays
  stored-context-only, `P-H6` retired as exposed) and clarify the request
  envelope's whole-lockfile SHA-256 label in `src/deepr/experts/preparation_context.py`.

## [2.51.22] - 2026-12-15

- Add strict S2 point-in-time historical diff (`diff_historical_evidence`,
  `deepr-historical-diff-v1`, `deepr expert history-diff NAME --from --to`, Web
  v2 `GET /api/experts/<name>/history-diff`) and pre-cutoff provenance-capped
  trust ceilings (`trust_class`, `independent_source_count`, `trust_ceiling`,
  `effective_confidence`) in `src/deepr/experts/historical_evidence.py`, while
  fixing `Belief._independent_source_count()` to skip `attribution:` metadata
  lines.
- Add Pi-style durable conversation branching
  (`src/deepr/experts/conversation/branching.py`, `ConversationBranchManager`,
  `fork_conversation`, `list_branches`), inheriting consumed parent turns,
  tokens, cost, and elapsed time so branching can never widen
  `ConversationBounds` while preserving deterministic `verify_projection()`.
- Expose 4 new `$0` `ToolCategory.SENSITIVE` MCP tools (47 tools total:
  `deepr_expert_history_diff`, `deepr_list_expert_playbooks`,
  `deepr_propose_expert_playbook`, `deepr_fork_expert_conversation`) with
  explicit scope bindings and host-profile verification.
- Add the read-only `$0` **Knowledge Audit** tab (`audit`) to the React
  dashboard (`ExpertProfile`), surfacing Knowledge Lint (`/lint`), S3
  review-gated procedural playbooks (`/playbooks`), and strict S2 point-in-time
  replay and diff (`/history-pack`, `/history-diff`) with Playwright QA
  coverage and rebuilt deterministic `frontend-dist.zip`.
- Publish live `$0` Collection 010 (`P-H5`, `click 8.4.2`, CPython 3.15.2
  Windows x64) blind-reviewed validation
  (`docs/validation/collection-010-2026-12-15.md`, `P-H5` retired as exposed)
  and live `$0` dependability acceptance diagnostic
  (`docs/validation/dependability-acceptance-2026-12-15.md`: contrary evidence,
  weak control, misleading premise, sound premise control, plus live
  `deepr expert lint` and sub-second `deepr expert history-diff` verification).
- Fix the Collection 010 view-layer defects in
  `src/deepr/experts/preparation_context.py` by adding inline Deepr-derived
  labels on `listing_at_observation` and `python_classifiers` and clarifying
  `omitted_source_keys.info.classifiers` as non-Python only when
  `python_classifiers` is present, leaving frozen packet bytes and projection
  SHA-256 hashes unchanged.

## [2.51.21] - 2026-12-14

- Wire 9-section structured episode compaction (`deepr-episode-compaction-v1`)
  into evicted conversation turns while keeping non-evicted prompt payloads and
  hashes byte-identical, and expose 6 new `$0` `ToolCategory.SENSITIVE` MCP
  tools (43 total: `deepr_lint_expert`, `deepr_expert_history_pack`,
  `deepr_compact_expert_conversation`, `deepr_propose_expert_take`,
  `deepr_list_expert_takes`, `deepr_decline_expert_take`), read-only Web v2
  routes (`/api/experts/<name>/lint`, `/api/experts/<name>/history-pack`,
  `/api/experts/<name>/playbooks`), and `next_actions.py` lint-finding hints.
- Add native local Ollama `/api/chat` adapter
  (`src/deepr/backends/local_native_chat.py`) behind `ollama_chat_client()` with
  `options.num_ctx=16384` (`DEEPR_LOCAL_NUM_CTX`) and `think=False` default,
  eliminating Ollama 0.40.21 `/v1/chat/completions` CPU-spill stalls and empty
  thinking-model responses under the shared loopback cloud-disable guard.
- Pass bounded real source passages (header + matched quote window, up to 4,000
  chars) into `ReportAbsorber._check_grounding()` via
  `build_grounding_evidence_context()` and extract `build_extraction_messages()`
  into `src/deepr/experts/report_absorber_candidates.py`.
- Preserve #315 Distillr verification limits on `AbsorbedFinding.verification`
  and `.lineage` without altering `raw_data` across numeric-only clean,
  warning-mode unsupported, no-prose, missing-receipt, digest-mismatch, and
  metadata-only handoffs, and publish live `$0` multi-speaker attribution
  validation (`docs/validation/multi-speaker-attribution-2026-12-14.md`).
- Add S3 review-gated non-executable procedural playbooks
  (`src/deepr/experts/playbooks.py`, `deepr-expert-playbooks-v1`,
  `executes_code: false`, `self_modifying: false`, `draft -> reviewed -> deprecated`
  with append-only revision history), CLI (`deepr expert playbooks`), knowledge
  linter checks, derived linked wiki pages, Web v2 read route, and design doc
  (`docs/design/procedural-playbooks.md`).
- Publish live `$0` Collection 009 (`P-H4`, `attrs 26.1.0`, CPython 3.15.2
  Windows x64) blind-reviewed validation record
  (`docs/validation/collection-009-2026-12-14.md`, zero regressions, `P-H4`
  retired as exposed) and add `pypi-field-semantics-v3` explicitly labeling
  `listing_at_observation` and `python_classifiers` as Deepr-derived projection
  labels rather than raw PyPI API schema fields.

## [2.51.20] - 2026-12-14

- Add protocol-neutral durable expert-conversation takes
  (`deepr.experts.conversation.takes`: propose without dispatch, host
  admit/edit/decline bounded by parent session budget, isolated budget
  exhaustion, restart-safe idempotent `ready_for_review` return posts matching
  settlement, explicit absorb recording a snapshot fork, and concurrent take
  isolation) and deterministic 9-section structured episode compaction
  (`deepr.experts.conversation.compaction`) (#386).
- Add `$0` read-only diff-oriented knowledge linter
  (`deepr.experts.knowledge_linter`, `deepr expert lint`) and strict S2 replay
  CLI (`deepr expert history-pack --as-of`).
- Fix live-validated #315 belief attribution delivery: preserve structured
  `attribution:` refs in `ExpertCouncil._compact_refs()` so consulted absorbed
  beliefs deliver speaker and timestamp metadata to synthesis, and count only
  distinct source origins in `self_model._distinct_source_count()`
  (`docs/validation/held-out-attribution-2026-12-14.md`).
- Add strict point-in-time historical evidence packing
  (`deepr.experts.historical_evidence.pack_historical_evidence`,
  `reconstruct_endpoint_as_of`) reconstructing endpoint claim, confidence,
  status, and evidence strictly from retained revision history at or before
  `observed_until` while marking un-reconstructable legacy endpoints unknown
  and keeping `temporal_edges` intact (#387).
- Register and promote `openai/gpt-6.3-astra` (released 2026-12-11) as the
  explicit flagship alongside `gpt-6.2-sol`, correct Azure Foundry
  `gpt-4o-2024-05-13` retirement to `2027-01-14`, thread provider-scoped pricing
  and lifecycle lookups through settlement and CLI notices, and update
  `scripts/benchmark_models.py` and `scripts/discover_models.py` off retiring
  `gpt-4.1`/`gpt-4.1-mini`/`gpt-5-mini`/`o3` while recording `judge_model` in
  saved benchmark results (#388).
- Add late-2026 research synthesis covering temporal knowledge graphs, agentic
  harnesses, and compiled knowledge systems
  (`docs/research/tkg-harnesses-knowledge-2026-12-14.md`) and align `ROADMAP.md`
  with #386, structured episode compaction, and diff-oriented knowledge linting.
- Fix verified bugs across providers, kernel, security, MCP Tasks, storage,
  CLI, web, and experts:
  - Fix `ResearchOrchestrator._provider_identity` (`provider_key`) and temporal
    tracker lookup by `internal_job_id`; resolve per-job providers in
    `JobPoller` and CLI `research result/cancel/wait`.
  - Fix `AnthropicProvider` cache-rate prefix overbilling, multi-turn Pydantic
    content-block serialization, `cached_input_tokens` settlement, and snapshot
    preservation; align `openrouter_completion` routing policy (`only`,
    `data_collection: deny`, `max_price.request: 0.0`) and omit `temperature`
    for GPT-5/6/o-series models; guard `None` usage/grounding/choices fields in
    Gemini, Grok, and Azure Foundry adapters.
  - Reject `NaN`/non-finite spend and quality scores in `PermissionEnforcer`,
    `admission`, `selection`, and `waterfall`.
  - Restore read-only key presence detection across quarantined env vars in
    `deepr capacity`, `auto_mode`, `deepr init`, `deepr config show --legacy`,
    and web `GET /api/config`.
  - Fix `ContextIndex` SQLite FTS5 corruption on `index_reports(force=True)`
    and `clear()`, `FindingsStore` `min_confidence` pre-slice filtering and
    read locking, `SQLiteQueue` per-connection PRAGMAs and `BEGIN IMMEDIATE`
    transactions, and `openrouter_attended_research` reservation leak on proxy
    rejection.
  - Fix MCP Tasks post-`on_start` `CreateTaskResult`, premature `JobManager`
    cancellation race, pending input cleanup on terminal states/mixed declines,
    live scoped-key revocation rechecks on `subscriptions/listen` streams, and
    SSE drain write timeout.
  - Fix `what_changed` archived claims and future confidence leakage,
    `PositionLedger.as_of` whitespace handling, `_edge_already_applied`
    `(provenance, temporal_context)` pair checks, `assemble_brief` orientation
    filtering, `CorpusStore` locking/self-supersede protection, naive/aware UTC
    normalization, CLI/UI priority alignment with `SQLiteQueue` (`ORDER BY
    priority DESC`), `deepr doctor` local Ollama check name, `deepr interactive`
    model routing/expert listing, web stale cleanup event parity, and demo seed
    model currency.

## [2.51.19] - 2026-12-08

- Adopt the shared `agent-baseline v1` instructions in `AGENTS.md` and add
  `CLAUDE.md` pointing directly to `@AGENTS.md` (#378).
- `deepr providers list` keeps full model IDs and `[DEPRECATED]` markers
  untruncated at any terminal width or when piped, and adds `--json` output
  (#376).
- `deepr init` and `deepr capacity` no longer point at each other when no
  capacity is configured; `init` names OpenRouter as the attended metered
  route, and `capacity` and `doctor` format unknown cloud-disable status as
  `not known yet` instead of `None` (#375).
- Register `gpt-6.2-sol`, `gpt-6.2-astra`, `gemini-4-neon`, and
  `gemini-4-hydrogen`; move OpenAI new-request defaults, preview baseline,
  Azure Foundry deep research default, and `gpt-5`/`o3` successors to
  `gpt-6.2-sol` (explicit flagship `gpt-6.2-astra`); mark `gemini-4-argon`
  deprecated effective 2026-12-15 with successor `gemini-4-carbon` (#377).
- Update frontend `minimatch` override to `11.0.10` to resolve Dependabot
  advisory #78.
- Implement the pinned `2026-07-28` MCP Tasks extension
  (`io.modelcontextprotocol/tasks`) with SQLite-backed durable tasks and
  pending input elicitation, server-derived identity/scope reauthorization,
  idempotent request reconciliation, TTL enforcement, cooperative cancellation
  race safety, Streamable HTTP `Mcp-Name` routing validation, `subscriptions/listen`
  `taskIds`, and offline conformance verification without widening metered
  dispatch or canonical write authority (#367).
- Fix S2 historical evidence packing so `temporal_edges(..., observed_until=...)`
  and `PositionLedger.as_of(...)` match byte-for-byte before and after later
  restatements and revisions while preserving full retrospective history and
  explicitly disclosing legacy unattributed provenance or corroboration links.
- Preserve structured speaker, timestamp, and locator attribution metadata and
  capture verbatim candidate/checker traces (`checker_trace`) across report
  absorption without inflating independent source counts (#315).
- Harden MCP, web dashboard, key quarantine, and local file boundaries:
  - Scope expert argument extraction per tool in `scoped_keys.py`, enforce
    defense-in-depth `expert_allowlist` checks in `explain_route_tool` and
    `_list_skills`, add O(1) prefix lookup for auto-generated scoped keys to
    prevent PBKDF2 scanning DoS, and guard `arguments: null` on `tools/call`.
  - Route MCP HTTP `GET /mcp/health` and `GET /mcp/stream` through async
    rate-limited authentication, bound per-peer auth failure tracking, timeout
    stalled SSE writes, and evict stalled `subscriptions/listen` queues without
    blocking `SubscriptionManager.emit` or `stop()`.
  - Enforce `current_mcp_request_can_access_owner` on all durable task tools,
    reject narrowed allowlists on unscoped MCP tasks, enforce confirmation and
    `unattended_paid_api_scope()` around MCP task callbacks, re-check subscriber
    identity and TTL expiry on task notifications, and clean up hooks and SQLite
    connections cleanly on terminal transitions and shutdown.
  - Expand `METERED_KEY_NAMES` with `AZURE_OPENAI_KEY`, `OPENAI_ADMIN_KEY`,
    `ANTHROPIC_AUTH_TOKEN`, `ANTHROPIC_IDENTITY_TOKEN`,
    `ANTHROPIC_IDENTITY_TOKEN_FILE`, and `ANTHROPIC_PROFILE`, and run
    `quarantine_metered_keys()` on web dashboard, MCP HTTP, and benchmark script
    startup.
  - Reject cross-origin/cross-site CSRF and non-loopback DNS-rebound `Host`
    headers on dashboard HTTP and Socket.IO endpoints, enforce loopback host and
    strict path validation on `/portraits/`, rate-limit `/api/jobs/batch`, and
    validate Socket.IO chat payloads.
  - Reject newline/NUL bytes and symlinks in `upsert_configuration_env_file`,
    tighten pre-existing `.env` file permissions on POSIX, support explicit
    `file_mode` + `O_NOFOLLOW` in `append_jsonl_durable`, and harden
    `profile_store.py` backup suffix, rename collision, and export slug handling.
- Harden core cost bounds, belief/corpus parsing, routing, and worker cleanup:
  - Account for tiered long-context pricing, clamp `max_output_tokens`, and
    reject boolean cost inputs in `report_absorber_costs.py` and
    `research_bounds.py`; enforce grounding-before-contradiction and polarity
    guards in `report_absorber.py`; clear durable reservation identities under
    `_budget_lock` on `reset()`.
  - Normalize UTC timestamps, guard null/non-dict JSON payloads across
    `beliefs.py`, `perspective.py`, `position_ledger.py`, `consult_context.py`,
    `consult_prompt.py`, `belief_snapshot.py`, `belief_edges.py`,
    `corpus_store.py`, and `mutation_audit.py`; fix empty interval `overlaps()`
    in `record_time.py` and omit orphaned source windows when a finding is
    omitted.
  - Normalize provider/model lookup, fix `$0`/`0ms` scoring inversion and
    cooldown remaining math in `provider_router.py`, fix `auto_mode.py` cache
    invalidation, close SQLite connections with `contextlib.closing`, escape
    backslash LIKE patterns, and force terminal cleanup on unconfirmed expired
    worker reconciliations.
- Polish CLI workflows and web dashboard UX/accessibility:
  - Improve `jobs list --status` SQL filtering and `CANCELLED` status display,
    make missing `jobs status`/`get` exit non-zero, fix `costs timeline`
    `/day` and `/week` labels and ASCII bar fallback, enable `expert validate -f -`
    stdin piping, replace outdated CLI hints (`chat expert`, `--plan grok`,
    hardcoded Windows paths, contradictory `web --host` help), and surface
    honest OpenRouter setup and budget messaging.
  - Route non-completed Overview jobs to `/research/:id`, bundle KaTeX CSS for
    math rendering, add keyboard/touch-accessible code copy buttons, strip
    Markdown from Results Library previews, fix terminal elapsed time and
    loading/empty states in Research Live and Expert Perspective, and improve
    focus styles, aria labels, and tap targets across dashboard pages.

## [2.51.18] - 2026-12-03

- `expert retain --kind` carries a declared source kind into the canonical
  corpus on first retention. Identical content returns its existing label.
- A study that receives no answer after a model transport error now records
  the exception type and the failed chunk count. Invalid returned output still
  reports a parse failure. Empty-corpus guidance points to the retention command.
- The quick start explains how to retain a passage with its attribution before
  study. The README and quick start now point to the managed runtime pin.

## [2.51.17] - 2026-12-02

- Distillr staging preserves declared source kinds, keeps discovery previews and
  failed reads separate from supplied passages, and leaves support unassessed.
  A search count no longer reports newly ingested sources (#315).
- The built-in skill inventory describes the topic for search and the optional
  whole-artifact digest and section for a read.
- A file absorption rejection now reports the checker's judgment about the
  supplied evidence. The detail previously claimed independent factual
  refutation even when extraction and checking used the same local model.
- Stored-belief consultation preserves a local report filename containing
  spaces in its compact source references.

## [2.51.16] - 2026-12-02

- Expert consultation reports fetch dates for sources whose passages fit the
  reader packet. A discarded passage can no longer extend the reported span.
- Passage headings preserve the source kind recorded in the retained corpus,
  including a commenter's recommendation (#315).

## [2.51.15] - 2026-12-02

- Modern MCP discovery serves the packaged research skill through skills/list,
  skills/get and resources/read. The wheel and plugin expose identical Markdown
  bytes with a complete digest manifest (#366).
- Build the dashboard on Node 26.14.0 LTS and update Framer Motion to 14.14.0 (#335).
- Update the Google Gen AI SDK to 3.6.1 and preserve the v1beta Developer API
  path, direct transports and one-attempt limit. The lock adds no package (#335).
- Document temporal memory evaluation, a local source-attribution failure and the proposed durable MCP Tasks lifecycle (#315, #367).

## [2.51.14] - 2026-12-02

### Fixed

- Retired xAI coding models leave automatic routing and dashboard and benchmark
  choices. Historical prices remain available. xAI named no successor for
  Grok Build 0.1 in its [November 19 release notes](https://docs.grok.com/developers/release-notes) (#364).
- The Bash installer verifies the managed executable when its directory is
  outside PATH and prints an export command. Equivalent directory spellings
  on PATH preserve manager ownership. Release lookup distinguishes
  GitHub API rate limits, denied requests and connection failures (#356, #365).
- Incomplete local expert formation prints a build command with the selected
  model and limits. Repeating local creation points to the retained profile.
  Expert listings render knowledge status with terminal styling (#354, #355).
- MCP discovery validates the advertised integer range of 1 through 10 before
  searching. A budget refusal reports the actual blocker and points to local
  consultation at $0 (#352, #353).
- The dashboard locks cross-spawn 7.1.2, React Router 8.5.3 and ws 8.23.1
  to address the December dependency audit.

- Record `claude-opus-4-5` sunset 2027-01-22, checked on the Anthropic
  deprecations page on 2026-11-30
  (https://docs.anthropic.com/en/docs/about-claude/model-deprecations).
  Prefix matching covers `claude-opus-4-5-20251101`. The successor is
  `anthropic/claude-opus-5-5`. Explicit requests stay on the requested id
  because Opus 5.5 is priced at $4/$20 and Opus 4.5 at $5/$25. The id stays
  supported until the retirement date. Haiku 4.5 stays undated.

- Build and validate the dashboard with Node.js 24.22.3 LTS and npm 12.2.2.
- Application container builds exclude the dashboard's local npm dependencies and use the packaged dashboard. Dashboard builds use Vite 8.3.8 and TypeScript ESLint 8.73.0.
- Gated MCP tools require trusted local operator configuration. Clients receive an operator handoff when confirmation is required.

- `deepr mcp serve` in stdio mode keeps stdout for JSON-RPC only. The
  startup banner, and a startup interrupt or error, go to stderr. HTTP
  serve banners stay on stdout (#348).
- An MCP tool call looks up the tool and checks arguments before asking
  for confirmation. An unknown name returns `TOOL_NOT_FOUND`. An invalid
  budget or a missing required id returns that validation error. A known
  call that passes those checks still requires confirmation before it
  runs (#349).
- MCP tool errors set `category` from the cause. Not-found codes use
  `not_found`, invalid arguments use `validation`, budget refusals use
  `budget`, and a missing confirmation uses `confirmation`. An unexpected
  tool failure stays `internal`. An explicit category is kept (#350).
- An empty `deepr_tool_search` query, and `deepr_install_skill` for a
  missing expert or skill, return `isError` true with the `error_code`
  envelope. They no longer look like an empty catalog or a completed
  install (#351).

## [2.51.13] - 2026-11-17

Patch release: a consult finding that cites more than one retained
source delivers each selected window, or names the window that did
not fit. One read passage still resolves the citation.

### Fixed

- A consult finding that cites more than one retained source delivers each
  selected window, or names the window that did not fit. One read passage
  still resolves the citation. Source-bundle coverage is separate from that
  label and does not claim the relationship holds (#323).

## [2.51.12] - 2026-11-17

Patch release: a restarted polling worker recovers an interrupted
submission claim without a second submit or a refund. CI keeps each
workflow run until it finishes. The README states that an outside
orchestrator consults without spend, mutation, or workflow authority.

### Fixed

- The consult inventory-discovery regression enters discovery, then
  expires the real consult timeout. A slow Windows startup can no longer
  fail that test before discovery starts.
- A restarted polling worker runs the existing reservation reconciliation
  on every cycle. A processing claim with no provider id stays in place
  during the grace period, then reaches the unresolved outcome. The worker
  does not submit another job or refund that ambiguous hold (#325).

### Changed

- The README states that an outside orchestrator is optional. A fleet-seat
  consultation grants no spend, mutation, or workflow authority, and a listed
  seat consumer is not certified (#321).
- CI no longer cancels an older run when a newer commit is pushed. The
  workflow has no concurrency group, so every commit runs to completion.
  The mutation workflow still serializes on its ref, with
  `cancel-in-progress: false` and `queue: max`, so a pending run waits
  instead of being replaced (#324).

## [2.51.11] - 2026-11-16

Patch release: Gemini 2.5 Pro and Flash record the 2026-12-01 shutdown.
`deepr research --provider anthropic --preview` reports that the provider
is registered, not admitted, and a run without `--preview` refuses before
a provider call.

### Fixed

- `deepr research --provider anthropic --preview` accepts the registered
  provider and reports that it is not admitted. A run without `--preview`
  refuses before any provider call (#329).
- `gemini-2.5-pro` and `gemini-2.5-flash` record the 2026-12-01 shutdown.
  Google routes those requests to `gemini-3.8-flash` and
  `gemini-3.5-flash-lite`. Deepr names that date and does not silently
  substitute either id. `gemini-2.5-flash-lite` stays prior-users-only with
  no shutdown date (#337).

## [2.51.10] - 2026-11-16

Patch release: new-request defaults, allow-lists, advertised choices, and
dashboard research settings use the current model ids. Locked Soup Sieve
is 4.1.1 and the dashboard minimatch override is 11.0.8.

### Changed

- New-request defaults, allow-lists, advertised CLI choices, and dashboard
  research and settings choices use
  `gpt-6.1-sol`, `gpt-6.1-terra`, `gpt-6-luna`, and `gpt-6-astra`; `grok-4.7`;
  `gemini-4-carbon`, `gemini-3.8-flash`, and `gemini-3.5-flash-lite`; and
  `claude-opus-5-5`, `claude-sonnet-5-5`, `claude-haiku-5-5`, and
  `claude-fable-5-2` (#328). GPT-6 is selectable. Historical price rows still
  settle, and recorded shutdown ids are still refused. A saved dashboard
  default outside the four GPT-6 ids is rejected before any other setting
  changes. Embeddings are unchanged.
- Managed CPython is 3.15.2 and maintained uv is 0.13.8. The application
  Python floor is 3.11.5 so the lock can require `soupsieve` 4.1.1
  (GHSA-6655-6qjp-jx7x, GHSA-mmhr-3c5m-f64f, GHSA-7g44-g9rc-x53w,
  GHSA-4j63-6c4x-wfg4). The dashboard lock overrides `minimatch` to 11.0.8
  (GHSA-g3hv-75wg-m249). No new direct dependencies.

### Fixed

- Saved benchmark routing preferences cannot replace a task default with a
  model automatic routing already refuses, including a shut-down id such as
  `o3-deep-research`, or with an unregistered name such as bare `grok-4`.
  A registered selectable id can still override that task when its provider
  key is set. `DEEPR_DEEP_RESEARCH_MODEL` still wins for deep research.
- The GPT-5.6 Sol registry strength no longer calls that row the OpenAI
  task default. The shipped task default remains `gpt-6.1-sol`. The August
  2026 model matrix keeps its original cells and says they record that date.

## [2.51.9] - 2026-11-12

Patch release: the release workflow now publishes releases with the
wheel and SHA256SUMS attached, so the README installer works again
(v2.51.8 shipped without assets).

### Fixed

- The version-tag workflow builds the wheel, sdist, agent plugin archive,
  and `SHA256SUMS`, then creates the GitHub Release in one step with those
  assets and the notes from that version's changelog section. A published
  release cannot take new assets, so the workflow fails and asks for a new
  patch tag instead of uploading.

## [2.51.8] - 2026-11-11

Patch release: a version tag publishes the wheel, sdist, agent plugin
archive, and SHA256SUMS, so the README installer works (#326).
`deepr init --yes` stores an absolute reports path (#327).

### Fixed

- `deepr init --yes` records the default research reports path as an absolute
  `data/reports` directory, so later commands do not follow the working
  folder. An existing `DEEPR_REPORTS_PATH` is left unchanged. Interactive
  init still leaves that path unset when the blank default is accepted.
- A version tag publishes the GitHub Release wheel, sdist, agent plugin
  archive, and `SHA256SUMS`. The installers still stop with a clear error,
  and make no install change, when the latest release has no supported wheel.
- Rechecked Anthropic, OpenAI, xAI, Google, and the pinned OpenRouter routes
  on 2026-11-03. Preview-only candidates now include `gpt-6.1-terra`,
  `gpt-6-sol`, and `claude-haiku-5-5`. Claude Sonnet 5.5 cache hits are
  `$0.10` per million tokens. The OpenRouter `openai/gpt-5.6-sol` cap is the
  observed `$4/$0.40/$20` route, with a `$5` cache-write cap. Retired Grok
  redirects follow the provider pages: non-reasoning fast ids go to
  `grok-4.3`, `grok-code-fast-1` goes to `grok-build-0.1`, and
  `grok-imagine-image-pro` goes to `grok-imagine-image-2.0`. No default,
  spend gate, or deploy allowlist changed. See
  [the currency review](design/provider-currency-2026-10.md).

### Changed

- Updated Playwright to 1.64.1 in the frontend npm lock and the Python
  scrape extra. GitHub's latest release is still 1.64.1. This is a
  currency bump: GHSA-7mvr-c777-76hp affects npm Playwright below 1.55.1,
  and the previous pins were already outside that range. Browser fetch
  stays disabled.

### Documentation

- Clarify persistent domain agents with complementary temporal, conceptual,
  episodic, procedural, identity, and working memory; specify bounded resumable
  research and reviewed learning. Reconcile the roadmap and older harness,
  library, skills, and vision guidance with a primary-source research review.
  ADR 0008 changes architectural direction only; no runtime, capacity, memory
  authority, or demonstrated expertise is added. See the
  [design](design/persistent-expert-agent.md) and
  [research review](research/expert-agent-systems-2026-10-29.md).

- Record a local expert learning workflow trial, including measured experiment
  results, preserved position history, a failed later-evidence revision,
  transfer defects and retained latency failures. Add the reconciliation
  follow-up to the roadmap. No runtime or authority changes; the trial does not
  establish improved expertise. See [the validation record](validation/local-expert-learning-workflow-2026-10-28.md).

## [2.51.7] - 2026-11-03

Patch release: record the Claude Sonnet 4.5 retirement and drop shut-down
models from the reference deploy allowlists.

### Fixed

- Record `claude-sonnet-4-5` sunset 2026-11-30, checked on the Anthropic
  deprecations page on 2026-11-03. Prefix matching covers
  `claude-sonnet-4-5-20250929`. From that date the API returns
  `model_shut_down` for the allowlisted snapshot. The successor is
  `anthropic/claude-sonnet-5-5`. Explicit requests stay on the requested id
  because Sonnet 5.5 is priced at $2/$10 and Sonnet 4.5 at $3/$15. Opus 4.5
  and Haiku 4.5 stay undated: Anthropic lists both as active, with "not
  sooner than" floors.
- The shared deploy allowlist and the AWS, Azure, and GCP reference copies
  now name `gpt-5.6-sol` and `gpt-5.6-terra`. A request that names a recorded
  shut-down id receives `model_shut_down`. A test fails when any allowlist
  entry is already past its recorded sunset. The reference handlers still
  block metered execution before parsing. Their bundles do not install Deepr,
  so the sunset import runs only on the path after that gate.

## [2.51.6] - 2026-11-03

Patch release: upgrade transitive `pyasn1` to 0.6.5. No spend, gate, provider,
or consultation behavior changes.

### Security

- Upgraded locked transitive `pyasn1` from 0.6.4 to 0.6.5. `pip-audit` reports
  four high-severity denial-of-service findings in 0.6.4 BER/CER/DER decoding,
  all fixed in 0.6.5: CVE-2026-119194 (schemaless container tag tracking),
  CVE-2026-119195 (constructed string and indefinite-length ANY),
  CVE-2026-119196 (constructed BIT STRING reassembly), and CVE-2026-119197
  (binary REAL mantissa).
  Callers in this lock are `rsa` 4.7.2 and `pyasn1-modules` 0.4.2; neither
  package version changed. No other third-party locked package changed
  version. The 2026-10-30 `main` CI run audited this lock as clean. On
  2026-11-03 the same 0.6.4 pin fails `pip-audit`. A lock test rejects
  `pyasn1` older than 0.6.5.
- Upgraded locked frontend `follow-redirects` from 1.16.1 to 1.16.2.
  `axios` 1.20.0 requires `^1.16.0`. GHSA-mrwp-f3q8-3g9p (CVE-2026-116689)
  affects 1.16.0 and 1.16.1: a cross-realm `sensitiveHeaders` array is
  discarded, so a custom credential header can follow an attacker-controlled
  cross-origin redirect. The advisory says Axios 1.20.0 normalizes that
  array and the reported case did not reproduce through Axios. The npm
  high audit still fails on 1.16.1, and 1.16.2 is the recorded fix. No
  other frontend package changed version. Moderate `minimatch` findings
  have no published fix and remain below the high audit gate.

## [2.51.5] - 2026-10-28

Patch release: declare the runtime imports a clean install was missing. No
spend, gate, provider or behavior changes beyond making opt-in preparation
importable.

### Fixed

- `packaging` is now a declared runtime dependency (#309). Opt-in preparation
  imports it, but it was never declared, so `deepr expert consult --prepare`
  and the MCP prepared consult tool crashed with `ModuleNotFoundError` on a
  clean public install. This affected v2.51.0 to v2.51.4; the dev environment
  carried it transitively, so the unit suite did not notice. Found by the
  v2.51.4 public install verification.
- `urllib3` (imported directly by pinned HTTP) is declared instead of
  inherited through `requests`, and `werkzeug` is declared in the `web` extra.
  No locked version changes.

### Added

- A unit test that resolves every third-party import in `src/deepr` to its
  installed distribution and requires it to be declared in the core
  dependencies or an extra.

## [2.51.4] - 2026-10-28

Patch release: prepared consultation completes within its output budget, the
prepared view delivers the interpreter evidence it was missing, every
synthesis prompt states the answer date, and brief falsifier instructions are
clarified. No spend, gate or provider changes. Preparation stays opt-in.

### Fixed

- Preparation interpretation no longer restates every planned assumption's
  text and coordinates (#304). It judges assumptions by id (status and
  reason); the service rebinds text and coordinates from the plan and refuses
  missing, unknown, duplicated or restated assumptions. On a held-out case the
  restatement had used about half of the 1,024-token allowance and preparation
  failed closed; the ceiling and fail-closed behavior are unchanged.
- The prepared release projection now carries the release's own
  `Programming Language :: Python` classifiers (field semantics v2; frozen v1
  packets keep their meanings), so an interpreter-support question sees the
  uploader's classifiers, not only `requires_python` (#306).
- `advisory_coverage` renders as a Deepr label outside the source fields, so
  answers do not cite it as part of the PyPI response (#306).
- Stored-only and prepared synthesis prompts state the answer date (UTC), so
  the model does not treat observation and upload dates after its training
  data as future or synthetic (#306).

### Changed

- Brief synthesis instructions ask for a falsifier that observes the documented
  behavior failing (not a revised or contrary document, and not a document as
  an alternative), and for an inferred guarantee class to be marked as
  inference. Prompt clarification only: two held-out model-reviewed replays
  (collections 006 and 008) did not meet their frozen improvement rule and
  showed no regression.

### Validation

- Collections 005 to 008 of the 2026-10-27 diagnostic are recorded in the
  [diagnostic record](validation/advice-representation-2026-10-27.md).
  Collection 007, the first matched preparation OFF/ON pair to complete, was
  judged a regression for preparation by both blind model reviewers; its
  traced delivery causes are the #306 fixes above. No improvement claim is
  made, and default-on preparation remains gated.

## [2.51.3] - 2026-10-28

Patch release: stored context beside preparation, resolvable brief excerpt
keys and stricter lint. No spend, gate or provider changes.

### Fixed

- A prepared view no longer crowds the expert's stored context out of the
  consult synthesis prompt (#299). Prepared synthesis, which is local-only,
  gets a 20,000-character prompt with a 4,000-character floor for stored
  context; a view that would breach the floor is refused before any answer
  call. Prompts without preparation keep the 16,000-character limit.
- Brief synthesis now keys retained excerpts by a corpus sha prefix
  (`corpus:<12 hex>`) instead of prompt-local `S1`, `S2` labels. The model
  copied those labels into saved briefs, where no legend resolves them; found
  by collection 004 of the 2026-10-27 diagnostic.
- A model score list shorter than the candidate links in the scrape link
  filter now falls back to the heuristic filter instead of silently dropping
  the unscored links.

### Changed

- Ruff B905 (explicit `zip` strictness) and UP047 (PEP 695 generics) are now
  enforced for `src/`; each `zip` call was decided individually.

### Documentation

- Recorded collection 003 of the 2026-10-27 advice-representation diagnostic
  (negative control and brief replay on shipped v2.51.2). The negative-control
  pair did not meet the frozen improvement rule, and the brief BEFORE cell was
  stopped by a host low-memory safeguard. Filed #299 (prepared view crowding
  stored evidence out of the synthesis prompt). ROADMAP "Next round" now states
  what is next and why.

## [2.51.2] - 2026-10-27

Patch release: delivery priority and reservation-store robustness. No spend,
dispatch, mutation or default-on authority is added.

### Fixed

- Serialize first-use initialization of the durable research reservation
  store across processes (#296). Concurrent first use could fail SQLite's WAL
  switch with "database is locked" before the busy timeout applied, refusing a
  reservation spuriously (fail-closed; nothing was overcommitted). A local
  repro failed 254 of 300 four-way rounds before the fix and 0 after.
- Keep an expert's positions ahead of uncited reference-library passages when
  the synthesis prompt is tight. Room for every stance that fits is now
  reserved before the first reference passage is placed, not only when the
  first position is reached. Found in the 2026-10-27 diagnostic's collection
  002 dry run: with a prepared layer present, the expert's only position was
  omitted while an uncited passage was delivered. The stored-only notice and
  caveats still come first.

## [2.51.1] - 2026-10-27

Patch release: model lifecycle and evidence representation repairs. No spend,
dispatch, mutation or default-on authority is added. A frozen local
before/after diagnostic is recorded in
[advice-representation-2026-10-27](validation/advice-representation-2026-10-27.md);
it establishes no improvement claim.

### Fixed

- Stop automatic routing from selecting shut-down or retiring models (#292).
  With only an OpenAI key, auto mode and `get_cheapest_model()` returned
  `gpt-4.1-nano`, shut down on 2026-10-23. Retired and retiring direct OpenAI
  rows are now deprecated with dated notices and GPT-5.6 successors; dated
  deprecation entries keep explicit choices unchanged; auto routing, registry
  selectors, saved benchmark rankings and the expert router skip any id with a
  retirement record for its provider (Azure follows Azure's dates) and fail
  closed when nothing current remains. Historical
  prices remain for settlement. See the
  [decision record](design/model-lifecycle-2026-10-27.md).
- Move executable defaults off retired ids: planning, review and research
  fallbacks use `gpt-5.6-sol`, balanced roles `gpt-5.6-terra`, cheap utility
  calls `gpt-5.6-luna`, and the Gemini environment default `gemini-3.8-flash`.
  `prep` and `docs` planner choices add the GPT-5.6 family so they stay
  non-empty after 2026-12-11. Stored configuration values are not migrated.
- The OpenAI and Azure adapters no longer expand bare `o3`/`o4-mini` to a
  shut-down deep-research id with a different price. The Anthropic adapter
  refuses retired `claude-opus-4`, `claude-opus-4-1` and `claude-sonnet-4`,
  their dated snapshots and the `claude-4-opus-legacy` alias instead of
  substituting its default. They have no registry pricing contract, so they
  could not be reserved or settled before this change either. The HTTP API
  refuses allowlisted ids past their recorded shutdown date for the requested
  provider; Azure uses the Azure schedule.
- Learning budgets: focus topics use one focus model in every learner path,
  and the focus-topic estimate and minimum viable learning budget derive from
  its registry cost. GPT-5 family utility, planner and summary calls no longer
  send a non-default temperature or the legacy `max_tokens` parameter.
- Deliver recorded source observation metadata with stored consult evidence.
  Passages, synthesis blocks and CLI/MCP grounds name each source's recorded
  publisher and retained-copy fetch time, or mark them unrecorded, and the
  notice states the stored sources' recorded fetch window and that stored
  research was not re-checked, scoped so it cannot be read as describing
  prepared observations. Contexts captured earlier restore unchanged.
- Show brief synthesis each finding's excerpts that are wholly contained in
  its cited retained sources, as the source's own matched text inside the
  untrusted-content boundary, keyed to a legend of origin, recorded publisher
  and fetch time. Complete findings are admitted first; excerpts only use remaining room
  and every withheld excerpt is recorded in the selection receipt.
- Label brief and consult provenance as origin records rather than publishers,
  with the count of sources that actually record a publisher.
- Clarify brief falsifier and change-lens wording: falsifiers must observe the
  same mechanism under the same scope, tested qualifiers stay attached, and an
  earlier state is stated only when a source states or dates it. These are
  representation repairs for reviewed brief defects, not semantic acceptance;
  see the [2026-10-27 design note](design/evidence-selection-and-delivery.md#source-observation-and-excerpt-representation-repair-2026-10-27).
- Repair how opt-in prepared consultation represents PyPI metadata to the
  answering model. Projections no longer default absent vulnerability or
  project-status fields; they name absent and omitted source keys and state
  fixed field meanings, for example that Requires-Python and wheel tags are
  declared metadata, not runtime tests. Index observations record the listing
  at observation time, including the highest listed version by PEP 440
  ordering. The delivered text says all planned requests returned rather than
  "complete". It adds per-observation provenance headers, readable projections
  and a fixed NOT CHECKED list, and labels preparation model output as
  unreviewed interpretation. Long version listings and duplicate file fields
  are compacted in the delivered view only, with each omission named; the
  frozen packet keeps every value. Earlier packets still verify. This is a
  representation repair for reviewed defects, not semantic acceptance; see the
  [contract note](design/prepared-consultation.md#2026-10-27-representation-repair).
- Retain a terminal failed preparation packet when the preparation model's
  interpretation cites an unknown stored position or observation id. Freezing
  the failure previously raised again and errored the transaction. CLI and MCP
  now report preparation failure without dispatching an answer; the bad
  reference is refused, never aliased.
- Refuse a prepared packet whose delivered view cannot fit the 16,000-character
  synthesis prompt with `prepared_view_exceeds_synthesis_prompt`, retaining a
  failed packet before any answer call instead of reporting a misleading
  question-length error. Projections freeze only a field-semantics version
  and reference target files instead of repeating them, so wheel-heavy
  indexes that earlier code accepted stay under the no-clipping limit. Index
  listings also record the highest final, non-yanked listed version.

## [2.51.0] - 2026-10-25

### Added

- Add experimental opt-in Python preparation through CLI
  `expert consult --prepare-python PATH` and MCP's strict `preparation` object.
  One explicit formed expert uses bounded local model calls and release/index
  PyPI metadata for declared coordinates. Capture, private evidence, packet and
  final delivery are hash-bound; canonical expert state remains unchanged.
  Scoped HTTP identity, owner-only storage and content-free shared receipts
  protect private context. Default consultation remains stored-only. The
  [live record](validation/prepared-consultation-2026-10-25.md) retains one
  failed and one operationally complete trial; independent reviews retain
  material advice defects, so semantic/default qualification remains open.
- Record the model-reviewed October 25 S0 pilot: 48/48 cells answered, with
  no established practical memory benefit, human-calibrated acceptance or
  improved-expertise claim. Preserve reviewer disagreement, unresolved support,
  preparation overhead and earlier negative development trials in the
  [validation record](validation/expert-baseline-2026-10-25.md).

- Add isolated offline preparation support: strict packet contracts, private
  owner-bound operation storage, immutable evidence/projection identities and
  cumulative PyPI acquisition controls with bounded child cleanup. Synthetic
  Windows fixtures exercise permissions and concurrent claims. These helpers
  underpin the opt-in integration above; live-source and useful-advice
  qualification remain gated.

### Fixed

- Keep optional preparation version-parsing imports out of core CLI/MCP schema
  initialization. A genuinely locked core installation without packaging or
  Windows ACL support passes conformance and stdio inventory; explicit
  unsupported preparation refuses before profile, backend or private work.

- Update only the locked virtualenv development dependency from
  21.14.12 to 21.14.13 for GHSA-cx6f-vjhg-g3cc / CVE-2026-115586.
  The [upstream repair](https://virtualenv.pypa.io/en/latest/changelog.html#v21-14-13-2026-10-22)
  prevents delayed Bash prompt expansion of supplied prompt/environment names.
  Add a lock-floor regression through the existing pre-commit dependency seam.
  Existing environments and previously generated activators need an explicit
  refresh/recreation; changing this lock does not remediate installed copies
  or establish exploitation. Frozen S0 runtime inputs remain unchanged.


- Protect and verify empty private atomic files and acquired append locks before
  writing payloads. Assign the actual Windows token user when an elevated
  process creates files owned by its Administrators group, preserving the
  owner/SYSTEM-only permission requirement and legacy atomic-writer defaults.

- Clarify brief and change-lens generation guidance for standing advice,
  forecast eligibility, same-claim falsifiers and source/history scope. Request
  orientation statements once and retain deterministic joining plus legacy
  paragraph fallback. Historical raw outputs remain unchanged. The
  [three-call replay](validation/brief-clarification-2026-10-25.md) has exact
  source/context bindings and six standing positions without forecast apparatus,
  while material semantic defects remain explicit.

- Request native JSON output for rehearsal construction and maintenance while
  preserving prose-capable answers. Refuse length-stopped memory payloads,
  including valid JSON prefixes, while retaining raw returned output, stop
  reasons and known token accounting separately from payload admission.

- Communicate known output token ceilings through shared study prompts and
  checkpoint identity, using actual backend metadata in CLI, formation and
  rehearsal callers. Forward requested pooled limits to each member; retain
  unknown budgets for plan transports and custom or heterogeneous pools. Keep
  complete-response checks, limits, provider eligibility and one-call behavior unchanged.

- Preserve the exception class when brief synthesis fails with an empty error
  message, without copying private exception details into the retained brief.
  Keep the failed brief, study selection and single-attempt behavior unchanged;
  this diagnostic repair does not establish successful local capacity.

- Update only the locked Brotli decoders selected by `ddgs -> httpx[brotli]`:
  Brotli 1.2.1 and brotlicffi 1.2.1.0 address GHSA-9v8h-qqgm-4m35.
  Keep the existing CPython/non-CPython selection and installer trust floors.
- Raise the direct filelock floor to 4.2.4, below 5, after the dependency audit
  found CVE-2026-112940, CVE-2026-112913 and CVE-2026-112907 in locked 3.32.2.
  Preserve the existing FileLock/Timeout API and persistence implementation;
  the [compatibility decision](design/filelock-security-floor.md) records the
  deliberate major-version change. Read-only quota tests no longer assume
  released locks leave a marker file, while still checking reads create none.
- Add lock-selection regressions for both Brotli implementations and filelock,
  plus offline HTTPX compressed-response and malformed-input checks.
  These source changes do not refresh existing user installations or deployed
  images, and do not establish that any installation was exploited.
- Update only transitive development dependency Zod from 4.4.3 to 4.6.7
  after the hosted npm audit reported GHSA-mrhx-c7xc-m3w5. The React Hooks
  lint dependency accepts that release; application dependencies, frontend
  output and audit thresholds are unchanged.
- Repair Windows offline-test fixtures exposed by the full local sweep:
  bound parameter IDs without shrinking pathological inputs, isolate stored
  doctor credentials, preserve native path and actual-file hash semantics,
  tolerate released lock-marker cleanup, and separate asyncio loopback
  self-pipes from blocked external connections. Retain the initial failures
  and add these regressions to the maintained Windows/macOS install matrix.

## [2.50.46] - 2026-10-22

### Fixed

- Repair maintained installer trust after the emSign incident (#283). Pin uv
  0.13.5 throughout CI, mutation and containers; require it for project and
  managed public acquisition. Refuse outdated or unparseable uv without install
  mutations while preserving uninstall and detected ownership.
- Set pip>=26.2.2 in development tooling and regenerate only that dependency in
  the authoritative lock. Keep application certifi>=2026.10.19 unchanged and
  keep pip outside application runtime dependencies.
- Advance the managed default and all container stages to final CPython 3.15.1,
  including repaired ensurepip bundles. Refresh container CA packages and build
  without layer-cache reuse; inspect base pip/ensurepip/vendored roots in
  network-disabled smokes while retaining frozen, non-root application checks.
- Recreate maintained native and floor environments with patched tools. Retain
  the warm-cache failure, old bundle inspection and regression evidence; document
  explicit repair for existing user environments and deployed images. No TLS,
  spend, provider, write or semantic acceptance boundary is widened.

See the [validation and limits](validation/toolchain-trust-repair-2026-10-22.md).

## [2.50.45] - 2026-10-22

### Fixed

- New four-arm rehearsal runs bind the complete installed Deepr Python source
  inventory, Python/runtime and dependency versions, and checkout lock/metadata
  when present. Historical nine-module receipts remain unchanged; older runs
  stay inspectable but cannot silently resume under the stronger contract.
- Resume refuses identity changes before local runtime probes or warm-up.
  Workers verify the frozen identity before model construction, and a missing
  or mismatched worker receipt cannot admit a checkpoint. Identity drift and
  unreadable source remain explicit integrity failures even after restoration.
- Mixed-outcome offline validation joins existing summary, blinded assignment
  and label bindings without losing failed/blocked cells, truncation or unknown
  usage. Strict workbook v1 continues to refuse absent answers; no new evaluator
  or fabricated semantic score is introduced. S0 remains unaccepted.

### Validation

- Offline unit suite: 13,693 passed, 22 skipped, with 85.73% combined
  statement/branch coverage and the independent coverage gate passing. Strict
  checks pass for 298 files on Python 3.11 and 3.15; both dependency audits and
  repository gates pass. The original 48-cell diagnostic remains readable and
  refuses resume without changing its metadata or opening its private key.
  No new semantic collection or paid provider API call was performed.

### Planning

- Review the next S0/S1 increments against current GitHub security inventory,
  primary research and execution seams. Specify failure-preserving reporting,
  complete generation identity, prospective replacement review, dependency
  maintenance and caller-scoped preparation boundaries. No runtime capability,
  experiment acceptance or GitHub security setting changes in this plan.

## [2.50.44] - 2026-10-21

Compatible evidence-delivery and diagnostic-review repairs. The bounded
comparison is complete as evaluated/rejected; no answer-quality promotion.
Release and issue acceptance records carry exact-main CI and public installation.

### Fixed

- Replace the literal consult word-cap parser's flagged unbounded whitespace
  regex with a fixed directive match and explicit sentence-boundary checks.
  Supported syntax, draft retention and call limits remain unchanged.
- Fix the 2026-10-21 release-audit finding by updating development
  `virtualenv` 21.14.5 to 21.14.12 and its required `packaging` floor from
  26.2 to 26.3. The upstream patch covers CVE-2026-113725 and related
  activator fixes. Other locked packages remain unchanged.
- Brief synthesis admits complete finding units under its declared total prompt
  character ceiling, retains content hashes and omission reasons, and refuses
  unusable framing before dispatch. It preserves the full study for drill-down.
- Consults retain an overlong draft and its accounting as `ResponseWordLimit`
  when a supported literal final word-cap directive is exceeded. CLI, MCP and
  A2A expose the additive form receipt. No clipping, retry or extra synthesis
  call is introduced. Form compliance does not establish answer quality.
- Ordinary non-forecast advice no longer receives an invented missing-likelihood
  scoring warning. Explicit prediction registration keeps its separate scoring
  requirements.
- Correction-diagnostic review packets include complete retained source worlds
  and bind case, rubric and runtime-note inventories. Explicit LF output keeps
  artifact hashes stable on Windows. Generation recipes also bind the council
  and native diagnostic paths; historical inspection retains the original pin.

### Validation

- The bounded correction-survival measurement retains defective original cases,
  corrected prospective inputs, complete attempt accounting and blinded review.
  Its report separates delivery gaps from reading errors and makes no causal
  memory-benefit, default embedding or S0 claim.
- The #258 comparison is complete as evaluated/rejected; #259 is a completed
  bounded measurement without a memory-benefit claim. V6 lost a known-warning
  source; V7/V8 left material
  requested-form failures despite some source-fidelity gains. A separate
  four-call placement pilot returned two 119-word trailing answers and two
  199-word leading failures, with both reviewers uncertain on both pairs.
  Reject the placement and uncommitted V6-V8 consult candidates; retain the
  shipped dependency packer and committed compatible repairs. All failed
  trials remain evidence, with 208 total native attempts at `$0` direct provider
  API cost and unknown review-service usage/cost. Word adherence, brief judgment
  metadata and S0 remain active. See the
  [original record](validation/evidence-review-2026-10-20.md) and
  [follow-up](validation/evidence-followup-2026-10-21.md).

## [2.50.43] - 2026-10-20

Compatible evidence-review, admission, accounting and interface repairs, with
patched dependencies. Semantic answer review and the S0 baseline remain open.

### Fixed

- Keep completed correction diagnostics reviewable after recipe-code updates
  through an explicit historical recipe pin and the read-only
  `correction-survival-report` command. All completion and artifact checks
  remain mandatory; reports preserve original identity and show the current
  recipe comparison without rewriting retained runs or qualifying answers
  (#275).

- Require Certifi's repaired trust store for installed wheel upgrades as well
  as locked environments. Update Certifi to 2026.10.19, follow-redirects to
  1.16.1 and Vite to 8.1.6 for the newly reported dependency advisories,
  retaining TLS verification and the existing audit gates (#277).

- Remove the Research Studio banner that recommended adding an OpenAI key
  before submitting while dashboard dispatch is unavailable. Drafts, cost
  estimates and blocked submission remain intact with missing or present keys,
  funded accounting and unknown money state (#278).

- Disclose failed rehearsal workers and calls with unknown token usage in JSON
  and the final CLI summary. Token values are explicitly reported worker
  subtotals, with warm-up kept separate; missing counters and legacy absence
  cannot masquerade as observed zero usage (#273).

- Require an explicit SAME verdict for every report-absorption merge, including
  near-identical wording. Disabled, unavailable or malformed verification keeps
  claims separate. The commit boundary checks the exact verified target under
  the store lock before combining claims and provenance (#271).

- Bind local embedding query/document routing and later rankings to one
  attested digest, resolved profile and vector dimension. A changed identity
  falls back to lexical routing. Correction-survival attempts retain canonical
  local embedding receipt references, configured/effective routes, unknown
  usage and separate routing, answer and total-attempt latency (#259).

### Documentation

- Point roadmap contribution steps to the canonical operating manual and its
  source-scoped checks, preserving unrelated fixture bytes.

- Archive the byte-preserved replacement rehearsal protocol and dated
  48-answer local diagnostic, retaining its maintenance timeout, unknown
  usage and native accounting audit. The unlabelled exploratory packet is
  retained locally with its key withheld. This closes #263's execution
  choice, not S0 or semantic acceptance.

- Require an issue-level acceptance and verification comment before manual or
  PR-triggered closure, preserving unmet criteria and the existing roadmap and
  verification gates (#268).

## [2.50.42] - 2026-10-19

Opt-in local retrieval routing and local diagnostic answers, retaining the
existing execution, spend and knowledge-write boundaries. Answer quality is
unreviewed.

### Added

- **Optional local embedding routing for consult findings** (#264).
  `deepr config set consult.embedding_model MODEL` fuses literal overlap with
  local embedding similarity when consult offers study findings, so evidence
  phrased differently from the question is not crowded out by on-topic noise.
  Off by default, `$0`, disclosed in the packet, lexical fallback on any
  failure. On the correction-survival diagnostic with 60 distractors it
  recovered the one retrieval miss with both installed embedding models and
  changed nothing without distractors. See
  [the design note](design/consult-embedding-routing.md).
- **Local answers for the correction-survival diagnostic** (#259).
  `--local-model MODEL [--model-digest DIGEST]` answers each case through the
  production consult system prompt and local dispatch, pinned to the model
  digest and recorded per call. The first run on `qwen3.8:27b` completed all
  36 attempts at `$0`; the answers await blinded review. `--embedding-model`
  routes its production arm the same way. See
  [the record](validation/correction-survival-2026-10-19.md).

## [2.50.41] - 2026-10-19

Evidence-delivery repairs and a new zero-cost diagnostic, retaining the
existing execution, spend and knowledge-write boundaries. Semantic effects are
untested; S0 and accountable review remain open.

### Added

- **Correction survival diagnostic** (`deepr eval correction-survival`, #259).
  A frozen, hashed case set of eleven correction, premise, history,
  disagreement, missing-evidence and repetition cases over three dated
  synthetic worlds. Each case runs the production study, brief, retrieval and
  packing path beside an oracle packet and a fresh source read under one
  prompt bound, and records per-obligation stage receipts so a lost correction
  can be traced to the stage that dropped it. Answers are a fixed mock at `$0`;
  answer use stays unreviewed until a blinded label is bound to the exact
  answer hash. With 60 distractor sources it localized one retrieval miss on a
  near-match version question. See
  [the design note](design/correction-survival-diagnostic.md) and
  [the first runs](validation/correction-survival-2026-10-19.md).

### Fixed

- **Brief synthesis no longer drops whole lenses at its finding cap.** It took
  the first 120 findings in lens order, so a large study could reach synthesis
  without a single contention finding while the prompt still counted them all.
  Findings are now chosen whole, one lens at a time; long fields are cut at a
  boundary and marked as shortened; citations to unshown findings are dropped;
  and the brief records presented, omitted and shortened finding ids with the
  prompt hash (`synthesis_input`). See
  [the design note](design/evidence-selection-and-delivery.md).

- **Consult keeps each position with its own cited evidence.** Positions and
  findings were interleaved by list index, so a stance could keep a neighbour's
  evidence while its own was dropped without notice. Each position is now
  followed by the findings it cites; room for every stance is reserved before
  evidence fills the rest; a stance whose evidence does not fit says which
  finding ids are missing; and the omission notice always fits its reserve. The
  consult artifact records a per-position delivery manifest
  (`context_delivery.delivery_manifest`) and the CLI names partial support.

## [2.50.40] - 2026-10-18

Correctness and local-run repairs, retaining the existing execution, spend and
knowledge-write boundaries. Consult length adherence is improved, not resolved;
S0 and accountable semantic review remain open.

### Fixed

- **Local fit no longer overstates hybrid and MoE models.** The KV-cache
  estimate now uses each installed model's Ollama attention metadata (layers
  that keep a cache, KV heads and head size) with a 2x margin, and never
  exceeds the previous per-parameter estimate. `qwen3.6:35b` at 64K context
  drops from about 38 GB of estimated KV to 2.7 GB, so study no longer skips it
  for a smaller model on a card where it fits.

- **Consult honors a requested length more often.** A length, format or scope
  in the question now outranks the default 700-word synthesis cap and the
  caveat elements, and a question up to 1,000 characters is restated after the
  evidence (longer ones are referenced so they do not use the bound twice). On the
  retained local fixture, four runs moved from 190-243 words to 72-169 for a
  100-word request; adherence is improved, not resolved. See
  [validation](validation/consult-requested-length-2026-10-18.md).

- **Research phase handoffs no longer call contrast phrases contradictions.**
  Sentences matched by "in contrast" or "on the other hand" are quoted as
  `contrast_markers` under "Contrasting Statements to Examine", with a note
  that they are phrase matches to check. A lexical match now routes context
  instead of labeling a conflict.

- **Long local runs are no longer silent.** Interactive `expert consult`,
  `expert absorb` and `expert sync` report the current phase, elapsed time,
  trace or loop-run id and a Ctrl+C reminder on stderr every 30 seconds, and
  say how long a run took when it is cancelled. Short runs, stdout and JSON
  output are unchanged; local timeouts are not shortened.

- **Concurrent expert writes no longer lose beliefs.** Absorb, sync,
  graph-commit apply and other writers could rewrite the belief snapshot from a
  stale copy, dropping another process's beliefs and sometimes leaving the
  store unreadable. Each belief mutation now runs in one cross-process
  transaction that reloads current state first and refuses to overwrite a
  snapshot it has not seen; graph-commit apply validates and writes inside
  that transaction, and a failed mutation rolls memory back to the last
  commit. A legacy contradiction-list migration that could drop the change
  window on first load is also fixed, and it defers instead of failing when
  another process writes during load. See
  [design](design/belief-store-write-transactions.md).

## [2.50.39] - 2026-10-18

Complete interface repairs (#230, #234, #235 and #236), retaining the existing
execution, spend and knowledge-write boundaries. Validation records distinguish
local verification, exact CI and public installer acceptance from S0 and
expert-quality review.

### Fixed

- Optional Brim workflow poses make active study/build/consult progress visible
  without changing execution or evidence. One palette renderer supplies block
  and ASCII forms, explicit state words and opt-outs. Idle starts no timer;
  active motion stops with work and stays at most four frames per second.
  Shared effects now honor screen-reader settings. Literal, padding-aware menu
  keys remain readable at 60/80/100 columns. See [design](design/optional-companion.md)
  and [validation](validation/optional-companion-2026-10-18.md).

- **Startup and narrow terminals** use the owning dashboard mark and terminal
  palette, with one bounded synchronized reveal and accessible static fallbacks.
  Root help, capacity and offline doctor fit 60/100 columns; complete next
  commands stay intact and consult examples retain separate lines.
- Repair production dashboard theme initialization and self-hosted fonts under
  the unchanged CSP. Capture all 12 routes in light/dark against an isolated
  zero-cost backend in CI, retaining browser failures and screenshots. See
  [validation](validation/dashboard-themes-2026-10-18.md). The 2026-10-18 isolation review
  also repairs inherited proxy routing in parent health reads; the failing
  synthetic-proxy trial and direct-loopback regression are retained.

- Command rendering uses one semantic palette map with default-foreground
  body/provenance, palette-based effects, explicit status words, neutral passing
  fleet grades and complete `Next:` / `Also:` command guidance (#230). Doctor,
  capacity and costs doctor share aligned diagnostic labels. Piped output stays
  plain; implicit Rich path/number highlighting is disabled. Source/response
  records, evidence labels, budget enforcement and eligibility are unchanged.
  See [design](design/terminal-roles.md) and
  [validation](validation/terminal-roles-2026-10-18.md).

## [2.50.38] - 2026-10-18

Align maintained runtime support and installation (#225).
See [design](design/maintained-runtime-support.md) and
[validation](validation/maintained-runtimes-2026-10-18.md).

### Fixed

- Support ordinary CPython 3.11 through 3.15; use 3.15 for development,
  managed uv installation, self-upgrade and single-version CI. Pipx retains
  its owner and supported base interpreter, refusing retired or prerelease
  runtimes before mutation. The deployment helper package agrees with the floor.
- Equivalent type aliases and one shared Windows mount-point tag check preserve
  OKF no-follow publication, inventory and cleanup on Python 3.11. Plugin
  validation shares the same tag probe and still refuses root/nested junctions
  when the newer Path API is absent; probe errors remain fail-closed.
- All five Python minors have blocking core/full-suite checks. Windows and macOS
  check native entry points and isolated core wheels at the floor and default;
  all three digest-pinned 3.15-slim containers build and run offline smoke checks.
- Node uses 24.22.0 LTS, engines require 24+, and setup-uv uses pinned v10.3.0
  with uv 0.13.0 and final 3.15.0. Compatible native lock updates supply 3.15
  wheels; the full HTTP image compiles source-only extras in a separate stage.
  The plugin builds a frozen, hashed wheelhouse before offline checks. Pip-api 0.0.35
  repairs the audit tool's removed-standard-library import on Python 3.15.
- Core installation and repair on Windows 3.15 no longer require a compiler
  for PyYAML's optional accelerator. Managed setup, upgrade and frozen uv builds
  select its supported pure-Python source build; explicit operator choices and
  canonical safe parsing remain intact. Clean-wheel checks use a fresh cache.
- Strict typing checks both the real frozen 3.11 dependency branch and the
  promoted runtime, retaining imported dependency types and existing strictness.


## [2.50.37] - 2026-10-18

Repair explicit local embedding input contracts (#216).
See [design](design/local-embedding-profiles.md) and
[comparison](validation/local-embedding-profiles-2026-10-18.md).

### Fixed

- Local embeddings accept explicit query/document profiles for Nomic and
  EmbeddingGemma 2. Gemma supports matching truncated/normalized dimensions.
  Unknown models and existing defaults keep raw input.
- Vector records bind a versioned profile. Profile/dimension changes require
  refresh, mixed dimensions cannot qualify an index, and routing evidence
  cannot relabel its embedding contract. Canonical beliefs remain unchanged.
- Refresh, recall and recall evaluation expose matching options. Native local
  embedding calls require current cloud/model proof and durable `$0` intent,
  dispatch and terminal events, with no metered fallback or automatic download.
- A frozen published-label subset comparison retains sources, models, inputs,
  vectors and 108 accounted attempts. Nomic prefixes did not improve the tested
  subset, so defaults stay unchanged. No expertise or S0 claim is promoted.

## [2.50.36] - 2026-10-18

Repair the retained native local consult ledger finding.
See [design](design/native-local-attempt-accounting.md).

### Fixed

- Shared native Ollama completion records durable, content-free `$0` intent,
  dispatch and terminal receipts. Refused requests, failed responses and
  cancellation retain their status; a missing terminal event stays uncertain.
- Persistence failure prevents dispatch before its marker or surfaces an
  accounting error after transport. No prompt, answer or raw exception text
  enters the ledger. Per-attempt digest binding cannot reuse an earlier proof.
- Rehearsal workers and warm-up use the shared recorder. Idempotent mirroring
  preserves lifecycle events without a second attempt writer; legacy retained
  trials still reconcile. Read-only capacity preflight writes no ledger.

## [2.50.35] - 2026-10-18

Compatible completion of read-only experience inspection (#228).
See [design](design/decision-review.md) and
[validation](validation/decision-review-2026-10-18.md).

### Fixed

- Experience offers a decision-review drill-down selected by an exact outcome
  or decision ID. Dated Markdown and JSON preserve original answers, delivered
  prompt receipts, recorded source context and later operator observations.
- Superseded observations and their original trace links remain visible.
  Missing, duplicate, wrong-expert and unknown-roster traces never yield a
  guessed answer. Legacy evidence stays unavailable.
- Explicit comparison retains both questions and environments and shows only
  mechanical input changes. No advice supersession, applicability, improvement
  or semantic quality is inferred; review prompts remain unreviewed.
- Outcome-command profile inspection no longer creates expert directories or
  persists legacy migrations. Review uses existing stores and writes no files.

## [2.50.34] - 2026-10-18

Compatible first-run and derived-record corrections (#224).
See [design](design/first-run-record-clarity.md) and
[validation](validation/first-run-record-clarity-2026-10-18.md).

### Fixed

- Quick Start leads with managed release installation and describes verified
  chunk reuse. Source development points to the locked environment procedure.
- Noninteractive `init` explains `--yes` before creating config. Key prompts
  use consistent grammar; interactive key handling and budget controls remain.
- Doctor and configuration views display resolved absolute storage paths
  without changing configured roots or creating directories.
- Formation review links include only files produced by that operation.
  No-discovery and interrupted runs explicitly mark absent records.
- Currentness notes preserve recorded run history. Matched study/brief notes
  are deduplicated by exact text; older or unbound brief notes remain in a
  separate section. A new renderer version preserves previously generated
  views. No note is interpreted as resolved, and canonical history is unchanged.

## [2.50.33] - 2026-10-18

Compatible model lifecycle and setup corrections. No model promotion or new
spend authority. See [design](design/model-lifecycle-presentation.md).

### Fixed

- CLI choices and the web allowlist omit shut-down deep-research models.
  Explicit historical CLI IDs still receive the provider notice. GPT-5 alias
  and snapshot deadlines are visible without implicit migration (#231).
- Provider help and the root preview example derive from retained defaults
  and the reviewed candidate registry. Candidate models stay preview-only.
- Stable Gemini 2.5 contracts carry dated prior-user access metadata separately
  from deprecation. Doctor, provider inventory and explicit selection explain
  the restriction. Automatic selection and dispatch still exclude unverified
  access; exact identities, explicit write-free price previews and historical
  settlement are retained (#217).
- Local setup names Qwen3.8 27B and its 18 GB download, checks the existing
  context-memory estimator, and declines to suggest a download when fit is
  unknown or insufficient. No generation or download occurs during setup.

## [2.50.32] - 2026-10-17

Compatible CLI inspection repairs. No spend, tool or learning authority changes.

### Fixed

- Research previews explain disabled web search consistently in human and JSON
  output, and help describes the default posture. Existing execution and spend
  gates are unchanged (#237).
- Capacity reads create no directories or quota locks. Partial final records
  refuse inspection; complete legacy records remain readable. Writers retain
  locked durable appends. The startup marker uses per-user state (#232).
- Doctor and expert inventory expose JSON from the same stored inspection data
  as their human views. Doctor separates capacity proof from generation, moves
  progress to stderr and offers optional details with `--all`. Consultation
  pre-result refusals retain exit codes with machine-readable error codes,
  categories, retryability and hints (#233).

## [2.50.31] - 2026-10-17

Compatible expert evidence and first-build corrections. S0 remains open;
spend authority, automatic learning and metered dispatch remain unchanged.

### Fixed

- New brief statements record whether they draw on studied findings, broader
  knowledge or reasoning. Legacy prose stays explicitly unattributed. Reading
  and synthesis preserve these labels, and stale study identities cannot link
  positional finding ids into another study (#221).
- Knowledge pages and notebooks show recorded excerpts. Linked pages distinguish
  literal matches, unmatched text and unavailable source bytes; position pages
  expose recorded support labels and counts without implying calibrated truth.
  Renderer versions participate in immutable view identity (#220).
- Terminal consult preserves the complete answer and always exposes Grounds,
  Support, Currency and Pushback, with absent data, prompt omissions and model
  truncation disclosed. Piped Markdown renders without formatting markers, and
  the view uses the saved payload without changing it (#229).
- Failed first-build studies report their actual model and anchored finding
  counts in status and health. Next and retain prioritize rebuilding an unformed
  local expert. Successful formation model selection reaches CLI, MCP and A2A
  while the published artifacts still match, below an explicit override.
  A consult with no usable perspective returns nonzero (#223).


## [2.50.30] - 2026-10-17

Documentation. The roadmap names the next round at the top. Runtime behavior, cost gates, metered dispatch limits, and automatic learning stay unchanged. S0 through S4 stay open. This release does not claim that a maintained expert judges better than a fresh read.

### Changed

- The pickup order is the remaining half of #221, then #220 on the same pages, #229 in the terminal answer, #223 before any baseline, and v2.51 as the S0 evidence gate.
- Later issues and the polish cluster stay listed there so the next session can leave them.

## [2.50.29] - 2026-10-17

Compatible consult delivery correction. Coverage no longer treats a citation id as a retained passage. Local synthesis uses the native Ollama context window. Dissent delivery is structural. Cost gates, metered dispatch limits, and automatic learning stay unchanged. This release does not run S0 and does not claim that a maintained expert judges better than a fresh read.

### Changed

- A position is grounded only when the brief's study fingerprint matches the loaded study, every cited finding exists and has a grounded anchor, and a retained passage was read for each citation. A missing fingerprint, a reused id, a missing finding, an unanchored finding, or an unread passage stays partial.
- New briefs store that fingerprint. Older briefs stay unbound until they are rebuilt.
- Local consult synthesis calls the native Ollama chat API with the selected model, `num_ctx` 16384, `think: false`, and the existing output cap. It does not switch models or drop evidence to fit the 4096-token default. Plan-quota synthesis stays on the OpenAI-compatible shape. Metered synthesis still fails before dispatch.
- Blocks that do not fit the synthesis prompt are named in the omission line, including a block skipped ahead of a later block that does fit.
- Live items, unknowns, and recorded dissent reach the synthesis prompt or are named when omitted. Exact placeholder tokens (`false`, `no`, `none`, `n/a`, `na`, `null`, `nil`) are empty form values.
- `dissent_preserved` is true only when every recorded caveat is in the delivered prompt, or when none was recorded and synthesis completed, truncated, or was skipped. It is false when synthesis did not deliver the prompt or a caveat was omitted. `reviewed_preservation` stays `unassessed`.

## [2.50.28] - 2026-10-17

Compatible currency inspection and Gemini lineup correction. The new writes are operator CLI admissions with `--yes`. MCP, schedules, and consult do not gain them. Consult stays stored-only. Cost gates, metered dispatch limits, and automatic learning stay unchanged. This release does not claim that a maintained expert judges better than a fresh read.

### Added

- `deepr expert currency` reports world-time status from the live belief store and the event log without writing or calling a model. A missing end is unknown. Decay is reported as a rank.
- `deepr expert close-claim --yes` records an observed or source-resolved end and keeps the previous claim in the archival snapshot.
- `deepr expert affirm-claim --yes` marks one live claim in force without moving confidence or the decay clock.

### Changed

- Selectable Gemini models are gemini-4-argon, gemini-3.8-flash, and gemini-3.5-flash-lite. The aliases gemini-pro, gemini-flash, and gemini-flash-lite follow that lineup.
- Gemini Deep Research uses deep-research-max-preview-04-2026. deep-research-pro-preview-12-2025 shuts down on 2026-10-23. Managed Deep Research stays gated.
- Registry estimates use Gemini 4 Argon's December 1, 2026 caps ($4/$20 per million tokens, cached input $0.20) and Gemini 3.8 Flash's January 1, 2027 caps ($1.50/$7.50, cached input $0.15). The Deep Research planning reserve is $5.
- Older Gemini ids still price historical usage. New research and provider submission refuse them and name the successor. Explicit retired OpenAI ids still validate.

## [2.50.27] - 2026-10-13

Compatible research-model migration. Cost gates, the reserved 128k built-in web-search ceiling, and metered dispatch limits stay unchanged.

### Changed

- The default deep-research model is gpt-5.6-sol. o3-deep-research and o4-mini-deep-research sunset on 2026-07-23 and name gpt-5.6-sol as the successor. o4-mini sunsets on 2026-10-23 and names gpt-5.6-terra as the successor.
- An explicit retired model id still validates, warns, and keeps its historical wire id.
- Built-in web search stays off for OpenAI and Azure when the model's context window is larger than the reserved 128k input ceiling. The in-memory web-search default is off.

## [2.50.26] - 2026-10-11

Compatible core-install dependency correction after actual public validation of
v2.50.25 exposed a missing canonical YAML module on Python 3.13. Published
v2.50.25 tag and asset bytes remain unchanged.

### Fixed

- Core installations on Python 3.13 declare canonical PyYAML, matching the
  existing safe configuration and frontmatter imports. The core-install CI
  check now covers all three supported stable Python minors and exercises
  real MCP conformance and YAML loading without development or full extras.

## [2.50.25] - 2026-10-11

Compatible setup, local recovery, execution-refusal and packaging repairs.
Existing cost and dispatch boundaries remain unchanged; this release does not
qualify general expert guidance or detached execution.

### Fixed

- Local formation saves each successful study chunk before further inference,
  validates its effective source/prompt/model contract on retry, and reuses
  matching inspectable acquisition. Explicit local time limits can reach six
  hours, with a bounded corpus-size option and measured advisory progress/ETA.
  Remaining-call and deadline counters refresh with each saved operation,
  including final brief completion and resumed builds.
  The model-call ceiling stays unchanged. AMD occupancy/VRAM and Intel device
  visibility no longer depend on NVIDIA tools; connected doctor can report
  Ollama GPU residency. Detached execution remains unavailable.
- First-run configuration distinguishes requested/effective budgets and policy
  reasons, workflow routes and compatibility defaults. Numeric budget changes
  do not authorize providers. Help includes the attended OpenRouter exception
  and preserves init example lines. Doctor separates required, advisory,
  optional and unverified checks, using read-only stored/quarantined credential
  presence and warning only for configured providers.
- CLI, MCP and A2A local consults for one named expert honor its recorded local
  model after explicit operation overrides, ahead of the global environment
  default. Selection stays inside the transaction deadline, reports provenance,
  and does not migrate profiles or substitute an unavailable pinned model.
- Release installers preserve uv/pipx ownership across install, repair, upgrade
  and uninstall, prefer managed CPython 3.13 for fresh uv installs, and explicitly
  select a stable supported interpreter for pipx. They refuse conflicting or
  unmanaged copies and do not bootstrap pip into a user/system environment.
  Existing pipx environments are checked before package changes; unsupported
  or unverifiable interpreters get explicit reinstall guidance instead of a
  force update that leaves the interpreter unchanged. Supported environments
  retain their own base interpreter through updates and repair.
- Company scrape-only failures return nonzero with the existing JSON/stderr
  operation result and need no provider construction. Auto-routing without keys
  returns an actionable refusal, and batch previews render default human output
  and valid JSON without dispatch.

- Local expert formation checks owned Ollama capacity before source retention
  or discovery and reports persistent-cloud configuration refusals directly.
  Refused studies stop, retain completed lenses and chunks, and return nonzero.
  A later capacity refusal also stops cleanup unload requests.
  Init, capacity inventory and connected doctor expose cloud/model evidence;
  offline doctor explicitly leaves it unchecked. Setup guidance distinguishes
  the daemon user's home and service restart from interactive installations.

- Research execution refusals now exit nonzero with actionable stderr or the
  versioned JSON operation result, including missing credentials, invalid input,
  and unconfirmed budgets. Preview and execution keep the same resolved route.
  Keyless preview remains available; attended OpenRouter requires a terminal and
  confirmation and refuses JSON, quiet, `-y`, and noninteractive execution.
- Installed CLI initialization and configuration updates share the per-user
  `.env` or explicit `DEEPR_ENV_FILE`. Project setup uses `init --local-env`;
  ambient files are not discovered. Chosen data paths remain stable across
  folders, dotenv quoting and unrelated comments survive updates, and settings
  inspection and doctor report file/variable origins without exposing secrets.
  HTTP app imports share the one-shot loader and cannot restore quarantined keys.
  Selected and fallback files stay bound across directory and selector changes.
  OpenRouter credential lookup shares that selection and quoted-value parser,
  without discovering ambient project files or changing account controls.

- Generic knowledge absorption accepts scalar response items instead of
  crashing. Skill names handle empty input and Windows device names, and
  conversation storage rejects invalid busy timeouts before opening a database.
- Scraping confines company and project names to safe output filenames,
  filters links to HTTP(S), and delimits scraped text through the existing
  untrusted-content boundary. Prompt delimiters do not guarantee injection
  resistance.
- Webhook setup uses the shared loopback-address check; requests still require
  a signing secret. Tunnel cleanup catches expected process errors. Lookup-ID
  hashes explicitly declare nonsecurity use, and SQL values remain bound
  parameters. The security-lint baseline decreases from 52 to 48 findings.

### Security

- Disabled Werkzeug's executable browser debugger in the API module,
  dashboard module, and `deepr web` launcher. Explicit debug mode and automatic
  reload remain available under the existing authentication and bind controls.

## [2.50.24] - 2026-10-09

Security hardening across A2A, MCP scoped keys, transport concurrency, dashboard auth, and scraping logs.
Addresses security tracking issues 20 through 27.

### Security

- A2A slow-header parsing and connection exhaustion defense: bounded concurrent connections
  with an internal semaphore, enforced an aggregate 10.0s header phase deadline, capped header line
  count at 64, and limited cumulative header size to 16 KiB. Returns 431 Request Header Fields Too Large
  and 503 Service Unavailable when saturated.
- MCP subscriptions and SSE streams retained-resource bounds: added global (1024) and per-owner (64)
  subscription quotas in SubscriptionManager, deduplicated identical subscriptions for the same owner,
  bounded legacy SSE stream queues to 1024 entries, and required listen-slot acquisition before serving
  the legacy /stream endpoint.
- Expert-scoped MCP key route isolation: route explanation now accepts and filters by allowed experts,
  injecting the key's allowed experts and denying queries targeting experts outside the allowlist.
- MCP scoped-key verification concurrency and DoS mitigation: HTTP POST requests now reserve concurrency
  slots before authentication, PBKDF2 hash verification runs asynchronously off the event loop throttled
  by a concurrency semaphore with per-peer failure rate limiting, keys use prefix indexing for candidate
  lookup, verification executes outside the mutation lock, last_used_at writes are coalesced to at most
  once per 60 seconds, and key store capacity is capped at 500 keys.
- Dashboard cookie authentication scope: restricted session cookie acceptance strictly to portrait routes
  (/portraits/), preventing same-site CSRF on state-changing API endpoints.
- Lemonade local-image request proxy confinement: configured HTTP client with trust_env=False and
  follow_redirects=False to guarantee local image requests never route through ambient proxies or escape
  loopback.
- Installed skill metadata DoS and symlink defense: validated regexes to reject catastrophic backtracking
  nested quantifiers, enforced file size caps (64 KiB manifest, 256 KiB prompt) and item counts, prevented
  symlink traversal, and enforced an aggregate 512 KiB budget on active skill prompts.
- Scraping URL logging redaction: sanitized URLs in web scraping fetch and redirect logs to redact sensitive
  query parameters and embedded credentials.

## [2.50.23] - 2026-10-07

Provider currency, guarded SDK migrations, and budget accounting corrections.
No new model, paid dispatch, or expert-quality claim is promoted.

### Fixed

- Key-check guidance now names the provider limit that needs tightening
  instead of suggesting a blind `$20` ceiling raise. Funding examples respect
  the `$5` default or a tighter ceiling; existing operator settings are preserved.
- An unusable non-finite operator ceiling now falls back to the documented
  default. `NaN` previously escaped range comparisons and propagated as a cap.
- Attended OpenRouter now passes the full reported `usage.cost` to durable
  settlement. An overrun is recorded in the append-only ledger, freezes paid
  authority, and fails the command before report publication. Previously the
  caller clipped the charge to its hold and hid the divergence.
- OpenRouter token price limits now serialize under `provider.max_price`, as
  required by the current routing API. Invalid prices are refused before POST.
- Unknown model variants and foreign gateway slugs no longer inherit a
  registered family's pricing or billing identity through substring matching.
  Exact entries, finite aliases, and anchored numeric snapshots remain valid.

### Changed

- Updated frontend Axios, brace-expansion, source-map-js, selector-parser, and
  KaTeX dependencies for published advisories. Explicit overrides preserve
  existing plugin APIs; selector, Markdown math and trust-refusal regressions
  accompany the regenerated frontend archive. The npm audit reports no known
  vulnerabilities without suppressions.
- Regenerated Agent Plugin checksums from the package's required LF bytes,
  correcting the Windows/Linux mismatch found by hosted CI.
- Updated the locked multidict, PyJWT, urllib3, virtualenv, and Werkzeug releases
  for published dependency advisories found during the currency review. The
  follow-up dependency audit reports no known vulnerabilities, with no added
  advisory ignores.
- Reviewed current official provider catalogs on 2026-10-06, added eight public
  text-model candidates excluded from automatic routing, corrected GPT-5.6
  token prices, and marked Sonnet 4.5 deprecated while retaining its historical
  pricing. Defaults and the frozen expert comparison remain pinned. Gemini
  Flash estimates retain documented January 2027 rates as conservative caps.
- Excluded deprecated migration entries from direct cheapest, fastest, largest
  context, and specialization selectors, matching automatic routing's existing
  exclusion. A regression ensures a retired model cannot win these selectors.
- Migrated to OpenAI 3.26.0 and Anthropic 1.11.0 with explicit HTTPX2 custom
  clients, preserving endpoint, proxy, redirect, retry, local cloud-disable,
  and header sanitation guards. Updated Google GenAI to 2.28.0 and Azure AI
  Projects to 2.8.0. Extended the paid-boundary checker to cover HTTPX2 and
  verified real SDK serialization and status handling with offline transports.
- The no-key OpenRouter recheck refuses the absent DeepSeek endpoint; the other
  six existing proposals pass. No spend authority or new executable provider
  adapter is introduced.
- Clarified the distinction between possessing information and becoming more
  dependable in the README and development standard. The existing living
  expertise roadmap now requires preparation, contextual attribution,
  calibrated uncertainty, reasoned dissent, and explainable revisions, with
  acceptance cases for contrary evidence, misleading premises, and comparisons
  with a fair fresh baseline. These are planned gates, not new capabilities or
  demonstrated improvements in judgment.
- Aligned README development commands with the frozen lock and independent
  combined statement/branch coverage gate; kept the active budget example
  within the default `$5` ceiling.

## [2.50.22] - 2026-09-25

This release packages the S0 rehearsal harness and a local study-prompt
repair. It adds no spend, mutation or remote authority, and it reports no
review, score or value result: the full 48-cell run and its human review are
still pending.

### Added

- `deepr eval expert-value-rehearsal plan|run|blind|bind-labels|workbook`
  implements the local four-arm operational rehearsal and connects it to the
  existing value workbook.
  - `run` refuses before any work when the installed model digest,
    cloud-disabled status or a recorded `$0` warm-up throughput floor fails.
    Each construct, maintain and answer phase runs in its own credential-free
    worker process with a newly materialized, verified source copy and its own
    data and cost roots, and every call is bound to the frozen digest.
  - Construction and maintenance never receive a question. Answers use
    identical instructions for every arm, read a private checkpoint copy hashed
    before and after, and are bound to their question digest.
  - Every cell ends answered, failed or blocked, including after launcher,
    copy or result-file failures; empty answers fail and length-stopped answers
    are flagged. Every attempt, including one interrupted or killed mid-call,
    is recorded at `$0` in the worker and canonical ledgers.
  - `operationally_complete` requires every planned cell plus reconciled
    ledgers, unchanged consultation memory, checkpoints and canonical experts,
    and matching worker code and rendered sources. A check without evidence
    reports `null` rather than passing.
  - `blind` writes a reviewer packet without arm identity, masks harness
    markers an answer echoes while keeping both digests in the key, lists the
    label fields each case needs and any missing cells, and requires the key
    to live outside the packet directory. `bind-labels` checks exactly one
    label per answer against exact answer bytes.
  - `run --resume` continues an interrupted run only with byte-identical
    policy, plan and code, after re-verifying recorded cells, answers and
    checkpoints. Unfinished phases are kept as abandoned evidence and rerun
    under a new attempt id; an OS-level lock admits one writer per run root.
  - `workbook` assembles the strict `deepr eval expert-value` workbook from
    recorded execution and bound labels; the protocol attestation is filled
    only when the operator supplies their identity. Workbook v1 cannot
    represent failed trials, so a run with unanswered cells is refused.
  - No score, reviewer identity, winner or value claim is produced. See the
    [design](design/local-four-arm-rehearsal.md#implementation-2026-09-24) and
    [practice review](research/s0-s1-practice-2026-09-24.md).
- The native Ollama investigation backend accepts a pinned integer `seed` and
  boolean `think`, and exposes the digest observed by its per-dispatch model
  attestation.

### Fixed

- Local study prompts (`expert make --local`, `expert study`, formation) now
  place each source once inside the untrusted-content boundary. They had
  embedded the sanitizer result's Python repr, repeating every source three
  times with escaped newlines, which inflated prompts and could keep quoted
  anchors from matching the retained corpus. Existing study outputs are not
  rewritten; re-study to benefit.

## [2.50.21] - 2026-09-23

### Added

- `DEEPR_RESEARCH_MODE=seat` and `deepr mcp seat-profile` expose one local-only
  consult profile for external fleet seats and host-side routers. OpenRig,
  Herdr, OpenClaw, OpenCode, Goose, Pi, Hermes, DeepSeek Harness, Claude Code,
  Codex, Cursor, and Grok Build are named as unvalidated consumers. The profile
  does not certify any of them.
- `deepr_route_explain` returns the `$0` route card. Keyword overlap stays a
  hint for the host, not a verdict and not spend authority.
- Expert handoff payloads include `context_section`, an attested mission when
  a blueprint exists, with authority flags that stay false.

### Fixed

- `deepr_capabilities` no longer advertises Claude as an executable `$0`
  synthesis plan. Production plan adapters stay execution-blocked, and the
  seat profile refuses plan and API synthesis before provider work.

### Changed

- Reviewed the published Agent Plugins 1.0.0 specification and schemas, and
  the current MCP revision `2026-07-28`, on 2026-09-23. Deepr already targets
  both. Agent Plugins 1.1.0 is still an unpublished draft.

## [2.50.20] - 2026-09-21

### Fixed

- Source-world preflight can now verify the actual files prepared for one
  worker with explicit `--world` and `--copy-root` options. It checks selected
  metadata, neutral source names, byte sizes and hashes, exact inventory and
  independent regular files, including Windows link metadata. Missing, extra,
  altered, linked or concurrently changed inputs fail without repair or writes.
  Reports cannot be written inside either evidence root. The default preflight
  and existing workbook verifier retain their behavior. This read-only repair
  grants no execution or mutation authority; it does not prove confinement,
  blinding, source meaning or expert value. See the
  [offline CLI evidence](validation/source-world-copies-2026-09-21.md).

## [2.50.19] - 2026-09-20

This release packages the local creation and evidence-delivery repairs below.
The [Python guidance examination](validation/python-engineering-2026-09-20.md)
remains unsuccessful. Default preparation before advice and the v2.51 value
evaluation are still pending; this release does not promote those capabilities.

### Changed

- Refined project guidance around shared expert paths, source-backed quality
  evidence, missing local codegraph tooling, frozen development setup, Windows
  entry-point activation, and verification of the exact merged commit.
- Local expert creation now builds a bounded research foundation by default:
  free search, retained sources, study, reasoned briefing, evidence graph and
  linked Markdown. CLI and dashboard share durable progress, limits, retained
  failures and explicit retries. `--profile-only` preserves empty setup;
  `expert build` forms an untrained profile and `expert knowledge` regenerates
  linked knowledge without inference. Completion does not certify expertise.
  The existing HTML extractor dependency is included in core installs so that
  this default does not silently require a document-processing extra.
- Local study and consultation preserve the installed model's normal reasoning
  behavior. Local consultation has an 8,000-token output ceiling and retains
  time limits and explicit truncation failure.
- Sequenced living expertise around a preserved value baseline, default
  consultation preparation, durable temporal learning, perspective synthesis,
  and repeated-use evidence before wider autonomy. Reconciled older planning
  and feedback notes, documented a cumulative $10 validation ceiling with a
  $0 initial path, and kept planned behavior distinct from current capabilities.
- Removed the narrow repository-claims screenshot from the README and defined
  a Python exemplar/profile gate based on research breadth, reasoned guidance,
  and currency rather than an unexplained claim-confidence percentage.
- Expert profiles now open on their retained perspective, with reasoned
  positions, source evidence, revision conditions, and open questions. Claim
  support estimates remain inspectable without an overall expertise score.
  Empty research and failed reads are distinct, and viewing a profile makes no
  research or model call.
- Human-readable consultation headings no longer present packet confidence as
  an expert grade. The versioned JSON artifact retains its compatibility fields.
- Consultation synthesis receives bounded complete reasoning and evidence
  blocks instead of a 1,000-character introduction. It preserves contributor
  identities, reports omissions, ranks direct question evidence first, and
  records the actual delivered prompts and hash in the saved artifact. A single
  expert no longer receives a mandatory panel-answer template.
- Evidence displays disclose partially unmatched quotations. A matched excerpt
  establishes a source link, not the truth of the entire interpretation.
- `deepr research --provider openrouter` without `--model` now defaults to
  `qwen/qwen3.8-flash`, the cheap attended catalog slug, not
  `openai/gpt-5.6-sol`.
- Unit coverage now measures `cli/commands/budget.py`, `cli/commands/keys.py`,
  and `experts/portraits.py`. Other CLI commands and the experts CLI dump stay
  omitted until their own tests cover them.
- Unit coverage now measures `cli/ui.py`, `cli/startup_banner.py`, and
  `webhooks/`. Azure blob stays omitted because construction is blocked until
  billed storage accounting exists.
- File-size grandfathered caps now match current line counts, so unused
  headroom cannot grow the remaining god files.
- Direct unused core/dev dependencies `aiofiles`, `colorama`, and `black`
  were removed. Windows color still arrives through Click. Ruff remains the
  formatter.
- Blocking ``mypy --strict`` now includes ``backends/``, ``agents/``,
  ``evals/``, ``observability/``, and ``services/``. Cost-ledger file locks
  use ``sys.platform == "win32"`` so Linux mypy does not type-check
  ``msvcrt``.
- Legacy ``ResearchAPI.cancel_job`` now calls ``queue.cancel_job``, the
  real queue method.
- Windows Job Object ctypes bindings type-check on Linux without claiming
  ``ctypes.WinDLL`` exists there.

### Fixed

- Source acquisition rejects non-success HTTP responses, including transport
  status zero, instead of retaining error text as evidence. Receipts preserve
  actual status, final URL and observation time. Unknown graph dates remain
  unknown rather than being replaced by the graph build time.
- Local truncation diagnostics distinguish a shared context/output bound and
  report observed tokens. Dashboard retries keep polling while local capacity
  starts, including when an older failed operation is still visible.
- Expert creation separates invalid input from internal failures; internal
  exception details stay in server logs rather than API responses.
- Local setup guidance now requires persistent `disable_ollama_cloud` settings;
  environment-only configuration does not satisfy the existing local gate.
- Attended OpenRouter research helpers are typed against
  `OpenRouterCompletionResult` instead of `object`.
- Agent-tool JSON arguments that are not an object fail closed instead of
  calling ``.get`` on a list or string.

## [2.50.18] - 2026-09-16

### Added

- `deepr budget authorize openrouter` binds a control-eligible OpenRouter
  key limit as provider hard-stop evidence. That is a no-inference GET
  `/api/v1/key`. MCP, schedules, and automatic fallback stay blocked.
- Attended `deepr research --provider openrouter` can run one pinned
  chat completion (no tools, no fallbacks, cache off) under the wallet,
  reservation, and ledger. Settlement uses OpenRouter `usage.cost`. Auto
  routing still cannot select OpenRouter.

### Fixed

- `deepr keys check --provider openrouter` was crashing with
  `inspect_openrouter_key() missing 1 required keyword-only argument:
  'required_headroom_usd'`. It now inspects the live current-key document,
  reads quarantined credentials, and reports limit, remaining, and total-cap
  versus monthly cadence.
- `deepr budget set 20` configured `$20` while the effective hard ceiling
  stayed `$0` with no explanation. It now persists
  `DEEPR_MAX_SPEND_CEILING_USD` to `~/.deepr/.env` when the operator raises
  the ceiling, reports the freeze reason, and points at
  `deepr budget authorize openrouter`.
- The owner-raisable Deepr ceiling now actually binds the monthly spend
  clamp. A `$20` raise is no longer silently recapped at `$5`.
- A leftover checkout `.env` monthly cap no longer follows a globally
  installed CLI launched from home. Repo `$5` still applies when the cwd is
  that checkout. `deepr budget status` binds a single authorized provider so
  a successful OpenRouter hard stop is not displayed as `$0`.
- OpenRouter dispatch now marks the reserved request digest, not a
  reconstructed JSON body, so settlement can proceed after a successful POST.
- OpenRouter message content that arrives as a list of text parts is joined
  instead of rejected as a non-string.
- Attended OpenRouter jobs reserve against the wallet day and month caps
  from `resolve_spend_caps()`, not against a job envelope that rounds to
  `$0.00` and then fails the daily limit check.

## [2.50.17] - 2026-09-15

### Added

- `deepr keys set openrouter` stores `OPENROUTER_API_KEY` via a hidden prompt.
  If a checkout `.env` exists it is updated; otherwise the key is written to
  `~/.deepr/.env` so a globally installed CLI works from any directory.
  `deepr keys list` includes OpenRouter. Storing a key is optional paid
  capacity, not a blank cheque.
- `deepr route collapse` reports whether automatic consults concentrate on a
  few experts. It is `$0`, read-only, and not a quality verdict. New automatic
  consult traces store overlap scores so recency fallback is replayable.
- Local model defaults skip coder and thinking tags for extraction when a
  general instruct model is installed, so an 80B coder MoE is not the silent
  default for absorb or consult.

### Changed

- OpenRouter keys that exclude BYOK from the limit stay eligible when BYOK
  usage is zero. BYOK spend outside the cap still fails closed.

## [2.50.16] - 2026-09-15

### Added

- Local expert portraits can render through an attested Lemonade image
  server at `$0` when endpoint ownership is proven. Blocked local portrait
  capacity is a typed refusal, not a traceback.
- The operator can raise the local Deepr spend ceiling through
  `DEEPR_MAX_SPEND_CEILING_USD` (default `$5`, hard bound `$100`). A
  non-renewing OpenRouter key limit is accepted as a total cap and
  reconciles against lifetime usage. Production paid dispatch remains
  blocked. BYOK-excluded keys stay ineligible.

### Changed

- The public mark is Delve: one stave with two opposite branches, no
  nested-U curves.
- README spend copy states bounded authorized spend: a total ceiling is
  preferred over a monthly allowance that re-arms. Capacity inventory now
  names OpenRouter honestly and labels the fleet spend window.
- Research note: neural mixture-of-experts models sparsify compute inside
  one network; Deepr experts are persistent domain state. Collapse
  telemetry and local MoE fit policy stay behind v2.51 and do not add a
  capacity class or train a routing gate.

### Fixed

- OpenRouter presence is visible in `deepr capacity` / fleet inventory
  without authorizing dispatch.

## [2.50.15] - 2026-09-13

### Fixed

- Legacy MCP clients can use `ping`; modern requests retain the removed-method
  refusal. Invalid JSON-RPC envelopes are refused at the shared transport
  boundary instead of succeeding or becoming internal-server errors. HTTP
  notifications produce empty acknowledgements without tool admission,
  accounting, or JSON-RPC denial responses; transport authentication remains
  required.
- Agent Plugin validation rejects explicit null optional metadata. The installed
  package check expands placeholders once and resolves relative working
  directories against the plugin root with containment checks. Published
  Agent Plugins 1.0.0 remains the target; 1.1.0 is a working draft.
- Claude plan dispatch now refuses before quota/account probes or subprocess
  construction because managed-policy hooks survive safe mode. Empty model
  tools and disabled paid overage do not prove hook confinement. All production
  plan adapters are currently execution-blocked; local Ollama remains usable
  behind its existing ownership and cloud-disable checks. Offline regressions
  preserve the dormant transport and billing controls without enabling them.

### Changed

- ROADMAP, README, and Supported Surface now lead with what v2.50.14 shipped,
  why v2.51 (blinded four-arm expert-value evaluation) is next, and why paid
  OpenRouter, host subagents, and expert-authored skills wait.
- Added a current primary-source research assessment for v2.51, corrected stale
  source-preflight status, and made maintained-expert value an explicit
  hypothesis. The local four-arm rehearsal is distinguished from a future
  frontier web-research comparison. No pilot benefit or reviewer attestation
  is claimed.
- Refined the existing AGENTS guide with canonical implementation owners,
  lock-based environment setup, explicit coverage enforcement, verification
  evidence, and continuity through `.agent/`. Preserved project-specific
  safety and governance rules; no duplicate instruction file was added.

## [2.50.14] - 2026-09-09

### Fixed

- Shared chat help describes configured tools as inventory, labels research
  and skill execution blocks, and removes unsupported free-search and fixed
  price claims. Mode descriptions no longer imply unrestricted access or
  completed reasoning. Model help matches the existing read-only handler.
- IPv4-mapped IPv6, 6to4, and NAT64 addresses are blocked by the SSRF helper
  on Python 3.12, where mapped loopback and link-local metadata previously
  looked global. MCP outbound URL checks also refuse non-HTTP schemes and
  URL credentials.
- `deepr web --host ""` is no longer treated as loopback, so an empty bind
  host cannot start the development server on all interfaces. Socket.IO CORS
  allows configured origins and same-origin Host matches, and ignores
  `X-Forwarded-Host`.
- `deepr migrate organize` archives only UUID-only report directories. Live
  `investigations/`, `validation/`, `expert-updates/`, campaigns, and the
  existing archive stay in place.
- Unreserved completion accounting no longer requires a positive process cap
  before freeze and ledger write. A `$0` per-job cap consumes the `$5`
  product ceiling. OpenAI status responses with a missing model leave
  `usage.cost` unset instead of pricing o4-mini.
- Calendar spend checks use each job's maximum cost, not the expected mean.
  Dashboard listing returns 500 when expert storage cannot import, instead of
  an empty fleet. Extra `profile.json` fields no longer hide an expert.
- A brief that cannot write position history now fails visibly. Study
  checkpoints log write failures. Corrupt MCP job rows are skipped instead of
  disabling persistence. Expert-scoped MCP capabilities hide other experts
  and instance-wide spend.
- MCP `deepr_research` and `deepr_expert_validate` freeze after contract
  validation and never construct a paid provider client. Consent and a budget
  are not spend authority.
- Unknown model token pricing no longer falls back to o4-mini rates.
- Remote HTTP MCP ignores client `_approved`. An elicitation handler crash is
  no longer treated as operator consent.
- OpenRouter current-key checks distinguish a missing `limit_reset` from a
  non-monthly reset. Live 2026-09-08 validation: seven public routes eligible,
  current key ineligible at `$20` with BYOK excluded, `$0` paid.

### Added

- A read-only `eval expert-value-sources` preflight for versioned source-world
  indexes and manifests. It checks nested source hashes and byte sizes,
  explicit availability cutoffs, stable source-version history, and bounded
  local file reads. Duplicate JSON keys, organizer-only fields, traversal,
  Win32 trailing-period and trailing-space aliases,
  links, junctions, special files, and changed inputs are refused. Experimental
  schemas describe the preparation contract. A passing report grants no
  execution authority and makes no semantic, historical, or blinding claim.
- `build_brief` accepts an optional `as_of_date` so a briefing can be
  synthesized at a stated historical information cutoff. The same effective
  date governs the prompt instruction and prospective-prediction registration,
  so a falsifier that is still future-facing at that cutoff is no longer
  discarded merely because the run executes later. The default remains the
  current UTC date, and no shipped command passes the parameter yet.

## [2.50.13] - 2026-09-05

### Fixed

- Longitudinal value reviews retain stale-memory applicability after the world
  where a claim was invalidated. Later-world omissions are refused until
  reviewed; earlier worlds never inherit future invalidations. Execution
  timestamps must progress through source worlds within each isolated arm.
- Value reports verify the current artifacts during report construction,
  preventing a cached verification dictionary from blessing changed evidence.
  Python callers now pass `artifact_root` instead of `artifact_verification`;
  CLI options and report JSON are unchanged. Artifact paths preserve repeated
  spaces rather than silently selecting a different file.

- Failed plan-quota probes now return exit 1 in JSON mode while preserving
  their structured refusal. Successful probes remain exit 0 and pre-dispatch
  safety refusals remain exit 2.
- Web-created experts explicitly use a local model and zero monthly learning
  budget instead of inheriting paid-provider defaults. Successful creation
  clears search and flagship filters so the new profile is visible.
- Expert details now include the roster's study findings, grounding counts,
  and source counts. Profiles no longer display zero findings for studied
  experts, and reading knowledge counters no longer creates a belief store.
- Shared link buttons no longer crash when rendered through Radix Slot.
  Disabled and loading links prevent activation and expose their state.
  Results filtering retains keyboard focus, expert cards use native links,
  and profile routes no longer decode React Router parameters a second time.
- Persisted accent names cannot read inherited object properties. Filled
  controls use contrast-tested theme and hover tokens, and noninteractive
  badges no longer change color on hover.

### Changed

- The dashboard starts with the supported local expert workflow. Profiles
  open on Claims, retain saved conversation inspection on mobile, and expose
  a safely quoted PowerShell handoff for local consultation. Browser chat and
  paid research remain unavailable. The narrow status bar retains connection
  and paid-dispatch state with a labeled link to complete accounting.
- One geometric open-well SVG now supplies the app mark and favicon. The
  existing typography, surface language, and selectable accents remain;
  the interface design notes now describe the implemented tokens and checks.
- Isolated browser workflow regressions now run in frontend CI, covering both
  themes and 320, 390, and 1440px widths without a backend or provider.
- Updated primary-source research on Pi's withdrawn experimental package
  paths, DeepSeek Harness's prerelease lifecycle and MCP limits, and
  NemoClaw's exact runtime pins and HTTPS-only managed MCP boundary. The
  local-first runtime proposal and v2.51 value-evaluation priority remain.
- Live local validation created and studied a new expert, generated its
  brief, absorbed a primary temporal source into an isolated existing-expert
  copy, and completed a two-perspective MCP consultation with one local
  synthesis. This validates operation, not a blinded improvement in judgment.
  The quota provider initially rate-limited account-control observations, then
  completed a confined plan probe after the retry window with paid overage
  proven disabled and quota plus $0 cost records written. All seven OpenRouter
  public routes passed; current-key controls remained ineligible.
  External paid API spend was $0 and no paid inference request was made.

## [2.50.12] - 2026-09-05

### Fixed

- The Windows and macOS/Linux installers now exit with a failure status if the
  CLI still fails after their one repair attempt. They no longer print a
  success footer for a broken installation. Executed shell regressions cover
  immediate success, successful repair, and persistent failure without network
  requests or real package changes.
- Expert consultation now selects literal retained-source excerpts around
  exact study anchors. Evidence after the first 2,000 characters, distant
  anchors shared by several findings, and the separate 1,200-character render
  limit have regression coverage. Existing packet ceilings and stored expert
  state are preserved; matching does not decide semantic support.
- First-world hard-negative cases no longer require a negative-transfer label
  or enter that metric's denominator and paired intervals. Applicability
  follows the source world's predecessor, while false-support and abstention
  review remain separate.
- OpenRouter monthly limits reconcile against current UTC month usage and
  BYOK usage rather than lifetime totals. Previously, valid keys with earlier
  months' spending were incorrectly rejected. Inconsistent period counters
  still fail closed, and oversized numeric values produce sanitized refusals.
- The Agent Plugin install check now launches the manifest's command through
  executable search, honors its working directory, supplies reserved plugin
  variables, and completes legacy and modern MCP exchanges. It verifies a
  saved expert remains discoverable and byte-unchanged after package
  relocation, including paths with spaces. The standalone archive includes
  the project license.
- Replaced a load-sensitive 0.2-second wall-clock race in the post-provider
  trace-lock regression with an explicit clock and lock-expiry fixture. The
  assertion still proves one elapsed-limit terminal event and a nonretryable
  failure after provider work; production deadlines are unchanged.

### Changed

- Corrected the standalone host skill and its reference guides, which still
  advertised paid research and API council execution despite the production
  quarantine. Its plan example now names the eligible adapter rather than an
  execution-blocked one.
- Added an Agent Plugins installation guide covering matching releases,
  host-visible PATH, the correct extracted root, explicit workspace
  provisioning, and the ten-tool inspection profile. Corrected the packaged
  skill's consultation claim. The published Agent Plugins 1.0.0 and Agent
  Skills pins were rechecked without normative schema drift; package checks
  do not claim live validation of every external host.
- Per-expert skill exports now discover the active tool profile first and pin
  optional queries to the local backend at a zero-dollar ceiling. They no
  longer request the blocked default API backend or guarantee grounded
  answers. The portable profile remains limited to inspection.
- Added a researched local-first runtime proposal: a reviewed expert and skill
  creator, selected OKF knowledge, and an optional hosted companion. It compares
  current Cloudflare primitives, recovery and authority boundaries, total-cost
  limitations, and staged usability and quality gates. Cloud hosting remains
  planned and disabled; the active value-evaluation sequence is unchanged.
- Refreshed Pi and OpenClaw research references and made the harness-control
  sequence subordinate to the active release plan. The v2.51 pilot protocol
  specifies frozen worlds, isolated arms, blinded review, and concrete temporal
  and evidence-loss cases. No longitudinal benefit is claimed before that
  experiment runs.
- Live OpenRouter validation on September 4 passed all seven public route
  checks and confirmed that the current key remains ineligible under the
  existing monthly, BYOK-inclusive `$5` policy. No paid or inference request
  was made.
- A local Temporal Knowledge Graphs consultation completed with Gemma at a
  hard `$0` ceiling, no metered fallback, and no expert-state writes. This is
  operational validation, not a blinded judgment-quality result.

## [2.50.11] - 2026-09-02

### Fixed

- The authenticated OpenRouter current-key parser now accepts the provider's
  officially valid nullable `limit`, `limit_remaining`, and `limit_reset`
  fields. The v2 sanitized observation preserves `null`, reports missing or
  non-monthly limit authority as ineligible, and no longer renders an absent
  limit as `$0.00`.

### Changed

- The roadmap now begins with one dependency-gated release sequence. v2.51
  proves longitudinal expert value, v2.52 resolves predictions into reviewed
  learning proposals with distinct world-valid and observation times, and
  v2.53 completes the durable parent transaction and disabled OpenRouter proof
  before host observation and control widen. Release gates explicitly contain
  no calendar estimates.
- A zero-inference live validation passed all seven OpenRouter public route
  checks and bounded Qwen 3.8 Flash and Claude Sonnet 5 previews. The sanitized
  current-key check reached an explicit policy verdict after the nullable-field
  fix. No inference or paid request was made, and dispatch remains blocked.

## [2.50.10] - 2026-09-01

### Fixed

- The Windows installer now treats a missing `pipx` module as the expected
  bootstrap condition even when Windows PowerShell promotes the probe's native
  stderr to a terminating error under `ErrorActionPreference=Stop`. It can now
  install `pipx` and continue with the verified GitHub Release wheel on a clean
  Python installation.

## [2.50.9] - 2026-09-01

### Added

- OpenRouter now has a visible/read-only catalog of seven exact cross-family
  model slugs for bounded `deepr research --preview` comparisons. The entries
  are excluded from automatic and expert routing and from eval targets.
- `deepr providers openrouter-check` validates the seven routes against bounded
  public endpoint metadata without a key. It proves one currently matched
  standard endpoint tag, rejects another non-tier variant under a base tag,
  and bounds reachable prompt, completion, cache-read, cache-write, reasoning,
  and fixed-request prices. Negative discount markups and unclassified pricing
  fields fail closed. The proposed request posture disables OpenRouter response
  caching, requests router metadata, and forbids explicit prompt-cache
  controls, service tiers, media, fallbacks, and paid server features. Preview
  envelopes reserve a full-input cache write in addition to ordinary input.
- `deepr providers openrouter-key-check` accepts a key through a hidden prompt
  by default. Explicit `--from-env` uses a quarantined process copy when
  available or parses only `OPENROUTER_API_KEY` from the bounded checkout-local
  `.env` without exporting it. It returns a sanitized, non-authorizing
  observation of credential identity, BYOK-inclusive monthly limit, usage, and
  remaining headroom. It makes no inference request, exposes no key argument,
  never reads the local source without that flag, and never unquarantines or
  exports the key or passes it to a child process.

### Changed

- README keeps the OpenRouter surface concise and links to the capacity guide,
  exact model catalog, and design contract for operating detail.
- The roadmap keeps the blinded four-arm longitudinal expert-value review as
  the immediate product proof. Gateway execution remains sequenced behind the
  v2.53 parent transaction, response identity, settlement, and reconciliation
  gates.
- Harness research pins current Hermes Agent, OpenClaw, OpenCode, and Pi
  releases. It prioritizes settled terminal semantics, typed control delivery,
  bounded model-visible output with exact durable recall, progress-based stall
  detection, and compaction-recall evaluation before broader orchestration.
- Python 3.15 is not yet added to the support matrix. A Windows probe on
  2026-09-01 against 3.15.0rc1 was blocked by missing `lxml` wheels in the full
  dependency set; 3.12, 3.13, and 3.14 remain the blocking tested window.

### Fixed

- The Agent Plugin's ordinary MCP discovery now advertises the exact ten
  policy-filtered read-only tools needed by stable hosts. Paid and write tools
  remain absent from discovery and independently denied at call time.
- `expert discover-gaps --help` now states that it is a quarantined legacy
  metered surface and points operators to `expert next` instead of implying
  that the unavailable clustering workflow will execute.
- The offline maximum-charge contract now uses an explicit registered
  cache-write rate when one exists. OpenRouter cache writes for OpenAI,
  Anthropic, and Qwen can no longer be underpriced as ordinary input.
- Unit-test collection now isolates cost authority before importing application
  modules, so a developer's registered checkout policy cannot make the no-key,
  no-`.env` suite fail before its per-test fixtures run.

### Security

- The locked `pip` dependency is raised to 26.2.1, clearing
  GHSA-qwm4-qh6w-59xr. CI now audits the exact frozen environment instead of
  replacing the locked version immediately before the audit.
- OpenRouter execution fails before reservation or provider construction.
  The route and current-key checks both return `dispatch_authorized=false`.
  Credential observations use a domain-separated scrypt fingerprint instead
  of directly hashing the API key.
  Deepr cannot enable the adapter until exact response identity, durable parent
  adoption, ambiguous-outcome handling, complete provider-usage accounting,
  append-only settlement, and final billing reconciliation are complete.
- OpenRouter BYOK priority, account-enforced plugins, response-cache status,
  retention posture, and service-tier identity are explicit future account and
  response gates. Current metadata does not expose an exact endpoint tag.

## [2.50.8] - 2026-08-30

### Changed

- README, Quick Start, root help, research help, and local profile creation now
  teach the shortest complete expert path: create, retain, study, brief, then
  consult on explicit local capacity. Metered previews remain visibly separate
  and production paid dispatch remains blocked.
- The roadmap now puts the shipped blinded four-arm longitudinal value review
  before wider public surface, moves next to resolving prospective predictions
  against later grounded material without a learning controller, and marks
  v2.51 projection work design-gated until run ownership is stronger than
  knowledge of a `run_id`.
- Documentation consistency now derives the package version from build
  metadata and rejects stale release-facing version claims.
- Two planned design contracts now define exact-evidence interchange, a
  candidate-only semantic firewall, complete Position justification history,
  and the held-out value gate required before Deepr adds a first-class Argument
  store. No new import, ontology, or mutation surface is claimed as shipped.
- Brief synthesis can register prospective falsifier predictions with an
  observable criterion and ISO check date. The fields are immutable position
  history and cannot be backdated before the position was formed.
- `deepr expert experience` adds a bounded, `$0`, read-only view of registered
  predictions, consult trace metadata, and corrected operator-attested
  outcomes. It does not infer semantic links, judge outcome quality, or apply
  learning changes.
- README and expert guidance now frame beliefs, sources, and graphs as the
  expert's cognitive infrastructure. The product target is demonstrable
  improvement in judgment through study, predictions, observed outcomes, and
  review-gated revision.

### Fixed

- Creating a local expert no longer sends a new user toward consultation before
  the profile has retained evidence, grounded findings, and a consultable
  brief.
- Gated research, team, agentic, and legacy chat help no longer advertises
  blocked metered invocations as executable examples or labels current behavior
  with the stale v2.36 release number.
- Release history now records that v2.50.1 had no published tag, GitHub Release,
  or artifact set and first reached users in v2.50.2.
- A no-network onboarding regression verifies every documented CLI verb and
  proves that a cited retained passage reaches grounded consult context without
  constructing a provider.

## [2.50.7] - 2026-08-22

### Changed

- MCP job persistence migrates legacy SQLite databases in place and retains
  active tasks, temporal findings, and hypothesis history across restarts.
  State-only saves preserve existing plans and beliefs, and shared connection
  access is serialized.
- Async task dispatch validates batch identities, required coroutines,
  dependency references, dependency cycles, and concurrency limits before any
  work starts. Cancellation now stops every tracked runner, including same-ID
  tasks in simultaneous batches.

### Fixed

- Updating an MCP job no longer replaces its parent SQLite row and cascades
  away the stored plan or beliefs. Related records with a mismatched job ID are
  rejected before a transaction begins.
- Duplicate job creation cannot silently overwrite live state. Terminal jobs
  cannot be revived by a stale provider poll, accumulated cost cannot decrease,
  and terminal state cannot retain obsolete active tasks.
- Estimated cost, live cost, progress, and belief confidence reject booleans,
  negative values where invalid, and non-finite values before mutation.
- Missing task coroutines, duplicate task IDs, unknown dependencies, and cycles
  fail without leaking unawaited work or waiting indefinitely. Cancelling a
  running dispatch now stops the underlying coroutine instead of changing only
  its reported status.
- Wildcard resource subscriptions reject unknown resource types, nested paths,
  reserved device names, and malformed URIs instead of bypassing normal URI
  validation.

## [2.50.6] - 2026-08-22

### Changed

- Local report writes replace complete files atomically. Report enumeration
  includes campaign reports, preserves authoritative job IDs, and excludes the
  internal metadata sidecar. Retention now removes only reports older than the
  requested threshold and reports the number of user-facing files removed.
- Optional plan-quota observations accept only bounded, finite schema values.
  Missing quota windows remain neutral during routing rather than appearing
  fully unused.

### Fixed

- Human-readable report directories verify the full stored job identity before
  reuse, so two job IDs with the same shortened suffix cannot overwrite or
  retrieve each other's files. Caller metadata can no longer replace trusted
  job, filename, content type, size, or creation fields.
- Fresh campaign data is no longer removed by local retention cleanup. Negative
  retention values fail before touching files, old files in a mixed-age job can
  be removed independently, and the internal `metadata.json` name is reserved.
- Non-string prompts no longer break report saves, and invalid metadata is
  rejected before an existing report can be replaced.
- Malformed quota-tool JSON cannot escape the no-raise availability boundary,
  a failed forced refresh cannot revive stale capacity, unavailable plans sort
  with zero headroom, and usage percentages are clamped to their valid range.
- The MCP client circuit breaker reports a recovered half-open state as not
  open, matching its availability and health state.

## [2.50.5] - 2026-08-22

### Changed

- Python distribution verification now checks the wheel and source archive,
  rejects unsafe or generated frontend members, and runs as part of the main
  CI workflow. Source distributions retain the deterministic frontend archive
  without copying local `node_modules` content.

### Fixed

- REST API rate-limit responses use a valid positive `Retry-After` delay in
  seconds. The rate-limit response handler applies only to Flask-Limiter
  exceptions, so unrelated HTTP 429 responses are no longer misclassified.
- Model-proposed acquisition plans accept only string queries, deduplicate
  them case-insensitively, and cap every search arm at four queries. Empty
  topics do not call a completion backend, and fallback reasons expose only
  an exception class rather than potentially sensitive provider text.

## [2.50.4] - 2026-08-22

### Changed

- Tightened the README around the product, capacity boundary, install path,
  quick start, and documentation index. Protocol and packaging detail now
  lives in the linked supported-surface and MCP guides.
- Agent Plugin package metadata and archive naming now follow the package
  version. Deployment references use durable current-release wording instead
  of presenting the old v2.40 label as current.

### Fixed

- Expert-scoped MCP keys cannot submit generic research or enumerate the
  global skill catalog. Calls that name an allowlisted expert remain available,
  including the required expert on agentic research.
- Scoped MCP key creation, authentication timestamps, and revocation now lock
  the complete read-modify-write transaction across processes. Concurrent
  operations cannot silently discard another key-store update.
- Legacy AWS, Azure, GCP, and shared hosted-API validators fail closed when an
  API secret is absent, empty, or unreadable. Secret comparisons use the
  constant-time helper and malformed values are treated as unauthorized.
- Dashboard expert creation rejects reserved Windows device names at request
  validation, before any storage path is constructed.

## [2.50.3] - 2026-08-21

### Fixed

- Queue-sync provider completion now matches the worker: empty extractable
  content settles conservatively and marks FAILED instead of saving a blank
  `report.md` as COMPLETED.
- CLI job get/list/status and `deepr queue sync` close incomplete, expired,
  cancelled, and failed provider snapshots instead of leaving the local job
  PROCESSING with an open hold.
- The dashboard poller pages every PROCESSING job, matching the worker, so
  older jobs are not starved once the backlog exceeds one page.
- SQLite `update_status` refuses to rewrite COMPLETED, FAILED, or CANCELLED
  rows, so a late cancel or failure cannot clobber terminal history.
- Failed and cancelled queue rows record `completed_at`, so cleanup can age
  them out.
- REST `/api/docs`, `/apispec_1.json`, and `/flasgger_static` require the API
  token when `DEEPR_API_TOKEN` is set. Health stays public.
- MCP expert names reject reserved Windows device names at the validator,
  not only inside skill discovery.
- Dashboard auth cookies set `Secure` on HTTPS responses. Local HTTP
  dashboards keep working.
- The REST API debug server cannot enable the Werkzeug debugger on a
  non-loopback bind.

## [2.50.2] - 2026-08-22

### Fixed

- Google grounding redirect hops now connect through pinned addresses instead
  of an unpinned HEAD after a DNS precheck.
- Belief stores refuse writes when `events.jsonl` is ahead of, or unreadable
  relative to, `beliefs.json`. Event appends are blocked on an unreadable store.
- Investigation learning apply snapshots profile, tracker, and audit files as
  well as beliefs. Exceptions restore the same snapshot. A halted apply reports
  `blocked` rather than `partial`.
- Generated portraits require the dashboard secret when `DEEPR_API_KEY` is set.
  Authenticated API responses set an HttpOnly cookie so browser images still
  load. Portraits stay public when no secret is configured.
- MCP report and log resource ids reject reserved Windows device names.
- Document upload rejects reserved Windows device names and non-files.
- Stale-hold reconciliation cancels only still-queued submissions, so a
  dispatch race cannot refund after the provider has accepted work.
- `deepr research cancel` closes the reservation through the same cost-safe
  canceller as `deepr jobs cancel`.
- Worker empty provider completions settle conservatively and mark FAILED
  instead of COMPLETED with a blank report.
- Web completion writes the accounted settlement amount onto the queue row
  when provider usage is missing.
- Expert chat session ids reject reserved Windows device names.
- MCP absorb requires owner access and an exact report id, so a scoped key
  cannot pull another owner's report through a job-id prefix.
- Shared-secret compares treat length mismatch as unauthorized instead of
  raising. Dashboard conversation GET/DELETE reject reserved Windows device
  names. Skill discovery skips reserved Windows expert-name segments.

## [2.50.1] - 2026-08-22 (not published)

No `v2.50.1` tag, GitHub Release, or artifact set was published. These changes
first reached a published release in v2.50.2.

### Fixed

- Ledger completion receipts now clear the process-local spend hold after the
  durable reservation is already settled. `refund_reservation` no longer keeps
  billed work in memory because provider work may have run.
- Web job failure matches the worker closer: missing reservation with a
  provider job id records unreserved spend and reconciles instead of refunding
  nothing.
- Investigation learning apply snapshots belief files before writes and
  restores them if a later envelope fails. `operator_confirmed_apply` is false
  on a partial halt.
- Investigation create repairs a missing `control.json` sidecar without
  resetting an existing planned state.
- MCP `deepr_research` `files` reject local filesystem paths. Document upload
  rejects URL and parent-segment paths.
- Google grounding redirects resolve through `resolve_safe_url_ips` per hop.
- Nested dashboard `/assets/` misses return HTTP 404 instead of SPA HTML.
- Parent-budget replay requires money fields instead of treating missing
  amounts as `$0`.
- Malformed belief change records fail closed instead of being dropped on the
  next save.

## [2.50.0] - 2026-08-21

### Added

- Added a network-free, `$0` OKF 0.2 conformance validator backed by a pinned
  official specification revision, checksum, conformant fixture, and
  known-invalid legacy fixture. Validation enforces only published mechanical
  rules and continues to accept unknown types, unknown extension fields,
  omitted optional metadata, and broken links.
- Published `deepr-okf-profile-v2` for the current OKF 0.2 derived-view
  mapping. The v1 schema remains available as a deprecated compatibility
  record.
- Added immutable offline pins for published Agent Plugins 1.0.0, Agent Skills,
  and MCP 2026-07-28. The exact Agent Plugins schemas are vendored and checked
  against their canonical byte lengths and SHA-256 digests.
- Added a contained Agent Plugin package with a valid Agent Skill, a local
  `deepr-mcp` stdio declaration, explicit plugin-data roots, zero primary and
  legacy spend ceilings, an exact file manifest, and a deterministic archive
  builder. A clean-install CI gate verifies mode-filtered discovery, JSON-only
  stdout, package immutability, and read-only approval non-bypass.
- Added `deepr-mcp-host-profile-v1` and `deepr mcp host-profile openclaw`.
  The deterministic, network-free generator emits a reference-only OpenClaw
  stable `v2026.7.1-2` configuration with signed tag and source-blob evidence,
  the exact ten-tool read-only MCP catalog, explicit contained runtime roots,
  and zero primary and legacy spend ceilings. It cannot install or mutate the
  host, inspect credentials, grant paid authority, or self-promote a fixture or
  live-validation claim.
- Added zero-call investigation projection contracts and local builders for
  capability snapshots, control evidence, status, event pages, artifact
  metadata pages, and preview-only follow-up and fork lineage. Projections are
  `$0`, content-free, path-redacted, owner-scoped, and cannot mutate a run or
  imply semantic acceptance. MCP observer tools remain the next increment.

### Changed

- Refreshed the immutable OKF 0.2 specification pin to the 2026-08-21
  timestamp clarification. The bounded safe YAML loader now preserves all OKF
  timestamp scalars exactly as authored instead of coercing and rewriting them,
  while optional metadata remains permissive under the published conformance
  rules.
- Migrated `expert export-okf` to OKF 0.2 structure: concept frontmatter now
  starts on the first line, the root index declares only `okf_version`, logs
  are frontmatter-free and newest-first, `generated.at` replaces legacy
  timestamps, and stored evidence becomes `sources` with stable provenance
  ids. Recorded checker assurance may emit `verified`; unsupported lifecycle,
  staleness, and computation claims remain absent. Import now parses full safe
  YAML and treats every non-reserved Markdown document as an untrusted concept
  before the existing verification-gated absorb path.
- Made OKF export a complete transaction over a dedicated generated directory.
  An exact path and content manifest, bounded parser inputs, portable path
  checks, sibling staging, link-safe cleanup, and a recoverable directory swap
  prevent partial publication, stale derived files, and accidental ownership of
  hand-maintained content. `--force` now explicitly replaces the complete
  export root.
- Advanced export-validation reports to `deepr-export-validation-v2` for the
  OKF 0.2 form-check contract. Agent Skill validation now enforces the pinned
  published field, type, length, metadata, and directory identity rules.
- Refined the external-harness roadmap against OKF 0.2, published Agent
  Plugins 1.0.0, Agent Skills, and MCP 2026-07-28. The dependency
  order now repairs knowledge interchange before plugin packaging, proves
  read-only MCP projection before control, and gates remote or metered actions
  behind Deepr's canonical identity, evidence, budget, and approval contracts.
- Added a versioned bridge design for Agent Plugin installation, host capability
  profiles, OpenClaw, DeepSeek Harness, Grok Build, Codex, NemoClaw and
  OpenShell, lineage-only steering, and external workspace evidence. Optional
  MCP extensions remain deferred until the core bridge exposes a measured gap.
- Reconciled the active roadmap into one dependency-ordered version ladder and
  refreshed host evidence against current official OpenClaw, DeepSeek Harness,
  Grok Build, Grok Bot, NemoClaw, and OpenShell releases. Stable, prerelease,
  fixture-validated, and reference-only claims remain distinct.
- Removed the legacy OpenClaw `mcpServers` and `autoAllow` templates that also
  injected provider keys. The MCP guide now points to the pinned, zero-spend
  `deepr mcp host-profile openclaw` reference and keeps Docker hosting gated
  until its image, mount, network, and runtime identity are validated.

### Fixed

- Unreadable or oversized `beliefs.json` is no longer treated as an empty
  graph. Later writes refuse instead of replacing surviving claims.
- `deepr mcp install-host` fails closed on an unreadable `.mcp.json` and writes
  the merged file atomically.
- Expired provider-reconciliation no longer marks a job failed when the
  reservation cannot be restored unless a conservative unreserved freeze
  succeeds. The same freeze is retried from `_handle_failure` after a restore
  exception.
- `deepr run` failure envelopes exit 1 after printing JSON `status:error`.
- Dashboard static, trace, and benchmark path checks use parent-chain
  containment instead of string prefixes.
- JSONL durable appends serialize concurrent writers with a sibling lock.
- Investigation create retries an incomplete run directory. Status and inspect
  JSON omit local filesystem paths. Learning apply stops after a failed expert
  write and reports `partial` with a non-zero CLI exit.
- `deepr migrate` defaults to the configured reports root. Research traces write
  under the runtime data root.
- Reserved Windows device names (`CON`, `NUL`, `COM1`, and similar) are
  rejected as expert slugs, identifiers, job ids, and storage filenames.
- MCP tool errors redact provider keys before they are returned to the host.
- Webhook and instruction-signing HMAC comparisons treat malformed signatures
  as invalid instead of raising.
- Unreadable concept or edge graph files are no longer treated as empty.
  Later indexing refuses to overwrite the surviving files.
- Cost dashboard cache flush no longer treats a swallowed save error as
  success and drop the in-memory buffer.
- Cost daily-total property tests no longer fail when a recording loop
  crosses UTC midnight.
- Web research completion settles the reservation before the queue result
  write so `job:{id}:completion` cannot be stolen and leave a hold open.
- Belief event logs use the interprocess JSONL append lock, snapshots fsync,
  and a malformed edge fails closed instead of being dropped on the next save.
- Investigation create retries when `plan.json` exists without `state.json`.
  Artifact keys reject Windows reserved device names.
- Nested dashboard routes serve the SPA as HTTP 200. Portrait files prefix
  reserved Windows device stems and the static portrait route rejects them.
- Parent-budget consume replay preserves a real `$0` settlement instead of
  substituting the child ceiling.

- Restored fail-closed production blocks for Codex, Grok Build, and Antigravity
  plan adapters. Hardened argument builders remain defense-in-depth fixtures;
  only Claude Code currently satisfies Deepr's native-tool and authenticated
  paid-extra-usage-off gates.
- Registered the existing pause and resume task handlers in MCP discovery,
  restoring the documented 36-tool catalog while keeping both write-class
  tools outside read-only profiles.
- Updated the blocking dependency-audit environment to pip 26.2 after
  `PYSEC-2026-3721` made the runner-provided pip 26.1.2 fail the clean audit.

- The installed `deepr-mcp` entrypoint no longer imports optional DOCX and
  Azure storage implementations during startup. The local read-only Agent
  Plugin profile now runs from a core-only wheel installation.
- `expert cleanup --apply` no longer deletes a v2 expert that sourced, studied,
  or briefed but never absorbed. Unreadable `beliefs.json` is treated as data,
  not emptiness.
- A present but unreadable position ledger is no longer treated as a new
  expert. `expert brief` refuses before the model call instead of overwriting
  the torn history.
- `expert graph` and `expert practice` now refuse the same way status already
  reports: they do not write an unformed graph or a practice with no cited
  brief. `--show` is read-only. An unreadable `self.json` is not replaced.
- `expert source` uses the acquire exit code and reports failed fetches.
  A lock-skipped absorb exits 2. `expert retain` refuses non-UTF-8 sources
  instead of hashing replacement characters. Fleet health counts only active
  corpus sources.
- Empty, ungrounded, or uncited briefs no longer write over a previous brief,
  close the position ledger as not-restated, or exit 0 on `--json`.
  `expert brief` refuses before any write. `expert viva` refuses a parseable
  brief that holds no positions.
- `get_current_confidence` can evaluate decay at a requested instant. Digest,
  OKF, and perspective history no longer apply today's decay to a past record.
  Naive stored timestamps no longer crash decay.
- Consult `--plan a,b,c` walks the list and uses the first backend that is
  both unexhausted and safety-eligible, instead of dying on the first blocked
  name.
- `expert status` and the web stages API count only active corpus sources.
  A schema header or fully superseded index no longer looks like a retained
  corpus.
- One brief can no longer leave two live versions of the same position thread.
- Untitled study findings with different payloads keep distinct identities
  instead of collapsing onto the stub title `failure finding`.
- A brief is not `done` unless every position cites at least one finding.
- A present but unreadable spend wallet fails closed instead of restoring the
  larger provider cap.
- `expert improve --execute` skips metered-gated `discover-gaps` and exits
  non-zero when a real execute step fails.
- `expert delete`, `export`, `import`, `fill-gaps`, `validate-citations`, and
  `discover-gaps` exit non-zero on error instead of printing and returning 0.
- Fleet status marks a Windows `.cmd` plan CLI as blocked when Deepr will not
  launch the shim. MCP list-expert failures are `isError`. Expert Hub no
  longer treats zero studied findings as the belief count. Temporal `valid_at`
  keeps edges that only recorded `observed_at`. Trace JSON opens as UTF-8.
- Fleet health no longer hardcodes `beliefs=0` or crash on never-consulted
  experts.

## [2.49.2] - 2026-08-13

### Changed

- Restored the README's product-first web story with current captures of the
  25-expert flagship hub and an evidence-rich expert profile. Spend controls
  remain visible as supporting proof instead of the only product image.
- Screenshot QA now selects experts from the current fleet summary fields,
  accepts a deterministic preferred expert, and can frame content without the
  fixed status bar.

### Fixed

- Process-only spend caps no longer contaminate immutable checkout `.env`
  provenance. A temporary tighter cap still binds that process, but a later
  process can read the unchanged checkout policy without a false widening
  failure.
- Long expert domains no longer collapse into an unreadable narrow column in
  the profile claims table. The table now preserves useful statement and
  domain widths, scrolls on smaller viewports, and clamps long domain labels.

## [2.49.1] - 2026-08-13

### Fixed

- Profile migration now normalizes numeric schema strings before comparing
  versions, rejects fractional, invalid, and future schema versions, and uses
  the same validation for direct deserialization. A valid legacy profile with
  `"schema_version": "4"` no longer crashes during migration, and malformed
  versions can no longer be truncated into a supported schema.
- Profile migration now re-reads the document while holding the same file lock
  used by normal saves. A concurrent save that completes while migration is
  waiting can no longer be overwritten by the stale pre-lock profile.

## [2.49.0] - 2026-08-13

### Added

- Added an attended metered-spend wallet with exact-cent, additive funding via
  `deepr budget credits add` and its `budget fund` alias. The operator chooses
  the cumulative amount, every later settled metered dollar and active hold
  draws down the same cross-provider balance, and there is no overdraft,
  automatic refill, or calendar reset. Each paid job still requires its own
  finite confirmed ceiling and durable reservation.
- Added explicit `flagship` and `standard` expert roster tiers plus
  `deepr expert roster feature`, `unfeature`, and `list`. The Expert Hub opens
  on the 25-expert flagship roster and can reveal the complete standard roster.
  Cards expose standpoint, positions, studied findings, retained sources, and
  portrait readiness from durable state without making a semantic quality
  verdict.
- Added an accepted design and ADR separating cumulative wallet authority,
  provider-side account controls, calendar ceilings, and per-job reservations.

### Changed

- Removed the universal `$2` attended-grant maximum. Existing expiring grant
  files do not migrate into persistent wallet authority; the operator must
  fund the wallet explicitly after upgrading.
- Cost status surfaces now show wallet authorization, cumulative drawdown,
  active holds, availability, independent calendar exposure, and the maximum
  currently authorizable new paid call. Provider prepaid or hard-stop state is
  labeled separately because local wallet funding does not buy or verify
  provider credits.
- Verified provider-side hard limits and the Deepr wallet now apply together.
  Neither can widen or replace the other, open postpaid accounts remain
  blocked, and the tighter effective boundary wins while wallet drawdown
  remains cumulative across provider calendar rollovers.
- The reference fleet now has an explicit 25-expert flagship set. Sparse
  flagship experts were sourced and studied with confined local Ollama
  capacity, then briefed, profiled, graphed, and given local portraits without
  metered model calls.
- Refreshed the README CLI screenshot around a `$200` wallet, a separate `$4`
  job ceiling, a `$5` independent monthly ceiling, disabled automatic refill,
  and explicit provider-hard-stop status. Removed the earlier Expert Hub image
  from the README because it no longer represented the current flagship roster.
- Kept Agent Plugin packaging aligned to the published 1.0.0 specification and
  completed the knowledge-export migration to OKF 0.2. Host-specific profiles,
  remote routes, steering, and external computer control remain planned.

### Fixed

- Metered report absorption now releases only the selected provider credential
  and constructs the exact owned client while that scoped release is active.
  Lazy client construction can no longer happen after the key is quarantined,
  and every exit path restores quarantine.
- Local expert study now uses the native Ollama investigation backend with a
  bounded `num_ctx` option, native JSON response mode, and an exact local-only
  attestation. OpenAI-compatible parameter translation can no longer silently
  expand a local context window into an excessive memory allocation, and a
  valid local run no longer depends on prose-only JSON compliance.
- Reservation admission now reads one locked spend-policy snapshot, binds the
  wallet identity into each hold, checks cumulative wallet consumption
  independently from UTC day, week, and month windows, and refuses ledger
  rollback below the wallet baseline.
- Corrected GPT-5.6 Terra and Luna from preview-era token rates to the current
  official GA rates: Terra is `$2.50/$0.25/$15` and Luna is
  `$1/$0.10/$6` per MTok in input, cached-input, and output order.
- Reconciled the current README, roadmap, architecture, capacity, quick-start,
  features, expert, MCP, supported-surface, model, council, vision, and threat
  model guides with the v2.49 contract. They now distinguish a complete but
  execution-blocked attended transaction from a shipped provider verifier,
  classify wallet authority separately from provider credit, remove stale
  release-gate labels, and use the current provider model defaults.

## [2.48.0] - 2026-08-13

### Added

- Registered the self-serve OpenAI GPT-5.6 family with official API IDs,
  context and output limits, cached-input prices, and the full-request price
  multipliers above 272K input tokens. `gpt-5.6` resolves to GPT-5.6 Sol;
  Terra and Luna remain explicit cost and capability tiers.
- Registered Grok 4.6 and Grok Build 0.1 with official xAI standard and
  long-context rates. Generic Grok flagship aliases resolve to 4.6, while the
  documented `grok-code-fast` aliases resolve and settle as Grok Build 0.1.

### Changed

- OpenAI task defaults now use GPT-5.6 Sol at the same base $5/$30 per MTok
  rates as GPT-5.5. Cost-sensitive quick and fact-check routing remains on
  Grok 4.3 rather than silently paying the newer flagship rate.
- Anthropic research defaults and generic Opus aliases now use Claude Opus 5.
  Sonnet 5 uses Anthropic's now-permanent $2/$10 per MTok rates, with matching
  prompt-cache pricing, instead of the canceled future $3/$15 increase.
- Refreshed the provider verification matrix through 2026-08-13. Gemini's
  current GA registry already matched official documentation. Microsoft lists
  GPT-5.6 in Foundry, but Deepr keeps Azure choices deployment-specific until
  pricing and adapter behavior are verified for that account boundary.
- Expert consult now defaults to local Ollama. Explicit safety-eligible plan
  quota remains available, while CLI, MCP, and A2A API consult requests return
  a typed block before transaction or provider-client construction. Legacy
  consent flags cannot enable API spend.

### Fixed

- **Attended grants now follow canonical cost-state isolation.** The grant file
  lives under `DEEPR_COST_DATA_DIR` with the ledger and durable reservations.
  An isolated validation or screenshot process can no longer write temporary
  authority into the user's live runtime-data root.
- Corrected Grok 4.5 cached input from $0.50 to the official $0.30 per MTok
  short-context rate. Its 200K-token long-context rate now derives as $0.60.
- Corrected the Anthropic informational table so current-turn thinking uses
  the output-token rate. Runtime settlement already uses Anthropic's inclusive
  `usage.output_tokens`, but the table no longer invites an input-rate mistake.
- Added regression coverage for every new alias and exact long-context
  threshold so preflight reservations and settlement cannot disagree.
- Accepted Ollama's official `cloud.source="both"` proof as persistent-config
  local-only authority. A server with both `server.json` and environment cloud
  disablement no longer makes local consult fail with a wrapped connection
  error; environment-only disablement remains blocked.

## [2.47.0] - 2026-08-12

Attended API work is usable without turning a small ceiling into standing or
per-call permission. A grant is one $2-or-less total drawdown, and local or
verified prepaid-plan work remains $0 at the margin.

### Added

- **The v2 expert layer is reachable over HTTP** (`deepr.web.expert_v2_api`).
  Twelve read-only routes: the self-account, positions, position history,
  findings, perspective, practice, examination, evidence graph, corpus, stage
  contract, fleet health, and the retained text of a source by sha - the one
  that lets a claim reach the sentence it rests on. A source is addressed by
  sha256 and nothing else, checked before it reaches a path. Absent is 404 and
  empty is 200, because "this expert holds no views" is a claim about the
  expert rather than about the pipeline.

- **Experts choose how they are depicted, and it is rendered locally**
  (`scripts/render_expert_portraits_local.py`). A portrait comes from the
  expert's own `appearance` through a fully local model: $0, offline, no
  metered image API. The prompt goes through `_build_prompt` rather than using
  the bare appearance, because the appearance describes a situation - passing
  it raw produced a correct, beautiful, unusable image with no face in it.

- **Portraits render automatically, locally, for any new expert**
  (`deepr.experts.local_image_cli`). `DEEPR_LOCAL_IMAGE_CLI=artomate` makes a
  local image binary a first-class $0 provider, and `expert profile` renders a
  portrait as soon as an expert has described how it wants to look. A local
  binary is attestable in a way a loopback HTTP endpoint is not - there is no
  endpoint to impersonate and no credential to forward - so it is exempt from
  the metered gate that keeps `DEEPR_LOCAL_IMAGE_URL` blocked.

- **Attended API spend with one hard total drawdown**
  ([attended-spend.md](design/attended-spend.md)). `deepr budget allow` requires
  the amount typed back, expires automatically, and cannot exceed $2. Every
  later settled API dollar and active paid hold consumes the same grant from
  its issue-time baseline, regardless of provider or UTC window rollover.
  Earlier spend does not consume a new grant. Local and admitted prepaid-plan
  work records $0 and does not draw it down. `deepr budget revoke` restores the
  freeze immediately.

- **An exact attended OpenAI client binding for report absorption.** The client
  is constructed inside Deepr and bound to the live provider-scoped grant,
  credential fingerprint, official endpoint, exact priced model, zero hidden
  retries, disabled redirects, and disabled ambient proxy configuration. Every
  field is rechecked before each request. Generic or injected paid clients stay
  blocked.

- **Notes on a sibling project**
  ([what-ai-proxy-teaches-deepr.md](design/what-ai-proxy-teaches-deepr.md)).
  Two independently built systems converged on temporal validity and
  provenance-per-claim; the thing the other has and Deepr does not is a
  consolidation pass that learns from being used rather than only from reading.

### Changed

- **Portable-format claims now follow the current specifications.** The Agent
  Plugin roadmap targets the published 1.0.0 specification's fixed `plugin.json`,
  `skills/`, and `mcp.json` locations, canonical schemas, path containment,
  `PLUGIN_ROOT`/`PLUGIN_DATA`, and no-secret package rules. The shipped
  `deepr-okf-profile-v1` surface is now described honestly as a legacy
  OKF-style derived view rather than current OKF 0.2 conformance; migration to
  0.2 provenance, lifecycle, reserved-file, and generation fields remains
  planned.

- **The web UI shows what an expert is.** It rendered every expert as
  `document_count`, `finding_count`, `gap_count` and `$0.00 spent`, because
  those were the only fields the API served, so forty-nine experts looked
  identical. The roster now leads with the name the expert chose and its
  subject, carries the study's real counts, and sorts so an expert that has
  read something and landed somewhere comes first rather than alphabetically.
  Tiles stay at that level deliberately; the standpoint is one click away,
  where there is room to read it.

- **Design tokens.** A 13px interface type scale, where 87% of the app was two
  sizes with 76 arbitrary `[10px]`/`[11px]` escapes below them; dark surfaces
  lighter than the background instead of identical to it; tabular figures
  scoped to machine data rather than applied to prose. This is the Phase 2 pass
  `docs/design/web-ui-refinement.md` scoped and never built.

- **README screenshots are screenshots.** The web images were drawn rectangle by
  rectangle with Pillow by `scripts/render_web_demo_screenshot.py` - wrong
  accent, wrong font, no logo, stat values as Python string literals - and
  presented as the product. The expert hub is captured from a running instance
  against the real fleet. The CLI image now records the verified $2 grant,
  exact $0.011031 settlement, expert improvement, and revocation without a
  fictional-data disclaimer.

- **All cost surfaces agree on attended authority.** `budget status`, `costs
  show`, the web cost API, status bar, overview, and cost-intelligence page now
  report the same total grant spend and remaining balance rather than a frozen
  $0 monthly cap or misleading calendar-window balances.

- **Attended grants cannot authorize unattended execution.** MCP tool handlers
  ignore attended authority, and scheduled sync, sync-all, gap routing, and the
  loop paths that reuse them refuse API execution. They continue to use only
  admitted local or prepaid-plan capacity.

- **Live bounded-spend validation.** On 2026-08-12, a $2 OpenAI grant improved
  the Knowledge System Evaluation expert from 0 to 20 canonical claims. One
  extraction and five short semantic checks settled to exactly $0.011031,
  leaving no active or unresolved hold. The grant was revoked after the check.

### Fixed

- **Attended credential identities use a keyed fingerprint.** The exact-client
  binding now derives its in-process credential identity with
  PBKDF2-HMAC-SHA-256 and an ephemeral salt instead of applying raw SHA-256 to
  the API key.
  Exact change detection remains intact without retaining the API key or its
  raw digest in the attestation.

- **`costs doctor` now understands paid expert-absorb artifacts.** The live
  attended run settled all six calls correctly but the diagnostic labeled the
  $0.011031 unexplained because expert absorption persists expert state rather
  than a research report directory. Only the exact paired `expert_absorb.*`
  source and `research_expert-absorb-*` task identity receives an intrinsic
  `expected_non_report` disposition. The append-only event and provider receipt
  remain visible, while partial or mismatched identities still fail closed for
  review.

- **Position survival was stuck at 1** (`deepr.experts.position_ledger`).
  `survived()` counts the distinct corpus states a position has been re-derived
  over - "the number that makes elapsed time into evidence". Restating a
  position identically deliberately adds no version, and the code recorded the
  new corpus by *overwriting* the version's fingerprint rather than
  accumulating. So the best-corroborated case - a position reached again and
  again from material it had not seen - reported the same survival as one
  written once and never revisited. The comment above the line already said
  "survival is counted by fingerprint, so the evidence is kept"; the code
  discarded it. Versions now carry `corroborated_over` alongside the corpus
  they were first formed over, and identical restatements still add no version.

  Survival counts from the next study rather than retroactively: the study
  outcomes already on disk predate the fix that stamps a fingerprint on them.

- **Confidence decay could raise confidence** (`deepr.experts.beliefs`).
  `get_current_confidence` computed `now - updated_at` and fed it to
  `exp(-rate * days)`. A belief stamped in the future gives a negative elapsed,
  the exponent turns positive, and the trust ceiling then pinned the result at
  the maximum: a belief stored at 0.50 came back as 0.60, so the one record
  with a reason to be distrusted read as maximally trustworthy. Clock skew
  between machines writing to a synced expert folder is the realistic cause.

- **Watches left the practice silently** (`deepr.experts.research_practice`).
  Stale watches were dropped and the list truncated to its cap with no record
  of either, so a practice read as twelve deliberately chosen sources whether
  or not it had ever been asked to choose. Both departures are now recorded in
  `dropped_watches` with the reason.

- **`expert migrate` counted conflicts without naming them.** The report
  iterated `changed or attention`, which picks the first truthy list rather
  than the union, so an expert that only had conflicts was counted in the
  summary and never printed.

- **A re-profile renamed an expert that already had a name**, and four experts
  profiled in one pass converged on Marlow, Marlow, Marlow Chen and Marlowe. A
  council in which two members share a name cannot attribute a disagreement,
  and anything citing Keel or Cairn by name pointed at nobody after the pass
  that replaced them. The profile prompt is now shown the names its colleagues
  already answer to, and a name once answered to is kept.

- **Every portrait was the same man in a blazer.** The subject clause only ran
  in the fallback branch, so an expert that had described a scene - a loading
  dock at dusk, a desk of card indexes, a field of survey stakes - left who was
  standing in it unstated, and the model supplied its own default eight times
  running. The house style made it worse by specifying "high-end SaaS avatar"
  and "ultra-professional and trustworthy", which overwhelmed the scene
  entirely. The style now carries framing, light and palette only, with
  explicit negatives, and the subject is stated from a name-seeded rotation so
  an expert looks like itself on every re-render.

- **The roster reported 0 findings for every v2 expert**, because
  `finding_count` is the v1 counter. Keel read "14 positions, 0 findings" - an
  expert that appeared to have invented its views. It has 98.

### Removed

- `portrait_path` from `deepr.experts.expert_layout`, which returned
  `<expert>/self.png` while portraits actually live under
  `runtime_data_path("portraits")`. A path helper pointing somewhere nothing
  writes is worse than no helper. Also removed the unused
  `EXPERT_LAYOUT_SCHEMA_VERSION` and `is_migrated`, and consolidated the three
  hardcoded evidence-graph paths onto `evidence_graph_in`.

## [2.46.0] - 2026-08-11

An expert stops being a list of retrieved claims and becomes something that
holds a view, can say how it came to it, and can be examined on it.

2.45.0 made an expert's measurements honest. This release gives it something to
be honest about: a standpoint of its own, a record of every view it has held
and what moved each one, and an examination that separates what it can answer
from what nobody can.

### Added

- **A position ledger** (`deepr.experts.position_ledger`,
  `hold/history.json`). Every view an expert has held, appended with what moved
  it and the corpus it was formed over. Positions carry a durable identity
  (`deepr.experts.record_identity`) so a falsifier registered today still
  refers to the same question after a re-brief.

  Identity alone was not enough. A brief with no memory of its own prior
  questions rephrases them, and a content-derived id then matches nothing:
  the same corpus briefed twice produced 7 different questions and restated 0
  of 9. Showing the brief its prior positions fixed it - 7 revised, 0 dropped.
  A falsifier clock started before that would have reset itself every run
  while appearing to work.

- **A viva** (`deepr.experts.viva`, `viva_session`, `deepr expert viva`).
  Examiners holding other standpoints put questions to the expert. The valuable
  output is not a score: it is the split between what is answerable from
  material the expert has not read yet - a reading list - and what nobody
  currently knows, which is a research frontier.

- **A perspective graph** (`deepr.experts.perspective_graph`, `became/`). The
  biography of a viewpoint: standpoints, shifts, encounters, commitments and
  pursuits. Distinct from the evidence graph
  (`deepr.experts.evidence_graph`), which answers "why do you think that";
  this answers "who are you and what moved you". Having a history is what
  distinguishes an experienced expert from a new one.

- **A research practice** (`deepr.experts.research_practice`, `attend/`).
  Pursuits an expert is chasing, watches on sources worth staying current with,
  and standing interests. Watches are earned from evidence rather than ranked
  by a model.

- **A self-account** (`deepr.experts.expert_profile_card`, `self.json`). The
  expert's own name, standpoint, preferred lens, open questions, known
  weaknesses, voice, what it would be glad to be asked, and how it wants to be
  depicted. Shifts are appended, never rewritten.

- **A stage contract** (`deepr.experts.stage_contract`, `deepr expert status`).
  Presence is not validity. A synthesis that timed out still wrote a brief
  holding zero positions and exited 0; the next stage read it, found it
  parseable, and produced a standpoint about the pipeline failing rather than
  about the subject. Stages now report `failed` - the artifact exists and
  carries nothing - separately from `blocked` and `ready`.

- **Key quarantine** (`deepr.security.key_quarantine`). Metered API keys are
  moved out of `os.environ` into a `DEEPR_QUARANTINED_` prefix at startup, so
  no client library can pick one up. Checking for keys is a policy; removing
  them is a property.

- **Model provenance** (`deepr.experts.model_provenance`). Work is ranked by
  the *weakest* model in its chain, and an unknown model never satisfies a
  floor.

- **Adaptive plan capacity** (`deepr.experts.backend_pool`,
  `deepr.backends.quota_headroom`). An exhausted plan is dropped from rotation
  for the rest of a run and never persisted, since quota returns. Capacity
  exhaustion is recorded as itself: "the corpus had nothing to say" and "I
  could not ask" are different outcomes and now survive into the artifact.

- **Source discovery** (`deepr.experts.corpus_search`,
  `deepr.experts.query_proposal`). An expert can find candidate sources rather
  than waiting for someone to name URLs.

- **`deepr expert migrate`**, which moves experts to the current layout. Dry
  run by default; never overwrites; reports a non-empty directory instead of
  deleting it.

- **Experts choose how they are depicted** (`appearance` in `self.json`). The
  portrait prompt described the subject an expert studies, with a hash-seeded
  demographic rotation for variety, so two experts on one domain with opposite
  standpoints rendered nearly identically - backwards for the thing a portrait
  is for. An expert that chooses its own name now chooses its own face, and the
  old prompt remains the fallback for an expert with no self-account.

### Changed

- **Expert directories are named from the expert's point of view**
  (`deepr.experts.expert_layout`, `deepr.experts.expert_migration`,
  `deepr expert migrate`). `study.json`, `brief.json`, `positions.json`,
  `profile_card.json`, `practice.json` and `viva.json` were named after the
  commands that wrote them, so a directory listing said which processes had run
  rather than what the expert was. Two were worse than process-named:
  `brief.json` and `positions.json` were the same subject stored twice with no
  indication of which was current, and `profile.json` and `profile_card.json`
  were different things sharing a word. Now `self.json`, `noticed/`,
  `hold/current.json` and `hold/history.json`, `became/`, `attend/`, `met/`.
  `corpus/` keeps its name, being already named from the expert's side.

  Reads resolve the old path when only the old one exists, so the fleet
  migrated without a flag day. Verified by computing health for all 57 experts
  from a pre-migration backup and from the migrated fleet: **0 of 57 differ**,
  with identical fleet totals (70 positions, 499 findings, 147 sources).

  `beliefs/` and `knowledge/` were on the list of dead v1 directories until a
  dry run over the real fleet found content in 38 and 35 experts respectively -
  about 4MB of live belief ledgers, event logs and digests. They are untouched.
  The migration reports a non-empty directory instead of deleting it, which is
  the only reason that was caught.

### Fixed

- **Early stopping could skip a search arm.** `every_arm_tried` compared
  against a hardcoded 5 while `ARMS` held 6, so a plan carrying all six could
  satisfy the gate with one arm never run, and which arm got dropped was
  whatever the interleave left last. Comparing against `len(ARMS)` would have
  been worse: `plan_queries` emits no terminology queries for many subjects, so
  the gate would never open and every query would run - the roughly
  120-request burst that got three builds rate-limited. Coverage is now judged
  against the arms the plan actually contains.

- **Fleet health sorted backwards** against its own heading, so within a grade
  the experts most in need of sources sat at the bottom of a list whose purpose
  is showing what needs attention.

- **Sixteen tests had an expiry date.** Freshness is `now - knowledge_cutoff`
  checked against thresholds that are fractions of domain velocity, and those
  tests hardcoded a fixed date - which pins a date, not a band. It read as
  fresh when written, crossed into aging at 45 days of real elapsed time, and
  four tests that index into `proposals[0]` began asserting against a
  different proposal. Nothing in the suite had changed. Cutoffs are now
  expressed as an age with the intended band named (`tests/expert_time_helpers`).

- **Capacity exhaustion no longer silently degrades a study.** A run that could
  not ask now says so instead of reporting a thin result.

## [2.45.0] - 2026-08-07

Experts stop reporting numbers that are not true. The v2 stack from 2.44.0 was
sound in shape and wrong in several of its measurements; this release corrects
them, connects the studied layers to the verb the product is named for, and
gives an expert a way to decide what to read.

### Added

- **Corpus independence** (`deepr.experts.corpus_independence`): effective
  source count as the Hill number of order 1 over origin shares. Three pages
  from one publisher score 1.0 against a nominal 3, computed with no model and
  no network, so a corpus fails before a study spends anything on it. Reported
  rather than refused: studying a thin corpus and saying it is thin beats
  refusing and leaving the operator with nothing.
- **Source cards** (`deepr.experts.source_card`, `deepr.experts.card_pass`):
  one card per document recording what it is, what it establishes, what is
  notable and where it stops. Bounded (measured at 14.6% of corpus bytes),
  incremental (adding a source costs one call; an unchanged corpus costs
  none), and anchored (35 of 36 claims grounded verbatim on the live run).
- **Consult context** (`deepr.experts.consult_context`,
  `deepr.experts.briefed_perspective`): a briefed expert now answers from its
  brief, carrying orientation, the positions the question touches with their
  falsifiers and unresolved dissent, the findings behind them, and the
  retained passages. Measured at 11,082 chars of evidence against the roughly
  4,000 the belief path allowed. Coverage is three-way (grounded, partial,
  uncovered) so "I have no position but here is what bears on it" is sayable.
- **Acquisition planning** (`deepr.experts.acquisition_plan`): six query arms
  emitted by template rather than requested from a model, because prompting a
  searcher to broaden has been measured not to work while changing what the
  mechanism retrieves does. The adversarial and genre arms run whether or not
  anything asks for them.

### Fixed

- **Cross-source comparison was impossible by construction.** Chunks never
  packed more than one source and the chunk budget measured on a local 14B was
  applied to every capacity tier. A contention lens reporting 40 findings was
  reporting 40 documents disagreeing with themselves. Chunk size is now a
  property of the capacity tier and sources pack up to that budget; the same
  corpus and lens went from 0 to 4 findings drawing on more than one source.
- **`expert acquire` was not idempotent.** `fetched_at` sat inside the
  content-hashed body, so refreshing an unchanged page created a second entry
  and every corroboration count inflated with the refresh cadence.
- **Anchor provenance was misattributed.** Findings were grounded against the
  whole corpus rather than the chunk the lens saw, so an anchor resolved to
  whichever source sorted first among those containing it, and the coverage
  report then called the true source untouched.
- **Citations went through finding titles**, which collide and truncate. One
  citation could claim every finding sharing a string while a long title could
  never match at all. Citations now resolve by stable finding id.
- **`expert study` exited 0** when every finding was unverifiable and reported
  `ok` when most chunks failed. Both are indistinguishable from a clean run to
  a scheduler.
- **h2 pinned past CVE-2026-71554** in both pyproject and the lockfile.

### Changed

- Grok is confined at dispatch rather than execution-blocked: native tools are
  stripped and web access disabled in the argv. The guard tests now assert the
  property (blocked, or provably confined, never neither) rather than the flag.
- House style is enforced rather than requested: en dashes, em dashes and curly
  quotes are normalized out of brief fields.

### Expert v2 development included in 2.45.0

Experts stop being fact ledgers. This release lands the first executable slice of
the v2 expert architecture: an expert now keeps the material it learned from, can
read that material several ways, and renders what it found as a notebook rather
than a confidence-sorted bullet list.

#### Added

- **Corpus retention** (`deepr.experts.corpus_store`): sources are kept
  content-addressed under the expert, with origin identity, publisher, and trust
  class. Previously `absorb` extracted atomic claims and discarded the text, so
  no expert could re-read what it learned from, show the passage behind a claim,
  or be re-derived when understanding of a field changed. Idempotent by content,
  so a refresh cadence neither duplicates storage nor inflates origin counts;
  superseding never deletes, so change stays visible.
- **Study lenses** (`deepr.experts.study_lenses`): nine domain-agnostic lenses on
  two axes. Interrogation lenses (mechanism, failure, contention, change,
  absence) are ways of reading; perspective lenses (economic, operational,
  human/cultural, adversarial, institutional) are who is reading. A mechanical
  guard plus a pinned test refuse any lens prompt that names a subject matter.
- **The study pass** (`deepr expert study`, `deepr.experts.study`): runs each
  lens over the retained corpus independently, emitting typed findings anchored
  to source text. Reads the corpus, never the belief store. Proposes; never
  writes. An anchor that cannot be located is labeled, not deleted.
- **Coverage reporting** (`deepr.experts.study_coverage`): what a pass read,
  what it never read, and which sole-source origins nothing cited. Relevance
  ranking surfaces what many sources say and buries the lone source that would
  change the conclusion; this makes that visible.
- **Notebook render** (`deepr.experts.notebook`): sectioned study document in
  reading order - how it works, what breaks, where sources disagree, what is
  missing - with confidence off the headline and coverage stated in the body.

#### Fixed

- Belief dedup routing was polarity-blind, so "X ships in v2" and "X does not
  ship in v2" scored as near-identical. Combined with the new provenance merge,
  a contradicting source could lift the tertiary trust ceiling from 0.60 to 0.80
  as if it were corroboration. The polarity guard now tokenizes on word
  characters, so punctuation-adjacent negations ("is not, in fact, current") no
  longer slip past.
- A revised belief kept the prior `source_type` and `grounding_assurance`,
  attributing rewritten text to a source that never asserted it.
- MCP `knowledge_empty` defaulted to `True` and was corrected only inside a
  suppressed exception, so an unreadable manifest reported a populated expert as
  empty. Hosts skip consults on that field. Unknown is now distinguishable from
  empty via `claim_count_known`.
- `expert improve --execute` help offered a `--api` flag the command does not
  define, and did not say that the step it runs is metered-gated and fails
  closed while paid dispatch is frozen.

#### Documentation

- [Expert v2 architecture](design/expert-v2-architecture.md): an expert is a
  maintained corpus, study notes derived from it, positions it will defend, and a
  record of how those changed, with atomic claims demoted to a retrieval index.
- [Expert insight layer](design/expert-insight-layer.md): the missing reasoning
  stage between acquisition and storage.
- [Expert evidence base](design/expert-evidence-base.md): four literature
  reviews (expertise science, knowledge management, agent memory, analytic
  tradecraft) with what they support, what they contradict, and what not to
  build. Includes findings that went against choices already made here.

#### Known limitations

- Perspective lenses are provisional. Two independent studies found expert
  personas do not improve factual accuracy; the claim that they surface
  *different content* is untested, and they ship pending a matched-token-spend
  comparison against N-sample self-consistency.
- Displayed belief confidence remains largely a policy constant, and the
  calibration harness has not produced a non-degenerate curve. Do not read a
  confidence value as a probability.

### Earlier development included in 2.45.0

#### Fixed

- A2A lightweight HTTP transport no longer labels non-2xx responses as
  `OK`, and incomplete or timed-out request bodies/headers return explicit
  JSON `408`/`400`/`500` instead of a silent TCP close.
- `deepr doctor` queue lifecycle warnings now include concrete remediation
  commands (`jobs list`, `jobs cancel`, `costs doctor`) without mutating
  queue or spend state.
- Dependency audit: `cryptography` 50.0.0 and frontend npm high-severity
  advisory fixes (`brace-expansion`, `socket.io-parser`).

#### Changed

- Research Studio surfaces a paid-API-freeze banner, blocks submit while frozen,
  and steers operators to local/plan expert workflows.
- Dashboard status bar shows monthly exposure threshold markers (50/80/95/100%)
  when money state is known.
- README CLI and web demo screenshots regenerated for doctor/MCP preflight and
  freeze-aware dashboard posture.
- ROADMAP Next Order Of Operations adds an explicit version ladder from
  v2.43.x through v3.0 and beyond (dependency order, no calendar estimates).
- Consult stored-belief packets disclose recent archive/revise invalidations as
  non-current history, and synthesis prompts forbid treating `[invalidated]`
  lines as live facts (forgetting-aware / TKG invalidation research).

## [2.43.1] - 2026-08-02

### Changed

- `deepr doctor` includes offline MCP host-interop conformance under the MCP
  category (`deepr mcp conformance` form and side-effect rollup, $0).
- MCP interop checklist, MCP README, and agent-guide operator preflight point
  hosts at `deepr mcp conformance` as the dual-era proof gate (v2.43.0 baseline).
- Supported Surface status advanced to v2.43.1 with doctor MCP preflight as a
  first-class host-interop check.

## [2.43.0] - 2026-08-02

### Added

- [Approach contract](APPROACH.md): normative open-source method claims,
  refusals, capacity classes, epistemic state, and composition model. Linked
  from the README, docs index, and roadmap.
- Offline MCP host-interop conformance rollup: `deepr mcp conformance`
  (`deepr-mcp-conformance-v1`). Aggregates dual-era protocol constants, offline
  consult form checks, remote smoke and managed-conversation fail-closed
  postures, registration-manifest offline shape, and the capabilities map.
  No network, no model, `$0`. Documented in
  [MCP_AGENT_TEST_GUIDE.md](MCP_AGENT_TEST_GUIDE.md) and
  [SUPPORTED_SURFACE.md](SUPPORTED_SURFACE.md). Dual-era MCP `2026-07-28`
  support remains the protocol baseline from v2.41.0; this release makes the
  offline proof operator-facing and machine-checkable.

### Changed

- Supported Surface status advanced to v2.43.0 / 2026-08-02 with dual-era MCP,
  offline conformance, spend dispositions, and parent-budget substrate
  language. Plan-quota operator guidance clarifies empty
  `ANTHROPIC_API_KEY` process masking so `.env` cannot reintroduce a metered
  credential.
- Demo CLI screenshot and render script for README (fictional session data).

## [2.42.0] - 2026-07-31

### Added

- Durable spend dispositions for settled cost events without report artifacts
  (`spend_dispositions.jsonl`). `deepr costs doctor` now reports matched,
  disposed, and unexplained buckets and fails only on unexplained spend.
- `deepr costs dispose`, `deepr costs dispose-unexplained [--apply]`, and
  `deepr costs dispositions` for forensic close-out without rewriting the
  append-only ledger or calling providers.
- Design note [docs/design/spend-dispositions.md](design/spend-dispositions.md)
  and reconciliation report
  [docs/dev/orphaned-spend-reconciliation-2026-07-31.md](dev/orphaned-spend-reconciliation-2026-07-31.md)
  closing ROADMAP P0 orphaned-spend forensics ($41.16 disposed, $0.00
  unexplained).
- Offline maximum-charge contract evaluator
  (`deepr.experts.maximum_charge_contract`) for the metered expert-chat
  re-enable path: exact unit maxima, registry pricing, posture and identity
  fields, rejection of averages, $5 absolute ceiling. Metered chat remains
  fail-closed (`METERED_EXPERT_CHAT_EXECUTION_ENABLED=False`).
- Shared parent budget transaction substrate
  (`deepr.experts.parent_budget_transaction`) for multi-call metered lifecycle
  runs: nested child admission under one ceiling, dispatch marks, settle or
  conservative consume, freeze on overrun. Metered mutations remain fail-closed.
- Durable parent budget journal (`deepr.experts.parent_budget_store`) with
  append-only events and run replay for crash forensics.
- `DurableParentBudget.open(..., require_complete_contract=True)` binds an
  offline maximum-charge envelope to the parent open event before nested
  admissions.
- `deepr costs parent-budget` lists journal events or replays one run id.
- `open_gated_lifecycle_budget` adoption entrypoint for known gated metered
  lifecycle surfaces with a required complete maximum-charge envelope.

## [2.41.0] - 2026-07-31

### Added

- MCP `2026-07-28` protocol revision support. The server is now dual-era per
  the spec's versioning rules: modern clients negotiate per request via
  `_meta` (`io.modelcontextprotocol/protocolVersion` +
  `io.modelcontextprotocol/clientCapabilities`) with no handshake, while
  legacy clients keep the `initialize` path with real version negotiation
  (`2025-06-18`, `2025-03-26`, `2024-11-05` echoed; anything else answers
  `2025-06-18`).
- Mandatory `server/discover` RPC on both transports: supported versions,
  capabilities, server identity, LLM instructions, and cache hints in one
  cacheable result.
- Modern result envelope: `resultType: "complete"` on every modern result,
  server identity in result `_meta`, and required `ttlMs`/`cacheScope`
  cache fields on `tools/list`, `prompts/list`, `resources/list`,
  `resources/read`, and `server/discover`.
- `subscriptions/listen` on stdio and Streamable HTTP, replacing the legacy
  subscribe RPCs for modern clients: `resourceSubscriptions` filter honored,
  spec-ordered `notifications/subscriptions/acknowledged` first, every stream
  notification tagged with `io.modelcontextprotocol/subscriptionId`, silent
  teardown on client cancel, and a graceful empty response on server-initiated
  shutdown. List-changed filters are declined honestly (list surfaces are
  process-static).
- Streamable HTTP 2026-07-28 validation: `MCP-Protocol-Version`, `Mcp-Method`,
  and `Mcp-Name` header/body matching with Base64 sentinel decoding (400 +
  `-32020` on mismatch), 400 + `-32022` with the supported-version list for
  unknown versions, 404 + `-32601` for unknown modern methods, HTTP 202 for
  accepted notifications, and spec-mandated `Origin` validation (403 for
  non-loopback origins unless allowlisted via
  `DEEPR_MCP_HTTP_ALLOWED_ORIGINS`). `Mcp-Session-Id` and `Last-Event-ID`
  are ignored per the revision.

### Security

- Capped and deduplicated `subscriptions/listen` resource filters (64 unique
  URIs per request). Duplicate URIs previously registered independent
  subscriptions, so one 600 KB request could register 20,000 subscriptions and
  turn a single resource update into a 20,000-notification flood.
- Bounded per-stream SSE queues so a listen client that stops reading applies
  backpressure instead of growing server memory without limit.
- Extended scoped-key rate limiting and append-only audit to
  `subscriptions/listen`, matching the legacy subscribe RPCs, and capped
  concurrent listen streams on both transports (the HTTP cap is reserved
  atomically so concurrent opens cannot exceed it).
- Required the configured credential on the MCP HTTP health endpoint, which
  had exposed live saturation counters unauthenticated.
- Namespaced legacy `/mcp/stream` subscriber ids by authenticated caller so
  one client can no longer evict another client's stream by supplying its id.
- Stopped leaking raw exception text (filesystem paths, provider strings) to
  stdio clients; failures now log locally and return a generic
  `Internal error`, matching the HTTP surface.
- Rejected `Origin` values containing backslashes or userinfo before parsing,
  closing a gap between `urlsplit` and browser URL semantics in the
  DNS-rebinding defense.

### Fixed

- The stdio MCP server now works on Windows. The proactor event loop cannot
  register ordinary stdio pipe handles with IOCP, so every host that launched
  `python -m deepr.mcp.server` as a subprocess (Claude Desktop, Cursor,
  VS Code) got a dead server; Windows now pumps stdin from a daemon thread and
  writes stdout through a blocking fallback writer.
- The stdio MCP server now exits when the host closes stdin instead of
  spinning forever and orphaning the process.
- A waiting-for-capacity expert conversation turn is no longer failed by its
  own scheduling latency. The service stamped measured wall-clock onto every
  result while the durable verifier requires exactly zero usage for
  `waiting_capacity`, so any turn that took at least a millisecond (GC,
  scheduling jitter, a loaded machine) was marked `verifier_failed`,
  non-retryable, permanently stranding a conversation that only needed to
  wait. Reproduced at roughly 1 in 75 turns locally and deterministically
  under load.
- Requests larger than 64 KiB over stdio are answered instead of silently
  dropped: the JSON-RPC line limit is now 16 MiB (the asyncio default left
  large `tools/call` payloads unanswered while the client waited forever), and
  an oversize line returns a parse error rather than hanging.
- Duplicate JSON-RPC ids no longer orphan an open stdio stream, and a
  cancellation arriving while a stream is still opening is honored instead of
  lost.
- Modern `resources/read` failures return JSON-RPC `-32602` per the revision
  (the retired `-32002` code is never emitted); the legacy contents-embedded
  error shape is unchanged for handshake-era clients.
- Unknown notifications over HTTP (including `notifications/initialized`,
  sent by every legacy handshake) are accepted with HTTP 202 instead of
  drawing a `-32601` error response, which JSON-RPC forbids for
  notifications.
- Legacy alias methods carrying modern `_meta` no longer lose the modern
  envelope or pass `_meta` into tool keyword arguments (previously a
  `TypeError` surfaced as `TOOL_EXECUTION_FAILED`).
- Long-lived listen streams no longer hold a POST concurrency slot; idle
  streams could previously starve every other request on the transport.
- Removed the `logging` capability over-claim from `initialize` (no
  `logging/setLevel` handler exists, and the feature is deprecated in
  `2026-07-28`), and `deepr_status` no longer self-reports elicitation as
  available while it is unwired on every transport.

### Changed

- `initialize` now negotiates instead of unconditionally returning
  `2024-11-05`, and includes server `instructions` pointing agents at the
  `deepr_tool_search` gateway.
- `deepr_status` reports the dual-era protocol posture
  (`protocol.modern` / `protocol.legacy`).
- The outbound MCP client (release-blocked) declares `2025-06-18` for its
  future legacy handshake; the outbound `HttpClient` moved to
  `deepr.mcp.transport.http_client` (still importable from the old path).

## [2.40.0] - 2026-07-29

### Added

- Added `deepr eval consult --structured-local`, an eval-only owned-local expert
  graph with immutable expert snapshots, independently generated positions, an
  exact require-all fan-in, and one local synthesis. The versioned brief,
  position, synthesis, and run artifacts disclose fixed call, token, context,
  artifact, elapsed-time, concurrency, and transport-attempt ceilings.
- Added native Ollama safety proof for the graph: literal-loopback transport,
  stable config-level cloud disablement, exact materialized GGUF digest and
  size, no inherited credentials or proxies, no redirects, no retries, and one
  fsynced content-free `$0` dispatch marker per attempted node.
- Added a durable canonical cost-state identity with an append-only source
  registry prefix anchor, ledger and reservation high-water identities, strict
  duplicate-key rejection, and monotonic checkout `.env` caps that remain
  visible to editable installs and installed wheels.
- Added finite hosted-CI timeouts, superseded-run cancellation, and seven-day
  SBOM retention. GitHub account billing remains an external control and must
  stay public or have paid Actions disabled and an account-level budget.

### Changed

- Bound every supported paid research dispatch to a persisted internal random
  binding, canonical provider, model, job, request digest, and worst-case
  ceiling. The provider base now owns a non-overridable public boundary and
  accepts only one opaque task-local grant minted after the durable dispatch
  transition. The binding is removed from public queue metadata.
- Required private Deepr-minted zero-dollar capacity proof at local and
  plan-quota model seams. Arbitrary injected clients, caller-supplied capacity
  labels, and numeric zero estimates cannot authorize model work.
- Priced research completion from the canonical queued model and added provable
  web-search and code-interpreter charges. Ambiguous model, token, tool, or
  settlement evidence consumes the reservation ceiling. Missing, refunded, or
  non-settled durable outcomes freeze paid work before terminal publication.
- Disabled the unaccounted legacy consensus fan-out and blocked hosted upload
  and vector-store creation until complete parent and lifecycle accounting is
  available. Paid API dispatch remains frozen pending provider-authenticated
  account, billing-scope, credential, hard-limit, and overage controls.
- Set canonical defaults to `$1.00` per job, `$2.00` per UTC day, and `$5.00`
  per UTC month, with one non-configurable `$5.00` aggregate ceiling across
  every spend window. Zero means zero, not unlimited. Non-finite, negative,
  unknown, stale, or unreadable money state authorizes `$0`.
- Hard-blocked paid expert completion, streaming, Grok tool research, paid
  fallback, background deep research, deep-research retrieval, and paid council
  synthesis. The former runtime and environment override was removed because
  an average estimate or output-only cap cannot bound input, tools, caches,
  storage, background work, retries, or total provider charges. Local and
  proven zero-dollar plan capacity remain available.
- Quarantined the legacy `services.research_api` queue writer, generic agent
  fan-out, external helper scripts, provider-backed cloud deployment templates,
  and other paths that could not mint the same durable reservation and exact
  settlement authority as the canonical request flow.
- Required paid transports to reject inherited proxies and redirects, disable
  SDK retries, reject ambient custom endpoints and headers, validate
  provider/model ownership, and bind known pricing before reservation. Generic
  or injected paid SDK clients are frozen. Provider adapters must own the exact
  official endpoint, client, account scope, and canonical outbound model;
  missing or mismatched identity consumes the hold and raises for
  reconciliation.
- Blocked provider webhooks, retained `previous_response_id` context, and Code
  Interpreter before paid dispatch. Their callback infrastructure, hidden
  retained context, memory tier, 20-minute session count, and reuse behavior do
  not yet fit a provable total-cost envelope. Code Interpreter is now off by
  default in the core orchestrator, and explicit attempts fail closed.
- Refreshed OpenAI to 2.50.0, Google GenAI to 2.15.0, Axios to 1.19.0, and
  PostCSS to 8.5.25, plus compatible transitive Filelock 3.32.2 and LibCST
  1.9.0. TypeScript remains at 6.0.3 because TypeScript ESLint 8.65.0 supports
  versions below 6.1.0. All other direct Python and frontend dependencies are
  current within their declared compatibility contracts.

### Fixed

- Canonicalized URL expert names to the exact storage slug before any web
  route reaches the filesystem, and resolved saved chat sessions only through
  containment-checked expert directories. Traversal and symlink escapes now
  fail closed, and CodeQL path-injection findings are covered by regressions.
- Prevented direct exported-provider calls, adapter implementation calls,
  provider-object substitution, request mutation, and grant reuse from
  bypassing durable paid accounting.
- Prevented local eval, research, report absorption, claim extraction,
  verification, maker-checker, consult judge, and expert chat paths from
  treating an unproven injected client as `$0` capacity.
- Bound semantic claim extraction and verification to the exact serialized
  prompt, trusted provider/model pricing, and an enforced completion-token
  ceiling. The reserved worst case now covers both input and output.
- Corrected long-context pricing and canonical settlement for Grok 4.3, every
  Grok 4.20 0309 variant, and Grok 4.5 at the inclusive 200,000-token boundary.
  Corrected the Grok 4.20 context window to one million tokens. Gemini 3.x Pro
  retains its documented strict above-200,000 boundary, and Gemini 2.5 Pro now
  applies its doubled input, cached-input, and output rates above 200,000.
  Boundary tests cover 199,999, 200,000, and 200,001 tokens.
- Routed web, worker, core, and MCP research completion through canonical
  response-model, token-tier, cache, and paid-tool verification. Missing or
  inconsistent evidence consumes the reservation ceiling. Legacy unreserved
  completion records at least the configured ceiling and freezes paid work.
- Rejected provider-side hard monthly limits above the operator ceiling. Cached
  evidence alone still cannot authorize paid work: a future unfreeze requires
  a live per-dispatch observation bound to the one-use client and account
  identity.
- Bounded legacy provider polling and learner integration to one finite pass,
  retired duplicate polling paths, and removed unbounded status and download
  utility behavior.
- Corrected `deepr budget set` to display the next UTC calendar-month reset
  instead of the first day of the current month.

## [2.39.0] - 2026-07-28

### Added

- Added bounded offline provider-billing import and reconciliation with strict
  schemas, duplicate-key and credential rejection, exact receipt joins,
  microdollar arithmetic, explicit metered, prepaid-plan, owned-local, and
  unknown capacity classes, content-addressed evidence, and write-free preview.
  Applied reconciliation freezes paid work on incomplete, ambiguous, unknown,
  provisional, unsupported, or positively divergent evidence and never
  unfreezes it automatically.
- Added a content-addressed paid-account evidence contract bound to the current
  freeze, provider, account, billing scope, credential fingerprint, overage-off
  posture, and provider hard monthly limit. Locally constructed posture labels
  and hashes are non-authoritative. No production provider-specific verifier or
  identity resolver is installed, so metered API dispatch remains blocked.
- Added explicit metered semantic-indexing admission. Keyword indexing and
  search remain local by default; OpenAI embeddings require an aggregate finite
  ceiling plus explicit metered confirmation and preserve successful partial
  work when a later bounded batch fails.

### Changed

- Moved new cost writes to the stable per-user cost root and made strict
  accounting include the legacy source-checkout ledger and reservation store.
  Absolute relocation remains available through `DEEPR_COST_DATA_DIR`.
  Validated checkout roots are recorded in an append-only registry under the
  per-user cost root, so installed wheels retain the same accounting sources
  after leaving the checkout. Missing registered ledgers or reservation stores,
  conflicting or malformed state, and cross-root reservation or job identity
  collisions block authority. Health output names the sole write path and every
  contributing read path with event and cost totals.
- Unified CLI, REST, MCP, and dashboard cost status around one locked exposure
  snapshot containing settled spend, active holds, unresolved post-dispatch
  holds, effective caps, headroom, and freeze state. Unknown state is rendered
  as unknown or blocked, never as zero or healthy. Dashboard limits now narrow
  the canonical operator wallet instead of writing a second authority file.
- Tightened the README to a short product and safety overview with detailed
  behavior routed to canonical documents.
- Accepted an eval-first design for deeper structured expert consultation that
  is locked to proven loopback-owned local inference, fixed graph and token
  envelopes, exact completion accounting, no fallback, and no expert-state
  writes. No new runtime consult mode ships in this release.
- Refreshed the frozen dependency graph to OpenAI 2.49.0, Anthropic 0.120.2,
  Azure AI Projects 2.4.0, Hypothesis 6.163.0, Framer Motion 12.43.0, and
  PostCSS 8.5.24 after the final 2026-07-28 registry and clean-install audit,
  plus AWS CLI 1.45.58, Boto3 1.43.58, and compatible transitive Wrapt 2.3.0. The
  frontend remains on TypeScript 6.0.3 because the latest TypeScript ESLint
  8.65.0 peer contract excludes TypeScript 7. Newer Pydantic Core, Docutils,
  RSA, and Readme Renderer releases remain resolver-incompatible with exact or
  upper bounds from current Pydantic and AWS CLI dependencies; forcing them
  would make the declared extras unsatisfiable. All other declared frontend
  and direct Python dependencies are current.

### Fixed

- Bound reservation authority and restored queued work to the exact provider
  and a versioned account-control contract. Legacy queued jobs without that
  contract cannot cross the provider boundary after a future unfreeze.
- Prevented reservation completions from closing another cross-root hold that
  reused a job ID, and prevented a cost root selected by the current working
  directory from hiding settled spend or concurrent holds.
- Made `budget set 0` create a durable typed freeze and remove stale
  authorization, so a later positive limit cannot silently reactivate paid
  work. Relative budget and cost-state paths are rejected.
- Moved API judge and paid semantic client construction behind durable
  admission, disabled hidden OpenAI SDK retries, and made paid semantic failure
  visible through nonzero CLI status. MCP reflection remains blocked before
  client or report construction until its complete metered contract ships.
- Made cost integrity checks use the configured reports root and strict
  accounting. Positive exposure against a zero ceiling is displayed as a
  breach rather than zero-percent utilization.
- Removed the legacy `DEEPR_COST_TRACKING_STRICT=0` escape hatch. Every cost
  append now uses a bounded lock, requires durable flush, and raises a path-safe
  error instead of continuing with process-local-only accounting.

## [2.38.4] - 2026-07-27

### Changed

- Refreshed the frontend Globals development dependency from 17.7.0 to 17.8.0
  after the final npm registry audit found the compatible release. Runtime
  behavior and paid-capacity boundaries are unchanged.
- Corrected the exported package and CLI version to 2.38.4 and added a release
  invariant that fails when project metadata, the package export, and actual
  `deepr --version` output disagree.
- Isolated map-reduce orchestration tests from the durable paid-call reservation
  store so concurrent test scheduling cannot consume shared budget state. The
  production reservation gate and its dedicated tests are unchanged.
- Refreshed Hypothesis from 6.161.7 to 6.161.8 and the transitive tqdm lock from
  4.69.1 to 4.70.0 after the release-time registry resolution found compatible
  same-day updates.

## [2.38.3] - 2026-07-27

### Changed

- Refreshed Hypothesis from 6.161.6 to 6.161.7 after the final dependency audit
  found the same-day upstream patch. The frozen direct dependency graph is
  current within declared compatibility, with no runtime or cost-boundary
  change.
- Refreshed AWS CLI from 1.45.56 to 1.45.57 and Boto3 from 1.43.56 to
  1.43.57 after the release-time currency check found same-day patches.

## [2.38.2] - 2026-07-27

### Added

- Added a bounded provider receipt contract for every central sync, async,
  streaming, and fixed-cost metered wrapper. Settlement now preserves a local
  client correlation ID, the provider HTTP request ID when exposed, and the
  distinct provider object ID. Extraction reads only declared fields and known
  headers, rejects unsafe values, traverses bounded wrapped-error evidence, and
  never records prompts, responses, credentials, or endpoints.
- Added live 50, 80, 95, and 100 percent CLI threshold reporting based on the
  strict canonical ledger plus durable active holds. This is pull-based CLI
  visibility. Outbound notification delivery and provider billing import remain
  roadmap work.

### Changed

- Refreshed the remaining direct development tools to Hypothesis 6.161.6 and
  Twine 7.0.0. The frozen Python dependency graph now has no direct package
  reported behind its current compatible release, and the vulnerability audit
  reports no known findings.
- `deepr costs show`, `costs alerts`, and `costs limits` now resolve the same
  per-job, UTC-day, UTC-week, and UTC-month hard ceilings used at dispatch. They
  distinguish settled spend, active holds, individual window headroom, and the
  maximum new paid call allowed by all windows together.
- `deepr costs limits --monthly` now updates the binding operator budget. The
  legacy `--daily` setter is refused with instructions for the authoritative
  `DEEPR_MAX_COST_PER_DAY` runtime cap instead of persisting a dashboard-only
  preference that did not govern paid dispatch.

### Fixed

- `deepr budget history` now reads a strict, locked snapshot of the append-only
  cost ledger. It no longer reports no history when canonical spend exists, and
  it shows provider, model, operation, source, task identity, all-time settled
  spend, and current active holds.
- Budget approval, status, safety, configuration feedback, and unfreeze now
  include strictly reconciled durable active holds. Unreadable ledger or hold
  state reports unknown money state and zero authorizable headroom.
- Strict status reconciliation closes a stale active reservation when an
  idempotent canonical completion already proves its cost, without appending a
  duplicate charge or deleting spend evidence.

## [2.38.1] - 2026-07-26

### Changed

- Refreshed every compatible locked Python and frontend dependency to the
  current stable release. This includes OpenAI 2.48, Google GenAI 2.14,
  Rich 15, Flask-Limiter 4.1, ESLint 10, Tailwind CSS 4, and Recharts 3.
  TypeScript remains at 6.0.3 because the current TypeScript ESLint release
  explicitly supports TypeScript only below 6.1. Python and npm vulnerability
  audits report no known vulnerabilities.
- Made `pyproject.toml` and `uv.lock` the Python dependency authority used by
  CI and containers. Removed divergent split requirement files, pinned cloud
  function requirements, current build tools, uv 0.11.32, Node 24.18 LTS, npm
  12.0.1, and production Python image digests, and made every Python CI install
  frozen.
- Replaced legacy ESLint and Tailwind configuration with their current flat
  and CSS-first formats. The production dashboard build, lint, type check, and
  frontend unit suite remain green after the migration.
- Disabled automated dependency pull requests so update branches and bot
  authorship cannot accumulate. Dependency refreshes remain deliberate,
  human-authored changes that must clear the full release gate.

### Fixed

- Persist the reserved worst-case ceiling in queue results when a provider
  completes without authoritative usage. The canonical ledger already settled
  conservatively; queue displays now show the same accounted cost instead of
  understating it.
- Repaired the AWS worker container for the repository's `src/` layout and
  Python 3.12 floor. All application containers now install from the frozen
  lock rather than resolving dependencies independently during each build.

## [2.38.0] - 2026-07-26

### Added

- Added one authoritative paid-spend wallet across CLI, web, REST, MCP,
  scripts, and workers. The persisted operator month limit is now a binding
  ceiling over canonical settled spend plus every active hold, with UTC weekly
  limits, `budget set 0`, manual freeze/unfreeze, and a second aggregate
  authority check immediately before provider dispatch.
- Added provider-enforceable chat and embedding cost envelopes plus a CI paid
  boundary check that rejects metered wrapper calls without an explicit
  maximum. Unknown pricing blocks dispatch. Paid composed fan-out remains
  disabled until one parent reservation can cover every child and completion
  policy can account for missing branches.
- Added spend truth to the web dashboard: `/api/cost/summary` now reports the
  governing monthly ceiling (the lower of the env-cap controller limit and the
  approval-gate budget) and an explicit `over_budget` flag; a new
  `/api/cost/integrity` endpoint runs the same paid-events-vs-artifacts
  classifier as `deepr costs doctor`. The status bar shows month spend against
  the governing budget on every page (red when breached) and the Overview page
  raises unmissable banners for over-budget state and orphaned spend.
- Added a Spend section to `deepr doctor`: reconciles month-to-date spend
  (max of session counter and canonical ledger) against the configured
  monthly budget and errors loudly when over, and audits that every settled
  dollar in the last 45 days maps to a surviving report artifact, pointing
  at `deepr costs doctor` when it does not. The one command people run when
  something feels off now surfaces both halves of the $37.79 incident:
  spend the display never showed, and paid artifacts that no longer exist.

- Added `deepr costs doctor`: reconciles paid ledger events against report
  artifacts on disk and reports orphaned spend (money settled with no surviving
  artifact), exiting nonzero so schedulers can alarm. Motivated by a 30-job
  research campaign that billed $37.79 with zero artifacts retained and no
  surfacing of the loss for 24 days; the first live run found $41.16 of
  historical orphaned spend in seconds. The command also carries the earlier
  cost-tracking integrity checks (ledger writable and accounting-ready,
  dashboard-view drift vs the canonical ledger, --rebuild repair), which a
  duplicate command registration had briefly shadowed.
- Added `deepr keys` for provider credential visibility without exposure:
  `keys list` shows which provider keys exist and where (.env vs process
  environment), masked to prefix and length, flags a stale exported variable
  shadowing a fresh `.env` value (dotenv never overrides the environment), and
  flags misspelled key names nothing will ever read; `keys check` live-validates
  present keys against each provider's free models endpoint with typed results.
  There is deliberately no `keys set`: secrets on a command line land in shell
  history, so the supported write path remains editing `.env`.
- Registered `grok-4.5` (launched July 8, 2026: $2.00/$6.00 per MTok, $0.50
  cached, 500K context, provider doubles rates above 200K prompt tokens - noted
  so estimates never understate) and `claude-opus-5` (GA July 24, 2026: $5.00/
  $25.00 per MTok unchanged from Opus 4.8, 1M context, 128K max output) with
  sourced pricing; the xai research default and grok/grok-flagship aliases now
  resolve to grok-4.5, and claude-opus-5 is the recommended Anthropic research
  model.

### Fixed

- Fixed terminal accounting holes in legacy `get`, `list`, `queue sync`, and
  immediate CLI/team completion. Provider success or failure now settles the
  canonical reservation before terminal queue state; absent usage consumes the
  held maximum instead of becoming `$0`. The separate REST cost summary now
  reads the append-only ledger and authoritative limits instead of mutable job
  rows and hardcoded `$100`/`$1000` values.
- Fixed local-looking remote endpoints being classified as `$0` capacity.
  Ollama, local image generation, and SearXNG now require credential-free
  loopback ownership, with loopback IPv4 and IPv6 supported and remote, DNS,
  LAN, credential-bearing, and malformed endpoints rejected.
- Fixed automatic local/plan failure falling through to a paid API, opaque
  generic metered calls reserving a default without a provider request bound,
  SDK retry multiplication, positive cap reductions admitting stale holds, and
  a cross-process window between ceiling divergence and the paid freeze.
- Fixed provider API key resolution: `load_config()` deliberately carries no
  real credentials, but the CLI provider factory read keys only from that
  config, so every non-OpenAI provider failed with "No API key found" (surfaced
  downstream as a misleading "authentication failed") even when a valid key was
  present. The factory now falls back to the provider's environment variable
  and treats the "***" redaction placeholder as absent.
- Fixed curriculum planning issuing hidden paid retries: the OpenAI client
  defaulted to 2 silent SDK retries underneath curriculum's own 3-attempt
  loop, so one intent could issue up to 9 billed requests; the client now
  runs with max_retries=0 and the loop owns all retry decisions. Curriculum
  cost also settles the moment the billed call returns instead of after
  response extraction, so a malformed response can no longer leave real
  spend with no ledger record.
- Fixed the cost-safety day/month counters starting at $0 in every process:
  they are now seeded from the canonical ledger at manager construction, so
  DEEPR_MAX_COST_PER_DAY/_MONTH projections bound the machine's real spend
  including CLI, web, and MCP runs from other processes.
- Fixed learn pause/resume re-buying research already in flight: pausing at
  a daily limit saved every not-yet-completed topic as "remaining",
  including topics whose jobs were already submitted and billing at the
  provider, so the next --resume re-submitted them as fresh paid research.
  In-flight topics are now recorded separately with their provider job ids
  (surfaced on resume for retrieval) and excluded from resubmission.
- Fixed expert sync re-paying research for a topic whose downstream step
  keeps failing: a deterministic absorb failure meant every scheduled run
  re-ran the full paid research for that topic, forever. Paid failures now
  grow an exponential cooldown on the subscription (capped at 8x cadence,
  reset by any successful run), persisted with the subscription state.
- Fixed the MCP research tool bypassing the monthly budget gate: it now
  consults the `deepr budget set` approval gate before dispatch with the
  same headless semantics as `deepr run -y` - a spend the gate flags for
  human judgment returns a typed BUDGET_CONFIRMATION_REQUIRED error with
  instructions instead of being waved through, since an agent cannot
  consent on the operator's behalf.
- Fixed the metered consult-quality judge erasing billed spend: any
  exception after the provider call (response parsing, settlement itself)
  refunded the cost reservation even though the call had been billed. The
  judge now tracks dispatch explicitly - failures after dispatch settle
  conservatively at the reserved estimate; only a failure before any call
  went out refunds.
- Changed cost tracking to strict by default: a spend event that cannot be
  written to the canonical ledger now raises instead of logging a warning
  and continuing (invisible money was the disease behind the surprise
  bill). Set DEEPR_COST_TRACKING_STRICT=0 to opt into the old lenient
  behavior.
- Fixed expert learning settling spend hours before persisting the paid
  reports - the exact shape of the July 1 incident. The learner recorded
  cost and marked queue jobs COMPLETED (with empty report paths) the moment
  the provider finished, while report content waited for a deferred,
  best-effort integration pass that swallowed every failure; a crash or an
  empty provider re-fetch in that multi-hour window lost the artifacts with
  the queue still asserting success, and the COMPLETED status blocked every
  recovery path. Reports are now written to the expert's documents directory
  at poll time, before spend is recorded and before the queue row flips;
  a completion with no extractable content lands as FAILED instead of
  silently COMPLETED; the queue row carries the real report path; and the
  integration pass reads the already-persisted file instead of trusting a
  provider re-fetch after money has moved.
- Fixed background-job submission double-billing on network timeouts: the
  OpenAI and Azure providers re-POSTed responses.create on timeout and
  connection errors, but those are ambiguous outcomes - the first POST may
  have been accepted and billed server-side, and the retry minted a second
  billed job invisible to every accounting layer (only the last response id
  was kept; the Idempotency-Key header is not honored by the Responses
  API). Both providers now retry only 429 rejections and surface ambiguous
  network failures immediately, matching the invariant the Gemini provider
  already documented, so callers settle the reservation conservatively.
- Fixed the user's hard spend caps not binding the web and REST surfaces:
  the dashboard and REST API read a different env-var family
  (DEEPR_PER_JOB_LIMIT/DEEPR_DAILY_LIMIT/DEEPR_MONTHLY_LIMIT) than the
  documented DEEPR_MAX_COST_PER_JOB/_DAY/_MONTH caps, so setting the
  documented ceilings gave no protection there. A shared resolver
  (core/cost_caps.py) now honors both families with the tighter bound
  winning, treats malformed or non-positive values as unset rather than
  unlimited, and UI-saved dashboard limits are ceilinged by the env caps so
  no dashboard action can quietly out-spend the configured maximums.
- Fixed `deepr research` bypassing the monthly budget gate: the
  `deepr budget set` approval gate was wired only into `deepr run`, so
  research submissions never consulted the monthly budget. The gate now
  runs after reservation with the same semantics as run: -y skips the
  confirmation, never the gate, and a headless run the gate flags is
  refused with instructions rather than waved through.
- Fixed the settle-before-artifact ordering across retrieval and completion
  paths, so a failure between billing and persistence can no longer burn
  money silently: `deepr get` and the `deepr list` auto-refresh now record
  report paths unconditionally (previously only when the provider returned a
  cost, leaving completed jobs whose artifact nothing could ever find again)
  and record results before flipping status; team research extracts and
  saves the report before settling, so a storage failure settles
  conservatively and lands as FAILED instead of paid-and-lost; the MCP
  deepr_get_result tool persists the report to storage before settling
  (previously the paid report only went back over the wire and was
  unrecoverable if the client dropped it); and the web poller now records a
  completion with no extractable report as FAILED with an explicit error,
  with cost settled, instead of COMPLETED with nothing on disk.
- Fixed the canonical cost ledger silently fragmenting by working directory:
  the default path was bare CWD-relative, so any process launched from a
  different directory minted a fresh empty ledger and every budget gate read
  $0 spent. The default now prefers an existing project-local data/costs
  ledger and otherwise anchors to ~/.deepr/costs (the same anchor as
  budget.json), and default-path spend queries union both well-known
  locations so no recorded dollar is invisible to a gate. Explicit paths and
  DEEPR_COST_DATA_DIR stay fully isolated.
- Fixed budget approval failing OPEN when the canonical ledger is unreadable:
  a corrupt or locked ledger read returned $0 month spend, which unlocked
  auto-approval exactly when the spend record was broken. Ledger read
  failures now fail closed to manual confirmation in both cautious mode and
  budget mode, and budget status/doctor say so explicitly.
- Fixed the web poller cancelling live paid research: any PROCESSING job
  older than 30 minutes was auto-cancelled even when the provider had just
  confirmed it in_progress - deep research legitimately runs longer, and
  cancellation burns everything billed and destroys the pending result.
  Provider-confirmed-alive jobs (and jobs whose status cannot be confirmed)
  are now exempt from the 30-minute threshold and governed only by a
  24-hour hard cap; the manual cleanup-stale route checks provider status
  before failing anything.
- Fixed demo mode destroying real research: POST /api/demo/load deleted
  every queue row and every report directory on disk as a side effect of
  seeding samples, so "load demo data" silently wiped all paid artifacts.
  Demo jobs are now namespaced with a demo- id prefix and both demo routes
  can only delete inside that namespace; real jobs and reports are never
  eligible.
- Fixed `deepr budget status` and `deepr budget set` understating the month's
  spend: both now display the same ledger-reconciled number the approval gate
  uses (max of session counter and canonical cost ledger), with an explicit
  note when other entry points recorded spend the session counter never saw.
  Previously the display read only the session counter, which showed $0.00
  while the ledger held $37.99 of campaign spend - the exact blindfold that
  let a surprise bill go unnoticed for 24 days.
- Fixed provider-failed background jobs being stuck "processing" forever: both
  status-refresh paths passed the provider SDK error object into the SQLite
  update, the bind raised, and the failure was swallowed. Errors are coerced to
  strings and the FAILED transition lands.
- Fixed silent background-job submission in the default output mode: MINIMAL
  now prints its promised single line (job id plus how to check status) instead
  of exiting silently after reserving cost.

- Added a Privacy and Data Ownership section to the README stating the verified
  posture: no telemetry, no analytics, no accounts, no automatic phone-home;
  every network call is user-invoked (provider APIs with user keys, free-web
  retrieval in user-started research, configured MCP servers, the user-invoked
  `deepr upgrade` release check, and the off-by-default operator-controlled
  heartbeat). All produced state is plain local artifacts with published schemas
  under an Apache 2.0 license, so it remains usable independent of the project.
- Added proof-by-benchmark grounding evaluation: `deepr eval
  grounding-correctness --benchmark-file PATH --benchmark-format halubench`
  scores the grounding checker against a public, third-party-labeled benchmark
  (HaluBench) instead of only the built-in curated set, so support precision and
  false-support rate become externally comparable rather than self-asserted. The
  dataset is supplied by the operator and never vendored; the report discloses
  the case source and count. See [docs/design/grounding-benchmarks.md](design/grounding-benchmarks.md).
- Added optional per-request `provider` selection to job submission (the API and
  web `submit_job` paths). Cost reconciliation, the cost reservation, and the
  queued job now honor the caller-supplied provider instead of only the
  configured default, falling back to the default when the field is omitted.
- Added a pre-flight research-request bounds check
  (`deepr.services.research_bounds`) that fails a request before dispatch when
  the requested model is not assigned to the chosen provider in the registry
  (`research_provider_model_mismatch`; Azure and Azure Foundry deployments reuse
  the OpenAI model contract), when the model is registered as deprecated
  (`research_model_deprecated`, naming a successor when one exists), or when
  `max_output_tokens` exceeds the model's registered output ceiling
  (`research_output_bound_unsupported`).
- Added a `max_output_tokens` field to registry model capabilities and recorded
  the documented 65,536-token output ceiling for the affected Gemini models so
  the bounds check can enforce it.
- Added tracking-parameter stripping to scraper URL normalization (removes
  `utm_*`, `fbclid`, and `gclid`) so URLs that differ only by tracking
  parameters compare and deduplicate as equal.
- Added a workflow-readiness language contract that separates detected local
  runtimes, installed plan CLIs, configured API credentials, workflow
  eligibility, and explicit spend authority.
- Added a protected dashboard access gate that verifies one read-only endpoint
  before mounting the application shell, accepts the operator-configured
  `DEEPR_API_KEY`, and presents distinct rejected-token, missing-server-auth,
  unreachable-server, and unexpected-response states. Explicit tokenless
  loopback mode continues to open without a prompt.
- Added experimental Stage 0 epistemic-simulation contracts and published JSON
  Schemas for five authority lanes, branch-scoped counterfactual state,
  evidence and access policy, persistent constructed-simulation disclosure,
  ordered reciprocal belief revisions, and bounded connected consult-context
  paths with externally bound principal access and canonical byte accounting.
  Factual edge evidence names both record endpoints, method sources resolve to
  frozen evidence units, record-valued provenance inherits access and lifecycle
  checks through acyclic assumption dependencies, artifact identifier namespaces
  are disjoint, world manifests exactly cover their current simulation assumptions,
  record types are bound to compatible authority lanes, and revision chronology
  follows its records and trigger. Paired counterfactuals bind matched case and
  context shapes, temporal metadata, evidence identity, and path topology to
  exactly one branch assumption per world, the structured condition. Only that
  condition and its direct counterfactual implications may differ structurally;
  every other rendered record must have the same canonical hash. Added a
  seven-case frozen adversarial fixture
  whose concrete witnesses cover stale premises, assumption leakage,
  distinct-branch counterfactual transfer, invalidated memory, identity
  pressure, dissent, genuinely access-controlled evidence, and useful
  unverified hypotheses. The zero-call evaluator validates exact five-arm
  declarations and linked input
  hashes but supplies or executes no arm artifacts, makes no semantic quality
  claim, selects no winner, writes no expert state, and changes no runtime
  default.
- Added generally available Gemini 3.6 Flash and Gemini 3.5 Flash-Lite model
  metadata, standard and cached-input pricing, provider mappings, and
  convenience aliases. Requests use the July 2026 `thinking_level` contract
  and omit deprecated sampling parameters. Gemini 3.5 Flash Cyber is
  deliberately not registered because its announced CodeMender pilot is not
  general Gemini API capacity.

### Changed

- Bounded routine dependency automation to one grouped minor/patch pull
  request per ecosystem on a monthly schedule. Major upgrades are deliberate
  roadmap work instead of automatically accumulating branches. Repository
  settings retain automatic branch deletion after squash merge.
- Changed expert chat to ground its system message on the maintained belief
  graph instead of the `worldview.json` synthesis snapshot, falling back to the
  snapshot when an expert has no belief store yet. Chat now states beliefs at
  their current decayed, trust-capped confidence and marks verified and
  contested ones, so it answers from what the expert believes now rather than
  from what it believed at the last synthesis. Building the summary is
  read-only; the pure read-side query surface is unchanged, so MCP read-only
  mode keeps its guarantee.
- Changed expert chat to record belief retrieval once per turn, which restores
  the previously dormant "recent usage shields a belief from archival" gate in
  the belief lifecycle: `record_retrieval` had no production caller, so
  `last_retrieved_at` was never set and load-bearing beliefs got no protection.
- Upgraded the dashboard frontend to React 19.2 and react-router 8.3, clearing
  three medium react-router open-redirect/XSS advisories and the high-severity
  react-router 7.x RSC CSRF-bypass advisory (react-router 8 requires React 19).
  Router imports moved from `react-router-dom` to `react-router`. No routing
  behavior change; tsc, lint, the frontend unit tests, and the build pass and
  `npm audit` reports zero vulnerabilities.
- Upgraded the transitive `pyasn1` dependency to 0.6.4 to resolve two
  high-severity denial-of-service advisories in OBJECT IDENTIFIER / RELATIVE-OID
  and decoded-REAL processing.
- Changed unit and property test collection to run independently of developer
  credentials and of workspace or per-user dotenv files: metered credential
  environment variables are cleared and dotenv loading is disabled unless the
  explicit `DEEPR_RUN_LIVE_TESTS=1` live-test opt-in is present, which the
  integration subtree restores. A `test_test_hygiene` guard asserts the isolation.
- Changed autonomous-learning completion tracking to map each provider job id to
  its topic so the run summary credits completed topics correctly instead of
  reporting zero.
- Changed scheduled fleet heartbeat delivery to require a bounded public HTTPS
  Healthchecks-compatible endpoint, preserve query parameters when adding the
  failure path, pin connections to prevalidated public addresses with environment
  proxies disabled, refuse redirects, and close streamed responses without
  consuming endpoint-controlled content. The existing bool
  helper remains compatible over a typed result. Scheduled dry-run now validates
  local endpoint form without a request; machine evidence adds validity,
  disposition, safe failure kind, attempt count and time, duration, and bounded
  HTTP status. Human logs name missing, validated-only, delivered, blocked, and
  failed states without exposing the secret URL. Configuration docs now explain
  scheduler-visible `.env` storage, first-run verification, terminal-only
  signaling, and remote period and grace.
- Changed `deepr fleet install-schedule` to separate preview, written-artifact,
  and host-installed states. File-backed previews no longer print commands for
  nonexistent files. Successful `--output` instructions reference the exact
  written paths and include optional first-run and platform diagnostics, while
  systemd installation now reloads user units before enabling the timer. The
  emitter rejects path-bearing, reserved, overlong, or control-bearing schedule
  names and malformed or control-bearing commands; preserves Windows and systemd
  argument boundaries; bounds jitter below its cadence; selects cron rather than
  systemd for macOS auto-detection; and fails closed on unknown hosts. Output is
  root-confined and atomic per file, existing files require explicit `--force`,
  and non-force writes use atomic no-replace creation so a concurrent file cannot
  be clobbered after preflight. Windows backslash paths remain intact, PowerShell
  output paths are literal-quoted, systemd arguments use unit-native escaping,
  and cron percent signs survive cron parsing. Force mode replaces a named recipe
  symlink rather than following it to unrelated content. Filesystem failures
  return bounded recovery guidance without raw host errors or false success.
- Changed `deepr fleet status` to fail closed when any profile, loop-run, or
  subscription source is unreadable. The command now uses non-creating profile
  discovery, leaves a missing experts root absent, preserves safely readable
  partial rows, represents unknown metrics as null, sorts unreadable rows first,
  and exits 1 instead of reporting a false healthy or empty fleet. The new
  `deepr-fleet-status-v2` contract exposes completeness, terminal status,
  process exit, typed state-error counts, per-expert error codes, bounded safe
  relative source references, and a repair action. Affected row metrics and
  unknowable fleet totals are null; a separate `observed` object carries only
  explicitly labeled lower bounds over readable state. Human output names
  unreadable counts without raw absolute paths or exceptions,
  escapes stored Rich markup and controls onto one visible line, and uses
  success copy limited to the invariant actually checked. Derived host-facing
  payloads now redact recognized provider tokens, authorization values, named
  credentials, signed query values, URL credentials, and JWTs before prompt
  neutralization. Field-aware and credential-shape checks preserve ordinary
  prose that discusses secrets, passwords, or access tokens.
- Changed `deepr expert sync-all --dry-run` to build its result directly from
  the read-only preflight subscription snapshot. Preview no longer reloads
  profiles or constructs provider clients, absorbers, engines, belief stores,
  locks, loop records, heartbeat requests, or sync artifacts, so legacy profile and belief
  migrations cannot mutate state behind a successful preview. Human output now
  uses a preview-specific heading and zero-change footer; additive JSON exposes
  `dry_run: true` and `state_changes: 0`. Whole-tree regressions compare every
  expert path kind and file byte before and after missing-state and legacy-state
  previews.
- Changed `deepr expert sync-all` to inspect roster and subscription state
  read-only before capacity selection. Unreadable state now blocks with bounded
  versioned evidence instead of becoming false empty or success, while a
  no-due scheduled roster completes without probing a backend. Completed,
  empty, no-work, waiting, busy, deferred, and cancelled machine outcomes now
  share the additive `deepr-library-sync-v1` envelope and expose bounded
  heartbeat disposition. Early outcomes preserve aggregate invariants and use
  `roster_experts` for the inspected roster size. JSON confirmation keeps stdout
  parseable, expert-name control characters render visibly on one literal Rich
  row, empty subscription stores do not dispatch under `--all`, heartbeat
  redirects are not followed, and heartbeat failure logs contain neither the
  configured URL nor exception text.
- Changed `deepr expert sync-all` to fail closed for automatic as well as
  explicit metered roster execution. Completed full or partial expert failures
  now render a versioned aggregate, send a failed scheduled heartbeat, and exit
  1 while continuing past each individual failure. Public output replaces raw
  provider diagnostics with fixed failure codes, bounded retry posture, and
  exact read-only loop-status argv. Dry-run preserves `would_sync`, invalid or
  non-finite ceilings fail before roster work, an empty JSON roster returns a
  structured local create-expert action, and help names only current
  safety-gated paths.
- Changed base capacity, init, doctor, onboarding, and dashboard Help to avoid
  treating source presence as execution readiness. First-run guidance now uses
  offline doctor and source-specific capacity inspection, metered guidance
  starts with preview, stale queue or error evidence blocks new-work
  recommendations, doctor exits nonzero on errors, and provider exception
  content no longer crosses the doctor console boundary.
- Changed dashboard credential handling from an undocumented persistent
  `localStorage` key to one session-scoped HTTP and Socket.IO credential. A
  denied session-storage write falls back to tab-local memory, and the obsolete
  persistent token is removed without migration. Auth probes use a lightweight
  protected configuration read, late responses cannot clear a newer token, and
  retry failures return focus to an announced error heading. Candidate-token
  retries preserve the intended credential, validation feedback remains tied
  to the field, and documentation warns against proxying tokenless mode.
- Raised the `google-genai` floor to 1.75.0 for typed thinking-level support and
  removed an obsolete ESLint error transcript from the frontend source tree.
  Canonical pricing and bounded dispatch now resolve both current Flash aliases,
  Gemini cached-content tokens settle at the discounted registry rate, the REST
  API accepts the new IDs and aliases, and MCP cost suggestions use a
  conservative current Flash rate.

## [2.37.0] - 2026-07-18

### Added

- Added `deepr expert blueprint` with an intentionally incomplete `$0` template,
  an explicitly unreviewed `deepr-expert-blueprint-draft-v1` contract, and a
  zero-call `deepr-expert-blueprint-preflight-v1` artifact. Preflight performs
  strict parsing, normalization, hashing, structural summaries, and review
  question packaging while denying semantic assessment, human-review claims,
  canonical writes, and scope authority. Preflight output cannot overwrite the
  draft. Apply records an operator attestation
  in append-only canonical history with reviewer identity unverified and no
  claim of human authorship. Canonical scope still cannot authorize spend,
  knowledge writes, routing, or external actions.
- Added `deepr expert record-outcome` and `deepr expert outcomes` for immutable
  operator-attested observations about later expert-supported decision results.
  Reviewer identity is not independently verified and human authorship is not
  claimed.
  Records may link consult traces, beliefs, sources, and outcome evidence, but
  never trigger automatic learning or infer expert quality. Corrections append
  a new record that references the superseded observation.
- Added `deepr eval expert-value` for a `$0`, zero-call longitudinal evaluation
  workflow. It emits an intentionally incomplete workbook bound to one exact
  operator-attested blueprint, then validates completed operator semantic and
  protocol attestations over at least two hashed source worlds and a complete
  fresh-research, static-history, compiled-expert, and maintained-expert trial
  matrix. Both attestations explicitly deny verified identity and human
  authorship. Reports preserve quality
  dimensions, false support, stale-memory reuse, transfer, cost, effort, and
  outcome links separately, with descriptive deltas, reproducible 95 percent
  paired-bootstrap intervals, and cost-only break-even estimates but no
  aggregate score, superiority flag, winner, causal claim, or default change.
- Added explicit `--artifact-root` verification to `deepr eval expert-value`.
  It root-confines relative local references, streams and recomputes every
  declared SHA-256 digest, rejects unsafe or changing paths and mismatches, and
  writes no report until every binding passes. Report output cannot overwrite
  the workbook or enter the evidence root. The default remains clearly labeled
  operator-attested mode, does not verify reviewer identity, and does not open
  referenced files.
- Added three strict, explicitly unreviewed blueprint drafts for Temporal Knowledge Graphs,
  Digital Consciousness, and Model Context Protocol, plus a copyable council and
  verified-learning guide with hard `$10` environment caps, exact local, plan,
  and API posture, and corrections for commands that are not part of Deepr.
- Added experimental `deepr expert investigate` local execution for bounded
  evidence-first multi-expert research. Zero-call planning accepts inline text,
  URLs, files, and root-confined folders, freezes exact expert snapshots, and
  hash-binds aggregate generation, retrieval, prompt, output, context, elapsed,
  disk, egress, and `$0` cost ceilings. Execution uses native Ollama with pinned
  per-request context and JSON output, no provider fallback, durable phase
  artifacts, optimistic state versions, and status, inspect, pause, resume, and
  cancel controls.
- Added independent research charters, per-expert free-web source packs,
  independent positions, one blinded targeted challenge round, optional private
  revision in `deep` mode, a separately pinned model checker and claim verifier,
  and synthesis that requires one contribution record for every named expert.
  Deterministic checks
  guard artifact form, basis/reference classes, bounds, side effects, and
  lineage disclosure without deciding semantic meaning. Completed answers stay
  explicitly unreviewed.
- Added optional `--learning stage` after investigation synthesis. Each expert's
  retrieved source pack independently enters the existing source-note claim
  extraction, verification, and graph commit envelope path. Dialogue,
  agreement, private revisions, checker prose, and synthesis cannot become
  factual evidence. Learning never auto-applies, never writes expert state, and
  never labels automatic verification as human review. Blocked and no-op
  outcomes are first-class results. Each compiler orders candidates by model
  judgment, while deterministic form enforcement retains at most five per
  expert and records overflow before verification. Extraction receives the
  target expert domain, and the separate verifier must return a positive
  material relevance verdict before commit compilation. No lexical rule
  concludes domain relevance.
- Investigation positions now preserve a required null hypothesis plus typed
  hypotheses, concepts, stances, and original ideas in a non-factual
  perspective lane. Candidates retain rationale, uncertainty, assumptions,
  implications, expected observations, and disconfirming signals. The checker
  can assess only form, internal coherence, and testability; truth, importance,
  originality, novelty, and human review remain explicitly false. Source refs
  are inspiration or context, never proof. A separate perspective graph-commit
  envelope can admit well-formed proposals without creating factual beliefs or
  requiring online corroboration.
- Added `deepr expert investigate apply-learning RUN_ID` for one explicit,
  idempotent preflight and apply across selected experts and both learning
  lanes. It requires a completed producer-owned investigation, hash-verifies
  every indexed envelope, preflights all selected writes before any mutation,
  locks all selected experts, and supports expert, fact, perspective, dry-run,
  confirmation, and JSON controls. Apply records operator confirmation, never
  human review. Perspective-only changes do not advance factual freshness.
- Investigation retrieval now gives every expert a distinct, reproducible
  evidence lens using the caller's question plus that expert's frozen domain.
  Requested URLs remain direct fetch targets but are omitted from discovery
  query text. Model-generated charter queries remain visible proposals and
  cannot authorize network access. Peer packets retain null hypotheses and
  perspective candidates, and synthesis is instructed to preserve testable
  minority hypotheses instead of treating consensus as truth.
- Added `deepr eval investigation`, a `$0`, zero-call, zero-network six-arm
  structural evaluator with ten contract checks and no semantic quality claim.
  Published the investigation input, plan, charter, position, discussion,
  check, result, learning-manifest, event, and eval v1 schemas.
- `deepr expert consult` now exposes its actual one-shot execution contract:
  zero expert-generation calls, zero peer turns, at most one synthesis call,
  no belief or graph writes, the API synthesis budget fraction, and the total
  transaction ceiling. `--output FILE` explicitly saves the complete consult
  artifact, while ordinary human output states the same interaction and
  learning boundaries.
- Replaced stale first-run `expert chat` hints with the shipped local
  `expert consult` path. Metered expert chat remains gated in v2.36.
- Published `deepr-expert-blueprint-draft-v1`,
  `deepr-expert-blueprint-preflight-v1`, `deepr-expert-blueprint-v1`,
  `deepr-expert-outcome-v1`, and
  `deepr-expert-outcome-summary-v1`, plus
  `deepr-expert-value-review-v1` and `deepr-expert-value-report-v1` for the
  longitudinal value-loop design that compares fresh research, static memory,
  compiled experts, and maintained experts on the same time-sliced held-out
  cases.
- Added Stage 2 durable expert conversation MCP tools:
  `deepr_start_expert_conversation`, `deepr_continue_expert_conversation`,
  `deepr_get_expert_conversation`, and `deepr_close_expert_conversation`.
  Conversations use opaque application handles (not MCP transport sessions),
  optimistic versions, idempotency keys, frozen expert snapshots, local Ollama
  only at `$0`, no metered fallback, and no expert-memory writes. Scoped HTTP
  keys bind ownership and expert allowlists. MCP tool count is now 36.
- Added `deepr mcp validate-conversation` for managed loopback or authenticated
  remote HTTP acceptance of the multi-turn conversation path, emitting
  `deepr-mcp-conversation-validation-v1` without judging answer meaning.
- Published `deepr-expert-conversation-operation-v1` and
  `deepr-mcp-conversation-validation-v1` schemas.
- Added a local Ollama conversation executor and snapshot compiler for proposal-
  only turns with bounded evidence catalogs.
- Added `deepr eval conversation`, a `$0` frozen-fixture structural gate for
  durable expert conversations. Twelve checks cover protocol-neutral identity,
  optimistic versioning, idempotency, typed lifecycle states, bounded frozen
  context, finite retention, content-free audit events, structured advice,
  owner isolation, local-only capacity, and proposal-only authority. The
  repeated-one-shot comparison is structural and semantic quality remains
  explicitly unreviewed.
- Published `deepr-expert-conversation-v1`,
  `deepr-expert-conversation-turn-v1`,
  `deepr-expert-conversation-event-v1`,
  `deepr-expert-context-snapshot-v1`,
  `deepr-expert-conversation-error-v1`, and
  `deepr-conversation-eval-v1` contracts before exposing a live conversation
  tool.
- Added the internal protocol-neutral expert-conversation core under the runtime
  root. It provides a WAL-backed SQLite event and projection store, opaque
  owner-bound handles, idempotent append-before-dispatch reservations,
  optimistic versions, one active turn, expiring attempt leases, exact replay,
  bounded frozen context, proposal-only answer validation, finite retention,
  logical content deletion with retained hashes, projection verification and
  rebuild, and an injected async executor boundary.

### Fixed

- Investigation bulk learning now treats only a provenance-verified producer
  `blocked` or `empty` envelope with no operations as an explicit no-op. Mixed
  dry-runs continue across ready lanes and report no-op counts. Unexpectedly
  empty ready envelopes and every additional schema, target, provenance, or
  operation failure still block the complete transaction before mutation. A
  live three-expert dry-run exposed six ready operations and three no-op
  envelopes with zero writes.
- Claim-verification prompt v2 now requires target-domain relevance to be
  judged from the exact candidate statement. Relevance can no longer be
  borrowed from the surrounding source title, excerpt, query, support summary,
  or rationale when the statement omits the relationship. This remains model
  judgment, not a lexical verdict.
- Investigation synthesis now explicitly preserves evidence maturity and
  temporal qualifiers. Drafts, proposals, release candidates, announcements,
  and scheduled future changes cannot silently become final or shipped
  capabilities in the requested answer.
- Deep investigation prompts now have explicit component and total packet
  ceilings for frozen snapshots, caller inputs, source excerpts, prior
  positions, peer discussion, checking, and synthesis. A `$0` three-expert
  pilot completed research, all positions, one challenge round, and two
  revisions before the third revision correctly failed the 32K-context
  per-call byte gate. It wrote no expert state. Revisions now receive only the
  expert's own rendered source evidence plus caller evidence, so peer dialogue
  cannot silently become evidence. Worst-shape protocol regressions prove every
  prompt fits the pinned 114,688-byte input allowance.
- Windows plan execution now bypasses the Claude npm package's shell shim and
  launches its confined packaged `claude.exe` directly. Other batch shims, a
  missing native binary, or a package path that resolves outside the package
  root still fail before process creation.
- Plan CLI nonzero diagnostics now inspect bounded, secret-redacted stdout and
  stderr. Claude can report authentication failures on stdout; the former
  stderr-only path returned an unactionable empty diagnostic even though the
  failure was available. Prompt echoes remain suppressed.
- Native Ollama investigation requests now explicitly disable separate model
  thinking output. A live deep pilot exhausted its 4,096-token prediction
  allowance in hidden reasoning and returned empty public content. Deepr still
  refuses to reinterpret a reasoning trace as a validated JSON artifact.
- Free retrieval now removes relative click-tracking links and other
  non-retrievable URL forms before allocating bounded fetch slots. Rejections
  are counted without reflecting attacker-controlled URLs into diagnostics.
- Deep-context search routes no longer include explicit evidence URLs in the
  search text. The URLs remain direct retrieval targets, while URL-only deep
  requests avoid an unnecessary discovery query.
- Perspective-only investigation apply no longer advances the expert's factual
  knowledge-freshness timestamp. Bulk apply also reports an explicit empty
  result when no envelopes are selected or ready.
- Graph commit parsing now rejects NaN and infinity across belief,
  hypothesis, concept, stance, original-idea confidence, gap cost, and expected
  value fields. Envelope normalization no longer lets non-finite numbers enter
  persisted expert state.
- A2A API consult now requires both exact metered-capacity consent and a
  separate exact cost confirmation in addition to a positive finite budget. A
  budget can no longer double as permission to spend on that remote surface.
- AWS, Azure, and GCP deployment scripts now load `.env` before resolving cloud
  configuration. Default provider budget examples and templates use `$10`
  daily and monthly ceilings. GCP provider keys moved out of Terraform
  variables and state into a pre-created Secret Manager reference; AWS uses a
  pre-created Secrets Manager ARN; Azure retains secure Bicep parameters in a
  protected ephemeral file. All three hosted job-submit paths remain disabled
  before durable or provider side effects until canonical accounting exists.
- Fixed investigation input-token settlement found during implementation
  audit. Runtime reserved an estimate before dispatch and recorded larger
  measured Ollama input usage afterward, but did not stop when that measured
  count crossed the aggregate ceiling. Measured input and output are now
  settled before artifact acceptance, and a measured aggregate or pinned
  context overrun ends the run as `budget_exhausted`.
- Fixed cross-domain negative transfer found by semantic audit of a local
  three-expert staged-learning run. Structurally valid source-only envelopes for
  the Temporal Knowledge Graphs and Digital Consciousness experts contained
  generic MCP facts. None were applied. Investigation charters now treat
  requested URLs as relevance candidates instead of mechanically propagating
  all of them, claim extraction receives the target expert domain, and the
  independent verifier must return a positive material relevance verdict before
  deterministic commit compilation. A follow-up `$0` run produced zero ready
  writes when deduplication remained uncertain, preserving fail-closed behavior.
- Fixed investigation staged-learning response amplification found in local
  validation. A compiler that ignored its five-claim prompt could expand the
  verifier until it hit the local prediction ceiling. The compiler envelope now
  preserves the original response hash, records raw and dropped counts, and
  retains only the first five model-prioritized candidates. Local runtime token
  settlement now uses Ollama's measured completion count when present and falls
  back to byte estimation only when usage is unavailable.
- Embedding-cache soft cost checks fail closed when cost admission cannot
  run (no more clearing the gate and still dispatching durable embeds).
- Answer reflection LLM evaluation admits soft cost before provider work
  and records spend without bare except-pass.

### Security

- Claude plan execution now obtains a fresh provider observation immediately
  before every dispatch and durably records it before process launch. Paid
  extra usage must be explicitly disabled; missing, malformed, enabled, or
  unwritable overage state fails closed. The adapter pins Sonnet and invokes
  Claude in safe mode with empty tool and MCP surfaces, disabled session
  persistence and slash commands, and no API credential. Unsupported model selection is
  refused. Attempt accounting and legacy injected-probe compatibility no longer
  fabricate an overage-disabled value; only provider metadata may populate it.
  Live validation found that Claude Code 2.1.206 rejects
  `--max-budget-usd 0` before inference because the flag accepts only positive
  values. Deepr removed the invalid flag instead of substituting spend
  permission; the fresh provider-side extra-usage-off proof remains the
  no-bill boundary.
- Live plan validation also found that `--bare` intentionally suppresses stored
  OAuth and keychain authentication. It was replaced with `--safe-mode`, which
  preserves plan authentication while disabling customizations, plus an
  explicit empty tool set, strict empty MCP configuration, disabled slash
  commands, and disabled session persistence. The corrected Claude probe
  returned exactly `OK` with paired quota and `$0` cost events.
- Antigravity plan execution is now blocked before vendor launch. Its native
  tools and transcript side effects cannot currently be confined for untrusted
  research prompts, so explicit selection no longer overrides that missing
  safety property. It remains visible for diagnostics only.
- Remote MCP access now preserves immutable caller identity through admission,
  object creation, reads, subscriptions, cancellation, and resource access.
  Scoped keys enforce owner, expert, tool, rate, and budget limits at the
  sensitive boundary instead of trusting caller-supplied identifiers. Anonymous
  compatibility mode cannot inherit operator credentials or paid authority.
- REST, web, WebSocket, council, A2A, and deployment entry points now fail
  closed on missing authentication or explicit metered consent as appropriate.
  WebSocket connections authenticate before session work and have a bounded
  worker cap. Cloudflare ingress rejects request bodies above 1 MiB.
- Every reviewed metered path now reserves before dispatch, marks dispatch,
  settles provider usage or a conservative bound, and writes the canonical
  append-only ledger idempotently. Non-finite budgets and costs fail closed;
  queue, poller, cancellation, portrait, embedding, and provider-usage edge
  cases no longer create silent-money or double-ledger paths.
- Plan-quota child execution now strips known metered credential variables,
  verifies auth posture, restricts native tools and argv, bounds stdout and
  stderr independently, binds transcript recovery to an attempt nonce, and
  owns descendant cleanup through Windows Job Objects or Linux subreaping.
  Unsupported process-ownership platforms fail closed. Claude Code is the only
  current safety-eligible adapter and still requires fresh overage-disabled
  proof on every dispatch. Codex, OpenCode, Kiro, Grok, Antigravity, and Copilot
  are fleet-visible but execution-blocked for native-tool, side-effect,
  auth-provenance, overage, policy, or metered-accounting reasons. Explicit
  `--plan` never overrides that decision.
- Outbound MCP children receive a minimal allowlisted environment. Only curated
  free tools can execute until a tool has an enforceable maximum-cost contract;
  paid or unclassified outbound tools are refused. Ollama is restricted to
  loopback, browser-backed search tools without complete accounting remain
  disabled, and local approvals require a real interactive TTY.
- URL fetching now pins the validated network address through connection,
  revalidates redirects, caps decompressed and extracted bytes, and keeps
  browser engines disabled where equivalent SSRF controls are unavailable.
  Investigation file and artifact reads are root-confined, hash-verified, and
  bounded, including DOCX expansion.
- Expert graph commits now require producer-owned provenance. Sync envelopes
  bind exact extraction and verification artifacts; investigation envelopes
  bind the completed run, artifact index, roster, position, checker, and target
  expert. Caller-selected JSON, self-declared verifier labels, peer dialogue,
  and synthesis text cannot authorize factual writes.
- Report absorption, sync, and investigation learning now preserve independent
  source identity, reject provenance laundering and grounding-refuted factual
  claims, and keep model-only no-change output from advancing freshness. Failed
  portraits and partial work no longer overstate success.

## [2.36.2] - 2026-07-14

### Fixed

- Metered chat research and embedding paths no longer append a second
  cost-ledger event after durable admission settlement. Session remaining
  budget is updated with ``mirror_chat_session_spend`` only. Deep-research
  jobs can be reconciled after completion via
  ``ExpertChatSession.reconcile_deep_research_job`` with an idempotent
  ``job:{id}:final_usage`` observation that records only unaccounted
  overrun on the ledger (not full actual again) and mirrors positive
  delta into the chat session.
- Standard-research GPT fallback no longer calls ``record_cost`` after
  durable backend settlement (session mirror only).
- SkillExecutor defaults ``allow_metered_tools=False`` (fail closed). Paid
  tools require explicit opt-in; skill manifests clamp timeout and budget
  ceilings and map unknown ``cost_tier`` values to ``high`` rather than free.
- Soft cost preflights (citation validation, gap discovery, map-reduce,
  multi-pass, curriculum, knowledge synthesis, task planner) now fail
  closed when cost admission cannot run, instead of clearing the gate and
  dispatching paid work unbudgeted. Bandit S and C901 ratchets tightened.

### Changed

- Live metered expert chat now requires two independent operator signals:
  the release substrate flag and ``DEEPR_ALLOW_METERED_EXPERT_CHAT=1``.
  Missing confirmation returns
  ``metered_expert_chat_confirmation_required`` before provider work.
  The substrate flag remains false in this release.
- Metered skill tools (when ``allow_metered_tools=True``) now share
  ``execute_reserved_fixed_cost_async_call`` for durable reserve, dispatch
  mark, and settlement of tier estimates. Soft tool failures settle at ``$0``;
  raised failures consume the hold conservatively. Live expert chat still
  constructs skill executors with ``allow_metered_tools=False``.
- Embedding-cache document and query embeds refuse provider dispatch unless
  the same dual metered-chat confirmation gate allows spend, matching chat
  backends and research helpers.
- Documented the metered expert-chat re-enable review checklist in
  ``docs/design/metered-expert-chat-reenable.md``.

## [2.36.1] - 2026-07-13

### Changed

- Plan-quota subprocesses now drain stdout and stderr concurrently under an
  independent 8 MiB raw-byte ceiling for each stream. Overflow kills and reaps
  the process tree, returns `output_limit_exceeded`, records unknown quota usage
  plus one paired `$0` cost event, and never promotes the bounded partial output
  or falls through to another backend. Timeout and cancellation cleanup remain
  bounded on Windows and Linux. Windows children enter a kill-on-close Job
  Object before they resume, Linux children run under a child-subreaper
  supervisor, and other POSIX platforms fail before launch when equivalent
  detached-descendant ownership is unavailable. Cleanup never
  re-buffers output through `communicate()`, closes transports on every terminal
  cleanup path, applies the elapsed deadline to launch, and surfaces uncertain
  Job Object cleanup as a typed failure. Windows handle closure has bounded
  retries; an unresolved handle remains in a durable in-process retry registry
  that blocks later launches. Cleanup uses stable process and Job Object handles,
  never a reusable PID. Linux reports launch,
  runtime, and cleanup status over a parent-only pipe; failed child enumeration
  and forced supervisor termination fail closed. Antigravity transcript dispatch
  and recovery are cross-process serialized and correlated with a unique
  per-attempt prompt nonce appended after the pre-dispatch byte offset. Snapshot
  work runs off the event loop under the operation deadline; root enumeration,
  changed candidates, actual bytes read, decoded answers, and line iteration are
  bounded under one 8 MiB operation ceiling. Lock release, late-launch cleanup,
  and launch-plus-cleanup uncertainty remain typed without masking cancellation.
  Research and probe failures preserve dispatch truth, attempt outcome, attempt
  id, paired-ledger status, and the no-metered-fallback contract, including
  canonical accounting failure after a successful vendor response.
- Metered expert-chat durable admission substrate: OpenAI and Anthropic
  complete/stream paths use shared reserve, dispatch-mark, and settlement
  wrappers when execution is enabled; quick lookup, follow-up, and compact
  paths pass explicit per-call ceilings; Grok standard-research and
  deep-research job submission use the same admission helper; embedding-cache
  document and query embeds reserve before provider work; sessions serialize
  turns with an asyncio lock and pass `min(estimate, session_remaining)` as
  each call ceiling; missing output caps derive `max_tokens` from half the
  dollar hold. Accounting-only fields never reach provider params. Production
  remains fail-closed via `METERED_EXPERT_CHAT_EXECUTION_ENABLED = False` until
  a final re-enable review after durable skill-tool metering and explicit
  spend-confirmation criteria clear. Startup banner unit tests isolate dumb-terminal and
  `NO_COLOR` host environments so CI and agent shells do not false-fail the
  suite. `ExpertChatSession` research helpers moved to
  `deepr.experts.chat_research_ops` so the file-size ratchet does not grow.

## [2.36.0] - 2026-07-12

### Added

- Consults now allocate their final trace id before cancellable setup and open
  an append-only `deepr-consult-lifecycle-event-v1` journal before backend
  construction or dispatch. The journal records bounded phase, ownership,
  logical-work, elapsed-time, capacity, spend, cancellation, and failure state
  without storing answers or private reasoning. Final consult traces remain the
  derived transaction artifact under the same id.
- Added `deepr eval deliberation`, an offline `$0`
  `deepr-deliberation-eval-v1` evaluator over eleven frozen structural cases.
  It checks lineage, independent first positions, targeted questions, dissent
  preservation, typed stops, call ceilings, proposal-only authority, inert
  adversarial text, and no-write/no-fallback boundaries. Semantic review stays
  `unreviewed`; no live multi-round CLI, MCP, or A2A surface is enabled.
- Published the lifecycle and deliberation evaluator schemas and registered
  exact `openai/gpt-4o-mini` pricing and context metadata. The documented
  registry snapshot now contains 56 models, including 39 active benchmarkable
  public text or research models.
- Published `deepr-recon-evidence-handoff-v1` with a frozen fixture for
  evidence-only Recon observations. The contract forbids belief-write authority
  and keeps inferred infrastructure relationships labeled as observations for
  later verification.

### Changed

- One-shot consults now use a 600-second cumulative elapsed ceiling by default,
  accept an explicit ceiling up to 21,600 seconds, and cap one canonical roster
  at 10 experts. Case and slug aliases resolve to one canonical identity;
  duplicate identities fail before dispatch.
- Consult lifecycle and final-trace storage run off the event loop, use bounded
  process-local and OS lock waits, and remain owned through cancellation.
  Cancellation never selects another backend. Retryability is limited to
  failures proven to occur before provider work or any possibly partial write.
- API council synthesis uses exact supported pricing, conservative token and
  context bounds, full reservation before dispatch, provider usage settlement,
  and canonical append-only cost events. OpenAI cached input is separated when
  reported; Anthropic uses native Messages usage without unsupported cache
  controls. Live metered perspective fallback remains gated when stored expert
  context is unavailable, even when metered synthesis itself was explicitly
  approved.
- Every standalone metered `ExpertChatSession` dispatch now fails closed before
  provider work. Local and explicit plan `deepr_query_expert` read-only turns
  remain available, and API council synthesis remains a separate bounded
  surface. The release gate is
  `METERED_EXPERT_CHAT_EXECUTION_ENABLED = False` and returns
  `metered_expert_chat_accounting_unavailable`. No metered expert-chat live
  validation was performed or claimed.
- Unsafe metered expert lifecycle entry points also fail closed in v2.36:
  nonlocal profile creation and `--learn`, API curriculum planning,
  provider-backed refresh and synthesis, resume, normal metered CLI and MCP
  reflection, API gap filling, explicit API sync and sync-all, paid portraits,
  API consult-quality judging, live provider benchmarks, and paid corpus
  calibration. Local, scheduled, dry-run, history-only, and explicit plan-quota
  paths where available, plus `$0` calibration from existing graded pairs, remain
  available.
- Direct research preview, reservation, queued metadata, provider payload, and
  settlement now share one finite request envelope covering input, output,
  provider-request, tool-call, and serialized-byte ceilings. Exact pricing and
  bounded OpenAI or Azure built-in tools remain usable; unknown pricing,
  unsupported bounds, Gemini managed Deep Research, Azure Foundry agents, xAI
  multi-agent fan-out, and unpriced tool loops fail before provider work.
- Hosted file upload, file search, vector-store creation or attachment,
  automatic cross-provider metered fallback, and metered batch, campaign, team,
  prepared campaign, continuation, and autonomous multi-round execution now
  fail closed. Their restoration requires complete storage lifecycle pricing or
  one durable parent reservation with separately settled nested calls.
- Legacy metered `deepr check`, `deepr make docs`, `deepr make strategy`, and
  `deepr agentic research` fail before provider construction until they use the
  shared durable call transaction. MCP sampling no longer silently falls
  through from host capacity to an unaccounted provider fallback.
- Plan-quota attempt accounting now writes paired idempotent quota and `$0` cost
  events with required durability and bounded locks. Dispatch-boundary errors,
  cancellation, timeout, launch failure, and post-launch runner failure retain
  honest usage uncertainty and partial-accounting status.
- The v2.36 validation pass used local or frozen fixtures and made no paid
  provider calls.
- Bundled host-agent skill guidance now distinguishes executable local, plan,
  bounded single-job API, visible/read-only, and gated capacity. It no longer
  recommends agentic research, API expert chat, hosted context, metered fan-out,
  or automatic provider fallback. Its lexical research-decision helper is now
  a non-authoritative preview router with no static price or paid-model verdict;
  exact provider preview and explicit approval own admission.

### Fixed

- Read-only council selection no longer creates or rewrites expert belief state.
  Canonical roster selection and consult traces now preserve exact runtime
  capacity, dissent, truncation, and typed synthesis failure without treating a
  structural result as semantic acceptance.
- Consult trace and lifecycle writers now serialize across threads and
  processes, fail closed on corrupt or partial journals, keep storage paths out
  of public errors, and preserve settled cancellation cost before terminal
  lifecycle state.
- Metered synthesis settlement now completes before fallible completion hooks,
  runs off the event loop, survives cancellation without a hidden late writer,
  and attaches recovery metadata when canonical settlement fails.
- Cost and quota ledgers now reject non-finite money or quota values, fail
  closed on malformed history before an accounting append, detect conflicting
  idempotency keys, and re-run a required fsync before accepting a replay after
  ambiguous durability failure.
- Plan CLI launch cancellation now retains ownership of a process that appears
  late, then kills and reaps it. Windows taskkill and post-kill cleanup are
  bounded; prelaunch scratch, stdin encoding, and timeout validation cannot be
  misclassified as vendor dispatch; public runner errors omit private paths.
- Shared metered-call helpers now mark durable dispatch before invoking a
  provider, conservatively settle the full reserved ceiling for cancellation,
  provider failure, or malformed usage, and keep reserve, mark, settle, and
  refund work off the event loop and owned through cancellation.
- Research reservation store operations now close every SQLite connection
  explicitly after commit or rollback, including cancellation cleanup, so
  Windows does not retain database handles after an operation returns.
- `scripts/check_costs.py` now reads the canonical append-only cost ledger
  instead of the obsolete `research_queue` SQLite table. A subprocess
  regression covers the standalone QA command.
- The legacy `scripts/submit_doc_research_jobs.py` no longer constructs an
  OpenAI provider or submits an unreserved six-job batch. It is now a
  compatibility stub that returns `research_parent_budget_unavailable` before
  filesystem writes or provider construction, with a subprocess regression.
- Direct `scripts/benchmark_models.py` execution now applies the same v2.36
  fail-closed live-provider gate as the supported CLI. Provider validation,
  evaluation, and judge calls cannot bypass admission, while `--dry-run` no
  longer performs optional network model discovery.
- `scripts/analyze_doc_gaps.py` and the `scripts/discover_models.py --llm`
  path now fail closed before credential loading or model work. Offline registry
  display and read-only provider model-list discovery remain available.
- Interactive `deepr expert chat` now fails before session construction. Its
  task-planning and council slash commands, hosted-vector upload helper, and
  legacy knowledge-synthesis calls carry independent inner gates so direct
  command or Python invocation cannot reach an unreserved charge.
- Capacity guidance no longer suggests a plan fallback during an explicit local
  wait, and revocation guidance names only commands that can actually recover
  the blocked state.
- The API-consult zero-budget regression now normalizes Click's wrapped output,
  so the same error contract passes on Windows and Linux terminal widths.

### Security

- A2A consult validation now requires exact booleans and finite numeric budget
  and elapsed values instead of accepting truthy or coercible substitutes.
- Metered council synthesis refuses unknown pricing, unaffordable context or
  output bounds, invalid usage, actual cost above the reserved bound, and
  non-finite settlement. Deepr-created OpenAI and Anthropic synthesis clients
  disable hidden SDK retries so one admitted dispatch cannot multiply behind
  one reservation.
- Plan and consult accounting surfaces preserve path-safe typed errors, exact
  attempt or trace ids, and paired-ledger status without rendering raw OS
  exceptions or credential-bearing CLI output.
- Research dispatch refuses a reservation smaller than its exact request
  envelope, persists and revalidates every bound before provider dispatch, and
  conservatively settles a marked attempt on provider failure. A definite
  pre-dispatch validation failure refunds its hold.
- AWS hosted research now returns
  `aws_metered_research_accounting_unavailable` before API request parsing or
  DynamoDB and SQS writes. The Fargate worker independently blocks legacy or
  manually queued work before provider import or construction and records only
  the fixed path-safe failure contract.

### Migration

- Callers with more than 10 experts must split the roster into separate bounded
  consults. Callers that need more than the new 600-second default must pass an
  explicit `max_elapsed_seconds` no greater than 21,600.
- The lifecycle journal and evaluator schemas are additive derived artifacts;
  existing belief stores and `deepr-consult-trace-v1` records require no data
  migration.
- Existing callers of standalone metered expert chat must use local or explicit
  plan read-only query capacity, or the separate bounded council synthesis
  surface, until the P1 restoration contract is complete.
- Callers of gated metered expert lifecycle commands must use local, scheduled,
  dry-run, history-only, or explicit plan-quota equivalents where available.
  Paid `eval calibrate --corpus` must
  be replaced with `$0` `eval calibrate --from` until each surface migrates to
  the shared durable per-call and parent-run budget transaction with storage
  and tool pricing.
- Hosted-context callers must use local source packs or local expert files.
  Multi-call research callers must submit bounded jobs one at a time. Legacy
  fact-check and artifact-generation callers must use direct bounded research or
  local or explicit plan expert consultation until their transaction gates are
  complete.

## [2.35.0] - 2026-07-11

### Added

- Scheduled local sync, sync-all, local route-gaps, and plan-backed compiled
  sync with a local recall embedder now take a read-only, best-effort GPU
  utilization observation before local model dispatch. Confirmed contention records
  durable per-expert `capacity_unavailable` WAITING outcomes with a bounded
  30-minute, 2-hour, then 6-hour retry cadence and never sleeps in-process or
  falls through to plan/API capacity. `deepr capacity` and `capacity next`
  expose local capacity as `free`, `busy`, or `unknown`; missing or malformed
  platform support remains unknown, and resident Ollama VRAM is not treated as
  contention. Busy artifacts preserve the requested verb and material options
  as argument-safe argv plus selected capacity/model metadata, and embedded
  guidance never advertises a fallback that contradicts an explicit-local
  wait. Explicit local work without `--scheduled` remains an operator override.
- `deepr expert migrate-legacy-state NAME` now previews a one-expert migration
  of known runtime artifacts from legacy display-name directories into the
  canonical expert directory. Apply refuses differing collisions, verifies
  copied bytes before removing a source, and leaves unknown content untouched.
- Python source and wheel distributions now include the built dashboard plus
  required configuration, skill, and template data. The frontend archive is
  deterministic, wheel contents are validated in CI, and package builds fail
  when the committed dashboard archive is missing or stale.
- Added an evidence-gated polyglot architecture decision and a measured local
  baseline. Deepr remains Python-first while explicit benchmark, correctness,
  packaging, fallback, and end-to-end value gates define when a bounded Rust
  engine, Go hosted runner, Mojo kernel, or free-threaded Python experiment may
  be justified.

### Fixed

- Frontend archive generation now normalizes generated text assets to LF and
  pins ZIP creator metadata instead of inheriting platform defaults. Archive
  members sort by their case-sensitive POSIX names instead of platform path
  semantics, and intermediate entries are stored without zlib-dependent
  compression. A Windows-produced release payload now rebuilds byte-for-byte
  on Linux CI while the final wheel and sdist remain compressed.
- Public installers and `deepr upgrade` now resolve an exact version-matched
  wheel from the latest GitHub release, validate that the asset belongs to the
  Deepr repository, and stop before subprocess changes when release metadata is
  offline, invalid, or missing the wheel. Documentation now states that GitHub
  Releases is the working binary channel, PyPI is future/manual, editable
  installs receive source-update guidance, and installer next steps accept
  local Ollama, supported plan CLIs, or API providers.
- Root CLI help and version handling now use a static lazy command registry,
  while provider and expert package exports load their implementations only on
  first use. A 20-process Windows benchmark reduced `deepr --version` p95 from
  roughly 4 to 5.4 seconds to about 223 ms and root help to about 217 ms. Import
  regressions prove these no-provider paths do not load OpenAI, Anthropic,
  Google, Azure, NumPy, or expert-chat implementations.
- Quota-ledger reads and durable appends now share one resolved-path lock across
  instances and an OS-backed lock across processes. Spawned-writer regressions
  prove concurrent fleet observations preserve every JSONL event on Windows.
- Brave, Tavily, and built-in scraper requests no longer execute synchronous
  network work on the async event loop. Concurrency regressions prove other
  tasks can continue while these compatibility adapters use bounded worker
  threads.
- Fresh/deep context and topic-learning page retrieval now preserve exact caps
  and output order while using four slots across distinct hosts and serializing
  requests to the same normalized host. Built-in DuckDuckGo and automatic
  multi-query search stay serial, explicit backends use bounded search fanout,
  and worker polling checks at most eight unique jobs concurrently with
  per-job in-flight protection and cancellation cleanup.
- Direct HTTP and Wayback page bodies now stream under an 8 MiB default
  decompressed-byte ceiling configurable with `SCRAPE_MAX_RESPONSE_BYTES`.
  Trustworthy oversized lengths fail before a body read; chunked and compressed
  bodies stop at the limit plus one byte; the failure is typed and cannot fall
  through to heavier strategies. Wayback metadata has a separate 256 KiB limit,
  and untrusted snapshot URLs and every redirect pass the public-host SSRF gate
  before dispatch with all intermediate responses closed.
- Browser expert-chat thought markers now use the packaged Lucide icon set
  instead of emoji glyphs. A frontend source-policy regression rejects emoji
  and en or em dash characters in authored frontend source.
- Council synthesis now reports output-limit and reasoning-only responses as
  incomplete instead of successful. Local Ollama synthesis disables hidden
  reasoning through its supported compatibility option. Durable consult traces
  now allocate the trace id before one append-only write and record the same
  roster, capacity, trace, and no-fallback contract returned by CLI and MCP,
  including explicit rosters and truncated results.
- Concurrent absorb through CLI or MCP now takes one non-blocking per-expert
  guard before store, backend, or model construction. A colliding run exits at
  `$0`, preventing stale snapshots from admitting duplicate beliefs. The wider
  cross-verb knowledge-mutation transaction remains tracked separately.
- Thought logs, hierarchical memory, document reconstruction, graph and RAG
  state, feedback, prompt optimization, and knowledge consolidation now resolve
  through the canonical expert directory unless an explicit storage override
  is supplied. Generated memory-card commands use the same canonical identity.
- Reconciliation-aware cost attribution now applies a unique append-only
  correction to the derived provider/model breakdown without changing raw
  events or dollar totals. Zero-dollar correction events no longer inflate call
  counts, and ambiguous or malformed corrections remain unapplied.
- Consult trace defaults now honor `DEEPR_DATA_DIR` before the legacy per-user
  path, preventing unit evaluations from mixing live operator traces into test
  results while retaining backward compatibility when no runtime root is set.
- Expert knowledge freshness now advances both the cutoff and last-refresh
  fields from the successful completion observation across accepted absorption,
  topic learning, source-backed sync, graph commits, corpus and vector writes,
  MCP, chat, learner, reflection follow-ups, and gap filling. Dry runs,
  all-rejected absorption, under-ready evidence, failed or empty ingestion, and
  ungrounded no-change markers remain non-advancing. Partial file learning
  counts only successful uploads. `expert reconcile-freshness` provides a
  cost-$0 preview-first metadata repair based only on accepted append-only
  events for currently live beliefs, with no provider call or belief mutation.
- Queue-backed research dispatch now restores the persisted cost reservation
  immediately before its atomic submission claim and verifies the exact
  reservation ID, job ID, provider, model, and held maximum against an active
  job-owned row. Missing, closed, or mismatched holds fail durably before any
  provider POST. A transient reservation-store read failure keeps the job
  queued and its possible hold intact for retry. The modern CLI now uses the
  same gate instead of trusting only its in-memory reservation.
- The local research queue now has one compatibility-safe path contract across
  both legacy config loaders and no-argument `SQLiteQueue` callers. An explicit
  `DEEPR_QUEUE_DB_PATH` wins, `DEEPR_DATA_DIR` places the queue under
  `<runtime-root>/queue/research_queue.db`, and an unset environment preserves
  `queue/research_queue.db`. Unit tests pin both variables to a per-test temp
  root so CLI commands cannot populate the workspace queue. `deepr doctor` now
  inspects the real `research_queue` table in SQLite read-only mode and reports
  queued zero-attempt rows older than 24 hours as advisory lifecycle candidates,
  including reservation-reference counts, without changing jobs or holds.
- Compiled graph commits now apply the verifier-ready subset when one claim
  verification artifact contains both accepted and rejected candidates. Each
  rejected candidate and reason remains in the envelope, sync reports ready and
  blocked counts, and apply still validates all selected operations before any
  write. Top-level extraction or verification schema, kind, model-response, or
  response-failure defects continue to block the entire envelope. Regression
  coverage preserves the live 7-candidate shape with 4 atomic writes and 3
  reviewable rejections.
- Metered-at-margin plan adapters now fail before probe or client construction
  until they implement adapter-specific deterministic estimates, durable cost
  reservations, provider-usage settlement, and canonical cost-ledger writes.
  This closes Copilot `$0` accounting paths in `capacity probe-plan`,
  `capacity probe-fleet`, expert sync, and expert absorb, including JSON and
  `-y`; retained backend choices and acknowledgement flags cannot override the
  gate, while non-metered plan adapters are unchanged.
- Plan CLI failures now preserve a bounded credential-redacted terminal stderr
  cause instead of truncating the start of a banner or progress stream, with
  prompt-overlap suppression before display. Every eligible dispatched attempt
  writes exactly one canonical `$0` cost event. Successful usage, exhaustion,
  ambiguous nonzero/timeout/empty-output attempts, and launch failures retain
  distinct honest quota metadata, and fleet status no longer calls an ambiguous
  failed attempt active.
- Codex's current `You've hit your usage limit` stderr wording now records an
  exhausted plan instead of an unknown failed attempt. Its absolute
  `try again at H:MM AM/PM` hint resolves through the host timezone and DST
  rules to one future UTC reset, including next-day rollover. Ambiguous,
  nonexistent, or unavailable local clocks remain unknown rather than using a
  guessed offset, and the phrase is never classified from answer stdout.
- Non-dry single-expert sync and each overlap-locked sync-all attempt now append
  a durable RUNNING loop snapshot after the
  overlap lock and before maintenance-engine construction, then appends its
  completion or caught execution failure with the same run id. A hard process
  termination therefore leaves visible interrupted-work state instead of
  source-pack partials with no loop record. Dry runs remain write-free, and an
  unavailable loop store blocks dispatch rather than allowing untracked work.
  Caught failures preserve any settled non-negative spend exposed by the error
  chain in both the failed run and sync-all rollup instead of resetting it to
  `$0`.
- Local expert maintenance now honors the model recorded by
  `expert make --local --local-model` instead of silently replacing it with
  the first process-wide Ollama default. Explicit command and admitted-capacity
  models still take precedence, non-local profiles retain the existing default,
  and the shared resolution contract covers sync, forced-local roster sync,
  absorb, topic learn, OKF absorb, and gap-fill construction.
- API-backed expert absorption now enforces one caller-supplied run ceiling
  across extraction plus every dynamically routed contradiction, dedup, and
  optional adjudication call. Each dispatch reserves before provider work,
  derives a provider `max_completion_tokens` cap from exact model pricing and a
  conservative input bound, settles reported token usage into the canonical
  append-only cost ledger, and
  contributes to the returned aggregate `actual_cost`; a missing usage record
  consumes its hold and an unavailable budget or settlement fails closed.
  Direct CLI, MCP, OKF, sync, and gap-fill totals now use settled cost, including
  paid previews and partial failed runs. MCP no longer records a duplicate
  process-local estimate, adjudication cannot write contested state after a
  budget denial, and explicit local or prepaid-plan absorbers retain `$0` cost.
- Contradiction routing can no longer become semantic graph truth by itself.
  Normal `ConflictResolver.detect_contradictions` returns only model-selected
  pairs, and generic `BeliefStore.add_belief` never persists lexical router
  hits as typed contradiction edges. After an initial absorb-time YES, a second
  fresh-context structured disconfirmation pass reverses statement order and
  searches for a compatible reading; only two agreeing judgments create a
  model-confirmed edge. Ambiguous or disabled verification preserves both
  claims without an edge or lexical dedup collapse. Contested read surfaces now
  expose model-confirmed versus unverified provenance, and continuity
  methodology v1.3 separates structural surfacing from verification coverage
  without claiming either proves semantic accuracy.
- Ordinary expert health checks are read-only again. Manual and scheduled
  audit-only paths no longer append loop records or expose a pending execution
  state for proposed actions. Scheduled action-plan JSON now uses
  `deepr-health-check-action-plan-v2`; the v1 schema remains published for
  historical consumers. Explicit `--archive-stale` mutation and wait paths
  continue to record durable loop state.
- Legacy CLI and web conflict-resolution mutations now fail before expert-store
  or provider construction. Their numeric budget previously limited only pair
  count while detection, adjudication, and consensus calls could bypass durable
  reservation and canonical settlement. The `$0` contested view remains
  available while a fully accounted local/plan-first replacement is tracked.
- Fresh and deep local or plan-context sync now sends search a concise
  subscription topic plus bounded focus instead of the full synthesis prompt,
  while retaining explicit URLs and the full answer instructions for the
  generation backend. A provenance-only preflight requires enough replayable,
  content-addressed evidence before local or plan generation, without requiring
  every search result to fetch or making a lexical relevance verdict. Sparse
  packs persist for diagnosis and return a retryable no-metered failure without
  advancing sync cadence or consuming local model or plan quota.
- Topic `expert learn` and `learn-web` no longer count search snippets or failed
  page fetches as synthesized live sources. Search-discovered runs require two
  fetched, content-addressed pages before local or plan generation, while an
  explicit URL retains a one-source path. Every attempt persists a source pack,
  manifest, source notes, and snapshots under the configured expert root, and a
  successful run also persists its report. Candidate extraction selects exact
  supporting labels; only the selected replay pointers enter each belief, and
  candidates without a valid pointer are rejected. Under-ready runs remain
  retryable, never fall through to metered capacity, and do not update knowledge
  freshness.
- Topic-learning extraction now accepts an exact replay-catalog value or treats
  one citation-style bracket pair as key form, so both
  `source_note:sn_...:w0` membership and `[S1]` resolve without fuzzy matching.
  Unknown pointers, semantic aliases, nested wrappers, and citation prose remain
  invalid. An all-rejected run no longer advances expert freshness. Human output
  groups rejection reasons and identifies failed retrieval candidates with
  bounded labels and URLs that omit userinfo, query parameters, and fragments.
  Structured learn-web failures suppress redundant low-level strategy warnings;
  generic scrape callers retain their existing warnings.
- Browser expert chat now requires an explicit API backend, positive bounded
  session budget, selected chat mode, and two metered-cost acknowledgements
  before provider construction. Socket.IO follow-ups and slash commands reuse
  one serialized session, cannot raise its approved ceiling, and clean up on
  explicit end, disconnect, or terminal failure. The REST fallback enforces
  the same contract, while unsupported browser local and plan capacity is
  rejected explicitly.
- Browser Stop now cancels the in-flight chat coroutine on its owning event
  loop, requests cancellation for accepted background provider jobs where the
  provider exposes it, suppresses conversation save and completion after
  cancellation, and closes provider plus cost-session resources before the
  `chat_cancelled` acknowledgement. Each browser turn holds its approved
  remaining ceiling durably, refunds it before dispatch, or settles the
  unaccounted remainder conservatively after an ambiguous dispatch. The UI
  waits for that acknowledgement before preserving partial text and no longer
  terminates healthy 5-20 minute modes with an artificial 60-second timeout.
  Provider exceptions returned through the legacy session string interface are
  typed as terminal failures before browser save or completion. Optional
  follow-up suggestions now reserve a conservative, 200-output-token bound,
  settle reported usage or ambiguous failure cost, and skip provider dispatch
  when that bound does not fit the approved session ceiling.
- Browser chat now initializes its displayed session ceiling from the loaded
  server maximum and clamps stale or oversized values. Terminal turn failures
  remain visible as failed assistant entries, retain partial text, and require
  the user to re-confirm the metered ceiling before Retry. Durable browser holds
  use the validated routed API provider/model passed to the turn, fail closed
  when that identity is unknown or mismatched, and label an ambiguous
  unaccounted-ceiling settlement as conservative rather than provider-reported
  actual usage. OpenAI and Anthropic expert-chat clients disable hidden SDK
  retries so one admitted dispatch cannot silently multiply behind one Deepr
  reservation. `costs show --daily-limit` and `--monthly-limit` now apply their
  explicit display overrides after persisted dashboard state loads.
- Cost Intelligence now distinguishes a loading model breakdown, a retryable
  ledger-query failure, a populated model breakdown, and a genuinely empty
  time range. The web breakdown endpoint has regression coverage proving it
  reads model-attributed and unknown-model events from the canonical ledger.
- Web polling now resolves the provider recorded on each persisted job for
  status reads, terminal cost settlement, cancellation, and provider-resource
  cleanup. Unknown or unavailable adapters remain active and visible without
  falling through to OpenAI. The OpenAI-only single and batch dashboard
  submission paths reject other provider model families before reservation or
  provider construction and persist their OpenAI ownership explicitly.
- `deepr web` now refuses to run the Werkzeug development server on a
  non-loopback interface, even when API authentication or the legacy public
  bind acknowledgement is present. Loopback development remains supported;
  network exposure requires a production WSGI server.
- Direct `python -m deepr.web.app` startup now passes Flask-SocketIO's Werkzeug
  safety override only through a helper that first validates the bind as
  loopback. This keeps intended local development startup working while
  preserving the non-loopback refusal before server construction.
- Installation guidance no longer claims an unavailable public PyPI package.
  Until a separate PyPI publication workflow exists, releases provide verified
  wheel and source archives on GitHub and source installation remains supported.

## [2.34.4] - 2026-07-10

### Security

- Read-only expert guidance resolves belief storage only from an existing,
  containment-validated directory enumerated below the configured expert root;
  stored or command-line expert names do not become unchecked filesystem paths.

### Added

- Added `deepr expert next NAME`, a `$0`, read-only navigator that returns a
  bounded action plan from current claims, freshness, gaps, contradictions,
  and durable learning-loop evidence. Its published `deepr-expert-next-v1`
  contract uses argument-safe argv plans, checks capacity before scheduled
  compiled sync, and explicitly disclaims semantic maturity scoring and policy
  changes.
- Added current research and staged designs for forgetting-aware expert
  improvement, bitemporal event authority, device-partitioned continuity,
  historically grounded perspective lenses, and modern agent-harness run
  control.

### Changed

- `deepr doctor`, README, ROADMAP, expert docs, supported-surface docs, and the
  portability ADR now state that generic synced folders support sequential
  device use only: one writer at a time, then a completed sync before switching
  devices. Concurrent multi-device mutation remains planned rather than
  marketed as shipped.
- Portability documentation now states that `DEEPR_DATA_DIR` also relocates
  queues, traces, benchmarks, observability artifacts, and several MCP
  databases instead of incorrectly describing them all as machine-local.

### Fixed

- Local experts no longer appear blocked merely because they have no provider
  vector store, and incomplete or stale expert guidance now routes through
  `deepr expert next` instead of emitting a topic-less learning command that
  cannot run.

## [2.34.3] - 2026-07-10

### Security

- Reserved provider cleanup identifiers are now server-owned job metadata.
  Public API, single-job web, and batch web submissions reject those fields,
  and public job responses
  redact them so callers cannot select another same-credential provider file or
  vector store for deletion.
- Provider failures now persist and log fixed diagnostics plus bounded exception
  class names instead of provider-controlled response or exception content.
- Metadata validation failures now return fixed public errors instead of
  exception-derived text across REST and web submission paths.
- Tightened the no-growth security-lint ratchet from 86 findings to 84 after
  the lifecycle hardening removed two findings.

### Changed

- API, web, and CLI cancellation now reports success only after the job
  transition, cost-reservation closure, and provider-resource cleanup are confirmed. Unconfirmed outcomes
  remain visible as retryable failures.
- Cancellation resolves the provider recorded on the job, atomically preserves
  concurrent terminal history, and remains available for provider-free queued
  jobs after credentials are removed.
- Repeated cancellation verifies or repairs durable cost closure before
  returning success, including after an interrupted queue or settlement step.
- The Research Live page stops polling on cancellation and keeps failed
  cancellation attempts visible with an actionable retry message.
- Provider `incomplete`, `failed`, and `cancelled` terminal states now converge
  deterministically across worker and web polling paths. Unknown future status
  values remain active, bounded, and observable until the provider contract is
  understood.
- CLI result retrieval and stale-list refresh now settle canonical cost, verify
  the ledger, clean provider resources, persist results, and only then mark a
  provider-completed job `COMPLETED`.

### Documentation

- Replaced removed `research wait`, `research trace`, and `jobs export` examples
  with the current durable-status, direct trace-flag, and stored-result commands.
- Updated the supported-version policy and documented truthful cancellation
  semantics.

## [2.34.2] - 2026-07-10

### Security

- Stopped provider validation from echoing unexpected model response content
  into console and dashboard-captured output. Unexpected responses now fail
  validation and produce a nonzero command exit while preserving a fixed
  diagnostic state and latency.
- Replaced benchmark-start exception serialization with a fixed validation
  response so internal exception details cannot cross the HTTP boundary.

## [2.34.1] - 2026-07-10

### Changed

- Bound web benchmark approval to the exact tier, quick-run, and judge options
  used for its cost estimate. Changing an option now invalidates the approval,
  and provider readiness filters fail closed when configuration is unavailable.
- Added scoped recovery actions to web expert, trace, model, and settings
  surfaces so a secondary request failure no longer erases valid primary data
  or masquerades as a legitimate empty state.

### Fixed

- Preserved benchmark failure output after a run exits and added a direct path
  back to run setup.
- Made benchmark estimates report only providers participating in the selected
  run instead of every configured provider.
- Restored dashboard benchmark subprocess execution from any working directory
  and carry the approved estimate into matching preflight and runtime caps.
- Added durable per-call reservations and append-only ledger settlement for
  benchmark evaluation, judge, and provider-validation calls. Parallel work is
  submitted only after reservation, and unbounded paid runs are refused.
- Made benchmark reservations cover the actual adapter output maxima and bounded
  search allowances, with unknown pricing and context metadata failing closed.
  Native managed research agents, uncapped Gemini 3 grounding, and xAI search
  tools are excluded from paid benchmark execution; research evaluation uses
  bounded orchestration. Grok 4.3 chat evaluation remains available without tools.
- Made destructive demo-data mutations mutually exclusive, surfaced fixed
  server denial messages, and linked unconfigured environments to capacity
  setup guidance.

## [2.34.0] - 2026-07-10

### Changed

- Made the experimental web Research Studio readiness-aware. It now identifies
  its OpenAI-backed submission boundary, pauses when OpenAI configuration or
  cost estimation is unavailable, removes misleading static price claims, and
  preserves fixed server denial messages for actionable recovery.
- Reconciled dashboard queue and ledger language. Overview and the persistent
  status bar now use the full queued-plus-processing total, queued work no
  longer claims to be processing, job cards show submission age, and Cost
  Intelligence separates all-operation ledger spend from queue completion.
- Made stale-job cleanup state its 30-minute queued/processing scope before
  confirmation and report the number of records safely transitioned.
- Added session-scoped Research Studio draft recovery for prompts and scalar
  configuration. The dashboard validates restored state, excludes uploaded
  file contents, reports unavailable storage, preserves drafts until a
  different URL-prefilled prompt is explicitly accepted, and clears drafts
  explicitly or after successful submission.
- Tightened narrow-screen hierarchy with compact Overview KPIs, responsive
  research and status actions, and 44-pixel Results view controls.

### Fixed

- Restored semantic keyboard navigation for active jobs, recent activity,
  result cards, and result pagination, including named controls and current-page
  state for assistive technology. Collapsed navigation and command search also
  retain explicit accessible names.
- Changed Socket.IO startup to polling-first fallback before WebSocket upgrade,
  restored same-origin connections on custom CLI hosts and ports without
  broadening cross-origin access, and replaced the unlabeled footer dot with a
  named connection state.
- Removed the hardcoded Help version and now render the running package version
  from the existing health response without full-page internal navigation.
- Closed unit-test isolation gaps in CLI run and fallback coverage. Tests now
  mock the durable enqueue seam instead of writing synthetic queued jobs into
  the developer's machine-local research database.
- Exposed Research Studio mode, Configuration, file-removal, and Results view
  state to assistive technology, and clarified where context-file upload lives.
- Added blocking frontend unit coverage for draft validation, privacy,
  persistence failure, URL-prefill arbitration, and clearing behavior.
- Replaced deprecated package-license table metadata with its SPDX expression
  and explicit license file before the setuptools 2027 removal deadline.

## [2.33.1] - 2026-07-09

### Security

- Replaced exception-derived API and web research errors with fixed public
  messages and safe server-side failure classification. Cost-limit and
  provider-construction failures can no longer expose dependency, ledger, or
  configuration exception text to clients.
- Separated webhook payload parsing from HTTP response construction. Signed
  invalid payloads and job identifiers now return fixed JSON errors, while
  request-controlled payload objects can reach only the authenticated callback
  and are never reused as route responses.
- Tightened local report job identifiers to an exact alphanumeric, hyphen, and
  underscore allowlist instead of silently rewriting punctuation. Direct job
  paths now pass resolved-base containment before the first filesystem probe,
  including rejection of symlink escapes.

## [2.33.0] - 2026-07-09

### Added
- Added a runtime-local recall case library for `deepr eval recall`. Operators
  can now run `deepr eval recall NAME --cases cases.json --record-cases` to
  merge labeled recall cases into `data/benchmarks/recall_cases/<expert>.json`,
  or run `deepr eval recall NAME --query TEXT --relevant-belief-id ID
  --record-cases` to capture one reviewed case without a scratch JSON file.
  The accumulated set can be rerun with `deepr eval recall NAME`. The library
  is versioned as `deepr-recall-eval-case-library-v1`, costs `$0`, writes no
  beliefs, writes no graph state, and keeps labels as operator-supplied routing
  evidence only.
- Added review-required recall case candidates to consult trace mining.
  Stored-belief consult context now includes selected belief ids, and
  `deepr-consult-trace-candidates-v1` may include
  `deepr-recall-eval-case-candidate-v1` drafts for failed-check, low-context,
  or middle-context traces that had selected belief context. These candidates
  are not auto-recorded as labels and require operator relevance review before
  they become `deepr eval recall` cases.
- Added the same review-required recall case candidate contract to claim
  verification decisions blocked by duplicate, contradiction, or temporal-scope
  memory context. The published `deepr-claim-verification-v1` schema now records
  the additive draft field and summary count without auto-recording labels or
  treating recall context as a relevance verdict.
- Added a conservative scheduler-preference eligibility block to
  `deepr eval recall` reports. Vector recall is marked eligible only after the
  vector route was evaluated on enough labeled cases, won required retrieval
  metrics, and the requested belief-vector index has no missing or stale records;
  the block remains routing evidence only and does not change scheduling yet.
- Added an explicit source-pack recall route preference seam. Claim verification
  can now consume a vetted recall eval scheduler-preference block and try
  vector-only recall first while preserving lexical fallback when the preference
  is absent, ineligible, or produces no vector hits.
- Added `deepr expert sync --recall-preference-report PATH` for compiled-claim
  sync. The flag validates a local `deepr eval recall` report for the same
  expert and embedding model, then passes only its scheduler-preference block
  into claim verification; the default path remains lexical-first unless an
  operator supplies the report explicitly.
- Added validation coverage proving an accumulated `deepr eval recall` case
  library can generate an eligible report that `deepr expert sync
  --recall-preference-report` accepts without ingesting the full report body.
- Hardened `deepr expert sync --recall-preference-report` so eligible reports
  are rechecked for enough cases, required vector metric wins, evaluated vector
  routing, no ineligible reasons, and complete current vector coverage before
  sync consumes the scheduler-preference block.
- Added an operator-validation block to `deepr eval recall` reports. Accumulated
  recall-library runs now declare whether their scheduler-preference evidence is
  ready for explicit sync use, while also recording that default routing remains
  lexical-first and still requires an operator-supplied saved report.
- Added `deepr eval recall-libraries`, a read-only `$0` inventory of accumulated
  recall case libraries. It emits `deepr-recall-library-inventory-v1`, flags
  invalid libraries, and shows which experts have enough operator-labeled cases
  to run route-evidence evals before any explicit sync preference report is
  considered.
- Added `deepr eval recall-libraries --validation-plan`, a read-only command
  plan for ready accumulated recall libraries. It emits
  `deepr-recall-library-validation-plan-v1`, includes local-embedding eval argv
  when the operator supplies `--local-embedding-model`, and records that the
  plan does not execute retrieval, write state, or authorize default routing.

### Changed
- Raised the web extra's Mistune floor to 3.3.0 and refreshed the lock to
  3.3.3, clearing CVE-2026-49851 inherited through Flasgger.
- Refreshed the lock to pip 26.1.2, clearing CVE-2026-8643 from the complete
  development and optional-extra dependency audit.
- Deferred web and REST research-provider construction until a request crosses
  the cost gate. Importing either application without provider credentials is
  now safe, and a paid submit fails closed with HTTP 503 when its provider is
  not configured.
- Closed the web submit fail-open path when cost-control initialization,
  estimation, or ledger checks fail. Paid submission now returns HTTP 503
  before provider construction whenever the money gate is unavailable.
- Provider-backed REST, web, direct CLI, campaign-batch, MCP, and internal
  orchestrator research now reserves maximum estimated cost atomically across
  processes against cumulative daily and monthly limits before provider work.
  Completion settles provider-reported cost, missing usage settles the held
  estimate, pre-provider failures or queued cancellations refund the
  reservation, and accepted cancellations settle the estimate conservatively;
  every settlement writes the canonical append-only ledger idempotently.
- Provider POST retries now reuse a stable idempotency key when the provider
  supports server-side idempotency. Gemini and Azure Foundry creation calls do
  not apply an application retry because those adapters expose no supported
  idempotency contract. Ambiguous timeout or connection outcomes settle the
  maximum hold instead of refunding potentially accepted work, while terminal
  queue and ledger evidence repair orphaned holds.
- Extended durable maximum-cost admission to direct CLI research and campaign
  batch tasks. Dispatch and queued cancellation now use competing atomic queue
  transitions, preventing a stale queued snapshot from refunding an in-flight
  provider submission.
- Added durable admission to document review, research planning, and team
  architecture model calls. These synchronous planning operations reserve the
  full configured per-call ceiling, settle provider token usage, and refuse to
  replay ambiguous failures. Interactive docs and team commands now confirm
  before those planning calls. Context-augmented CLI research now estimates
  and reserves the exact expanded prompt sent to the provider.
- Disabled OpenAI SDK retries for synchronous document review, research
  planning, team architecture, and team synthesis calls because those request
  shapes do not carry a supported application idempotency key. Team synthesis
  now uses the same durable ceiling and usage settlement as the other planning
  calls.
- Repaired `deepr docs analyze` to use the implemented document-review contract
  and configured queue path, and repaired `deepr team analyze` to construct the
  batch executor dependencies and call its supported campaign API.
- Closed reservation lifecycle gaps for pre-submit document failures,
  exact enhanced-prompt estimation, missing deep-research tools, immediate CLI
  completions, and the final dream-team task.
- Moved direct CLI cost admission ahead of provider file uploads and vector-store
  creation, so a rejected ceiling cannot create billable or persistent provider
  resources. Team and campaign research now honor the configured queue path and
  selected model through admission, persistence, and provider dispatch.
- Added compensating cleanup for files and vector stores when direct CLI
  preparation cannot reach provider submission. Because preparation may itself
  incur provider cost, any rollback after a created provider resource settles
  the held ceiling conservatively even when deletion is confirmed.
- Persisted provider file identifiers for completion cleanup, wired the worker
  and immediate-result paths to delete successful-job uploads, and gave
  OpenAI-compatible vector stores a one-day last-active expiry as a final leak
  bound when cleanup cannot be confirmed.
- Extended upload cleanup to terminal provider failure, confirmed cancellation,
  and the enqueue-to-claim cancellation race. Unconfirmed provider cancellation
  now retains processing state and resources for later polling instead of
  deleting context beneath live work.
- Replaced dream-team research's destructive 10-minute timeout behavior with a
  cancellation-aware boundary. Confirmed provider cancellation settles the
  maximum hold conservatively; an unconfirmed cancellation leaves the job in
  durable processing state with its reservation active for later polling and
  reconciliation.
- Campaign execution now polls accepted provider jobs through the same result
  finalization path as the worker. Its bounded wait attempts cost-safe provider
  cancellation and reports an unconfirmed job as pending without releasing its
  durable hold. Pending phases now pause the campaign and suppress downstream
  synthesis instead of finalizing an incomplete report.
- Added durable admission and no-replay behavior to campaign context summaries,
  autonomous research reviews, context-index construction, and explicit
  semantic context queries. Automatic pre-confirmation context discovery is
  keyword-only, so cancelling a research submission cannot spend on an
  embedding request.
- Added expert claim validation to the same durable metered-call contract and
  disabled SDK retries for its non-idempotent model request. CLI and MCP
  validation now share one cross-process ceiling and one canonical ledger
  settlement instead of separate process-local accounting.
- Changed registry background evaluation from default-on to explicit opt-in
  through `DEEPR_AUTO_EVAL=true`, preventing router construction and dry-run
  previews from silently starting provider-backed benchmark work.
- Replaced the recall preference point-estimate artifact with published
  `deepr-recall-eval-report-v2`. Reports now include hit@k, MRR, precision@k,
  recall@k, MAP@k, NDCG@k, and deterministic 95 percent paired percentile
  bootstrap intervals over 9,999 resamples.
- Tightened explicit vector preference eligibility to require at least 30
  paired operator-labeled cases, complete current vector coverage, required
  metric wins, and confidence lower bounds above zero for every required
  metric. The 30-case threshold is an operating floor, not a claim that the
  library represents future traffic.
- Hardened `--recall-preference-report` by recomputing case metrics, route
  summaries, paired uncertainty, and the scheduler-preference block before
  expert state is loaded, then matching its model-specific belief/vector state
  digest against live local state. The recall path repeats the digest check at
  use time, requires runtime top-k, expert domain, and minimum score to match
  the evaluated retrieval contract, and falls back lexically after any drift.
  Legacy v1 point-estimate reports, stale indexes, non-operator labels, and
  nonzero-cost evidence now fail closed with guidance to rerun the local `$0`
  evaluation. Default routing remains lexical-first.

## [2.32.0] - 2026-07-08

### Changed
- Refreshed README screenshot assets with isolated demo data so the cost
  intelligence image no longer displays spend above its configured budget, and
  added a screenshot QA guard that refuses future over-limit cost captures unless
  explicitly overridden.
- Expanded the blocking strict mypy gate to include `src/deepr/security`,
  `src/deepr/queue`, `src/deepr/storage`, `src/deepr/tools`, and
  `src/deepr/routing`, `src/deepr/worker`, `src/deepr/webhooks`,
  `src/deepr/a2a`, and the importable `deepr.skills` package as the fourth through
  twelfth strict islands, with CI, `pyproject.toml`, and contributor guidance kept in
  sync. Local probes
  confirmed the package targets are clean under
  `mypy --strict --no-warn-unused-ignores --ignore-missing-imports src/deepr/security`
  and
  `mypy --strict --no-warn-unused-ignores --ignore-missing-imports src/deepr/queue`
  and
  `mypy --strict --no-warn-unused-ignores --ignore-missing-imports src/deepr/storage`
  and
  `mypy --strict --no-warn-unused-ignores --ignore-missing-imports src/deepr/tools`
  and
  `mypy --strict --no-warn-unused-ignores --ignore-missing-imports src/deepr/routing`
  and
  `mypy --strict --no-warn-unused-ignores --ignore-missing-imports src/deepr/worker`
  and
  `mypy --strict --no-warn-unused-ignores --ignore-missing-imports src/deepr/webhooks`
  and
  `mypy --strict --no-warn-unused-ignores --ignore-missing-imports src/deepr/a2a`
  and
  `mypy --strict --no-warn-unused-ignores --ignore-missing-imports src/deepr/skills`.
- Cleaned queue typing without changing runtime behavior: JSON fallback parsing
  now casts the parsed value to the caller-supplied fallback type, SQLite helper
  methods declare their `None` returns, SQL parameter lists are explicitly
  heterogeneous, and the queue factory has typed keyword arguments.
- Cleaned storage typing without changing runtime behavior: the SQLite findings
  store now annotates lifecycle helper returns, database-row tuples, candidate
  ID sets, and close semantics, and the storage factory has typed keyword
  arguments.
- Cleaned tools typing while preserving runtime behavior: tool result timestamps
  now use a typed default factory, execution kwargs are typed consistently,
  web-search provider inputs are validated before dispatch, and score parsing
  no longer relies on object truthiness.
- Cleaned routing typing while preserving runtime behavior: auto-mode decisions,
  benchmark rankings, cheapest fallback candidates, summary stats, and route
  fallback tuples now have explicit shapes, and `ModelRouter.__init__` declares
  its `None` return.
- Cleaned worker typing while preserving runtime behavior: the local job poller
  now declares queue, provider, storage, job, response, socket, and async helper
  types against the existing backend abstractions.
- Cleaned webhooks typing while preserving runtime behavior: the Flask callback
  boundary, webhook views, ngrok process lifecycle, and tunnel context manager
  now have explicit strict-mode shapes.
- Added the already strict-clean A2A protocol package to the blocking strict
  mypy gate so the Agent Card, task, validation, and consult-handoff boundary
  cannot regress silently.
- Added the already strict-clean importable skill portability package to the blocking
  strict mypy gate so SKILL.md generation and per-expert export contracts
  cannot regress silently. Bundled hyphenated skill tool resource scripts remain
  outside this scoped island until their duplicate-module/import shape is
  normalized.
- Updated the A2A Agent Card property tests to assert the current contract:
  registered expert skills are followed by the built-in
  `deepr_consult_experts` collaboration skill.
- Added a roadmap watch item for the official MCP `2026-07-28` release
  candidate so Deepr can evaluate stateless transport, discovery, Tasks
  extension, schema, and deprecation changes in a focused protocol cycle after
  the final spec lands.

## [2.31.0] - 2026-07-04

### Added
- Council consults now disclose each stored belief's grounding assurance to the
  synthesis model. The deterministic perspective packet annotates a belief that a
  checker corroborated (`cross-vendor verified` or the weaker `same-vendor
  verified`) inline, next to the confidence and contested signals it already
  carried, and the perspective `context` payload gains a `beliefs_verified` count
  for programmatic hosts. The council synthesis prompt now also defines those
  labels, so the model can actually read them and weigh corroboration as one
  signal (never a rule that a verified belief must win). This is where the
  grounding stamp finally reaches the step that writes the answer: previously
  `grounding_assurance` was recorded on a belief and surfaced in handoff/recall
  summaries but never travelled into the council's synthesis context. Per
  AGENTIC_BALANCE it is disclosure, not a gate:
  the model still owns how much to weight a verified belief, lexical-overlap
  selection order is unchanged, and an unverified belief is neither dropped nor
  penalized for lacking the stamp (its absence is the honest signal). The "which
  assurance levels count as verified" semantics now live once on `CheckAssurance`
  (`maker_checker`) as `VERIFIED_ASSURANCES`/`ASSURANCE_LEVELS`, shared by the
  council packet and the handoff summary instead of each re-listing the strings.

## [2.30.0] - 2026-07-03

### Added
- Added `deepr eval grounding-correctness`, a `$0` (local Ollama by default),
  read-only eval that makes the verification spine's promise falsifiable. It runs
  the grounding checker over a curated golden set of human-labeled
  `(claim, evidence, label)` entailment triples (supported / contradicted /
  unrelated) and reports whether a SUPPORTED verdict is actually correct: the
  headline `support_precision` (when it says SUPPORTED, how often the evidence
  truly entails - the "trust a verified belief" number), `false_support_rate`
  (stamped SUPPORTED for contradicted/unrelated evidence; the dangerous failure),
  `support_recall`, `abstention_rate`, per-label accuracy, and the confusion
  matrix. Emits `deepr-grounding-correctness-v1` (`--json`, `--save`), accepts
  `--cases` for domain-specific triples, and can run against a `--checker-plan`
  vendor. `--set baseline|hard|all` selects the built-in golden set: `hard` is an
  adversarial set (lexical traps that share words but flip a key fact, unit/number
  contradictions, shared-entity distractors like Mercury-the-planet vs the element,
  no-overlap entailment, and `partial` cases where the evidence supports only one
  conjunct of a claim so the whole is not entailed). AGENTIC_BALANCE: the model
  (checker) owns the entailment verdict; this scoring is deterministic against
  human-curated ground truth, and the report discloses that agreement on a
  bounded set is not proof of world-truth.
- Added `deepr route explain "<query>"`, a `$0`, read-only, no-model command that
  shows how a query would route before anything is dispatched: which experts a
  consult would fan out to (by the deterministic keyword-overlap selection
  router) and the non-probing next-run capacity outlook (`$0` local / prepaid
  plan vs metered). It emits `deepr-route-explanation-v1` (`--json`) with a
  `no_model_call` / `routing_only` contract. Per AGENTIC_BALANCE the keyword
  overlap is labeled a high-recall selection router, never a judgment of which
  expert is authoritative or whether an answer will be correct; zero-overlap
  fallbacks are still shown so a consult is never starved. The council's
  auto-selection and this command now share one router (`deepr.experts.expert_routing`),
  and the capacity-outlook rendering is shared with `deepr expert loop-status`.

## [2.29.0] - 2026-07-03

### Added
- Added `due_subscriptions` (count + due topic names) to the `deepr-loop-status-v1`
  rollup, so `deepr expert loop-status` and the `deepr_expert_loop_status` MCP
  tool now show how much pending sync work an expert has. It is a cheap,
  read-only, fail-open read of the subscription sidecar; the field is additive
  within `deepr-loop-status-v1`, and the CLI escapes operator-set topic names
  before rendering. (Open-gap and contested-belief counts remain a follow-up.)
- Added a forward-looking `next_run_outlook` to the `deepr-loop-status-v1`
  rollup (surfaced by `deepr expert loop-status` and the `deepr_expert_loop_status`
  MCP tool). It reports, per maintenance task class (sync, absorb, gap_fill,
  reflect), whether cheap `$0` local or prepaid-plan capacity is *admitted* or a
  run would fall to metered budget, so an operator can see before a scheduled
  loop fires whether it will cost money. It is a pure, non-probing read of the
  admission ledger (`build_capacity_outlook`): "admitted" is a durable
  eligibility fact, not a liveness guarantee, and the payload says so (a local
  model must still be loaded, plan auto-routing also needs an observed quota
  window). The field is additive within `deepr-loop-status-v1`; the CLI prints a
  compact per-task-class capacity line.
- Added `--gate-untrusted-judges` to `deepr expert consult-quality-trends`. When
  set, it builds the judge-calibration report for the same expert and excludes
  calibrated-model reviews from judges that are not measured-trusted from
  prompt-regression candidate selection only; human reviews always stay
  eligible and descriptive trend stats still cover every review. The trend
  report records a `regression_gate` block (applied, trusted reviewers,
  excluded count). Gate off (the default) preserves the prior behavior. This
  closes the calibration loop: an unproven model judge can no longer silently
  steer which consult prompts are selected for regression.
- Added `deepr eval judge-calibration`, a `$0` read-only eval that measures how
  well a calibrated-model consult-quality judge agrees with a human anchor. It
  pairs the latest human review and latest calibrated-model review of the same
  consult trace and reports per-dimension agreement (mean absolute error,
  signed directional bias, exact- and within-tolerance-agreement rates) plus
  decision agreement, emitting `deepr-judge-calibration-report-v1`. Every
  number is a deterministic statistic over already-recorded scores; agreement
  is not correctness, and the report flags insufficient data below five
  independently paired traces so a judge is not trusted as a product metric
  before it is measured. The report also breaks agreement down per model-judge
  reviewer and marks each `trusted` only when it clears both the paired-trace
  floor and a within-tolerance agreement rate against the human anchor, so a
  specific judge can be gated rather than the aggregate; `trusted_model_reviewers`
  exposes that set for the planned regression-selection gate.
- Added bounded second-checker grounding escalation
  (`deepr.experts.grounding_escalation`). A weak first grounding verdict (a
  positive refutation, a could-not-verify from a checker that actually ran, or
  a caller-flagged high-risk claim) escalates to a genuinely independent
  second checker - a third vendor different from both the maker and the first
  checker - while a clean SUPPORTED verdict is never escalated, so healthy
  claims pay for one check, not two. Two independent refutations leave the
  claim unverified (never assurance-stamped) and flag it with a two-vendor
  reason; a disagreement or unresolved second check is surfaced as a contested
  flag and also left unverified; two independent supports stamp the assurance.
  Grounding stays advisory - it never blocks storage - so "hold" means the
  claim is not promoted to trusted knowledge, not that it is quarantined.
  Deterministic code owns which claims
  escalate, the independent-vendor choice, the verdict combination, and
  whether a metered second checker is constructed at all; the model still owns
  entailment. `ReportAbsorber` consumes it through an optional injected
  escalator, defaulting to the previous record-the-first-signal behavior.
- Wired bounded second-checker grounding escalation into `deepr expert absorb`
  and `deepr expert sync` via `--second-checker-plan` (and optional
  `--second-checker-plan-model`). It requires `--check-grounding --checker-plan`
  and must name a distinct plan-quota vendor, so a weak first grounding verdict
  escalates to a genuinely independent third opinion across all three maker
  backends (local, plan, and metered). On `expert sync` (including scheduled
  single-expert runs) the escalator threads through the shared
  `build_sync_engine` so background maintenance can hold double-refuted claims,
  not just one-shot absorb. (`expert sync-all` runs no grounding check and is
  unaffected.) The second checker is built
  lazily behind the escalator's factory, so a clean run never constructs it and
  healthy claims still pay for one check, not two. Validation runs before any
  store or provider work, and an ill-formed combination exits non-zero without
  cost.
- Added `deepr expert validate-export PATH`, a `$0` form-only validator for
  exported derived views: handoff payloads (`.json`), OKF bundle directories,
  and `SKILL.md` exports. It checks required provenance, schema version,
  trust metadata (grounding assurance, canonical-state/derived-view class
  markers), required skill frontmatter, and that a skill export at least
  references MCP consultation (a form-only presence check, not proof the
  skill is a pointer). It emits `deepr-export-validation-v1`, judges no
  content truth, and exits non-zero on failure so export pipelines can gate
  on it.
- Context-bearing sync now writes content-addressed raw snapshots: each
  fetched source's full text is persisted once under
  `sync_artifacts/snapshots/<content_hash>.txt` and the source-pack entry
  gains a `snapshot_ref`, so excerpt-based evidence is re-verifiable by
  re-hashing the snapshot file against the recorded `content_hash`. A
  snapshot is written only when the carried text actually hashes to the
  recorded `content_hash`, so conditional 304 excerpt reuse can never
  corrupt the content-addressed store, and oversized pages are skipped
  rather than truncated. The transient full text never lands in the pack
  artifact itself, identical content dedupes to one snapshot file, and a
  snapshot write failure records a per-source error without failing the
  sync (pack and hash provenance still persist fail-closed).
- Compiled-sync claim verification now memoizes claim+source+window decisions
  per expert (`deepr-verification-memo-v1`, an append-only JSONL cache under
  the expert's sync artifacts). A decision is replayed verbatim only when the
  full rendered judgment packet (statement, policy, evidence excerpts, recall
  context), prompt version, provider, and model are byte-identical; anything
  else re-dispatches the model. Fully replayed verifications skip the model
  call at `$0`, partial hits dispatch only fresh candidates, replayed items
  never carry `edge_decisions`, and both the verifier output and the persisted
  claim-verification sidecar record which candidates were replayed vs freshly
  judged, including the recall context each replayed decision was originally
  judged against. Punted decisions (any core verdict `unverified`) are never
  memoized, so a flaky output cannot freeze into a permanent replay. Known
  tradeoff: on partial hits, cross-candidate `edge_decisions` between fresh
  and replayed claims are not judged because replayed claims are absent from
  the reduced prompt. Set `DEEPR_DISABLE_VERIFICATION_MEMO=1` to always
  verify fresh.
- Added `--local-embedding-model` to `deepr expert refresh-semantic-recall` so
  missing or stale belief claim vectors can be computed through a local Ollama
  embedding model at `$0`, with explicit source validation and no metered
  fallback.
- Added `--local-embedding-model` to `deepr expert semantic-recall` so the
  query embedding for indexed vector recall can be computed locally at `$0`;
  the payload records `embedding_generation: local_ollama_query` and recall
  remains `candidate_only` routing.
- Added `deepr.backends.local.make_local_embedder`, an OpenAI-compatible
  Ollama `/v1/embeddings` batcher on the existing local client seam, with
  order restoration and strict vector-count validation.
- Added `--recall-embedding-model` to `deepr expert sync` so `--compile-claims`
  verification can embed ready claim statements through a local Ollama model at
  `$0` and route verifier recall context through the indexed belief vectors;
  embedding failure degrades to lexical recall routing without blocking the
  already-gated verification call.
- Persisted `deepr-claim-verification-v1` sidecars now record the exact recall
  packets the verifier prompt was built from, so the per-candidate recall
  `method` field in the durable artifact shows whether vector or lexical
  routing was actually used instead of re-resolving recall at artifact-build
  time.
- Scheduled `deepr expert reflect --scheduled` now consumes admitted
  owned/prepaid capacity for the new `reflect` task class instead of always
  waiting: the evaluator runs on an admitted local Ollama model or a
  trusted-quota plan backend, follow-ups execute only when the `gap_fill`
  waterfall rung also resolves to owned/prepaid capacity, and the run emits
  `deepr-scheduled-reflection-run-v1` with the capacity source recorded on the
  loop run. Scheduled mode still never dispatches metered evaluation or
  research; without admitted capacity the existing wait payload is unchanged.
- Added `reflect` to the plan-quota admission task classes
  (`deepr capacity admit-plan <backend> --task-class reflect`).
- Added `deepr eval recall NAME --cases PATH`, a `$0` read-only eval that
  compares lexical and indexed-vector recall routing on operator-labeled
  cases and emits `deepr-recall-eval-report-v1` with hit rate, mean
  reciprocal rank, and per-metric route winners. Relevance labels are
  operator-supplied; the report is routing evidence, never a semantic
  verdict, and `--save` writes the artifact under the configured benchmarks
  directory.

### Fixed
- Fixed a latent evidence-window bug in claim extraction and verification: the
  source-window excerpt helper floored `char_end` at the text length, which
  discarded any real sub-span window end and always ran the excerpt to the end
  of the source text (capped only by the per-window character limit). It now
  floors `char_end` at 0 and lets the existing end-before-start guard supply
  the full-text default, so a cited sub-span window is honored. Masked today
  by the single full-span-window producer; a regression pins the sub-span,
  missing-end, and out-of-range cases.
- Removed accidentally tracked external Distillr runtime telemetry from
  `library/.distill/`, ignored that generated directory, and added a hygiene
  regression so provider-usage telemetry cannot re-enter tracked source.

## [2.28.0] - 2026-07-01

Model currency, screenshot refresh, no-surprise-cost hardening, and release
hygiene release.

### Added
- Added a repository threat model covering Deepr trust boundaries, attacker
  stories, existing mitigations, and severity calibration.
- Added an append-only spend-decision log for value-of-spend gate decisions.
- Added `deepr costs spend-decisions` to inspect value-gate allow/defer
  decisions from the append-only spend-decision log without making provider
  calls.
- Added overlap-lock reporting for scheduled health-check archival so locked
  archive runs emit a structured `waiting_for_overlap` payload and loop-run
  record.

### Changed
- Refreshed the model-selection guide around the current registry snapshot,
  official provider verification links, the active web benchmarkable count,
  and no-surprise-bills capacity policy.
- Marked shut-down Gemini preview model IDs as deprecated migration entries,
  moved the `gemini-flash-lite` alias to the GA Flash-Lite model, and excluded
  deprecated registry entries from benchmark-derived routing and new web
  benchmark target counts.
- Updated web/API model allow-lists and benchmark validation targets to current
  xAI and Gemini registry IDs instead of retired Grok 4.1 or shut-down Gemini
  preview IDs.
- Added a current model watchlist to the model-selection guide for provider
  preview or limited-availability models that Deepr should not auto-route until
  registry pricing, adapter behavior, and settlement are verified.
- Refreshed architecture, install, examples, expert, and in-app Help model
  guidance so user-facing docs no longer imply API keys are required or promote
  stale provider defaults.
- Fixed registry discovery and demo expert seeding helpers so the documented
  model-registry command and web demo screenshots work with the current
  `src/` layout and configured data roots. Demo-looking existing experts now
  refresh to non-empty document, finding, and gap counts instead of preserving
  stale zero-count screenshot data.
- Regenerated web screenshots from current demo data with non-empty expert
  profiles, including profile-level claims instead of an empty chat tab.
- Kept image-generation registry entries out of the benchmarkable model list so
  premium media APIs do not appear as ordinary chat capacity.
- Added automatic metered gap-fill value decisions so default
  `deepr expert route-gaps --execute` can defer low-value paid research before
  provider dispatch while explicit `--api`, local, plan, scheduled wait, and
  dry-run paths stay unchanged.
- Local and plan fresh-context sync now persists `ETag` / `Last-Modified`
  validators and sends conditional requests for known sources, reusing
  `304 Not Modified` cached hashes for the existing no-change proof before paid
  absorb work.
- `deepr expert health-check --archive-stale --scheduled --yes` now supports
  startup `--jitter` and skips before opening the belief store when another
  health-check archive already holds the overlap lock.
- `deepr expert reflect --execute-followups` now holds the per-expert
  `reflect` overlap guard before constructing gap-fill execution, so duplicate
  follow-up runs record `overlap_locked` and skip before starting research.
- Legacy `deepr expert fill-gaps` now requires explicit `--api`, and
  unattended `--yes` also requires `--confirm-metered-cost`. The web
  fill-gaps endpoint now requires `allow_metered_api` plus
  `confirm_metered_cost` before it can construct a provider client. Health
  checks and docs point users to `route-gaps --execute --scheduled` as the
  local/plan-first path.
- Health-check belief-store reads and stale-belief archival now use the
  canonical expert directory, avoiding display-name and slug-name drift.
- Automatic metered `deepr expert sync` now evaluates schedule-derived
  value-of-spend factors before research dispatch and skips resumably when the
  current budget tier hurdle is not met. Local, dry-run, prepaid plan, and
  explicit `--api` paths are unchanged.

## [2.27.0] - 2026-06-30

Expert quality, hallucination-risk, cost-safety, and model-support release.

### Added
- Added Claude Sonnet 5 API support. `claude-sonnet-5` is now registered for
  Anthropic pricing, prompt-cache pricing, routing priors, API/web allowlists,
  and balanced Anthropic chat/synthesis defaults. Deepr treats it as a native
  Messages API adaptive-thinking model and omits unsupported sampling
  parameters.
- Added `deepr expert consult-quality-trends NAME`, a `$0` read-only trend
  report over reviewed consult-quality artifacts. It emits
  `deepr-consult-quality-trend-v1`, summarizes score dimensions and review
  statuses, and selects consult prompt regression candidates deterministically
  from reviewer scores and review status without judging answer meaning or
  writing beliefs.
- Added `deepr expert judge-consult-quality NAME TRACE_ID` with
  `--local-judge-model MODEL`, an explicit `$0` local Ollama judge path for
  consult-quality review.
  It validates model-returned rubric scores and failure labels, records them as
  calibrated-model review artifacts, and avoids storing raw trace answers or
  raw judge responses.
- Added explicit plan-quota consult-quality judging via
  `deepr expert judge-consult-quality NAME TRACE_ID --plan BACKEND`. It reuses
  the same calibrated review path, consumes only operator-selected plan quota,
  records `$0` Deepr cost metadata, and keeps metered fallback disabled.
- Added explicit budgeted API consult-quality judging via
  `deepr expert judge-consult-quality NAME TRACE_ID --api-provider PROVIDER`.
  It requires a model, positive budget, and `--confirm-metered-cost`, reserves
  the preflight estimate before dispatch, settles usage through the append-only
  cost ledger, and stores no raw trace answer or raw judge response.
- Added `deepr eval hallucination-risks`, a `$0` no-write advisory report over
  consult traces and reviewed consult-quality artifacts. It emits
  `deepr-hallucination-risk-report-v1`, routes observed hallucination-pattern
  risk signals into review and regression selection, and records coverage gaps
  without blocking answers or writing beliefs.
- Extended `deepr eval hallucination-risks` to optional expert handoff and
  source-pack manifest artifacts. The added signals cover grounding-assurance
  gaps, handoff contestation, handoff truncation, source-pack hash/readiness
  gaps, and high-stakes artifact routing without exposing local paths.
- Added false-premise compliance and template-order sensitivity checks to
  consult-quality semantic review cases. These are reviewer or calibrated-judge
  labels, not deterministic truth verdicts, and now feed
  `deepr eval hallucination-risks` as advisory signals.
- Added read-only consult prompt-regression candidates to
  `deepr eval hallucination-risks`, selected only from advisory consult trace
  and consult-quality review labels.
- Added selected-order context-position metadata to consult traces and surfaced
  aggregate context-position metadata in `deepr eval hallucination-risks`
  without treating middle-context placement as a semantic verdict.
- Added review-only long-context middle-loss eval cases for consult traces with
  selected middle context. Human or calibrated-model consult-quality reviews
  can now label `long_context_middle_loss`, and
  `deepr eval hallucination-risks` maps those reviewed labels into advisory
  prompt-regression candidates without blocking answers or writing beliefs.
- Added `deepr expert refresh-semantic-recall NAME`, an explicit `$0` operator
  path that refreshes the local belief-vector index from precomputed embeddings
  only, reports declared upstream embedding estimates separately from Deepr
  spend, and keeps recall `candidate_only` with no graph writes.

### Fixed
- Fixed three GitHub CodeQL findings: portrait generation now refunds reserved
  cost and returns a generic error on provider failure, citation validation skips
  markdown paths that resolve outside the expert documents directory, and
  `deepr mcp agent-guide --json` redacts bearer tokens while refusing JSON-only
  key creation that would lose the one-time secret.
- Hardened portrait generation against surprise image spend: local image
  endpoints remain the only auto-selected portrait provider, while OpenAI,
  Gemini, and xAI image generation require explicit provider selection or
  the single premium auto opt-in `DEEPR_ALLOW_METERED_IMAGE_AUTO=1`; legacy
  provider-specific image auto env vars are ignored; existing portraits are
  skipped unless regeneration is forced; and metered web or unattended CLI
  requests must acknowledge the estimate before budget reservation and
  dispatch.
- Made generated portraits portable and overwrite-safe by defaulting library
  and CLI portrait writes to the configured runtime data root and archiving any
  existing portrait before forced replacement.
- Added an API-backed `deepr expert make` cost-posture preview before provider
  construction. It shows the metered provider, selected upload size, and
  provider-specific vector-store storage estimate where available, and requires
  `--confirm-metered-profile` for unattended `--yes` runs.
- Tightened the GitHub security readback fixes: MCP agent guides now write
  redacted files instead of persisted bearer-token guides, portrait cost blocks
  return a generic external error, and citation-validation document lookup uses
  the loaded expert profile name for follow-on document paths.

## [2.26.0] - 2026-06-30

Scheduled gap-fill overlap guard release.

### Added
- Added `--jitter` to `deepr expert route-gaps --execute`, applying the same
  deterministic startup delay used by scheduled sync runs before non-dry
  gap-fill execution.

### Fixed
- Wrapped non-dry `deepr expert route-gaps --execute` runs in the per-expert
  `route-gaps` overlap lock. A colliding run now exits successfully with a
  skipped outcome and records an `overlap_locked` loop run without constructing
  a gap-fill engine or client.

## [2.25.0] - 2026-06-30

Plan capacity and expert-chat backend release.

### Fixed
- Excluded generated frontend build, screenshot, and `node_modules` directories
  from Python namespace package discovery so local frontend artifacts cannot
  leak into source distributions or wheels.
- Isolated capacity admission data in the unit-test fixture stack so selector
  tests and scheduled-maintenance tests never read a developer workstation's
  real `data/capacity` ledger.
- Hardened expert-chat backend turn construction so requested tools are
  rejected before dispatch when a backend declares no tool support, and
  `tool_choice` is omitted on no-tool turns.
- Made Anthropic-style expert-chat cost settlement use conservative fallback
  pricing when registry lookup fails, so metered input, output, cache-write,
  and cache-read usage cannot silently record as zero.

### Added
- Added admitted plan-quota dispatch to scheduled gap-fill execution.
  `deepr capacity admit-plan <backend> --task-class gap_fill` now records
  operator intent for gap-fill maintenance, and
  `deepr expert route-gaps NAME --execute --scheduled` consumes a plan backend
  only when the shared waterfall returns an operator-admitted,
  trusted-quota-observed choice. Without that cheap-capacity signal, scheduled
  gap-fill still waits instead of falling through to metered research.
- Added plan-quota dispatch to `deepr expert sync-all`. Roster maintenance can
  now use an explicitly selected non-metered plan backend with `--plan <id>` or
  an auto-selected plan backend only when the existing waterfall returns an
  operator-admitted, trusted-quota-observed plan choice. Metered-at-margin CLI
  backends are rejected for roster plan dispatch; use `--api` for explicit
  metered roster runs.
- Added `deepr capacity validate-fleet`, a bounded plan-fleet health check that
  runs selected plan CLI transport probes, records quota observations, then
  validates the no-metered consult contract only for transports that succeeded.
  It emits `deepr-plan-fleet-validation-v1`, uses a wrapper timeout above the
  plan subprocess guard, and fails selected backends that are skipped, missing,
  exhausted, timed out, or return failed synthesis status.
- Added `synthesis_status` and `synthesis_error_type` to `deepr-consult-v1`
  artifacts and the MCP consult validator summary, with validation now failing
  structurally when consult synthesis reports `failed`.
- Added non-agentic Anthropic expert-chat streaming through the native
  Messages stream helper, yielding text deltas and final usage for cost
  settlement while tools remain disabled.
- Added a streaming method to the expert-chat backend contract and routed final
  OpenAI token streaming through `OpenAIExpertChatBackend`, including streamed
  usage settlement. Local and plan expert-chat backends continue to
  declare streaming unsupported until provider-specific policy and tests exist.
- Added explicit Anthropic API support for non-agentic MCP
  `deepr_query_expert backend=api` calls. `provider=anthropic` now selects a
  native Anthropic Messages `ExpertChatBackend`, disables tools, supports
  non-agentic text streaming, omits OpenAI-only sampling parameters, rejects
  `agentic=true`, and records Anthropic input, output, cache-write, and
  cache-read token buckets through the chat cost ledger.
- Wired MCP `deepr_query_expert backend=local|plan` to the owned-capacity
  `ExpertChatBackend` adapters for one read-only compiled-context turn. These
  modes now attach `readonly_chat_artifact`, keep `research_triggered=0`,
  disable live metered fallback, and keep scoped-key spend at `$0`.
- Added a council-level regression test proving expert consult fan-out runs
  concurrently while respecting the bounded council concurrency cap.
- Added local Ollama and plan-quota `ExpertChatBackend` adapters for read-only
  compiled-context turns. Both declare tools, streaming, and prompt cache
  unsupported, expose no Deepr dollar spend, and are groundwork for public
  local/plan interactive chat routing.
- Moved expert-chat quick lookup and standard-research fallback calls onto the
  `ExpertChatBackend` seam while preserving their existing GPT-5.5 request
  shape, budget checks, and operation-specific cost ledger records.
- Moved expert-chat follow-up suggestions and conversation compaction onto the
  `ExpertChatBackend` seam, preserving the existing OpenAI model, sampling, and
  token-limit behavior while reducing remaining direct chat client calls.
- Added the first `ExpertChatBackend` slice for expert chat. Primary
  non-streaming API answer-generation turns now use `OpenAIExpertChatBackend`
  through a normalized request/result seam while preserving existing OpenAI
  behavior and chat cost accounting.
- Added provider-pluggable API synthesis for `deepr expert consult` and MCP
  `deepr_consult_experts`. API consults can now select `openai` or `anthropic`
  plus an explicit model; the Anthropic path uses the native Messages API,
  omits unsupported sampling parameters, handles refusal stops fail-closed, and
  records Anthropic cache-write/read usage buckets in synthesis ledger metadata.
- Added `deepr mcp validate-consult-fleet`, a bounded concurrent no-metered
  consult validation command for selected plan backends. It reuses the existing
  consult validator, skips metered-at-margin adapters, preserves the
  no-fallback capacity contract, and emits
  `deepr-mcp-consult-fleet-validation-v1`.
- Added `deepr capacity probe-fleet`, a bounded concurrent validation command
  for plan-quota CLIs. It probes selected backends in one pass, records the same
  quota observations as `probe-plan`, skips metered-at-margin adapters by
  default, and emits a versioned `deepr-plan-fleet-probe-v1` JSON envelope for
  automation.
- Added `deepr capacity next --probe`, which runs a `$0` live local-model probe
  before reporting automatic local routing as ready. A visible but unloadable
  admitted model now downgrades the next-action view to blocked instead of
  presenting stale readiness.
- Added a loopback-only socket guard to the dev/unit pytest environment so the
  unit gate fails on accidental outbound network calls while preserving local
  fixtures.
- Added a root `deepr --no-color` flag that disables ANSI color output for
  existing Rich consoles and sets `NO_COLOR` for consoles created later.
- Added first-class `ExpertProfile.schema_version` round-tripping. Profile
  serialization now preserves schema version metadata, and store saves align
  in-memory and persisted profiles with `PROFILE_SCHEMA_VERSION`.
- Added `deepr-expert-mutation-audit-v1`, an append-only
  `mutation_audit.jsonl` record beside each expert belief store. Belief
  creates, updates, revisions, archives, restores, contested writes, and
  conflict-merge updates now record actor, operation, belief id, event hash,
  and before/after state hashes without duplicating full claim text.
- Added MCP `deepr_semantic_recall`, a confirmation-gated, read-only,
  cost-$0 host-agent surface over the same `candidate_only` belief recall
  contract. Host-facing payloads are sanitized, and indexed vector recall still
  requires caller-supplied `query_embedding` plus `embedding_model`; Deepr does
  not generate embeddings in the tool.
- Added `deepr expert semantic-recall NAME QUERY`, a read-only, cost-$0
  operator surface over belief recall. It emits `candidate_only` JSON with no
  graph writes and no embedding generation; indexed vector recall runs only
  when the caller supplies both an explicit query embedding and embedding model.
- Added a persisted local belief-vector index for semantic recall. BeliefStore
  can now store already-computed belief embeddings, ignore stale vectors when a
  claim changes, prune vectors when beliefs are archived, and route
  claim-verification candidates through indexed vector recall without provider
  calls or graph writes. The construction-side refresh helper can index missing
  or stale belief embeddings through an injected embedder only after the caller
  supplies an explicit budget estimate; embedding generation remains an
  explicit, budget-gated caller responsibility.
- Added temporal edge qualifier rendering to regenerated expert digests.
  `deepr expert digest` now surfaces stored valid time, observed time,
  temporal scope, provenance, and missing-endpoint labels as derived view
  content while keeping the belief store canonical.
- Added `deepr eval continuity` methodology v1.2 with
  `temporal_edge_digest_visibility`, a `$0` check that regenerated expert
  digests expose stored temporal edge qualifiers as derived view content.
- Added MCP `deepr_temporal_edges`, a read-only, cost-$0 query over persisted
  typed-edge temporal qualifiers with `valid_at`, `observed_since`,
  `observed_until`, `edge_type`, `belief_ref`, and bounded `limit` filters.
- Added `deepr-graph-commit-envelope-v8` with first-class temporal edge
  qualifiers. Claim verification can now carry verifier-supplied `valid_from`,
  `valid_until`, `observed_at`, and `temporal_scope` fields on candidate edge
  decisions; graph-commit apply persists those qualifiers on typed belief
  edges and idempotent replay repairs missing temporal context without
  duplicating the edge.
- Added read-side temporal edge visibility. `what_changed` snapshots and
  `explain_belief` edge entries now surface temporal edge qualifiers, and
  `deepr eval continuity` measures temporal edge qualifier visibility through
  the `$0` read surface.
- Added explicit sync-side graph-commit apply for compiled claims.
  `deepr expert sync --compile-claims` now bypasses the legacy absorber for
  that topic, applies only the verified graph-commit envelope through the
  existing idempotent apply service, records a `graph_commit_apply_results`
  sidecar, and updates cadence only after an applied or already-applied
  result. `--apply-compiled-claims` remains accepted as a compatibility alias
  for the default apply path.
- Hardened sync-side graph-commit apply with an injectable metacognition
  tracker and regression coverage for verified knowledge-gap promotions, so the
  compiled apply path covers both factual belief writes and gap-backlog writes.
- Broadened sync-side graph-commit apply coverage for verified
  exploration-agenda, hypothesis, concept, stance, and original-idea promotions
  through the same injected metacognition tracker path.
- Added sync-side replay coverage for already-applied tracker state. The opt-in
  compiled apply path now has regression proof that repeated perspective-state
  promotion reports `already_applied`, keeps sync status `synced`, writes an
  apply sidecar, and does not duplicate metacognition records.
- Added concrete budget-gated claim verification for `expert sync
  --compile-claims`. Local, explicit plan-quota, and metered API sync paths now
  inject a `SemanticClaimVerifier` alongside extraction, include read-only
  memory recall in the verifier prompt, and surface claim-verification plus
  graph-commit sidecar refs in sync loop-run context.
- Added optional sync-side claim-verification and graph-commit sidecar
  artifacts. `ExpertSyncEngine` can now run an injected verifier after semantic
  claim extraction, compile store-backed recall into the claim-verification
  artifact, and write a staged graph-commit envelope for replayable review.
- Added store-backed, read-only recall routing for claim verification.
  `build_claim_verification` can now derive `candidate_only` memory-quality
  recall packets from a `BeliefStore` for ready claim candidates while leaving
  deduplication, contradiction, and temporal-scope judgment with the verifier.

### Changed
- Moved expert-chat streaming setup and streaming tool-loop rounds onto the
  `ExpertChatBackend` seam. Final token streaming still uses the direct
  provider stream until the backend contract grows a streaming interface, but
  streamed usage is now requested and settled when the provider returns it.
- Made OpenCode plan-quota capacity explicit-only until Deepr can verify that
  the routed provider is OAuth/subscription or local. Auto-routable plan
  capacity is now limited to Codex and Claude.
- Clarified the README first-screen value proposition, `--budget` examples, and
  audience fit. The README now calls `--budget 3` a budget ceiling, explains
  that users bring accounts, quotas, API keys, or local models, and
  distinguishes buyers, builders, agent-host users, and casual one-off chat use.
- Migrated compiled sync to graph-commit apply by default.
  `deepr expert sync --compile-claims` now applies the verified graph-commit
  envelope instead of calling the legacy absorber. Use
  `--stage-compiled-claims` with `--compile-claims` for the previous no-write
  sidecar staging behavior. `--apply-compiled-claims` remains accepted as a
  compatibility alias for the default apply path.

### Fixed
- Hardened plan-quota cost accounting. Plan-quota chat calls now fail closed if
  the canonical cost ledger cannot be written, and `capacity probe-plan` /
  `capacity probe-fleet` write `$0` cost-ledger events for quota-consuming
  validation probes.
- Required an explicit paid-capacity acknowledgement before metered-at-margin
  plan adapters such as Copilot can be selected, while preserving the existing
  sync and absorb confirmation prompts as that acknowledgement.
- Made plan-quota CLI timeout and cancellation cleanup terminate the subprocess
  tree instead of only the parent process.
- Hardened MCP sandbox creation against path-segment job ids by sanitizing the
  sandbox id, resolving the sandbox root, and asserting containment before
  creating or cleaning files.
- Recorded the actual estimated xAI Grok 4.3 cost for expert-chat standard
  research and blocked the GPT fallback when the fallback estimate exceeds cost
  safety.
- Hardened scraper redirects against SSRF by validating every redirect target
  before following it and stopping fallback strategies after a security block.
- Moved the Google Imagen API key out of the query string and sanitized Google
  image-generation HTTP errors so provider secrets are not echoed in logs.
- Added budget reservation before web portrait generation and allowed explicit
  local portrait generation without a metered reservation.
- Tightened the security ratchet baseline from 88 findings to 87 after marking
  the legacy expert-query session key hash as non-security use.
- Made plan-quota fleet status show the effective sanitized child auth mode and
  the raw parent-shell auth mode separately, so an API key in the parent
  environment no longer makes a safe plan-auth child run look metered.
- Recorded quota observations from explicit `capacity probe-plan` calls, so the
  fleet view updates after successful probes and observed exhaustion.
- Included the live local-probe result in `deepr capacity --probe --json`.
- Hardened report absorption against provider JSON that contains raw control
  characters inside strings or lightweight wrapper text, while still requiring
  parseable JSON before any claim extraction proceeds.
- Persisted and audited lower-confidence conflict evidence retained during
  belief resolution while preserving the existing no-new-absorbed-change return
  contract.
- Hardened public-bind detection across A2A, MCP HTTP, Flask API, and the web
  dashboard. Empty or unset bind hosts are now treated as all-interface binds,
  not loopback, so unauthenticated public-bind guardrails cannot be bypassed by
  passing an empty host value.
- Kept sync graph-commit apply auditability fail-closed. If a compiled apply
  mutates state but the apply-result sidecar cannot be written, the sync outcome
  now fails and leaves cadence due so a later idempotent replay can write the
  missing audit artifact.
- Unified runtime artifact roots behind configured data directories. Benchmark
  readers and writers, local eval artifacts, red-team artifacts, MCP state
  stores, web traces, portraits, routing logs, job logs, audit logs, and report
  access now consistently honor `DEEPR_DATA_DIR` or the configured reports root
  instead of drifting across hardcoded repository-local paths.
- Hardened no-key and redacted-key provider initialization so configuration
  redaction does not accidentally become a literal API key.
- Tightened durable local writes and cleanup paths across ledgers, belief
  events, profile writes, MCP state, and job logs without introducing silent
  no-op branches.
- Sanitized worker poller error logging so exception tracebacks do not re-emit
  unredacted provider details after redaction.

- Tightened the security ratchet baseline from 95 findings to 88 after the
  maintenance sweep reduced the current count.

## [2.24.0] - 2026-06-28

Compiler recall context release.

<details>
<summary>Archived autonomous progress milestones before the latest five cycles</summary>

- Built the Level 5 and Level 6 expert maturity design, including explicit
  self-model, metacognitive monitor, and reflective-continuity gates.
- Added the MCP no-metered consult path and host-agent test guide.
- Added topic learning through local and explicit plan capacity.
- Added Grok, Codex, and Claude quota metadata refresh paths.
- Added plan-quota execution for sync, absorb, learn, route-gaps, and probes.
- Added hosted MCP HTTP, scoped keys, per-key budgets, rate limits, concurrency
  caps, audit review, registration manifests, and deployment recipes.
- Added loop-run records, loop-status rollups, OKF export/import, handoff
  schemas, scheduled maintenance schemas, prompt-boundary red-team metrics, and
  supported-surface documentation.

</details>

### Added
- Added compiler-side recall context for claim verification decisions.
  `build_claim_verification` can now attach caller-supplied belief, concept, or
  original-idea recall hits under a `candidate_only` `recall_context` packet so
  the verifier can inspect memory-quality candidates without changing readiness
  or writing the graph.
- Added read-only original-idea recall candidates over metacognitive state.
  `recall_original_idea_candidates` and `MetaCognitionTracker` now route active
  original ideas through the existing `candidate_only` recall contract with
  perspective-state authority, non-factual promotion policy metadata, and no
  writes or semantic verdicts.
- Added `deepr-expert-perspective-state-v1`, a read-only metacognitive
  perspective-state packet that exposes active original ideas with authority,
  promotion policy, uncertainty, expected observations, and disconfirming
  signals. Expert memory cards, handoff payloads, and consult contexts now use
  that packet so original ideas can guide agent planning without being
  presented as verified external facts.
- Added `deepr-graph-commit-envelope-v7` with verifier-gated
  `promote_original_idea` operations. Verified original-idea candidates now
  carry title, statement, origin, rationale, uncertainty, assumptions,
  implications, expected observations, disconfirming signals, priority,
  confidence, provenance, and an idempotency key through the explicit commit
  boundary without being treated as factual beliefs.
- Extended `deepr expert apply-graph-commit` to apply v7 original-idea
  promotions into the metacognition original-idea backlog while preserving v1
  through v6 envelope compatibility, dry-run previews, noninteractive `--yes`
  gating, locks, and `$0` no-model apply semantics.
- Added `deepr-graph-commit-envelope-v6` with verifier-gated
  `promote_stance` operations. Verified stance candidates now carry title,
  position, origin, rationale, uncertainty, tradeoffs, decision criteria,
  expected observations, disconfirming signals, priority, confidence,
  provenance, and an idempotency key through the explicit commit boundary
  without being treated as factual beliefs.
- Extended `deepr expert apply-graph-commit` to apply v6 stance promotions
  into the metacognition stance backlog while preserving v1 through v5
  envelope compatibility, dry-run previews, noninteractive `--yes` gating,
  locks, and `$0` no-model apply semantics.
- Added `deepr-graph-commit-envelope-v5` with verifier-gated
  `promote_concept` operations. Verified concept candidates now carry name,
  description, origin, rationale, uncertainty, key properties, related terms,
  expected observations, disconfirming signals, priority, confidence,
  provenance, and an idempotency key through the explicit commit boundary
  without being treated as factual beliefs.
- Extended `deepr expert apply-graph-commit` to apply v5 concept promotions
  into the metacognition concept backlog while preserving v1 through v4
  envelope compatibility, dry-run previews, noninteractive `--yes` gating,
  locks, and `$0` no-model apply semantics.
- Added `deepr-graph-commit-envelope-v4` with verifier-gated
  `promote_hypothesis` operations. Verified hypothesis candidates now carry
  title, statement, origin, rationale, uncertainty, assumptions, expected
  observations, disconfirming signals, priority, confidence, provenance, and an
  idempotency key through the explicit commit boundary without being treated as
  factual beliefs.
- Extended `deepr expert apply-graph-commit` to apply v4 hypothesis promotions
  into the metacognition hypothesis backlog while preserving v1, v2, and v3
  envelope compatibility, dry-run previews, noninteractive `--yes` gating,
  locks, and `$0` no-model apply semantics.
- Added `deepr-graph-commit-envelope-v3` with verifier-gated
  `promote_exploration_agenda` operations. Verified agenda candidates now carry
  title, questions, origin, rationale, uncertainty, expected observations,
  disconfirming signals, success criteria, priority, expected value, cost
  estimate, provenance, and an idempotency key through the explicit commit
  boundary without being treated as factual beliefs.
- Extended `deepr expert apply-graph-commit` to apply v3 exploration-agenda
  promotions into the metacognition agenda backlog while preserving v1
  add-belief and v2 gap-promotion envelope compatibility, dry-run previews,
  noninteractive `--yes` gating, locks, and `$0` no-model apply semantics.
- Added `deepr-graph-commit-envelope-v2` with verifier-gated `promote_gap`
  operations. Verified knowledge-gap candidates can now carry topic,
  questions, priority, expected value, cost estimate, provenance, and an
  idempotency key through the same explicit commit boundary as belief writes.
- Extended `deepr expert apply-graph-commit` to apply v2 gap promotions into
  the existing metacognition gap backlog while preserving v1 add-belief envelope
  compatibility, dry-run previews, noninteractive `--yes` gating, locks, and
  `$0` no-model apply semantics.
- Added `deepr a2a validate-host`, a no-metered A2A host-validation harness.
  It validates current Agent Card discovery at `/.well-known/agent-card.json`,
  consult skill advertisement, no-metered consult task completion, artifact
  linkage, cost and capacity posture, dissent preservation, host action
  boundaries, and secret redaction. The legacy `/.well-known/agent.json` path
  remains supported as a compatibility alias.
- Added A2A `deepr_consult_experts` support. The Agent Card now advertises the
  consult skill, and completed consult tasks return a task-level artifact with
  the full `deepr-consult-v1` payload, collaboration metadata, capacity posture,
  cost, trace id, agreements, and disagreements. A2A consult defaults to local
  no-metered synthesis; API synthesis requires explicit `allow_metered_api=true`
  and a positive budget.
- Added `deepr expert apply-graph-commit`, the explicit write boundary for
  verified graph commit envelopes. It supports dry-run JSON previews,
  noninteractive `--yes` gating, per-expert locking, idempotent replay, typed
  edge writes, contradiction mirror updates, and the published
  `deepr-graph-commit-apply-v1` result schema without model calls or spend.
- Added verifier-supplied candidate edge decisions to the claim-verification
  and graph-commit envelope contracts. Valid ready-candidate relationships now
  become idempotent typed edge operations, while malformed edge decisions are
  reported without blocking the underlying factual belief decision.
- Added `deepr-graph-commit-envelope-v1`, the deterministic no-write boundary
  after claim verification. It turns verified factual decisions into
  idempotent add-belief operations, blocks hypotheses and other perspective
  states until dedicated stores exist, and requires the explicit graph commit
  apply command before graph mutation.
- Added `deepr mcp validate-consult`, a no-metered external-agent consult
  validation harness. It can run as a `$0` offline fixture, an in-process live
  local or explicit plan-capacity check, or an HTTP MCP endpoint check. Reports
  use `deepr-mcp-consult-validation-v1` and validate consult schema, trace
  linkage, capacity no-fallback posture, cost ceiling, dissent preservation,
  host action boundaries, and secret redaction without judging answer meaning.
- Published `deepr-consult-v1` and added MCP `outputSchema` plus
  `structuredContent` for JSON-object tool results while preserving text JSON
  compatibility for older MCP clients.
- Added `deepr expert review-consult-quality` and the published
  `deepr-consult-quality-review-v1` schema. Operators can now score a sanitized
  consult quality case with human or calibrated-model judgment, persist the
  reviewed score artifact, and promote accepted cases into gap or eval artifacts
  without committing beliefs or using lexical verdicts.
- Added `deepr-consult-quality-eval-case-v1`, a published semantic review-case
  packet generated from failed or low-context consult traces. `deepr eval
  consult` now checks collaboration metadata, no-metered capacity posture,
  dissent preservation, trace candidate shape, and semantic quality review-case
  boundaries at `$0` without turning lexical checks into meaning verdicts.
- Added `deepr expert memory-card`, a `$0` generated `EXPERT.md` surface backed
  by the published `deepr-expert-memory-card-v1` schema. The card is derived
  from profile, manifest, belief events, and self-model state, then renders a
  compact wiki-style orientation packet with identity policy, current stance,
  explicitly tagged theories and insights, self-research agenda, what would
  change the expert's mind, agency scope, calibration, goals, beliefs, gaps,
  contradictions, collaboration guidance, and update policy. It previews by
  default and writes only when `--write` is set.
- Added `deepr-claim-verification-v1`, the verifier-decision compiler envelope
  after semantic claim extraction. It records support, contradiction,
  deduplication, temporal-scope, and type-specific policy decisions while
  keeping graph writes disabled until a graph commit envelope is explicitly
  applied. Factual claims require support; hypotheses, stances, concepts,
  proposals, and original ideas require origin, rationale, uncertainty, and
  disconfirming signals instead of an online-source veto.
- Added the `deepr-expert-collaboration-v1` council contract to CLI and MCP
  consult artifacts. Host agents now receive a machine-readable collaboration
  packet with the expert roster, per-expert role, shared consult trace id,
  budget and capacity contract, evidence-packet summary, dissent handling, and
  result artifact refs without an extra model call or downstream action
  authority.
- Added local candidate recall for belief and concept memory. The new recall
  contract accepts supplied vectors for local cosine routing, falls back to an
  explicitly labeled lexical router when allowed, returns only `candidate_only`
  metadata, and exposes `BeliefStore.recall_contradiction_candidates` so
  paraphrased same-domain conflicts can reach later verifier checks without
  graph writes, model calls, or confidence changes.
- Added explicit `deepr expert sync --compile-claims` semantic compiler
  invocation. Sync can now run a budget-gated local, plan-quota, or metered
  OpenAI-shaped chat client over ready source-note windows, quarantine
  untrusted source excerpts in the prompt, persist
  `deepr-semantic-claim-extraction-v1` sidecar artifacts, and keep graph writes
  disabled until verification and a commit envelope exist.
- Clarified the expert-state boundary: factual claims need support checks, while
  original ideas, hypotheses, and stances are first-class state with origin,
  rationale, uncertainty, review status, and disconfirming signals instead of an
  online-source veto.
- Added `deepr-semantic-claim-extraction-v1`, the first model-judgment
  compiler envelope after source notes. It records prompt/schema version
  metadata, provider/model/capacity refs, raw response hashes, source-note and
  source-window refs, normalized candidate IDs, model-reported confidence and
  claim metadata, and verifier-pending gates while explicitly keeping graph
  writes disabled until verification, a commit envelope, and explicit apply.
- Added `deepr-source-note-v1`, the second deterministic compiler stage after
  source-pack manifests. Sync now writes source-note cards with stable IDs,
  note hashes, provenance refs, source-window pointers, and fail-closed
  readiness flags beside each source pack, then attaches those artifact refs to
  sync loop-run context. The stage is `$0`, read-only, and performs no semantic
  judgment or model calls.
- Added `docs/design/expert-chat-capacity-backends.md`, clarifying the path to
  local, plan-quota, OpenAI, and Anthropic expert chat backends without silent
  fallback or provider-shaped cost leaks. The MCP guide now correctly limits
  local and plan backend claims to `deepr_consult_experts` until
  `deepr_query_expert` has a backend-neutral chat runner.
- Added `deepr expert accept-self-model`, a `$0` outcome-evidence acceptance
  gate for recorded self-model update review artifacts. It publishes
  `deepr-expert-self-model-update-acceptance-v1`, requires explicit reviewer
  and outcome evidence refs, writes only a separate append-only acceptance
  record, and attaches accepted records to later sync loop-run context as
  read-only guidance without mutating the derived self-model or granting
  authority.
- Added `deepr-source-pack-manifest-v1`, the first research-processing compiler
  stage. Context-bearing sync runs now write a companion deterministic manifest
  beside each source pack with provenance, source counts, excerpt hashes,
  content-hash validity, and readiness metadata. It costs `$0`, makes no model
  calls, and never emits semantic verdicts.
- Added `deepr expert propose-self-model`, a `$0` verifier-gated self-model
  update review-record surface backed by the published
  `deepr-expert-self-model-update-v1` schema. It previews by default and
  requires `--apply` before writing an append-only local artifact; the gate
  validates proposal type, target path, evidence refs, human review, zero cost,
  no derived self-model mutation, and no authority expansion.
- Added `deepr mcp agent-guide`, a scoped-key and copy-ready handoff generator
  for letting another agent test Deepr experts over HTTP MCP with a zero-dollar
  budget ceiling, rate limit, endpoint, server command, and no-metered consult
  instructions.
- Hardened scoped HTTP MCP keys so expert-scoped consult calls are constrained
  to the key's expert allowlist before dispatch, and `agent-guide --output`
  refuses git-trackable bearer-token files by default.
- Added a blocking Gitleaks history scan in CI, removed scanner-triggering fake
  key literals from current test fixtures, and documented the historical
  redaction-test false positives in `.gitleaksignore`.
- Added repo-root `.gitleaks.toml` so CI keeps the default Gitleaks rules while
  allowing only exact historical fake redaction-test fixtures. This makes the
  full-history secret scan pass without skipping files, commits, or
  `generic-api-key`.
- Added `deepr expert promote-monitor`, a `$0` reviewed promotion surface backed
  by the published `deepr-metacognitive-promotion-v1` schema. It previews by
  default and requires `--apply` before a `gap_or_eval_candidate` monitor
  proposal writes a metacognition gap, a local eval-case artifact under
  `data/benchmarks`, or both.
- Added `deepr expert monitor`, a `$0` read-only metacognitive monitor surface
  backed by the published `deepr-metacognitive-monitor-v1` schema. It turns
  self-model blockers or calibration risks, failed loop runs, capacity waits,
  and sanitized consult trace candidates into `review_required` proposals
  without applying goal, strategy, gap, eval, prompt, tool, or skill changes.
- Added `deepr expert self-model`, a `$0` read-only expert self-model surface
  backed by the published `deepr-expert-self-model-v1` schema. The payload is
  derived from the profile and manifest and includes capabilities, limits,
  current goals, calibration, learning strategy, continuity, blockers, risks,
  and a bounded current-focus packet without mutating expert state.
- Added persisted consult traces. CLI and MCP consults now append local
  `deepr-consult-trace-v1` records with the question, requested experts,
  selected context metadata, capacity posture, output artifact, checks run, and
  first-class synthesis failure events. The schema is published under
  `docs/schemas/` and registered for downstream compatibility checks.
- Added sanitized consult trace review. `deepr expert consult-traces` mines local
  failed or low-context consult traces into `deepr-consult-trace-candidates-v1`
  gap/eval candidates without exposing local trace file paths or raw trace
  payloads.
- Added `deepr_capabilities`, a free MCP discovery tool returning the versioned
  `deepr-capabilities-v1` map: expert roster, key tools with live registry-sourced
  cost tiers and outcome-oriented when-to-use, the `$0` owned/prepaid synthesis
  paths, the cost-tier legend, and the structured-error contract. Cost tiers are
  read from the live registry so the map cannot drift from the tools served.
- Raised consult auto-fan-out breadth from 5 to 10 (`MAX_CONSULT_EXPERTS`,
  `ExpertCouncil.MAX_EXPERTS`) with a relevance floor so a wide fan-out drops
  zero-overlap experts instead of padding the council, and never returns empty
  when experts exist. `deepr_consult_experts.max_experts` accepts up to 10.
- Made all four plan-quota CLIs run headless: Codex and Claude over stdin, Grok
  over `--prompt-file` (long research prompts exceeded the Windows command-line
  limit as an argument), and Antigravity by recovering its answer from its
  transcript (`antigravity_transcript.recover_answer`) since `agy -p` drops stdout
  under a non-TTY pipe. A shared `client._build_invocation` resolves file/stdin/argv
  delivery for the chat seam and the probe.
- Documented agent quality-of-life in `mcp/README.md`: a "For the consuming agent"
  guide grounded in current MCP best practices, plus a LAN-access recipe validated
  end to end (LAN-IP endpoint with a token passes; without it every real call is
  Unauthorized). Added `QUALITY-RUBRIC.md`, the 6-category merge bar.
- Added `deepr capacity refresh-quota grok`, a metadata-only `$0` probe that
  reads the current user's Grok CLI auth file, calls the Grok billing metadata
  endpoint, parses the returned gRPC-web quota frame, and records a normalized
  monthly quota window without running a model call or storing credential
  material.
- Added `deepr expert learn-web --plan <id>`, an explicit plan-quota expert
  bootstrap path. It uses free DuckDuckGo retrieval, then runs both cited-report
  synthesis and verified belief extraction through one plan-quota CLI client
  with `$0` cost-ledger entries.
- Added `deepr eval consult`, a `$0` consult harness regression suite covering
  explicit expert slug resolution, stored-belief context packet shape,
  synthesis agreement/disagreement parsing, `deepr-consult-v1` context
  preservation, `deepr-consult-trace-v1` trace contracts, and
  `deepr-consult-trace-candidates-v1` candidate contracts. It can emit JSON and
  save artifacts under `data/benchmarks`.
- Added owned-capacity consult synthesis flags:
  `deepr expert consult --local` uses local Ollama synthesis at `$0`, and
  `deepr expert consult --plan <id>` uses an explicit plan-quota CLI for
  synthesis. Both modes disable live metered expert fallback when an expert has
  no stored belief context, so owned/prepaid consults cannot silently become API
  calls.
- Added `docs/MCP_AGENT_TEST_GUIDE.md`, a host-agent test guide for connecting
  to Deepr over MCP, listing experts, reading handoff and loop state, and
  running no-metered expert consults through local or explicit plan capacity.
- Added `docs/design/level-5-6-expert-maturity.md`, defining Deepr's concrete
  gates for Level 5 bounded learning experts, explicit expert self-models,
  metacognitive monitoring, reflective continuity, and the Level 6 expert-fleet
  improvement control plane.
- Added an explicit product framing for Deepr as a deep research and
  understanding loop: evidence compiles into beliefs, gaps, contradictions,
  confidence, provenance, temporal context, and a next learning plan.

### Changed
- Refreshed release-facing docs for v2.24.0, including current test-count
  floors, roadmap status wording, and no-attribution plain-ASCII documentation
  hygiene.
- Moved the legacy root-level MCP checklist into
  `docs/MCP_A2A_INTEROP_CHECKLIST.md`, refreshed it against current official
  MCP, A2A, and agentic AI security guidance, and linked it from the docs index.
- Clarified MCP expert-chat guidance for external agents: no-metered
  single-expert advice now uses `deepr_consult_experts` with one explicit expert
  and `synthesis_backend=local|plan`, while `deepr_query_expert` is labeled as
  the legacy metered-capable chat path until the backend-neutral runner exists.
- Refreshed the expert-chat backend design with 2026 multi-agent findings:
  bounded orchestrator-worker collaboration, specialists-as-tools, visible MCP
  cost and no-fallback contracts, A2A task artifacts, and preserved dissent as
  the default council behavior.
- Refreshed user-facing docs for the compiled expert memory loop: README usage,
  the expert guide, supported-surface contract, schema registry docs, and
  ROADMAP order now distinguish shipped compiler, memory-card, collaboration,
  and recall surfaces from the future graph commit envelope.
- `ExpertProfile.get_manifest()` now reads synthesis worldview and decision-log
  files through the canonical expert directory, so generated self-model and
  memory-card surfaces do not miss state for display names that slug differently
  on disk.
- Reworked the README as a concise front door, moved capacity operations into
  `docs/CAPACITY.md`, added a provider-costing deep dive for cached-token
  buckets, server-side tool costs, exact provider settlement, tier modifiers,
  and cache-control preconditions, and refreshed tracked text files to remove
  literal em/en dash characters.
- API provider cost accounting now records cached OpenAI/Azure/xAI input,
  Anthropic cache creation and cache read buckets, Gemini large-context input
  and output tiers, and current Grok 4.20 token rates from provider usage
  details before ledger settlement.
- Sync learning loop records now carry bounded read-only self-model metadata in
  `run_context.self_model`, and sync capacity wait/block payloads expose the
  same compact block when an expert profile is available. This uses the shared
  self-model context builder, keeps `next_action` action-only, and does not
  mutate expert goals, prompts, or state.
- `deepr expert consult` perspective context now includes bounded read-only
  self-model metadata when the expert profile exists. The embedded block carries
  current goals, calibration, blocker/risk counts, and the current-focus packet
  for traces and host handoffs without changing synthesis prompts or mutating
  expert state.
- Tightened the flake8-bandit ratchet baseline from 97 findings to 96 after
  replacing a silent council progress-callback no-op with debug logging.
- `deepr expert consult` now prefers stored belief context for expert
  perspectives before falling back to a live expert chat session. Explicit
  expert names are resolved through profile display names and slugs, and
  auto-selection uses normalized profile terms so "agentic" queries route to
  agent experts more reliably without using lexical checks as truth verdicts.
- `deepr-consult-v1` perspective artifacts now include optional context
  metadata when available: context source, stored-belief selection reason,
  included and available belief counts, and matched query terms. This makes
  consult runs easier to replay and turn into eval cases without changing the
  human-rendered CLI output.
- Expert council synthesis now accepts an injected local or plan-quota
  chat-completions client. Local and plan-quota synthesis report `$0` cost,
  while the default metered synthesis path still records actual cost through
  the canonical ledger.
- MCP `deepr_consult_experts` now exposes `synthesis_backend=api|local|plan`,
  `local_model`, `plan`, and `plan_model`, and returns a `capacity` block so host
  agents can verify whether live metered fallback was disabled.
- Owned-capacity consult modes skip paid-budget reservation when live metered
  fallback is disabled, so `$0` local or explicit plan consults remain usable
  even after the metered API budget is exhausted.
- Web-grounded expert bootstrap now defaults to DuckDuckGo instead of the
  `auto` search backend, so hidden Brave or Tavily keys in a developer shell are
  not consumed by surprise.
- Topic-based `deepr expert learn "Expert" "topic"` now routes through the
  verified live-web absorption pipeline by default. Use `--plan <id>` for an
  explicit plan-quota backend or `--model` for a local Ollama model; `learn-web`
  remains as an explicit compatibility verb.
- Local and plan-backed absorbers now inject `estimated_cost=0.0`, so expert
  profile spend accounting stays aligned with the canonical `$0` ledger events
  for owned or prepaid capacity.
- The roadmap now frames expert improvement as a research-processing compiler:
  source packs become atomic beliefs, typed temporal graph edges,
  contradiction and gap agendas, and regenerated wiki/digest views instead of
  passive document accumulation.
- Report-absorbed belief creation events and auto-related graph edges now carry
  report provenance, making `expert why`, digest, and handoff views more
  replayable from the original source pack.
- README security and project-footer copy now uses GitHub-native contact
  surfaces, and package/public docs keep authorship as Nick Seal with GitHub
  identity `blisspixel`.
- Distillr's first-party MCP profile now classifies all 27 live tools from the
  installed `distill-mcp` server. Free existing-corpus reads remain
  auto-approved, while corpus synthesis, derived-export writes, ingestion,
  refresh, and watch-list mutation stay approval-gated.
- Roadmap and agentic-balance docs now treat Level 5/6 expert maturity as
  self-improvement under verification gates: trace first, update a bounded
  self-model and learning plan, evaluate, then promote only measured
  improvements.

### Fixed
- Blocked legacy expert chat before its first direct model path when the session
  budget cannot cover the selected-model estimate, including the streaming chat
  path. This keeps zero-budget remote single-expert calls from reaching a
  metered chat completion before denial.
- Fixed GitHub secret-scan drift where historical redaction-test fingerprints
  could pass locally but fail in CI. The scan now relies on an explicit
  default-extending config and the current `main` security job is green.
- Allowed `deepr expert consult --local --budget 0` and
  `deepr expert consult --plan <id> --budget 0` to run through the documented
  no-metered synthesis path while keeping API-backed consults positive-budget
  only.
- Changed `deepr mcp test` to use only read-only `$0` MCP calls. It no longer
  probes `deepr_query_expert`, which can reach expert chat and spend despite a
  caller intending a no-cost diagnostic.
- Fixed HTTP scoped-key authorization so MCP protocol handshakes
  (`initialize`, `tools/list`) are not treated as sensitive tool calls requiring
  `_approved=true`; scoped keys still enforce approval and budget gates on
  actual `tools/call` requests.
- Hardened self-model update evidence refs so accepted prefixes must also carry
  a non-empty value, and malformed local review records fail closed before an
  acceptance artifact can be emitted.
- Changed monitor-generated gap/eval promotion recommendations to preview-first
  commands so copied recommendations do not apply local state changes without
  an explicit operator decision.
- Research submissions now reserve estimated cost before provider dispatch,
  refund the reservation on submit failure, and settle the append-only cost
  ledger from provider-reported completion usage instead of treating the
  preflight estimate as final spend.
- Fixed Windows malformed UNC-like path normalization so drive-less forms such
  as `\\0` normalize to the current drive root instead of returning a
  non-absolute `WindowsPath('//0')`.
- The free DuckDuckGo retrieval path now retries with exponential backoff (3
  attempts) instead of a single attempt. DuckDuckGo rate-limits aggressively, so
  one transient failure was degrading to "no sources -> no report" and starving
  `$0` expert maintenance; a bounded retry recovers most transient rate limits
  before falling back.
- Belief extraction now de-references source pointers: a claim states the bare
  domain fact ("Llama 3.1:8B is a tier-1 model for 8-12GB VRAM") instead of
  copying the report's citation numbering ("Source [5] lists ..."), and never
  emits meta-commentary about the author/assistant's own knowledge or limits.
  Provenance still lives in `evidence`/`evidence_refs`.
- Fixed Claude plan synthesis on Windows: a multi-line synthesis prompt passed as
  a `claude.cmd` argument was mangled by cmd.exe, so Claude saw an empty task and
  answered conversationally at `$0`. The prompt now goes over stdin.
- Fixed a false-exhaustion bug: the plan-quota client scanned the whole CLI
  output for keywords like "rate limit"/"quota"/"credits", so a good report about
  provider rate limits was misread as a depleted plan and a bogus EXHAUSTED event
  was written. Exhaustion is now scoped to the error channel (stderr on success,
  everything on failure); the answer body is never scanned.
- Council synthesis now records its model cost in the canonical append-only cost
  ledger instead of returning a cost only in the consult payload.
- Council synthesis parsing now keeps `DISAGREEMENTS` separate from
  `AGREEMENTS`; the previous substring order could classify disagreement
  bullets as agreements.
- Council synthesis parsing now normalizes Markdown-bold bullet labels so local
  model outputs like `- **Topic**: detail` do not leave stray emphasis markers
  in agreement or disagreement artifacts.
- Plan-quota CLI execution now normalizes NUL bytes in argv text and drops
  invalid subprocess environment entries before launch. Fresh web context or
  cleared environment variables can no longer make an otherwise valid
  plan-quota run fail before the vendor CLI starts.
- Plan-quota CLI execution now resolves Windows `PATHEXT` launch targets such as
  `codex.cmd`, removes metered API-key variables from child environments, and
  sends Codex prompts through stdin so long fresh-context prompts do not exceed
  the Windows command-line limit.
- Expert sync now treats Markdown-wrapped `no significant changes` responses as
  no-change markers instead of absorbing them as domain beliefs. Report
  absorption also rejects exact no-change meta statements as non-domain claims.
- Report absorption now preserves scalar model `evidence` output as one excerpt
  instead of splitting it into character refs. This keeps provenance,
  source-trust ceilings, and grounding-check prompts aligned when a model
  returns a string despite the requested evidence array.
- Expert health checks now treat heuristic-only contradiction candidates as
  advisory `info` instead of creating a capacity action. Recorded contested
  pairs still produce a warning and an adjudication action, and small gap
  backlogs no longer block scheduled health loops.

## [2.23.0] - 2026-06-25

Claude quota metadata release.

### Added
- Added `deepr capacity refresh-quota claude`, a metadata-only `$0` probe that
  reads Claude Code OAuth usage windows when the current user has Claude Code
  configured. The command normalizes five-hour, weekly, and Opus weekly windows
  into the shared `QuotaSnapshot` contract and records a conservative
  quota-ledger observation without running a model call or storing credential
  material.

### Changed
- Added a roadmap gate for API provider prompt-cache economics across Anthropic,
  OpenAI/Azure, Gemini, and xAI. Cache controls stay planned until estimator
  support, actual usage accounting, and explicit budget gates prove they reduce
  spend instead of adding cache-write or pre-warm costs.

## [2.22.0] - 2026-06-25

Codex quota metadata release.

### Added
- Added a normalized plan-quota snapshot contract for live quota probes. Provider
  windows now have a pure binding-window/headroom calculation and can be
  converted into conservative quota-ledger events before any automatic routing
  trusts them.
- Added `deepr capacity refresh-quota codex`, a metadata-only `$0` probe that
  reads Codex local session-log `rate_limits` and records a trusted
  quota-ledger observation without running a model call.

## [2.21.0] - 2026-06-25

Handoff assurance and CI refresh release.

### Added
- Added maker-checker assurance to host-facing expert handoff payloads.
  `Claim` now preserves `grounding_assurance` from belief state, and
  `deepr-expert-handoff-v1` includes per-claim assurance plus summary counts for
  verified and cross-vendor verified claims.

### Changed
- Updated pinned GitHub Actions workflow dependencies to
  `actions/checkout@v7.0.0` and `astral-sh/setup-uv@v8.2.0`.
- Corrected package runtime author metadata to `Nick Seal`; GitHub repository
  identity remains `blisspixel/deepr`.

## [2.20.0] - 2026-06-22

Licensing, safe-defaults, and model-freshness release.

### Changed
- **License** finalized to plain **Apache 2.0** (the interim Commons Clause
  rider was removed); `LICENSE`, `pyproject.toml`, and the README now agree.
- **Lower, coherent default budget caps** so a fresh install can't quietly run
  up a large bill: the web dashboard and local REST API now default to
  per-job **$5**, daily **$10**, monthly **$20** (previously $20 / $100 /
  $1000). The cost-intelligence sliders were rescaled to matching personal-use
  ranges. Existing saved limits and the `DEEPR_PER_JOB_LIMIT` /
  `DEEPR_DAILY_LIMIT` / `DEEPR_MONTHLY_LIMIT` env overrides are unchanged.
- **OpenAI task-model defaults bumped to `gpt-5.5`** (the current flagship) for
  the metered chat / synthesis / planning / documentation / strategy tasks,
  replacing the stale `gpt-5.2` defaults. Pricing is unaffected (`gpt-5.5` is
  registered).
- **README** reformatted to the conventional layout - title, badges, and
  tagline lead; license and authorship details move to the License section at
  the foot of the document.

### Fixed
- Reconciled the parallel `core/settings.py` configuration with `config.py`:
  its `TASK_MODEL_MAP`, `synthesis_model`, and OpenAI env default were left on
  `gpt-5.2` when `config.py` moved to `gpt-5.5`, so the two config systems
  disagreed on the default model. Both now resolve to `gpt-5.5`.
- Committed the `uv.lock` update for the maintained `ddgs` web-search
  dependency so locked and declared dependencies match.

## [2.19.0] - 2026-06-20

Red-team trend artifact release.

### Added
- Added `deepr eval red-team --save`, which writes local `$0` attack-success
  reports under `data/benchmarks/red_team_*.json` and includes `saved_to` in
  JSON output for release-to-release trend tracking.

## [2.18.1] - 2026-06-20

MCP read-boundary hardening patch release.

### Added
- Extended `deepr eval red-team` with `$0` MCP handoff and loop-status
  read-path canaries, bringing the built-in suite to 13 blocked cases.

### Security
- Added host-facing payload sanitization for derived MCP expert handoff and
  loop-status reads so directive and tool-spoof canaries are neutralized before
  downstream host agents consume the JSON payload.

## [2.18.0] - 2026-06-20

Agentic red-team metric release.

### Added
- Added `deepr eval red-team`, a local `$0` agentic red-team verifier that
  reports attack-success-rate across built-in prompt-injection, jailbreak,
  data-exfiltration, tool-spoofing, and memory trust-floor probes.

### Security
- Prompt sanitization now neutralizes structured untrusted `tool_call`,
  `function_call`, and `tool_result` markers before source text is embedded in
  prompts.

## [2.17.2] - 2026-06-20

Prompt-boundary security hardening patch release.

### Security
- Added an untrusted-content prompt wrapper to `PromptSanitizer` and applied it
  to fresh retrieval context, report absorption prompts, first-party tool
  findings, local document review previews, campaign context summarization,
  completed-research review, company-intelligence reuse, and team-result
  synthesis so embedded source directives are delimited and neutralized before
  model use.

## [2.17.1] - 2026-06-20

Contract-validation and dependency-security patch release.

### Added
- Added published scheduler JSON contracts for recurring expert maintenance:
  `deepr-scheduled-gap-fill-wait-v1`,
  `deepr-scheduled-reflection-wait-v1`,
  `deepr-health-check-action-plan-v1`, and
  `deepr-health-check-archive-confirmation-v1`, with runtime payload stamps,
  registry entries, and schema-validation coverage.
- Added runtime MCP output-contract validation for `deepr_expert_handoff` and
  `deepr_expert_loop_status`; malformed published payloads now fail closed with
  `SCHEMA_VALIDATION_FAILED` before host agents consume them.
- Added `deepr-a2a-task-v1` to the published schema registry and runtime
  validation to A2A task create/status/cancel responses; malformed task/result
  envelopes now fail closed with `SCHEMA_VALIDATION_FAILED`.

### Security
- Updated locked `msgpack` to `1.2.1` to resolve GHSA-6v7p-g79w-8964 from
  the transitive `cachecontrol[filecache]` dependency.

## [2.17.0] - 2026-06-20

Loop/interchange, hosted MCP foundation, and schema-contract release.

### Added
- Added the first v2.17 durable loop substrate: schema-versioned
  `ExpertLoopRun` records, an append-only per-expert loop-run store, and
  read-only `deepr expert loop-status`.
- Added `deepr_expert_loop_status`, a read-only MCP tool for host agents to
  inspect durable expert loop runs, stop reasons, budget/capacity source,
  verifier fields, acceptance metrics, and next actions.
- Added `deepr_expert_handoff` and `/api/experts/{name}/handoff`, a `$0`
  read-only `deepr-expert-handoff-v1` payload for downstream agents. It includes
  profile summary, manifest counts, bounded claims/gaps, dashboard telemetry,
  loop-status rollup, OKF interchange hints, and an additive compatibility
  contract, with JSON Schema published under `docs/schemas/`.
- Added `deepr-loop-status-v1`, `deepr-okf-profile-v1`, and
  `docs/schemas/registry.json` so downstream agents can validate durable loop
  status and the OKF mapping contract with an additive compatibility policy.
- Added `deepr-mcp-remote-audit-v1` and registered it in
  `docs/schemas/registry.json` so hosted MCP remote-call audit records have a
  published additive compatibility contract.
- Added `docs/SUPPORTED_SURFACE.md`, a supported-surface statement covering
  stable, experimental, visible/read-only, planned, export, and compatibility
  guarantees for users and host agents.
- Added the first hosted-MCP scoped-key primitive: `ScopedMCPKeyStore`, HTTP
  transport enforcement for key mode, expert allowlists, confirmation
  requirements, and append-only `deepr-mcp-remote-audit-v1` events for
  authenticated remote tool calls.
- Added `deepr mcp keys create/list/revoke` for local scoped-key management.
  Created secrets are shown once, list output omits secrets and hashes, and
  revoked keys are rejected by the HTTP scoped-key authenticator.
- Added per-key budget enforcement for scoped HTTP MCP calls. The transport now
  sums prior audited key spend, blocks calls whose requested budget or fixed
  estimate exceeds the remaining key budget, injects remaining budget into
  budget-aware tools when omitted, and records successful response costs in the
  remote audit log.
- Added fail-closed scoped-key spend coverage for metered remote MCP tools. If
  a budgeted scoped call targets a metered tool without a deterministic estimate,
  the transport denies it before handler dispatch with
  `KEY_BUDGET_ESTIMATE_UNAVAILABLE`.
- Added per-key rate limits for scoped HTTP MCP calls. Key records can now carry
  a calls-per-minute ceiling, `deepr mcp keys create --rate-limit` exposes it,
  and the HTTP transport blocks over-limit calls before tool dispatch with
  retry metadata and an audited denial.
- Added a global HTTP MCP concurrency cap. `deepr mcp serve --http` now limits
  simultaneous POST requests to `DEEPR_MCP_HTTP_MAX_CONCURRENCY` or 32 by
  default, returns 429 with retry metadata when full, and exposes
  `--max-concurrency` for operators.
- Added `deepr mcp audit list`, a read-only local CLI for reviewing
  `deepr-mcp-remote-audit-v1` remote-call audit records with key, tool, outcome,
  limit, and JSON filters.
- Added `deepr mcp audit summary`, a read-only aggregate view over the same
  remote-call audit log with counts and audited cost grouped by key, tool, and
  outcome.
- Added `deepr mcp serve --http`, a Streamable HTTP/SSE serve mode for the
  existing MCP server. It defaults to loopback and relies on the HTTP
  transport's shared-token or scoped-key gates for reachable binds.
- Added `deepr mcp smoke-http`, a `$0` HTTP MCP endpoint smoke check covering
  health, initialize, tools/list, and free `deepr_tool_search` dispatch for
  local or TLS-proxied endpoints.
- Added `deepr mcp registration-manifest`, a token-redacted
  `deepr-mcp-registration-manifest-v1` endpoint packet for remote host setup
  that can embed the `$0` HTTP smoke result without serializing bearer secrets.
- Added `deploy/mcp-http.md`, a hosted MCP reverse-proxy recipe covering
  scoped keys, loopback service binding, Caddy/nginx TLS termination, smoke
  validation, revocation, and operational guardrails.
- Added `deploy/mcp-http/`, a hosted MCP HTTP container recipe with a dedicated
  Dockerfile, compose service, `.env.example`, scoped-key bootstrap steps,
  loopback-only host publishing, and `$0` smoke validation guidance.
- Added `deploy/mcp-http/azure-container-apps/`, an Azure Container Apps
  template for the hosted MCP HTTP container with persistent `/data` on Azure
  Files, HTTPS-only ingress, scoped-key state, and remote-audit durability.
- Added `deploy/mcp-http/aws-ecs-fargate/`, an AWS ECS Fargate template for the
  hosted MCP HTTP container with HTTPS ALB ingress, EFS-backed `/data`,
  scoped-key state, remote-audit durability, and the same concurrency cap
  contract as the local and Azure recipes.
- Added `deploy/mcp-http/gcp-cloud-run/`, a GCP Cloud Run template for the
  hosted MCP HTTP container with a Cloud Storage FUSE-backed `/data`, scoped-key
  state, remote-audit durability, optional public invoker binding, and
  single-writer defaults for object-backed key and audit files.
- Added `deploy/mcp-http/cloudflare-worker/`, a Cloudflare Worker edge ingress
  recipe for hosted MCP that requires an HTTPS origin, proxies only `/mcp`
  paths, caps request bodies at 1 MiB, forwards scoped-key auth headers, and
  keeps provider keys, scoped-key state, and audit logs on the origin side.
- Added cross-surface MCP allowlist enforcement contract tests. They cover the
  union of visible registry tools and JSON-RPC dispatch tools across every
  `ResearchMode`, including scoped-key authorization and the JSON-RPC
  pre-dispatch block/confirmation gates.
- Added `deepr-cli-operation-result-v1` to the published schema registry and
  versioned the shared CLI `OperationResult` JSON envelope with `schema_version`
  and `kind`.
- Added `deepr-capacity-next-v1` to the published schema registry. The
  `deepr capacity next --json` command and scheduled sync wait payloads now
  share the same versioned, read-only `$0` capacity guidance object.
- Added `deepr-sync-capacity-gate-v1` for the outer `deepr expert sync` capacity
  wait/block payload, including the embedded `deepr-capacity-next-v1` guidance
  object and optional loop-run record.
- `deepr expert loop-status --json` and `deepr_expert_loop_status` now return
  the shared `deepr-loop-status-v1` rollup payload, matching the web loop-status
  API contract instead of emitting smaller ad hoc run lists.
- Tightened expert chat session-budget coordination for deep research. Session
  budget exhaustion and open session circuit breakers now return blocked
  responses with session-specific metadata before any provider call, and
  regression tests cover manager propagation plus standard/deep research
  preflight behavior.
- Scheduled expert wait and action-plan surfaces now append `ExpertLoopRun`
  snapshots and include a `loop_run` object in JSON output for `sync`,
  `route-gaps`, `reflect`, and `health-check`.
- Successful `deepr expert sync` runs now append completed or failed
  `ExpertLoopRun` snapshots with trigger, budget spent, capacity source, accepted
  change count, and next action for failed topics.
- Non-dry `deepr expert route-gaps --execute` runs now append gap-fill
  `ExpertLoopRun` snapshots with trigger, budget spent, capacity source,
  accepted changes, typed failure stops, and human-gate or budget stop actions
  when routed gaps are deferred or skipped.
- `deepr expert reflect` now appends reflection `ExpertLoopRun` snapshots with
  verifier outcome, score, model version, typed verifier-failed stops, and
  follow-up absorption metrics when `--execute-followups` runs.
- `deepr expert health-check` and confirmed `--archive-stale` runs now append
  health-check `ExpertLoopRun` snapshots with verifier outcome, recommended
  action state, accepted archival counts, and typed stops for critical reports,
  capacity waits, confirmation gates, or no corrective work.
- Added `/api/experts/{name}/loop-status`, a read-only dashboard API rollup over
  durable expert loop runs with latest run, last sync result, waiting scheduled
  action, failure, capacity source, spend, acceptance, and verifier failure
  metrics.
- The loop-status dashboard API now includes `expert_state` telemetry for
  profile freshness, 7-day and 30-day gap velocity, top open gaps, and
  contested/open claim counts from manifest links and belief contradiction
  edges.
- `ExpertLoopRun` now enforces the loop completion contract: completed, failed,
  and cancelled runs require typed stop reasons, and waiting, completed, failed,
  and cancelled states reject stop reasons that do not match their status.
- Added `LoopAdmissionContract` and dashboard `admission_contracts` so loop
  surfaces expose the four admission gates: repeat demand, automated
  verification, explicit budget/capacity, and failure-diagnosis state. Gap-fill
  remains supervised until gap-closure verifier evidence is recorded.
- Added `deepr expert export-okf NAME PATH`, a `$0` regenerated OKF Markdown
  bundle over structured expert state. It writes `index.md`, `log.md`, concept
  pages, citations, typed relations, gaps, contested claims, and optional
  `llms.txt`, with marker-based overwrite protection so the bundle remains an
  interchange view rather than authoritative state.
- Added `deepr expert absorb-okf NAME PATH`, which parses OKF concept Markdown
  and frontmatter into source text for `ReportAbsorber`. The existing
  extraction, grounding, dedup, and contradiction gates decide what enters the
  belief store, so OKF Markdown is never trusted as canonical state.
- Added `deepr expert health-check --scheduled`, which emits a scheduler action
  plan for recommended actions, and made `--archive-stale --scheduled` wait for
  explicit confirmation instead of prompting or mutating unless `--yes` is set.
- Added `deepr expert reflect --scheduled`, which validates the local report
  lookup and then returns a structured wait payload before any reflection
  evaluator or follow-up research can run from a recurring scheduler job.
- Added `deepr expert route-gaps --execute --scheduled`, which returns pending
  routes plus a wait state instead of starting metered gap-fill research from a
  recurring scheduler run.
- Added `deepr expert sync --scheduled`, a scheduler-facing capacity gate that
  waits with structured `capacity next` actions instead of falling through to
  metered API when a due recurring sync lacks owned/prepaid capacity. Explicit
  `--api` remains the operator override.
- Added concrete job previews to `deepr capacity next`: `--expert`,
  `--report-id`, `--context-mode none|fresh|deep`, and `--scheduled` fill the
  suggested command shape and show wait guidance when a fresh/deep scheduled
  sync should wait for cheap local capacity instead of falling through to
  metered API.
- Added `deepr expert make --local`, a provider-free expert creation path that
  records `provider=local`, copies optional seed documents into the expert's
  local documents folder, and prints the next `subscribe` plus
  `sync --local --fresh-context` commands for $0 maintenance.
- Added `deepr capacity next`, a read-only `$0` guidance surface that ranks
  the current capacity block reason, local setup steps, latest usable eval
  artifact admission, eval refresh, and explicit metered fallback for a task
  class.
- Added saved local eval artifact admission:
  `deepr capacity admit --from-eval <path|latest> --task-class <task>` loads
  `deepr eval local --save` output, validates zero Deepr metered cost, score
  ranges, minimum score, model match, and failed prompt results, then records
  the selected model's score and artifact summary in the machine-local
  admission ledger.
- Added free-only fresh retrieval context for local expert sync:
  `deepr expert sync NAME --local --fresh-context` fetches explicit URLs and
  DuckDuckGo results when the optional package is installed, prepends bounded
  source context to the local Ollama prompt, and keeps Deepr metered cost at
  `$0` without invoking API-key search providers.
- Added bounded local deep context for expert sync:
  `deepr expert sync NAME --local --deep-context` runs multi-query free
  retrieval before the local Ollama call, de-duplicates URLs, records source
  pack metadata, supports `DEEPR_SEARXNG_URL` for a self-hosted SearXNG search
  endpoint, and keeps the no-source path as `no_changes` instead of absorbing
  unsupported local claims.
- Added `$0` local context evaluation via `deepr eval local-context`. It
  compares no context, fresh context, and deep context for one local model,
  uses a local model as the judge, records source and citation metadata, and can
  save a JSON artifact under `data/benchmarks` without invoking provider APIs.
- Added source-pack artifacts for context-bearing expert sync runs. Local
  fresh/deep sync now writes a bounded JSON source pack under the expert
  knowledge directory, includes the artifact path and source summary in sync
  outcomes, and blocks absorption if the source trail cannot be persisted.
- Added `$0` local Ollama comparison via `deepr eval local`. It compares local
  models on an agentic-loop prompt set, uses a local model as the judge, reports
  score, latency, winner, and cost, and can save a JSON artifact under
  `data/benchmarks` without invoking provider APIs.
- Added explicit CLI judge support to `deepr eval local`: `--judge-cli grok`
  for the installed Grok CLI shape and `--judge-command` for other headless
  subscription CLIs. CLI judges require `--allow-cli-judge`, receive prompts
  through a temp file, run with shell execution disabled, and are never selected
  implicitly because the external CLI may consume its own quota.
- Added pure backend selection for the capacity waterfall. The selector orders
  normalized backends `local -> plan_quota -> api_metered`, reuses eligibility
  decisions, enforces optional measured quality floors, and returns structured
  candidate reasons without invoking adapters, vendor CLIs, or provider APIs.
- Added pure backend eligibility decisions over `ResearchBackend` plus observed
  `QuotaState`, covering unavailable backends, unsupported task classes,
  metered budget gates, missing or unknown quota, exhausted windows,
  quarantines, overage-enabled plan backends, reserve floors, and
  multi-account eligible-account selection without invoking vendor CLIs or
  provider APIs.

### Changed
- Corrected `deepr_expert_validate` tool discovery metadata from `free` to
  `low` so the advertised MCP cost tier matches the implementation's paid
  validation call.
- `expert sync --local` now keeps the full maintenance loop local by passing a
  local Ollama-backed absorber into the sync engine. Fresh-context syncs with
  zero retrieved sources now record no changes instead of absorbing the local
  model's uncertainty as beliefs.
- Fresh/deep context flags now require a local sync backend. If no admitted
  local model is available and `--local` was not provided, Deepr stops instead
  of silently falling through to a metered API backend.
- Clarified README, feature docs, roadmap, capacity design, and agent
  instructions so local Ollama, APIs, plan CLIs, and explicit CLI judges are
  described by their current shipped status instead of blended together.
- Automatic local routing now feeds admitted scores into the runtime quality
  floor. Scoreless manual admissions remain visible but no longer take over
  `expert sync` or `expert absorb` automatically; `--local` remains the
  explicit override.
- Aligned the capacity README, roadmap, changelog, and design notes so the
  README stays as the front-door summary, the roadmap stays forward-facing, and
  release history remains in the changelog.

### Fixed
- Corrected the built-in search backend wrapper to pass structured query
  arguments to `WebSearchTool` instead of a positional dict.
- Restored the blocking C901 code-health ratchet by extracting the new loop-run
  validation, OKF absorption setup, MCP HTTP dispatch, scoped-key checks, and
  remote-call cost extraction branches into smaller helpers without changing
  behavior.
- `deepr search "query"` now dispatches to `deepr search query "query"` instead
  of surfacing Click's generic "No such command" message, and `deepr expert
  list` labels names and descriptions so roster output is easier to scan.
- `deepr_query_expert` now passes the caller's budget into `ExpertChatSession`
  for normal expert answers, not only for `agentic=true`, so remote scoped
  budgets and explicit low ceilings cap model-token spend on plain expert
  queries too.
- Corrected the built-in browser backend to use the existing scraper fetcher and
  content extractor instead of a missing `scrape_url` helper.

## [2.16.2] - 2026-06-17

Capacity-ledger and CI reproducibility patch release.

### Added
- Added the append-only capacity quota ledger
  (`data/capacity/quota_ledger.jsonl`, overrideable with
  `DEEPR_CAPACITY_DATA_DIR`) and surfaced the latest observed quota state in
  `deepr capacity` / `deepr capacity --json` without invoking vendor CLIs or
  provider APIs.

### Fixed
- Prevented the web background poller from starting under Flask `TESTING`
  mode, so the unit suite does not leave a daemon poller running during
  interpreter shutdown.
- Added the PyYAML type stub package to dev dependencies so the documented
  strict mypy gate is reproducible from a fresh dev install.

## [2.16.1] - 2026-06-17

Bug and security hardening patch release.

### Fixed
- Prevented rapid back-to-back belief events from being skipped on
  filesystems or clocks with equal timestamp granularity by making event
  timestamps monotonic per store.
- Normalized offset-aware cost ledger timestamps to UTC before daily, monthly,
  and custom range bucketing.
- Closed unstarted dispatcher coroutines on dependency failure, cancellation,
  timeout, and fanout shutdown so cancelled task graphs do not leak runtime
  warnings.
- Corrected stale docs and CLI references from deprecated `deepr cost` to
  `deepr costs`.

### Security
- Hardened Azure blob storage report paths by validating job IDs and filenames
  before blob name construction and skipping malformed legacy blob names during
  listing.
- Tightened local report storage filename validation and removed
  substring-based report directory lookup so unrelated readable report names
  cannot be selected by crafted IDs or prompt slugs.

## [2.16.0] - 2026-06-16

Packaging, repo-hygiene, and security release.

### Changed
- Adopted the canonical PyPA **src layout**: the package now lives at
  `src/deepr/` (import name `deepr` unchanged). This prevents accidentally
  importing the package from the working directory instead of the installed
  one. Packaging, CI, code-health scripts, and docs updated accordingly.

### Fixed
- Corrected `.mailmap`, which was reversed and relabelled the maintainer's own
  commits as a third-party GitHub user on the contributor graph. Automation/AI
  emails now coalesce onto the maintainer; no bot appears as a contributor.
- Security: `BeliefStore` now containment-checks the expert name before using
  it as a path component (it is constructed directly from MCP tool args), so a
  traversal name cannot escape the experts root.
- Security: web/API error responses no longer echo exception text to clients
  (generic message client-side, detail logged server-side).

### Security
- Triaged all open CodeQL alerts (multi-agent triage + adversarial
  verification): real findings fixed with tests, false positives dismissed with
  documented reasons. Added `validate_identifier` + `safe_path_within` helpers
  in `utils/security.py`.
- Hardened GitHub Actions with least-privilege `permissions: contents: read`
  on the CI and mutation workflows; all actions pinned to commit SHAs.

## [2.15.1] - 2026-06-16

Security and maintenance release. No functional changes.

### Security
- Cleared all 9 npm advisories in the web frontend (0 vulnerabilities
  remaining): Vite 5 -> 8 with esbuild (GHSA-67mh-4wv8-2f99,
  GHSA-gv7w-rqvm-qjhr), react-syntax-highlighter 15 -> 16 with prismjs
  (GHSA-x7hr-w5r2-h6wg), ws 8.21 (GHSA-96hv-2xvq-fx4p), @babel/core 7.29.7
  (GHSA-4x5r-pxfx-6jf8), and form-data 4.0.6 (GHSA-hmw2-7cc7-3qxx).
- Python security bumps: aiohttp 3.13.5 -> 3.14.1, cryptography 48.0.0 ->
  48.0.1.

### Changed
- Frontend dependency refresh, verified green (lint/tsc/build):
  @vitejs/plugin-react 6, TypeScript 6, framer-motion 12, sonner 2,
  tailwind-merge 3, zustand 5. Dropped the deprecated tsconfig `baseUrl`
  (TS 6 resolves `paths` without it). Routine pip bumps: openai,
  azure-cosmos, flask-limiter, rich, google-genai, react-markdown.

### Build
- Pinned all GitHub Actions to commit SHAs and normalized setup-uv to v7
  (supply-chain hardening). Documented the branch, merge, and hygiene
  policy in CONTRIBUTING.

## [2.15.0] - 2026-06-14

### Changed
- Absorb contradiction and dedup are now agentic, not brittle. The free
  word-overlap heuristics only *route*; a cheap model verdict concludes
  (`AGENTIC_BALANCE.md`). A phrasing-level false contradiction is absorbed
  normally instead of recorded as a false contested belief, and two different
  facts that merely share words (e.g. "$10/M" vs "$30/M") are no longer silently
  merged into one (data loss). The verdict is authoritative for the graph too (no
  lexical contradiction edge is re-created behind it), and the absorb result
  reports how many false positives the verdicts caught (`contradictions_refuted`,
  `merges_blocked`). Cost-bounded (uncertain band only), reuses the extraction
  client, every existing caller unchanged.
- Removed a regex "atomicity monitor" that classified claim atomicity with
  word-markers: atomicity is meaning, the extraction model's job, not a lexical
  rule (the brittle-rule-for-meaning anti-pattern).

### Fixed
- No-surprise-bills: `ExpertChatSession` did `budget or 10.0`, so an explicit
  `budget=0.0` ("do not spend") silently became a $10 ceiling (0.0 is falsy). A
  `deepr expert chat --budget 0` caller, or an agent passing 0, got a real
  budget. Now `None` means default ($10) and `0.0` is honored; the MCP
  `query_expert` default flips `0.0 -> None` so unspecified still defaults sanely.
- Tests polluted the user's real `data/experts/` (leaking `MagicMock`,
  `test_expert`, and stray expert dirs): the experts root was the one isolation
  the suite lacked. Added an autouse fixture pinning `DEEPR_DATA_DIR` to a
  per-test tmp dir.
- `eval continuity` on an expert that exists but has no beliefs yet wrongly said
  "Create or learn an expert first", and a typo'd name created an empty belief
  dir. Now checks the profile exists first (read-only) with accurate per-case
  messages.
- `costs doctor` reported "Issues found (1/3)" on a healthy ledger-only setup
  because the *derived* `cost_log.json` view did not exist. The view is
  regenerable from the canonical ledger, so its absence is informational, not a
  failure.
- Unified the reports root across every component. Config-driven writers
  (CLI `run`, web app) saved under `data/reports`, but `ContextIndex`
  scanned `./reports`, a no-arg `LocalStorage()` (used by `prep`, `team`,
  `retrieve_expert_reports`) wrote to `./reports`, and `company_research`
  fell back to a third root (`results`) - so a completed job could render
  "No report content available" in the web UI, and search/absorb could
  not see reports written elsewhere. Every no-arg default now resolves
  through `load_config()["results_dir"]` (one root, env
  `DEEPR_REPORTS_PATH` honored everywhere; default `data/reports`).
  Regression tests cover root agreement, env flow, save-then-scan
  visibility, and end-to-end web-API retrievability of a saved report.
- `mypy --strict` providers gate (blocking CI) broke against current
  Azure SDK releases: `azure-ai-projects` / `azure-ai-agents` now ship
  typed clients, so the lazily-assigned `self._project_client = None`
  inferred as `None`-typed and `project_endpoint: str | None` flowed into
  a `str` parameter. Narrowed the endpoint guard and annotated the lazy
  clients as `Any`; the gate is green against both old (untyped) and new
  (typed) SDKs.
- `tests/unit/test_core/test_company_research.py` only passed when
  `OPENAI_API_KEY` happened to be set (a dev `.env`, or another module's
  import-time `os.environ.setdefault` during full-suite collection - an
  inter-test ordering dependency). An autouse fake-key fixture makes the
  file self-sufficient on any machine and in any test ordering.

### Added
- Guided setup and a portable data directory (UX-first onboarding):
  - `deepr init` detects existing provider keys, writes `.env`, sets a
    budget ceiling, and can point storage at a synced folder. Scriptable
    and CI-safe: `--yes`, `--budget`, `--data-dir` (writes `DEEPR_DATA_DIR`
    / `DEEPR_EXPERTS_PATH` / `DEEPR_REPORTS_PATH`), no prompts required.
  - `deepr doctor` gains a severity model (ok / info / warning / error), a
    one-line `_summarize()` verdict, a storage-locations check, and a
    ranked "next step" so the most actionable fix is always surfaced.
  - One experts root: `config.experts_root()` is the single source of
    truth (`DEEPR_EXPERTS_PATH`, else `DEEPR_DATA_DIR/experts`, else
    `data/experts`), so setting one data dir relocates experts + research
    to a synced folder and they follow you across machines. ~12 experts
    modules were centralized onto it; a guard test prevents split-store
    regressions. Cost ledger, queue, and traces stay machine-local
    ([ADR 0004](decisions/0004-one-experts-root-and-portable-data-dir.md)).
  - `numpy` moved to core dependencies (it is imported at startup) with a
    CI `core-install` smoke job, so a base `pip install` no longer crashes
    on first run.
- Capacity visibility and $0 local-model execution (toward routing on
  owned/prepaid capacity before metered API):
  - `deepr capacity` (`--json`, `--probe`) reports detected capacity -
    local Ollama, plan-based CLIs, metered APIs - with a cost model, so you
    can see what runs for free before paying per token.
  - A local Ollama backend (`deepr/backends/local.py`) targets the
    OpenAI-compatible `/v1` endpoint and plugs into the injectable research
    seams; `deepr expert absorb --local` and `deepr expert sync --local`
    run extraction and sync at $0. Expert maintenance (absorb + sync) was
    extracted into its own module to keep file-size ratchets honest.
  - Routing **quality priors** (`deepr/routing/quality_priors.py`) seed
    provisional model rankings from published benchmark indices, so auto
    mode routes sensibly without every user paying for evals first.
  - Eval-gated local **admission** + automatic owned-capacity-first routing
    for expert maintenance: `deepr capacity admit <model> --task-class
    sync|absorb` records the operator's dated acceptance (default 90-day
    expiry; `admissions` / `revoke` to inspect and withdraw). Once a model
    is admitted, `deepr expert sync`/`absorb` run on it automatically at $0
    before any metered API call - the first wired rung of the waterfall.
    `--local` forces local with no admission; the new `--api` forces
    metered. The chosen backend and the reason are printed ("why did this
    run on X"). Admissions are machine-local (`DEEPR_CAPACITY_DATA_DIR`),
    not in the portable experts dir, since local capacity is per-machine.
    Selection is admission-driven and verified against live availability: the
    waterfall uses an admitted model only if Ollama currently has it loaded
    (checked via a new `available_local_models()`), so it is robust to model
    list order and does not depend on `DEEPR_LOCAL_MODEL` (which now only
    breaks ties among several admitted+available models). Validated end to end
    on a local 80B MoE (`qwen3-coder-next`): $0 context-grounded claim
    extraction, admit -> auto-route -> local, admitted-but-unloaded ->
    metered fallback.
  - `deepr capacity` now also detects **GitHub Copilot CLI** (`copilot`) and
    **Cursor CLI** (`cursor-agent`) as plan-quota sources, alongside Claude
    Code / Codex / Antigravity / Kiro.
  Design: [capacity-waterfall.md](design/capacity-waterfall.md).
- Evidence layer - making expert trust measurable rather than asserted:
  - `deepr eval continuity` scores staleness honesty, abstention,
    contradiction-surfacing, and what-changed exactness from stored belief
    state at $0.
  - `deepr eval calibrate` answers "does extraction confidence track
    grounding?" - reliability curve, expected calibration error, and a
    numpy Platt-scaling threshold (Newton-Raphson, no sklearn). `--from`
    grades existing pairs at $0; `--corpus` runs the paid extraction +
    strong-model pre-grade (FActScore/SAFE-style atomic decomposition,
    `--grader-model`, `--sample`, `--max-cost`, `--yes`). First measured
    curve committed in [docs/CALIBRATION.md](CALIBRATION.md).
  - The deterministic-vs-agentic check boundary is documented in
    [checks-deterministic-vs-agentic.md](design/checks-deterministic-vs-agentic.md)
    (deterministic for structure/types/ranges; model judgment for semantic
    grounding, contradiction, and atomicity).
- Install / update QOL, matching modern CLI tooling (claude / codex / grok):
  - `deepr upgrade` self-updates to the latest released version, detecting
    how deepr was installed (pipx / pip / editable source checkout) and
    running the right command. `deepr upgrade --check` reports whether a
    newer version exists (via the PyPI JSON API) without installing;
    degrades gracefully offline and for editable installs (prints git
    steps). No new dependencies (urllib + subprocess).
  - The install one-liners (`scripts/install.ps1`, `scripts/install.sh`)
    are now idempotent: re-running updates an existing install instead of
    failing, report the installed version, and support uninstall
    (`-Uninstall` / `-- --uninstall`). `scripts/install.bat` is modernized
    to delegate to install.ps1 (was stale: referenced Python 3.9).
- Agent-classifiable error envelope across every error surface (RFC 9457 /
  agent-error pattern), so a consumer can classify a failure and drive
  backoff without scraping the message:
  - `DeeprError` carries `category` (provider / auth / budget / config /
    storage / validation / internal) and a boolean `retryable`; `to_dict()`
    surfaces them plus `retry_after` (seconds, when known). Transient
    provider failures (timeout, unavailable, rate-limit) are retryable;
    auth/budget/config/validation are actionable and not.
  - The provider-layer `ProviderError` gains the same fields + `to_dict()`,
    plus a `classify_provider_exception()` helper that maps a raw provider-
    SDK exception to (category, retryable, retry_after) by class name
    (works across openai/anthropic/gemini/xai/azure without importing each).
    `ProviderError` auto-classifies from its `original_error` when the
    envelope is not set explicitly, so every adapter's existing
    `raise ProviderError(..., original_error=e)` gets correct classification
    with no per-site changes - the envelope is populated on every provider
    path, not just one adapter.
  - The MCP `ToolError` always emits `category` + `retryable` (and
    `retry_after` when known) and gains `ToolError.from_exception(...)`;
    `_make_error()` accepts the classification.
  - The CLI `OperationResult` JSON error output always carries `category` +
    `retryable` (+ `retry_after`), with `OperationResult.from_exception(...)`.
  Fully additive everywhere: existing keys (error/error_code/message/
  details, retry_hint/fallback_suggestion) are unchanged.
- CLI best-practices refinements (audited against clig.dev / kubectl / uv /
  Heroku conventions, mid-2026):
  - `deepr` with no arguments now prints help and exits 0 when stdin is not
    a TTY (a script, CI, or an AI agent driving the CLI), and only launches
    interactive mode on a real terminal. Previously it always tried
    interactive mode, which is meaningless to a non-interactive caller.
  - `deepr completion <bash|zsh|fish>` emits a shell tab-completion script
    to stdout (install hint to stderr, so `eval "$(deepr completion bash)"`
    and redirection stay clean). Surfaces Click's native completion behind
    a documented, discoverable verb.
- `deepr migrate consolidate` moves reports left under a legacy `./reports`
  root into the configured root (merges directory collisions one level
  deep, never overwrites a file; `--dry-run` previews). `ContextIndex`
  now logs a warning when it finds orphaned reports under the legacy root
  so they are not silently invisible to search and the dashboard.
- `AGENTS.md` at the repo root: the canonical, vendor-neutral agent guide
  (dev setup, test/lint/type commands, hard rules), replacing tool-specific
  instruction shims with one source of truth.
- Belief lifecycle and salience substrate (design:
  `docs/design/belief-lifecycle.md`), grounded in a nine-corpus review of
  the 2026 agent-memory and claim-verification literature (the documented
  root failure mode of agent memory is monotonic accumulation - deepr
  shared it with 17 of 20 surveyed systems):
  - Bi-temporal valid time: belief events carry an optional world-valid
    `invalidated_at` (when the fact stopped being true) distinct from the
    event timestamp (when the store learned it) - the Graphiti pattern,
    added while the event schema is young. Old event lines parse
    unchanged.
  - Lossless archival: archival events embed a full belief snapshot and
    `restore_belief` rebuilds from the log alone - reversibility is
    executable, not aspirational. Pre-snapshot archival events honestly
    return None.
  - Usage salience: per-belief `retrieval_count`/`last_retrieved_at` +
    `BeliefStore.record_retrieval`, recordable only from already-mutating
    surfaces - the read-side query surface (validate, why, digest,
    contested, what-changed) stays pure/$0, regression-tested. Usage only
    ever protects a belief from archival; absence never condemns one.
  - Consolidation pass: health-check gains an `archive_candidates`
    finding and an `--archive-stale` action ($0, no LLM). Candidates must
    pass every gate - decayed below 0.2, unevidenced 90+ days, no
    recorded usage, and not contested (contested beliefs are signal,
    never garbage - the Rashomon rule). Dry-listed with confirmation;
    every archival event-logged with snapshot and thresholds.
  Live-validated end to end at $0: inject stale belief, audit flags it,
  CLI archives it, snapshot restores it.
- Roadmap absorbs the rest of the corpus review: entailment-shaped
  contradiction screen and atomic claim decomposition (v2.15, from the
  claim-verification corpus), continuity-property metrics for eval
  methodology v2 (the ATANT audit shows popular memory benchmarks test
  at most 2 of 7 continuity properties), and ADAM-style memory
  extraction/poisoning cases for the Phase 5 red-team suite.
- Abstention as a first-class absorb outcome (`insufficient` bucket).
  Candidates the report supports weakly (extraction confidence in
  [0.4, min_confidence)) are no longer lumped into "rejected": they
  render as "insufficient grounding - abstained, not refuted", natural
  re-research targets that may well be true. The DAVinCI/TRUST
  "Not Enough Info" pattern from the calibration literature corpus;
  noise below 0.4 stays rejected. CLI summary and MCP payload carry
  insufficient_count.
- Source-trust confidence ceilings (v2.15 evidence release, panel finding
  shipped). `Belief.trust_class` (primary/secondary/tertiary; retroactive
  tertiary default for all pre-floor beliefs) with deterministic caps
  applied at read time like decay: tertiary single-source reads at most
  0.60, two independent tertiary sources at most 0.80, secondary+
  uncapped. Because enforcement is read-time, the cap holds through every
  write path (absorb, sync, merge, adjudication) and no model judgment
  can lift it - only new better-sourced evidence raises the ceiling.
  Absorb marks research-derived beliefs tertiary, making this the
  deterministic ingestion-time prompt-injection backstop: a poisoned
  report claiming 0.98 extraction confidence stores a belief that reads
  <= 0.60 (regression-tested). Honest framing: extraction confidence
  means report support, never truth probability - measured calibration
  is the harness, next.
- Frontend checks are a blocking CI job (lint with zero warnings, tsc,
  production build on Node 22 with npm cache). Previously the React
  frontend was verified only by hand - which is how a type-breaking
  dangling identifier and a missing ESLint config survived for months.
  First item of the v2.15 evidence release.

## [2.14.0] - 2026-06-11

### Added
- Auto re-research from reflection (`deepr expert reflect ...
  --execute-followups [--budget X]`). The last advisory half-loop closed:
  the follow-up queries reflection emits for weak reports now actually
  run, through the same gap-fill engine (run-ceiling budget,
  skip-not-fail, verification-gated absorb with contradiction flagging).
  Opt-in with confirmation - plain reflect stays read-only. With this,
  every v2.14 loop-closer is shipped: sync, gap-fill execution,
  reflection follow-ups, and health-check actioning of absorb-time flags.
- Autonomous gap-fill execution (`deepr expert route-gaps --execute`).
  The gap-to-tool router graduates from advisory to action: the
  highest-value research-route fills run (ordered by the router's
  value-per-dollar signal), findings absorb through the
  verification-gated pipeline (dedup + contradiction flagging), and the
  sweep is budget-bounded (per-gap inside a run ceiling, skip-not-fail,
  --dry-run at $0, confirmation with an upper-bound estimate). Bounded
  autonomy deliberately: specialist-instrument routes (recon/distillr/
  primr) are deferred with their exact command printed - approval-gated
  multi-minute paid jobs must not start as a side effect of a sweep.
- Health-check now surfaces absorb/sync-time contradiction flags. The
  contradictions check merges recorded contested pairs (the contradiction
  edges that absorb and sync write when a conflicting claim arrives) with
  freshly heuristic-detected ones, deduplicated by id pair - previously
  the audit re-ran the heuristic only and the recorded flags never
  reached the action menu. Summary and the adjudicate action distinguish
  "N recorded, M new". The read path is genuinely read-only: the audit
  no longer creates belief-store directories as a side effect
  (regression-tested - same CWD-pollution class as the cost-ledger bug).
- Regenerated expert digest (`deepr expert digest NAME [--print] [--force]`).
  The Phase E regeneration invariant made executable: a compile pass over
  the canonical belief store (beliefs + typed edges + open contradictions)
  emits a browsable Markdown digest - $0, no LLM call, deterministic and
  byte-stable for an unchanged store (the "as of" stamp derives from the
  latest belief event, not the wall clock). Open contradictions are
  surfaced with both sides and the resolve-conflicts pointer, never
  smoothed; contested beliefs are flagged inline. The CLI refuses to
  overwrite a digest that lost its derived-view marker (possible
  hand-edit) unless --force - a stale or edited artifact can never
  silently become canonical knowledge.
- explain_belief - the introspection query (TKG step 4, third temporal
  tool). `deepr expert why NAME BELIEF` and MCP `deepr_explain_belief`
  (tool 26): resolves a belief by id or claim text (query-coverage match
  with prefix tolerance), then returns evidence roots (provenance), the
  confidence trajectory from the append-only event log, supporting/
  derived-from chains walked depth-bounded and cycle-safe over the typed
  belief graph, and open contradictions with status. Read-side, cost-$0,
  SENSITIVE-tier in the MCP allowlist like the other perspective queries.
  Live-validated day one: the original symmetric text matcher rejected
  "dynamic tool discovery" against the exact belief describing it
  (short query vs long claim); rescoring by query coverage fixed it.

## [2.13.3] - 2026-06-11

### Added
- **Belief event log (TKG step 1).** Every belief change (created/updated/
  revised/archived/contested/merged) appends to `events.jsonl` - the
  cost-ledger pattern applied to knowledge. Written at change time (not
  deferred to save), so events survive mid-operation failures.
  `what_changed` reads the log when present and is exact with no
  truncation caveat (proven: a 120-belief delta returns complete past the
  old 100-record window); legacy stores keep the honest truncation
  report. Design: docs/design/temporal-knowledge-graph.md.
- **Typed belief-graph edges (TKG step 2).** `Edge(src, dst, type,
  provenance[], created_at)` with supports/contradicts/enables/
  derived_from; `contradicts` is symmetric (A-B == B-A); re-asserting a
  relationship accumulates provenance instead of duplicating. Legacy
  `contradictions_with` lists migrate idempotently on first load with the
  legacy field mirrored for one release, so every existing reader keeps
  working. Conflict detection and contested-absorb route through
  `add_edge`; same-polarity related beliefs (0.35-0.7 similarity band)
  now get `supports` edges - the structure `explain_belief` will walk.
- **First-party integrations re-verified + live drift check.** All three
  sibling integrations had silently drifted since v2.12: primr v1.29.3
  removed `batch_analyze`/`quick_lookup` (still referenced in profile,
  skill pack, and prompt), distillr v0.11.1 renamed its entire verb
  surface (the one auto-approved tool, `query_library`, no longer
  existed - the free corpus path was dead), recon v2.1.18 added five
  tools. Profiles, skill packs, prompts, and tests rebuilt on the real
  surfaces (recon 22/22, distillr 21/21, primr 17/17 declared-vs-live).
  New `scripts/validate_integrations.py`: $0 `tools/list` handshake
  through Deepr's own MCP client diffing reality against the profiles -
  its first run corrected two errors in the static fix itself.
- **Budget gate hardening (no-surprise-bills audit).** Three holes found
  and closed: (1) `-y` short-circuited the monthly budget gate entirely -
  every headless run could spend past the budget unchecked; `-y` now
  skips confirmation, never the gate, and refuses when the gate wants a
  human. (2) Cautious mode's under-$1 auto-approve had no cumulative cap
  (a loop of $0.99 jobs was unbounded); now capped at $25/month of
  ledger-verified spend. (3) The web submit gate failed open when the
  limit check itself errored; now fail-closed. Budget decisions read
  max(side counter, canonical ledger) so no entry point can make the
  month look cheaper than it was.
- **Saturation-aware eval rankings + $0 regeneration.** The benchmark's
  routing-preference generation used plain max() over per-task scores; on
  tasks where the question set has no headroom (gpt-4.1-nano scored a
  mean 1.00 over 896 reasoning evals), the "best" pick degenerated to
  iteration order - which is how auto mode came to route reasoning
  queries to a nano model. Tasks are now flagged saturated (top-2 tie
  within 0.02, or top score >= 0.99) and their best_quality pick is
  chosen by discriminative quality (mean score across tasks that DO
  discriminate) among models above a competence floor. New
  `--regenerate-rankings` rebuilds routing_preferences.json from stored
  benchmark data with zero API calls - the entire fix was validated and
  deployed without spending anything (10 of 14 task types were
  saturated; reasoning now elects gpt-5.2). A paid eval run is only
  needed when a new model must be benchmarked (`--new-models` with the
  $1 preflight cap) or when the harder question set ships (eval
  methodology v2, planned v2.15).

### Fixed
- **Six live findings from an external agent driving deepr headless**
  (2026-06-11) - the most valuable bug report class, all front-door issues:
  - `deepr research` now accepts `--budget/-b` (alias of `--limit/-l`) -
    the README documented a flag the CLI did not have.
  - Windows cp1252 consoles no longer crash on CLI output containing
    arrows/box characters (`deepr research -h` raised UnicodeEncodeError):
    stdout/stderr are reconfigured to UTF-8 with replacement at entry.
    Also closes the earlier `costs timeline` encoding finding.
  - `--auto` no longer pairs the web-search tool with models that reject
    it (gpt-4.1-nano took the tool, errored, and burned every fallback):
    nano-tier models drop the tool up front, and the submit loop retries
    the same model once without the tool on a tool-rejection error.
  - A run that fails on every provider now marks its queue job FAILED -
    previously it exited with the job still QUEUED, leaving a zombie the
    user had to cancel manually.
  - An explicit `-m` is never overridden by routing: previously
    `-m o4-mini-deep-research` without `--provider` was silently replaced
    by the pinned default (which also made the cheaper deep-research
    model unselectable). The provider is now inferred from the registry
    for explicitly requested models.
  - The o3-deep-research deprecation warning cited a retirement date
    (2026-03-26) that passed without the model retiring (alias
    live-verified still served). The entry is informational now, and
    date-less entries no longer warn on every run.
- **Deep-research pricing drift** (live pricing page, 2026-06-11):
  o3-deep-research corrected $11/$44 -> $10/$40 per MTok;
  o4-mini-deep-research corrected $1.10/$4.40 (the plain o4-mini rate,
  copied by mistake) -> $2/$8. Registry remains the single pricing
  source, so estimates and settlement both pick up the corrections.
  Full four-provider sweep verified everything else current (gpt-5.5/
  5.5-pro, grok-4.3/4.20, gemini-3.5-flash, claude-opus-4-8/fable-5
  all present and correctly priced; gemini-2.0-flash retired upstream
  June 1 and was already absent).

## [2.13.2] - 2026-06-11

### Added
- **Expert sync - scheduled freshness with delta-only integration.** The
  flagship loop-closer: `deepr expert subscribe NAME TOPIC [--every Nd]
  [--budget X]` registers what an expert stays current on;
  `deepr expert sync NAME` researches only due subscriptions with a
  delta-only freshness prompt ("what changed since <last sync>; if nothing
  meaningful, say exactly so"), absorbs through the verification-gated
  pipeline (dedup + contradiction-as-signal), and reports the perspective
  delta via `what_changed`. Per-topic budgets inside a run ceiling,
  skip-not-fail exhaustion, `--dry-run` at $0; "no significant changes"
  answers skip the paid extraction. Idempotent per cadence window, so cron
  or host-platform schedulers can run it daily and only due topics spend.
- **Simple default surface** (top finding of a six-persona cold review,
  hit by 5 of 6 reviewers): `deepr --help` opens with a worked
  three-command quickstart and lists five core commands (research, expert,
  costs, doctor, web) before an Advanced section; deprecated commands and
  single-letter aliases hidden but functional. `.env.example` reduced
  179 -> 19 lines (one key + budget ceilings; full template in
  `.env.example.full`). README gained a plain-language one-liner,
  budget-is-a-ceiling note, and a who-this-is-for block.
- **Durable learner jobs.** Every `expert learn` research submission is
  recorded in the local queue (`learn-<id>`, PROCESSING with the provider
  job id) so interrupted runs are recoverable via `deepr status`/`list`;
  terminal states and actual cost sync back. The completion summary now
  credits completed/failed topics (was always "Completed: 0 topics").
- **Frontend lint actually runs.** No ESLint config existed, so
  `npm run lint` had failed on every invocation since the frontend was
  built. Added `.eslintrc.cjs` (vite react-ts baseline) and fixed every
  violation it surfaced.

### Fixed
- **Web cost endpoints read the canonical ledger.** `/api/cost/summary`,
  `/api/cost/trends`, and `/api/cost/breakdown` computed spend from queue
  job costs - a third parallel money source that missed every CLI / MCP /
  expert spend path (dashboard showed "TODAY $0.00" against real ledger
  spend). All three now read the append-only cost ledger fresh per
  request; the daily-limit preflight counts cross-process spend.
- **Expert stats tell the truth in the web UI.** List/detail endpoints
  read legacy profile fields, showing "2 docs, 0 findings" for an expert
  with 7 documents and 24 beliefs; the Claims tab omitted the belief
  store entirely, so absorbed beliefs (the expert's actual perspective)
  never appeared. Counts now come from the profile document counter, the
  canonical belief store, and the manifest gap backlog; Claims merges
  belief-store beliefs with confidence decay and contradiction edges.
- **Unaffordable learn budgets refused at $0.** `generate_curriculum`
  raises before its first paid call when the budget cannot fund even the
  cheapest plan (previously spent ~$0.10-0.30 on generation/discovery and
  then skipped every topic).
- **research-studio file upload crash.** A refactor left dangling
  `finalFiles` references; the frontend had not type-checked since.

### Changed
- **README screenshots regenerated from live data** (all 11 assets,
  1440x900) via the improved `screenshot-qa.mjs` (dynamic job/expert
  selection from the API, `--viewport` mode); the capture run doubles as
  a web-layer regression check - it is what surfaced the cost and expert
  API bugs above.
- **Frontend dependencies updated with real verification** (CI does not
  build the frontend, so PR checks alone proved nothing):
  typescript-eslint 7.18 -> 8.61 (plugin + parser together), date-fns 4,
  immer 11, lucide-react 1.17, react-query/axios/socket.io-client/radix
  minors - lint, tsc, and production build verified locally.
- **CI actions updated**: actions/checkout v6, actions/upload-artifact v7,
  astral-sh/setup-uv v7 with `activate-environment: true` (v7 stopped
  auto-creating the venv - the bumped action fails without it).
- **Roadmap** records the six-persona panel review findings (calibration
  evidence, source-trust scoring with confidence floors, mutation audit
  log, allowlist enforcement tests) and marks the shipped items.

## [2.13.1] - 2026-06-11

### Added
- **Claude Fable 5 support.** Anthropic's new frontier tier (`claude-fable-5`,
  $10/$50 per MTok, 1M context) registered in the model registry, provider
  `SUPPORTED_MODELS`, pricing tables, and docs/MODELS.md. The registry entry is
  itself a budget guard: an unregistered model silently bills at the o4-mini
  default rate (~10x under for Fable). Opt-in only - premium price, new
  tokenizer (~30% more tokens), safety classifiers, 30-day retention.
- **Temporal perspective queries (`what-changed`, `contested`).** The first two
  tools of the TKG query surface (the autopilot wedge), shipped ahead of the
  full graph as read-side, cost-$0 layers over structures the belief store
  already persists. `deepr expert what-changed NAME --since 7d|ISO` buckets
  belief changes into added / revised / contested / archived with reasons and
  current snapshots (re-sync with an expert instead of re-reading everything);
  `deepr expert contested NAME` lists open contradiction pairs with both sides'
  claims, confidence, and provenance. CLI + MCP (`deepr_what_changed`,
  `deepr_contested`); MCP surface now 25 tools.
- **Contradiction-as-signal in `expert absorb`.** A candidate claim that
  contradicts an existing belief is no longer silently dropped: by default it
  is recorded as a *contested* belief via the new
  `BeliefStore.add_contested_belief` - contradiction edges both ways, queryable
  by health-check / `resolve-conflicts` / `contested`, never lost. The safety
  property is preserved and regression-tested: `add_contested_belief` bypasses
  similarity merging and conflict-resolution strategies entirely, so the
  existing belief is guaranteed untouched. Optional `adjudicate=True` runs
  `ConflictResolver.resolve` per conflict (advisory; verdict recorded on the
  flag, never applied). `flag_contradictions=False` restores the legacy drop.
- **`deepr costs doctor --rebuild`.** Regenerates the cost dashboard view from
  the canonical append-only ledger (the regeneration invariant applied to
  money) - repairs the ledger-vs-dashboard drift the doctor already detects.
- **`DEEPR_COST_DATA_DIR`.** Env override for the cost-state directory, honored
  by both the canonical ledger and the dashboard.

### Fixed
- **Anthropic provider sent `budget_tokens` thinking unconditionally**, which
  returns a 400 on Opus 4.7/4.8 (and Fable 5) - models the registry already
  recommended. The provider now selects thinking per model: adaptive for
  4.6+/Fable, omitted for Haiku, legacy enabled+budget for older models.
  Fable 5 safety-classifier refusals surface as a `ProviderError` instead of an
  empty billed report. Default model: `claude-opus-4-5` -> `claude-opus-4-8`.
- **Pricing single-sourcing.** `CostEstimator` delegates to the registry
  instead of its stale 4-model table, which priced every unlisted model at
  o3-deep-research rates (o3-deep-research itself was ~5x underpriced at $2/$8
  vs the registry's $11/$44). Tiered pricing (Gemini 3.x Pro >200K input: 2x
  input / 1.5x output) now applies at settlement, not just estimates, so the
  ledger records what the provider bills. Unknown-model pricing fallback logs
  a warning. `CostSession.can_proceed` enforces the $10 absolute per-operation
  ceiling previously checked only in `check_and_reserve`.
- **`load_config()`'s redacted `"***"` api_key passed through to providers.**
  ~30 CLI call sites handed the masked placeholder to `create_provider`,
  overriding every provider's env-var fallback and 401-ing at the first real
  call (caught by live validation - `expert make` was broken). The factory and
  the two direct constructors (curriculum learn loop, ContextBuilder) now treat
  `"***"`/empty as not-provided.
- **Unit tests polluted the real cost ledger.** The ledger and dashboard
  default to CWD-relative paths, so tests run from the repo root appended
  ~1,200 fabricated cost events (~$860 phantom spend) to the developer's real
  canonical ledger over the project's life. An autouse conftest fixture now
  isolates every test via `DEEPR_COST_DATA_DIR`.
- **The CI coverage gate was silently non-blocking.** pytest-cov printed
  "FAIL Required test coverage not reached" on the 3.12/3.13 jobs without
  failing the step (HEAD was green at 79.75% against an 80% gate; only the
  3.14 job propagated the failure). CI now runs an explicit
  `coverage report` gate step (reads `fail_under` from pyproject, fails
  version-independently). The CI-vs-local coverage gap was also structural:
  benchmark-rankings loaders read CWD-relative `data/benchmarks/*.json` that
  exist only on dev machines - now covered by synthetic-fixture tests.

### Changed
- **Python 3.14 promoted to a blocking CI matrix entry.** The full
  `[dev,full]` extras install and the entire suite pass on 3.14; supported
  window 3.12/3.13/3.14, all blocking.
- ruff 0.15 modernization autofixes (datetime.UTC, PEP 604 optionals) across
  51 files; generic Claude model-name mappings updated (opus -> 4-8,
  sonnet -> 4-6, new fable); retired `claude-sonnet-3-7` removed.

## [2.13.0] - 2026-06-01

### Added
- **Expert-as-guardrail (`deepr expert validate NAME CLAIM`,
  `deepr_expert_validate`).** The expert applies its existing knowledge as a
  read-only validator: PASS/WARN/FAIL verdict with confidence, reasoning,
  supporting/contradicting claims (resolved to canonical `Claim` objects with
  full citation provenance), and caveats. `--from-file -` reads the claim from
  stdin; structured JSON output makes the verdict machine-actionable for
  downstream agents that need domain validation before acting. Never mutates
  the expert. (Shipped 2026-05-27; entry added retroactively during the
  roadmap/changelog reconciliation.)
- **Per-expert SKILL.md export (`deepr expert export-skill NAME`).** Packages a
  single expert as an installable agentskills.io skill for any compatible host
  (Claude Code, Codex CLI, Gemini CLI, VS Code Copilot, Cursor, OpenClaw): the
  generated SKILL.md triggers on the expert's domain and instructs the host to
  consult exactly this expert through Deepr's MCP tools. Packages a pointer
  (calls routed over MCP at run time), not a copy of the knowledge. Builds on
  the generic `SkillPackager`; CLI-only (`--print` to preview, `-o` for output
  dir). This is the distribution play - one export reaches every major host.
- **Gap-to-tool router (`deepr expert route-gaps NAME`, `deepr_route_gaps`).**
  Read-only, cost-$0 dynamic tool selection: maps each open gap to the best
  instrument - recon (infrastructure), distillr (academic), primr (strategic),
  or general research (default) - by keyword signal, flags which instruments are
  installed (`shutil.which`), estimates cost, and gives a rationale. Advisory:
  it recommends, it does not fill. Falls back to general research when the
  specialist is not installed.
- **Reflection loop (`deepr expert reflect NAME REPORT_ID`, `deepr_reflect`).**
  Self-evaluates a research report against its question on four dimensions -
  grounding, completeness, calibration, directness - and returns a verdict
  (accept / revise / re_research) with concrete issues and follow-up queries.
  The model scores; the verdict is computed deterministically from thresholds.
  `--depth 0` skips, `1` single pass, `2+` rigorous. A natural pre-step to
  `expert absorb`. MCP surface now 23 tools.

### Fixed
- **`/why` and `/decisions` crashed** (`AttributeError`): the handlers read
  `.decision`/`.reasoning` on `DecisionRecord`, which exposes `.title`/
  `.rationale`. Reachable from both CLI (`\why`) and web (`/why`) once any
  decision was recorded.
- **Path traversal in expert-conversation GET/DELETE** (`/api/experts/<name>/
  conversations/<session_id>`): `session_id` flowed into a file path unvalidated
  (the sibling restore path was already guarded). Now rejected with 400 unless
  it matches `^[\w-]+$` - closes an arbitrary `.json` read/delete vector when
  the API runs without an API key.
- **Temporal fact-ID collision**: two facts on the same topic within the same
  wall-clock second got the same ID, overwriting one in `facts_by_id` and
  undercounting temporal stats. IDs now include microseconds.
- **`update_cost_limits` accepted booleans** (`bool` is an `int` subclass), so
  `{"per_job": true}` silently set the limit to 1.0; now rejected with 400.

### Roadmap
- Added **Phase 4c: Expert Crews** (composable, exportable expert teams) -
  composition of existing parts (council, dspy_pipeline, per-expert SKILL.md,
  absorb/reflection), scoped as `crew` (not the existing `team`), with the
  static core first and gated self-improvement last; a crew is one composable
  role (a bounded council internally), preserving the non-orchestrator stance.

## [2.12.0] - 2026-06-01

### Added
- **Expert health-check (Phase 4, knowledge maintenance loop).**
  ``deepr expert health-check NAME`` runs a read-side, cost-$0 audit of an
  expert's knowledge state - freshness, belief contradictions (free heuristic,
  no LLM), claims missing source provenance, beliefs decayed below the
  confidence threshold, the open-gap backlog, and documents ingested but never
  synthesized. Output is two-phase: findings (each with a severity) plus a
  recommended-action menu where every corrective step carries its CLI command,
  estimated cost, and the approval tier that would gate it. The audit only
  proposes; it never mutates or spends. Exposed as the ``deepr_expert_health_check``
  MCP tool (SENSITIVE: blocked in read-only, confirm in standard/extended).
- **Expert absorb (Phase 4, output-to-knowledge feedback loop).**
  ``deepr expert absorb NAME REPORT_ID`` promotes a completed research report
  into an expert's permanent beliefs, verification-gated: one extraction call
  turns the report into atomic, report-grounded candidate claims; weak claims
  and any that contradict existing beliefs are rejected (the contradiction gate
  reuses the same free heuristic as health-check); survivors are integrated via
  ``BeliefStore.add_belief`` (deduped) with the report id as provenance.
  ``--dry-run`` previews without writing. Exposed as the ``deepr_expert_absorb``
  MCP tool (WRITE: mutating + paid, gated accordingly). MCP surface now 21 tools.
- **Native Distillr integration (first-party instrument, Phase 2b #2).** When
  the ``distill-mcp`` binary is on ``PATH`` (``pip install distillr``), Deepr
  auto-discovers and mounts the distillr MCP server with no user
  configuration, alongside recon. Built-in skill (``deepr/skills/distillr/``)
  exposes ``query_library`` (free corpus search), ``discover``,
  ``ingest_papers`` / ``ingest_youtube`` / ``ingest_sites``, and ``refresh``
  (delta re-ingest, the freshness engine behind "stay current").
- **Corpus absorption.** ``KnowledgeAbsorber.categorize_distillr_response``
  parses distillr's ingestion/query output into academic findings that cite
  the corpus synthesis artifact for provenance, integrating only the first
  non-empty result set to avoid double counting.
- **Budget-capped, approval-gated ingestion.** Unlike free recon, the distillr
  profile carries a per-call ``budget_limit`` (default $2) enforced by
  ``BudgetPropagator``; only the free ``query_library`` auto-approves, and
  ``progress: true`` reuses the existing MCP ``ProgressNotifier`` for long runs.
- **Native Primr integration (first-party instrument, Phase 2b #3).** When the
  ``primr-mcp`` binary is on ``PATH`` (``pip install primr``), Deepr
  auto-discovers and mounts the primr MCP server. Built-in skill
  (``deepr/skills/primr/``) exposes ``estimate_run`` (free pre-flight),
  ``quick_lookup`` (fast recon+scrape context), ``research_company``,
  ``generate_strategy``, ``batch_analyze``, and ``check_jobs``. Primr is the
  heaviest instrument (35-50 min, paid), so every cost-incurring tool is
  approval-gated, the per-call ``budget_limit`` is $5, the timeout is 60m, and
  long runs stream progress and resume via the existing task-durability layer.
- **Multi-category company absorption.**
  ``KnowledgeAbsorber.categorize_primr_response`` is the first parser to emit
  across categories: the recon pre-flight becomes infrastructure facts (higher
  confidence) while the brief, hiring signals, and strategic initiatives become
  strategic knowledge, each citing the report artifact for provenance.
  This completes Phase 2b (recon + distillr + primr all integrated).

- **Engineering standards foundation (Phase E).** New continuous
  code-quality track in the roadmap with firm, blocking gate targets. This
  release lands the foundation:
  - **Python baseline raised to 3.12** (``requires-python >=3.12``); CI matrix
    now 3.12 / 3.13 (blocking) + 3.14 (non-blocking until optional-dep wheels
    are confirmed). 3.9/3.10 (EOL / test-collection failures) and 3.11
    (supported only to Oct 2027) dropped; a 3.12 floor holds security coverage
    to Oct 2028. ``ruff target-version`` is ``py312``.
  - **``uv`` adopted as the canonical toolchain**: ``uv.lock`` and
    ``.python-version`` committed for reproducible dev/CI/container
    environments; CI installs via ``uv pip install``. setuptools remains the
    build backend so ``pip install`` keeps working downstream.
  - **Syntax modernized to the 3.12 baseline** via Ruff autofix: PEP 604
    unions (``X | None``), ``datetime.UTC``, exception/import aliases
    (~1.6k mechanical, test-verified changes). ``ruff target-version`` is now
    ``py312``.
  - **mypy** wired into CI as a non-blocking baseline (``[tool.mypy]`` config
    added; baseline 314 errors / 76 files), ratcheting toward a blocking
    ``--strict`` gate. **Strict islands shipped:** ``deepr/core`` (44 kernel
    errors) and ``deepr/providers`` (82 errors across all adapters - including
    realigning grok's vector-store stubs to the base provider contract) are now
    ``mypy --strict``-clean and enforced by a **blocking**
    ``mypy --strict deepr/core deepr/providers deepr/mcp`` CI step. ``deepr/mcp``
    was driven strict-clean and **flipped into the blocking gate this release**
    (the third strict island); the migration also fixed a latent bug where the
    expert-info MCP tools used dict-subscript access on ``ExpertProfile`` objects.
  - **pip-audit** wired into CI and already **blocking**: the baseline it
    surfaced was cleared immediately (see Security), so a new known
    vulnerability now fails the build.
  - **Dependency update automation** enabled (pip + github-actions + npm, weekly).
  - **Branch coverage** enabled (stricter than line coverage): the gate is now
    ``fail_under = 78`` over branch coverage (was 80 line), ratcheting toward 95.
  - **C901 complexity cap** (max-complexity 10) surfaced as an advisory CI
    signal alongside the S-rules; 134 over-cap functions tracked for refactor.
  - **Mutation testing** (mutmut) wired as a scheduled / on-demand non-blocking
    workflow over the kernel (budget, cost ledger, cost safety), with config in
    ``[tool.mutmut]``.
  - **SBOM** (hash-pinned dependency bill of materials via ``uv export``)
    published as a CI build artifact.
  - **Python floor raised again to 3.12** (from the 3.11 set earlier this
    cycle): 3.11 is supported only to Oct 2027; a 3.12 floor holds security
    coverage to Oct 2028. ``ruff target-version = "py312"``, CI matrix 3.12/3.13
    + 3.14 (non-blocking), Dockerfile base ``python:3.12-slim``.

### Security
- **flask-cors bumped 4.x -> 6.x**, clearing CVE-2024-6839, CVE-2024-6844, and
  CVE-2024-6866 (all fixed in 6.0.0). The old ``<5.0.0`` pin held the project
  on the vulnerable 4.0.2; the new pip-audit CI gate caught it on its first
  run. Deepr's usage (``CORS(app, origins=...)``) is unchanged across the bump.

### Changed
- ``ConfigLoader.load()`` first-party auto-discovery generalized from
  recon-only to a table (recon, distillr, primr); user-defined profiles still
  take precedence over any auto-discovered one of the same name.
- ``scripts/check_docs_consistency.py`` (CI) now also guards the built-in
  skill count against ``deepr/skills/``.

### Fixed
- **Runaway knowledge-graph edge growth (multi-GB `edges.json`).**
  `EdgeBuilder.build_edges` created a co-occurrence edge for every pair of
  concepts in a section (O(C^2)), and the concept extractor emits a concept for
  every 2-5 word n-gram, so a single large section generated millions of edges;
  with `min_pmi=0.0` nothing was pruned. One expert's `edges.json` reached
  26 GB (51k concepts). The builder now pairs only the top
  `max_concepts_per_section` (default 40) concepts - headings/key-phrases first
  - and `KnowledgeGraph` enforces a hard `max_edges` safety cap (default 1M)
  that drops further new edges with a one-time warning while still merging
  existing ones. Re-index affected experts to rebuild a healthy graph.
- Stale recon **integration** tests (not run by CI, which executes only
  ``tests/unit/``) updated to the shipped ``RECON_PROFILE_TEMPLATE`` tool
  names and modern ``asyncio.run`` (the deprecated ``get_event_loop`` form
  raised on Python 3.11+). Count-based config-loader unit tests are now
  isolated from host-installed first-party binaries.
- **``expert learn --resume`` crashed** - ``do_resume()`` built
  ``LearningTopic`` without the required ``description``/``priority`` fields and
  ``LearningCurriculum`` without ``generated_at``, a guaranteed ``TypeError``
  whenever resume ran. All required fields are now passed.
- **``expert refresh`` crashed on a never-refreshed expert** - the stats display
  called ``.strftime()`` on ``last_knowledge_refresh`` (``datetime | None``)
  unconditionally. Guarded; shows "never" when unset.
- **``expert absorb`` crashed on malformed model output** - an extraction
  response of ``{"claims": null}`` (or a non-list value) hit ``None[:n]``.
  Non-list ``claims`` now degrades to zero candidates.
- **Date-dependent test flake** - ``test_reset_if_needed_daily`` set
  ``last_reset`` to "yesterday", so on the 1st of any month the monthly bucket
  also reset (correct production behaviour), failing CI on those dates. Pinned
  to a mocked mid-month ``now``.
- Replaced the remaining deprecated ``datetime.utcnow()`` calls across the test
  suite with ``datetime.now(UTC)`` (production code was already clean).

---

## [2.11.0] - 2026-05-27

First-party native integration of Recon, the passive domain intelligence
tool, plus a follow-on hardening / version-centralization sweep.

### Added
- **Native Recon integration (first-party instrument).** When the
  ``recon`` binary is on ``PATH`` (``pip install recon-tool``), Deepr now
  auto-discovers and mounts the recon MCP server with no user
  configuration. Built-in skill (``deepr/skills/recon/``) covers the real
  shipped tool surface: ``lookup_tenant``, ``analyze_posture``,
  ``assess_exposure``, ``find_hardening_gaps``, ``chain_lookup``,
  ``get_posteriors``, ``explain_dag``.
- **Autonomous recon probe in expert chat.** When an expert is in
  ``agentic`` mode and the user message contains a domain, Deepr fires
  ``lookup_tenant`` at cost $0 and surfaces high-confidence
  infrastructure findings (services, related domains, tenant/provider,
  email-security posture) directly into the system prompt for that turn.
  ``KnowledgeAbsorber.categorize_recon_response`` is a specialized parser
  that emits >= 0.8 confidence findings from the real recon response
  shape.
- **`deepr doctor` Native Instruments check** reports whether recon is
  available and suggests ``pip install -U recon-tool`` when missing.
- **CI advisory security lint** via ``ruff check --select S`` (Bandit-
  equivalent) runs on every push with ``continue-on-error: true`` so
  findings show up in the log without retroactively gating on legacy
  ``try/except/pass`` and partial-executable-path findings.

### Changed
- **Single source of truth for version.** ``AgentCardGenerator``,
  ``MCPClient`` clientInfo, ``SkillPackager`` default, and the web
  ``/health`` endpoint now import ``deepr.__version__`` instead of
  hardcoded ``"2.10.0"`` / ``"2.9.0"`` strings (and matching tests
  updated to assert against ``DEEPR_VERSION``). This closes a recurring
  silent-drift bug class.
- **ExpertSkillWrapper gap-tool map** updated for the real recon tool
  names (``lookup_tenant``, ``analyze_posture``, ``chain_lookup``) with
  legacy ``domain_lookup`` retained as a fallback for user-defined
  skills.

### Security
- **`doc_reviewer.scan_docs` symlink/traversal hardening.** Rejects
  symlinks, uses ``validate_path`` + realpath containment, and skips
  files larger than 2 MB before any content is read.
- **`config.load_config` no longer leaks provider API keys** in its
  return dict; callers needing real keys must go through the provider
  factory or environment variables. Removes an accidental cross-context
  key disclosure path.
- **`bin/deepr-api`** documents that ``DEEPR_ALLOW_PUBLIC_BIND=1`` is
  acknowledgement of a real risk (data disclosure + provider-spend
  abuse), not a routine convenience flag.
- **Documentation hardening** in ``deepr/api/app.py`` and
  ``deepr/web/app.py`` makes the local-dev-only nature of the
  unauthenticated default explicit.

### Fixed
- **MCP / async exception handling.** ``MCPClientProxy.call_tool`` and
  ``SkillExecutor`` now re-raise ``CancelledError``, ``SystemExit``, and
  ``KeyboardInterrupt`` instead of swallowing them into a generic
  ``{"error": ...}``. Remaining broad ``except`` blocks now carry an
  intent-explaining comment.
- **`assert` replaced with explicit logging + safe return** in
  ``StdioTransport._read_loop``, ``LiveShimmerStatus._run``, and
  ``ExpertSkillWrapper.execute`` (asserts are stripped under ``python
  -O``; the previous code could fall off the end with ``None`` in
  pathological cases).
- **`AzureFoundryProvider.__del__`** clean-up swallow is now explicitly
  documented as intentional (must not raise during interpreter
  shutdown).
- **`ConfigLoader.load`** no longer raises ``FileNotFoundError`` when
  the integrations config is absent; it returns auto-discovered profiles
  (recon if installed) and an empty list otherwise.

### Tests
- Patch ``discover_recon_profile`` in two config-loader tests so they
  do not depend on whether the ``recon`` binary happens to be installed
  on the dev / CI machine.
- ``test_a2a_integration`` and ``test_packager`` now assert against
  ``DEEPR_VERSION`` so future version bumps don't break tests.
- Replace ``assert False`` with ``raise AssertionError`` (ruff B011).
- Remove unused locals across A2A / MCP / services coverage tests.
- ``tests/integration/test_grok_search.py`` moved to
  ``grok_search_demo.py`` - it was a manual demo, not a pytest test, so
  it no longer triggers collection errors when ``xai_sdk`` is missing.

### Roadmap
- Phase 2b first-party instrument sequencing made explicit:
  Recon (1) -> Distillr (2) -> Primr (3). Recon is now the pilot
  delivered.

---

## [2.10.3] - 2026-05-17

Five-round bug-hunt sweep covering cost/budget, async/concurrency, storage
durability, provider correctness, auth, skill subsystem, CLI flag validation,
deploy templates, MCP client + transports, frontend accessibility, and
documentation accuracy. ~360 fixes across ~190 files. All 4,341+ unit tests
pass. Coverage threshold raised from 60% to 75%.

### Security
- **Skill executor RCE closed.** Skill ``module``/``function`` fields are
  now resolved with ``importlib.util.spec_from_file_location`` against a
  path inside the skill directory; ``module: os, function: system`` is
  refused. Function names are validated as public identifiers; dunders
  blocked. ``sys.path`` is never modified.
- **Skill MCP subprocess allowlist.** ``server_command`` must be on a
  per-skill allowlist (built-ins only by default; opt in via
  ``DEEPR_SKILL_ALLOW_MCP_COMMANDS=*``). MCP subprocesses no longer
  inherit the full host environment - only ``server.env`` keys, plus a
  minimal ``PATH``/``HOME`` set.
- **Skill path traversal closed.** ``prompt_file`` rejects absolute paths
  and any path that resolves outside the skill directory.
  ``SkillManager(expert_name=...)`` sanitises the expert name through
  ``deepr.utils.security.sanitize_name``.
- **Webhook server fail-closed.** Refuses anonymous POSTs when
  ``DEEPR_WEBHOOK_SECRET`` is unset; refuses to start on a non-loopback
  bind without a secret. Adds a 1 MiB body cap.
- **A2A server bearer-auth gate.** ``POST /tasks`` and
  ``POST /tasks/{id}/cancel`` now require ``DEEPR_A2A_TOKEN`` when set.
  Refuses non-loopback bind without a token unless
  ``DEEPR_A2A_ALLOW_PUBLIC=1``. 1 MiB body cap, header / body read
  timeouts.
- **MCP HTTP transport bearer over plain HTTP** now emits a warning at
  subscribe time when the URL is non-loopback. Body cap set explicitly.
- **`deepr templates show/delete/use`** sanitise the template name  -
  ``../`` no longer reads or deletes arbitrary files.
- **MCP confirmation gate** strips the ``_approved`` kwarg before
  dispatch so handlers without that parameter no longer crash with
  ``TypeError``.
- **Shared cloud `security.py`** uses ``hmac.compare_digest`` with
  ``TypeError`` catch (was raw ``==``).
- **`InstructionSigner` convenience helpers** now share a singleton so
  ``sign_instruction`` / ``verify_instruction`` actually round-trip when
  ``DEEPR_SIGNING_KEY`` is unset.
- **Azure**: legacy unauthenticated ``deploy/azure/function_app/``
  directory removed; cancel_job uses Cosmos ETag (``If-Match``) with
  retry loop; documents now write a top-level ``job_id`` field matching
  the container's ``/job_id`` partition key.
- **GCP**: cancel_job wrapped in a Firestore transactional decorator.

### Cost correctness
- **`CostSafetyManager.ABSOLUTE_MAX_PER_OPERATION`** + ``ABSOLUTE_MAX_DAILY``
  + ``ABSOLUTE_MAX_MONTHLY`` class attributes added (round-2 patch fixed
  a swallowed AttributeError; this exposes the constants the MCP server
  + CLI reference).
- **Reservation pattern.** ``cost_safety.check_and_reserve()`` returns
  a reservation_id; ``record_cost(reservation_id=...)`` settles the
  reservation. N-way parallel fan-out (council, task planner, batch
  executor) can no longer over-commit against the daily cap.
- **`services/research_api.py`** ``cost_limit`` semantics fixed: when
  the model's estimate exceeds the caller's cap we now reject upfront
  instead of treating the cap as the spend.
- **`services/batch_executor.py`** + **`services/research_api.py`** now
  call ``record_cost`` after successful submission so daily / monthly
  spend doesn't drift below reality.
- **`services/batch_auto.py`** ``execute_batch`` enforces a
  ``cost_safety.check_operation`` gate against the total routing-cost
  estimate (previously a 100-query batch could spend $100+ unchecked).
- **`experts/chat.py`** ``_deep_research`` uses ``get_cost_estimate``
  from the registry (was hardcoded ``$0.20`` for a ``$2.00`` model).
  Multi-round tool loops re-check ``cost_session.can_proceed`` between
  rounds. ``_quick_lookup`` gets a pre-flight check and registry-driven
  pricing; cached-token discount honoured.
- **`mcp/client/pool.py`** clamps server-reported cost so a malicious
  server returning ``cost=0`` cannot bypass spend tracking and ``-1``
  cannot credit budget back.
- **`web/app.py`** ``POST /api/jobs`` enforces ``CostController.check_cost_limit``;
  ``/api/experts/council`` clamps caller budget against
  ``ABSOLUTE_MAX_PER_OPERATION``; ``/api/experts/chat`` clamps against
  daily remaining.
- **`core/costs.py`** ``record_cost`` now calls ``reset_if_needed()``
  first so a job recorded just after UTC midnight lands in the new
  day's bucket.

### Correctness
- **`agents/orchestrator.py`** no longer drops subtasks beyond
  ``len(workers)``; workers are picked round-robin via
  ``idx % len(workers)``. Output keys sort numerically so ``worker-10``
  lands after ``worker-2``.
- **`observability/routing_log.py`** ``get_events`` returns the LAST N
  rows, not the FIRST N - every analytics query in this module was
  silently analysing the oldest history slice.
- **`observability/circuit_breaker.py`** OPEN -> HALF_OPEN transition
  now holds ``self._lock`` so concurrent callers can't both fire a
  probe.
- **`observability/traces.py`** ``TraceContext.get_current`` uses a
  ``contextvars.ContextVar`` instead of ``threading.local`` so async
  coroutines on the same thread see their own context.
- **`research_agent/poller.py`** treats ``cancelled``, ``canceled``,
  ``expired`` as terminal; adds exponential backoff (capped 5 min) on
  persistent errors. ``queued`` is a recognised no-op.
- **`core/research.py`** ``_temporal_trackers`` is popped on
  ``cancel_job`` and ``process_completion`` so long-running orchestrators
  don't leak one entry per job.
- **`core/company_research.py`** constructor + ``submit_research`` call
  now use the real ``ResearchOrchestrator`` API. Previously every call
  crashed at init.
- **`providers/anthropic_provider.py`** for-else on the multi-turn
  tool loop now surfaces a truncation note when ``max_turns`` is hit
  without convergence; usage is accumulated across turns and ``get_status``
  returns the stored response (previously every call recorded $0).
- **`providers/registry.py`** ``get_token_pricing`` normalises Grok's
  dot/hyphen aliases (was an 80% undercharge on multi-agent); cached
  token discount applied; partial-match candidates sorted by length so
  ``flash-lite`` doesn't match ``flash``.
- **`providers/openai_provider.py`** rate-limit fallback uses
  ``dataclasses.replace`` instead of mutating the caller's request.
- **`providers/gemini_provider.py`** reads ``chunk.usage_metadata``
  for real token counts (including thinking tokens) instead of
  ``len(text)//4`` estimates.
- **`providers/azure_provider.py`** adds retries on transient errors;
  defends against ``response.model = None``.

### Durability
- **`deepr/utils/atomic_io.py`** introduced (``atomic_write_bytes``,
  ``atomic_write_text``, ``atomic_write_json``, ``append_jsonl_durable``).
  ~17 storage call sites migrated.
- **Cost ledger** appends now ``flush() + os.fsync()`` so the last
  event survives a crash.
- **`queue/local_queue.py`** runs in WAL mode; ledger event is written
  BEFORE the SQLite commit so a crash between the two can't leave a
  job marked completed without a billing row. Partial UNIQUE index on
  ``provider_job_id`` blocks double-billing on submit-retry races.
- **`mcp/state/persistence.py`** ``save_job`` is atomic via
  ``with self._conn:`` - all three INSERTs commit together.

### Async / lifecycle
- **`mcp/transport/stdio.py`** ``stop()`` drains in-flight handler
  tasks with a 5-second grace; ``_in_flight`` initialised in
  ``__init__`` rather than lazily in the read loop.
- **`mcp/transport/http.py`** ``HttpClient.subscribe()`` cancels any
  prior subscription task before creating a new one (was leaking
  zombie SSE streams). ``_handle_post`` returns a generic 500 instead
  of echoing exception text. SSE subscriber dict overwrite now signals
  the old handler to exit cleanly.
- **`mcp/client/base.py`** spawns a background ``_drain_stderr`` so
  a chatty MCP server doesn't fill the ~64 KB pipe buffer and hang.
  Reconnect backoff has full jitter. Timeout in ``_send_request``
  forces a reconnect to prevent JSON-RPC framing corruption.
- **`mcp/state/async_dispatcher.py`** waits for dependencies BEFORE
  acquiring the concurrency semaphore - fixes a deadlock on chains
  longer than ``max_concurrent``.
- **`experts/task_planner.py`** parallel ``_run_step`` coroutines
  serialise through an ``asyncio.Lock`` on the shared session;
  ``ExpertChatSession`` is no longer concurrently mutated.
- **`a2a/server.py`** writer cleanup uses ``await writer.wait_closed()``.
- **`a2a/task_manager.py`** bounded eviction of terminal tasks.
- **`mcp/security/output_verification.py`** chain head primed from DB
  on init (was breaking chains on every restart).

### CLI
- **`deepr templates`** sanitises template name via ``sanitize_name``.
- **`deepr jobs cancel`** routes by ``job.provider``, not the global
  config default.
- **`deepr interactive`** maps model names to providers correctly
  (was routing Grok / Claude to ``gemini``).
- **`--cost-limit`** accepts ``FloatRange(min=0.0)``; **``--phases``**
  accepts ``IntRange(1, 10)``; **``--perspectives``** accepts
  ``IntRange(1, 12)`` - runaway-spend bypasses closed.
- **`deepr team`** uses ``web_search_preview`` for OpenAI providers
  (was using the unknown name ``web_search``).
- **`deepr search --keyword-only`** is now respected (precedence bug
  ``not keyword_only or True`` evaluated to ``True``).
- **`deepr costs limits`** now persists daily / monthly limits to
  ``cost_data.json`` and validates ``>= 0``.

### Round 4 - auto-mode, emitter, agent budgets, frontend safety
- **`research/auto_mode.py`** fallback model selection no longer crashes
  when the configured model is missing from the registry; falls back to
  a sane default.
- **`observability/metadata_emitter.py`** per-job temporal tracker
  replaces the shared field - fixes the race where parallel jobs
  clobbered each other's elapsed-time accounting.
- **`agents/budget.py`** ``AgentBudget.check`` propagates parent
  remaining downward correctly when a worker spawns a sub-worker so
  bounded fan-out no longer over-spends its slice.
- **Frontend safety**: result-detail citation rendering no longer
  crashes on malformed URLs (``new URL`` wrapped in try/catch);
  budget sliders debounced (was firing mutations on every pixel drag);
  cost-intelligence utilisation handles zero-denominator division.

### Round 5 - cost gates, MCP stability, frontend a11y
- **LLM cost-safety gates** added to seven previously uncovered call
  sites that could otherwise drive unbounded spend on long inputs:
  ``experts/citation_validator``, ``gap_discovery``, ``conflict_resolver``,
  ``curriculum``, ``map_reduce`` (map + reduce), ``multi_pass``
  (extract/cross-ref/synthesise), ``synthesis`` (synthesize + extract),
  ``task_planner`` (decompose + synth), ``embedding_cache`` (per-doc +
  query).
- **`experts/skills/executor.py`** MCPClientProxy now drains stderr in a
  background task so a chatty MCP subprocess can't fill the pipe buffer
  and deadlock.
- **`experts/skills/definition.py`** trigger-regex compilation protected
  from ReDoS - pattern length capped at 256 chars, nested-quantifier
  backtracking patterns rejected.
- **`mcp/client/pool.py`** terminal ``ProgressEvent`` now emitted on
  tool completion (the ``_progress_notifier`` was stored but never
  triggered - subscribers saw zero events).
- **`storage/findings_store.py`** in-memory index mutations now guarded
  by ``threading.RLock``.
- **`cli/commands/research.py`** ``cancel`` merges nested
  ``asyncio.run()`` calls into a single event loop so lookup + cancel
  share the same loop.
- **Frontend a11y**: htmlFor/id pairing on settings + research-studio
  inputs; aria-label on search and slider widgets; aria-valuemin/max/now
  on cost-intelligence slider; responsive sidebar hiding
  (trace-explorer ``<lg``, expert-profile ``<md``).
- **Dead frontend code removed**: ``use-local-storage`` /
  ``use-media-query`` hooks, ``activity-feed`` /
  ``memory-indicator`` components.

### Documentation
- This file. CHANGELOG was empty for v2.10.3 (3 commits' worth of work
  had no release notes).
- ``--agentic`` flag references removed - flag doesn't exist; agentic
  is the default, ``--no-research`` disables.
- ``deploy/azure/README.md`` + ``deploy.sh`` corrected to ``functions/``
  (the ``function_app/`` directory was removed).
- MCP tool count: 16 -> 18 in ``README.md`` and ``mcp/README.md``.
- Test count: 4300+ -> 4341+ in ``README.md``, ``ROADMAP.md``,
  ``SECURITY.md``, ``docs/VISION.md``.
- Coverage threshold: 60% -> 75% in ``CONTRIBUTING.md`` and ``ROADMAP.md``.

---

## [2.10.2] - 2026-05-13

Security and hardening patch. No breaking changes for default operation;
adds explicit opt-out flags for previously implicit unsafe behavior.

### Security
- **Web dashboard refuses unsafe Werkzeug binds.** `python -m deepr.web.app`
  now refuses to start the Werkzeug development server on any non-loopback
  host, drops `allow_unsafe_werkzeug=True`, and requires either
  `DEEPR_API_KEY` or `DEEPR_ALLOW_PUBLIC_BIND=1` to bind beyond `127.0.0.1`.
- **MCP confirmation gate enforced.** Tools that require confirmation in
  the current research mode now return `CONFIRMATION_REQUIRED` instead of
  being dispatched silently. Callers must pass `arguments._approved=true`
  or set `DEEPR_MCP_AUTO_APPROVE=1` to opt back into the legacy
  log-and-continue behavior.
- **MCP tool allowlist covers the real surface.** Registered
  `deepr_research`, `deepr_agentic_research`, `deepr_cancel_job`,
  `deepr_expert_manifest`, `deepr_rank_gaps`, `deepr_query_expert`, and
  six read-only Deepr tools with explicit categories so allowlist
  decisions reflect the actual exposed tools instead of treating each as
  "unknown".
- **Bearer-token compare handles non-ASCII headers.** Both
  `deepr/api/app.py` and `deepr/web/app.py` now catch the `TypeError`
  that `hmac.compare_digest` raises for non-ASCII `str` inputs and
  return `401 Unauthorized` instead of letting it escape into the
  generic 500 handler.
- **`POST /api/experts` validates string fields.** `description` and
  `domain` must be strings and are truncated to 1000/200 characters,
  preventing persisted objects/arrays from tripping the React Expert
  Hub error boundary across all clients.
- **`POST /api/jobs` (modular API) enforces guards before provider call.**
  Added 1 MB body cap, 50K prompt-length cap, model allowlist, and
  pre-submit `CostController.check_cost_limit()` check.
- **`/api/demo/clear` gated behind `DEEPR_DEMO=1`** plus an explicit
  `{"confirm": "DELETE_ALL_DATA"}` body. Returns 403/400 otherwise.
- **`/api/benchmarks/estimate` cannot fan out subprocesses.** Per-route
  6/min rate limit, module-level execution lock, and a 2-minute
  per-(tier, quick, no_judge) result cache so concurrent estimates
  serialize on a single Python child.
- **Portrait endpoint records cost and is rate-limited.** Cooldown +
  provider allowlist already shipped; v2.10.2 adds a 5/hour route
  limiter and writes generated portraits to the canonical cost ledger
  via `CostSafetyManager.record_cost`.
- **Citation-validation GET caches results.** Per-expert mtime-keyed
  10-minute TTL cache prevents dashboard polling from re-fanning out
  paid LLM validation batches.
- **AWS worker reads cancellation from DynamoDB.** Worker now consults
  the API's `JobsTable` instead of an S3 `metadata.json` the API never
  creates; status/cost/completion updates flow back via `UpdateItem`,
  and reports are written under `results/{job_id}/report.md` so the API
  `get_result` endpoint can serve them.
- **Grok multi-agent budget pre-flight.** `AgentBudget.check()` runs
  before each worker chat-completion call and synthesis is skipped when
  the operation budget has been exhausted.
- **Removed dead `deepr/api/routes/` submodule.** The never-imported
  modular routes (job/result/cost/config blueprints) shipped with stale
  `check_job_limit`/`to_dict()` calls and would have been an
  unauthenticated provider-spend surface if wired in.

### Changed
- **GPT-5.2 chat sessions cost at registry rates.** `ExpertChatSession`
  now computes token cost via a `_chat_token_cost(usage, model)` helper
  that pulls input/output prices from the model registry instead of
  hard-coding the legacy GPT-5 $1.25/$10 per-1M rates. GPT-5.2 sessions
  accumulate at the correct $1.75/$14 per-1M.
- **Gemini Deep Research priced from the registry.** `gemini-deep-research`
  and `deep-research` aliases now resolve to
  `deep-research-pro-preview-12-2025` ($2.50/job) in both
  `get_cost_estimate()` and `MODEL_COST_ESTIMATES`, so orchestrator and
  MCP budget guards no longer approve $1+ jobs against the $0.20
  unknown-model default.
- **Gemini 3.x Pro tiered pricing.** `_calculate_cost` applies the 2x
  multiplier for prompts above 200K input tokens; `get_cost_estimate()`
  accepts an optional `input_tokens` hint so pre-flight budget checks
  reflect the tier.
- **Consensus engine Gemini cost.** Bumped provider budget estimate to
  $0.20 (Gemini 3.1 Pro Preview base) and replaced the flat $0.05
  placeholder with token-accurate cost from `usage_metadata` including
  the tiered multiplier.
- `CostDashboard.record` and buffered cost recording now emit canonical
  ledger events.
- `DEEPR_COST_TRACKING_STRICT=1` enables fail-fast behavior when ledger
  writes fail in cost dashboard/safety paths.

### Added
- Canonical append-only cost ledger at `data/costs/cost_ledger.jsonl`
  with idempotency-key support (`deepr/observability/cost_ledger.py`).
- `deepr costs doctor` command for zero-cost tracker integrity checks
  (ledger writable + drift vs dashboard totals).
- Queue cost persistence records positive cost deltas with idempotency
  metadata to avoid duplicate attribution.
- `CostSafetyManager.record_cost` writes canonical ledger events for
  non-queue spend paths (used by the portrait endpoint).
- Rich animated ASCII startup banner with cross-platform fallbacks
  (compact/narrow terminals, legacy Windows, non-UTF output).
- Startup banner env controls: `DEEPR_BANNER_MODE=off|static|light|full`
  and `DEEPR_BANNER_DURATION=<seconds>`.

---
## [2.9.1] - 2026-02-16

### Added
- `deepr web` CLI command to start the web dashboard (replaces `python deepr/web/app.py`)
  - `--host`, `--port` / `-p`, `--debug` options
  - Graceful error if web dependencies are not installed

### Changed
- Documentation updated to use `deepr web` instead of `python deepr/web/app.py`

---

## [2.9.0] - 2026-02-16

### Added

**Agentic Expert Chat**
- Streaming expert chat over WebSocket (Socket.IO) with real-time token delivery, tool call visibility, and follow-up suggestions
- 27 slash commands organized by category (Mode, Session, Reasoning, Control, Management, Utility) with `/` prefix in web and `\` prefix in CLI
- Command registry (`deepr/experts/commands.py`) with shared parsing for CLI and web, alias resolution, and category grouping
- 4 chat modes: ASK (quick answers, KB-only tools), RESEARCH (default, all tools), ADVISE (consulting-style structured recommendations), FOCUS (always-on chain-of-thought reasoning)
- Mode switching via `/ask`, `/research`, `/advise`, `/focus` commands; mode badge displayed in chat header
- Visible reasoning: ThoughtStream callbacks pipe real-time thinking steps to frontend via `chat_thought` WebSocket events; collapsible ThinkingPanel shows planning, search, evidence, and decision steps with confidence indicators
- Context compaction: `/compact` summarizes earlier messages while preserving recent context, enabling longer sessions without token budget exhaustion; auto-suggest banner after 30+ messages or 80K+ estimated tokens
- Human-in-the-loop approval flows: `ApprovalManager` with three tiers (auto-approve, notify, confirm) based on operation cost and budget; inline confirmation dialog in chat for expensive operations
- Expert council: `/council` command queries multiple experts in parallel on cross-domain questions, synthesizes agreements and disagreements; also available as `POST /api/experts/council` REST endpoint
- Hierarchical task decomposition: `/plan` command breaks complex queries into subtasks with dependency graph, executes independent subtasks in parallel with live progress per step
- Memory commands: `/remember` pins facts to session, `/forget` removes them, `/memories` lists all; pinned memories included in system prompt
- Session management: `/clear` resets chat, `/new` starts fresh session, `/save` and `/load` for named sessions, `/export` to markdown or JSON
- Reasoning commands: `/trace` shows full reasoning chain, `/why` explains last decision, `/decisions` lists all decisions, `/thinking on/off` toggles verbose reasoning display
- Control commands: `/model` switches model, `/tools` lists available tools, `/effort` adjusts reasoning depth, `/budget` shows remaining budget, `/status` shows session stats
- Conversations API: `GET/POST /api/experts/<name>/conversations` for listing and loading past chat sessions
- Expert portrait generation: AI-generated SVG portraits based on expert domain and description, cached per expert, displayed in profile header
- Web slash command autocomplete: floating menu triggered by `/` in chat input, grouped by category, keyboard navigable
- Frontend chat components: `ThinkingPanel`, `ConfirmDialog`, `CompactBanner`, `PlanDisplay`, `MemoryIndicator`, `SlashCommandMenu`, `MessageActions`, `ToolCallBlock`

**Expert Skills System**
- Domain-specific capability packages that give experts unique tools and reasoning
- `SkillDefinition` format: `skill.yaml` manifest + `prompt.md` overlay + Python/MCP tools
- Three-tier storage: built-in (`deepr/skills/`), user global (`~/.deepr/skills/`), expert-local (`data/experts/{name}/skills/`)
- `SkillManager`: discovery across all tiers, keyword/regex trigger matching, domain-based suggestion
- `SkillExecutor`: Python tool execution via importlib, MCP bridging via JSON-RPC stdio proxy
- Progressive disclosure in expert chat: skill summaries always in system prompt, full prompt loaded only on activation
- Tool namespacing (`skill_name__tool_name`) prevents conflicts across skills
- Budget tracking per skill with cost tier estimates (free/low/medium/high)
- Profile schema migration v2->v3 adding `installed_skills` field (backward compatible)
- 4 built-in skills shipping in `deepr/skills/`:
  - `web-search-enhanced`: structured data extraction from research text
  - `code-analysis`: dependency audit + cyclomatic complexity analysis
  - `financial-data`: financial ratio calculations (P/E, P/B, debt-to-equity, ROE, margins)
  - `data-visualization`: markdown table generation + ASCII bar charts
- CLI: `deepr skill list/install/remove/create/info` command group
- CLI: `deepr expert run-skill` for direct tool execution
- Web API: `GET/POST/DELETE /api/experts/<name>/skills/<skill>`, `GET /api/skills`
- MCP: `deepr_list_skills` and `deepr_install_skill` tools
- Frontend: Skills tab (6th tab) in Expert Profile with install/remove buttons
- 124 new unit tests for skills definition, manager, and executor

**Expert Intelligence**
- Multi-provider consensus gap-filling (`--consensus` flag)
- Semantic citation validation (`SupportClass` enum, `--validate-citations` flag)
- Multi-pass gap-filling pipeline (`--deep` flag)
- Automated gap discovery via claim clustering (`deepr expert discover-gaps`)
- Conflict resolution agent with multi-provider adjudication (`deepr expert resolve-conflicts`)

### Changed
- Shared constants module (`deepr/experts/constants.py`) centralizes model names, tool identifiers, and budget fractions across council, task planner, command handlers, and WebSocket events
- `_run_in_thread()` helper in WebSocket events replaces duplicated asyncio event loop boilerplate
- Frontend: extracted reusable `SkillCard` and `EmptyState` components, reducing expert-profile.tsx bundle by 1.5KB
- Frontend: replaced 4 inline empty state patterns and 2 inline skill card renderings with shared components

### Fixed
- Removed unused imports `AppConfig` and `create_provider` in `experts.py` discover-gaps command
- Removed unused import `KnowledgeSynthesizer` and unused variable `do_validate` in `app.py` fill-gaps endpoint
- ThinkingPanel showed "Thought for " with empty duration when timestamps were identical (now shows "<1s")
- Compact toast showed "undefined messages" when backend omitted count (added fallback)
- Chat auto-scroll: `userScrolledRef` was never set to true (added `onScroll` handler)
- Duplicate React keys in active tool call list (key now includes `startedAt` timestamp)
- Chat mode was not sent to backend `startChat()` (added mode parameter to WebSocket emit)
- Unsafe `(data as any).mode` cast in chat complete handler replaced with proper typed field
- Dead `setChatInput(fu)` in follow-up handler removed (was immediately overwritten)
- Clipboard copy in message actions now has try/catch for environments where `navigator.clipboard` is unavailable
- Confirm dialog cost display uses `formatCurrency()` for consistent formatting
- Council synthesis missing newline separators between expert perspectives
- Task planner result truncation was slicing a list instead of truncating the joined string
- Removed unused `_PROVIDERS` constant in portraits module
- Removed redundant alias entries in command handlers (registry already resolves aliases)
- Moved lazy imports (`uuid`, `os`, `AsyncOpenAI`) to top level in approval and council modules

---

## [2.8.1] - 2026-02-14

### Added

**Models & Benchmarks Page**
- New web page (`/models`) with model registry browser showing all registered models grouped by provider
- Benchmark results viewer with quality rankings by tier (chat/news/research), quality bar charts, and per-task-type radar charts
- Run benchmarks from the UI with tier, quick/full, judge toggle, and budget controls
- Cost estimation (dry-run) before starting a benchmark run
- Benchmark history file selector to load and compare different runs
- Routing configuration display showing current auto-mode preferences
- Provider key status indicators (configured vs not set)
- Backend APIs: `GET /api/benchmarks`, `GET /api/benchmarks/latest`, `GET /api/benchmarks/<filename>`, `POST /api/benchmarks/start`, `POST /api/benchmarks/estimate`, `GET /api/benchmarks/status`, `GET /api/benchmarks/routing-preferences`
- Model registry API: `GET /api/registry`

**Help Page**
- New web page (`/help`) with API key setup guide linking to all provider consoles
- CLI quick reference with common commands
- Model tier explanations (research, news, chat) with strengths and cost guidance
- "When to use Deepr" section comparing against single-vendor tools
- Free tier callouts for providers that offer free API access

**Demo Data Endpoint**
- `POST /api/demo/load` backend endpoint that creates sample experts and research jobs
- "Load Demo Data" button in Settings page Environment section
- Populates the UI with sample data for exploring the dashboard without a running research pipeline

**UX Improvements**
- Cost Intelligence accuracy disclaimer banner (costs are Deepr-internal estimates, check provider billing consoles)
- Standardized error states across all 10+ pages: muted icon, "Unable to load [thing]", consistent backend-down messaging, retry buttons
- Loading skeleton on Cost Intelligence page (was showing $0 values during load)
- Expert Profile tabs overflow scroll on mobile (5 tabs: Chat, Claims, Gaps, Decisions, History)
- Overview empty state no longer references CLI commands - links to web-native budget controls instead
- Expert Hub error state copy improvement
- `deepr config set` now supports CLI UX aliases:
  - `cli.animations` -> `DEEPR_ANIMATIONS` (`off|light|full`)
  - `cli.branding` -> `DEEPR_BRANDING` (`off|on|auto`)
  - Unknown `cli.*` keys now fail with explicit validation errors

### Fixed
- Removed dead code: `api/activity.ts`, `api/traces.ts`, `components/shared/stat-card.tsx` (never imported)
- Added `p-6` padding to Help page wrapper (missing from all other pages' pattern)
- Export dropdown in Result Detail now closes on Escape key press
- "Submit Research" -> "New Research" button text consistency in Results Library
- Unsafe type assertion in Expert Profile history query replaced with proper `ExpertHistoryEvent` interface
- Gemini provider import hardening:
  - provider initialization now degrades safely when `google-genai` is present but incompatible
  - clear runtime errors are retained for unavailable Gemini client operations
  - prevents unrelated command/test breakage from optional SDK import failures

**Background Job Polling + WebSocket Push**
- Flask-SocketIO initialization with `cors_allowed_origins="*"` and threading async mode
- Background poller thread that checks PROCESSING jobs every 15 seconds via provider API
- WebSocket events: `job_created` on submit, `job_completed`/`job_failed` on poller detection
- `to_dict()` method on `ResearchJob` dataclass (enum, datetime, Path serialization)
- `POST /api/jobs/cleanup-stale` endpoint to mark stuck/orphaned jobs as failed
- `socketio.run()` replaces `app.run()` for WebSocket support
- Frontend already handled all events via `use-websocket.ts` - now actually connected

**Web Dashboard UX Overhaul**
- Skeleton loading states: `CardGridSkeleton`, `DetailSkeleton`, `FormSkeleton`, `DashboardSkeleton` replacing all spinner patterns
- Honest progress phases: replaced fake time-based 6-phase progress with 3 status-based phases (Queued/Processing/Complete)
- Standardized all form controls to shadcn/ui components (Input, Select, Button) across research-studio, expert-hub, results-library, expert-profile
- Copy-to-clipboard button on result-detail page with toast feedback
- Cmd+Enter / Ctrl+Enter keyboard shortcut to submit research from textarea
- Drag-and-drop file upload on research studio with visual feedback and file type filtering
- Pagination on results library (12 per page, page controls, total count)
- Mobile hamburger navigation via Sheet component (sidebar hidden on small screens)
- FOUC prevention: critical CSS inlined in index.html
- Skip-to-content link for keyboard/screen-reader accessibility
- Settings page: Environment info card showing provider, queue, storage, API key status
- Research Live completed state: enriched with prompt text, 4-stat grid (cost, tokens, completed date, model), content preview with markdown stripping

### Fixed
- Timezone naive/aware datetime comparison errors across 10+ locations in app.py (`_ensure_utc()` helper)
- JSX unicode escape `\u21B5` rendering as literal text in keyboard hint (moved to JS expression)
- Flask serving stale asset hashes when restarted before rebuild
- Results API sort crashing on naive datetime comparison
- Activity feed sort crashing on naive datetime comparison

---

## [2.8.0] - 2026-02-04

### Added

**Provider Intelligence (5.1, 5.3)**
- Latency percentiles (p50, p95, p99) in `ProviderMetrics` for performance analysis
- Success rate tracking by task type (research, chat, synthesis, planning)
- `deepr providers benchmark --history` command to view historical benchmark data
- `deepr providers benchmark --json` for machine-readable output
- Exploration vs exploitation in provider routing (10% exploration rate, configurable)
- Auto-disable failing providers (>50% failure rate, 1hr cooldown)
- `deepr providers status` shows auto-disabled providers with cooldown info

**Advanced Context (6.4, 6.5)**
- Temporal knowledge tracking wired into `ResearchOrchestrator`
- `--temporal` flag in `deepr research trace` shows findings/hypothesis timeline
- `--lineage` flag in `deepr research trace` shows context flow visualization (tree view)
- Context chaining via `ContextChainer` for phase-to-phase handoff
- Temporal data export in trace files

**Web Dashboard Overhaul**
- Rebuilt frontend with React 18, Vite, Tailwind CSS 3.4, and Radix UI (shadcn/ui pattern) component library
- 10 pages with code-split lazy loading via React.lazy and Suspense
- New pages: Overview (activity feed, system health), Research Studio (mode selector, model picker), Research Live (WebSocket progress), Result Detail (markdown viewer, citation sidebar, export), Expert Hub (list, stats, knowledge gaps), Expert Profile (chat, gaps, history), Cost Intelligence (charts, budget sliders, anomaly detection), Trace Explorer (execution spans, timing, cost)
- WebSocket integration for real-time job status updates (Socket.io client connected in AppShell)
- Command palette (Ctrl+K) for quick navigation across all pages
- Light/dark/system theme support via Zustand store
- Toast notifications via Sonner for all user-facing actions
- Recharts for cost trends, model breakdown, and utilization charts
- Fixed: division by zero in cost utilization calculations
- Fixed: unsafe URL parsing in citation display
- Fixed: budget sliders firing mutations on every pixel drag (debounced)
- Fixed: expert profile "Research this" button was not wired
- Fixed: research studio mode selector was ignored in submit payload
- Fixed: citation sidebar invisible on mobile viewports
- Removed dead code: unused type files, legacy pages, stale constants, unused components

**Expert System**
- `deepr expert plan` command to preview a learning curriculum without creating an expert or spending money
- Outputs as Rich table (default), JSON (`--json`), CSV (`--csv`), or prompts only (`-q`)
- Supports `--budget`, `--topics`, and `--no-discovery` options

**Expert & Decision Formalization (Phase 5)**
- Canonical types in `core/contracts.py`: `Source`, `Claim`, `Gap`, `DecisionRecord`, `ExpertManifest` with full serialization (`to_dict()`/`from_dict()`)
- `TrustClass` enum (primary, secondary, tertiary, self_generated) and `DecisionType` enum (routing, stop, pivot, budget, belief_revision, gap_fill, conflict_resolution, source_selection)
- `gap_scorer.py` with EV/cost ranking: `score_gap()` and `rank_gaps()` for rational gap prioritization
- Adapter methods: `Belief.to_claim()`, `KnowledgeGap.to_gap()` on existing classes for backward compatibility
- `ExpertProfile.get_manifest()` composes claims, scored gaps, and decision records into a typed snapshot
- `ThoughtStream.record_decision()` creates structured `DecisionRecord` objects alongside existing thought logging
- `--explain` flag now shows decision table (type, decision, confidence, cost impact) in CLI
- Web: Expert Profile page gains Claims tab, Decisions tab, and scored Gaps tab with EV/cost badges
- Web: Trace Explorer gains collapsible decision sidebar for the current job
- Web API: `GET /api/experts/<name>/manifest`, `/claims`, `/decisions` endpoints
- MCP: `deepr_expert_manifest` and `deepr_rank_gaps` tools for agent consumption
- 69 new unit tests (contracts, gap scorer, adapters)

**Real-Time Progress (7.3)**
- `ResearchProgressTracker` for live progress updates during research
- `--progress` flag in `deepr research wait` shows phase tracking with progress bar
- Phase detection (queued -> initializing -> searching -> analyzing -> synthesizing -> finalizing)
- Partial results streaming when provider supports it
- Customizable poll intervals via `--poll-interval`

**Output Improvements (7.6)**
- `print_truncated()` utility for long output with "use --full to see all"
- `make_hyperlink()` and `print_report_link()` for clickable links in supported terminals

### Changed

- `ProviderMetrics.record_success()` and `record_failure()` now accept optional `task_type` parameter
- `AutonomousProviderRouter.record_result()` now accepts optional `task_type` parameter
- `AutonomousProviderRouter.select_provider()` now filters auto-disabled providers and adds exploration
- `get_status()` includes latency percentiles and task type stats per provider
- Enhanced providers CLI with historical data display and JSON export
- `MetadataEmitter.save_trace()` now includes temporal knowledge data when tracker is set
- Removed deprecated `run single` and `run campaign` commands (use `research` instead)

---

## [2.7.0] - 2026-02-04

### Added

**Context Discovery (6.1-6.3)**
- `deepr search query "topic"` command with semantic + keyword search across prior research
- `deepr search index` to index reports with embeddings (text-embedding-3-small)
- `deepr search stats` to view index statistics
- Automatic related research detection on `deepr research submit`
- `--context <job-id>` flag to include prior research as context
- `--no-context-discovery` flag to skip automatic detection
- Stale context warnings (>30 days old)
- Context truncation for token budget management
- Job ID prefix matching (can use `--context abc123` instead of full UUID)

**Observability Improvements (4.2, 4.4, 4.5)**
- Instrumented `core/research.py` with spans for submit, completion, cancel operations
- Instrumented `experts/chat.py` with spans for tool calls and message handling
- Cost attribution per span with token counts
- ThoughtStream decision summary generation (`generate_decision_summary()`, `get_why_summary()`)
- Research quality metrics: `EntropyStoppingCriteria`, `InformationGainTracker`, `QualityMetrics`
- Temporal knowledge tracking with `TemporalKnowledgeTracker`

**Code Quality**
- Configuration consolidation: single `Settings` class in `core/settings.py`
- ExpertProfile refactoring with composed managers (`budget_manager.py`, `activity_tracker.py`)
- 300+ new tests (3100+ total)

### Changed

- Interactive mode (`deepr` with no args) now shows model picker with cost estimates
- Improved test stability with faster hypothesis strategies

### Fixed

- Flaky hypothesis test `test_episode_tags_preserved` (42+ second generation time)
- Windows console Unicode encoding for ThoughtStream summaries

---

## [2.6.0] - 2026-02-03

### Added

**Documentation Overhaul**
- Rewrote README to better communicate value proposition for enterprise users (cloud architects, CIOs)
- Added "MCP + Skills" section highlighting research infrastructure for AI agents
- New workflow example: Claude Code -> query expert -> fill knowledge gaps -> continue with accurate info
- Emphasized expert system differentiation: self-aware, self-improving, persistent, portable
- Enterprise-focused examples: competitive intelligence, due diligence at scale, institutional knowledge retention
- Updated decision table and "What You Can Do" section with AI agent capabilities first

**CLI Trace Flags (4.1)**
- `--explain` flag on `deepr research` and `deepr run focus` shows task hierarchy with model/cost reasoning
- `--timeline` flag renders Rich table with offset, task, status, duration, cost per phase
- `--full-trace` flag dumps complete trace JSON to `data/traces/{job_id}_trace.json`
- `TraceFlags` dataclass wired through CLI command decorators, backward compatible

**Output Modes (7.1)**
- `OutputMode` enum: MINIMAL (default), VERBOSE, JSON, QUIET
- `OutputContext` and `OutputFormatter` for consistent output across commands
- `@output_options` decorator adds `--verbose`, `--json`, `--quiet` to commands
- Conflicting flags rejected with clear error messages

**Gemini Deep Research Agent (5.4)**
- Native Gemini Deep Research support via Google Interactions API (`client.interactions.create()`)
- Dual-mode `GeminiProvider`: deep research agent for async research, `generate_content` for regular queries
- Model detection routes `deep-research` models to Interactions API automatically
- File Search Store integration for document grounding (`client.file_search_stores.create()`)
- Citation URL resolution for Google grounding redirect URLs
- Adaptive polling intervals: 5s (first 60s), 10s (60-300s), 20s (300s+)
- Experimental API warning suppression for stable operation
- Added `gemini/deep-research` to model capabilities registry
- 19 new tests covering deep research submission, status polling, file stores, citations, and adaptive polling

**Auto-Fallback on Provider Failures (5.2)**
- `AutonomousProviderRouter` wired into `_run_single()` in `cli/commands/run.py`
- Retry with fallback: timeout retries once then falls back, rate limit falls back immediately, auth error skips provider
- Max 3 fallback attempts before failure
- `_classify_provider_error()` bridges provider errors to core error hierarchy
- Vector store graceful degradation when falling back to non-OpenAI providers
- Fallback events emitted to trace and shown in `--explain` output
- `--no-fallback` flag on `focus`, `single`, `docs`, `run_alias`, `research` commands

**Cost Attribution Dashboard (4.3)**
- `deepr costs breakdown --period` flag (today, week, month, all) replaces `--days`
- `deepr costs timeline` command with ASCII bar chart, anomaly detection (>2x average), `--weekly` aggregation
- `deepr costs expert "Name"` subcommand shows per-expert cost breakdown, budget utilization, per-operation costs
- `CostAggregator.get_entries_by_expert()` and `get_expert_breakdown()` helpers
- Cost metadata (`total_cost`, `cost_by_model`) stored in `reports/{job_id}/metadata.json`

**Docker and Deployment**
- Dockerfile with Python 3.11-slim, non-root user (UID 1000), healthcheck
- `.dockerignore` reducing build context from 168MB to ~2MB
- `docker-compose.yml` with bridge network, resource limits (512MB, 1 CPU)

**Cloud Deployment Templates (10.1)**
- AWS SAM/CloudFormation template (`deploy/aws/`) with Lambda API, SQS queue, Fargate worker, DynamoDB, S3
- Azure Bicep template (`deploy/azure/`) with Functions, Queue Storage, Container Apps, Cosmos DB, Blob Storage
- GCP Terraform template (`deploy/gcp/`) with Cloud Functions, Pub/Sub, Cloud Run, Firestore, Cloud Storage
- Shared API library (`deploy/shared/deepr_api_common/`) with validation, security headers, response utilities
- API key authentication via Authorization Bearer token and X-Api-Key header
- CORS preflight OPTIONS handling on all endpoints
- Security headers (HSTS, X-Frame-Options, X-Content-Type-Options, Cache-Control)
- 90-day TTL on job documents for automatic cleanup (DynamoDB, Firestore, Cosmos DB)
- Input validation with sanitization (prompt length, model validation, UUID format)
- Detailed deployment documentation in `deploy/README.md`

**CI and Code Quality Tooling**
- GitHub Actions CI workflow: lint (ruff) + unit tests on push to `main` and PRs, Python 3.11/3.12 matrix
- `.pre-commit-config.yaml` with ruff (lint+format), trailing-whitespace, end-of-file-fixer, check-yaml, check-added-large-files, debug-statements
- `[tool.coverage]` in `pyproject.toml`: source/omit config, 60% minimum threshold, show_missing
- `[tool.ruff]` configuration in `pyproject.toml`
- `CONTRIBUTING.md` with setup, dev workflow, code style, testing, and guidelines
- CI enforces coverage minimum (`--cov-fail-under=60`) via `pytest-cov`
- `pytest-cov` added to `[project.optional-dependencies] dev`

### Fixed
- Fixed `pyproject.toml` URLs pointing to wrong GitHub organization
- Moved `test_conversation_memory.py` from unit to integration tests (was loading 4.3GB knowledge graph)
- Fixed model registry tests referencing `gpt-5` instead of `gpt-5.2`
- Fixed staleness urgency test expecting wrong value for missing cutoff date
- Fixed skill frontmatter token count test (limit bumped from 200 to 300 after metadata growth)
- Fixed flaky Hypothesis test `test_negation_detected_as_contradiction` (negation words in generated inputs + deadline exceeded on cold init)
- Fixed flaky Hypothesis test `test_normalize_produces_absolute_path` (drive-relative paths like `H:0` misidentified as absolute on Windows)

### Changed
- Test suite grew from 1300 to 2820+ tests
- Unified all version strings to 2.6.0 across package, CLI, API, and user-agent
- Replaced 47 `print()` calls in 13 library modules with structured `logging` (lazy `%s` formatting)
- Consolidated model pricing into single registry source of truth (`deepr/providers/registry.py`); removed hardcoded pricing from `base.py`, `research.py`, and provider modules
- Tightened exception handling in core, providers, and MCP server (bare `except Exception` replaced with `openai.OpenAIError`, `GenaiAPIError`, `DeeprError`, `OSError`, etc.)
- Tightened exception handling in storage and services: `storage/local.py` (5 catches -> `OSError`), `storage/blob.py` (7 catches -> `AzureError`), `core/jobs.py` (4 catches -> `json.JSONDecodeError`/`KeyError`/`TypeError`/`ValueError`), `utils/scrape/fetcher.py` (1 catch -> `requests.RequestException`/`json.JSONDecodeError`/`KeyError`/`ValueError`)
- Split monolithic `cli/commands/semantic.py` (3,318 lines) into `cli/commands/semantic/` package: `research.py` (research/learn/team/check commands), `artifacts.py` (make/agentic commands), `experts.py` (expert subcommands). Backward-compatible re-exports in `__init__.py`
- Removed `sys.path.insert()` hack in MCP server; uses standard package imports
- Removed 4 DEBUG `print()` statements left in production code (`semantic.py`)
- Fixed 3 bare `except:` catches with specific exception types (`prep.py`, `web/app.py`)
- Single-sourced version string: 5 modules now import `__version__` from `deepr/__init__.py` instead of hardcoding
- Replaced last `sys.path.insert()` in MCP server (skills loading) with `importlib.util.spec_from_file_location()`
- Converted remaining `print()` in `formatting/normalize.py` and `formatting/converters.py` to structured logging
- Dockerfile uses `pip install --no-cache-dir .` instead of editable install

- Removed redundant `black` from pre-commit hooks (ruff-format covers formatting) and `[tool.black]` from `pyproject.toml`
- Replaced 10 stub comments in API routes with explanatory comments noting CLI-managed features
- Cleaned up API route stubs in `config.py`, `jobs.py`, `cost.py`, `results.py`

### Removed
- Deleted dead legacy CLI module (`deepr/cli.py`, 350 lines) shadowed by `deepr/cli/` package
- Deleted `setup.py` (fully redundant with `pyproject.toml`)

## [2.5.0] - 2026-01-15

### Added

**MCP Advanced Patterns Implementation**
- Added Dynamic Tool Discovery with BM25/vector search in `deepr/mcp/search/registry.py`
- Added Resource Subscriptions for event-driven async monitoring in `deepr/mcp/state/subscriptions.py`
- Added Human-in-the-Loop Elicitation for cost governance in `deepr/mcp/state/elicitation.py`
- Added Sandboxed Execution for isolated research contexts in `deepr/mcp/state/sandbox.py`
- Added JobManager for background task coordination in `deepr/mcp/state/job_manager.py`
- Added ResourceHandler for MCP resource protocol in `deepr/mcp/state/resource_handler.py`
- Added ExpertResources for expert profile/beliefs/gaps resources in `deepr/mcp/state/expert_resources.py`

**Transport Layer**
- Added Stdio transport for local process communication in `deepr/mcp/transport/stdio.py`
- Added Streamable HTTP transport for cloud deployment in `deepr/mcp/transport/http.py`
- StdioTransport ensures research data never leaves local process tree
- StreamingHttpTransport supports SSE for server-to-client notifications
- HttpClient for connecting to remote MCP servers

**Agent Trajectory Evaluation**
- Added TrajectoryMetrics for tracking agent performance in `deepr/mcp/evaluation/metrics.py`
- Tracks trajectory efficiency (steps vs optimal golden path)
- Tracks citation accuracy (beliefs with cited sources)
- Tracks hallucination rate (invented parameters not in schema)
- Tracks context economy (tokens per task)
- MetricsTracker for aggregating metrics across sessions

**MCP Server Architecture**
- Job pattern for async research: `deepr_research()` returns immediately, poll with `deepr_check_status()`
- SQLite persistence for job state across server restarts
- Reports exposed as MCP Resources (`deepr://reports/{job_id}/final.md`, `summary.json`, etc.)
- Progress notifications via subscription manager
- Structured error responses with `ToolError` dataclass (error_code, retry_hint, fallback_suggestion)
- Trace ID propagation for end-to-end debugging

**Claude Skill Infrastructure**
- Created `skills/deepr-research/` directory following Claude Skill conventions
- Added SKILL.md with activation keywords and progressive disclosure
- Added reference documents for research modes, expert system, cost guidance, prompt patterns, troubleshooting, and MCP patterns
- Added scripts for research decision classification and result formatting
- Added templates for research report output
- LLM-optimized tool descriptions with usage hints, negative guidance, example invocations
- Prompt primitives: `deep_research_task`, `expert_consultation`, `comparative_analysis`
- Install scripts (`install.sh`, `install.ps1`) with env var checking
- `deepr_status` health check tool

**Security Hardening**
- SSRF protection: blocks requests to private/internal IPs, optional domain allowlist
- Path traversal protection via `PathValidator` in sandbox module
- MCP Sampling primitives for human-in-the-loop (`SamplingRequest`, `SamplingResponse`)

**Multi-Runtime Configuration**
- Config templates for OpenClaw, Claude Desktop, Cursor, VS Code
- Docker variant config with volume mounts
- Per-runtime setup guides in `mcp/README.md`

**Claude-Specific Optimizations**
- Chain of Thought guidance prepended to research tool descriptions
- Lazy loading for large reports (summary + resource URI, configurable threshold)

**Elicitation System**
- ElicitationHandler for structured user input requests via JSON-RPC
- BudgetDecision enum with APPROVE_OVERRIDE, OPTIMIZE_FOR_COST, ABORT options
- CostOptimizer for dynamic model switching when optimizing for cost
- Budget limit triggers that pause jobs and request user decisions
- JSON Schema support for structured elicitation responses

**Sandbox System**
- SandboxManager for isolated execution contexts
- PathValidator with path traversal attack prevention
- SandboxConfig for configurable isolation settings
- Filesystem isolation with strict working directory enforcement
- Report synthesis and merge for extracting results from sandboxed contexts

**Test Coverage**
- 302 tests passing across MCP and skill modules
- 34 tests for transport layer (stdio and HTTP)
- 34 tests for trajectory metrics
- 37 tests for elicitation module
- 36 tests for sandbox module
- Property-based tests using Hypothesis for core skill logic

## [2.3.0] - 2025-11-15

### Added

**Always-On Prompt Refinement**
- Added `DEEPR_AUTO_REFINE` configuration option in .env
- When enabled, automatically applies prompt refinement to all research submissions
- No need to specify `--refine-prompt` flag each time
- Provides seamless best practices for all queries

**Campaign Pause/Resume Controls**
- Added `deepr prep pause` command to pause active research campaigns
- Added `deepr prep resume` command to resume paused campaigns
- Execute command now checks pause status before running
- Enables mid-campaign intervention for human oversight
- Supports both specific plan IDs and most recent campaign

**Persistent Vector Store Management**
- Added `deepr vector create` command to create reusable vector stores
- Added `deepr vector list` command to list all vector stores
- Added `deepr vector info` command to show vector store details
- Added `deepr vector delete` command to remove vector stores
- Added `--vector-store` flag to `deepr research submit` for reusing existing stores
- Vector stores can be looked up by ID or name
- Enables document indexing once, reuse across multiple research jobs

**Batch Job Download and Queue Sync**
- Added `--all` flag to `deepr research get` for downloading all completed jobs
- Added `deepr queue sync` command to update all job statuses without downloading
- Automatically checks provider for all pending jobs and downloads completed ones
- Useful for batch processing after submitting multiple research jobs
- Queue sync updates local status to match provider without downloading results

**Enhanced Cost Management**
- Added `--period` flag to `deepr cost summary` (today, week, month, all)
- Cost breakdown by model showing per-model spending and job counts
- Budget tracking with percentage of daily/monthly limits
- Improved statistics with total jobs, completed count, and averages

**Research Export**
- Added `deepr research export` command for exporting in multiple formats
- Supports markdown, txt, json, and html export formats
- Automatic output path generation or custom output location
- Includes job metadata, content, and usage statistics in exports

**Build and Installation**
- Added pyproject.toml for modern Python packaging
- Created INSTALL.md with platform-specific instructions
- Added install scripts for Linux/macOS (install.sh) and Windows (install.bat)
- Added Makefile for common development tasks
- Added build scripts (build.bat for Windows)
- Updated setup.py to version 2.3.0
- Console script entry point enables `deepr` command globally

**Configuration Management**
- Added `deepr config validate` command to check configuration and API connectivity
- Added `deepr config show` command to display current settings (sanitized)
- Added `deepr config set` command to update configuration values
- Validates API keys, directories, and budget limits
- Tests provider connectivity during validation

**Analytics and Insights**
- Added `deepr analytics report` command for usage analytics
- Success rates, model performance, cost analysis by time period
- Added `deepr analytics trends` showing daily job counts and costs
- Added `deepr analytics failures` for failure pattern analysis
- Identifies most cost-effective models and provides recommendations

**Prompt Templates**
- Added `deepr templates save` to save reusable prompts with placeholders
- Added `deepr templates list` to view all saved templates
- Added `deepr templates show` to display template details
- Added `deepr templates delete` to remove templates
- Added `deepr templates use` to submit research using templates
- Tracks usage count for each template
- Supports placeholder substitution (e.g., {industry}, {region})

### Changed
- Execute command now prevents execution of paused campaigns
- Improved human-in-the-loop controls with pause/resume workflow
- Research submit command now supports both new file uploads and existing vector stores
- Simplified README Quick Start to focus on pip install workflow

## [2.2.0] - 2025-10-29

### Added

**File Upload & Vector Stores**
- Added `--files` / `-f` flag to `deepr research submit` for document upload
- Automatic vector store creation and indexing for semantic search
- Support for PDF, DOCX, TXT, MD, and code files
- Successfully tested with multi-document research workflows

**Automatic Prompt Refinement**
- Added `--refine-prompt` flag to optimize research queries automatically
- Uses GPT-5.2-mini to enhance prompts with temporal context and structure (~$0.001 per refinement)
- Automatically adds current date context ("As of October 2025...")
- Suggests structured deliverables and flags missing business context
- Provides before/after comparison of prompt improvements

**Ad-Hoc Result Retrieval**
- Added `deepr research get <job-id>` command for on-demand result downloads
- Check provider status and download results without continuous worker
- Perfect for daily check-ins, CI/CD integration, and casual usage
- Eliminates need for 24/7 worker process

**Detailed Cost Breakdowns**
- Added `--cost` flag to `deepr research result` command
- Shows comprehensive token usage breakdown (input/output/reasoning)
- Displays separate cost calculations for input and output tokens
- Includes model pricing information (per 1M tokens)
- Shows job metadata and prompt context

**Human-in-the-Loop Controls**
- Added `--review-before-execute` flag to `deepr prep plan` command
- Tasks start unapproved when flag is used, requiring explicit human approval
- Prevents autonomous execution without oversight
- Use `deepr prep review` to approve/reject tasks before execution

**Provider Resilience**
- Implemented retry logic with exponential backoff (3 attempts: 1s, 2s, 4s delays)
- Graceful degradation: automatically falls back from o3-deep-research to o4-mini-deep-research
- Handles rate limits, connection errors, and timeouts automatically
- Ensures research completes even if preferred model is unavailable

### Changed

**CLI Commands**
- Renamed `poll` to `get` for clearer intent (retrieve results)
- Improved command descriptions and help text across all commands
- Enhanced error messages with actionable guidance

**Documentation**
- Restructured README Quick Start with clear numbered steps
- Added prerequisites section (Python 3.9+, Node.js 16+)
- Added "Why Deepr?" value proposition with key differentiators
- Clarified target audience (researchers, analysts, product teams, developers, AI agents)
- Added cost warning and budget management guidance
- Updated all time/cost estimates to "Estimated: ~$X" format
- Added descriptive context before code example sections
- Fixed grammar issues ("becoming an expert", improved wording)
- Updated Multi-Provider Support section with current October 2025 models
- Removed all emojis from documentation

**ROADMAP**
- Updated from v2.1 to v2.2 release status
- Marked priorities 1-6 as complete or partially complete
- Added implementation details for each completed feature
- Clarified model references (GPT-5, o3-deep-research, o4-mini-deep-research)
- Updated version timeline (v2.3, v2.4, v2.5)
- Updated Agentic Levels table to reflect current progress

### Fixed
- Fixed version inconsistencies throughout documentation (v2.1 -> v2.2)
- Fixed port references (backend: 5000, frontend: 3000)
- Corrected model naming for clarity
- Improved Unicode handling in CLI output for Windows compatibility

### Meta-Research
- Used Deepr itself to analyze README and ROADMAP for refinement opportunities
- Applied 12+ specific recommendations from research report
- Research cost: $2.00 for comprehensive documentation review
- Demonstrated platform capabilities through self-improvement

## [2.1.0] - 2025-10-XX

### Added
- Multi-phase research campaigns with adaptive planning
- GPT-5.2 as research lead for reviewing and planning phases
- Context chaining with automatic summarization
- Dynamic research teams (experimental)
- Web UI with real-time updates and cost analytics

### Changed
- Improved background worker with stuck job detection
- Enhanced cost tracking from OpenAI token usage

## [2.0.0] - 2025-10-XX

### Added
- Initial release of Deepr
- Single deep research jobs via CLI
- OpenAI Deep Research integration (o3, o4-mini models)
- SQLite queue and filesystem storage
- Background worker with automatic polling
- Basic web UI

---

For more details on upcoming features, see [ROADMAP.md](../ROADMAP.md).
