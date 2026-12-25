# Deepr Roadmap

> Development priorities and planned features. Model and pricing facts come from the registry (`src/deepr/providers/registry.py`); see [docs/MODELS.md](docs/MODELS.md).

## Next round

### Returning expert teams

**2026-12-17.** Make a return visit useful. Each specialist should maintain
an individual research record, linked wiki, temporal knowledge graph,
perspective and reviewed methods. Its chosen name, voice and optional portrait
help people recognize it. The team needs to know whom to ask, how to challenge
a premise and when to check a source again. The
[research comparison](docs/research/returning-expert-teams.md) and
[local trial](docs/validation/returning-specialists-2026-12-17.md)
motivate these work packages under the existing [delivery gates](#persistent-expert-agent-delivery).
They grant no additional execution or spend.

| Wave | Work and owner issue | Evidence needed to move on |
| --- | --- | --- |
| 1. Trust the record | [#416](https://github.com/blisspixel/deepr/issues/416) Preserve support per revision. Continue S1 preparation and S2 historical controls. | Reopen after a correction. Recover the original passage, class and cap at the earlier cutoff. Keep legacy gaps explicit and unrelated advice intact. |
| 2. Recognize the specialist | [#417](https://github.com/blisspixel/deepr/issues/417) Connect stable identity, chosen name, voice, portrait description, position history and each expert's wiki. | Restart, rebuild, resolve a name collision and switch models. Compare a real correction with an irrelevant change. Trace the reason for any substantive revision. |
| 3. Consult the right team | [#418](https://github.com/blisspixel/deepr/issues/418) Test scoped referrals, independent readings, dissent and resumable handoffs against a focused investigator. | Recheck quoted bytes at the owner. No private crossover, duplicate corroboration or renewed allowance. Preserve missing work and measure extra effort. Keep focused as default. |
| 4. Learn from work | [#419](https://github.com/blisspixel/deepr/issues/419) Follow an observation into a reviewed revision and a reusable method with limits. | After restart, apply the lesson to a new suitable case and decline a tempting misuse. Require independent S4 assessment against a fresh source-supplied baseline before expanding maintenance. |

**v2.51.26 progress.** History readers agree across a correction at a fixed
subject date. Earlier incomplete records can still lack support. In the
[profile recheck](docs/validation/returning-specialists-2026-12-17.md#profile-refresh-recheck-on-b9621903),
both names persisted but neither standpoint changed. A filed-name change
now stops if it would move retained work to a new owner key. Lane retries
retain cost and recheck sources. Playbook writes validate the review history.

**v2.51.27 progress.** A history view now depends on when a relationship
was recorded, so a later write with an earlier observation date no longer
appears in the past. A comparison reports a claim added and archived inside
the window. A new name that maps to another expert's folder is refused
instead of replacing that expert (#417). Revisions of one document count as
one origin in team results, and a second source counts only for the same
wording (#418). A playbook cannot drop the record of what was reviewed
(#419). These are record fixes with unit tests. No model trial was run for
this release, so the 7, 6 and 5 of 10 result below still stands.

**2026-12-22 incremental study and delta re-brief (#453, #454).** Added
append-stable chunk packing (`CorpusStore._append_stable_order_keys` pinning
replacements to predecessor slots), versioned per-chunk study reuse
(`deepr-study-chunk-cache-v2` bound to attested model digest and lens prompt
hashes), `--card-pass` cross-source synthesis (`run_cross_source_card_pass`),
`--per-position-freshness` scoped consult verdicts reusing the #445 mapping,
and explicit `delta_rebrief` reconciliation (`--delta`) with ledger
`REASON_RETIRED`, `change_reason`, and `delta_kept` vs `independent`
corroboration tracking. Verified in offline `$0` local `qwen3.8:27b` + blind
`gemma4:26b` trials ([validation log](docs/validation/incremental-study-and-delta-rebrief-2026-12-22.md)):
`0` calls on unchanged study rerun, `6.1x` faster incremental append (`163/163`
finding IDs kept vs `0/163` greedy), localized `5/6` chunk reuse on middle
replacement, `11/11` unchanged ledger preservation on delta rerun, and `1`
targeted circuit-breaker revision with `0` spurious rewordings vs `10` in full
re-brief.

**2026-12-22 sentence citations and purpose-trained local checker (#456, #452).**
Added opt-in compact consult packet aliases (`[P*]`, `[F*]`, `[S*]`) in
`consult_prompt.py` / `consult_citations.py`, deterministic form audit
(`audit_answer_citations`), alias-excluding word-cap counting (`admit_response_form`),
terminal `--cite-sentences` / `--citation-style footnotes|hidden|inline` /
`--check-citations` options on `deepr expert consult`, and Granite Guardian
groundedness template support (`--checker-template auto|disconfirm|granite-guardian`)
on `deepr eval grounding-correctness`. Verified in offline `$0` local trials
([validation log](docs/validation/consult-sentence-citations-2026-12-22.md)):
`granite3-guardian:8b` scored `1.0000` on the curated 50-case set (`1.0000` on
16 Deepr-labeled answers) and `0.6800` vs `0.5100` always-reject on 100
HaluBench rows (`52.94%` false-support rate, keeping per-pair checks advisory);
`qwen3.8:27b` multi-sentence panel synthesis produced `0` unknown aliases across
`14/17` cited sentences with `word-cap` preserved (`met`), and blind
`gemma4:26b` selected `footnotes` in `3/4` pairs vs unkeyed. This closes `#456`
and completes the four `#452` evaluation candidates (`#453`, `#454`, `#456`, `#457`).

**2026-12-22 returning specialists, teams, reviewed learning, and evidence boundaries (#417, #418, #419, #315).**
Added review-gated `ShiftProposal` (`stage_shift_proposal` / `review_shift_proposal`
separating `none`, `style`, and `substantive_advice`), ambiguous display-name mention
guards (`resolve_specialist_mention`), collision-safe `rename_chosen_name`, wiki
shift history, and non-overwriting `knowledge/authored_notes.md` preservation in
`expert_profile_card.py` and `knowledge_wiki.py` (#417); W3C PROV read-only
`specialist_map.py` (`build_specialist_map` / `diff_specialist_maps`) and bounded
peer handoff validation (`PeerHandoffQuestion`, `PeerHandoffReply`, `validate_peer_handoff`)
in `research_team.py` keeping `DEFAULT_RESEARCH_MODE="focused"` (#418); S1-S4 reviewed
learning controls and 5-gate reporting (`learning_loop.py`) keeping unattended S5
`gated_blocked` (#419); and video/comment discovery vs transcript separation plus
origin deduplication (`summarize_distillr_evidence_origins`) in `knowledge_absorber.py`
and defeater replay in `test_counterfactual_replay.py` (#315). Verified in `$0`
local `qwen3.8:27b` + blind `gemma4:26b` trials
([validation log](docs/validation/returning-teams-learning-and-evidence-2026-12-22.md)):
matched-budget team vs focused tied blindly (`supported=True` for both) with
focused using fewer calls (`1` vs `2`) and tokens (`422` vs `618`), `PlaybookStore`
restart transferred a reviewed rule to an unseen `65s > 50s` case and declined its
counterexample while tying fresh baseline blindly, and the 4-world transcript/defeater
suite kept speaker/locator attribution and preserved the `1000 pending jobs` alarm
after withdrawal while stopping external catalog expansion.

**Research review, 2026-12-18.** The [review](docs/research/agent-teams-memory-and-harnesses-2026-12-18.md)
of agent teams, memory systems and harnesses supports the current order.
Published comparisons favor one strong reader with an independent
reviewer, and favor raw retained text over extracted claims. No reviewed
harness ties a memory entry to a source hash and an observation time. It
adds three tests to the resume list below. It grants no execution or spend.

**Where to resume.** In the [model switch trial](docs/validation/returning-specialists-2026-12-17.md#can-a-different-model-use-the-correction)
the focused procedure reader matched 7 of 10 decision pairs, the team 6
and the fresh reader 5. Every condition used later evidence too early in
the mixed-date packet. Supplying only eligible records fixed one case.
Staffed service and retry permission still failed when asked separately.
Keep the focused default. Prepare a separate record set for each cutoff,
then test a new exception and an unrelated control. Have an independent
reviewer check both the decision and its cited reason. Keep the exposed
cases out of qualification. Test transfer and refusal on unseen cases
before treating a reviewed procedure as evidence of learning.

Add three local tests at `$0` before any new machinery:

1. **Stale handoff.** Give the returning specialist an absent, a useful, a
   stale and a misleading note, across the orders in which the note is
   written, changed and read. Pass only if a pointer to the current
   revision, not a date alone, prevents the stale assertion.
2. **Seeded false claim.** Write one through the normal path. Measure
   whether it persists, whether it reaches advice, and whether removing
   its source repairs only what depended on it.
3. **Raw text against claims.** Compare retained passages, claims only and
   both, with one pinned reader, repeated judging and a full-context
   control.

Run them after working hours on the shared workstation, detached and
resumable. Record a failed result as plainly as a passing one.

Carry the same decision and two specialists through these waves. Freeze new
cases separately. Keep S1 opt-in pending independent calibration, S3 methods
non-executable and S5 expansion gated. A Level 5 claim would require the
[individual gates](docs/design/level-5-6-expert-maturity.md), including
unattended operation. This plan does not qualify them.

### Other current work

**Harness gaps, reviewed 2026-12-19.** Compared with the harnesses in the
[2026-12-18 review](docs/research/agent-teams-memory-and-harnesses-2026-12-18.md),
Deepr keeps the one property none of them has: each claim is tied to a
retained source hash, an observation time and a replacement chain. The gaps,
in the order they are being taken:

1. Done: retained passages that read as instructions to a model are flagged
   at retain time and labelled in the consult packet. The text is kept,
   because a pattern match routes attention and does not judge the source.
   Next, a seeded poisoning case joins the local trial.
2. Done: past conversations are searchable. `deepr expert
   search-conversations` and MCP `deepr_search_expert_conversations` return
   the saved turns with their dates. A persistent full-text index can follow
   if the scan becomes slow.
3. Done (local retained-corpus lookup scope; remote URL fetch/retain stays
   excluded from this consult loop): `deepr expert consult --allow-corpus-tools`
   runs a bounded, single-expert, `--local`-only Okapi BM25 search and
   SHA-256-verified passage read loop with `duplicate_tool_call` and prompt-directive
   guards so local consults can verify claims against retained bytes at `$0`.
4. Done: `deepr expert export-positions` and MCP `deepr_export_expert_positions`
   export a capped `$0` current-positions view with retained source hashes and
   belief-replacement warnings for session start, and `deepr expert
   independence-check` / MCP `deepr_check_expert_independence` audit canonical
   source-origin overlap and echo corroboration across experts at `$0`.
5. Done: `deepr expert retraction-impact` / MCP `deepr_check_retraction_impact`
   (#445) trace ATMS source-retraction blast radii at `$0`; `bitemporal_retrieval`
   (#446) enforces hard `as_of` and `[valid_from, valid_until)` cutoffs before
   BM25+dense RRF; `conformal_abstention` (#447) adds Clopper-Pearson split-conformal
   bounds (`n >= 30`) and Murphy regime routing in `deepr expert next`;
   `deepr eval counterfactual-replay` (#448) runs offline `$0` epistemic
   regression probes; and `deepr expert crux-audit` (#449) computes EVPI crux
   sensitivity and `$0` lookup routes before consequential advice.

The [correction and context trials](docs/validation/correction-and-context-trials-2026-12-19.md)
found that a retained correction reached the answer before a restudy, that two
retained passages answered 13 of 14 questions at a seventeenth of the tokens of
extracted claims, and that a revision pointer on a handoff note proves freshness,
not correctness. Their first run also exposed the local brief failure fixed in #439.

Declined: a skill marketplace, automatic skill installation and unreviewed
self-written memory. The first two are an attack surface. The third has no
independent evidence of benefit.

**Proposed: native desktop companion.** Not committed. A Rust application
for macOS, Windows and Linux that talks to the local Deepr core over the
loopback MCP HTTP server with a scoped key. It holds no expert logic, so
the Python core remains the single implementation and the
[polyglot gates](docs/design/evidence-gated-polyglot-evolution.md) still
govern any core extraction. It earns its place only with what the CLI and
the browser dashboard do poorly:

- tray presence for long local jobs, with progress, pause, resume, a
  notification on completion, and a hold until the owner's GPU window;
- provider keys in the OS keychain instead of `.env`;
- drag a file onto an expert to retain it, with an option to replace an
  earlier source;
- a hotkey consult window that shows the cited passages.

Design rules: native rendering with no webview (iced, or Slint as the
alternative); system, light and dark themes that follow the OS; the
platform font and spacing; one restrained accent, with status carried by
text and shape rather than colour alone; no decorative accent bars, glows
or gradients; every figure links to its receipt; contrast checked in all
three themes in CI. Staging: a design note and a one-command local session
endpoint; then unsigned builds with tray, keychain and drag-to-retain for
the owner's machines; then the consult window; then signed public builds
only if the earlier stage is in daily use. Code signing has a yearly cost
and needs the owner's approval. The browser dashboard stays as the full
browser until the native app covers daily use.

**Evidence controls.** The [delivery comparison](docs/validation/returning-specialists-2026-12-17.md#counterevidence-and-withdrawal)
keeps the independent observation distinct from repeated reports (#315).
For #417, dated wiki pages now preserve dissent and distinguish an omitted
position from a revision. For #418, host-bound evidence lanes reject
out-of-assignment sources on retry. Still needed are an independently
checked upstream sample, permissioned referrals across two owners and a
held-out decision after reviewed transfer (#419). No unattended expansion.

**Installer verification.** The install scripts and `deepr upgrade` now hash
the wheel against the release's `SHA256SUMS` before any change. uv installs
the checked file, since `uv tool install` ignores a hash in a URL. pipx and
pip get the URL with the digest and check again. Offline tests cover
PowerShell and Bash. This is an
integrity check, not proof of publisher: signed provenance for release assets
is still open. The first public install after the next tag is the live check.

**Dashboard follow-ups.** Settings defaults are held in server memory and
need a decision before more interface is built on them. The batch route
now refuses with 501 instead of queueing jobs nothing dispatches. The
Trace Explorer now reads the traces Deepr saves, but no page links to it
yet; a job with a saved trace should offer it.

**Corrections.** `expert retain --replaces` records that a retained
source replaces an earlier one. The knowledge view names it as replaced,
a chain of replacements resolves to its latest source, a consult withholds
the replaced passage and supplies the current one, and a brief with no
freshness receipt goes through the guard. Still open: a stored belief that
cites a replaced source stays current until re-verified. Beliefs reach a
consult only for an expert with no brief, and the linter reports them. The
seeded false claim trial is prepared and has not run.

**Optional stdio image (#412).** The [v2.51.24 entry point check](https://github.com/blisspixel/deepr/actions/runs/50115592623/job/154523766931)
failed before initialization because the runtime user had no writable home.
The [repaired image](https://github.com/blisspixel/deepr/actions/runs/50116520318/job/154527082640)
passed offline as the non-root user. Keep publishing disabled until a Docker
MCP host needs a pull-based install. Before closing [#412](https://github.com/blisspixel/deepr/issues/412)
as delivered, verify package visibility and linkage, two released digests
and rollback on the same disposable volume. GitHub Releases remains the
default install path.

**OpenRouter route currency and drift (2026-12-17 -> 2026-12-21).** The
[December 17 public check](docs/validation/openrouter-2026-12-17.json) refused
four of seven earlier slugs. On 2026-12-21, the catalog moved to 13 current
upstream routes with default `openai/gpt-6-luna` (retaining 7 historical
slugs as deprecated) plus `/ultrafast` service-tier exclusion; all 13/13
routes passed `deepr providers openrouter-check --json` at `$0`
([December 21 check](docs/validation/openrouter-2026-12-21.json),
[$0 attended smoke posture](docs/validation/openrouter-attended-smoke-2026-12-21.md)).
Generation reconciliation and the billing export join remain open.


**2026-12-17.** The [matched local comparison](docs/validation/evidence-comparison-2026-12-17.md)
found a real correction lost from the final prompt (#408). The bounded fix
delivers it without an index. Three research strategies each satisfied three
of five decision checks (#404). Keep the focused default. The test also
exposed lost speaker testimony and an overconfident opening on missing
refund evidence. Use the following order for the next work.

1. Keep S1 opt-in until independent human calibration of the frozen
   [Collection 011](docs/validation/collection-011-2026-12-15.md) review.
   Keep the exposed questions out of future held-out sets. Review whether
   missing facts are stated as unknown throughout an answer.
2. Exercise S2 on changed sources, unresolved disagreements and absences
   at the same rendered limit. Verify that a later revision cannot leak
   across the cutoff. Require exact source and quotation checks for both
   sides. Gate S3 revision proposals and S4 writes on the preceding evidence
   and accountable review. See the [active release plan](#active-release-plan).
3. Keep #315 at the Distillr handoff. Compare speaker, timestamp and media
   identity against an independently verified upstream sample before trusting
   transcript attribution. Retain contested testimony without settling it by
   vote. Revisit research lanes only with replicated benefit under matched
   budgets and no missing qualifications.
4. Track the remaining [SDK and tooling constraints](docs/design/model-currency-2026-12-17.md)
   in #335. Preserve the offline compatibility checks, existing runner types,
   no new dependencies and all local and paid dispatch boundaries.


**2026-12-14 research, strict S2 evidence, model currency, and bug-hunt wave.**
The [TKG, harness, and knowledge-system review](docs/research/tkg-harnesses-knowledge-2026-12-14.md)
synthesizes late-2026 developments in bitemporal/epistemic graphs (Graphiti/Zep,
Kumiho AGM belief revision, BeliefMem, TECQA, provenance-capped memory defenses),
agentic harnesses (Hermes Agent + Honcho, OpenClaw `v2026.12.9` structured
9-section task-state compaction, Pi session trees, OpenCode, Letta, Goose, MCP
`2026-07-28` Tasks), and Karpathy's LLM Wiki compiler + periodic linting pattern.
It aligns Deepr's active S1-S4 sequence with #386 (conversation-proposed
research admitted as its own durable job), structured episode compaction,
diff-oriented wiki/belief linting, and review-gated procedural methods while
keeping unattended canonical writes, self-modifying skills, and unverified
autonomy blocked.

- [x] **Strict S2 historical endpoint qualification (#387, 2026-12-14).** Added
  `src/deepr/experts/historical_evidence.py` (`pack_historical_evidence`,
  `reconstruct_endpoint_as_of`, `reconstruct_beliefs_as_of`) so point-in-time
  strict packets reconstruct endpoint claim, confidence, status, evidence refs,
  and observation timestamps exclusively from retained revision events at or
  before `observed_until` without copying live store fields. Legacy endpoints
  without retained revision history are explicitly marked `"unknown"`. Verified
  with the synthetic hardware offline fixture (pre-cutoff positive control,
  post-cutoff benchmark correction + confidence-change invariance, later
  retrospective cutoff, independent vendor statement, unrelated device isolation,
  and preserved `temporal_edges` qualifier API).
- [x] **Model currency and script/lifecycle repair (#388, 2026-12-14).**
  Registered and promoted `openai/gpt-6.3-astra` (released 2026-12-11) as the
  explicit flagship alongside `gpt-6.2-sol`, corrected Azure Foundry
  `gpt-4o-2024-05-13` retirement from `2026-12-09` to `2027-01-14`, threaded
  `provider` through token/cache/contract pricing and CLI notices, and moved
  `scripts/benchmark_models.py` and `scripts/discover_models.py` off retiring
  `gpt-4.1`/`gpt-4.1-mini`/`gpt-5-mini`/`o3` with persisted `judge_model`
  attribution. See [model-currency-2026-12-14.md](docs/design/model-currency-2026-12-14.md).
- [x] **Codebase bug-hunt and hardening round (2026-12-14).** Fixed provider
  identity mismatch in `ResearchOrchestrator`, Anthropic prompt-cache prefix
  overbilling and multi-turn block serialization, OpenRouter routing-policy
  alignment and GPT-5/6 sampling exclusion, `NaN` bypasses in spend/admission
  gates, key-quarantine blindness across `deepr capacity` / `auto_mode` /
  `/api/config` / `deepr init`, live scoped-key revocation rechecks on MCP
  `subscriptions/listen` task streams, `ContextIndex` FTS5 external-content
  corruption on reindex/clear, CLI/UI queue priority inversion, and expert
  temporal/perspective/corpus locking bugs.
- [x] **Structured episode compaction and conversation-admitted research (#386, S1-S2, 2026-12-14).**
  Added protocol-neutral durable conversation takes
  (`src/deepr/experts/conversation/takes.py`: propose without dispatch, host
  admit/edit/decline bounded by `min(take_ceiling, remaining_parent_budget)`,
  independent take budget exhaustion without stopping the conversation,
  idempotent restart-safe `ready_for_review` return posts matching settlement,
  explicit host absorb recording a snapshot fork, and concurrent take isolation)
  plus deterministic 9-section structured episode compaction
  (`src/deepr/experts/conversation/compaction.py`). See
  [conversation-takes-and-compaction.md](docs/design/conversation-takes-and-compaction.md).
- [x] **Diff-oriented knowledge and wiki linter + S2 history replay CLI (S2-S3, 2026-12-14).**
  Added `$0` read-only structural/provenance linter
  (`src/deepr/experts/knowledge_linter.py`, `deepr expert lint NAME [--json]`)
  checking dangling edges, superseded corpus citations, missing retained bytes,
  unresolved brief/position/orientation citations, unresolved contradictions,
  missing observation timestamps, and orphan beliefs, emitting a reviewable diff
  pack without canonical writes, plus `deepr expert history-pack NAME --as-of`
  exposing the strict S2 historical evidence boundary.
- [x] **Live `$0` local held-out attribution comparison (#315, 2026-12-14).**
  Ran three-arm owned-local validation (`qwen2.5:14b`, `$0.00`, persistent
  `disable_ollama_cloud: true`) on a fresh held-out transcript (Verbena array).
  Arm A (retained transcript -> build -> consult) matched the fresh reader
  control cleanly; Arm B caught and fixed two real defects:
  `ExpertCouncil._compact_refs()` silently dropping stored `attribution:` lines
  before consultation synthesis and `self_model._claim_summary()` inflating
  `source_count` on attribution/excerpt refs. Re-running Arm B after the fix
  recovered speaker, timestamp, rule, abstention, and `source_count: 1`. See
  [held-out-attribution-2026-12-14.md](docs/validation/held-out-attribution-2026-12-14.md)
  and [multi-speaker-attribution-2026-12-14.md](docs/validation/multi-speaker-attribution-2026-12-14.md).
  Follow-up live `$0` multi-speaker trials (`qwen3.6:27b` on RTX 4090 across
  Alder, held-out Bramble, and held-out Cedar) caught and fixed two more real
  defects: routing `ollama_chat_client()` through native `/api/chat` with
  `options.num_ctx=16384` and `think=False` (eliminating 35 GB CPU-spill stalls
  and empty thinking-model replies on `/v1/chat/completions`), and passing the
  bounded real source passage into `ReportAbsorber._check_grounding()` so
  pronoun-resolved and multi-clause claims verify against actual source text.
  Distillr handoff verification-limit preservation (`AbsorbedFinding.verification`
  and `.lineage` across numeric-only, warning-mode, no-prose, missing-receipt,
  digest-mismatch, and metadata-only cases) is also implemented. Upstream
  Distillr media identity recovery remains an open upstream boundary.
- [x] **Review-gated procedural playbooks (S3 seam, 2026-12-14).** Added `$0`
  canonical non-executable playbook store (`src/deepr/experts/playbooks.py`,
  `deepr-expert-playbooks-v1`, `executes_code: false`, `self_modifying: false`,
  `draft -> reviewed -> deprecated` with append-only revision history), CLI
  (`deepr expert playbooks list|propose|approve|deprecate` with `--yes` review
  gate), read-only `deepr expert lint` provenance checks, derived
  `knowledge_wiki.py` linked pages (preserving exact view hashes when no
  playbooks exist), and read-only Web v2 `GET /api/experts/<name>/playbooks`.
  See [procedural-playbooks.md](docs/design/procedural-playbooks.md).
- [x] **Collection 009 live `$0` matched OFF/ON held-out `P-H4` (`attrs 26.1.0`, 2026-12-14).**
  Ran all 4 cells cleanly on local `qwen3.6:27b` (RTX 4090, `$0.00`, zero
  canonical mutations) with two independent blind reviewers before unsealing.
  All Collection 007 `#306` regressions disappeared and ON beat OFF on
  omissions (`c`) and practical usefulness (`e`) across all pairs with zero
  regressions, while tying `b`/`d` (strict frozen `b`/`d` rule not met; `P-H4`
  retired as exposed). Beta caught internal projection key attribution
  (`highest_listed_final_unyanked_version`, `python_classifiers`), repaired
  prospectively in `pypi-field-semantics-v3`. See
  [collection-009-2026-12-14.md](docs/validation/collection-009-2026-12-14.md).
- [x] **Strict S2 historical diff, pre-cutoff trust ceilings, Pi conversation branching, and 4 MCP tools (2026-12-15).**
  Added `diff_historical_evidence` (`deepr-historical-diff-v1`,
  `deepr expert history-diff`, Web v2 `GET /api/experts/<name>/history-diff`),
  pre-cutoff provenance-capped trust ceilings (`trust_class`, `trust_ceiling`,
  `effective_confidence`) with `attribution:` skipped in independent source
  counts, Pi-style durable conversation branching
  (`src/deepr/experts/conversation/branching.py`, inheriting consumed parent
  capacity so branching never widens `ConversationBounds`), and 4 new `$0`
  `ToolCategory.SENSITIVE` MCP tools (47 total: `deepr_expert_history_diff`,
  `deepr_list_expert_playbooks`, `deepr_propose_expert_playbook`,
  `deepr_fork_expert_conversation`).
- [x] **Read-only Knowledge Audit dashboard tab (2026-12-15).** Added the `$0`
  `Knowledge Audit` tab (`audit`) in `ExpertProfile` surfacing structural
  Knowledge Lint, S3 review-gated procedural playbooks, and strict S2
  point-in-time replay and diff, verified with unit tests, Playwright QA across
  light/dark viewports, and deterministic `frontend-dist.zip`.
- [x] **Collection 010 (`P-H5`, `click 8.4.2`) and live `$0` dependability acceptance diagnostic (2026-12-15).**
  Ran live `$0` matched OFF/ON Collection 010 on shipped `v2.51.21` (`88df7d40`,
  `pypi-field-semantics-v3`, local `qwen3.6:27b`): ON beat OFF unanimously on
  completeness (`c`, `+1`) and practical usefulness (`e`, `+1` to `+2`) while
  missing the strict `b`/`d` rule (`P-H5` retired as exposed) because
  glossary-only labels did not prevent derived-key attribution or misleading
  `omitted_source_keys.info.classifiers` wording; repaired prospectively with
  inline view labels in `src/deepr/experts/preparation_context.py` (frozen
  packet hashes unchanged). Also completed live `$0` dependability acceptance
  (`Kestrel Protocol`: contrary evidence revision `30s -> 60s`, weak tertiary
  control rejection, misleading-premise correction, sound-premise control, plus
  live `lint` and sub-second `history-diff` verification). See
  [collection-010-2026-12-15.md](docs/validation/collection-010-2026-12-15.md)
  and [dependability-acceptance-2026-12-15.md](docs/validation/dependability-acceptance-2026-12-15.md).
- [x] **Portable evidence brief export in Markdown and optional JSON Canvas 1.0 (#399, 2026-12-15).**
  Added `$0` read-only `deepr expert export-brief` (`src/deepr/experts/portable_brief.py`,
  `portable_brief_canvas.py`, `export_validation.py`) with `--dry-run` preview,
  overwrite refusal without `--force`, permitted export-scope filtering,
  quoted-vs-inferred separation, historical `--as-of` isolation, and opt-in
  JSON Canvas 1.0 validation separating format conformance from tested consumer
  support. See [portable-brief-export-2026-12-15.md](docs/validation/portable-brief-export-2026-12-15.md).
- [x] **Synthesized expert brief freshness guards and 3-arm study (#398, 2026-12-15).**
  Added deterministic `$0` `BriefFreshnessReceipt` and `evaluate_brief_freshness`
  (`src/deepr/experts/brief_freshness.py`, `deepr expert brief-freshness`,
  `briefed_perspective.py` active-source fallback, `stale_brief_evidence` lint
  warning). Verified across 6 scenarios both offline and live `$0` on
  `qwen3.6:27b` (`guarded_reuse` 6/6 exact vs `cached_blind` 3/6 and
  `always_rebuild` 6/6 with 50% fewer calls, 42.7% fewer tokens, 64.6% lower
  wall time, zero false staleness, and 100% historical `as_of` isolation). See
  [brief-freshness-2026-12-15.md](docs/validation/brief-freshness-2026-12-15.md).
- [x] **Evidence-isolated research lane packets and matched-budget study (#394, 2026-12-15).**
  Added compact lane packets, worker isolation, verbatim source re-read,
  canonical content-hash syndicated-URL deduplication, and `in_progress`/
  `partial`/`final` same-handle resume (`src/deepr/experts/research_team.py`,
  `src/deepr/evals/research_team_eval.py`) built on `#386` takes and `#367`
  MCP Tasks. Both offline and live `$0` `qwen3.6:27b` runs tied at `0/3`
  decision-changing misses with `-63.5%` parallel wall latency and `-35.3%`
  tokens for the isolated team; `DEFAULT_RESEARCH_MODE` stays `"focused"`
  pending larger multi-document distraction corpora. See
  [research-team-study-2026-12-15.md](docs/validation/research-team-study-2026-12-15.md).
- [x] **Collection 011 live `$0` matched OFF/ON held-out `P-H6` (`packaging 26.3`, 2026-12-15).**
  Ran all 4 cells cleanly on shipped `v2.51.22` (`f51052c1`, inline
  `Deepr-derived` projection labels) on local `qwen3.6:27b` (`$0.00`, zero
  canonical mutations) with two independent blind reviewers (Epsilon and Zeta)
  across swapped randomized arm pairs. Met the strict frozen superiority
  decision rule on both pairs with zero regressions and zero false
  classifier-omission claims (`P-H6` retired as exposed; model-reviewed only,
  so default consultation remains stored-context-only pending human calibration).
  Clarified the request envelope's whole-lockfile SHA-256 label prospectively
  in `src/deepr/experts/preparation_context.py`. See
  [collection-011-2026-12-15.md](docs/validation/collection-011-2026-12-15.md).

**2026-12-03 retained-source check (#315).** A checked Oriel belief carried
the K6 rule and its filename into consultation, but lost the speaker and
timestamp. In a separate run the public CLI retained the identical passage
and checkpointed two study passes. A third call timed out. The call ledger
and study summary disagreed on the stage of failure. v2.51.18 corrects that
diagnostic and lets the operator declare the source kind on first retention.
Recovery reused both checkpoints and finished study. The subsequent brief
timed out, leaving the retained-source answer comparison open.
[Comparison, checkpoints and limits](docs/validation/discovery-handoff-2026-12-02.md#retaining-the-transcript-before-study-2026-12-03).

**2026-12-02 research and validation.** The [temporal memory and harness
review](docs/research/temporal-memory-and-harnesses-2026-12-02.md) ties S1/S2
to paired questions about what applied, what evidence was available, and what
the expert had recorded. Keep the fresh source-reader baseline through S4.
The [two-answer local trial](docs/validation/discovery-handoff-2026-12-02.md)
found invented corroboration and a recommendation attributed to a video with
no transcript. A follow-up isolated passage eligibility on a new world. Both
late-cutoff answers reached the supported decision with the larger model.
Keep source expansion paused at #315 and Collection 009 at its existing gate.
The [Nacre handoff trial](docs/validation/discovery-handoff-2026-12-02.md#following-a-selected-section-through-admission)
traced real upstream search and a digest-bound section read through local
admission and consultation. Preview proposed two claims. A separate checked
extraction proposed three and admitted none. A scripted positive control
confirmed that a written belief can carry its local file reference to the
reader. The live model trial supplied no positive evidence for that path.

- [x] **Distillr staging and review diagnostics (2026-12-02, v2.51.17).**
  Preserve declared source kinds and whole-artifact identity at staging.
  Distinguish search counts from ingestion counts. Correct the same-model
  rejection detail and retain filenames with spaces in the stored reader.
- [ ] **Admission and attribution (#315).** Capture the exact candidate and checker evidence alongside the full
  section in a new fixture. The Oriel case established live admission while losing its locator. Test which
  propositions keep their speaker, conditions and locator through a supported
  admission. Compare against a fresh reader with the same passage. The local
  file reference alone cannot recover the Distillr snapshot or video.
  - **2026-12-07 offline seam repair:** `ReportAbsorber` now captures structured
    candidate/checker evidence traces (`checker_trace`), requests and normalizes
    optional speaker/timestamp/locator attribution metadata in extraction without
    inflating independent source counts, and passes attribution through grounding
    checks and persisted `evidence_refs`. Offline Oriel fixture parity tests pass;
    the [held-out local comparison](docs/validation/held-out-attribution-2026-12-14.md)
    and [matched offline replay](docs/validation/evidence-comparison-2026-12-17.md)
    cover the text handoff. Blind semantic review and upstream Distillr media
    identity recovery stay open.

- [x] **Delivered source provenance (2026-12-02, v2.51.16).** The fetch-date
  summary follows the passage hashes that fit. The report also respects its
  four-citation limit. Both readers preserve a recorded passage kind. The
  [local comparison](docs/validation/discovery-handoff-2026-12-02.md#asking-about-the-commenter-through-the-consultation-path)
  delivered that label and left a semantic ambiguity in the answer (#315).
- [x] **S2 historical evidence packing (2026-12-07).** `Edge` now records
  per-observation provenance links (`provenance_observations`) and
  `PositionLedger.as_of(at)` projects point-in-time snapshots without future
  supersession or post-cutoff corroboration (`corroboration_events`) while
  keeping full retrospective history readable in `history_of` and unfiltered
  `temporal_edges`. Legacy edges and corroborations lacking observation
  timestamps are excluded from historical cutoffs and explicitly disclosed.
  The 2026-12-02 [fixture replay](docs/validation/artifacts/temporal-replay-2026-12-02/replay.py)
  now matches byte-for-byte before and after later writes.

- [x] **MCP Tasks durable lifecycle (#367).** Implemented the pinned
  `2026-07-28` `io.modelcontextprotocol/tasks` extension (`tasks/get`,
  `tasks/update`, `tasks/cancel`, `subscriptions/listen` `taskIds`, Streamable
  HTTP `Mcp-Name` routing, SQLite restart durability, server-derived auth
  binding, TTL enforcement, and offline conformance) without widening metered
  dispatch or canonical writes. See the
  [Tasks lifecycle decision](docs/design/mcp-research-task-lifecycle.md).

**December dependency and protocol checks.** The v2.51.14 wheel lacked the
two canonical plugin skill files required by #366. Its installed stdio
server confirmed that gap. The v2.51.15 installed-wheel check reads both files.
For #335 the two current Python SDK
majors resolve together only with an additional transitive package; the
TypeScript 7 trial hits the locked ESLint peer range. The Google SDK 3.6.1 resolves on its
own with no new packages. Deepr pins the Developer API to v1beta to retain its previous request paths. [Issue and resolver evidence](https://github.com/blisspixel/deepr/issues/335)

**Product direction, 2026-10-29:** build a persistent domain agent whose
knowledge, temporal history, readable wiki, experience, methods, and perspective
work together in a bounded research session. The next complete development
slice is supervised explanation -> inquiry -> observation -> reviewed revision
-> later reuse. A fact inventory or another isolated answer-quality repair is
not the whole milestone. The [delivery sequence](#persistent-expert-agent-delivery)
connects this work to S1-S4 without altering frozen trials or promoting autonomy.
The [research review](docs/research/expert-agent-systems-2026-10-29.md) compares
Paperclip, Pi, Hermes, Grok, Graphiti, and research/memory systems.

The diagnostic work below remains necessary evidence, not the definition of
an expert. Implement its repairs within that larger workflow. The retained
local learning trial failed one subsequent-evidence-use obligation; it did not
disprove persistent experts. Runtime changes require their own tests and gates.

**What is next and why (2026-10-28, v2.51.4).** Collections 001 to 008 of
the [diagnostic record](docs/validation/advice-representation-2026-10-27.md)
are complete. None met its frozen improvement rule except one exposed repeat,
and the first completed matched preparation OFF/ON comparison (collection 007)
found preparation a **regression**. The work found six delivery defects, all
fixed:

- stored positions crowded out of the prompt (v2.51.2);
- stored evidence crowded out by the prepared view (#299, v2.51.3);
- prompt-local excerpt keys leaking into saved briefs (v2.51.3);
- preparation interpretation overrunning its output budget (#304, v2.51.4);
- prepared view missing Python classifiers and printing a Deepr label inside
  source fields, and no answer date in any synthesis prompt (#306, v2.51.4).

Each fix was found by a frozen comparison, not assumed, and each one changes
what the next comparison measures. In order:

1. [x] **#299, prepared view versus stored evidence budget.** Done in v2.51.3.
2. [x] **Brief replay (B-HO) pair.** Done (collection 004); the S-key leak it
   found is fixed.
3. **Prepared-advice qualification and S1 evidence.** Still open. Collection
   005 halted on #304; collection 007 (tenacity 9.1.4, on the #304 fix)
   completed and both blind model reviewers judged preparation ON worse on
   support and omissions. The traced causes were fixed in v2.51.4 (#306).
   Collection 009 (2026-12-14, fresh held-out `P-H4` `attrs 26.1.0` on CPython
   3.15.2 Windows x64, local `qwen3.6:27b` at `$0.00`,
   [collection-009-2026-12-14.md](docs/validation/collection-009-2026-12-14.md))
   completed all 4 cells cleanly with zero canonical mutations and zero
   regressions: both blind reviewers rated ON strictly better on omissions (`c`)
   and practical usefulness (`e`) on both pairs while tying `b` and `d` (`3/3/3/3`
   vs `3/1/3/2` and `2/2/2/2` / `2/3/2/3` vs `2/1/2/1`), so the strict frozen
   `b`/`d` rule was not met. Beta exposed internal projection key attribution
   (`highest_listed_final_unyanked_version`, `python_classifiers`), repaired
   prospectively in `pypi-field-semantics-v3`. `P-H4` (`attrs`) is now retired
   as exposed; next is fresh held-out `P-H5` and human-calibrated review.
   Default-on preparation, S1 exit, and S4 stay gated.
4. [x] **Brief judgment defects shared by both arms.** Shipped in v2.51.4 as a
   prompt clarification with no improvement claim: collections 006 (world 2)
   and 008 (world 3) did not meet their frozen rule and did not regress.
   Document-only falsifiers fell, but some briefs still offer "a documented
   procedure or test result". That residue is semantic work for a later round,
   needing a new held-out world (worlds 1 to 3 are exposed).

Not next: widening sources, promoting the remaining preview-only rows, or any paid path.
Those stay behind their existing gates.

**2026-12-07 (#377):** new-request defaults, allow-lists, and CLI choices use
GPT-6.2 Sol and GPT-6.2 Astra alongside GPT-6.1 Terra and GPT-6 Luna; Grok 4.7;
Gemini 4 Carbon, Neon, and Hydrogen (`gemini-4-argon` deprecated ahead of the
2026-12-15 removal with `gemini-4-carbon` as successor). Historical price rows
(`gpt-6.1-sol`, `gpt-6-astra`) remain. The dashboard `minimatch` override is
11.0.10. See [model-currency-2026-12-07.md](docs/design/model-currency-2026-12-07.md).

**2026-11-15 (#328):** new-request defaults, allow-lists, and CLI choices use
GPT-6.1 Sol, GPT-6.1 Terra, GPT-6 Luna, and GPT-6 Astra; Grok 4.7; Gemini 4
Carbon for Pro. GPT-6 is selectable. Historical price rows remain. `gpt-6-sol`
and `claude-fable-5-1` stay preview-only. Managed CPython is 3.15.2 with uv
0.13.8. Locked `soupsieve` is 4.1.1 and the dashboard `minimatch` override is
11.0.8.

**2026-10-25 brief clarification:** generation instructions now distinguish
future-event forecasts from standing advice, require same-claim revision
conditions, avoid invented history/scaling and request orientation statements
once. Legacy loading and raw historical evidence remain unchanged. This is
implemented prompt clarification; whole-output semantic repair is unproven.

**2026-10-25 current checkpoint:** the
[model-reviewed replacement S0 pilot](docs/validation/expert-baseline-2026-10-25.md)
completed all 48 cells without establishing practical memory benefit. This
finishes the scoped pilot measurement, not human-calibrated semantic acceptance
or repeated-use expertise. Earlier failed trials remain retained. Experimental
S1 preparation is implemented through the shared CLI/MCP transaction and
fixture-backed privacy, accounting and delivery seams. Default consultation
remains stored-only. Next S1 evidence is matched preparation-on/off whole-answer
review and a bounded authorized live-source smoke; default-on and broader
sources remain gated. No increased autonomy follows from the negative baseline.

Completed reader, recovery, inspection, lifecycle, first-run, decision-review,
local accounting, embedding and interface repairs are in
[the changelog](docs/CHANGELOG.md). v2.50.43 repairs guarded absorption,
local accounting, diagnostic review, failure reporting and dependency audits,
and corrects frozen dashboard guidance. v2.50.42 adds opt-in local embedding
routing for consult findings and digest-pinned local answers for the
correction-survival diagnostic. v2.50.41 records and repairs evidence
selection at the brief and consult prompt boundaries and adds a stage-resolved
correction-survival diagnostic. v2.50.40 closes the cross-verb belief
overwrite race, silent long local runs, MoE/hybrid KV overestimates and the
contrast-phrase contradiction label, and partially corrects consult length
adherence. Exact-main CI and public installation are release acceptance
checks. v2.50.44 records the completed bounded correction measurement and
evaluated/rejected packing comparison with compatible repairs. Completed #258
and #259 work is in the changelog; rejected candidates remain unshipped.
The scoped S0 pilot is complete; human-calibrated semantic acceptance remains open.

- [x] **v2.51 S0 scoped pilot measurement.** Freeze prospectively reviewed replacement source worlds,
  policy, case inventory and rubric, then run the 48-cell local rehearsal.
  Preserve the earlier failed runs
  and do not silently substitute inputs or a model. Publish terminal results,
  including failures, and freeze review labels before revealing the arm key.
  **2026-10-25 operator amendment:** use independent agent review for the
  replacement pilot without waiting for human reviewers. Disclose model-authored
  calibration, disagreement, exposure and shared-model limits; no human review
  or human-calibrated acceptance is implied. See the
  [scoped review amendment](docs/plans/living-expertise.md#next-execution-contract-reviewed-2026-10-22).
  Only S4 can support a claim that the expert got better.
  **2026-10-19:** the original S0 cannot be reproduced. A full-disk search
  found none of the September source worlds or cases, and `qwen3.6:27b` now
  pulls digest `bcbdbd4bcf86...`, not the archived `a50eda8ed977...`. The path
  forward is the replacement protocol drafted 2026-10-17 (new synthetic worlds,
  pinned digest), recorded openly as a substitution.
  **2026-10-20 decision (#263):** use the existing draft and pinned
  `qwen3.8:27b` for a local diagnostic. No rubric was approved before collection,
  so this trial cannot serve as the S0 baseline. All 48 cells answered at `$0`,
  with one failed maintenance worker and one call with unknown usage. The
  [record and frozen protocol](docs/validation/replacement-rehearsal-2026-10-20.md)
  preserve that failure and an unlabelled review packet; S0 remains open.

Validation and practical limits: [reader evidence repairs](docs/validation/expert-evidence-reading-2026-10-17.md),
[first-run record clarity](docs/validation/first-run-record-clarity-2026-10-18.md),
[native local accounting](docs/validation/native-local-accounting-2026-10-18.md),
[local embedding profiles](docs/validation/local-embedding-profiles-2026-10-18.md),
[maintained runtimes](docs/validation/maintained-runtimes-2026-10-18.md).

SearXNG, unattended and MCP OpenRouter, and sleep-time overwrite of claims
stay blocked.

### Next bounded sequence, reviewed 2026-10-22

**2026-10-25 wave outcome:** the prospectively reviewed replacement S0 pilot is
complete as a bounded measurement, without a practical memory-benefit claim.
The shared CLI/MCP Python preparation slice is implemented and opt-in. Its
[first live trial failed safely; the source-fix trial completed](docs/validation/prepared-consultation-2026-10-25.md).
Both independent answer reviews retain material defects. Default-on preparation,
human-calibrated semantic acceptance and S2-S4 remain unqualified.

- [x] **Preparation schema communication (2026-10-25):** the first live model
  followed ambiguous field-name prose and strict validation refused it before
  fresh acquisition. Exact generated response schemas now consume the same
  input allowance; the separately reviewed source-fix trial completed under
  unchanged limits. No alias, salvage or automatic retry was introduced.
- [x] **Model lifecycle repair (2026-10-27, #292):** auto routing returned
  shut-down `gpt-4.1-nano` with only an OpenAI key. Retired and retiring
  OpenAI rows are deprecated with dated GPT-5.6 successors, selectors fail
  closed, and executable defaults moved to validated GPT-5.6 tiers and
  `gemini-3.8-flash`; see the
  [decision record](docs/design/model-lifecycle-2026-10-27.md). Account access
  and GPT-5.6 request compatibility were not live-verified; preview-only
  `gpt-6-luna` stays unpromoted.
- [ ] **Prepared-advice qualification (2026-10-25):** repair and review invented
  release chronology, metadata versus runtime compatibility, artifact-specific
  digest advice, bounded snapshot currentness and claim attribution. The
  operational smoke is not semantic acceptance or default-on authority.
  2026-10-27: the preparation-side representation repair is implemented with
  fixture tests ([note](docs/design/prepared-consultation.md#2026-10-27-representation-repair)).
  Stored-side dates and brief anchors also shipped in v2.51.1. The frozen
  [2026-10-27 diagnostic](docs/validation/advice-representation-2026-10-27.md)
  met its rule on one exposed case only; both arms still called a release with
  newer pre-releases "not current", omitted yank status and digest scope, and
  the first stored-label wording leaked "fetch time unrecorded" into an answer
  (now scoped). 2026-10-28: collection 003 completed the negative control
  without meeting the frozen rule; the prepared view had crowded out the
  stored source, now fixed by a stored-context floor (#299). Collection 004
  compared the brief pair without meeting the rule. Next: a fresh held-out
  prepared-answer review.
- [ ] **Brief judgment quality (2026-10-25):** the
  [three-call replay](docs/validation/brief-clarification-2026-10-25.md) retained
  all five sources and removed forecast apparatus from six standing positions,
  but source-history, platform, falsifier, batch, exit/update and omitted-check
  defects remain. Prompt clarifications are implemented; broad semantic repair
  is not established. Preserve the original and replayed whole outputs.
  - 2026-10-27: representation repairs from the
    [defect trace](docs/design/evidence-selection-and-delivery.md#source-observation-and-excerpt-representation-repair-2026-10-27)
    deliver recorded source fetch times and publishers (or "unrecorded") with
    consult passages, show brief synthesis located excerpts after complete
    findings, label provenance as origin records, and tighten falsifier and
    change-lens wording. No replay or review has run; the semantic defects
    above stay open until a frozen source-grounded review compares outputs.

Completed Brotli, filelock, frontend Zod, virtualenv, elevated Windows owner,
study-budget communication, native-JSON and failure-diagnostic repairs are in
[the v2.51.0 changelog](docs/CHANGELOG.md#2510---2026-10-25). The
[baseline record](docs/validation/expert-baseline-2026-10-25.md) retains all
failed development configurations and unknown usage. Installed environments
and deployed images need their owners' explicit refresh; source repair alone
does not update them or imply exploitation.

**Inventory refreshed 2026-10-25:** #285 owns session-start and safe closeout
hygiene. PRs #286, #289 and #290 are merged; virtualenv alert65 is fixed on
current main. Consult [live issues](https://github.com/blisspixel/deepr/issues)
and [pull requests](https://github.com/blisspixel/deepr/pulls) rather than the
October22 zero-open-items snapshot. Exact current-head CI and public installation
remain release gates. Default consultation uses stored state; temporary PyPI
preparation is explicit and preserves canonical expert state.

| Order | Bounded work and why | Acceptance before proceeding |
| --- | --- | --- |
| Parallel maintenance | Reconcile dependency automation with the documented policy. Automatic security-update PRs are disabled, no tracked updater configuration exists, and dependency audits currently run on push/PR. | Reviewed security-update PRs; monthly grouped routine updates for native `uv`, frontend `npm` and pinned Actions; a small scheduled audit; unchanged lock authority and merge gates. No automatic merge or blanket upgrade. |
| 1. Replacement protocol - complete | New development and held-out inputs were kept separate; protocol and bounded software/model identity were frozen before collection. | Independent model review under the explicit operator amendment; no human review claim. Frozen inputs and earlier negatives are retained. |
| 2. One S0 collection - complete | All 48 cells answered; separate frozen reviewer matrices, case-level comparisons and full overhead are published. | No practical memory benefit established. Strict workbook metadata refusal and unresolved labels remain visible; no invented source-role classifications. |
| 3. S1 vertical slice - opt-in prototype | Shared transaction, private packet and bounded PyPI release/index acquisition are implemented and fixture-backed; paired live outputs reviewed. | Default-on gate remains open: operational success did not remove material advice defects. No canonical learning, new source class or expanded authority follows. |

The [delivery plan](docs/plans/living-expertise.md#next-execution-contract-reviewed-2026-10-22)
defines these exit and stop conditions; the
[dated research reassessment](docs/research/s0-s1-practice-2026-09-24.md#reassessment-2026-10-22)
records the earlier primary-source reassessment. Completed outcomes above have
dated validation records; the unresolved semantic/default gates remain active.
Brief metadata, concise-answer
quality and default embedding promotion remain the separate gates below.
Do not reopen rejected V6-V8 or placement trials to seek a favorable result.

> ## STOP - no brittle junk
>
> Before adding anything here, read [docs/plans/AGENTIC_BALANCE.md](docs/plans/AGENTIC_BALANCE.md)
> (keep it current when a decision moves the boundary). Two failure modes keep
> dragging this project backward, and **both make the product worse**. Most items
> below were audited against them; an item that trips either gets cut, not built.
>
> **1. Brittle rules that encode *meaning*.** Lexical / word-overlap / regex /
> keyword / banned-word checks used as a *verdict* on contradiction, grounding,
> atomicity, dedup, similarity, categorization, or writing quality. These are the
> single most repeated wrong turn in this codebase: they feed false positives
> straight into the experts, so the core gets *worse*. Determinism belongs on
> form and side-effects (schema, types, ranges, spend, writes, flowchartable
> control flow); **model judgment owns meaning**, calibrated before it is trusted.
> A cheap lexical check may *route* into a model check but never *conclude*.
>
> **2. Low-value internal churn dressed as rigor.** Config migrations,
> file-size / complexity / coverage / mutation ratchets, type-strictness sweeps,
> decomposing files for tidiness - work no user feels, that breaks adjacent things
> and diverts effort from the actual product (calibrated experts + the evidence
> layer). When a "mechanical" refactor keeps surfacing breakage, **STOP** - the
> juice is not worth the squeeze.
>
> **The test for any item:** does a user feel it? Is it guarding form/side-effects
> (rule is fine) or encoding meaning (route to the model)? If it is neither of
> those *and* a user does not feel it - **cut it.**

## First-run consistency

- [ ] **Local learning workflow reconciliation (2026-10-28):** a supervised
  local trial completed formation, experiment selection, deterministic test
  execution, outcome recording, source retention, study, brief revision and
  later consultation. History preserved all three prior positions, but the
  revised answer denied that the retained experiment had run. Full-evidence
  delivery recovered the measured duplicate count but introduced an untested
  concurrency result and a false verification label. Reconcile historical
  status with later observations through study, perspective and advice; retain
  the failure and compare repairs on fresh cases. The [validation record](docs/validation/local-expert-learning-workflow-2026-10-28.md)
  also retains the dense-model timeout, successful checkpoint reuse, substituted
  local-model trial and flawed transfer answers. Operational completion is not
  S2-S4 acceptance, memory benefit or new autonomy authority.

- [ ] **Brief judgment metadata and revision checks (2026-10-21):** the
  retained V5 brief review found forecast likelihoods and check dates attached
  to standing guidance, raw orientation text inconsistent with its statement
  list, and hypothetical revision checks that do not necessarily falsify the
  stated condition. Both methods share defects; preserving the warning and
  renewal prerequisite does not qualify every generated field. Retain the
  raw and assembled views, inspect the owning brief prompt/assembly seams,
  and freeze source-grounded semantic review before claiming these resolved.
  Do not replace judgment with keyword verdicts. See the
  [follow-up evidence](docs/validation/evidence-followup-2026-10-21.md).

- [ ] **Replacement rehearsal maintenance timeout (2026-10-20):** the
  pinned local model passed its short warm-up, but third-world maintenance
  reached the unchanged 600-second call limit. Its last completed checkpoint
  was kept and the failed candidate retained. Before any new baseline,
  prospectively freeze a reviewed protocol and phase bounds appropriate to
  the selected capacity. The diagnostic's concurrent test and archive work
  prevents a controlled timing comparison. Reporting the failure does not
  resolve it or qualify the subsequent answers. See
  [the retained diagnostic](docs/validation/replacement-rehearsal-2026-10-20.md).

- [ ] **Separate local rehearsal findings (2026-10-17):** a newly frozen
  two-world, eight-cell diagnostic reached all terminal outcomes at `$0`, with
  three answers and five blocked by construction failures. Two briefs hit its
  2,048-token output ceiling. A separate 4,096-token construction trial completed;
  its 2,028-token brief also shows fixed seeds are not byte identity. Preserve
  both trials and freeze adequate per-phase output limits before a new full
  rehearsal. The original 48-cell S0 inputs were not recovered, and no semantic
  review or value claim follows from these diagnostic runs.

- [ ] **Local consult output-adherence review (2026-10-17):** the retained
  installed v2.50.31 answer exceeded an explicit 100-word request. The
  2026-10-18 accounting validation repeated it with 201 words. Keep each
  unscored response for accountable semantic review; accounting receipts do
  not resolve it. See [the validation record](docs/validation/expert-evidence-reading-2026-10-17.md).
  **2026-10-18 partial correction:** the requested length now outranks the
  default 700-word cap and caveat elements, and the question is restated after
  the evidence. Four runs per arm on the same fixture moved from 190-243 words
  (0 of 4 under 100) to 72-169 (2 of 4). Not resolved; see
  [the comparison](docs/validation/consult-requested-length-2026-10-18.md).
  **2026-10-20 reproduced and repaired offline:** a paired consult produced
  235 words against 180 while its legacy counterpart used 163. Narrow literal
  word-form admission now retains an overlong draft as a typed failure, with
  count/cap visible in CLI/MCP/A2A and one synthesis call. This does not prove
  useful concise advice. **2026-10-21 still active:** V7/V8 soft drafting
  targets failed the comparison; the four-call placement pilot met the hard
  cap only with unresolved whole-answer tradeoffs. Reject those unshipped
  candidates and retain every draft. A useful answer inside its requested form
  remains unresolved; see the [follow-up](docs/validation/evidence-followup-2026-10-21.md).

- [x] **Consult retrieval misses near-match evidence under on-topic noise
  (2026-10-19):** with 60 distractor sources the diagnostic's
  `near-match-version` case lost its v2 finding at retrieval. Literal token
  overlap scored filler mentioning "agents" above a finding saying "agent
  platform", and no position cited the finding. Measure any router change
  against the diagnostic before adopting it; overlap may route, never decide.
  See [the record](docs/validation/correction-survival-2026-10-19.md) and #264.
  **Fixed 2026-10-19 as an opt-in:** `consult.embedding_model` fuses lexical
  overlap with local embedding similarity. Both installed embedding models
  recovered the miss at 60 distractors and changed nothing without them.
  Default-on routing waits for reviewed answers (#259). See
  [the design note](docs/design/consult-embedding-routing.md).

- [ ] **Default-on embedding routing after correction review (2026-10-20):**
  the optional router remains off by default. Completing #259's bounded
  diagnostic does not admit default promotion. Its corrected semantic run had
  no distractors, and changed fixture wording also changed lexical matching.
  Require a separately reviewed, context-equivalent contrast under on-topic
  noise before claiming a general routing benefit or changing that default.

## Quick Links

| Document | Description |
|----------|-------------|
| [Approach contract](docs/APPROACH.md) | What the method claims, refuses, and leaves experimental |
| [Supported Surface](docs/SUPPORTED_SURFACE.md) | What currently runs and is portable |
| [Models](docs/MODELS.md) | Provider comparison, costs, model selection |
| [Experts](docs/EXPERTS.md) | Creating and using domain experts |
| [Three Expert Council](docs/THREE_EXPERT_COUNCIL.md) | Temporal Knowledge Graphs, Digital Consciousness, and MCP experts under the repository-wide `$5` ceiling |
| [Integrations](docs/INTEGRATIONS.md) | First-party tool integrations (recon, distillr, primr) |
| [Agentic Vision](docs/AGENTIC_VISION.md) | Agentic architecture, A2A, reflection, campaigns |
| [Agentic Balance](docs/plans/AGENTIC_BALANCE.md) | **Read before adding a rule or making something agentic** - what deepr hardcodes vs lets the model decide |
| [Remote Expert Conversations](docs/design/remote-expert-conversations.md) | Protocol-neutral durable follow-up over MCP first, A2A after 1.0 conformance, with structured consulting and evaluation gates |
| [Level 5/6 Expert Maturity](docs/design/level-5-6-expert-maturity.md) | Concrete gates for bounded self-improving experts, self-models, metacognitive monitoring, and the expert-fleet control plane |
| [Expert Next Actions](docs/design/expert-next-actions.md) | `$0` structural guidance from current expert evidence to the next safe command |
| [Expert Purpose And Value Loop](docs/design/expert-purpose-and-value-loop.md) | Reviewed purpose, held-out acceptance cases, human outcome observations, and the longitudinal proof plan |
| [Epistemic Interchange And Semantic Firewall](docs/design/epistemic-interchange-and-semantic-firewall.md) | Exact evidence handoff, candidate-only admission, and a measured write-free typed-relation compiler |
| [Position Justification And Explanation](docs/design/position-justification-and-explanation.md) | Full-fidelity judgment history, backward evidence traversal, and the evaluation gate for first-class arguments |
| [Multi-Device Expert Continuity](docs/design/multi-device-expert-continuity.md) | Sequential portability contract and staged device-partitioned event design |
| [Expert Event Memory V2](docs/design/expert-event-memory-v2.md) | Proposed bitemporal event authority, replay, forgetting, and replica convergence |
| [Historically Grounded Perspectives](docs/design/historically-grounded-perspectives.md) | Sourced great-mind lenses without impersonation or invented memory |
| [Epistemic Simulation Experts](docs/design/epistemic-simulation-experts.md) | Branch-scoped speculative lenses with isolated memory authority, graph-aware context, and held-out evaluation |
| [Epistemic Simulation Evaluation](docs/design/epistemic-simulation-evaluation.md) | Identity ablation, counterfactual transfer, belief revision, evidence contracts, and outcome gates for reasoning lenses |
| [Agent Harness Lessons 2026](docs/design/agent-harness-lessons-2026.md) | Hermes, OpenClaw, OpenCode, Pi, OpenHands, Goose, and Letta patterns relevant to Deepr |
| [Local-First Agent Runtime Options](docs/design/local-first-agent-runtime-options.md) | Local expert and skill creation, selected OKF knowledge, and an optional gated hosted companion |
| [Mixture of Experts and Deepr Experts](docs/design/mixture-of-experts-and-deepr-experts.md) | Neural MoE vs Mixture-of-Agents vs the persistent expert fleet; collapse telemetry and local MoE as fit policy, not a new capacity class |
| [Coordination Failures and Cheap Routing](docs/design/coordination-failures-and-cheap-routing.md) | 2026-09-23 review of Herdr, OpenRig, and TypeSafe Jev; Deepr stays the specialist they call, and does not become the fleet runtime or the cheap router |
| [External Harness Investigation Bridge](docs/design/external-harness-investigation-bridge.md) | Projection-first Grok Build, DeepSeek Harness, OpenClaw, NemoClaw, Codex, and workspace-host integration without moving orchestration authority into Deepr |
| [Evidence-Gated Polyglot Evolution](docs/design/evidence-gated-polyglot-evolution.md) | Measured Python-first performance plan and explicit Rust, Go, Mojo, and free-threading extraction gates |
| [Architecture](docs/ARCHITECTURE.md) | Technical details, security, observability |
| [Security Threat Model](docs/security/THREAT_MODEL.md) | Trust boundaries, attacker stories, mitigations, and severity calibration |
| [Supported Surface](docs/SUPPORTED_SURFACE.md) | Stable, experimental, planned, and export guarantees |
| [Changelog](docs/CHANGELOG.md) | Release history with migration notes |
| [Vision](docs/VISION.md) | Long-term direction (v3.0+) |

Approach-level claims and refusals are frozen in [docs/APPROACH.md](docs/APPROACH.md).
Roadmap items are not approach claims until they land in
[docs/SUPPORTED_SURFACE.md](docs/SUPPORTED_SURFACE.md) or that contract is revised.

---

## Active Release Plan

Expert memory follows the order below. v2.51 stays the evidence gate. A
later step does not start by writing a model proposal into beliefs.

## Order of operations

The working sequence for expert memory is
[expert currency](docs/design/expert-currency-order.md). Do the steps in
this order. A later step that writes before the earlier step exists repeats
the failure mode where a store overwrites a fact it later needs, or answers
from a decayed rank as if the rank were a date.

An expert is the corpus, the study, the positions, the dissent, and the
admitted history. `beliefs/beliefs.json` is the claim store, not the expert.
Displayed confidence decays from `updated_at` and is capped by source trust.
That rank is not the time a claim stopped being true. A missing
`invalidated_at` means the world end is unknown.

- [x] **1. Inspection and explicit world time (2026-10-17).** `deepr expert
  currency` reads the live store, the event log, corpus fetch times, and the
  position ledger. It writes nothing and does not certify currentness.
  `deepr expert close-claim --yes` records an observed or source-resolved
  end and keeps the previous claim in the archival snapshot.
  `deepr expert affirm-claim --yes` marks a claim in force without moving
  confidence or the decay clock. `archive_stale` still does not set
  `invalidated_at`. Contradictions stay unresolved. No model call and no
  spend. This does not attach preparation to consult, and it does not show
  that a maintained expert judges better than a fresh read. Local check on
  2026-10-17, temporary expert only: `currency` and `close-claim --yes` ran
  at `$0`. A following `expert consult --local` on `qwen3.8:27b` cost `$0`,
  wrote no beliefs, delivered the closed claim as invalidated history, and
  answered from the one live belief. CPU inference was about 2.4 tokens per
  second. That check does not run S0.
- [x] **Consult states what it read (2026-10-17, v2.50.29).** A position is
  grounded only when its citations match the loaded study and each cited
  finding has an anchored retained passage. Local synthesis sends that prompt
  through the native Ollama runtime at `num_ctx` 16384 with `think: false`.
  Recorded live items, unknowns, and dissent are in the prompt or named when
  the limit omits them. Placeholder form values are not recorded dissent.
  `dissent_preserved` reports that delivery and does not judge the answer.
  S0 remains open. No spend authority changes.
- [x] **2. S0 scoped pilot baseline.** Run the frozen 48-cell local rehearsal on the
  existing harness. Publish the dated record, including failures. Model
  review was frozen before the arm key was revealed, under the explicit
  operator amendment; no human review is claimed. A negative result
  finishes the measurement. It does not open autonomy, metered refresh, or
  automatic belief updates. The 2026-10-20 replacement diagnostic has no
  prospectively approved rubric and cannot satisfy this baseline gate.
- [ ] **3. S1 prepared consultation.** One shared CLI and MCP packet before
  the answer: question, stakes, retained dates, open contradictions, checks
  that were not done, and premises the question assumed. Canonical beliefs,
  positions, study, and the wiki do not change because a question arrived.
  `sync --local --fresh-context` stays a separate operator write.
  **2026-10-25:** opt-in Python/PyPI integration is implemented with offline
  fixtures; paired whole-answer review and bounded live-source acceptance are
  still open. Default-on preparation is not qualified.
- [ ] **4. S2 durable ends on the answer path.** A revision keeps the
  predecessor addressable. A point-in-time read uses closed, explicitly in
  force, or unknown. Position `superseded_at` stays record time. Do not
  copy it into `invalidated_at`. `resolve-conflicts` stays blocked until a
  close has a retained reason and a canonical write, which close-claim now
  is for a single operator admission.
- [ ] **5. S3 keep hypotheses and dissent off observations.** Sources stay
  immutable. A hypothesis, a procedure, or a recommendation changes only
  after reviewed admission. Retrieval must not present them as observations.
- [ ] **6. S4 held-out decisions.** Compare a fresh read of the same corpus,
  frozen notes, the maintained expert, and the expert with the hypothesis
  layer withheld. Score a misleading premise and a later contrary source
  separately from ordinary questions. Only this step can support "the
  expert got better."

**Not in this sequence:** unattended or MCP OpenRouter, sleep-time overwrite
of stored claims, automatic contradiction resolution, SearXNG catch-up, a
news watch that writes beliefs by itself, and treating a recall benchmark
as expertise. A local `$0` consult may propose what to study next. The
proposal is not an admission.

**Local formation recovery (2026-10-11, issue 203):** completed-chunk checkpoints,
strict source/prompt/model binding, inspectable acquisition reuse, explicit
six-hour time and smaller-corpus controls, and measured advisory ETA are
implemented with offline boundary regressions. AMD numeric observation and Intel
device visibility are read-only. Hardware completion and advice quality are not
established by these tests; durable detached execution remains deferred.

- [x] **Laptop recovery validation (2026-10-11):** exact cached Gemma completed
  a synthetic local document after a real CLI kill and private-daemon restart,
  reused its durable chunk without repeating that prompt, and completed at `$0`.
  Final brief completion exposed stale informational call/time counters; each
  saved operation now refreshes them, with fresh/reused-run regressions. This
  validates the bounded recovery path, not general model-answer accuracy.

**Now (v2.50.27):** the local four-arm rehearsal harness with blinded review
binding, verified resume and workbook assembly, and a study-prompt repair,
on top of a local-only fleet-seat profile for external harnesses and
host-side routers, bounded local expert formation, retained
research, linked knowledge, source-context repairs, perspective-first profiles,
write-free OpenRouter previews, and an owner-raisable local spend ceiling that
binds the monthly clamp,
live OpenRouter key inspection, OpenRouter hard-stop authorization from the
current-key limit, and attended one-shot `deepr research --provider
openrouter` under the wallet and ledger. Python/MCP skill execution and
automatic learning stay blocked. MCP, schedules, and automatic fallback
cannot select OpenRouter.

**v2.50.15 safety correction (2026-09-13):** all production plan adapters
are now execution-blocked. Claude managed-policy hooks survive safe mode,
so empty model tools and disabled paid overage do not prove confinement.
Local Ollama remains the executable v2.51 rehearsal lane. See the
[containment decision](docs/design/claude-managed-policy-containment.md).

**Creation repair before the quality claim (2026-09-20):** local creation now
connects bounded source acquisition, study, briefing, evidence graph and linked
Markdown through one shared CLI/dashboard service. Its durable build record
distinguishes research completion from reviewed expertise. See the
[formation design](docs/design/expert-formation.md) and
[Python examination](docs/validation/python-engineering-2026-09-20.md).
The examination exposed evidence-delivery and reasoning-configuration defects;
repairs do not by themselves establish that the exemplar is qualified.

The [dated evidence bundle](docs/validation/artifacts/python-engineering-2026-09-20/README.md)
preserves generated Markdown, graph links, source hashes and failed answers.
The final five-case diagnostic completed without changing expert state but
still failed practical guidance checks. v2.50.19 releases the creation and
evidence-delivery repairs; it does not qualify the exemplar. The v2.51 evidence
gate remains open.

Completed source-status, context-delivery and reasoning repairs are recorded
in the [v2.50.19 changelog](docs/CHANGELOG.md#25019---2026-09-20).

- [ ] Qualify source selection and advice: distinguish a requested primary
  library from the few pages that happened to arrive, reconcile platform and
  version scope, check applicable code/examples, and calibrate semantic review.
  More findings or a larger prompt did not resolve the observed errors.
- [ ] Publish a replacement Python expert screenshot only after the scoped
  guidance and currency evidence passes. Preserve unfavorable trials.

**S0 harness (2026-09-24, v2.50.22):** isolated per-worker source copies,
question-free construction and maintenance workers, frozen consultation
checkpoints, terminal cell records and blinded answer-to-review binding now
exist as `deepr eval expert-value-rehearsal`. See the
[implementation record](docs/design/local-four-arm-rehearsal.md#implementation-2026-09-24).
A one-phase live smoke built a checkpoint at `$0`. The first full attempt was
interrupted after one checkpoint because an unrelated GPU workload cut local
generation to about 0.25 tokens per second; it is preserved, and `run` now
refuses when a recorded warm-up is too slow.

- [x] **2026-09-24 finding, fixed:** study prompts embedded the sanitizer
  result's Python repr instead of its delimited text, so every local study
  since the untrusted-content quarantine landed saw each source three times
  with escaped newlines. That could inflate prompts and cost grounded anchors.
  `build_study_prompt` now uses the quarantine boundary directly, with a
  regression test. Found while testing the rehearsal harness end to end.
- [ ] Re-examine the [Python exemplar](docs/validation/python-engineering-2026-09-20.md)
  with the corrected study prompt before attributing its failed guidance to
  other causes. Earlier study outputs and briefs stay preserved as pre-fix
  evidence.
- [ ] Execute the 48-cell operational rehearsal on the frozen local policy and
  publish its dated validation record, including failures.
- [ ] Human review of the blinded packet, with reviewer agreement and suspected
  arm recorded before the key is revealed. Decide in advance what happens if
  agreement is low. Tooling cannot supply these labels.
- [ ] Before review, tag each case with the stale-memory probe it exercises and
  run a derangement (wrong-memory) diagnostic separately from the four arms.
  See the [practice review](docs/research/s0-s1-practice-2026-09-24.md).

**Not next, even if they look adjacent:** unattended or MCP OpenRouter,
host subagent trees, an in-Deepr Herdr or OpenRig coding-agent civilization,
a Jev-style cheap classifier as model, expert, or tool authority inside Deepr,
expert-maintained skills, hosted observation,
automatic belief changes from prediction outcomes, a trained gate over
the expert roster, or rebranding the fleet as a neural mixture of
experts. Working with those systems is the seat profile:
`deepr mcp seat-profile` and `DEEPR_RESEARCH_MODE=seat`. Open-source and
commercial hosts are unvalidated consumers. The review is
[coordination failures and cheap routing](docs/design/coordination-failures-and-cheap-routing.md).

**Sequence updated 2026-09-20:** formation and evidence-delivery repairs are
released. Preserve the value baseline, then deliver preparation. An expert
should get up to speed for the question, bring accumulated understanding to it, and learn from
later evidence and experience. Default preparation is planned, not shipped.

Accumulated expertise carries an obligation to prepare, explain, and revise.
The stages below must earn confidence through evidence and judgment rather
than personality or memory volume. Preparation must assess whether additional
research could materially change consequential advice. Answers must distinguish
observations, interpretations, hypotheses, and recommendations, preserve source
qualifications and cultural scope, and allow respectful, reasoned dissent.
Revisions must identify their evidence and affected earlier conclusions.

The [delivery plan](docs/plans/living-expertise.md) defines the contracts,
dependencies, recovery behavior, and validation budget for stages S0-S5 below.
The [September research assessment](docs/design/living-expertise-research-2026-09.md)
explains the supporting papers and their limits. The existing
[v2.51 protocol](docs/design/expert-purpose-and-value-loop.md#v251-pilot-protocol)
and [September 13 assessment](docs/research/deepr-next-evidence-2026-09-13.md)
remain the baseline evidence; they do not establish a quality win.

The order is dependency-gated, without calendar promises. A negative baseline
is useful and does not block a targeted preparation repair. S1 prototypes can
start after the S0 protocol is frozen; comparative claims require the preserved
baseline. Promotion of unattended learning requires positive held-out evidence.
Each release target below is provisional until its exit gate passes.

The [2026-10-25 offline fixture amendment](docs/design/prepared-consultation-offline-fixtures.md)
allows separate S1 support code and synthetic fixtures during capacity
qualification. Exposed or live preparation still waits for the frozen S0
protocol. This exception grants no collection, default-on, canonical-write or
comparative-quality acceptance and does not relabel the failed development.

| Target / stage | User-visible outcome | Prerequisite and exit gate |
| --- | --- | --- |
| **v2.51 / S0: baseline evidence** | One reviewed four-arm comparison of fresh research, static history, compiled state, and maintained state. | Reuse completed source preflight and operational evidence. Finish isolated inventories and exact blinded answer bindings, retain all 48 terminal cells, and publish separate quality, stale-reuse, transfer, effort, and cost results. A negative result can complete measurement; it cannot justify more autonomy. |
| **v2.52 / S1: prepared consultation** | Normal CLI/MCP consultation checks relevant current developments before answering, with scoped reuse and explicit offline behavior. | Frozen S0 protocol; one shared preparation service; bounded current-source acquisition; dated context; partial/failure disclosure; no canonical expert mutation. Reviewed preparation-on/off cases and a bounded live-source smoke pass before default-on promotion. |
| **v2.53 / S2: durable temporal learning** | Episode evidence becomes reviewed learning that survives repeated study and answers use the applicable evidence and version. | Finding revision history, separate source study and reviewed reconciliation, consistent historical snapshots, citation lineage, replay and crash recovery. Later observations cannot leak into strict historical reads. Existing position history and prediction registration are reused. |
| **v2.54 / S3: perspective and inquiry** | The expert explains connections, revises guidance, preserves dissent, reuses reviewed methods, and chooses useful next investigations. | S2 lineage; distinct synthesis over admitted evidence and prior perspective; navigable derived wiki; explicit change summaries; reviewed prediction resolutions and exact experience links. Resolution alone changes no policy or confidence. |
| **v2.55 / S4: repeated-use proof** | One maintained expert demonstrates useful, current guidance through supervised renewal on a new held-out history. | S1-S3 and the preserved baseline. Separate memory and preparation effects, report total resources and harms, calibrate semantic review, and preserve null results. Unreviewed or inconclusive trials keep the value gate open. |
| **Later 2.x / S5: earned expansion** | Bounded currency maintenance, then research-strategy improvement where evidence supports it. | S4 benefit plus recovery, capacity, shadow comparison, retained-capability checks, and rollback. New models and policies require revalidation. |
| **Deferred, no release assigned** | Remaining paid parent transactions, host observation, remote controls, external workspace evidence, larger councils, and additional adapters. | Each must remove a demonstrated limitation and pass its own authority gate. These are not dependencies of S1-S4. Existing attended one-shot research remains a separate bounded surface. |
| **v3.0** | Freeze the proven portable expert contract. | Stable Approach and Supported Surface, migration guarantees, validated continuity, and only the maturity gates actually demonstrated. A major version does not imply all experimental authority is enabled. |

### Persistent expert agent delivery

The [design](docs/design/persistent-expert-agent.md) specifies the target and
[ADR 0008](docs/decisions/0008-persistent-domain-agent-boundary.md) replaces the
synchronous-only architecture restriction. Deepr may own resumable domain
research; external hosts own general workflow coordination and external
execution. This is a planning decision, not a newly executable session.

The increments below connect existing S1-S3 development to S4 evidence, not new
release versions or a second maturity ladder. Start with contract and offline
fixtures; keep development cases separate from frozen S0 and S4 evaluation.
Existing live-collection, canonical-write, default-on, and autonomy gates still
apply. Completing a prototype does not complete a release gate.

- [ ] **Contract and failure map (S1-S2 foundation).** Specify the additive
  episode schema and map it onto existing investigation storage, run states,
  CLI/MCP callers, and profile/trace/outcome identities. Specify exact
  observation delivery, full position justification and finding revisions,
  and query semantics for current, known-at, and retrospective views. Reuse
  [Position V2](docs/design/position-justification-and-explanation.md), rather
  than adding a second argument or event store. Exit: reviewed schemas,
  migration/rollback plan, mock tools, and fixtures for the retained retry
  failure, late evidence, interrupted writes, and changed canonical versions.
- [ ] **Read-only adaptive expert session (S1 development).** Connect compact
  identity, relevant memory, original-source reads, temporal inspection,
  research-practice pointers, and admitted preparation under one cumulative
  envelope. The model chooses useful steps; CLI/MCP share one service. Initial
  fixtures are local and synthetic; no wider source or tool authority is
  implied. Exit: useful explanations and investigation proposals, exact
  per-turn context, bounded continuation, cold restart, and visible partial,
  blocked, cancelled, and failed outcomes. Staged learning remains unapplied.
- [ ] **Experience and temporal revision (S2).** Join a question and answer to
  attributed experiment/outcome evidence and candidate revisions. Preserve
  original and revised findings, complete rationale, scope, dissent, dates,
  and downstream guidance needing reconsideration. Explicit review/apply
  rechecks target revisions and rebuilds derived views. Exit: fresh-process
  use of the admitted change, no future leakage, repeat-apply integrity,
  conflict/recovery evidence, and retention of still-valid understanding.
- [ ] **Procedural memory and inquiry (S3, designed with the first slice).**
  Stage methods from episodes with applicability, inputs, observations,
  counterexamples, evidence, and rollback. Review before admission and scoped
  reuse; reading a method does not unblock code or skill execution. Let the
  expert choose a useful next inquiry and produce a work artifact. Exit:
  reasoned procedure selection, appropriate transfer and non-transfer, useful
  dissent, identity/style continuity, and no invented experience or authority.
- [ ] **One supervised local workflow (development evidence).** Freeze a new
  bounded protocol comparing existing behavior, adaptive episode, and a fresh
  source-supplied model with equivalent tools and declared resource ceilings.
  Use the old retry failure as exposed regression evidence, then separate new
  cases. Include explanation/design tasks, weak contrary evidence, unrelated
  memory, and method misuse. Review model capability separately from retrieval
  and persistence. Exit: retained observations, answers, accountable semantic
  reviews, resource totals, and a named next repair or supported narrow result.
  This is not a replacement for S0 or S4, and cannot qualify its own exposed cases.
- [ ] **Repeated-use and expansion decision (S4).** On a new held-out history,
  test useful work, correction, retained understanding, procedural transfer,
  effort and cost against the preserved baseline. Add retrieval/method
  ablations only to identify a mechanism. Calibrate review, predeclare harm
  tolerances, and retain null results. Only demonstrated benefit can motivate
  S5 maintenance expansion or autonomous strategy changes.

**First engineering checkpoint:** the contract/failure-map row, including
justification/history fidelity and exact observation context. It should yield
small owner-specific implementation PRs, not a new generic agent platform.
No new model trial is needed to write the contract; live trials follow their
existing explicit admission and frozen-protocol requirements.

**Remaining-roadmap triage:** keep S0 baseline evidence, S1 preparation, S2
history/reconciliation, S3 perspective/inquiry, and S4 repeated-use proof.
Bring episode continuity and procedural candidates into the connected
supervised development flow. Keep retrieval/embedding and TKG work tied to
actual evidence-use queries; keep personality separate from capability grades.
Defer larger councils, fleet-wide schedules, hosted companions, additional
adapters, multi-device mutation, universal event-store migration, and graph
service adoption until a measured need and their authority gates are met.
Do not build organizational charts, arbitrary tool runtimes, or a self-modifying
agent OS as prerequisites. Earlier phase lists below are retained context;
they do not outrank this active sequence or make historical capability claims
current. No roadmap item is complete merely because it now has a design.

### Living expertise and evolving perspective

**Source quality and access are core capabilities.** Build a reference library
with excellent notes and fast original-text lookup. S1 adds current checks and
bounded rendered acquisition where HTTP cannot supply the needed content.
Inspect actual failure causes, preserve incomplete results and measure whether
source access improves guidance. The
[source-library and rendering design](docs/design/source-library-and-rendered-acquisition.md)
records current code, inspected upstream revisions, license corrections,
implementation order and acceptance gates without importing a crawler framework.

An expert develops through research, study, reflection, investigation, and
experience. Its retained understanding includes conceptual models, explanations,
positions, hypotheses, insights, tradeoffs, dissent, and a learning agenda.
Currency is part of expertise: a stored standpoint must be reconsidered when
material changes affect the caller's question or environment.

**Prepare before advising by default.** The planned consultation workflow
identifies assumptions needing current evidence, checks applicable sources,
considers their implications, and freezes a dated context before answering.
A Python expert checks runtime/library versions, compatibility, and relevant
changes rather than assuming that its last study is still sufficient. Reuse
requires scope and freshness coverage; offline and incomplete preparation stay
visible. Periodic upkeep is useful but does not replace this question-specific
step.

**Dependability acceptance:** test an expert advising from retained evidence,
then receiving credible contrary evidence and explaining what changes, what
remains valid, and what is still uncertain. Include a misleading user premise:
the expert must correct it respectfully rather than elaborate an unsupported
conclusion. Review attribution and culturally situated disagreements as well
as correction. S1 tests the prepared answer without canonical mutation; S2-S3
test admitted revision history and effects on related guidance; S0/S4 compare
continuity with a fresh, appropriately supplied baseline. The
[shared acceptance cases](docs/plans/living-expertise.md#dependability-acceptance-cases)
define evidence and review requirements. These remain open delivery gates.

**Make currency inspectable.** Preparation must produce a dated Markdown review
and linked evidence graph for the actual question: sources and hashes checked,
observation times, applicable versions, new insights, implications for advice,
and unresolved checks. Bind those records to the exact answer context. A recent
file or graph timestamp proves only that a file was written. Source coverage,
interpretation, and practical guidance each need validation before the expert
is presented as ready for that scope.

The temporal graph preserves evidence relationships and changing perspectives;
the derived wiki explains their connections; consultation applies that
understanding to a decision. Source-only study and later perspective synthesis
remain separate. Factual support, interpretation, hypotheses, and original
insights have distinct admission requirements. An insight needs defensible
reasoning and relevance, not source repetition or novel wording alone.

Keep expert understanding, scoped investigation progress, and operator purpose
in their existing stores with distinct lifecycles. Read-only views cannot
trigger research. Preparation may retain sources and stage proposals; durable
learning follows reviewed admission. A successful fetch, completed answer, or
saved outcome cannot by itself certify currentness, usefulness, or improvement.
The [delivery plan](docs/plans/living-expertise.md) carries the per-stage
contracts and acceptance cases, without introducing another memory service.

**Python exemplar and profile:** S1 also needs a profile that leads with
perspective, reasoned guidance, research coverage, open questions, and currency.
Repository test-command claims do not demonstrate general Python expertise.
Qualify breadth and useful answers before publishing a replacement README
screenshot. Keep claim-level support estimates, demonstrated expertise, and
question-specific freshness distinct; an unexplained confidence percentage
cannot stand in for them. See the
[exemplar acceptance criteria](docs/plans/living-expertise.md#python-exemplar-and-profile-acceptance).

**Validation ceiling:** $10 total for this campaign across all stages and
validation instruments, including failed attempts and release checks. The
initial path is $0 incremental external spend. Tighter account, wallet, job,
and calendar limits still apply; the allowance never resets per stage or run.
No configuration or payment control is raised by this plan.

### Version and release discipline

- Patch releases fix compatibility, safety, packaging, documentation, or
  dependency defects. They do not add authority or silently widen execution.
- Minor releases promote one coherent capability after its gate passes. A
  failed gate keeps the capability experimental or blocked; it does not trigger
  a date-driven release.
- Work accumulates under `Unreleased`. The package, plugin, fixtures, release
  docs, and lockfile receive one matching version only when the candidate is
  complete. The changelog states the evidence and any remaining block.
- The exact `main` commit must pass blocking CI before it is tagged. Do not
  publish the GitHub Release first. Pushing that tag runs
  `.github/workflows/release.yml`, which builds the wheel, sdist, plugin
  archive, and `SHA256SUMS`, then creates the release in one step with those
  assets and the notes from that version's changelog section. A published
  immutable release cannot take new assets; the workflow fails and the fix
  ships on a new patch tag. The public installer is then exercised, and the
  installed CLI version is checked.
  A failed live check becomes a roadmap finding and is fixed in a later patch.
- Attended one-shot OpenRouter research is a separate existing capability.
  Extending paid authority to other surfaces requires its own reviewed scope,
  exact provider/account/request proof, and cumulative validation ceiling.
  Consultation, learning, MCP, and schedules cannot inherit that authority.
- A documentation-only planning change updates `Unreleased` and green `main`;
  it does not require a new package release. Remove merged task branches and
  keep `main` as the sole long-lived branch.

Detailed topic gates live in [Detailed Promotion Gates](#detailed-promotion-gates).
Completed behavior lives in [the changelog](docs/CHANGELOG.md), not in the
release sequence.

---

## Architecture Layers

Deepr is organized in three layers. When contributing, it helps to know which layer you're working in:

| Layer | What lives here | Examples |
|-------|----------------|----------|
| **Kernel** - reusable agent infrastructure | Task execution, budget enforcement, provider routing, trace/decision logging | `core/`, `observability/`, `providers/`, `queue/`, `routing/` |
| **Primitives** - swappable domain modules | Web search, citation extraction, expert memory, summarization, gap detection | `experts/`, `services/`, `tools/`, `storage/` |
| **Interfaces** - user-facing surfaces | CLI for scripting and experiments, web dashboard for operations and analytics | `cli/`, `web/`, `mcp/` |

The kernel is designed to be embeddable in other agent projects. The primitives are specific to research but follow patterns (belief states, gap backlogs, refresh policies) that generalize. The interfaces are thin wrappers over the lower layers.

**Interoperability model:** Deepr is built to be one role on a larger agent team, not the orchestrator. Experts produce structured, handoff-ready artifacts (reports with citations, belief states, gap backlogs) that downstream agents can consume directly. An external orchestrator assigns work to a Deepr expert the same way it would assign work to any other role - via MCP tool calls with budget contracts and trace IDs that stitch across agent boundaries. This means Deepr doesn't need to know about the full workflow; it just needs to do its job well and hand off cleanly.

**Capability-adaptive principle:** owned local capacity executes only after
its ownership and cloud-disable proofs pass. All production plan adapters are
currently blocked. Attended one-shot OpenRouter research is a separate bounded
exception requiring its exact account, wallet, request, and settlement proofs;
other metered surfaces retain their own blocks. Consultation, learning,
MCP, schedules, and automatic fallback cannot inherit that paid authority.
`deepr capacity` distinguishes executable, visible/read-only, blocked, and
waiting capacity. Broader adapters are planned only after their own proofs;
installation or a budget flag does not establish executability.

**Deep understanding loop:** Deepr's product direction is not "better RAG" and
not "one more deep research button." Deepr should become a durable understanding
loop: keep up with new material, compile it into concepts, beliefs, temporal
graph edges, hypotheses, stance, gaps, contradictions, and exploration agendas,
then hand that evolving perspective to humans or agents through bounded
interfaces. The Level 5/6 path is the careful version of this idea: self-models,
metacognitive monitors, current-focus packets, and reflective continuity, all
under spend, security, provenance, and verification gates. Research is the
input, source-verified factual state plus explicitly admitted non-factual
perspective state is the reusable product, and better
repeated decisions are the outcome. Graph size, report count, and apparent
self-confidence are not substitutes for held-out and downstream evidence.

**Expertise principle:** an expert is not a fact book. Facts need grounding, but
expertise also includes conceptual models, judgment, taste, tradeoff awareness,
news currency, hypotheses, open questions, dissent, and willingness to revise.
Deepr should label those states honestly: a factual claim needs provenance; an
interpretive stance needs rationale and uncertainty; a hypothesis needs
predicted observations or disconfirming signals; a learning agenda needs a
reason it is worth exploring. Deterministic gates protect form, spend, writes,
and provenance. They must not reduce expertise to checklist matching.

**Unknown-wrongness principle:** a model or artifact being old is not the whole
problem. The deeper failure is that it usually does not know which parts of its
own worldview are stale, incomplete, disproven, or now misleading. A historical
"fact" can be useful evidence about what people once believed, while being
harmful if promoted as current understanding. Deepr treats stale knowledge as a
prior to re-check, not an authority. Currentness means active watchlists,
contradiction discovery, news refresh, perspective deltas, and willingness to
revise when the world or the conceptual frame changes.

**Context-engineering principle:** context is an engineered runtime substrate,
not a bag of chunks. Deepr should assemble compact task context from canonical
expert state: current goals, source notes, belief graph slices, contradictions,
gap backlog, consult traces, hypotheses, stance, freshness radar, self-model
focus, capacity posture, and budget policy. Raw corpus excerpts are evidence
inputs, not the expert's mind. The compiler decides what state is eligible for
the next step; calibrated model judgment decides meaning inside that bounded
frame.

**Expert-consultation principle:** consultation is an evidence workflow, not an
agent-count feature. Start with a decision or question precise enough to answer,
then select experts for distinct relevant state or capability. Preserve
independent, question-specific positions before synthesis. Ask each expert to
separate evidence, assumptions, judgment, uncertainty, missing information, and
what observation would change the answer. Discussion targets ambiguity, unique
information, and decision-relevant cruxes; it does not force consensus. The host
owns the decision and any downstream action.

The shipped one-shot consult is a smaller baseline: it independently selects
stored-state packets, makes no expert-generation calls, permits no peer turns,
and runs at most one synthesis. The experimental local investigation is the
question-specific path: independent research, bounded blinded discussion,
optional private revision, checking, synthesis, and separately staged factual
and perspective learning. Plan-quota, metered API, remote execution, and
automatic learning apply remain gated.

Specialization remains a measured context and authority boundary, not a reason
to multiply processes. A Deepr expert is durable epistemic state plus bounded
knowledge verbs. Consultation assembles frozen, compact expert packets behind
typed task/result, budget, and authority contracts, then returns one proposal
artifact to the host. Natural language may carry intent inside that envelope,
but it is not the protocol. Do not give every expert its own process,
filesystem, tools, or recursive subagents by default. A separate runtime or
new authority needs a concrete threat boundary or measured quality,
reliability, or performance evidence.

**Digital-continuity principle:** Deepr does not claim phenomenal
consciousness. The engineering target is functional continuity: an expert can
show what it believes, why it changed its mind, what it is uncertain about, what
it is trying to learn, and which accepted self-model updates are guiding the
current transaction. Self-report is not proof; every reflective statement must
trace to durable state such as belief events, source notes, loop traces, evals,
accepted self-model records, or human review evidence.

The Digital Consciousness expert must keep a theory-conditioned indicator and
credence matrix. It should show which observation matters under which theory,
separate capability evidence from phenomenal-consciousness claims, preserve
ethical uncertainty, and avoid a binary consciousness verdict. A model's
self-report or benchmark performance is evidence to interpret, not proof.

**Wiki-memory principle:** the browsable wiki or digest is a regenerated view,
not canonical memory. Canon lives in source packs, source notes, atomic beliefs,
concept maps, hypotheses, stance notes, typed temporal edges, events, gaps,
freshness watchlists, and acceptance records. Human or agent edits to a wiki
route back through verified absorb. This keeps the Karpathy-style "write the
environment, then re-read it" loop useful without letting prose drift become
authority. Each expert can also expose a generated `EXPERT.md` memory card:
a compact orientation surface for humans and host agents, never the
authoritative store.

## Performance and Polyglot Evolution

[Windows and Linux replay measurements](docs/validation/expert-replay-2026-12-17.md)
support keeping Python for these workloads ([#415](https://github.com/blisspixel/deepr/issues/415)).
Reuse one event snapshot per comparison. Resolve only requested endpoints
for exact lookups. Reconsider a native component only after profiling a
larger production-shaped workload with the existing adoption criteria.

The accepted design is [evidence-gated-polyglot-evolution.md](docs/design/evidence-gated-polyglot-evolution.md).
Deepr stays Python-first until a production-shaped benchmark proves that one
stable bounded capability needs another language. The goal is a faster and more
reliable product, not a four-language architecture diagram.

- [x] **P0: forensically reconcile the historical orphaned spend before any
  paid unfreeze.** The 2026-07-29 live `deepr costs doctor` run found 143
  settled events totaling `$41.16` without surviving report artifacts. Preserve
  the append-only ledger. Classify each event as failed or cancelled work,
  expected non-report work, a lost artifact, or unresolved provider evidence;
  attach any available provider receipt and job identity; and make the doctor
  distinguish explicitly disposed non-report spend from unexplained spend.
  Acceptance requires a durable disposition for every event, zero unexplained
  settled dollars, and an independently reviewed reconciliation report. This
  investigation does not authorize a provider call or a ledger rewrite.
  - [x] **2026-07-31 evidence:** durable `spend_dispositions.jsonl` plus
    `deepr costs dispose` / `dispose-unexplained` / `dispositions`; doctor
    reports matched / disposed / unexplained with exit 1 only on unexplained.
    Live inventory closed at 143 dispositions ($41.16 disposed, $0.00
    unexplained): 87 expected_non_report, 56 lost_artifact with job ids.
    Report: [orphaned-spend-reconciliation-2026-07-31.md](docs/dev/orphaned-spend-reconciliation-2026-07-31.md).
    Design: [spend-dispositions.md](docs/design/spend-dispositions.md). No
    ledger rewrite; no provider call; paid unfreeze still blocked.
- [ ] **P1: re-enable live metered expert chat only after one complete,
  provider-enforceable maximum-charge contract covers the whole session.** A
  fixed estimate, an output-only token cap, post-bill usage, a feature flag, or
  an environment variable is not spend authority. The contract must cover
  serialized input and history, output, reasoning tokens, tools, cache writes,
  hosted storage, background jobs, retries, redirects, transport, and every
  fallback under one parent reservation. It must also bind one Deepr-owned SDK
  client, official endpoint, authenticated account and billing scope, exact
  model identity, disabled overage, and one-use request digest before dispatch.
  The provider's hard no-overage ceiling must be no higher than the operator
  ceiling, and its control state must be observed live for that one dispatch,
  not trusted from a cached authorization window. Provider callbacks, retained
  server context, and separately billed tool sessions stay disabled until they
  have their own complete envelopes.
  Missing or mismatched provider identity consumes the full hold and freezes
  paid work for reconciliation. Cancellation, concurrency, replay, and ledger
  failure require the same conservative settlement.
  - [x] **2026-07-29 correction:** removed the runtime and environment override.
    Metered completion, streaming, Grok tool research, paid fallback,
    background deep research, and deep-research retrieval now fail before
    provider construction or dispatch. The former output-only half-budget cap
    and average-cost holds were not hard total-cost bounds.
  - [x] **2026-07-29 correction:** generic or injected paid SDK clients,
    provider webhooks, retained response context, and Code Interpreter now fail
    before dispatch. Owned adapters bind an official endpoint and an exact
    canonical outbound model. Completion settlement uses canonical model,
    token-tier, cache, and tool evidence across web, worker, core, and MCP
    paths; ambiguous evidence consumes the full hold.
  - [x] Local and proven zero-dollar plan chat remain available and never enter
    the metered wrapper.
  - [ ] Build and independently verify the complete maximum-charge and client
    identity contract above. Only a reviewed code change may restore the paid
    surface. See
    [metered-expert-chat-reenable.md](docs/design/metered-expert-chat-reenable.md).
  - [x] **2026-07-31 substrate:** offline `MaximumChargeEnvelope` evaluation in
    `deepr.experts.maximum_charge_contract` prices exact token/tool/storage
    maxima from the registry, rejects averages, enforces posture flags and the
    $5 absolute ceiling, and surfaces structured incompleteness on blocked
    metered chat paths. `METERED_EXPERT_CHAT_EXECUTION_ENABLED` and
    `MAXIMUM_CHARGE_CONTRACT_RUNTIME_PROVEN` remain false; no paid re-enable.
- [ ] **P1: migrate every gated metered expert lifecycle surface to one shared
  durable per-call and run-budget transaction.** This includes nonlocal
  `expert make` and `--learn`, API curriculum `expert plan`, provider-backed
  `expert refresh` and `--synthesize`, `expert resume`, normal metered
  `expert reflect` and MCP `deepr_reflect`, API `fill-gaps` including consensus
  and deep modes, explicit API sync and sync-all, paid portraits, API
  consult-quality judging, live provider benchmarks, and paid
  `deepr eval calibrate --corpus`. Price storage and tool side effects before admission,
  bind every nested call to the parent run ceiling, durably mark dispatch,
  require canonical settlement or conservative full-bound fallback, and test
  cancellation, concurrency, replay, and ledger failure. Until each surface
  clears that contract it fails closed. Local and explicit plan-quota expert
  paths and `deepr eval calibrate --from` remain available.
  - [x] **2026-07-31 substrate:** `ParentBudgetTransaction` admits nested child
    maxima under one parent ceiling, one-use dispatch marks, exact settle or
    conservative full-bound consume, cancel, freeze-on-overrun, and close
    guards (`deepr.experts.parent_budget_transaction`). Mutation gate errors
    now declare the parent-budget requirement and gated surface inventory.
    `METERED_EXPERT_MUTATIONS_ENABLED` remains false; no surface re-enabled.
  - [x] **2026-07-31 durability:** `DurableParentBudget` journals open/admit/
    mark/settle/consume/cancel/close/freeze to append-only
    `parent_budget_transactions.jsonl` with crash replay
    (`deepr.experts.parent_budget_store`). Still no metered surface enable.
  - [x] **2026-07-31 adoption entry:** `open_gated_lifecycle_budget` opens a
    durable parent only for inventory surfaces and only with a complete
    maximum-charge envelope; concurrent admit stress and ceiling-match
    checks land. Per-surface wire-up and enable remain open.
- [ ] **P1: re-enable metered multi-call research and hosted context only after
  their complete parent cost is enforceable.** Metered auto-batch, campaign,
  dream-team, prepared execution, continuation, and autonomous rounds need one
  durable parent reservation with exact nested-call settlement. Hosted file
  upload, file search, and vector stores need upload, indexing, retention,
  retrieval, and cleanup pricing in the same reservation. Automatic
  cross-provider fallback needs a separate reservation for every attempt plus
  approval of the full retry envelope. Until then these paths fail closed;
  bounded `$0` previews remain available, while production metered dispatch is
  frozen pending authenticated account authority and credential identity.
  - [x] Close exported-provider bypasses (2026-07-29). The provider base now
    owns a non-overridable public submission boundary. A one-use task-local
    authority, bound to the exact provider object and canonical deep copy of
    the request, is minted only after the durable reservation dispatch mark.
    Direct calls, reused authority, provider mismatch, or request drift fail
    before an adapter SDK call. Hosted upload and vector-store creation also
    fail at the provider boundary until their full lifecycle is priced and
    reserved. Cleanup, status, and cancellation remain available.
  - [x] Persist provider request authority and conservative completion
    settlement (2026-07-29). Each durable hold now owns an internal random
    binding plus exact provider, model, job, request digest, and ceiling before
    a grant can be minted; public queue metadata strips that capability.
    Canonical queued-model pricing and provable web-search and code-interpreter
    charges settle exact evidence. Missing or inconsistent model, token, tool,
    or settlement evidence consumes the held ceiling or freezes paid work.
    Missing, refunded, and non-settled rows cannot become terminal success.
  - [x] Require private zero-dollar capacity proof at model seams
    (2026-07-29). Local and plan-quota client factories mint process-local proof
    only after their deterministic admission succeeds. Caller labels, injected
    SDK clients, and numeric zero estimates no longer authorize claim,
    verification, judge, report-absorb, local-eval, local-research, or expert
    chat dispatch.
- [ ] **P1: migrate the remaining legacy direct metered interfaces.** `deepr
  check`, `deepr make docs`, `deepr make strategy`, `deepr agentic research`,
  and MCP provider sampling fallback must use the shared durable call
  transaction, bounded output, canonical settlement, and a parent ceiling when
  they can issue multiple calls. They fail before provider construction.
  - [x] Disable the legacy multi-provider consensus engine (2026-07-29). Its
    one-to-three provider fan-out and separate agreement judge used rough
    planning estimates but had no durable holds, dispatch marks, output
    ceilings, or complete settlement. Public execution and every direct
    provider helper now fail before client construction until each call and the
    judge share one enforceable parent transaction.
- [x] Measure the current local scale and dominant paths (2026-07-11). The
  largest live belief store loads in about 1 ms, all live stores total about
  2 MB, and local council work takes hundreds of seconds. Current storage does
  not justify a rewrite. CLI cold start, blocking async retrieval, unbounded
  response buffering, semantic-vector loops, write amplification, and quota
  ledger serialization are the concrete Python-first targets.
- [ ] Add a versioned provider-free performance harness for CLI cold start,
  expert load and recall, graph-commit batches, ledger scale, mocked fresh
  retrieval, poll cycles, and concurrent MCP reads. Record p50, p95, p99, CPU,
  peak RSS, event-loop lag, workload size, Python build, OS, and hardware.
- [~] Close the measured Python gaps before extracting a language. Shipped
  2026-07-11: lazy CLI/provider/expert loading reduced version and root-help p95
  to about 223 ms and 217 ms; synchronous search/scraper calls moved off the
  event loop; source fetch and worker polling gained ordered bounded fanout,
  same-host serialization, and cancellation cleanup; HTTP/Wayback bodies gained
  decompressed-byte ceilings and redirect SSRF validation; and quota-ledger
  reads/writes gained shared cross-process serialization. Remaining: NumPy
  semantic-recall batching (measured 2026-10-18: pure-Python recall over
  768-dimension vectors takes about 20 ms at 500 beliefs, 83 ms at 2,000 and
  408 ms at 10,000, while the 50 MB index caps a store near 6,500; deferred
  until a workload shows users waiting on it), bulk projection writes, native async cancellation
  for the compatibility scraper thread, and the versioned benchmark harness.
- [x] Bound plan-quota CLI output capture to 8 MiB per stream (2026-07-12).
  The shared runner now writes stdin while draining stdout and stderr
  concurrently, counts raw bytes before UTF-8 decoding, kills and reaps the
  process tree when either stream crosses its ceiling, and returns the typed
  dispatched outcome `output_limit_exceeded`. Chat and probe callers record
  unknown quota usage plus one paired `$0` cost event under the same attempt id,
  never promote bounded partial output, and never retry or switch backend.
  Hermetic subprocess regressions cover exact and crossed multibyte boundaries,
  stdout and stderr overflow, a descendant that outlives its direct parent,
  closed real asyncio transports, fail-closed Windows Job Object ownership and
  handle-failure reporting without terminal-PID reuse, Linux detached-session
  subreaper ownership with a parent-only status pipe and fail-closed child
  enumeration, fail-closed rejection on other POSIX systems without equivalent
  detached-descendant ownership, end-to-end launch timeout, cancellation with
  caller-visible late-launch cleanup uncertainty, and per-attempt nonce plus
  post-baseline Antigravity transcript recovery. Snapshot and recovery scans
  bound root enumeration, actual bytes read, and line allocation. Regressions
  also cover typed research propagation, ledger pairing, and retained Windows
  Job Object cleanup that blocks later dispatch until ownership is resolved.
  Why: a hard elapsed timeout
  does not prevent a malfunctioning CLI from exhausting parent memory before
  the timeout.
- [ ] Add an allowed-to-fail free-threaded Python 3.14 stress job only after
  file-backed ledgers and expert mutation paths are concurrency-safe. Promote it
  only with repeatable durable-state equivalence and a real CPU-throughput gain.
- [ ] Consider Rust first for the deterministic ExpertEventV2 validation and
  replay engine after the Python reference and shadow replay exist. Meaning
  stays model or human owned. Require differential, fuzz, crash, Windows/Linux,
  packaging, fallback, and end-to-end performance evidence.
- [ ] Consider a separate Go hosted runner only after measured control-plane
  saturation remains following Python async fixes. Do not move expert meaning,
  budget authority, or verified memory mutation into it.
- [ ] Keep Mojo out of the production dependency graph until Deepr owns a
  measured tensor, GPU, or accelerator kernel that remains slow after NumPy and
  mature native-library comparison.

---

## Current Status (v2.51.32)

### Unreleased Local Specialist Waves (#468, #474-#482)

Unreleased work queued for the next release after `v2.51.32` delivers local
specialist quality and lifecycle reliability across Waves 0-3 (`#467`, `#471`,
`#468`, `#475`, `#476`, `#477`, `#482`, `#474`, `#478`, `#479`, `#480`, `#481`;
keeping `#470` Brave Search blocked and `#466` untouched): PDF/XML quality
guards and bounded exact-ID scholarly lookup (`scholarly_lookup`,
`scholarly_resolver`), formation failure diagnostics and `--retry-resumable`,
substantive `[F*]` citation groundedness auditing (`--check-citations`),
read-only 16-lane `deepr fleet campaign-status` receipts, separate local
text/image readiness + `smoke-text`/`smoke-image`, pinned native `llama.cpp`
admission and `$0` completion, `deepr expert retain-nemalo` provenance handoff,
milestone-only identity reflection (`--preview`/`--milestone`/`--decline`),
qualified self-described `$0` portrait rendering without silent card side
effects, `deepr expert memory-status` (plus Web HTTP routes and `deepr_expert_memory_status`),
and `#484` cross-project specialist discovery and scoped read-only handoffs
(`deepr expert discover`, `deepr expert brief-handoff`, 56th MCP tool
`deepr_expert_discover`, and `evaluate_returning_vs_fresh_study`). Verified at
`$0` locally in
[local-specialist-waves-2026-12-25.md](docs/validation/local-specialist-waves-2026-12-25.md)
and
[cross-project-specialist-reuse-2026-12-25.md](docs/validation/cross-project-specialist-reuse-2026-12-25.md).

### v2.51.32 Baseline

v2.51.32 updates `uv 0.14.0`, `Agent Plugins 1.1.0`, and `MCP 2026-07-28`
(`Tasks` for long local consults, `notifications/progress`, `idempotency_key`
deduplication, and `notifications/cancelled`), defaults `deepr_query_expert` to
`backend="local"`, adds packed concept-by-concept OKF ingestion (`#457`),
incremental study checkpoints (`#453`), per-position brief freshness receipts
and delta re-briefing (`#454`), opt-in sentence-level consult citations and
Granite Guardian groundedness checks (`#456`, `#452`), returning specialist
shift review, read-only W3C PROV provenance maps, S1-S4 reviewed learning loop
helpers (keeping S5 gated), and transcript/defeater origin separation (`#417`,
`#418`, `#419`, `#315`), plus bandit `S` ratchet hardening (`41 -> 10`) and
disposable `ExpertStore` rollback checks in `scripts/check_stdio_image.py`
(`#412`). See the [changelog](docs/CHANGELOG.md).

v2.51.31 adds deterministic `$0` ATMS source-retraction blast-radius audits
(`deepr expert retraction-impact`, MCP `deepr_check_retraction_impact`, 54 MCP
tools), hybrid BM25 + dense raw-span retrieval with hard `as_of` and
`[valid_from, valid_until)` cutoffs (`deepr.experts.bitemporal_retrieval`),
pure-stdlib Clopper-Pearson split-conformal selective abstention (`n >= 30`) and
Murphy (1973) regime routing in `deepr expert next`, offline `$0`
counterfactual regression probes (`deepr eval counterfactual-replay`), and
pre-advice EVPI crux sensitivity routing (`deepr expert crux-audit`,
`docs/schemas/crux-table-v1.json`), plus finite-float hardening and a latent
`StudyFinding.finding_id` fix in `epistemic_independence.py`. See the
[changelog](docs/CHANGELOG.md).

v2.51.30 adds cross-expert epistemic source-origin independence audits
(`deepr expert independence-check`, MCP `deepr_check_expert_independence`, 53
MCP tools), capped session-start positions export (`deepr expert
export-positions`) with replacement warnings, Pi-style conversation trees and
priority steering queues, tie-invariant Barlow PAVA and proper scoring rules in
calibration, Okapi BM25 lookup for `--allow-corpus-tools`, updated Gemini
(`gemini-helium`) and 13/13 live-verified OpenRouter 2026-12-21 routes
(`openai/gpt-6-luna` default at `$0`), plus security, lockfile (`docutils 0.23.2`,
`parse5 8.1.1`), and ratchet (`S=41`) hardening. See the [changelog](docs/CHANGELOG.md).

v2.51.29 makes local briefs work: study and brief calls now turn model
thinking off, a local brief keeps room for its answer, and a brief that stops
at its limit says why. A retained correction was then measured reaching the
answer before any restudy, in the
[correction and context trials](docs/validation/correction-and-context-trials-2026-12-19.md).
Retained text that reads as instructions to a model is labelled, past
conversations are searchable from the CLI and MCP, and the Trace Explorer
reads the traces Deepr saves. See the [changelog](docs/CHANGELOG.md).

v2.51.28 checks release wheels against their published checksum on
install and upgrade, refuses cross-site and rebound requests on the local
agent servers, lets a retained correction mark the source it replaces,
and stops the dashboard batch route from queueing jobs nothing runs. See the
[changelog](docs/CHANGELOG.md).

v2.51.27 corrects the expert record and the dashboard. History reads
respect record time, a colliding expert name is refused, a second source
counts only for the same wording, and demo data stays out of the cost
ledger. The dashboard confirms before lowering a limit and reports a
missing record as missing. See the [changelog](docs/CHANGELOG.md).

v2.51.26 preserves evidence per claim version and tightens specialist
refresh, research handoffs and playbook review. See the
[returning team work](#returning-expert-teams) for the remaining checks.

v2.51.25 gives the root stdio image a private home on the data mount
and tests its actual entry point offline. See [installation](docs/INSTALL.md#docker-installation-optional).

v2.51.24 repairs clean installs and missing-name handling (#405, #406),
updates the dashboard default and reasoning labels (#409, #410), checks
the identity of retained quotations and improves stale-brief retrieval
(#404, #408). It also refreshes provider locks and handles current Gemini
Interactions reports. See the [changelog](docs/CHANGELOG.md).

v2.51.23 adds `$0` portable evidence brief export in Markdown and optional JSON
Canvas 1.0 (`deepr expert export-brief`, #399), deterministic `$0` synthesized
brief freshness guards with stale-source fallback and 3-arm offline + live `$0`
validation (`deepr expert brief-freshness`, #398), evidence-isolated research
lane packets and durable handle synthesis built on `#386` takes and `#367` MCP
Tasks with offline + live `$0` study keeping `focused` as default (#394), live
`$0` Collection 011 (`P-H6`, `packaging 26.3`, meeting the frozen decision rule
on both randomized pairs under model-authored blind review with zero
regressions), and clarified whole-lockfile SHA-256 labeling in
`preparation_context.py`. Earlier v2.51.22 added strict S2 point-in-time
historical diff
(`deepr expert history-diff`, `GET /api/experts/<name>/history-diff`) and
pre-cutoff provenance-capped trust ceilings (`trust_ceiling`,
`effective_confidence`), Pi-style durable conversation branching inheriting
consumed parent capacity (`src/deepr/experts/conversation/branching.py`), 4 new
`$0` `ToolCategory.SENSITIVE` MCP tools (47 tools total), the read-only `$0`
Knowledge Audit dashboard tab (lint, S3 playbooks, S2 replay and diff), live
`$0` Collection 010 (`P-H5`, `click 8.4.2`) and dependability acceptance
(`Kestrel Protocol`) diagnostics, and inline Deepr-derived projection view
labels in `src/deepr/experts/preparation_context.py`. Earlier v2.51.21 wired
9-section episode compaction, conversation takes, knowledge
linting, and strict S2 history-pack across the conversation runtime, MCP (43
tools), Web v2 API, and next-action hints; routes `ollama_chat_client()` through
native Ollama `/api/chat` (`num_ctx=16384`, `think=False`); passes bounded real
source passages into `ReportAbsorber._check_grounding()`; preserves #315
Distillr verification limits on `AbsorbedFinding.verification` and `.lineage`;
adds S3 review-gated non-executable procedural playbooks (`deepr expert playbooks`,
linter, wiki, Web v2); records live `$0` multi-speaker validation and Collection
009 (`P-H4`, `attrs 26.1.0`, zero regressions); and ships
`pypi-field-semantics-v3`. Earlier v2.51.20 added `openai/gpt-6.3-astra` and
December 2026 model currency (#388), the strict S2 historical evidence boundary
(#387), protocol-neutral durable expert-conversation takes and 9-section
structured episode compaction (#386), the `$0` diff-oriented knowledge linter
(`deepr expert lint`) and strict S2 CLI (`deepr expert history-pack`),
live-validated #315 belief attribution delivery fixes, and multi-round
provider/kernel/MCP/CLI/web hardening. Earlier v2.51.19
work updated the model registry and new-request defaults (`gpt-6.2-sol`,
`gpt-6.2-astra`, `gemini-4-neon`, `gemini-4-hydrogen`, and `gemini-4-argon`
deprecation effective 2026-12-15, #377), ships the pinned `2026-07-28` MCP Tasks
extension (`io.modelcontextprotocol/tasks`, #367), repairs S2 historical evidence
packing and structured speaker/timestamp attribution with `checker_trace` capture
(#315 offline seam), upgrades `deepr providers list` with untruncated IDs and
`--json` (#376), aligns `init`/`capacity`/`doctor` guidance (#375), adopts
`agent-baseline v1` and `CLAUDE.md` (#378), updates frontend `minimatch` to
`11.0.10`, and closes two rounds of security, core reliability, CLI, and
dashboard polish findings.

Modern MCP hosts can discover and read the versioned plugin skill from the
wheel. Each file has a SHA-256 digest and byte size. Legacy initialization and
task execution retain their existing contracts (#366). The Google SDK lock is
3.6.1 with no new package. Dashboard CI uses Node 26.14.0 LTS and Framer Motion 14.14.0 (#335).

The 2026-12-02 installer check found that an equivalent pipx bin path containing
`..` was reported as a shadow. The installer now compares the managed
executable directory by filesystem identity when the spellings differ.

Grok Build 0.1 retirement is recorded with historical pricing (#364, 2026-12-02).
Gated stdio MCP tools now require the trusted local operator opt-in.
The December 2 playtest repairs cover discovery limits, budget refusal
guidance, local build recovery, knowledge display, and Bash installer
diagnostics (#352 to #356, #365). See the [release notes](docs/CHANGELOG.md#25114---2026-12-02).

`claude-opus-4-5` retires on 2027-01-22, including the dated snapshot
`claude-opus-4-5-20251101`. The successor is `anthropic/claude-opus-5-5`.
Explicit requests keep the requested id. Haiku 4.5 stays undated. The
v2.51.7 note below records the earlier Sonnet sunset.

v2.51.13 delivers each selected window for a consult finding that
cites more than one retained source, or names the window that did
not fit. One read passage still resolves the citation. Source-bundle
coverage is separate from that label and does not claim the
relationship holds (#323).

v2.51.12 recovers an interrupted submission claim on every polling
cycle. The claim stays in place during the grace period, then reaches
the unresolved outcome. The worker does not submit another job or
refund that hold (#325). CI no longer cancels an older run when a
newer commit is pushed (#324). The README states that an outside
orchestrator is optional and that a fleet-seat consultation grants no
spend, mutation, or workflow authority (#321).

v2.51.11 records the 2026-12-01 shutdown for `gemini-2.5-pro` and
`gemini-2.5-flash`. Deepr names Google's route and does not silently
substitute either id. `gemini-2.5-flash-lite` stays prior-users-only with
no shutdown date (#337). `deepr research --provider anthropic --preview`
reports that the provider is registered, not admitted. A run without
`--preview` refuses before any provider call (#329).

v2.51.10 moves new-request defaults, allow-lists, advertised CLI choices,
and dashboard research and settings choices to the current model ids.
Saved benchmark routing preferences cannot install a model that automatic
routing already refuses. Historical price rows remain. Managed CPython is
3.15.2, uv is 0.13.8, locked soupsieve is 4.1.1, and the dashboard
minimatch override is 11.0.8 (#328).

v2.51.9 publishes the GitHub Release with the wheel, sdist, plugin archive,
and SHA256SUMS attached when a version tag is pushed. The release notes come
from that version's changelog section. A published immutable release cannot
take new assets, so the workflow fails and asks for a new patch tag. v2.51.8
shipped without assets, and the README installer works again once this
release is published.

v2.51.8 publishes the wheel, sdist, plugin archive, and SHA256SUMS when a
version tag is pushed, so the public installer finds a supported wheel
(#326). `deepr init --yes` records the default reports directory as an
absolute path (#327). An existing reports path is left unchanged.

v2.51.7 records `claude-sonnet-4-5` sunset 2026-11-30. Prefix matching covers
`claude-sonnet-4-5-20250929`, and the API returns `model_shut_down` from that
date. The successor is `anthropic/claude-sonnet-5-5`. Explicit requests keep
the requested id. Opus 4.5 and Haiku 4.5 stay undated. That release's
reference deploy allowlists named `gpt-5.6-sol` and `gpt-5.6-terra`.

v2.51.6 upgrades locked transitive `pyasn1` from 0.6.4 to 0.6.5. Four
high-severity denial-of-service advisories in BER/CER/DER decoding
(CVE-2026-119194, CVE-2026-119195, CVE-2026-119196, CVE-2026-119197) are
fixed in 0.6.5. `rsa` 4.7.2 and `pyasn1-modules` 0.4.2 stay put. The
dashboard lock moves `follow-redirects` from 1.16.1 to 1.16.2
(CVE-2026-116689). No spend, provider, or consultation behavior changes.

v2.51.5 declares `packaging` (and `urllib3`, and `werkzeug` for the web extra)
so opt-in preparation imports on a clean public install (#309); from v2.51.0
to v2.51.4 `--prepare` crashed there. A new unit test keeps every third-party
import declared.

v2.51.4 lets opt-in preparation finish within its 1,024-token interpretation
allowance by judging assumptions by id (#304), delivers the release's Python
classifiers, labels Deepr fields apart from source fields and states the
answer date in every synthesis prompt (#306), and clarifies brief falsifier
instructions. Collection 007, the first completed matched preparation OFF/ON
comparison, found preparation a regression under blind model review; #306
repairs the traced delivery causes. Collections 006 and 008 (held-out brief
replays) did not meet their frozen rule and did not regress.

v2.51.3 keeps the expert's stored context beside an opt-in prepared view
(#299): prepared synthesis gets a 20,000-character prompt with a
4,000-character stored-context floor, refused before the answer call if
breached. It also keys brief excerpts by a resolvable corpus sha prefix, and
enforces explicit `zip` strictness. Collections 003 and 004 of the 2026-10-27
diagnostic completed the negative control and brief replay. Neither met the
frozen improvement rule.

v2.51.2 keeps an expert's positions ahead of uncited reference passages under a
tight synthesis prompt (found when a prepared layer crowded out the stored
stance) and serializes concurrent first-use initialization of the reservation
store (#296). Collection 003 (2026-10-28) completed the negative-control
pair without meeting the frozen improvement rule and filed #299; the brief
replay pair is still incomplete after the host low-memory safeguard stopped it.

v2.51.1 retires shut-down and retiring model defaults (#292) and repairs
evidence representation for consult, brief synthesis and opt-in preparation.
The [2026-10-27 diagnostic](docs/validation/advice-representation-2026-10-27.md)
met its frozen improvement rule on one exposed case only; prepared-advice
qualification, brief judgment quality and default-on gates remain open.

v2.50.45 completes the offline rehearsal identity preflight and verifies mixed
terminal outcomes through existing artifacts. No new S0 run or semantic
acceptance follows. Historical evidence stays read-only; see the changelog.

v2.50.44 records #258 as evaluated/rejected and #259 as a completed bounded
measurement, retaining compatible repairs without a memory-benefit or semantic
policy claim. Matching release and issue acceptance records carry exact-main CI
and public-install evidence.
The active word-adherence, brief metadata and S0 findings are unchanged.

v2.50.43 closes the compatible source-repair bundle: explicit admission for
absorption merges, pinned embedding identity and accounting, retained-run
inspection, failed-phase and unknown-usage reporting, patched dependencies
and accurate frozen dashboard guidance. Its receipts distinguish source tests,
exact CI and public installation from the unreviewed answer diagnostics.

v2.50.42 adds opt-in local embedding routing for consult findings and local
answers for the correction-survival diagnostic, without widening execution or
write authority. v2.50.41 selects brief evidence across lenses, packs consult positions with
their cited evidence, records what each prompt delivered, and adds the `$0`
correction-survival diagnostic, without widening execution or write
authority. v2.50.40 makes belief mutations one cross-process transaction, reports long
local run progress on stderr, sizes local KV fit from attention metadata and
improves requested consult length adherence, without widening execution or
write authority. v2.50.39 completes the interface repair bundle. Its validation records distinguish local evidence, exact CI
and public installation from the still-open S0 experiment.

**Next is the v2.51 S0 gate.** v2.50.32 clarifies bounded tool posture, read-only inspection and CLI JSON parity. v2.50.31 repairs perspective attribution, readable evidence, consult output, and failed-build reporting. S0 remains unaccepted. v2.50.29 makes consult report whether citations reach the loaded study and a retained passage, and it sends local synthesis through the native 16384-token window study already uses. It does not run S0 or claim the expert got better. v2.50.28 ships the currency inspection and explicit world-time admission. v2.50.27 points deep-research defaults at the live OpenAI substitutes and keeps the 128k web-search ceiling.
v2.50.26 repairs core-only installation on
ordinary Python 3.11 through 3.15 and checks all supported stable Python minors.
v2.50.25 repairs first-run configuration,
local readiness and durable formation recovery, execution refusals, and release
installer ownership. Recovery was validated against a synthetic local document;
semantic guidance quality and detached execution remain unqualified.
v2.50.24 hardens A2A, MCP, auth, and scraping security. v2.50.23 updates provider SDKs and
reviewed pricing, repairs model identity and OpenRouter budget accounting,
and strengthens the documented expertise acceptance gates. No new model is
promoted to automatic routing. v2.50.22 ships the harness that runs,
blinds and binds the four-arm comparison locally at `$0`; the full run and its
human review remain open. v2.50.21 lets an external seat consult locally and
read the `$0` route card. v2.50.19 ships local formation and
evidence-delivery repairs with guidance qualification still open. v2.50.18
added attended OpenRouter one-shot research under a total cap. Unattended
metered dispatch, MCP research, and automatic fallback stay frozen. The product question is still
open: does a maintained expert beat fresh research and simpler memory on
repeated decisions?

Open v2.51 work:

- [x] **v2.51 preparation (2026-09-24, v2.50.22):** equal source inventories
  for isolated arms and blinded review assignments bound to exact case and
  answer bytes now exist in `deepr eval expert-value-rehearsal`. OS-level
  process confinement remains open. Earlier notes follow.
  The existing `eval expert-value-sources` preflight verifies nested source
  bytes and declared cutoff ordering. Its read-only `--world --copy-root`
  check also verifies a selected world's exact independent input files and
  rejects extra, incomplete, altered or linked copies. The
  [September 21 validation](docs/validation/source-world-copies-2026-09-21.md)
  covers synthetic copies; the archived rehearsal was unavailable locally.
  Production materialization, process confinement, exact answer-to-review
  mapping, blinding and semantic support remain open.
  The [pilot protocol](docs/design/expert-purpose-and-value-loop.md#v251-pilot-protocol)
  specifies three frozen worlds, 12 reviewed cases, and 48 arm cells, with
  blinded review and separate false-support, stale-reuse, transfer, effort,
  cost, and outcome measures. The protocol is not a completed experiment.

- [ ] **Live semantic follow-up (2026-09-05):** the local two-lens study
  returned 13 grounded findings out of 14, and the separate existing-expert
  absorb refused 5 of 19 candidates through its grounding checker. Preserve
  the source, extraction, and checker artifacts for calibrated review; these
  counts do not establish correctness or expert-value improvement. Include
  false support and false refusal in the v2.51 review protocol.

- [ ] **Windows validation follow-up (2026-09-13):** full-suite runs hit an
  intermittent loopback/socketpair hang during Proactor initialization before
  test bodies. Retain socket guards and the native Windows event loop; complete
  the suite on a healthy Windows host. Focused regressions and the installed
  plugin stdio check passed here. See the
  [verification record](docs/validation/research-review-2026-09-13.md).

- [~] **Mixture-of-Experts research (behind v2.51, 2026-09-15):** neural MoE
  sparsifies compute inside one model; Deepr sparsifies durable expertise
  across a roster. They are not the same object. Consult is already top-k
  stored packets plus one synthesis, not N expert processes. Shipped:
  `deepr route collapse` (`$0` load report, not a quality verdict) and local
  defaults that skip coder/thinking tags when an instruct model is installed.
  Remaining: persist richer replay and entailment-specific refusal of
  coder-only lists at call sites. KV fit (2026-10-18): estimates now take the
  smaller of the per-parameter constant and twice the KV derived from Ollama
  attention metadata, so hybrid and MoE models such as qwen3.6:35b are no
  longer charged about 28x their cache; the constant still bounds every
  estimate. Free-VRAM detection remains NVIDIA-only, so unified-memory AMD
  hosts still skip fit selection.
  It must not train a gate, rebrand the council as MoE, add a `local-moe`
  capacity class, or change routing defaults.
  [Design note](docs/design/mixture-of-experts-and-deepr-experts.md).

Completed September 13 compatibility and capacity corrections are recorded in
[the v2.50.15 changelog](docs/CHANGELOG.md#25015---2026-09-13).

Shipped around this release:

- [x] **Attended OpenRouter one-shot (2026-09-16):** after keys, `budget set
  20`, wallet credits, and `budget authorize openrouter`, `deepr research
  --provider openrouter --model qwen/qwen3.8-flash` settled `$0.001908` to
  the canonical ledger. MCP, schedules, and automatic fallback stay blocked.

- [x] **OpenRouter write-free validation (2026-09-08):** all seven public
  routes remained catalog-eligible with dispatch unauthorized. The current
  key is ineligible at `$20` with BYOK excluded and a non-monthly
  `limit_reset`. Preview envelopes priced Qwen, GPT-5.6 Sol, and Kimi
  without execution. Non-preview research refused
  `research_provider_preview_only`. Paid inference stayed `$0`.

- [x] **Metered MCP freeze (2026-09-09):** `deepr_research` and
  `deepr_expert_validate` fail closed after the metered contract and never
  construct a paid provider client. Consent, a budget, and client
  `_approved` are not spend authority. Unknown-model token pricing no
  longer falls back to o4-mini.

- [x] **Quota validation follow-up (2026-09-05):** after the provider's retry
  interval, fresh metadata proved paid overage disabled and a confined plan
  probe completed with quota and $0 cost records. See the
  [validation record](docs/validation/local-workflows-2026-09-05.md).

- [x] **Installer validation finding (2026-09-05):** both public installers
  reported success after the CLI remained broken through repair. They now
  return a failure status before the success footer. Executed PowerShell and
  Bash scenarios cover success, recovery, and persistent failure without real
  installation or network effects.

**v2.50.12:** consultation preserves literal cited excerpts
beyond the beginning of retained sources within the existing packet ceilings.
First-world hard negatives no longer contaminate negative-transfer measures.
OpenRouter monthly controls reconcile the current UTC month separately from
lifetime usage, and oversized numbers return a sanitized refusal. Regression
tests reproduce the defects. No semantic or dispatch authority widened.

- [x] **Package live-validation findings (2026-09-04):** the install checker
  bypassed manifest launch semantics, covered only legacy MCP, and did not
  prove expert-data preservation. It now resolves the declared executable,
  exercises both protocol eras with bounded exchanges, and verifies saved
  expert bytes and discovery across package relocation on paths with spaces.
  The installation guide states the isolated workspace and inspection scope.
- [x] **CI validation finding (2026-09-04):** a 0.2-second trace-lock test
  sometimes expired during preflight under Python 3.13 runner load. An explicit
  clock and expiring lock now exercise the intended post-provider boundary
  without changing production elapsed ceilings.

The [runtime options proposal](docs/design/local-first-agent-runtime-options.md)
keeps execution and canonical knowledge local, reuses portable skills and OKF,
and compares optional Cloudflare observation with later hosted execution. It
includes a creator workflow, failure and reconnect behavior, and measurable
promotion gates without changing the release order or deploying infrastructure.

**Shipped in v2.50.11 (see docs/CHANGELOG.md):** the authenticated OpenRouter
current-key observation now accepts the provider's documented nullable
`limit`, `limit_remaining`, and `limit_reset` controls, preserves `null` in the
versioned sanitized result, and reports missing limits as not set rather than
`$0.00`. A key without the required monthly, BYOK-inclusive limit remains
ineligible and dispatch remains blocked.

- [x] **Live validation finding (2026-09-02):** a valid OpenRouter response with
  `limit_reset: null` was rejected as malformed before Deepr could evaluate its
  actual account posture. The v2 control observation now parses nullable
  fields, returns the specific policy failures, and has regressions for both
  structured JSON and human-readable output. The recheck made zero inference
  requests and zero paid requests.

**Shipped in v2.50.10 (see docs/CHANGELOG.md):** the Windows release installer
now handles a missing `pipx` module as an expected bootstrap condition under
Windows PowerShell's terminating native-error behavior, installs `pipx`, and
continues through the verified GitHub Release wheel path.

- [x] **Live release validation finding (2026-09-01):** installing v2.50.9 on
  this workstation stopped at the missing-`pipx` probe because
  `ErrorActionPreference=Stop` promoted native stderr before the bootstrap
  branch ran. Fixed with an explicit availability helper and regression check
  in v2.50.10, then revalidated against the public v2.50.9 release metadata
  and wheel.

**Shipped in v2.50.9 (see docs/CHANGELOG.md):** OpenRouter has a dated catalog
of seven exact cross-family model slugs for write-free research previews. The
entries are excluded from automatic and expert routing and paid execution fails
before reservation. A pinned, no-key public metadata check proves one currently
matched standard endpoint tag, rejects additional non-tier variants under a
base tag, and bounds parameter, context, prompt, completion, cache-read,
cache-write, reasoning, discount, and fixed-request pricing. The request
posture disables OpenRouter response caching, requests router metadata, and
forbids explicit prompt-cache controls, service tiers, media, paid server
features, and background execution. Preview estimates reserve a full-input
cache write in addition to ordinary input. A separate current-key check uses a
hidden prompt by default, with an explicit checkout-local `.env` option, and
binds the credential used for a read-only request to a finite monthly limit,
BYOK-inclusive usage, and remaining headroom. Both return
`dispatch_authorized=false`; neither is final billing reconciliation. This does
not change the immediate evidence loop below. Executable OpenRouter work remains
behind the remaining maximum-charge and provider authority gate, including exact
response identity, account-level BYOK and plugin proof, durable parent adoption,
ambiguous-outcome handling, provider total-cost evidence, and append-only usage
settlement.

**Shipped in v2.50.8 (see docs/CHANGELOG.md):** the first-run path now reaches
a consultable local expert instead of stopping at an empty profile. README,
Quick Start, root help, command help, and post-create guidance agree on retain,
study, brief, then consult. A no-network regression proves that a retained
passage survives into grounded consult context without constructing a provider.
Release-history and version drift now fail the documentation consistency gate,
the four-arm value proof is the immediate evidence loop, and remote observation
remains design-gated until authority binds more than a known `run_id`.

**Shipped in v2.50.7 (see docs/CHANGELOG.md):** MCP job persistence now keeps
plans, active tasks, temporal findings, and hypothesis history intact across
partial saves and restarts, including automatic migration of legacy databases.
Job phases and costs are monotonic at terminal boundaries, stale provider polls
cannot resurrect finished work, and non-finite numeric state is refused before
mutation. Async task batches reject duplicate identities, malformed dependency
graphs, missing coroutines, and invalid concurrency limits before execution;
cancellation now stops every tracked coroutine even across concurrent batches.
Wildcard subscriptions accept only canonical campaign and expert base URIs.

**Shipped in v2.50.6 (see docs/CHANGELOG.md):** readable report directories
verify complete stored job identity, authoritative metadata cannot be replaced
by caller fields, report replacement is atomic, campaign listing and retention
follow the same report contract, and malformed optional quota observations fail
closed without reviving stale capacity. MCP circuit health now agrees with its
recovered half-open state.

**Shipped in v2.50.5 (see docs/CHANGELOG.md):** REST rate limits return a
standards-valid retry delay without claiming every HTTP 429 is a limiter
event, model-proposed search plans are type-checked, deduplicated, and bounded
before execution, empty topics make no completion call, provider exception
details stay out of fallback output, and distribution checks refuse generated
frontend dependency files in both wheels and source archives.

**Shipped in v2.50.4 (see docs/CHANGELOG.md):** expert-scoped MCP keys deny
generic research and global skill discovery, scoped key-store mutations lock
the complete cross-process transaction, legacy hosted API authentication
fails closed when its secret is unavailable, dashboard expert creation rejects
Windows device names, and release-facing docs and plugin versions are current.

**Shipped in v2.50.3 (see docs/CHANGELOG.md):** empty queue-sync completions
fail closed, CLI and queue sync close incomplete provider snapshots, the
dashboard poller pages every processing job, terminal queue rows stay
immutable, REST docs require a token when one is configured, MCP expert
names reject Windows device names, and HTTPS dashboard cookies set Secure.

**Shipped in v2.50.2 (see docs/CHANGELOG.md):** pinned grounding HEAD, belief
event-log fail-closed, complete learning-apply rollback, authenticated
portraits when a dashboard secret is configured, MCP and chat Windows
device-name refusals, atomic stale-hold cancel, and empty-completion fail.

**Committed as v2.50.1 but first published in v2.50.2 (see
docs/CHANGELOG.md):** remaining fail-closed holes after v2.50.0: in-memory
spend-hold release after a completion receipt, web failure settlement matching
the worker, learning-apply rollback, investigation control sidecar repair, MCP
local-path refusal, and grounding-redirect IP checks. No v2.50.1 tag, GitHub
Release, or artifact set was published.

**Shipped in v2.50.0 (see docs/CHANGELOG.md):** OKF 0.2 derived export and
mechanical form check, contained Agent Plugin packaging, a reference-only
OpenClaw host profile, zero-call investigation projection builders, and
fail-closed data-loss and security fixes. Paid dispatch remains blocked
without a provider account-control verifier.

**Shipped in v2.49.2 (see docs/CHANGELOG.md):** the README again leads with
the expert product, current Expert Hub and profile captures are published, and
the screenshot and profile-table paths handle the current flagship roster and
long expert domains. Process-only spend caps no longer alter immutable checkout
policy provenance.

**Shipped in v2.49.1 (see docs/CHANGELOG.md):** expert-profile migration now
normalizes and validates schema versions consistently, refuses future or
fractional schemas, and re-reads under the profile save lock so it cannot
overwrite a concurrent newer save.

**Shipped in v2.49.0 (see docs/CHANGELOG.md):** attended metered authority is
now a persistent cumulative wallet chosen by the operator, with a separate
finite ceiling and durable reservation for each job. The wallet never
overdrafts, refills, or claims to be provider credit. Verified provider-side
prepaid or hard-stop controls are independently mandatory for dispatch, and
calendar ceilings apply at the same time, with the tightest boundary winning. Unattended work and expert
consultation still cannot use wallet authority.
No production provider account-control verifier ships in v2.50, so a funded
wallet does not enable a call against an open postpaid account. The transaction
is complete; provider-side execution authority remains deliberately absent.

The pictured maintainer fleet now leads with an explicit 25-expert flagship
roster while preserving its complete standard roster. Flagship membership is
user-curated local state, not a clean-install count. Cards report presentation
structure from durable expert state: portraits, standpoints, positions,
studied findings, and retained sources. The readiness label checks only those
structural facts and does not pretend to judge whether an expert is correct or
good. Sparse maintainer flagship experts were enriched through owned local
models and retained public source packs at `$0` model-provider cost.

**Shipped in v2.48.0 (see docs/CHANGELOG.md):** expert consultation is now
local Ollama by default or an explicit safety-eligible prepaid plan. Metered
consult is blocked before transaction and provider-client construction across
CLI, MCP, and A2A. The provider registry now carries the verified 2026-08-13
OpenAI, Anthropic, xAI, Gemini, and Azure posture, including GPT-5.6 Sol,
Terra, and Luna, Grok 4.6, Grok Build 0.1, and Claude 5 pricing corrections.
The paid-client ratchet dropped by one constructor site.

**Historical v2.47.0 behavior, superseded in v2.49.0:** attended API spend had
one non-configurable $2 total maximum rather than a per-call or calendar-window
allowance. Each settled API dollar and durable hold draws down the grant from
its issue-time baseline. Local and admitted prepaid-plan work records $0 and
does not consume it. MCP, schedules, loops, and automatic fallback cannot use
the grant. Status output, the web cost API, and the dashboard report the same
authority and remaining balance.

The path was proved with a real bounded run on 2026-08-12. A $2 OpenAI grant
improved the Knowledge System Evaluation expert from 0 to 20 canonical claims.
One extraction and five short semantic checks settled to exactly $0.011031,
left no active or unresolved hold, and the grant was revoked immediately after
verification.

**Shipped in v2.46.0 (see docs/CHANGELOG.md):** an expert now holds a view
rather than a list of claims. A position ledger keeps every view it has held
with what moved each one; a viva examines it and returns a reading list
separated from a genuine frontier; a perspective graph records the biography of
the standpoint. Expert directories are named from the expert's point of view -
`self.json`, `noticed/`, `hold/`, `became/`, `attend/`, `met/` - and all 57
experts migrated, verified field by field against a pre-migration backup with
zero differences. Metered API keys are moved out of the process environment at
startup rather than merely checked for.

**Shipped in v2.45.0:** the v2 expert stack is now
reachable from `consult`, an expert can source its own corpus, and several
measurements that were quietly false have been corrected. Corpus independence
is reported as effective origin count rather than document count; a
hand-assembled three-page corpus scores 1.0 against a nominal 3, while an
expert-sourced one reaches 18.5.

**The web UI is now built on the v2 layer**, which it previously could not
reach at all: twelve read-only routes expose the self-account, positions,
evidence chain and retained source text, and the roster shows what an expert
says it is rather than three counters that were the same everywhere. Portraits
are rendered locally from each expert's own account of how it wants to look.

**Where the honest gaps are.** The corpus accumulates; the understanding does
not. Every `study` recomputes findings and every `brief` overwrites the last,
so an expert that has existed for six months has read more than a new one but
has not learned more. Evaluation surfaces exist; held-out proof that an expert
is better remains an opinion: the one control-arm comparison run against a bare prompt was close on
a well-known topic, and Deepr's demonstrated margin is checkability and
specificity rather than knowledge.

**Who this is for, which the roadmap had left implicit.** The bottleneck when a
team moves from running a few agents to running many is context - what the
agents do not know and cannot be told again on every task. That is what an
expert is, and it is reached through the MCP surface rather than the terminal.
The consequence for prioritisation is stated in
[where-deepr-sits.md](docs/design/where-deepr-sits.md): work that improves what
a consult returns to an agent outranks work that improves what it prints to a
human, traceability is a feature rather than hygiene because nobody reviewing
six streams of output can check claims by hand, and a silently stale expert is
worse than none for exactly the same reason.

**Since then**, the loop grew the parts that make it inspectable rather than
merely runnable: an evidence graph joining claims to passages, a perspective
graph recording what moved a standpoint, a research practice holding live
questions and earned sources, a viva that examines an expert and returns a
costed reading list, and `expert status`, which distinguishes a stage that
*produced a file* from one that *produced a result*. Capacity now spreads
across prepaid plans and retires one that runs out mid-run.

Several of those existed already and were wired to nothing. Six modules this
round were found built, tested and unreachable, which is a pattern worth
naming: a module with tests is not a shipped feature.

**Sequencing:** the [Active Release Plan](#active-release-plan) is the sole
delivery order. The completed foundations and topic prerequisites below remain
reference detail. Baseline measurement precedes claims of improvement; default
preparation precedes durable learning and wider autonomy. Host distribution
and paid authority are separate deferred tracks.

0. **Close the standards foundation before widening distribution.** The three
   current targets have separate jobs: OKF 0.2 carries selected knowledge,
   Agent Plugins 1.0.0 packages Agent Skills and MCP declarations, and MCP
   2026-07-28 carries bounded runtime requests. None becomes Deepr's authority
   model.

   0. ~~**Pin standards truth and offline fixtures.**~~ **Done 2026-08-20.** The reviewed
      OKF 0.2 specification revision, checksum, valid bundle, and known-invalid
      legacy bundle are pinned, and the spec-derived validator runs offline at
      `$0` without inventing an OKF JSON Schema. Published Agent Plugins 1.0.0,
      Agent Skills, and MCP 2026-07-28 have immutable upstream revisions, byte
      lengths, and SHA-256 pins. The exact Agent Plugins schemas are vendored,
      representative plugin and skill fixtures run offline, and the existing
      blocking dual-era MCP conformance suite stays in force.

   1. ~~**Migrate the legacy OKF view to 0.2.**~~ **Done 2026-08-20.**
      `deepr-okf-profile-v2` now restricts root `index.md` frontmatter to
      `okf_version`, emits a date-grouped newest-first `log.md` without
      frontmatter, starts concept frontmatter on the first line, replaces
      `timestamp` with `generated.at`, and maps evidence references into
      `sources` with stable ids and body footnotes. Unknown types, extensions,
      omitted optional fields, and broken links remain consumable. `verified`
      is emitted only for recorded checker assurance; unsupported lifecycle,
      staleness, and computation claims remain absent. Import is permissive and
      verification-gated, and the belief, event, and edge stores remain
      authoritative. The v1 profile schema remains a deprecated compatibility
      record.

   2. ~~**Validate Agent Skills, then ship Deepr as an Agent Plugin.**~~
      **Done 2026-08-20 for the contained read-only foundation.**
      [agent-plugins.org](https://agent-plugins.org/specification) publishes
      version 1.0.0 as the current vendor-neutral package specification. Deepr
      already has both defined core component types: an MCP server and Agent
      Skills with `SKILL.md` export machinery. Generated and static skills now
      use only published frontmatter fields, with Deepr extensions in the
      required string-to-string metadata map. The package has closed
      `plugin.json` and `mcp.json` manifests, an immediate skill child, a single
      `deepr-mcp` stdio executable token, explicit plugin-data roots, zero
      primary and legacy spend ceilings, exact checksums, no credentials, and
      no expert database or knowledge-bundle extension. Streamable HTTP remains
      a later option after its authentication and no-surprise-bills boundary is
      independently safe.

   3. ~~**Prove clean installation before host recipes.**~~ **Done 2026-08-20
      for the read-only package profile.** A clean environment installs from a
      prebuilt wheelhouse with package indexes disabled, validates and exercises
      the extracted Agent Plugin archive, produces a byte-reproducible manifest,
      and invokes the local no-metered surface. The startup proof verifies that
      caller approval cannot bypass the read-only tool gate, explicit plugin-data
      roots override hostile inherited roots, and runtime state remains contained.
      General runtime network sandboxing remains a separate host responsibility.
      Host-specific configuration is a compatibility artifact only when a host
      does not support Agent Plugins or requires a narrower capability profile.

   This order matters: format truth precedes portable packaging, portable
   packaging precedes host-specific recipes, and read-only observation precedes
   steering or remote paid authority. The complete bridge sequence and gates
   live in
   [external-harness-investigation-bridge.md](docs/design/external-harness-investigation-bridge.md).

1. ~~**Durable identity for positions.**~~ **Done.** A position is keyed on its
   question and keeps that identity across a re-brief.
2. ~~**Stop destroying judgement on rebuild.**~~ **Done for positions.**
   `hold/history.json` is an append-only ledger; `hold/current.json` remains the derived
   current view. A revision closes its predecessor and opens a successor; a
   position a re-brief did not reach is closed as *not restated* rather than
   retired, because the expert did not decide to drop it.

   Running it twice was what made it real. The same corpus briefed twice
   produced seven differently-worded questions and restated none of the nine
   already held, because `build_brief` took no prior and a model with no memory
   legitimately rephrases. Showing the brief what it already holds took that
   from *0 revised, 9 not restated* to *7 revised, 0 not restated*.

   **Findings are still rebuilt wholesale.** Positions were the urgent half -
   they carry the falsifiers - but a finding ledger is the same shape and is
   what `study` needs before it can run unattended.
3. **Resolve prospective predictions against later material, and record the
   discrepancy only.** Brief synthesis now registers the immutable criterion
   and check date, and `deepr expert experience` exposes the due predictions.
   The signal is the gap between an ex ante position and a later grounded
   outcome; see [the-feedback-signal.md](docs/design/the-feedback-signal.md).
   Deliberately no controller in the first pass - adjusting confidence against
   an unvalidated signal is how a system optimises the wrong thing quietly.
4. **Preserve and explain complete position justification.** Close the current
   ledger fidelity gap before adding a separate Argument store: rationale,
   confidence basis, resolution, source-root counts, assumptions,
   counterevidence, and revision signals must participate in version identity.
   Then expose one `$0`, read-only `explain-position` projection from current
   judgment through beliefs to the best available evidence roots. Exact anchors
   join only after their own staging and verification gates pass. A first-class
   Argument remains eval-gated. Design:
   [position-justification-and-explanation.md](docs/design/position-justification-and-explanation.md).
5. **Prototype exact-evidence interchange and the semantic firewall in shadow.**
   Start with only immutable source assertions, beliefs, exact anchors, and a
   write-free relation classifier. The first measured question is whether
   `same_as_existing` corroboration can be preserved without a duplicate belief
   or false support. Upstream findings and relationships remain
   `candidate_only`; deterministic code owns form, provenance, allowed type
   pairs, and apply authority while local calibrated judgment owns meaning. No
   RDF, no sibling dependency, no canonical graph migration, and no paid call.
   Design:
   [epistemic-interchange-and-semantic-firewall.md](docs/design/epistemic-interchange-and-semantic-firewall.md).
6. **A point-in-time read.** `history_of(thread)` first, then `as_of(t)`, with
   `current()` as the zero-argument default. The wall-clock decay bug is
   closed: `get_current_confidence(as_of=...)` evaluates at the requested
   instant, and digest / OKF / `what_changed` pass that instant. The
   remaining work is the read API itself (`current()` as the default).
7. **Then, and only then, unattended operation** for the stages that already
   pass the reversibility test - `source`, `study`, `graph`, `viva` - with a
   quota preflight rather than a schedule. Two runs died mid-flight on quota
   exhaustion in a single session; a loop that does not model remaining
   capacity fails inside the most expensive step. S4's held-out value and
   recovery gates also apply; this historical prerequisite list cannot bypass
   the active release sequence.

**Refinements worth doing alongside, none of them blocking:**

- **`stage_contract` at the stage.** Brief, viva, profile, graph, and practice
  now refuse empty or uncited inputs before a model call or write. Status also
  requires cited findings on every position. Remaining: mid-call consult
  failover still cannot wrap a chat client.
- **Consult failover.** `--plan a,b,c` now skips a safety-blocked or exhausted
  name and uses the next eligible backend. Mid-call failover is still only on
  study and brief, because a consult builds a chat client rather than a
  completion callable.
- **antigravity on Windows.** Fleet status now marks a `.cmd` shim as blocked
  instead of explicit. Launch still needs a confined native binary mapping.
- **One time module.** 64 duplicated `_utc_now()` definitions and four
  hand-rolled UTC coercions guarantee closed-open intervals get implemented
  three ways.
- **The 38 D-grade experts.** Real belief stores with no retained corpus.
  They are not consultable and will not become so by accident.

Design: [docs/design/skills-as-learning-systems.md](docs/design/skills-as-learning-systems.md)
evaluates the wider "skills as bi-temporal learning systems" frame, maps what
Deepr already has against it, and is explicit about which parts are premature
and why.

## Superseded Status (v2.43.1)

**Unreleased host-wiring polish (from live Claude Code validation):** coding
hosts often fail because MCP tools never loaded (empty `mcpServers`, mid-session
brief without restart), not because experts are empty. Shipping
`deepr mcp install-host` (project `.mcp.json` + optional `claude mcp add`),
`deepr mcp host-brief` (stdio agent paste), doctor advisory for project
`.mcp.json`, and guide text that requires session restart + CLI fallback when
tools are absent. Lesson: install + restart is the product path; a brief alone
is not wiring.

**Unreleased exceptional-expert quality (same validation):** consults can be
mechanically correct and still only moderately useful. Design:
`docs/design/exceptional-expert-quality.md`. Shipped pieces: absorb
`--trust-class` (file defaults secondary), corroboration merge for multi-source
ceilings, claims inventory UX, `deepr expert quality` structural scorecard,
`deepr expert improve` research-plan-improve orchestrator. Remaining: primary
source packs, challenge consult mode, auto primary absorb only with operator
file authority. Known gaps in the shipped pieces: `expert improve` has no tests
and its `--execute` path calls the metered-gated `discover-gaps`; the four new
CLI commands have no CLI-level tests; there is no `reclassify` command despite
earlier notes implying one.

**Live validation finding (2026-09-01, Temporal Knowledge Graphs dogfood):**
the grounded brief explicitly listed Graphiti/Zep, contradiction-driven edge
invalidation, confidence trajectories, and production dual-time mapping as
unknown, while the structured expert state reported zero open gaps. The legacy
`expert discover-gaps` help also implied an executable clustering workflow even
though its metered path is quarantined. The help contract and CLI regression
were fixed in v2.50.9. Promoting brief-level unknowns into structured gaps
remains active work: model judgment must propose the semantic mapping, and a
reviewed graph commit must apply it. Do not replace that missing loop with a
lexical verdict.

**Unreleased living-expert research stack + diverse councils:**

| Doc | Role |
|---|---|
| [docs/design/expert-insight-layer.md](docs/design/expert-insight-layer.md) | **Corpus to perspective, not corpus to facts** - the missing reasoning stage |
| [docs/design/living-expert-research-stack.md](docs/design/living-expert-research-stack.md) | Research: Distillr, Learny, capacity |
| [docs/design/diverse-expert-council.md](docs/design/diverse-expert-council.md) | Research: multi-axis mock councils |
| [docs/design/mixture-of-experts-and-deepr-experts.md](docs/design/mixture-of-experts-and-deepr-experts.md) | Research: neural MoE vs the persistent fleet |
| [docs/plans/living-expert-research-stack.md](docs/plans/living-expert-research-stack.md) | Historical integration checklist; active ordering is in the release plan |
| [docs/design/exceptional-expert-quality.md](docs/design/exceptional-expert-quality.md) | Living expert / wiki quality bar |
| [docs/INTEGRATIONS.md](docs/INTEGRATIONS.md) | Instrument independence |

**Runtime order (operators):** (1) `council-plan` diverse roster from idea/README
-> (2) `make --local` each role -> (3) `deepen-plan` + Distill no-metered +
`absorb --trust-class secondary` -> (4) optional intent as primary stance ->
(5) `digest` + `quality` -> (6) `consult` with challenge prompt and explicit
`-e` roster -> (7) `improve` and re-deepen.

**Build order (see plan checkpoint, revised 2026-08-05 after a code-grounded
research pass):** Steps **0-3 done**. **Next is Step 3.5, a blocking decision:**
`expert absorb` can only emit atomic single-sentence `Belief` objects, so a
batch absorb built before that decision permanently flattens every Distill and
Learny corpus it ingests. Then Step 4 (`absorb-okf --trust-class`, then
`absorb-dir` with publisher-collapsed origin identity), Step 5 (Distill
preflight verifier and printed command rather than Deepr-side invocation),
Step 6 (spawn, seeded subscriptions, challenge consult as a packet change),
Step 7 (plan adapters only after proofs), Step 8 (re-scoped: the calibration
harness already ran and produced a degenerate single-bin curve, so the work is
honesty fixes rather than a first measurement).

Three findings from that pass are worth stating at roadmap level because they
change what "better experts" means:

1. **The echo chamber is also a retrieval defect.** Consult packet selection
   sorts by query overlap then effective confidence, while trust ceilings cap
   tertiary domain claims at 0.60/0.80 and leave operator-attested stance
   uncapped at 1.00. Absorbed project intent therefore structurally outranks
   corroborated domain evidence for the available packet slots, even on a
   well-deepened expert.
2. **Displayed confidence is mostly a policy constant.** Across the live fleet,
   77.4 percent of claims sit at exactly 0.60 and 91 percent of raw extraction
   scores are at or above 0.9, with one claim below 0.7. Rendering that as a
   two-decimal number invites agents to read a probability that was never
   measured.
3. **The typed perspective state already exists and is inert.** Stances,
   concepts, hypotheses, and agendas are defined, gated, and committable, but
   have zero production readers, zero populated instances across the fleet, no
   revision path, and drop their evidence refs on write.

**Capacity honesty:** Distill local no-metered = $0 API; Distill plan CLIs not
live; all Deepr production plan adapters blocked, including Claude for
managed-policy confinement; Learny typically metered; gap-execute defers
specialist instruments.

**v2.43.1 additions:** `deepr doctor` surfaces offline MCP host-interop
conformance under the MCP category; interop checklist, MCP README, and
agent-guide preflight treats `deepr mcp conformance` as the dual-era proof
gate. Paid dispatch remains frozen.

**v2.43.0 additions:** offline machine-checkable MCP host-interop conformance
(`deepr mcp conformance`, `deepr-mcp-conformance-v1`) proving dual-era
`2026-07-28` protocol constants, offline consult form contracts, remote smoke
and managed-conversation fail-closed postures, registration-manifest offline
shape, and the capabilities map at `$0` with no network or model. Approach
contract (`docs/APPROACH.md`) freezes open-source method claims and refusals.
Plan-quota operator guidance documents empty `ANTHROPIC_API_KEY` process
masking so `.env` cannot reintroduce a metered credential. Paid dispatch
remains frozen.

**v2.42.0 additions:** durable spend dispositions close historical orphaned
settled spend without ledger rewrite (`costs doctor` matched/disposed/
unexplained; `dispose` / `dispose-unexplained` / `dispositions`); offline
maximum-charge contract evaluation for metered chat (still fail-closed);
shared parent budget transaction substrate with durable journal, crash
replay, `open_gated_lifecycle_budget`, and `costs parent-budget`. Paid
dispatch remains frozen.

**v2.40.0 additions:** the eval harness now ships the opt-in
`deepr eval consult --structured-local` graph with immutable expert packets,
independent question-specific positions, exact require-all completion, one
owned-local synthesis, fixed resource envelopes, proven loopback Ollama cloud
disablement and GGUF materialization, and fsynced content-free `$0` attempt and
terminal markers. Paid research now persists an internal provider, model, job,
request, ceiling, and random binding before minting a one-use provider-object
grant at the non-overridable provider boundary. Canonical cost state now has a
durable identity, registry-prefix anchor, artifact high-water evidence, strict
JSON, and monotonic checkout caps. Ambiguous response or settlement evidence
consumes the reservation ceiling or freezes paid work, and local or plan-quota
model work requires private Deepr-minted zero-dollar proof. OpenAI 2.50.0,
Axios 1.19.0, and PostCSS 8.5.25 are current; TypeScript remains at the latest
release compatible with TypeScript ESLint.

**v2.39.0 additions:** offline provider-billing import now validates a bounded
normalized statement, distinguishes metered API, prepaid-plan, owned-local, and
unknown capacity, joins exact provider receipts to canonical cost events, and
stores content-addressed evidence only on explicit apply. Preview is write-free.
Unclean or failed apply freezes paid work and clean reconciliation never
unfreezes it. Paid account authority now requires fresh authenticated evidence
bound to the current freeze, provider, account, scope, credential fingerprint,
disabled overage, and a provider hard monthly limit. Self-asserted local files
cannot authorize. No production provider verifier or identity resolver is
installed, so metered dispatch remains blocked while local and proven plan
capacity continue. Cost state now uses a stable per-user root while strictly
including legacy source-checkout ledgers and holds; cross-root conflicts,
malformed state, and late migration state fail closed. CLI, REST, MCP, and web
share settled, held, unresolved, cap, headroom, and freeze truth. Keyword search
is local by default; metered semantic indexing requires an explicit aggregate
ceiling and confirmation. Legacy queued work without the versioned provider-
bound reservation contract cannot cross the provider boundary.
The final dependency audit also advances AWS CLI to 1.45.58 and Boto3 to
1.43.58 without changing runtime or paid-capacity behavior.

**v2.38.4 additions:** the frontend development lock now uses Globals 17.8.0,
and the Python lock uses Hypothesis 6.161.8 plus transitive tqdm 4.70.0, the
current compatible releases found by the final registry audits. Package
metadata, the exported version, and `deepr --version` now have a blocking
release invariant after the final artifact smoke test caught a stale exported
version. No runtime behavior or paid-capacity boundary changed.

**v2.38.3 addition:** the development lock now uses Hypothesis 6.161.7, AWS CLI
1.45.57, and Boto3 1.43.57, the current compatible releases discovered by the
final dependency audits after v2.38.2 was published. No runtime behavior or
paid-capacity boundary changed.

**v2.38.2 additions:** budget history now reads the strict canonical ledger
instead of an empty legacy side counter; budget and cost displays distinguish
settled spend, durable active holds, per-window remaining capacity, and the
maximum new paid call allowed by every cap together. The legacy `costs limits`
daily setter now fails instead of claiming that a dashboard preference is spend
authority, while its monthly setter updates the binding operator budget.
Current CLI thresholds are recomputed from canonical exposure. Central sync,
async, streaming, and fixed-cost metered wrappers preserve provider HTTP
request IDs, provider object IDs, and a local client correlation ID for later
invoice joins. No provider billing export import or account hard-limit
verification is claimed.

**v2.38.1 additions:** current stable Python and frontend dependencies, clean
Python and npm vulnerability audits, frozen lock consumption in CI and
containers, current ESLint and Tailwind configuration, pinned deployment
requirements and production base images, and queue cost displays that use the
same conservative accounted amount as the canonical ledger. Automated update
branches are disabled so dependency work remains human-authored, reviewed, and
short-lived.

**v2.38.0 additions:** one authoritative paid-spend wallet now binds CLI, web,
REST, MCP, workers, scripts, judges, embeddings, and expert maintenance to the
tightest persisted or environment ceiling. Settled spend and active holds are
checked atomically across per-job, UTC day, week, and month limits immediately
before dispatch. Paid APIs are explicit-only, unknown pricing and unbounded
requests fail closed, missing usage consumes the full reservation, divergence
freezes paid work, and composed paid fan-out remains disabled until it owns one
durable parent budget. Release and dependency automation are bounded so only
short-lived reviewed branches can reach the single releasable `main` branch.

**v2.37.0 additions:** experimental `$0` local evidence-first expert
investigations now provide immutable previews, distinct expert research lenses,
one bounded blinded discussion round, independent checking, dissent-preserving
synthesis, durable lifecycle controls, and separately staged factual and
perspective learning. Bulk learning is provenance-bound, atomic across every
selected ready envelope, explicit-only, and truthful about no-ops, model review,
truth, and novelty. Security and cost work closes remote ownership, MCP
authority, SSRF, process confinement, reservation and settlement, and
no-surprise-bills gaps. Claude plan execution in this historical validation
predates the September 13 managed-policy block; all production plan adapters
are now visible but execution-blocked. The complete local
validation used `$0.00` paid-provider spend and applied no dogfood learning.

**v2.36.2 additions:** metered chat dual confirmation
(``DEEPR_ALLOW_METERED_EXPERT_CHAT``), no double-ledger after durable settle,
deep-research final usage as overrun-only ledger rows, durable fixed-cost
skill-tool admission with fail-closed defaults, embedding dual-gate, soft cost
admission that fails closed on bookkeeping failure across citation/gap/
map-reduce/multi-pass/curriculum/synthesis/task-planner surfaces, and the
metered-chat re-enable review checklist. Live metered chat remains gated off.
The v2.40 audit removed that historical environment override entirely because
it could not prove a maximum total provider charge.

**v2.36.1 additions:** plan-quota CLI output streams are hard-capped at 8 MiB
with process-tree ownership on Windows and Linux; metered expert-chat complete,
stream, research, embedding, and allowlisted skill-tool paths share durable
reserve/dispatch/settlement substrate while live metered chat execution stays
gated (dual flag + ``DEEPR_ALLOW_METERED_EXPERT_CHAT`` confirmation); session turns serialize
and each call is capped by remaining session budget. See CHANGELOG.
Those historical controls are disabled substrate in v2.40 and cannot authorize
provider work.

**v2.36.0 additions:** one-shot CLI, MCP, and A2A consults now allocate a shared
trace id and open an append-only lifecycle journal before cancellable backend
setup or dispatch. Cumulative elapsed, logical-work, spend, capacity,
cancellation, and failure state are durable under bounded cross-process locks;
storage and settlement work runs off the event loop and remains owned through
cancellation. Metered council synthesis requires exact pricing, conservative
affordability bounds, full reservation, canonical settlement, and zero hidden
SDK retries. Live metered perspective fallback remains gated when stored expert
context is unavailable. Every standalone metered `ExpertChatSession` dispatch
also fails closed in v2.36; local and explicit plan read-only query remains
available, and no metered chat live validation is claimed.
`deepr eval deliberation` adds eleven frozen `$0`
structural cases and two published schemas without enabling a live multi-round
surface or making semantic verdicts. Plan-quota quota and `$0` cost events are
idempotent and durable across cancellation, runner failure, torn history, and
fsync replay; subprocess launch and cleanup preserve path-safe partial status.
The v2.36 validation pass made no paid provider calls. Live deliberation remains
gated on provider-call token and context enforcement, replay, resume, and
capacity-wait acceptance.

The same v2.36 safety audit gates unsafe metered expert lifecycle entry points:
nonlocal profile creation and `--learn`, API curriculum planning,
provider-backed refresh and synthesis, resume, normal metered CLI and MCP
reflection, API gap filling, explicit API sync and sync-all, paid portraits,
API consult-quality judging, live provider benchmarks, and paid corpus
calibration. Each stays disabled until it uses the shared durable per-call and
parent-run budget transaction with storage and tool pricing. Local, scheduled,
dry-run, history-only, and explicit plan-quota paths where available, plus `$0`
`eval calibrate --from`, remain available.

Direct provider research now builds one finite request envelope for preview,
reservation, queue metadata, final provider payload, and settlement. Unknown
pricing, unsupported context or output bounds, unbounded provider tool loops,
hosted storage, automatic paid fallback, and metered multi-call research fail
before provider work. Direct bounded single-job research was available in that
v2.36 baseline; v2.40 freezes production paid dispatch pending authenticated
account, endpoint, credential, billing-scope, and provider hard-limit proof.
Legacy metered fact checking, artifact generation, agentic artifact research,
and MCP sampling fallback also fail before provider construction. The published
Recon handoff now carries evidence observations only and grants no belief-write
authority.

**v2.35.0 additions:** scheduled local maintenance now observes GPU contention
without a model call and records bounded 30-minute, 2-hour, then 6-hour wait
guidance without falling through to paid capacity. Expert learning and compiled
memory now retain replayable evidence, apply verifier-ready graph operations,
advance freshness only from accepted knowledge changes, and enforce aggregate
run budgets and overlap guards. Browser expert chat uses explicit metered
approval, exact provider/model reservations, cancellation, and honest cost
settlement. Queue dispatch restores persisted reservation authority before
provider work. Python distributions now carry the built dashboard and CI
verifies wheel contents. Consult traces preserve exact runtime capacity and
roster metadata; semantic council acceptance remains explicitly gated.
Measured Python-first hardening now cuts root CLI cold start from seconds to
about 223 ms p95, bounds and host-serializes retrieval fanout, streams scraper
bodies under typed size ceilings, serializes quota-ledger writers across
processes, and records explicit evidence gates before any Rust, Go, Mojo, or
free-threaded Python production dependency is considered.

**v2.34.4 additions:** `deepr expert next NAME` now emits the read-only
`deepr-expert-next-v1` navigator over claims, freshness, gaps,
contradictions, and durable learning-loop evidence, returning a bounded set of
argument-safe command argv without judging semantic maturity or changing policy.
Portable expert documentation and `deepr doctor` now state the actual safety
contract: generic synced folders support sequential device use only, with one
writer at a time and a completed sync before switching devices. The staged
multi-device design moves toward device-partitioned immutable event journals,
deterministic replay, and explicit semantic conflict review instead of unsafe
last-write-wins files.

**v2.34.3 additions:** public API, single-job web, and batch web callers can no longer supply or read server-owned provider cleanup identifiers, closing two same-credential cleanup authorization findings validated on 2026-07-10. Cancellation now resolves the provider recorded on the job, reports success only when job state, cost-reservation closure, and provider-resource cleanup are confirmed, repairs interrupted closure on retry, and uses an atomic active-state transition so concurrent terminal history is preserved. Provider terminal states converge across worker and web paths with explicit handling for `incomplete` and `cancelled`; unknown future status values remain active and observable instead of being assumed terminal. CLI completion refreshes now require canonical cost settlement, idempotent provider cleanup with durable cleanup evidence, result persistence, and terminal queue state in safety order. Fixed diagnostics keep provider-controlled content out of public responses and logs. The Research Live surface stops polling on cancellation and keeps unconfirmed cancellation visible for recovery.

**v2.34.2 additions:** provider validation no longer echoes unexpected response content into console or dashboard-captured output, treats an unexpected response as a failed validation with a nonzero command exit, and benchmark-start validation returns only a fixed safe error instead of serializing an exception. Focused regressions cover both CodeQL source-to-sink paths and the validation failure signal.

**v2.34.1 additions:** dashboard benchmark approval now binds the exact run options to an exact machine-readable cost estimate and enforces it as both the preflight and runtime ceiling. Every benchmark evaluation, judge, and provider-validation call reserves before submission, settles a conservative ceiling to the append-only ledger, and consumes the same finite run budget. Reservations cover adapter output maxima and bounded search allowances; unknown pricing or context metadata fails closed. Native managed research agents, Gemini 3 grounding, and xAI search tools are excluded from paid benchmark execution until they expose deterministic request-level spend bounds, while the research tier uses bounded web-search orchestration. Grok 4.3 chat evaluation remains available through a no-tool Responses request. Benchmark subprocesses resolve from any working directory, malformed estimates fail closed, unbounded paid runs are refused, and destructive demo mutations serialize. Expert, trace, model, and settings surfaces now distinguish initial, empty, stale, partial-failure, retrying, and recovery states without discarding valid cached evidence.

**v2.34.0 additions:** the experimental dashboard now fails closed on provider readiness and cost estimation, reconciles queue and ledger semantics, exposes reliable live-update state, restores validated session-scoped research drafts without persisting uploads, preserves saved drafts until linked prompts are explicitly accepted, and improves narrow-screen and assistive-technology navigation. Frontend draft-state tests are now a blocking CI gate.

**v2.33.0 additions:** semantic recall preference evidence now uses standard IR metrics, a 30-case operating floor, deterministic paired bootstrap confidence intervals, exact retrieval-contract binding, recomputation, and live model-specific index-state validation while preserving lexical-first defaults. Provider-backed research across REST, web, CLI, batch, MCP, and internal orchestration now shares durable cross-process maximum-cost admission, atomic dispatch/cancellation claims, conservative ambiguous-outcome settlement, and provider-aware no-replay behavior. Direct CLI admission precedes provider file preparation, compensating and completion cleanup closes created resources, and team/campaign execution preserves configured queue paths, selected models, provider polling, and durable tracking without synthesizing pending phases. Paid document review, research planning, team architecture, campaign context-summary/review, semantic context-index, and expert-validation calls reserve the configured ceiling before execution and settle provider usage; automatic pre-confirmation context discovery is keyword-only.

Multi-provider research automation with expert system, domain-specific skills, MCP integration, native first-party instruments (Recon + Distillr + Primr; Phase 2b complete), and observability. 8000+ unit tests, 80% combined statement/branch coverage enforced on Python 3.11 through 3.15 (all blocking). Toolchain managed by `uv` (`uv.lock` committed); pre-commit hooks with ruff; strict mypy islands, dependency audit (`pip-audit`), SBOM generation, and a blocking Gitleaks history scan are wired into CI (see [Phase E](#phase-e-engineering-standards-and-code-quality-elevation-foundational-continuous)).


**Historical v2.36.2 baseline:** the evidence layer is available (`deepr eval continuity` + the calibration harness `eval calibrate`, design: [calibration-and-trust.md](docs/design/calibration-and-trust.md)); **agentic red-team metrics** now include `deepr eval red-team`, a local `$0` attack-success-rate verifier for prompt-boundary, MCP handoff and loop-status read-path, tool-spoofing, and trust-floor probes, plus `--save` trend artifacts under the configured benchmarks directory; **$0 local-model execution** (local-only `expert make --local`, Ollama backend, `expert sync`/`absorb --local`, plus `expert sync --local --fresh-context` and `--deep-context` for free-only retrieval context with optional SearXNG), **local comparison** (`deepr eval local` with a local Ollama judge; the then-exposed explicit CLI judge path is now quarantined), **local context evaluation** (`deepr eval local-context` comparing no/fresh/deep context), **source-pack sync artifacts** for context-bearing runs, **eval-artifact admission** (`deepr capacity admit --from-eval latest`), **runtime admitted-score quality gating**, **capacity next actions** (`deepr capacity next`, with `--probe` for a live `$0` local readiness check), and **capacity visibility** (`deepr capacity`, `capacity fleet`, `capacity probe-fleet`) are wired toward routing on owned/prepaid capacity before metered API, including the normalized `ResearchBackend` profile, append-only `quota_ledger.jsonl` substrate, pure backend eligibility for observed plan-quota state, pure backend selection with measured quality floors, and scheduled wait/action-plan guidance for recurring expert maintenance (design: [capacity-waterfall.md](docs/design/capacity-waterfall.md); fresh local context: [local-fresh-context.md](docs/design/local-fresh-context.md)); **durable expert loops** now record schema-versioned `ExpertLoopRun` state across scheduled waits, sync, gap-fill execution, reflection, and health-check runs, with CLI, MCP, and web rollups; **OKF interchange** exports derived bundles from structured state and re-imports through verified absorb; **expert memory cards** now expose `deepr-expert-memory-card-v1` and `deepr expert memory-card NAME --write`, a `$0` generated `EXPERT.md` orientation view over profile, manifest, belief events, and self-model state, including explicitly tagged theories and insights, self-research agenda, what would change the expert's mind, and agency scope; **hosted MCP foundation** includes HTTP/SSE serving, scoped keys, per-key budgets and rate limits, remote audit logs, smoke checks, registration manifests, deployment recipes, published schemas, and scheduler schemas for sync, gap-fill, reflection, and health-check maintenance payloads; **sequential portability** - `deepr init --data-dir` coordinates expert, report, and runtime roots for one-device-at-a-time use; stop Deepr services and complete file sync before switching devices ([ADR 0004](docs/decisions/0004-one-experts-root-and-portable-data-dir.md), [design](docs/design/multi-device-expert-continuity.md)); routing **quality priors** keep auto mode useful without paid evals; guided setup (`deepr init`) is stable; and expert handoff payloads now preserve grounding assurance per claim with verified and cross-vendor verified summary counts. The graph commit boundary now applies factual belief writes, verifier-supplied typed edges, verified gap promotions, verified exploration-agenda promotions, verified hypothesis promotions, verified concept promotions, verified stance promotions, and verified original-idea promotions through schema-versioned explicit apply operations while preserving `$0` no-model apply semantics. Claim-verification decisions can now carry read-only `candidate_only` recall context for memory-quality routing without changing readiness or writing the graph. Plan-quota CLI adapters now execute via the `research_fn`/chat-client seam (`deepr expert sync --plan <id>`, `deepr expert sync-all --plan <id>`, `deepr expert route-gaps --execute --plan <id>`, `deepr expert absorb --plan <id>`, topic `deepr expert learn --plan <id>` with `learn-web` retained as an explicit alias, `deepr capacity probe-plan <id>`, bounded concurrent `deepr capacity probe-fleet`, and bounded concurrent `deepr mcp validate-consult-fleet`) behind a deterministic auth-mode + no-surprise-bills gate; `deepr expert sync-all --scheduled` and scheduled `deepr expert route-gaps --execute` can consume admitted, quota-observed plan selections from the existing waterfall for roster-level sync and gap-fill maintenance, and non-dry `route-gaps --execute` now holds the per-expert `route-gaps` overlap lock plus deterministic startup jitter so overlapping scheduled fills skip cleanly before any engine or client construction. Legacy `deepr expert fill-gaps` and the web fill-gaps endpoint require explicit metered API acknowledgement before provider construction, while health checks and docs point ordinary gap filling to the local/plan-first scheduled route path. Codex and Claude are the clean auto-routable plan candidates once trusted headroom observations exist, while OpenCode is explicit-only until Deepr can verify the routed provider is OAuth/subscription or local. Kiro/grok/antigravity are explicit-only. Copilot remains visible/read-only and execution-blocked pending deterministic estimation, reservation, usage settlement, and canonical cost-ledger support. `deepr capacity refresh-quota codex`, `deepr capacity refresh-quota claude`, and `deepr capacity refresh-quota grok` record trusted metadata quota windows without model calls (design: [plan-quota-cli-backends.md](docs/design/plan-quota-cli-backends.md)). Live validation on 2026-06-30 confirmed Codex, Claude, Grok, and Antigravity plan probes work on this workstation at `$0` tracked daily spend; Grok and Antigravity remain explicit-only because their policy and automation risk did not change. Remaining capacity work is Grok heavy-consult reliability diagnostics, Antigravity live window/credit probes, remaining scheduler dispatch beyond sync-all and gap-fill, and auto-mode runtime integration. Remaining reach work is live third-party host registration and broader hosted-operational validation. Remaining red-team work is broader adaptive MCP extraction probing, expert-chat harness coverage, and ingestion-path corpora. The cross-cutting principle for what deepr hardcodes vs lets the model decide (workflow vs agent, determinism on side-effects not meaning) is set in [AGENTIC_BALANCE.md](docs/plans/AGENTIC_BALANCE.md); the boundary for which checks specifically are deterministic vs model-based is its instance in [checks-deterministic-vs-agentic.md](docs/design/checks-deterministic-vs-agentic.md).
**Current v2.40 quarantine correction:** the historical baseline above records
surfaces that once executed, not current authority. All external CLI judge
requests now fail before process creation. Deepr's outbound `smoke-http`,
URL-based `validate-consult`, and both managed and URL-based
`validate-conversation` modes fail before network, server, socket, or model
executor construction. The inbound loopback HTTP server and local container
remain executable. AWS, Azure, GCP, and Cloudflare deployment files are
mechanically inert reference templates, not supported hosted surfaces.

**Perspective-label correction (2026-07-18):** the legacy phrase "verified
hypothesis/concept/stance/original-idea promotion" in the current-main history
means that a model verifier admitted the typed operation through the commit
contract. It does not mean externally verified truth, verified novelty, or
human review. New surfaces use `model_assessed_well_formed`,
`operator_confirmed_apply`, and `human_reviewed: false` so these different
claims cannot be collapsed.

**Plan-quota safety correction (2026-07-18):** transport compatibility and a
zero-dollar Deepr ledger event do not prove that a CLI is safe for untrusted
research prompts or that the vendor will not bill. Claude Code is the only
current safety-eligible adapter. Every dispatch requires a fresh provider
observation that paid extra usage is explicitly disabled, written durably before
the vendor process starts. Claude runs pinned Sonnet in safe mode with explicit
empty tool and MCP surfaces and disabled session persistence and slash commands. Missing,
malformed, enabled, or unwritable overage state fails closed. Antigravity is now
execution-blocked because its native tools and
transcript side effects cannot be confined for an untrusted prompt. Codex,
OpenCode, Kiro, Grok, Antigravity, and Copilot remain fleet-visible but fail
before vendor dispatch because native-tool confinement, stored provider/auth
provenance, prepaid overage posture, or full metered accounting is unproven.
This supersedes older current-main and live transport statements below.
Explicit `--plan` never bypasses the safety gate.

**Plan-quota enforcement re-audit (2026-08-21):** Codex, Grok Build, and
Antigravity again carry explicit production execution blocks. Their hardened
argument builders remain defense-in-depth and future conformance fixtures, not
proof of native-tool confinement, subscription billing posture, or execution
authority. Claude Code remains the sole executable plan adapter under the
fresh paid-extra-usage-off proof described above.

**v2.36 capability correction:** references below to explicit metered expert
profile, curriculum, refresh, gap-fill, compiled-sync, corpus-calibration, or
chat execution describe earlier implementation history, not current usable
capacity. Those paths now fail closed pending the P1 shared durable transaction.
Local and safety-eligible explicit plan-quota expert paths remain available. Core metered
research and separately bounded API council synthesis are unaffected.

**Health-check continuity correction (2026-07-11):** ordinary manual and scheduled health audits remain read-only and do not create `ExpertLoopRun` state. Durable health-check loop records apply only to explicit `--archive-stale` mutation, confirmation-wait, overlap, and completion paths. Scheduled audit plans use `deepr-health-check-action-plan-v2` without `loop_run`.

**v2.32.0 additions:** public README screenshots now use isolated safe demo cost data and future screenshot QA refuses over-limit cost captures unless explicitly overridden. The blocking strict mypy gate now covers security, queue, storage, tools, routing, worker, webhooks, A2A, and the importable `deepr.skills` package in addition to the original strict islands, while the roadmap explicitly tracks the remaining bundled skill tool-script typing boundary. The A2A Agent Card property tests now assert the current built-in `deepr_consult_experts` skill contract, and the official MCP `2026-07-28` release candidate is tracked as a future protocol migration watch item.

**Cycle 24 capacity validation update (2026-06-30, historical transport evidence):** `deepr capacity validate-fleet` bundles selected plan CLI transport probes with no-metered consult-contract validation and emits `deepr-plan-fleet-validation-v1`. The workstation run showed Codex, Claude, Grok, and Antigravity transports returning at `$0` Deepr spend; this did not prove safe native-tool posture or vendor billing treatment. The 2026-07-18 plan-quota safety correction above controls current execution.

**Copilot cost-safety correction (2026-07-11):** Copilot is visible/read-only
capacity metadata, not an explicit execution backend. Its per-token billing
cannot be truthfully represented by the non-metered plan adapter's `$0` ledger
event. Probe, sync, and absorb paths now reject it before probe or client
construction, including JSON and `-y`, until deterministic estimation, durable
reservation, usage settlement, and canonical cost-ledger support exist.

**Cycle 25 sync-all capacity update (2026-06-30):** `deepr expert sync-all` now supports `--plan <id>` for one explicit non-metered plan backend across a whole roster pass, and scheduled automatic roster sync consumes the existing waterfall's admitted, trusted-quota-observed plan selection instead of waiting or falling through to metered API. Metered-at-margin CLI backends remain rejected for roster plan dispatch. The earlier `--api` roster path is execution-gated in v2.36 until the shared parent reservation and exact child settlement contract exists. The follow-on scheduler work moved to gap-fill dispatch, broader scheduled surfaces, and auto-mode runtime integration.

**Cycle 26 scheduled gap-fill capacity update (2026-06-30):** `deepr capacity admit-plan <backend> --task-class gap_fill` now admits non-metered plan capacity for gap-fill maintenance, and `deepr expert route-gaps NAME --execute --scheduled` consumes the existing waterfall's admitted, trusted-quota-observed `gap_fill` plan selection before it runs. If that selector does not return local or non-metered plan capacity, scheduled gap-fill still waits instead of spending on metered research. Remaining capacity work is Grok heavy-consult reliability diagnostics, Antigravity live window/credit probes, scheduler dispatch beyond sync-all and gap-fill, and auto-mode runtime integration.

**Cycle 27 route-gaps overlap update (2026-06-30):** non-dry `deepr expert route-gaps NAME --execute` now accepts `--jitter`, applies deterministic startup jitter, and holds the per-expert `route-gaps` overlap lock across gap-fill engine construction and execution. A colliding run exits 0 with a skipped outcome and records `overlap_locked` without constructing any gap-fill engine or client. Health-check archive and reflection follow-up execution now use the same skip-before-mutation pattern. Remaining scheduler guard work is broader library wrappers where they still mutate or call long-running tools.

**Fleet autopilot (Phase 4d, current main):** the roster now self-maintains end to end. `deepr fleet status` is a read-only `$0` roster-health watchdog (non-zero exit when any latest run failed or durable fleet state is unreadable); `deepr expert sync-all` syncs every due expert in one capacity-aware pass (owned/prepaid capacity first, admitted quota-observed plan dispatch when available, per-expert budgets within a ceiling, skip-not-fail, overlap-locked); and `deepr fleet install-schedule` emits the correct host scheduler recipe for Windows Task Scheduler, cron, or systemd. The configured off-box heartbeat is now configuration-visible but delivery-blocked because Deepr cannot prove the external service's billing source or marginal cost. Each pass is made safe and cheap by a content-hash pre-sync change-detection gate, a per-(expert, verb) overlap guard plus deterministic startup jitter, budget degradation tiers plus a value-of-spend gate, and a TTL sweep for leaked budget reservations. Knowledge quality gains a **cross-vendor maker-checker** only through an admitted local or safety-eligible plan path.

**v2.29.0 additions:** the bounded second-checker escalator now has an operator seam - `deepr expert absorb` and `deepr expert sync` accept `--second-checker-plan` (used with `--check-grounding --checker-plan`) so a *weak* first grounding verdict escalates to a distinct third-vendor plan CLI, built lazily; a clean SUPPORTED verdict is never escalated, and grounding stays advisory (assurance metadata, never a storage gate). `deepr expert loop-status` (and the `deepr_expert_loop_status` MCP tool) now also report a non-probing `$0`/prepaid next-run capacity outlook per maintenance task class plus a `due_subscriptions` summary, both read-only with no live probe.

**v2.30.0 additions:** the verification spine's promise is now falsifiable. `deepr eval grounding-correctness` is a `$0` (local Ollama default) eval that runs the grounding checker over a curated golden set of human-labeled `(claim, evidence, label)` entailment triples and reports whether a SUPPORTED verdict is actually correct - `support_precision`, `false_support_rate` (the dangerous over-claim), recall, abstention, per-label accuracy - as `deepr-grounding-correctness-v1`, with a `--set baseline|hard|all` selector (the `hard` set adds lexical traps, unit/number contradictions, shared-entity distractors, and `partial` conjunctive-claim cases). Live baseline+hard result on `qwen2.5-coder:32b`: 100% support precision, 0% false-support across 50 cases - the verification is measurably real, not theater (a bounded curated set, not proof at scale). Separately, `deepr route explain "<query>"` is a `$0`, no-model inspect-before-spend command that shows which experts a consult would fan out to (deterministic keyword-overlap selection router, never a quality verdict) and the non-probing capacity outlook, as `deepr-route-explanation-v1`.

**v2.31.0 additions:** the grounding stamp finally reaches the step that writes an answer. Council consults now *disclose* each selected belief's grounding assurance into the synthesis packet - an inline `cross-vendor verified` / weaker `same-vendor verified` label next to the existing confidence and contested markers, a `beliefs_verified` count in the perspective `context` for programmatic hosts (carried verbatim into `deepr-consult-v1`, so MCP/A2A hosts see it), and a synthesis prompt that now defines those labels so the model can read them. Per AGENTIC_BALANCE this is disclosure, not a gate: deterministic code surfaces the label; the synthesis model owns how much to weigh it. Lexical-overlap selection order is unchanged and an unverified belief is never dropped or penalized - the naive alternative (moving grounding into the read-time trust ceiling) was rejected as brittle, since it would let one model verdict retroactively and permanently gate a belief. Grounding assurance was already recorded on beliefs and surfaced in handoff/recall/memory-card summaries; this closes the last gap by carrying it into synthesis. The "which levels count as verified" semantics now live once on `CheckAssurance` (`VERIFIED_ASSURANCES` / `ASSURANCE_LEVELS`), shared by the council packet and the handoff summary.

**Purpose, outcome, and value-evaluation foundation (2026-07-16):** `deepr expert blueprint`
now creates explicit `deepr-expert-blueprint-draft-v1` files and zero-call
`deepr-expert-blueprint-preflight-v1` artifacts before any authority exists.
Preflight validates form, normalizes and hashes the draft, summarizes structural
coverage, and supplies review questions while explicitly denying semantic
assessment, human-review claims, canonical writes, and scope authority. Apply
records an operator attestation in append-only `deepr-expert-blueprint-v1`
history; reviewer identity remains unverified and human authorship is not
claimed. `deepr expert record-outcome` and `deepr expert outcomes` add the same
honest operator-attestation boundary for later decision observations, with
optional consult, belief, source, and outcome-evidence links.
`deepr eval expert-value NAME --template` now emits an intentionally incomplete,
blueprint-bound four-arm workbook, and `--from-file` validates completed
operator semantic and protocol attestations over hashed source worlds and run
artifacts before reporting separate quality, stale-memory, false-support,
transfer, cost, effort, and
cost-only break-even measures. The evaluator itself costs `$0`, makes no model,
provider, or network calls, writes only to an explicit output path, adds
reproducible 95 percent paired-bootstrap intervals without superiority flags,
selects no winner, and changes no default. Default operator-attested mode does not
open referenced files. Explicit `--artifact-root` mode independently
root-confines and recomputes every declared local SHA-256 binding before a
report can be written. External arm execution can still consume the capacity
and cost recorded in the workbook. This closes the measurement path needed for
longitudinal proof; it is not itself proof that an expert improved.

### Source-world preparation progress

- [x] September 5, 2026: add the read-only `eval expert-value-sources` contract
  for strict nested manifests, explicit cutoffs, source-version continuity,
  bounded byte verification, and report output outside the evidence root.
  [Design and limits](docs/design/source-world-preflight.md).
- [x] September 5, 2026: Windows regressions reproduced trailing-period and
  trailing-space paths counting the same file through aliases. The preparation
  reader now rejects these ambiguous names while preserving internal spaces.
- [x] September 5, 2026: freeze the local four-arm operational rehearsal
  protocol covering arm preparation, memory scope across worlds, native local
  binding and retained request evidence, worker isolation, and blocked/failed/
  answered outcome handling.
  [Protocol and limits](docs/design/local-four-arm-rehearsal.md). Briefing
  synthesis now accepts an explicit historical cutoff so a synthetic world's
  prospective predictions survive a later execution date. Writing a protocol
  is not executing it and supports no value claim.
- [ ] Materialize equal neutral source inventories into isolated arm roots,
  bind effective model/context/memory state, and collect blinded answer reviews.
  Structural preparation does not satisfy the v2.51 value gate.

### Shared chat inventory correction

- [x] September 5, 2026: a command-level reproduction found blocked research
  and stored skills advertised as available, an unsupported free-search claim,
  and model-switch help for an inspection-only handler. Shared inventory,
  mode, and model help now match their runtime limits. Regressions cover both
  command prefixes and all modes without provider calls or tool execution.

## Detailed Promotion Gates

The [Active Release Plan](#active-release-plan) is the only delivery sequence.
The numbered entries below are durable topic identifiers and prerequisite
detail, not another priority list. No Surprise Bills outranks every topic.
Local `$0` and safety-eligible plan quota stay preferred. Effective paid
authority remains `$0.00` unless both the attended v2.49 wallet path and every
provider-proof gate apply. Historical July 2026 ledger overshoot remains the
design standard, not a closed story.

0. **No Surprise Bills: spend caps that cannot be overshot (governing money
   invariant, outranks every feature and every version).** The July 2026
   incident is the standard to design against: it was initially detected at
   $37.99, and the canonical July ledger now shows $38.52 settled against a
   $10/month budget. The budget display had shown $0.00 and no paid artifact for
   that campaign survived. Exposure reached 385% of the ceiling, or 285% over
   it, without surfacing for 24 days.
   Active documentation examples retain an independent calendar ceiling of
   `$5.00` or less. The v2.49 wallet is instead an operator-chosen cumulative
   drawdown that never refills on a calendar boundary; every job also names a
   finite ceiling. Historical July spend remains a warning, not authority for
   a new run. Local owned-model work is marginal `$0`; plan capacity is admitted
   only when paid overage is proven disabled; every other opaque or untracked
   external path blocks before dispatch.
   That is an extreme, unacceptable failure class; a cap that can be exceeded
   is not a cap.

   **The converse is equally binding: a cap the owner cannot raise is not a
   control, it is a wall.** The goal is bounded *authorized* spend, not zero
   spend. "No surprise bills" means no bill the operator did not ask for; it
   does not mean no bills. A guard that refuses an explicit, informed
   instruction to spend a stated amount fails the user exactly as badly as one
   that overshoots, and it has a second cost: it leaves the paid path
   permanently unexercised, so nobody learns whether the accounting works until
   real money is finally at stake. Deepr defaults to local `$0` and admitted
   plan quota because that is cheapest, not because paid work is forbidden.

   The shape to build toward is the cloud-platform budget cap: **a total
   ceiling, not a blank cheque and not a recurring allowance.** A one-time
   `$20` cap stops at `$20` forever; a `$20` monthly allowance re-arms twelve
   times a year and is `$240` of annual exposure. The non-renewing cap is the
   safer posture and must be treated as such wherever a provider exposes one,
   rather than being refused for lacking a reset cadence.

   Concretely, as of this change: `absolute_deepr_ceiling_usd()` replaces a
   hardcoded constant. The default stays `$5.00` and fail-closed. An operator
   raises it deliberately through `DEEPR_MAX_SPEND_CEILING_USD`, never through
   anything a model or a request can influence; the raise is bounded by
   `MAX_RAISED_CEILING_USD` (`$100`) so a typo cannot authorize a fortune; a
   value below the default is honoured rather than clamped up, because asking
   for less exposure must always be allowed; and the ceiling in force is
   reported in every contract summary, so any charge traces back to the moment
   it was authorized. Closed 2026-07-25/26 (143-agent adversarial audit, 25
   confirmed cost bugs, all criticals and highs fixed): ledger-anchored
   reconciled spend on every surface, fail-closed approval on unreadable
   ledgers, `DEEPR_MAX_COST_PER_*` enforced across CLI/web/REST with the
   tighter bound winning, the monthly gate wired into `deepr research` and
   MCP dispatch, ambiguous-POST retry double-billing eliminated,
   artifact-before-settlement ordering everywhere, strict ledger tracking by
   default, and four spend-truth surfaces (`budget status`, `doctor` Spend
   section, `costs doctor`, dashboard over-budget/orphaned banners).
   Remaining committed work, in order:
   - [x] **Hard freeze at breach** (2026-07-25): every metered dispatch resolves
     the shared operator wallet, zero is a freeze, and `deepr budget freeze` /
     `unfreeze` provide a manual kill switch. A reported cost above its exact
     reservation freezes paid API capacity before another process can reserve.
    - [x] **Headroom reservations** (2026-07-25): the durable transaction proves
     settled + every active hold + the new worst-case ceiling against each
     window. Dispatch rechecks the aggregate under the same policy lock, so
      positive cap reductions and newly recorded spend stop old holds too.
    - [x] **Package-independent legacy accounting** (2026-07-28): validated
      checkout ledger and reservation roots are persisted in an append-only
      registry under the canonical home root. Installed wheels and editable
      source therefore retain the same known accounting set, and a missing
      registered artifact blocks authority instead of reporting zero. Doctor
      health names the primary write path and every contributing read path.
   - [x] **Weekly cap** (2026-07-25): `DEEPR_MAX_COST_PER_WEEK` joins
     job/day/month in `core/cost_caps.py`; the hierarchy is normalized as
     per-job <= day <= week <= month and the tightest authority wins.
   - [~] **Threshold alerts that reach the operator**: `costs show` and `costs
     alerts` now recompute live 50/80/95/100% state from strict settled spend
     plus durable holds, and 100% remains a doctor error and dispatch block.
     Still surface thresholds at dispatch time and in the dashboard status bar,
     then add a durable notification outbox and monitored delivery sink.
   - [~] **Provider-authoritative billing reconciliation and account controls**:
     bounded offline import, strict receipt reconciliation, capacity-class
     separation, immutable apply evidence, and divergence freeze shipped in
     v2.39.0. Complete provider-specific authenticated source verifiers and
     current credential-identity resolvers before paid authority can be
     restored. Imports include provider account/project scope,
     billing period, currency, source hash, request/job/object identifiers,
     billed units, actual charge, credits, adjustments, tax, and plan-versus-API
     classification. Paid dispatch freezes on unexplained positive invoice drift.
     Record provider hard-limit or overage-off posture only as verified,
     operator-attested, or unknown. Never infer account protection from Deepr's
     internal cap.
   - [~] **Settle-time divergence and provider-complete pricing**: the
      divergence event, cross-process freeze, canonical queued-model pricing,
      and exact provable OpenAI-compatible web-search and code-interpreter
      charges are shipped. Missing or inconsistent model, usage, tool, or
      settlement evidence consumes the reservation ceiling or freezes paid
      work. Finish complete envelopes for autonomous server-side tool loops and
      hosted storage before enabling them. Grok search and legacy deep-research
      chat remain gated because a token cap does not bound their autonomous
      tool bill.
    - [ ] **One parent graph budget before paid fan-out**: reserve the sum of all
     runnable child envelopes before enqueue, give each child a non-increasing
     slice, count every expected success/failure/timeout, retry only failed
     branches, and report incomplete fan-in as partial. Composed docs, team,
      campaign, and other paid fan-out remain gated until this contract ships.
    - [~] **Canonical cost-state consolidation before paid recovery**: a stable
      canonical cost-state identity, monotonic source-registry prefix, ledger
      and reservation high-water digests, strict duplicate-key rejection, and
      monotonic checkout `.env` caps now bind editable and installed processes.
      Missing, truncated, replaced, or widened registered state keeps paid
      authority at zero. Still migrate every legacy artifact under locks,
      preserve recoverable source evidence, and add an independent monotonic
      anchor so a whole canonical-root rollback cannot look internally valid.
   - [ ] **Remaining audit follow-up** (`.agent/cost-audit-2026-07-25.json`):
     finish threshold delivery, provider-specific authenticated account-control
     verification, batch-auto attribution, prep-campaign resume identity,
     provider-complete tool fees, and fsync fault-injection coverage.
     Curriculum hidden retries, canonical counter seeding, legacy terminal
     pollers, immediate missing-usage settlement, and REST spend truth were
     closed on 2026-07-25.
   - [x] **Opaque external execution quarantine** (2026-07-29): arbitrary CLI
     judges, skill tools, generic outbound MCP and A2A calls, SearXNG upstream
     search, remote heartbeat delivery, ngrok, cloud deployment helpers, hosted
     blob storage, portrait generation, and unaccounted server-side tool loops
     now block before process, network, client, reservation, or durable-write
     side effects. Direct local Ollama and plan quota probes disable ambient
     proxies and redirects so an external intermediary cannot forge `$0` or
     paid-overage-off authority.
1. **Graph commit apply path for compiled expert memory** (largely shipped through v2.43; residual polish only) - finish the write boundary after the shipped compiler envelopes. Already done: `deepr-source-pack-manifest-v1`, `deepr-source-note-v1`, explicit `deepr expert sync --compile-claims`, `deepr-semantic-claim-extraction-v1`, `deepr-claim-verification-v1`, verifier-supplied typed candidate edges in claim verification, compiler-side `candidate_only` recall context on claim-verification decisions, `deepr-graph-commit-envelope-v1` as an apply-gated no-write envelope for verified factual decisions and candidate-to-candidate typed edges, `deepr-graph-commit-envelope-v2` with verifier-gated `promote_gap` operations, `deepr-graph-commit-envelope-v3` with verifier-gated `promote_exploration_agenda` operations, `deepr-graph-commit-envelope-v4` with verifier-gated `promote_hypothesis` operations, `deepr-graph-commit-envelope-v5` with verifier-gated `promote_concept` operations, `deepr-graph-commit-envelope-v6` with verifier-gated `promote_stance` operations, `deepr-graph-commit-envelope-v7` with verifier-gated `promote_original_idea` operations, `deepr-graph-commit-envelope-v8` with structured temporal qualifiers on verifier-supplied typed edge operations, explicit `deepr expert apply-graph-commit` for idempotent factual belief, typed-edge, temporal edge qualifier, gap-promotion, exploration-agenda, hypothesis, concept, stance, and original-idea writes, `deepr-graph-commit-apply-v1` apply results, local `candidate_only` recall, generated `deepr-expert-memory-card-v1` / `EXPERT.md` views, store-backed `candidate_only` recall routing for ready claim-verification candidates, optional sync-side verifier plus staged graph-commit sidecar artifacts for replayable review, concrete budget-gated `SemanticClaimVerifier` wiring for local, explicit plan-quota, and metered API `expert sync --compile-claims`, sync-side graph-commit apply for compiled claims with compatibility `--apply-compiled-claims`, sync apply regression coverage for verified gap, exploration-agenda, hypothesis, concept, stance, and original-idea promotions through an injected metacognition tracker, sync-level replay coverage proving tracker-state already-applied results still report `synced` without duplicate state writes, fail-closed cadence behavior when the apply result sidecar cannot be written, default compiled sync migration away from legacy absorb with `--stage-compiled-claims` as the explicit no-write staging path, and first-class temporal edge qualifier persistence through claim verification, graph-commit envelopes, and idempotent apply. Original ideas now surface in memory cards, handoff payloads, consult context, and read-only recall as labeled perspective state, never as verified external facts. Temporal edge qualifiers now surface in read-side perspective deltas, belief explanations, the continuity memory-quality metric, the `deepr_temporal_edges` MCP filter surface, and generated expert digests. It must preserve the agentic boundary: deterministic code owns schema, spend, provenance, idempotency, locks, and writes; calibrated model judgment owns support, contradiction, deduplication, temporal scope, edge type, temporal edge meaning, gap quality, agenda quality, hypothesis quality, concept quality, stance quality, and original-idea quality. Why: graph mutation is the point where bad meaning becomes durable, so it needs one narrow, replayable, auditable commit point.
   - [x] Live-validation closure (2026-07-11): a compiled video-expert sync produced seven verifier decisions, four ready and three insufficient, but the aggregate blocked verification status incorrectly vetoed all four valid operations. Graph envelopes now select only verifier-ready operations, retain every rejected candidate and reason, and permit atomic apply when top-level artifact integrity is sound. Top-level schema, kind, model-response, and selected-operation failures still block the whole apply set. Regression coverage preserves the observed 4-ready/3-blocked shape through sync and apply.
2. **Longitudinal expert value proof (required for v3.0)** - prove that a compiled, maintained
   expert improves repeated decisions compared with fresh frontier research and
   simpler memory baselines. Shipped foundations include purpose and outcome
   contracts, `deepr-expert-value-review-v1`,
   `deepr-expert-value-report-v1`, and `deepr eval expert-value`. The evaluator
   binds the exact current blueprint, requires at least two linearly chained
   frozen source worlds and the same acceptance cases across all four arms, and
   keeps correctness, source relevance, factual support, false support,
   invalidated-belief reuse, abstention, update behavior, transfer, reviewer
   effort, cost, and outcome links separate. Pairwise deltas use reproducible 95
   percent paired-bootstrap intervals, and a failed update stays in the
   completion denominator without a fabricated latency. Default
   operator-attested mode does not open artifact references. Semantic and
   protocol attestations record unverified identity and no human-authorship
   claim. Explicit
   `--artifact-root` mode root-confines local references and independently
   recomputes every bound SHA-256 digest before reporting. Neither mode runs
   arms, inspects answer text, infers semantic labels, ranks arms, assesses
   statistical sufficiency, attributes outcomes causally, or changes a default.
   Next run one flagship expert with blinded, randomized semantic review and
   explicit operator attestation, then
   publish the completed workbook, artifacts, and report before using any result
   to propose a default, prompt, retrieval, or learning-policy change. No
   aggregate score may hide false support, stale-memory reuse, or negative
   transfer. Design:
   [expert-purpose-and-value-loop.md](docs/design/expert-purpose-and-value-loop.md).
   Why: the differentiator is not that Deepr remembers more; it is that
   operator-accepted, current, reusable state measurably helps over time.
3. **Temporal knowledge graph completion and memory quality (continuing evidence track)** - first-class temporal edge qualifiers now surface in read-side perspective deltas, belief explanations, expert-memory quality checks, the host-agent `deepr_temporal_edges` filter surface, regenerated expert digests, and `deepr eval continuity` generated-view checks after default compiled sync applies verified graph commits and persists verifier-supplied temporal edge context. Semantic recall now has a first-class local `$0` construction path: `deepr expert refresh-semantic-recall --local-embedding-model` embeds missing or stale belief claims through a local Ollama embedding model on the existing local client seam, and `deepr expert semantic-recall --local-embedding-model` computes the query embedding locally so indexed vector recall works without any caller-side embedding pipeline; both paths are explicit, no-metered-fallback, and stay `candidate_only`. Compiled-sync claim verification can now use that index: `deepr expert sync --compile-claims --recall-embedding-model MODEL` embeds ready claim statements through the local `$0` embedder and routes verifier recall context through indexed belief vectors, degrading to lexical routing instead of blocking the gated verification call when the local embedder fails, and the persisted claim-verification sidecar records the exact recall packets the verifier prompt used so the per-candidate `method` field stays honest on the durable artifact. `deepr eval recall NAME --cases PATH` now provides that `$0` evidence surface: it compares lexical and indexed-vector routing on operator-labeled cases (local or precomputed query embeddings) and reports hit rate, mean reciprocal rank, and per-metric winners as routing evidence only. `deepr eval recall NAME --cases PATH --record-cases` now accumulates those operator-labeled cases in a runtime-local `deepr-recall-eval-case-library-v1` library, `deepr eval recall NAME --query TEXT --relevant-belief-id ID --record-cases` captures one reviewed case without a scratch JSON file, and `deepr eval recall NAME` can rerun against that accumulated set without touching graph state, beliefs, or vectors. Consult traces now preserve selected stored-belief ids and trace mining emits review-required `deepr-recall-eval-case-candidate-v1` drafts when a failed-check, low-context, or middle-context candidate has selected belief context; they are not auto-recorded as labels. Claim-verification decisions now use the same candidate contract for duplicate, contradiction, or temporal-scope memory blocks that had recall context, preserving candidate belief ids for operator review without asserting relevance. Recall eval reports now include a conservative scheduler-preference eligibility block: vector routing is eligible only after enough labeled cases, required vector metric wins, and complete current vectors for the requested model. Claim verification can now consume an explicit recall route preference block and try vector-only recall first while preserving lexical fallback when the preference is absent, ineligible, or produces no vector hits, and `deepr expert sync --compile-claims --recall-embedding-model MODEL --recall-preference-report PATH` validates a local recall eval report for the same expert and model before threading only its scheduler-preference block into the verifier prompt. A `$0` regression now validates that an accumulated recall case library can generate an eligible report before sync accepts only its scheduler-preference block, and sync now revalidates eligible reports for case count, required vector metric wins, an evaluated vector route, no ineligible reasons, and complete current vector coverage instead of trusting a hand-edited `eligible: true` flag. Next: keep default lexical-first routing unless an operator supplies a vetted report, and run live/operator validation on accumulated libraries before considering any scheduler default. Compiler claim verification can carry caller-supplied or store-backed recall context, and sync can run the budget-gated verifier, persist compiler and apply sidecars, and use `--stage-compiled-claims` for no-write envelope staging, but recall stays subordinate to the graph: recall finds candidates; the belief graph and verifier decide. Why: the expert should answer "what changed," "why do you believe it," "what is your current take," "what is contested," "what are you watching," and "what would change your mind," which no chunk store can answer.
   Cycle 103 update (2026-07-09): recall eval reports now carry `deepr-recall-operator-validation-v1`, an additive operator-facing block that says whether an accumulated-library run is ready for explicit sync preference and records that default routing remains lexical-first until an operator supplies a vetted saved report. Cycle 104 update (2026-07-09): `deepr eval recall-libraries` now emits `deepr-recall-library-inventory-v1`, a read-only inventory of accumulated recall libraries that flags invalid files and identifies which experts have enough operator-labeled cases for route-evidence evals before any explicit sync preference report is considered. Cycle 105 update (2026-07-09): `deepr eval recall-libraries --validation-plan --local-embedding-model MODEL` now emits `deepr-recall-library-validation-plan-v1`, a read-only command plan for ready accumulated libraries that does not execute retrieval, write state, or authorize default routing. Cycle 106 update (2026-07-09): `deepr-recall-eval-report-v2` replaces the three-case point-estimate eligibility gate with standard IR metrics, a 30-case operating floor, deterministic 95 percent paired bootstrap intervals, sync-side recomputation, a live model-specific belief/vector state-digest check, and exact top-k, expert-domain, and minimum-score binding for every eligible preference artifact. Default routing remains lexical-first. Design: [semantic-recall-evidence.md](docs/design/semantic-recall-evidence.md).
4. **Protocol-native expert collaboration over MCP and A2A (deferred; separate authority gate after S4)** - design:
   [remote-expert-conversations.md](docs/design/remote-expert-conversations.md),
   [bounded-expert-deliberation.md](docs/design/bounded-expert-deliberation.md),
   and [ADR 0005](docs/decisions/0005-protocol-neutral-expert-conversation-handles.md).
   MCP already exposes expert reads, consults, loop status, handoff, belief
   explanation, scoped keys, budgets, rate limits, audit logs,
   `structuredContent` JSON-object results, and the
   `deepr-expert-collaboration-v1` council contract. The current operating model
   is one or many experts and one bounded proposal artifact. Each member
   contributes an independently selected stored-state packet, not a live
   question-specific generation. There are zero peer turns and at most one
   synthesis call. The synthesizer produces agreement and disagreement lists,
   and consult never writes expert state, beliefs, or graph state. The generated
   contract now exposes those facts, the total spend ceiling, the 10 percent API
   synthesis slice, and zero metered perspective calls. CLI `--output FILE`
   explicitly saves the full artifact. These fields are proposal metadata, not
   proof that experts independently judged, deliberated, or reached consensus.
   The copyable
   [Three Expert Council guide](docs/THREE_EXPERT_COUNCIL.md) applies operator-attested
   Temporal Knowledge Graphs, Digital Consciousness, and MCP blueprints, sets
   hard per-job, daily, and monthly `$5` caps, and routes discussion into
   source-seeking research rather than absorbing it as evidence.

   July 2026 evidence adds requirements to any live runtime: deliberately
   diverse evidence, consensus-free early stopping, blinded peer-content
   evaluation with private canonical lineage, targeted message retention, and
   selective escalation rather than mandatory full-panel execution. Measure
   identity and order bias, minority-position preservation, quality per call,
   and false support before widening a default.

   `deepr mcp validate-consult` proves the no-metered one-shot path through an
   offline fixture or in-process local or safety-eligible plan capacity without
   judging answer meaning. Supplying a URL returns
   `MCP_HTTP_CONSULT_VALIDATION_BLOCKED` before network access.
   `deepr mcp validate-consult-fleet` performs
   bounded plan-backend validation. The A2A library advertises
   `deepr_consult_experts` and maps completed consults onto Deepr task artifacts,
   but no shipped command serves that contract long-running and the data model
   still needs A2A 1.0 conformance work. The `$0` structural evaluator and
   protocol-neutral durable single-expert local conversation core are complete.
   Experimental `deepr expert investigate` now runs locally at exact `$0` with
   no fallback. It freezes each expert, gives the shared question a distinct
   hash-bound frozen-domain evidence lens, performs independent free-web
   retrieval, supports `independent`, `discuss`, and `deep` protocols, checks
   and synthesizes with preserved dissent, and stages separate factual and
   non-factual perspective envelopes. Model-generated charter queries cannot
   authorize network access. `apply-learning` hash-verifies and preflights every
   selected envelope before explicit idempotent apply across locked experts.
   Factual writes require sources plus an independent verifier. Perspectives
   require model-assessed form, internal coherence, and testability but retain
   `truth_verified=false`, `novelty_verified=false`, and
   `human_reviewed=false`. Applying perspectives does not advance factual
   freshness.

   Plan-quota, metered API, MCP/A2A remote investigation, and automatic learning
   apply remain gated. A future metered `$5` run must reserve and settle against
   one `$5` total, never one allowance per expert or phase, and must enforce
   aggregate calls, searches, tokens, context, elapsed time, retries, replay,
   cancellation, and proposal-only authority before shipping.

   Promotion evidence must compare the strongest single expert, one-shot
   consult, independent investigation, discussion, and deep revision under
   matched envelopes. Measure decision utility, factual support, retrieval
   precision and diversity, temporal ordering, contradiction behavior,
   calibrated abstention, minority-hypothesis retention, later hypothesis
   predictions, negative transfer, forgetting, source independence, and later
   held-out benefit. Graph size, candidate count, consensus, and self-reported
   confidence are not improvement metrics.

   Research cutoff 2026-07-16: the current design is informed by
   [Diverse Evidence, Better Forecasts](https://arxiv.org/abs/2607.01661),
   [Demystifying Multi-Agent Debate](https://arxiv.org/abs/2601.19921),
   [Hear Both Sides](https://arxiv.org/abs/2603.20640),
   [Contemporary AI lacks the imagination to diverge or negate in science](https://arxiv.org/abs/2606.08251),
   and
   [On the Limits of LLM-as-Judge for Scientific Novelty Assessment](https://arxiv.org/abs/2606.12071).
   These are emerging results, including preprints, so Deepr treats their
   reported gains as design hypotheses to test. They motivate evidence
   diversity, explicit null hypotheses, bounded selective communication, and
   the prohibition on automated novelty certification.
   - [x] Stage 2 MCP surface (2026-07-15): four free local-only tools
     `deepr_start_expert_conversation`, `deepr_continue_expert_conversation`,
     `deepr_get_expert_conversation`, and `deepr_close_expert_conversation`;
     frozen expert snapshots; local Ollama executor with no metered fallback and
     no expert-memory writes; request identity binding for stdio and scoped-key
     HTTP; ownership and expert-allowlist gates; published
     `deepr-expert-conversation-operation-v1` and
     `deepr-mcp-conversation-validation-v1`. The inbound conversation tools
     remain available on the local server, but both managed-loopback and
     authenticated-URL `deepr mcp validate-conversation` modes now return a
     structured block before network, server, socket, or model-executor
     construction. Unit coverage enforces that quarantine. Next: held-out
     quality comparison against repeated one-shot
     consults, then A2A 1.0 migration and durable serving, OAuth and live
     third-party registration, and independently evaluated structured panel
     deliberation. Keep LAN-agent smoke tests copyable through `docs/MCP_AGENT_TEST_GUIDE.md`. Deepr remains a role on the team, not the global orchestrator; host agents decide and enact. Why: external agents should be able to ask a durable expert council to collaborate, inspect agreement and dissent, then continue with structured state instead of opaque prose.
   **Protocol migration landed (v2.41.0, 2026-07-31):** the dual-era `2026-07-28` core shipped - per-request `_meta` version and capability negotiation, `server/discover`, modern result envelopes, `subscriptions/listen` on both transports, Streamable HTTP metadata-header and Origin validation, modern `-32602` resource errors, and honest capability advertisement (`logging` over-claim removed, elicitation self-report corrected). Legacy handshake clients are unaffected. Tasks remain unclaimed. Remaining hosted-claims work below still applies before widening remote serving.
   Treat the final MCP `2026-07-28` specification as the authoritative protocol
   surface before widening remote/hosted claims. It defines a stateless protocol
   core, makes Tasks an optional extension for `tools/call` (shipped in
   v2.51.19 for #367 and extended to local `deepr_consult_experts` for #455),
   deprecates sampling, roots, and logging, requires per-request capability
   negotiation, and binds task authorization to the originating request
   authority. Keep transport compatibility checks, HTTP smoke tests, hosted
   endpoint docs, task-auth tests, schema validation assumptions, and
   conformance expectations aligned whenever remote serving widens.
   Add the expert-chat capacity backend contract before widening chat claims:
   consult synthesis defaults to local and can use safety-eligible explicit plan
   capacity today. API consult schemas retain explicit OpenAI or Anthropic
   provider/model compatibility inputs, but CLI, MCP, and A2A requests return a
   typed block before transaction or client construction. The
   `deepr_query_expert` now accepts explicit `backend=local|plan` by running
   one read-only compiled-context turn through local Ollama or explicit
   plan-quota `ExpertChatBackend` adapters with live metered fallback disabled,
   `research_triggered=0`, `readonly_chat_artifact`, and scoped-key `$0`
   cost estimation. Live metered chat is hard-gated with no runtime or
   environment override; `backend=api`, browser, and
   CLI chat return `metered_expert_chat_accounting_unavailable` before provider
   work. The OpenAI and Anthropic request-shape adapters remain covered as
   disabled implementation substrate, not usable metered capacity.
   Primary non-streaming answer-generation turns, streaming setup/tool rounds,
   final OpenAI and Anthropic token streaming, follow-up
   suggestions, compaction support calls, quick lookup, and standard-research
   fallback calls now run through the `ExpertChatBackend` seam. The shared
   turn helper now rejects requested tools when the backend declares no tool
   support and omits `tool_choice` on no-tool turns. Deep-research job
   submission substrate still uses the OpenAI Responses API shape but remains
   production-frozen until there is a separate research-job backend contract.
   Local Ollama and plan-quota
   `ExpertChatBackend` adapters are wired into public read-only query routing
   with tools and streaming declared unsupported. Next:
   [expert-chat-capacity-backends.md](docs/design/expert-chat-capacity-backends.md):
   broaden backend parity behind no-fallback, tool-policy, provider-streaming,
   and budget-ledger gates.
5. **Level 5 consult trace and semantic quality flywheel** - stored-belief
   perspectives, ledgered synthesis, `$0` consult evals, explicit local/plan
   synthesis, MCP-owned-capacity consult arguments, replayable
   `deepr-consult-trace-v1` records, sanitized trace-candidate review, semantic
   review packets, and scored review artifacts are in place. Human review,
   local Ollama judging, trend reports, and judge-calibration report processing
   work without metered fallback. Plan-quota CLI, arbitrary CLI, and premium
   API judge requests are execution-gated before process or provider
   construction until Deepr can independently prove billing source, overage
   posture, and total cost under the shared durable transaction. Untrusted
   model judges cannot steer
   prompt-regression selection when the optional calibration gate is enabled.
   Next broaden human-anchored review-pair coverage before trusting any semantic
   label as a measured product metric. Once that held-out review set is
   sufficient, the next read-only evidence slice is the Phase 4c structured
   consultation comparison inside the existing `deepr eval consult` surface;
   measuring it does not authorize live deliberation or a named crew. Keep the
   trace contract disciplined: deterministic code owns schema,
   source refs, budgets, and review routing; calibrated model or human judgment
   owns meaning. Why: consult is Deepr's primary team-of-experts surface, and
   self-improvement only works when failures become durable test cases instead
   of one-off anecdotes. See
   [level-5-6-expert-maturity.md](docs/design/level-5-6-expert-maturity.md).
6. **Expert self-model and metacognitive monitor** - first-class read-only `deepr-expert-self-model-v1` records are in place for capabilities, limits, current goals, calibration, learning strategy, continuity summary, blocked capabilities, unresolved risks, and a bounded current-focus packet. Consult perspective context now carries the self-model focus packet when an expert profile is available, and sync learning loop records plus sync capacity gates now carry the same compact packet as read-only run context. `deepr expert monitor` now emits a read-only `deepr-metacognitive-monitor-v1` artifact that turns self-model risks, failed loop runs, capacity blocks, and consult trace candidates into review-required proposals without applying them. `deepr expert promote-monitor` previews by default and applies only with `--apply`, promoting one reviewed gap/eval proposal into a metacognition gap and/or local eval-case artifact. `deepr expert propose-self-model` now previews or writes a verifier-gated `deepr-expert-self-model-update-v1` review record for self-model-related monitor proposals, and `deepr expert accept-self-model` writes a separate `deepr-expert-self-model-update-acceptance-v1` artifact only when outcome evidence and policy gates are explicit. Accepted records are attached to sync loop-run context as read-only guidance; they do not mutate the derived self-model or grant authority. Next connect accepted records to concrete learning-policy effects only when measured before/after outcomes exist. Why: Level 5/6 in Deepr means the expert can inspect and improve its learning process while deterministic workflow code still owns spend, writes, schemas, rollout, and review gates.
   The consciousness-adjacent part should stay named as digital continuity: `deepr expert memory-card` now provides the first grounded identity envelope for a durable expert, joining self-model focus, belief events, current goals, calibration, gaps, contradictions, and update policy in `EXPERT.md`. Next attach accepted self-model records and loop-history deltas to the same working-state packet for learning transactions.
7. **Replayable evidence before wider escalation** - make source-pack evidence content-addressed and re-verifiable: raw snapshot reference, URL, timestamp, content hash, extractor model id/version, prompt version, and memoized claim+source+window verification results. Memoized verification now ships: compiled-sync claim verification replays a prior decision only when the full rendered judgment packet (statement, policy, evidence excerpts, recall context), prompt version, provider, and model are byte-identical, recorded in the per-expert `deepr-verification-memo-v1` append-only cache; full replays skip the model call at `$0`, partial hits dispatch only fresh candidates (accepting that cross-candidate edges between fresh and replayed claims are not judged in that pass), punted `unverified` decisions are never memoized, and the persisted sidecar records replayed vs fresh candidates with the recall context each replayed decision was originally judged against. Content-addressed raw snapshots now ship too: context-bearing sync persists each fetched source's full text once under `sync_artifacts/snapshots/<content_hash>.txt` with a `snapshot_ref` on the pack entry, so evidence re-verification is a re-hash of the snapshot file. `deepr expert validate-export` now provides the local validator for three exported derived views (handoff payloads, OKF bundles, SKILL.md exports), checking required provenance, schema version, trust metadata, and artifact-class markers at `$0` with a non-zero exit for pipeline gating. The evidence core of this item is in place: source packs carry content hashes and raw snapshots, extraction and verification carry prompt/schema versions, verification decisions memoize on byte-identical inputs, and the three main export classes validate before shipping. Remaining: validator coverage for report exports, corpus exports, and host-specific views; surface `snapshot_ref` in source-pack manifests; and wire validate-export into the OKF/skill export commands as an automatic post-write check. Treat exported skills, handoff packs, reports, and host-specific views as generated artifacts over canonical expert state, with local validators for required provenance, version, trust metadata, and artifact class. Why: bounded maker-checker escalation needs stable evidence roots or it can re-check stale synthesis, drift derived views, and create cost storms.
8. **Maker-checker bounded escalation** - the bounded second-checker escalation now ships (`deepr.experts.grounding_escalation`): a *weak* first grounding verdict (a positive refutation, a could-not-verify from a checker that actually ran, or a caller-flagged high-risk claim) escalates to a genuinely independent second checker - a third vendor different from both the maker and the first checker - while a clean SUPPORTED verdict is never escalated, so healthy claims pay for one check, not two. Two independent refutations leave the claim unverified and flag it with a two-vendor reason (`hold` here means not promoted to assurance-stamped trusted knowledge, not quarantined from storage - grounding stays advisory); a disagreement or unresolved second check is surfaced as a `contested` flag and left unverified; two independent supports stamp the assurance (`clear`). Deterministic code owns which claims escalate, which third vendor is independent, how the two verdicts combine, and whether a metered second checker is even constructed (the escalator calls an injected `second_checker_factory` only after a claim is judged weak and an independent vendor exists, so no metered second checker is built for a healthy claim); model judgment still owns entailment. The `ReportAbsorber` grounding seam consumes it behind an optional injected escalator, and the operator seam now ships as `--second-checker-plan` on `deepr expert absorb` and `deepr expert sync` (used with `--check-grounding --checker-plan`; the second checker is a distinct plan-quota vendor built lazily). Next: thread a high-risk signal from claim state into escalation. Why: `grounding_assurance` is visible in handoffs; using it to hold weak claims prevents them from becoming trusted knowledge.
9. **Hallucination-pattern eval and advisory risk signals** - `deepr eval hallucination-risks` now emits a `$0`, no-write `deepr-hallucination-risk-report-v1` over consult traces, reviewed consult-quality artifacts, optional expert handoff artifacts, and optional source-pack manifest artifacts. It routes observed unsupported-claim, citation/provenance, temporal, false-premise compliance, overconfidence, context-gap, grounding-assurance, handoff-contestation, dissent-flattening, template/example-order sensitivity, long-context middle-loss, thin-answer, unlabeled-hypothesis, and high-stakes review signals into regression selection or review queues. Consult-quality semantic review cases now include false-premise, template-order, and long-context middle-loss risk checks for human or calibrated-model judges; consult trace plus consult-quality review signals now select read-only prompt-regression candidates for prompt variants; and consult traces now preserve selected-order context-position metadata that the hallucination report summarizes without claiming middle-loss detection from position alone. Next broaden calibrated eval coverage and judge calibration before trusting any semantic label as a measured product metric. Keep this strictly agentic-balance aligned: deterministic code owns schema, source refs, date math, path/cost bounds, risk-label shape, context-position metadata, and review routing; calibrated model or human judgment owns semantic classification. These signals should inform prompt variants, retrieval strategy, review queues, and consult-quality regression selection, not block answers or write beliefs by themselves. Why: the right mitigation is measured visibility plus review pressure, not brittle rules that pretend to know truth.
10. **Trusted plan-quota fleet availability** - Codex session-log `rate_limits`, Claude Code OAuth usage, and Grok billing metadata write through the `QuotaSnapshot` contract without making blocked adapters executable. All production plan adapters are now execution-blocked; Claude managed-policy confinement remains unproven even with paid overage disabled. Fleet probes and validations report transport, metadata, or safety refusal with `$0` ledger evidence; they do not turn Codex, Grok, or other visible adapters into runnable capacity. Scheduled `deepr expert sync-all`, `route-gaps --execute`, and `reflect --scheduled` consume plan capacity only from trusted headroom observations for a safety-eligible adapter, and otherwise record a waiting run without touching metered research. Next extend trustworthy metadata visibility and reset-aware dispatch only after each adapter proves native-tool confinement, stored provider provenance, and no-overage posture. Why: automatic plan routing must be unlocked by observed remaining capacity and complete safety evidence, not by CLI presence or wishful free-capacity assumptions.
11. **Provider prompt-cache cost model** - actual usage accounting now settles cached OpenAI/Azure/xAI input, Anthropic cache-write and cache-read buckets, Gemini large-context input/output tiers, and provider-reported completion costs after reservation. Next add explicit provider cache controls only after estimator coverage includes TTL, cache keys, and pre-warm behavior. Do not add automatic pre-warming, keep-warm loops, or 1-hour cache TTLs unless the user opts in under an explicit budget ceiling. Why: Deepr repeats stable expert/system/source context, so caching can reduce spend, but cache writes, longer TTLs, and pre-warm calls can increase spend if enabled blindly.
12. **Local-vs-frontier A/B for compiled experts** - build or refresh the same expert from the same source pack through local and frontier capacity, then compare grounding, calibration, concept coverage, perspective quality, temporal-edge quality, contradiction detection, gap quality, exploration agenda quality, wiki usefulness, and cost. Why: automatic routing should promote `$0` local models only when they meet a measured expert-quality floor, not because they are cheap.
13. **Fleet cost, concurrency, and release hygiene** - local, explicit non-metered plan, scheduled-wait, and dry-run gap-routing paths remain available. Metered `route-gaps --execute`, legacy `expert fill-gaps`, and the web fill-gaps endpoint are execution-gated until they share the durable parent reservation and exact settlement transaction. Local and plan fresh-context sync persists HTTP validators and reuses `304 Not Modified` cached hashes for the existing no-change proof. Reflection follow-up execution holds the per-expert `reflect` overlap guard before constructing gap-fill execution, so a colliding run records `overlap_locked` and exits without starting duplicate follow-up research. Next wrap remaining scheduled mutating library surfaces in the per-(expert, verb) overlap guard, keep `main` as the single source of truth, publish the matching GitHub release after CI passes, and close stale branches only after their intended updates are present on `main`. Why: refresh loops must stay cheap and idempotent, and users and downstream agents need package version, README badge, changelog, tag, and default branch to agree before they trust any handoff contract.
17. **ExpertEventV2 shadow authority and replay** - define bitemporal event, identity, causal-parent, deletion, and migration invariants in an ADR; add replica identity, canonical hashing, shadow dual-write, and exact deterministic replay before changing authority. Current snapshots remain authoritative until replay equality is proven. Why: device sync, selective forgetting, and trustworthy self-improvement all fail if state cannot be reconstructed from one versioned history. Design: [expert-event-memory-v2.md](docs/design/expert-event-memory-v2.md).
18. **Device-partitioned expert continuity** - after deterministic event replay, add read-only sync health, immutable per-device journals, idempotent union, quarantine, tombstones, and explicit conflict artifacts before claiming concurrent edits. Separate machine-bound operational state from the concurrent expert event exchange. Never let storage convergence decide semantic belief, stance, hypothesis, or policy conflicts. Why: generic cloud sync preserves conflicting files but cannot merge an evolving expert's meaning. Design: [multi-device-expert-continuity.md](docs/design/multi-device-expert-continuity.md).
19. **Historically grounded perspective lenses** - define `deepr-historical-perspective-v1` with persistent AI disclosure, institutional-source provenance, historical cutoff, contested interpretations, temporal bridge labels, non-impersonation, and a Why this perspective inspector. Pilot Leonardo and Beethoven only after the held-out acceptance harness exists. No identity claims, invented memories, fabricated quotations, voice cloning, or canonical writes from fictional dramatization. Why: great-mind perspectives can make expert consultation memorable and useful only when historical record, interpretation, and modern synthesis remain visibly distinct. Design: [historically-grounded-perspectives.md](docs/design/historically-grounded-perspectives.md).
20. **Epistemic simulation experts** - define `deepr-epistemic-simulation-v1` and a `$0`, read-only five-arm acceptance fixture before adding a persona catalog or live deliberation. Separate factual, perspective, simulation, episodic, and governance authority; scope every counterfactual node and edge to an immutable branch; preserve alternative hypotheses and prior-to-posterior belief deltas; compile task-shaped graph paths with assumptions, dissent, temporal change, and Why this lens provenance; blind identity during adjudication; and prohibit simulation-to-fact writes. Start with one Leonardo-informed historical lens and one five-years-forward scenario lens only after anonymous-method, counterfactual-transfer, private-evidence, revision, negative-transfer, and held-out outcome gates pass. Why: exceptional insight can come from coherent unverified hypotheses and deliberately different priors, but only lane isolation, branch integrity, and outcome-grounded evaluation keep imagination from becoming synthetic evidence. Design: [epistemic-simulation-experts.md](docs/design/epistemic-simulation-experts.md). Evaluation: [epistemic-simulation-evaluation.md](docs/design/epistemic-simulation-evaluation.md). Proposed authority: [ADR 0006](docs/decisions/0006-epistemic-simulation-memory-authority.md).
21. **Harness-grade run control plane** - the first closed `deepr-mcp-host-profile-v1` contract and deterministic OpenClaw reference now ship. They derive the ten-tool surface from the runtime registry and read-only allowlist, request standard full-catalog discovery, pin exact upstream source evidence, set all primary and legacy spend ceilings to zero, and remain reference-only. The portable Agent Plugin also exposes those ten safe tools through ordinary discovery, but stable OpenClaw `v2026.8.2` still needs the isolated gateway fixture before a support claim. Zero-call investigation capability snapshots, control-evidence records, status projections, event pages, and artifact metadata pages now exist as local builders. Next expose those builders as MCP `run_id` and cursor reads, then add profiles for NemoClaw, DeepSeek Harness, Grok Build, and Codex. Host profiles remain derived reference artifacts, not installers or live-support claims. Why: current harnesses show that reproducibility and authority must be explicit before adding more surfaces. Designs: [agent-harness-lessons-2026.md](docs/design/agent-harness-lessons-2026.md) and [external-harness-investigation-bridge.md](docs/design/external-harness-investigation-bridge.md).
22. **Steering, fork lineage, and verified skill candidates** - keep an active investigation plan immutable. Pause and cancel request typed lifecycle transitions; semantic redirection creates a separately admitted follow-up or checkpoint fork with explicit parent lineage and a bound remaining or fresh capacity envelope. Promote learned skills only through isolated replay, held-out improvement, negative-transfer checks, and reviewed activation. Why: responsive long-running agents and learning skills are valuable, but neither may bypass the evidence and authority boundaries. Designs: [agent-harness-lessons-2026.md](docs/design/agent-harness-lessons-2026.md) and [external-harness-investigation-bridge.md](docs/design/external-harness-investigation-bridge.md).

The Phase 4c `$0` read-only structured-consultation evidence gate is a child of
item 5 and may run as soon as its human-anchored consult review set is
sufficient. It does not wait for live multi-round deliberation, a named crew,
or Phase 5. After the remaining prerequisites are stable, complete the relevant
Phase 5 hosted/ops and capability-boundary work. Admit named-crew packaging only
if reviewed traces show a repeated roster and task class with measured operator
value. Leave Phase 4b autonomous campaigns last. Market momentum alone does not
reorder this sequence; wider consultation and campaign autonomy must earn their
place through held-out quality, context, cost, latency, and failure evidence.

### Stable (Production-Ready)

These features are well-tested and used regularly:

- **Bounded research preview**: `research --preview` computes one finite provider request envelope without provider work. Production metered research, legacy `check`, and metered `learn` entry points are blocked pending authenticated provider account authority and current credential identity.
- **Guided setup**: `deepr init` (detect sources without claiming workflow eligibility, write `.env`, set budget + a portable data dir), `deepr doctor --skip-connectivity` (offline diagnostics incl. storage roots, severity-aware so optional/keyless state is not flagged as an error), base `deepr capacity` for source-specific next inspections, and optional plain `deepr doctor` for supported OpenAI, Gemini, and xAI connectivity checks; Anthropic and Azure remain configuration-only there
- **Cost controls**: Cumulative wallet credits, independent job and calendar limits, durable reservations, canonical cost ledger, cost tracking, `budget status`, and `costs show/timeline/breakdown/doctor`. Local wallet funding is not provider credit or provider hard-stop proof.
- **Expert state and local creation**: `expert make --local`, structured expert reads, flagship roster management, and derived export/import views. Standalone metered creation and chat are gated; explicit local and safety-eligible non-metered plan expert workflows remain available where documented.
- **Sequential portability**: `deepr init --data-dir` coordinates expert, report, and runtime roots for sequential cross-machine use; `DEEPR_DATA_DIR` alone does not override the separate report root. Generic synced folders require stopped Deepr services, one writer at a time, and a completed sync before switching devices. Concurrent device mutation remains planned ([ADR 0004](docs/decisions/0004-one-experts-root-and-portable-data-dir.md), [design](docs/design/multi-device-expert-continuity.md))
- **CLI output modes**: `--verbose`, `--json`, `--quiet`, `--explain`
- **Context discovery**: `deepr search`, `--context <id>` for reusing prior research
- **Provider registry and bounded previews**: model metadata spans OpenAI, Gemini, xAI, Anthropic, Azure OpenAI, and Azure AI Foundry. Registry presence is not an execution claim. Finite request envelopes support write-free preview. No production provider account-control verifier ships, so all provider dispatch remains blocked, including managed Gemini Deep Research, xAI multi-agent research, and Azure Foundry Agent/Thread/Run execution.
- **Local storage**: SQLite persistence, markdown reports, expert profiles

### Experimental (Works but Evolving)

These features work but APIs or behavior may change:

- **Web dashboard**: Local research management UI - 12 polished pages with Socket.IO push and polling fallback, write-free OpenAI request preview and production-frozen submission, session-scoped draft recovery that excludes uploads, estimate-bound benchmark approval, scoped partial-failure recovery, explicit queue and ledger semantics, skeleton loading, shadcn/ui components, compact mobile state, and accessible result navigation
- **Expert skills**: Inventory, metadata, installation, and scaffolding for 7 built-in skills, including native Recon, Distillr, and Primr. Python and MCP skill execution remains quarantined until runtime network and credential confinement can be proven.
- **Native Recon instrument** (v2.11.0): auto-discovery and the structured `deepr-recon-evidence-handoff-v1` contract are available when `recon-tool` is installed. Metered agentic-chat invocation is gated; evidence ingestion remains subject to the explicit local or owned-capacity workflow and belief-write verification gates.
- **Native Distillr instrument** (v2.12): discovery and free `find_insights` corpus search remain available when `distill-mcp` is installed. Paid ingestion through metered expert chat is gated.
- **Native Primr instrument** (v2.12): discovery and free `quick_lookup` context remain available when `primr-mcp` is installed. Paid deep-dives through metered expert chat are gated.
- **MCP server**: Functional with 56 tools. Dual-era protocol support landed in v2.41.0: modern `2026-07-28` stateless requests (per-request `_meta` negotiation, mandatory `server/discover`, `resultType`/cache envelopes, `subscriptions/listen`, spec header validation and Origin enforcement on Streamable HTTP) alongside the legacy `initialize` handshake for `2025-06-18`/`2025-03-26`/`2024-11-05` clients. The optional MCP Tasks extension shipped in v2.51.19 (#367) with durable SQLite storage and authorization binding, and runs local `$0` `deepr_consult_experts` tasks (#455) alongside `notifications/progress` and `idempotency_key` deduplication; deprecated sampling/roots/logging features remain unadvertised, and production metered `deepr_research` / `deepr_agentic_research` remain blocked.
- **Agentic expert chat**: metered dispatch is gated pending the P1
  per-call lifecycle, output-ceiling, parent-budget, and session-serialization
  contract. Local and explicit plan MCP query remains available as a read-only
  compiled-context turn; councils use their separate bounded consult contract.
- **Local-model execution + capacity** (v2.16 substrate, continuing): base `deepr capacity` inventories detected local runtimes, installed plan CLIs, and configured API credentials without claiming workflow eligibility; `capacity fleet` and `capacity next` expose executable, visible/read-only, blocked, busy, unknown, or waiting posture. `expert make --local`, local sync/absorb, fresh/deep free retrieval context, local and local-context evals, scored admission, and source-pack provenance work without metered fallback. Safety-eligible non-metered plan sync, sync-all, gap-fill, absorb, learn, consult, and probe paths work behind auth-mode and no-surprise-bills checks. No production plan adapter is currently execution-eligible; Claude managed-policy confinement remains unproven. Selected scheduled sync-all and gap-fill paths can consume admitted trusted-quota plan capacity. Explicit API expert lifecycle overrides and metered-at-margin plan CLIs are gated; `capacity next` never presents them as an executable fallback. Remaining work includes broader scheduler dispatch, trusted live quota evidence for more adapters, and global auto-mode runtime integration. Design: [capacity-waterfall.md](docs/design/capacity-waterfall.md); [workflow-readiness-language.md](docs/design/workflow-readiness-language.md); [local-fresh-context.md](docs/design/local-fresh-context.md).
- **Evidence layer** (v2.15): `deepr eval continuity` and `deepr eval calibrate --from` remain `$0` read/eval surfaces. The paid `eval calibrate --corpus` extraction path is gated. First curve: [docs/CALIBRATION.md](docs/CALIBRATION.md).
- **Provider failure handling**: durable reservation and settlement substrate is
  retained for future bounded provider attempts, but production metered dispatch
  and automatic cross-provider metered fallback are blocked.
- **Cloud deployment templates**: AWS/Azure/GCP templates provided but not battle-tested at scale
- **Grok provider**: single bounded responses are represented in the registry where pricing is complete; xAI multi-agent deep research is gated.
- **Anthropic provider**: Extended Thinking and orchestration request shapes remain disabled implementation substrate; production metered dispatch is blocked.
- **Azure AI Foundry provider**: model metadata remains visible, but Agent/Thread/Run execution with Bing grounding is gated until its multi-call and tool costs share one durable envelope.

### Additional Works-Now Surface

- One bounded API research preview when the selected provider, model, tools, token ceilings, storage behavior, and price are all known. Production metered dispatch is blocked for every provider until authenticated account-control and current credential-identity adapters ship.
- Explicit `$0` local and safety-eligible non-metered plan-quota expert setup, sync, absorb, compiled claims, fresh/deep context, evals, and capacity probes on documented command paths. All production plan adapters are currently execution-blocked, including Claude for managed-policy confinement.
- Read-only and derived expert surfaces: stored beliefs, gaps, contradictions, loop status, memory cards, handoffs, health audits, validation, exports, and local/plan consultation. Metered learning, chat, unsafe lifecycle mutation, and paid portraits remain gated; local portrait generation works.
- Expert skill inventory and scaffolding: 7 built-in skills with Python and MCP metadata and three-tier storage. Skill execution remains quarantined.
- Conversations API for browsing stored sessions. Resuming with a new metered turn remains gated.
- MCP server with 56 tools, persistence, security, multi-runtime configs
- Web dashboard (12 pages: overview, research studio, research live, results library, result detail, expert hub, expert profile, cost intelligence, models & benchmarks, trace explorer, help, settings). Protected launches gate the application shell on a read-only authenticated probe, keep the shared HTTP and Socket.IO token within the browser session, and distinguish rejected credentials, missing server authentication, and an unreachable server.
- CLI trace flags (`--explain`, `--timeline`, `--full-trace`)
- Output modes (`--verbose`, `--json`, `--quiet`)
- Durable accounting substrate for a future bounded provider attempt, with
  conservative ambiguous-outcome settlement. Production metered dispatch and
  automatic metered fallback are blocked.
- `$0` route explanations and exact per-job previews. Automatic cross-provider metered fallback is gated until every attempt owns a reservation.
- Batch and campaign previews remain available; metered execution is gated until a durable parent reservation can cover all child requests.
- Cost dashboard (`costs timeline`, `costs breakdown --period`, `costs expert`, `costs doctor`)
- Multi-layer wallet, job, and calendar inspection with fail-closed recovery; positive limits do not authorize production metered dispatch or prove provider controls
- Docker deployment option
- Cloud deployment templates (AWS, Azure, GCP)
- `uv`-managed toolchain (`uv.lock` + `.python-version` for reproducible dev/CI/container environments; setuptools build backend preserved for `pip install` compatibility)
- Pre-commit hooks (ruff lint+format, trailing whitespace, debug statement detection); CI runs whole-tree mypy as an advisory baseline, strict package islands as a blocking gate, and pip-audit as a blocking dependency audit
- Coverage configuration with 80% minimum threshold (`fail_under = 80`; branch coverage enabled - stricter than the prior 80% line gate, ratcheting toward 95)
- Context discovery with semantic search (`deepr search`, `--context` flag)
- Distributed tracing with MetadataEmitter, spans, cost attribution

---

## Completed Work

Completed implementation details now live in [docs/CHANGELOG.md](docs/CHANGELOG.md) by release and in the current Unreleased section.

Use this roadmap for active and upcoming work only; move new completed checklist items into the changelog at release time.

---

## Cloud Deployment References

The AWS, Azure, GCP, and hosted MCP templates are mechanically inert,
reference-only, and unsupported. See [deploy/README.md](deploy/README.md).
Their managed compute, networking, storage, queues, logs, and gateways can incur
charges outside Deepr's ledger. Provider budget alerts are not hard caps, so
the templates cannot honor the repository-wide `$5` ceiling.

| Cloud | IaC | API | Queue | Worker | Database | Storage |
|-------|-----|-----|-------|--------|----------|---------|
| AWS | SAM/CloudFormation | Lambda | SQS | Fargate | DynamoDB | S3 |
| Azure | Bicep | Functions | Queue Storage | Container Apps | Cosmos DB | Blob Storage |
| GCP | Terraform | Cloud Functions | Pub/Sub | Cloud Run | Firestore | Cloud Storage |

The reference designs model:
- API key authentication (Bearer token and X-Api-Key header)
- CORS preflight handling for browser clients
- Input validation and request sanitization
- Security headers (HSTS, X-Frame-Options, X-Content-Type-Options)
- Auto-scaling workers based on queue depth
- Secrets management (no API keys in code)
- 90-day document TTL for automatic cleanup
- Dead letter queues for failed jobs

A shared library (`deploy/shared/deepr_api_common/`) provides reusable
validation, security, and response utilities across the cloud handlers. The
legacy deploy scripts and Azure setup helper fail closed before authentication,
file writes, or provisioning. Hosted research submission independently blocks
before payload parsing, durable writes, queueing, or provider construction.

---

## Execution Plan (Single Source of Truth)

This is the canonical plan for remaining work. Keep each item in one place only; when completed, move it to [docs/CHANGELOG.md](docs/CHANGELOG.md).

### Planning Principles

- **No brittle junk (the governing filter - see the STOP banner above).** Reject
  on sight: (a) rules that encode *meaning* (lexical/keyword/regex/banned-word
  verdicts on contradiction, grounding, dedup, similarity, categorization,
  writing quality) - route to a calibrated model instead; and (b) low-value
  internal churn no user feels (config migrations, coverage/complexity/mutation/
  file-size ratchet-chasing, type-strictness sweeps). Every item earns its place
  by user-felt value or by guarding form/side-effects. "Tidiness" and "rigor for
  its own sake" are not justifications. When a refactor keeps breaking adjacent
  things, stop - the juice is not worth the squeeze.
- Prioritize research infrastructure over chat novelty.
- Treat accumulated expertise as an obligation to prepare, attribute, explain,
  and revise. Confidence follows reviewed evidence and judgment. Preserved
  knowledge, confident prose, and expert personality cannot establish value;
  correction, reasoned dissent, and a fair fresh baseline must be tested.
- Preserve budgeted autonomy, auditability, and provider portability.
- Ship capabilities that improve measurable quality, cost-efficiency, and reliability.
- Keep orchestration bounded: no unbounded swarms, no opaque autonomy.
- Design for composability: experts are roles that receive input, produce handoff-ready output, and participate in multi-agent teams without owning the workflow.
- Experts are tailored second brains, not one generic vault. The unit of knowledge is the expert: a domain-scoped knowledge base (beliefs, confidence, gaps, citations) that stays current on its topic and deploys as part of an agent team. Deepr gives you second brains with an s, not a single undifferentiated brain, and the value compounds when those brains are consulted as a team.
- Make experts genuinely agentic: they plan, reflect, self-correct, and learn - not just wrap LLM calls.
- Close the loop before widening it (loop engineering): an advisory surface (health-check proposes, route-gaps recommends, reflection emits follow-up queries) is half a loop - the value compounds when it graduates to scheduled, budget-bounded *execution* that persists across process restarts. Prioritize loop closers (expert sync, auto re-research, autonomous gap-fill, durable learner jobs) over adding more advisory surfaces; the trade of tokens for human time is what Phase 6's prepaid/local capacity makes affordable. A Deepr loop is not just `while not done`: it has durable state, a budget/capacity contract, an independent verifier, a resumable run record, a clear stop condition, and acceptance metrics.
- Admit loops only when the harness can prove progress: the task repeats, verification is automated, budget/capacity is explicit, and the agent has the tools/logs/state needed to inspect failures. If any of those are missing, keep the surface advisory, one-shot, or human-gated. The minimum viable Deepr loop is an automation trigger, a reusable expert context package, a durable state file/record, and a verifier gate. Goal loops come before meta/team loops; Deepr widens autonomy only after the closed loop has acceptable acceptance rate, cost per accepted knowledge change, and failure telemetry.
- Treat portable knowledge formats as interchange, not authority. OKF fits Deepr as an export/import contract (Markdown concepts, YAML frontmatter, `index.md`, `log.md`, bundle links) because agents can read it anywhere. It must remain a derived view or an ingestion source: canonical truth stays in the structured belief/event/edge store, and OKF import goes through the same verify/absorb pipeline as any other corpus. Do not let an agent-maintained wiki bypass source trust, contradiction checks, or the generated-artifact regeneration invariant.
- Self-improvement is a verification problem (recursive self-improvement, bounded): Deepr runs improvement loops (knowledge: research -> verified absorb -> beliefs -> reflection -> re-research; routing: evals -> rankings -> picks -> outcomes; self-knowledge: health-check/what-changed/contested), and is the substrate for *other* agents' improvement loops (trusted memory + perspective deltas + contradiction surfacing + inference chains + bounded spend). The governing insight, proven live 2026-06-11 twice: an unverified improvement loop is a degradation loop - saturated eval scores "improved" routing into a nano model; a bypassable budget gate was no gate. The sign of the feedback is set by measurement integrity and gate integrity, so verification machinery is never overhead on the loops - it IS the loops. Unbounded self-modification stays a non-goal; machinery-level self-improvement (trace-based skill/prompt evolution) ships only behind tests, size limits, and human review.
- Use each protocol for its defined layer: OKF 0.2 for selected knowledge
  interchange, Agent Plugins 1.0.0 and Agent Skills for installation and
  discovery, MCP 2026-07-28 for bounded runtime tools and resources, and A2A
  only for separately operated agents after live conformance. None replaces
  Deepr's canonical state, evidence, budget, or approval contracts.
- Autonomy earns trust incrementally: start supervised, prove reliability, then expand bounds.
- Engineering standards are a feature *only where they protect the user*: money-path integrity (no surprise bills, append-only ledger), security/prompt-injection defense, and not shipping broken installs are part of the product. But ratchet-chasing for its own sake - coverage %, mutation score, file-size/complexity caps, whole-tree type-strictness - is the churn trap (Planning Principle 1b); it must never divert from the experts + evidence-layer core, and is explicitly deprioritized below it.

### Phase E: Engineering Standards and Code-Quality Elevation (foundational, continuous)

Goal: hold every line of Deepr to a verifiable, reproducible, secure standard so the kernel is safe to embed and the platform scales across releases without regression. This track runs alongside feature work.

> **Split this track by Planning Principle 1b.** KEEP (protects users, ship it):
> the money-path invariants (no surprise bills, append-only ledger), security /
> prompt-injection defense, dependency audit, not-shipping-broken-installs.
> DEPRIORITIZE (churn, do only when cheap and isolated, never as a goal in
> itself): whole-tree `mypy --strict` sweeps, mutation-score chasing, coverage-%
> ratchets, the full SBOM/supply-chain apparatus. Standards serve the product;
> they are not the product.

The gate targets below are firm commitments, not a soft "raise it when convenient" ratchet. The one sequencing rule is honest: a blocking gate is only switched on once the code already satisfies it (you do not turn a 23k-line codebase red to make a point). So each gate lands in two moves - wire it in non-blocking to record a baseline, then flip it to blocking once the code is clean - and the flip is committed work, not aspiration.

**Adopted standard (the committed end state):**

- **Python**: ordinary CPython **3.11 through 3.15**, with final **3.15.0**
  as the development and managed-install default. All five minors have blocking
  core and full-suite CI; Windows/macOS check the floor and default. The package
  remains broadly installable for embedded and MCP consumers. Promotion evidence
  is recorded in [maintained runtime validation](docs/validation/maintained-runtimes-2026-10-18.md).
- **Toolchain**: `uv` is the canonical package and Python-version manager - reproducible `uv.lock`, pinned `.python-version`, `uv pip install` in CI. setuptools stays the build backend so `pip install deepr-research` keeps working for downstream consumers.
- **Lint / format**: Ruff remains the single linter + formatter. Ruleset targets the Python 3.11 compatibility floor (PEP 604 unions, `datetime.UTC`); next, complexity caps (C901) and promotion of the security (S) rules from advisory to blocking for new code.
- **Types**: mypy is a blocking `--strict` gate; target is 100% of `deepr/` strict-clean. Wired non-blocking first to record the baseline, then strict-blocking on `core/` + `providers/` + `mcp/` + `security/` + `queue/` + `storage/` + `tools/` + `routing/` + `worker/` + `webhooks/` + `a2a/` + importable `deepr.skills` and every new module, ratcheting package-by-package until the whole tree is clean. (Astral's `ty` is a candidate to replace mypy once it stabilizes.)
- **Coverage**: branch coverage enabled; the `fail_under` gate ratchets 80 -> 85 -> 90 -> 95 as branch-covering tests land (80 is the current branch floor; branch is stricter than the old 80% line metric). The justified omit list (LLM-driven and live-provider paths) is preserved, not erased to inflate the number.
- **Security**: `pip-audit` blocks pushes and PRs; SBOM generation uses `uv export`. Dependency-update automation and a scheduled audit are planned in the next bounded sequence above: the 2026-10-22 review found no tracked updater configuration and automatic security-update PRs disabled. The target is monthly grouped routine updates (`uv`, github-actions and npm) with prompt reviewed security fixes. OpenSSF secure-coding practices (boundary validation with Pydantic v2, no secret logging, exception safety) remain review criteria.
- **Architecture discipline** (Power-of-10, adapted to Python): bounded loops, narrowest-scope declarations, small functions, no runtime `eval`/`exec` - enforced where Ruff can (complexity, S-rules) and applied as review guidance where it cannot.
- **Validation & invariants** ("parse, don't validate"): external data is parsed once at the boundary into rich domain types (strict Pydantic v2 with `strict=True, extra='forbid'`, frozen dataclasses, `NewType`s) so illegal states are unrepresentable and core logic never receives raw, possibly-invalid primitives. Safety-critical kernel invariants (budget never overspends, cost ledger stays append-only, every claim carries a citation) are enforced with targeted runtime assertions plus the existing Pydantic models. A further **regeneration invariant** keeps generated artifacts honest: every per-expert SKILL.md export, report, briefing, and expert digest is a derived view, never the source of truth - it must be fully regenerable from the structured belief store and is never hand-edited as authoritative, so a stale or hand-edited artifact can never silently become canonical knowledge (the structured-store-is-canonical, views-are-disposable discipline that lets synthesis happen at compile/query time instead of destructively at ingest). (We evaluated the `deal` Design-by-Contract library and chose plain asserts + Pydantic instead - same guarantees on the paths that matter, no extra dependency or runtime-stripping complexity.)
- **Testing rigor**: beyond branch coverage, prove the suite actually catches regressions. Periodic **mutation testing** (mutmut or equivalent) on kernel modules; **property-based and stateful Hypothesis** for complex lifecycles (budget ledger, expert knowledge/belief state, queue); and **fault-injection / chaos tests** at provider and network boundaries (timeouts, malformed payloads, provider outages) to prove the auto-fallback, circuit breakers, exception hygiene, and structured logging behave under turbulence. `xfail` stays disallowed in CI.
- **Supply chain**: hash-pinned, reproducible installs (`uv sync --frozen` / `uv.lock` hashes) in CI; `uv lock --upgrade` on a schedule behind review gates. *If/when Deepr publishes to PyPI*, publish via OIDC trusted publishing (no static credentials in CI) with GitHub build-provenance attestation. (Full SLSA L3 + in-toto/Sigstore is a deliberate non-goal - see below.)
- **Concurrency discipline** (review guidance): prefer explicit message passing (queues, immutable payloads) over shared mutable state; any shared mutable state crosses threads only behind explicit, reviewable synchronization. Applied as review guidance, not a free-threading mandate (see non-goals).
- **Observability**: align the existing tracing layer (MetadataEmitter, spans, trace IDs) with OpenTelemetry semantic conventions and keep secrets out of logs; evaluate (not mandate) `structlog` for the stdlib-logging surface rather than ripping out working infrastructure.

**Explicit non-goals for this track** (recorded so they are not re-litigated):

- **Pure-Python-first / banning C extensions.** Incompatible with Deepr's foundation: pydantic-core (Rust), aiohttp, numpy, and every provider SDK ship compiled wheels. The dependency base is the value; we will not trade it for a purity constraint.
- **Free-threaded 3.14t as a target.** Deepr is I/O-bound (provider/network calls), so free-threading buys little, and its compiled dependencies do not support the `cp314t` ABI. Revisit only if a genuinely CPU-bound, parallelizable hot path appears and the ecosystem has caught up.
- **Full SLSA Level 3 + in-toto/Sigstore attestation.** Disproportionate for a spare-time, solo-maintained project with no SLA. We adopt the achievable subset (OIDC publishing + GitHub build provenance) instead of the full enterprise apparatus.
- **Wholesale `structlog` migration.** Deepr already has stdlib logging plus a purpose-built tracing layer; aligning that with OTel conventions is higher-value than replacing it.

**Sequenced work:**

- [x] Raise Python floor to 3.12 (dropped 3.9/3.10/3.11); classifiers + ruff `target-version` (`py312`) + CI matrix updated; `uv.lock` regenerated
- [x] Python 3.14 promoted to a **blocking** CI matrix entry (2026-06-11): the full `[dev,full]` extras install and the entire suite pass on 3.14, so the wheel-availability caveat that kept it non-blocking no longer applies. Full supported window: 3.12 / 3.13 / 3.14, all blocking.
- [x] **Promoted 2026-10-18 in v2.50.38 (#225):** ordinary CPython 3.11
  through 3.15, final 3.15.0 as the managed/development default, all-five-minor
  unit/coverage CI, native Windows/macOS endpoint installs and three offline
  container smokes passed. Public installer acceptance passed on exact green
  main `7b204881`. Preserve the earlier prerelease finding below. A 2026-09-01
  Windows probe against 3.15.0rc1 stopped before Deepr tests because `lxml
  6.1.1` had no CPython 3.15 wheel and its source build required external
  `libxml2` headers. That prerelease was not promoted. Final 3.15.0 now passes
  the full matrix with compatible native wheels, compiler-free core YAML
  installation and shared no-follow plugin/OKF junction checks. See
  [the validation record](docs/validation/maintained-runtimes-2026-10-18.md).
- [x] Modernize syntax to the 3.12 baseline via Ruff autofix (PEP 604 `X | None`, `datetime.UTC`, exception/import aliases)
- [x] Adopt `uv` in CI; commit `uv.lock` + `.python-version`
- [x] Dependency update automation (pip + github-actions + npm, weekly)
- [x] mypy wired into CI (non-blocking baseline) with `[tool.mypy]` config; baseline is 213 errors across 64 of 684 checked files (2026-09-16)
- [x] `pip-audit` wired into CI, **blocking** - baseline cleared by bumping flask-cors past CVE-2024-6839/6844/6866; accepted advisories are pinned via `--ignore-vuln` rather than by disabling the gate
- [x] `core/` driven to mypy `--strict`-clean (44 kernel errors fixed) and flipped to a **blocking** gate - the first strict island (budget, cost, contracts, research orchestration)
- [x] `providers/` driven to mypy `--strict`-clean (82 errors fixed across all 7 adapters + `__init__`; included real fixes - grok's vector-store stubs realigned to the base `DeepResearchProvider` contract, optional-import typing) and added to the blocking `mypy --strict deepr/core deepr/providers` gate
- [x] Extend the strict-blocking gate to `mcp/` (216 errors fixed; third strict island, shipped v2.12 - the blocking gate now covers `core/` + `providers/` + `mcp/`)
- [ ] Extend the strict-blocking gate to the rest of the tree, package-by-package (whole-tree `mypy` stays a non-blocking baseline meanwhile)
  - 2026-09-16: `backends/`, `agents/`, `evals/`, `observability/`, and `services/` joined the blocking strict island.
  - 2026-07-07: `security/` is now the fourth blocking strict island. Local probe passed before widening the CI command and `[tool.mypy.overrides]`; follow-up probes at that point found `routing/`, `storage/`, and `tools/` strict errors to pay down before they could join the gate.
  - 2026-07-07: `queue/` is now the fifth blocking strict island after minimal annotation-only cleanup in the local SQLite queue and queue factory. Follow-up probes at that point found `routing/`, `storage/`, and `tools/` strict errors.
  - 2026-07-07: `storage/` is now the sixth blocking strict island after minimal annotation-only cleanup in the findings store and storage factory. Follow-up probes still found `routing/` and `tools/` strict errors.
  - 2026-07-08: `tools/` is now the seventh blocking strict island after minimal contract-aligned typing cleanup in tool execution, registry, web search, and search-backend score parsing. Follow-up probes still found `routing/` strict errors.
  - 2026-07-08: `routing/` is now the eighth blocking strict island after minimal data-shape typing in auto-mode routing and a constructor annotation in `experts.router.ModelRouter`. The local no-incremental strict probe passed for `src/deepr/routing`.
  - 2026-07-08: `worker/` is now the ninth blocking strict island after annotation-only cleanup in the local job poller. The local no-incremental strict probe passed for `src/deepr/worker`.
  - 2026-07-08: `webhooks/` is now the tenth blocking strict island after annotation-only cleanup at the Flask callback and ngrok tunnel lifecycle boundaries. The local no-incremental strict probe passed for `src/deepr/webhooks`.
  - 2026-07-08: `a2a/` is now the eleventh blocking strict island. The package was already strict-clean; the local no-incremental strict probe passed for `src/deepr/a2a`, and focused A2A unit and property tests passed.
  - 2026-07-08: the importable `deepr.skills` package is now the twelfth blocking strict island. It was already strict-clean; the local no-incremental strict probe passed for `src/deepr/skills`, focused skill packager, per-expert export, and property tests passed, and bundled hyphenated skill tool resource scripts remain outside this scoped island until their duplicate-module/import shape is normalized.
- [ ] Deferred semantic migrations currently ignored in Ruff: `UP042` (str-enum -> `StrEnum`) - applied deliberately, not by blanket autofix. 2026-10-28: `B905` (each `zip` decided individually) and `UP047` (no findings) are now enforced.
- [x] Enable `--cov-branch` (branch baseline 78%, raised to 80% gate); `fail_under = 80`, ratcheting 80 -> 85 -> 90 -> 95 as branch tests land
- [x] `C901` complexity cap (max-complexity 10) and the security `S` rules surfaced as advisory CI signals, then put under a **blocking no-growth ratchet** in Phase Q0 (2026-06-12): the current counts (C901 134, S 53) are baselined and CI fails if either grows. Full promotion to blocking `select` (cap to 10, `S` clean) is Phase Q4 as the backlog is refactored down. See [Phase Q](#phase-q-code-health-hardening-deprioritized---this-is-the-churn-track).
- [ ] "Parse, don't validate" pass: strict Pydantic (`strict=True, extra='forbid'`) at boundaries + targeted kernel invariant assertions (budget, append-only ledger, citation provenance, generated-artifact regenerability)
- [x] Mutation testing (mutmut) wired as a scheduled/on-demand non-blocking job over kernel modules (`[tool.mutmut]` scope: core/, cost ledger, cost safety); establish + raise the mutation score next
- [ ] Expand Hypothesis to property-based + stateful tests on kernel lifecycles (budget ledger, expert/belief state, queue)
- [ ] Fault-injection / chaos tests at provider + network boundaries (timeouts, malformed payloads, provider outages) to validate fallback, circuit breakers, and logging
- [x] SBOM generation (`uv export`, hash-pinned) published as a CI build artifact
- [x] Blocking Gitleaks history scan in CI, with current fake redaction-test literals removed and historical fixture false positives constrained by repo-root config
- [x] Root documentation hygiene for agent-host interop: legacy root-level MCP
  checklist moved into `docs/MCP_A2A_INTEROP_CHECKLIST.md`, refreshed against
  current official MCP, A2A, and agentic AI security guidance, and linked from
  the docs index.
- [~] Supply chain: CI installs use `uv sync --frozen`. Remaining work is a scheduled reviewed `uv lock --upgrade` and, if publishing is enabled, OIDC trusted publishing plus GitHub build-provenance attestation.
- [ ] Align tracing with OpenTelemetry semantic conventions; evaluate `structlog` for the logging surface
- [ ] Extract a reusable CI workflow + Copier/template repo so sibling projects (recon, distillr, primr) inherit the same standard from day zero

### Phase Q: Code-Health Hardening (DEPRIORITIZED - this is the churn track)

> **This whole phase is Planning Principle 1b territory: low-value internal work
> no user feels.** Q0 (the un-regressable ratchets) shipped and stays. The rest
> is explicitly *below* the experts + evidence-layer core and must never divert
> from it. Do an item only when it is genuinely cheap and isolated; the moment a
> "tidy" change starts breaking adjacent things, STOP and back out (that is the
> trap - see the STOP banner). Do not chase coverage %, mutation scores, file-size
> or complexity caps as goals in themselves.
>
> **Dual failure mode (2026-07-14):** god-files *and* over-split confetti both
> hurt. Ratchets stop files from growing; they must not become a license to
> extract crumbs just to clear C901. Prefer navigation maps and named seams.
> Plan: [docs/design/module-shape-and-readability.md](docs/design/module-shape-and-readability.md).
> Codegraph: rebuild `.agent/codegraph` before structure work; use
> `fragmentation_scan.py` for metrics.

Full assessment: [docs/design/code-health.md](docs/design/code-health.md).

- [x] **Q0 - Ratchets (un-regressable first, no behavior change)** - shipped 2026-06-12, blocking in CI, ruff pinned to 0.16.0 so counts are reproducible:
  - [x] Q0.1 File-size guard: `scripts/check_file_sizes.py` fails CI on any new `deepr/*.py` over 1000 lines; the 16 current over-ceiling files are grandfathered at their exact size (may shrink, never grow) - a debt register that only ratchets down
  - [x] Q0.2 Complexity ratchet: `scripts/check_ratchets.py` baselines the 134 C901-over-cap functions; CI fails if the count grows
  - [x] Q0.3 Security ratchet: same script baselines the 53 ruff `S` findings; CI fails on growth (drive toward flipping `S` into the blocking `select` in Q4)
- [ ] **Q1 - One way to do each thing:**
  - **Q1.1 config migration - ABANDONED (2026-06-14) as not worth the churn.**
    Attempted `load_config()` -> `get_settings()`; it repeatedly broke adjacent
    things (singleton caching vs ADR 0001's fresh-read reports-root guarantee,
    file-size cap, property tests) and delivered nothing a user feels - the
    textbook Planning-Principle-1b trap. Reverted. The one real nugget (the two
    config systems default to different providers - openai vs xai) is a one-line
    reconciliation if ever wanted, not a 53-site migration. Do NOT reopen this as
    a migration.
  - [x] Q1.2 Resolve duplicate `cost` vs `costs` commands (2026-06-14): `cost`
    is now a hidden, deprecated alias that emits a warning naming the
    replacement on every use; the one command it had with no `costs` equivalent,
    `estimate`, was ported to `costs estimate` (and a latent dead import was
    fixed - the old `cost estimate` imported a nonexistent
    `deepr.services.cost_estimation` and silently aborted). Kept functional for
    >= 2 releases per the deprecation policy. Regression-tested (warning emitted,
    `costs estimate` canonical, `cost` hidden from `--help`).
  - [x] Q1.3 Single shared `run_async` helper (2026-06-14): the canonical
    `run_async_command` now lives in `deepr/utils/async_runner.py` (a low layer
    both interfaces can import without crossing each other); `deepr/cli/async_runner.py`
    re-exports it for back-compat, and `web/app.py` + `api/app.py` dropped their
    private `def run_async` (the api copy's hand-rolled new-loop variant included)
    in favor of `import ... as run_async`. One implementation, ~70 call sites
    unchanged. (The test-only helper in `test_api/test_endpoints.py` is harness
    scaffolding, left as-is.)
- [ ] **Q2 - Coverage honesty:** characterization tests for the largest coverage-omitted files (`web/app.py`, `experts.py`), then shrink the omit list so the headline number covers the hard parts
  - 2026-09-16: measured `cli/ui.py`, `cli/startup_banner.py`, and `webhooks/` in the unit gate (combined 85.21%). Azure blob stays omitted because construction is blocked.
  - 2026-09-17: measured `cli/commands/budget.py`, `cli/commands/keys.py`, and `experts/portraits.py`. `research.py` stays omitted at 7% until attended-path tests exist. Full unit suite after that omit shrink: 12191 passed, combined coverage 85%.
- [ ] **Q3 - Decompose the giant files (after Q2 characterization):** `web/app.py` -> Flask blueprints + app factory; `cli/.../experts.py` -> per-area modules; extract cohesive units from `chat.py` and `mcp/server.py` (mcp stays strict-clean)
- [ ] **Q4 - Pay down the backlog:** refactor worst C901 offenders and ratchet the cap to 10 blocking; resolve/justify the `S` findings and flip `S` blocking; add a function-length signal (Google's ~40-line split heuristic) alongside the file-size guard; set a mutation-score target on kernel modules (mutmut is wired) since coverage % is a floor, not proof tests catch faults
- [ ] **Q5 - Staleness defense:** scheduled CI drift checks (dependencies + model registry) and a quarterly standards-review reminder

### Phase 1: Agentic Infrastructure Core

Goal: make the agentic layer production-ready - subagent contracts, role-based handoffs, provider resilience.

- [x] Subagent runtime contract (planner -> delegated workers -> synthesizer) with per-subagent budget and trace IDs
- [x] Explicit handoff semantics: structured input/output contracts so experts can receive work from upstream agents and produce artifacts that downstream agents consume without custom integration
- [x] Bounded parallel fan-out for council/task planning with circuit-breaker safeguards
- [x] Return artifact IDs (`job_id`, `report_id`, `expert_id`, `trace_id`) from all MCP tools
- [x] Grok 4.20 multi-agent adapter substrate via xAI Responses API (execution gated in v2.36 pending a complete parent fan-out reservation):
  - [x] Dynamic agent count (4-16) based on query complexity and budget
  - [x] Parallel tool use with shared trace IDs and per-agent spend caps
  - [x] Integrate with existing bounded fan-out + circuit breakers
- [x] Legacy deep-research deprecation handling:
  - [x] Detect legacy `o3-deep-research` calls and warn
  - [x] Transparent auto-migration to `o3`/`o4-mini-deep-research` equivalents
  - [x] Routing confidence preserved through migration
- [ ] Finish Azure Foundry parity work:
  - [x] MODELS.md documentation
  - [ ] Live integration tests with Azure credentials
  - [ ] Deploy/test o3-deep-research + Bing grounding
  - [ ] Add Foundry model discovery and benchmark coverage

### Phase 2: MCP Client Reliability + Agent Interoperability

Goal: Deepr works as both MCP provider and consumer for real workflows, and speaks A2A for agent-to-agent coordination.

See [docs/AGENTIC_VISION.md](docs/AGENTIC_VISION.md) for the full agentic architecture rationale.

**Historical June 2026 hosting rationale, superseded by the active release plan.**
Earlier research considered hosted harnesses as consumers of expert evidence.
Current findings and exact host limitations are maintained in
[the harness investigation bridge](docs/design/external-harness-investigation-bridge.md)
and [the local-first runtime proposal](docs/design/local-first-agent-runtime-options.md).
The default remains local. Deepr exposes bounded expert evidence to a host;
it does not replace the host's orchestration or imply that every host can use
the same transport, tool profile, or authentication scheme.

- Portable Agent Plugin packaging is the primary integration lane today.
- Hosted observation follows the v2.51 value experiment and authority work.
  Read-only projections and exact host qualification remain deferred; see the
  active release plan for the current order.
- Remote control, scheduling authority, and paid-agent execution remain behind
  their separate promotion gates. No cloud deployment is enabled here.

- [x] MCP client connections (stdio + SSE)
- [x] Configurable MCP client profiles (named server presets with connection details, auth, budget propagation, trace ID stitching, and transport failover; this is not automatic metered provider fallback)
- [x] Async durability (resume/reconnect, timeout/cancel, progress notifications)
- [x] Parallel dispatch across MCP servers with backpressure controls
- [ ] Elicitation routing + external request sandboxing (safe pass-through for CAPTCHA/paywall/credential flows from remote MCP tools; per-server rate limits)
- [x] MCP provider enhancements:
  - [x] Resources: expose expert knowledge state, gap backlogs, cost summaries as MCP resources
  - [x] Prompts: reusable prompt templates for research workflows, expert consultation, sector analysis
  - [x] Sampling: server-initiated completions (leverage host model for collaborative synthesis)
  - [x] Streaming progress for long-running research operations
- A2A interoperability prototype, currently a library and validation surface:
  - [x] Agent Card generator with current and legacy discovery paths and expert
        skills, including `deepr_consult_experts`.
  - [x] In-memory submitted -> working -> completed/failed/cancelled task
        lifecycle, progress seam, and bounded terminal-task eviction.
  - [x] Budget propagation and trace ID stitching via Deepr task metadata.
  - [x] Versioned `deepr-a2a-task-v1` task/result envelope with runtime
        fail-closed output validation before host dispatch.
  - [x] Multi-expert consult mapping that attaches the full
        `deepr-consult-v1` artifact with capacity, cost, roster, and dissent
        metadata.
  - [ ] Migrate or version the prototype against official A2A 1.0 operations,
        states, Agent Card fields, `contextId`, media types, and caller-scoped
        authorization. The current Deepr envelope is not an A2A 1.0 conformance
        claim.
  - [ ] Ship `deepr a2a serve` only after tasks and contexts are durable across
        restart, per-request authorization is caller-scoped, polling passes,
        and a separate A2A 1.0 client validates the live listener. Streaming
        follows durable replay; push notifications remain deferred.
- [ ] GitHub release workflow for skill distribution
- [x] Skill portability: package experts as agentskills.io SKILL.md for Claude Code, Kiro, Cursor

#### Experts as a consultable team (external agents + self-consultation)

Goal: let any agent - an external harness on another project, or Deepr's own
maintenance loop - consult the expert roster as a team. List the experts, query
one (1:1), or fan out across many and get one synthesized, calibrated answer.
One bounded knowledge transaction: Deepr recommends, the caller decides and
enacts.

What exists (current main):
- List / 1:1 / group consult over MCP - `deepr_list_experts`,
  `deepr_query_expert`, `deepr_consult_experts` (the versioned `deepr-consult-v1`
  artifact: answer, each expert's calibrated perspective, agreements, dissent,
  cost), plus `deepr_expert_handoff`, `deepr_what_changed`, `deepr_contested`,
  `deepr_explain_belief`, `deepr_temporal_edges`. One core (`experts/consult.py` + `ExpertCouncil`) backs
  both the CLI `expert consult` and the MCP tool.
- True parallel fan-out - `ExpertCouncil.consult` dispatches experts concurrently
  (bounded by `MAX_COUNCIL_CONCURRENCY`) with an upfront cost reservation that
  prevents fan-out over-commit, a per-expert budget split, and stored-belief
  perspectives before any live fallback.
- Owned/prepaid synthesis - `synthesis_backend=local|plan` runs synthesis on
  Ollama or a plan-quota CLI at $0 and disables live metered fallback, so a
  consult never silently bills an API key.
- Replayable consult traces - CLI and MCP consults append
  `deepr-consult-trace-v1` records with input, capacity posture, selected
  context metadata, output artifact, checks run, and first-class synthesis
  failure events.
- Sanitized trace review - `deepr expert consult-traces` turns failed or
  low-context traces into `deepr-consult-trace-candidates-v1` gap/eval
  candidates without exposing local trace file paths or raw trace payloads.
- Remote reach substrate - `deepr mcp serve --http` (scoped keys, per-key
  budgets, rate limits, audit) exposes the same tools to off-box agents.

- [x] Configurable auto-fan-out breadth: `MAX_CONSULT_EXPERTS` and
  `ExpertCouncil.MAX_EXPERTS` raised 5 -> 10 with a relevance floor so a wide
  fan-out drops zero-overlap experts instead of padding the council;
  `deepr_consult_experts.max_experts` accepts up to 10 (default 3, opt-in).
  Parallelism stays bounded by `MAX_COUNCIL_CONCURRENCY`. Explicit rosters now
  share the same ten-expert ceiling and reject exact, case, or slug aliases for
  one canonical expert before coroutine creation.
- [x] Agent QOL discovery: `deepr_capabilities` is one free call returning the
  versioned `deepr-capabilities-v1` map (expert roster, key tools with live cost
  tiers and when-to-use, the $0 owned/prepaid synthesis paths, the cost-tier
  legend, the structured-error contract). Cost tiers are read from the live
  registry so the map cannot drift from the tools served. `mcp/README.md` adds a
  "For the consuming agent" guide and a LAN-access recipe validated end to end
  (LAN-IP endpoint + token passes; without the token every real call is
  Unauthorized).
- [ ] Durable expert conversations over MCP first, then A2A: the local Ollama
  MCP path now ships as an explicit opt-in; consult and query remain the simple
  one-shot defaults. The accepted design uses a server-generated opaque
  application handle, one serialized and idempotent turn at a time, frozen
  expert snapshots, bounded recent context, a derived decision ledger, finite
  transcript retention, nested capacity ceilings, and typed stops. It never
  relies on an MCP transport session and never writes conversation text into
  expert memory. Design:
  [remote-expert-conversations.md](docs/design/remote-expert-conversations.md).
  - [x] Architecture decision recorded 2026-07-15 in
    [ADR 0005](docs/decisions/0005-protocol-neutral-expert-conversation-handles.md).
  - [x] Added `deepr eval conversation` on 2026-07-15 with twelve `$0` frozen
    structural checks, five versioned conversation contracts, a versioned
    evaluator report, and a repeated-one-shot structural comparison manifest.
    Semantic quality remains unreviewed; a held-out repeated-one-shot quality
    comparison remains the gate before claiming that multi-turn conversation
    is better than the simpler one-shot path.
  - [x] Added the protocol-neutral SQLite event/projection store on 2026-07-15,
    with ownership,
    idempotency, optimistic concurrency, restart recovery, retention, deletion,
    frozen context snapshots, bounded exact replay, conservative ambiguous-call
    accounting, late-result rejection, projection repair, and injected
    fake-executor and property tests.
  - [x] Added MCP start, continue, inspect, and close tools for local Ollama only
    on 2026-07-16. Managed-loopback and authenticated-HTTP
    `validate-conversation` are now quarantined before transport or executor
    construction, with no-network regression coverage. No metered fallback.
  - [ ] Add explicit plan-quota capacity only after it inherits the same parent
    ceilings and existing auth-mode and process-ownership gates.
  - [ ] Map the shared core to A2A `contextId` only after the A2A 1.0 and durable
    serve prerequisites above pass.
  - [ ] Keep structured panel deliberation separate: independent first
    positions, targeted challenge, private revision, preserved dissent, and
    transparent aggregation must beat the one-shot council within the same
    capacity envelope. `deepr eval deliberation` already runs eleven `$0`
    frozen-fixture structural checks, but live multi-round execution remains
    gated on measured provider-call token and context enforcement.
- [x] Multi-expert consult mapping in the A2A library: the generated Agent Card
  advertises `deepr_consult_experts` and the adapter attaches the complete
  council artifact. This is not a shipped A2A network service or A2A 1.0
  conformance claim.
- [ ] Evidence-first investigation ("heavy") mode: an experimental local-only
  CLI now lets each selected expert research independently before one bounded,
  blinded crux exchange, checker, and synthesis. Source-only verified learning
  is staged after the answer and never absorbs dialogue as evidence. Promotion
  remains gated on held-out semantic quality and later plan/API accounting. The
  detailed input, capacity, call-count, durability, evaluation, and rollout
  contract is tracked in Phase 4c and
  [evidence-first-expert-investigations.md](docs/design/evidence-first-expert-investigations.md).
- [ ] Self-consultation loop (dogfooding flywheel): Deepr's own maintenance
  consults its own roster. A code, doc, or roadmap change consults the relevant
  experts (e.g. model_context_protocol, plan-quota_capacity,
  llm_evaluation_and_calibration, python_code_quality) for grounded guidance, and
  consult failures or low-confidence/contested answers become gap-backlog items
  and durable eval cases - closing research -> belief -> consult -> improve. This
  is the Level 5 consult-trace + semantic-quality flywheel applied to Deepr
  itself. Self-consultation informs; it never auto-merges, and spend stays on
  owned/prepaid capacity by default.

Honesty: local Ollama multi-turn consultation ships through explicit MCP
conversation handles. Off-box MCP consultation remains experimental until live
third-party host registration is validated, and an A2A network service is not
shipped. Evidence-first investigation is an experimental local CLI with `$0`
provider cost, no fallback, and staged-only learning. It must still clear
held-out semantic quality before it becomes a promoted quality claim or default.

### Phase 2b: First-Party Tool Integrations

Goal: give experts access to specialized research instruments from sibling projects - grounding facts, source ingestion, and strategic synthesis.

See [docs/INTEGRATIONS.md](docs/INTEGRATIONS.md) for the full integration contract and implementation details.

Builds directly on Phase 2 MCP client profiles, budget propagation, and trace ID stitching. Shipped in effort-to-value order (Recon, then Distillr, then Primr). **All three first-party instruments are now integrated** - Phase 2b is complete; remaining sub-items are follow-ons that depend on the sibling tools shipping new verbs (e.g. distillr `ask`/`audit`) or on Phase 4 (`expert sync`).

- [x] (1) Recon integration (`pip install recon-tool`) - **delivered in v2.11.0**:
  - [x] MCP client connection to recon's `lookup_tenant`, `analyze_posture`, `assess_exposure`, `find_hardening_gaps`, `chain_lookup` tools (auto-discovered when the `recon` binary is on PATH)
  - [x] Expert skill with auto-trigger on company domain mentions - autonomous cost-$0 probe in expert chat, findings absorbed into the system prompt for the turn via `KnowledgeAbsorber.categorize_recon_response`
  - [x] Trace ID pass-through for cross-tool observability (recon probes recorded in `reasoning_trace` with timestamp, domain, findings_count, cost)
- [x] (2) Distillr integration (`pip install distillr`) - **delivered in v2.12**:
  - [x] MCP client connection to distillr's ingest and query tools (built-in `distillr` skill + auto-discovered profile when `distill-mcp` is on PATH)
  - [x] Corpus import bridge: distillr output (MD + YAML) -> expert permanent knowledge (`KnowledgeAbsorber.categorize_distillr_response`, absorbed as academic findings with synthesis-path provenance)
  - [x] Async handling with progress notifications for long ingestion runs (profile `progress: true`, reusing the existing MCP client `ProgressNotifier`)
  - [x] Budget propagation (cap model spend per ingestion) - per-call `budget_limit` cap enforced by `BudgetPropagator`; only free read-side corpus tools auto-approve, ingestion is approval-gated (tool names re-verified against distillr v0.11.1, 2026-06-11)
  - [x] Freshness engine: consume distillr's refresh/delta tool to re-run a subscribed topic and integrate only new material - this is what powers expert "stay current" (see Phase 4 expert sync)
  - [ ] Topic subscriptions: experts register topics with distillr; scheduled sync pulls deltas over time (lands with Phase 4 `expert sync`)
  - [ ] Consume distillr's corpus-layer verbs as they ship (`ask`, `audit`, gap-driven discover) instead of reimplementing them; Deepr's job is verification, belief integration, and orchestration on top of distillr's corpus primitives
- [x] (3) Primr integration (`pip install primr`) - **delivered in v2.12**:
  - [x] MCP client connection to primr's analyze_company and batch tools (built-in `primr` skill + auto-discovered profile when `primr-mcp` is on PATH; `research_company`, `generate_strategy`; surface re-verified against primr v1.29.3, 2026-06-11 - the v2.12-era `batch_analyze`/`quick_lookup` were removed upstream)
  - [x] Expert skill for autonomous company deep-dive delegation (`deepr/skills/primr/`, every paid tool approval-gated, free `estimate_run`/`check_jobs`/`doctor` auto-approve)
  - [x] Async durability for 35-50 min runs (profile `progress: true` + 60m timeout; `check_jobs` polling and resume via the existing MCP task-durability layer; per-call `budget_limit` cap of $5 enforced by `BudgetPropagator`)
  - [x] Quick-mode tool for lighter/faster company context (`quick_lookup`: recon + scrape only, ~5 min)
  - [x] Multi-category absorption (`KnowledgeAbsorber.categorize_primr_response`): recon pre-flight -> infrastructure facts, brief/hiring/initiatives -> strategic knowledge, each citing the report artifact for provenance

### Phase 3: Routing and Evaluation Confidence

Goal: continuously validate routing quality/cost claims with measurable feedback.

- [x] `deepr providers models` command (model discovery UX): live provider model lists diffed against the registry, scoped by default to newer versions of families already in use, with paste-ready registry stubs (`scripts/discover_models.py`)
- [ ] Stale-model CI checks + provider-family alerting
  - [x] `deepr eval` preflight warns when newer relevant models are missing from the registry
  - [ ] Scheduled CI job that alerts on provider model drift
  - [x] Gemini July 2026 refresh (2026-07-22): registered the GA
    `gemini-3.6-flash` and `gemini-3.5-flash-lite` API models with standard
    token and cached-input prices, 1,048,576-token context metadata, and their
    required `thinking_level` request shape. Generic Flash aliases now resolve
    consistently across adapter dispatch, bounded pricing, and REST submission;
    cached-content usage settles at the discounted rate. Gemini 3.5 Flash Cyber remains unregistered
    because Google limits it to a CodeMender pilot for governments and trusted
    partners rather than general Gemini API access.
  - [x] Gemini October 2026 lineup (2026-10-14): selectable models are
    `gemini-4-argon`, `gemini-3.8-flash`, and `gemini-3.5-flash-lite`. Deep
    Research uses `deep-research-max-preview-04-2026` on the Interactions API
    and remains gated. Older Gemini ids stay in the registry for historical
    settlement and are not routed.
  - [x] First-party tool-surface drift check (`scripts/validate_integrations.py`, 2026-06-11): live `tools/list` handshake against installed recon/distillr/primr through Deepr's own MCP client, diffed against the profile approval lists. Built after all three integrations were found silently drifted (primr removed `batch_analyze`/`quick_lookup`; distillr renamed its entire verb surface; recon added five tools). $0; run after upgrading any sibling tool. The live check immediately corrected two errors in the static fix itself - this class of break is only catchable live.
- [x] Routing preview: `deepr research --preview` shows model choice, estimated cost band, and (in `--auto` mode) routing confidence and reasoning before executing. Works for both explicit `--model/--provider` runs and `--auto` mode. JSON output (`--json`) emits a structured `{preview, executed, provider, model, cost_estimate}` payload for machine consumers. Back-compat: `--dry-run` is preserved as an alias.
- [~] Eval methodology v2 (design: [docs/design/calibration-and-trust.md](docs/design/calibration-and-trust.md)):
  - [x] Saturation-aware rankings (2026-06-11): tasks where the question set has no headroom (top-2 tie or top score >= 0.99) are flagged and their best_quality pick uses discriminative quality above a competence floor - plain max() had elected gpt-4.1-nano "best at reasoning" off a mean 1.00 over 896 evals, which auto mode then obeyed. `--regenerate-rankings` rebuilds routing prefs from stored data at $0; 10 of 14 task types were saturated. The harder question set (fixing saturation at the source) remains the v2 core below.
  - [ ] Citation quality, grounding, synthesis depth, temporal accuracy
  - [ ] Expert-specific metrics: gap-detection success rate, belief-revision accuracy, citation freshness score, integration quality
  - [x] Continuity-property metrics, measured from stored expert state at $0 (2026-06-13, methodology v1.2 on 2026-06-29): `deepr/experts/continuity_metrics.py` + `deepr eval continuity NAME` (`--json`) score staleness honesty, abstention correctness, contradiction surfacing, what-changed exactness, read-side temporal edge qualifier visibility, and generated-digest temporal edge qualifier visibility - each against ground truth derived *independently* of the surface it scores (time-based vs confidence-based; recorded edges vs the contested reader; raw event log vs the what_changed buckets; stored temporal edges vs explanation and digest outputs), so a high score means the surfaces agree with reality, not themselves. Methodology-versioned for run comparability; not-applicable metrics are excluded from the overall rather than scored zero. The ATANT audit shows popular memory benchmarks test at most 2 of 7 continuity properties - this measures Deepr's own surface instead of chasing LoCoMo-style scores (see [docs/design/belief-lifecycle.md](docs/design/belief-lifecycle.md))
  - [ ] Task-level cost-efficiency scoring
  - [ ] Methodology versioning for run comparability
- [ ] A/B shadow mode (opt-in): run shadow query in parallel against baseline for continuous routing comparison

### Phase 4: Expert Intelligence and Quality Loop

Goal: make experts genuinely agentic - self-correcting, strategically autonomous, graph-structured memory.

**Status.** The knowledge-loop foundation now includes health checks, verified
absorb, sync, reflection, graph-commit apply, temporal perspective reads,
per-expert SKILL.md export, durable loop state, and bounded one-shot councils.
The active quality and verification work is sequenced in
[Order of operations](#order-of-operations). Dynamic gap-to-tool
selection remains advisory where its current lexical router has not been
confirmed by model judgment.

**Deferred ensemble learning.** Additional research backends are an experiment
after S4, when a specific coverage or quality failure warrants the cost. Compare
against the same total-resource single-backend baseline; correlated outputs do
not count as independent evidence. Use only currently admitted capacity and the
existing verified admission path. All production plan adapters are currently
blocked. The next user-facing increment is S1 prepared consultation, not backend
fan-out or a larger council.

**2026-06-18 loop/OKF research update.** The useful part of the current loop
engineering push is narrower than the hype: long-running agents work when the
harness makes context, reviewer checks, handoff artifacts, stop conditions, tool
execution, and acceptance metrics explicit. OKF v0.1 introduced a portable
Markdown/YAML knowledge-bundle shape that other agents can read directly. Deepr
should absorb the pattern, not become a generic orchestrator: experts run
verified knowledge loops, expose machine-readable loop state, and export/import
portable knowledge without letting generated Markdown become authority over the
belief store. Detailed loop contract: [docs/design/verified-expert-loops.md](docs/design/verified-expert-loops.md).

**2026-06-21 external-review reconciliation.** A strategic review proposed
re-architecting Deepr as a "persistent epistemic OS" (OKF as live canonical
memory; Temporal durable-execution engine; Neo4j/GraphRAG; an internal
supervisor graph; Letta-style self-editing memory). Five independent
literature sweeps were run against what Deepr actually has. The verdict: the
existing architecture is already the correct one, and most of the proposal
would *weaken* it. **Adopt:** semantic (embedding) recall over beliefs - the one
genuine gap (see the graph-memory section below). **Reject, with reasons:**
(1) *OKF/wiki as canonical* inverts Karpathy's own pattern (raw sources are the
source of truth, the wiki is derived) and the memory-degradation literature
(SSGM, HaluMem: evolving-memory errors are cumulative and persistent, write-path
correct-update rates < 26%) - Deepr's structured-store-canonical + regenerable
derived view is the literature's prescribed dual-track design, so keep it; human
edits to the view route back through verified absorb, never hand-edit canon.
(2) *Temporal/Restate/DBOS* - campaigns get ~90% of durable execution from the
existing `ExpertLoopRun` + queue + append-only ledger plus idempotent phase
checkpointing; a new always-on engine violates the heavy-infra non-goal (see
Phase 4b). (3) *Neo4j/GraphRAG community summarization* - re-derives structure
Deepr already has, loses on factual lookup in independent benchmarks, and breaks
the $0 read path; revisit only past tens-of-thousands of beliefs per expert.
(4) *Internal supervisor graph* - the June review rejected this broadly.
**2026-10-29 correction:** bounded model-directed domain work and research teams
are in scope under [ADR 0008](docs/decisions/0008-persistent-domain-agent-boundary.md);
general organizational orchestration remains host-owned. A council synthesizer
is not the only permissible domain controller.
(5) *Unrestricted self-editing memory* remains rejected. Model-proposed knowledge,
perspective, and procedural changes with separate admission are in scope.
External memory is part of expertise, not its opposite. The earlier claim that
semantic recall was the only gap is superseded by the
[persistent expert design](docs/design/persistent-expert-agent.md).

- [x] Verified expert-loop control substrate (shipped v2.17): loop admission,
      schema-versioned `ExpertLoopRun` records, typed stop reasons,
      evidence-based completion, acceptance and cost-per-accepted-change
      metrics, and CLI/MCP/web loop-status rollups are in place. See
      [verified-expert-loops.md](docs/design/verified-expert-loops.md) and the
      v2.17 release record below.
- [ ] Populate compact resumable iteration packets for future multi-iteration
      loops: bind the existing `state_artifact_path`, `input_refs`,
      `output_refs`, and `knowledge_change_refs` fields to bounded artifacts so
      resume does not require rebuilding context from every source. This is not
      required for current one-shot and independently idempotent maintenance
      verbs.

- [~] Reflection loop (self-correction before delivery):
  - [x] Post-research quality evaluation (v2.13): `ReflectionEngine` scores grounding, completeness, calibration, directness; CLI `deepr expert reflect` + `deepr_reflect` MCP tool. The model scores per dimension; the verdict (accept/revise/re_research) is computed deterministically from thresholds.
  - [x] Reflection metadata in output (per-dimension scores + issues + overall + follow-up queries)
  - [x] Configurable reflection depth (0 = skip, 1 = single pass, 2+ = rigorous)
  - [x] Automatic re-research on the gaps reflection identifies (2026-06-11): `deepr expert reflect NAME REPORT --execute-followups [--budget X]` runs the emitted follow-up queries through the gap-fill engine (same budget discipline: run ceiling, skip-not-fail, verification-gated absorb with contradiction flagging) - reflection stops being advisory exactly when the report needs reinforcement. Opt-in flag + confirmation; never runs as a side effect of plain reflect.
- [ ] Graph-structured expert memory (design: [docs/design/temporal-knowledge-graph.md](docs/design/temporal-knowledge-graph.md)) (the temporal knowledge graph - what makes an expert a *perspective*, not a corpus):
  - Framing: a corpus is what was read; a perspective is what is *believed* - claims with calibrated confidence, provenance, recency, known gaps, and open conflicts. RAG gives a host agent retrieval over content; a Deepr expert gives it an epistemic state it can interrogate. The temporal dimension is what elevates the graph beyond content: beliefs have trajectories (strengthening, decaying, contested, revised), and the graph remembers *when* and *why* each shift happened. That unlocks queries no document store can answer: "why do you believe X" (inference chain), "what changed since I last consulted you" (perspective delta), "what is currently contested" (open contradiction pairs with both sides' evidence), "what would change your mind" (the support/contradict structure around a belief), and "what do you know you don't know" (the gap backlog as negative knowledge - an expert that says "I have nothing on Y" is refusing hallucinated authority).
  - [x] Knowledge graph with typed edges (supports, contradicts, enables, derived_from) - shipped v2.14 (canonical-key dedup, provenance accumulation, symmetric contradicts, idempotent migration of legacy `contradictions_with`). Typed *nodes* stayed deliberately implicit (`source_type` already distinguishes fact/signal/inference) until a concrete query needed more. Backward traversal from position to belief to source assertion to exact evidence is now that query, but implementation remains a `$0`, write-free shadow experiment until the admission and relation evals pass. Design: [docs/design/epistemic-interchange-and-semantic-firewall.md](docs/design/epistemic-interchange-and-semantic-firewall.md).
  - [x] Temporal awareness: confidence trajectories (belief event log, v2.14), staleness detection (health-check), refresh triggers (sync cadence)
  - [x] Inference chains: `deepr expert why` / `deepr_explain_belief` (v2.14) - depth-bounded, cycle-safe walk to evidence roots with confidence trajectory
  - [x] Contradiction detection: new evidence that conflicts with existing beliefs surfaces automatically (contradiction-as-signal absorb path + contested view + health-check merge; conflicts become belief-revision candidates with contradiction edges, not silent drops)
  - [ ] Temporal-graph query surface for host agents (MCP tools, so Claude Code / Copilot / Cursor consult the *perspective*, not just the content):
    - [x] `deepr_what_changed` (v2.13.x) - perspective delta since a timestamp (beliefs added / revised / contested / archived, each with reason + current snapshot); lets a host agent cheaply re-sync with an expert it consulted before instead of re-reading everything. Shipped early as planned - a query layer over `BeliefStore.changes` (honest caveat: the store keeps the last 100 change records; truncation is reported). CLI `deepr expert what-changed NAME --since 7d` + MCP tool.
    - [x] `deepr_contested` (v2.13.x) - open contradiction pairs with both sides' claims, confidence, and provenance (open vs dangling status). Read-side view over `contradictions_with` edges + absorb-time contested records. CLI `deepr expert contested NAME` + MCP tool.
    - [ ] `deepr_explain_belief` - inference chain + provenance + confidence trajectory for one belief. Provenance and history exist today (evidence_refs, belief history); full inference *chains* (trace through supporting beliefs) need the typed-edge graph above, so this one lands with it.
    - Sequencing note: the first two are the autopilot-facing wedge (re-sync + open-conflicts) and should land in v2.14 ahead of the full graph; they also keep the graph work honest by fixing the query contracts first.
    - Rationale: host agents have ephemeral context and monthly-plan economics; the expert is the durable, shared epistemic state across their sessions *and across different agents* - Claude Code and Copilot consulting the same expert get the same calibrated perspective, which is what makes experts organizational knowledge rather than per-tool caches.
  - [~] Semantic recall over beliefs (the one genuine recall gap, confirmed by the 2026-06 memory-systems sweep): belief recall today is lexical word-overlap within a domain (`_find_similar`/`_find_related`/`get_beliefs_by_domain`), so a belief only surfaces when the query shares words and lands in the right domain - a paraphrased or cross-domain belief is invisible. Shipped: a persisted local belief-vector index stores already-computed embeddings, ignores stale vectors when a claim changes, prunes archived belief vectors, and lets `BeliefStore.recall_belief_candidates` plus claim-verification recall packets use caller-supplied query embeddings while remaining `candidate_only`, read-only, and no-provider. A construction-side refresh helper can index missing or stale vectors through an injected embedder only after an explicit budget estimate passes, and `deepr expert refresh-semantic-recall NAME --embedding-model MODEL --embeddings-json PATH` now wires that helper to an operator-facing precomputed-vector import path that reports declared upstream estimate separately from `$0` Deepr spend. The operator-facing `deepr expert semantic-recall NAME QUERY` and host-facing MCP `deepr_semantic_recall` surfaces now expose `$0` lexical candidate recall and indexed vector recall when the caller supplies an explicit query embedding and embedding model; neither generates embeddings. Remaining: wire provider or plan-capacity embedding dispatch into absorb/sync, off by default, with local or quota capacity preferred and metered API requiring an explicit estimate and budget. The existing epistemic layer (trust ceiling, decay, contradiction edges, `explain_belief`) still does the *judgment*. Recall finds; the belief graph concludes - this is route-to-the-model, not a lexical verdict, so it passes the STOP banner. Constraints: local-first index (numpy/`sqlite-vec`, no new service), no automatic query embedding without an explicit budget/capacity gate; explicitly **not** GraphRAG, Neo4j, or Letta-style memory - those re-solve problems the structured graph already solves at a cost the design rejects. Bonus: the same vector recall raises the *recall of contradiction candidates*, feeding the entailment screen paraphrased conflicts the lexical router misses.
- [~] Regenerated expert digest (a browsable view over the structured store, never the source of truth):
  - [x] On-demand "compilation" pass (`deepr expert digest`, v2.14): reads beliefs + typed edges + contradictions and emits a browsable Markdown digest - $0, no LLM, byte-stable for an unchanged store, derived-view marker enforced before overwrite (the Phase E regeneration invariant made executable)
  - [x] Surface the contradiction flags from the contradiction-as-signal path so a reader sees open conflicts rather than a smoothed narrative
  - [x] Render stored temporal edge qualifiers in the digest as derived view content, including valid time, observed time, temporal scope, provenance, and honest missing-endpoint labels
  - [ ] Reuse the `expert sync` cadence + scheduled `health-check`; expose as an expert view in the web dashboard
  - Rationale: the structured-store-plus-regenerated-view hybrid gives precise queries and multi-agent read/write on the canonical store with browsable pre-synthesis on top, without the synthesis drift of a hand-maintained wiki. The architectural choice is explicit: synthesis happens at query/compile time over a structured source of truth, not destructively at ingest.
- [~] Knowledge maintenance loop (the expert keeps its own house in order, building on the staleness + contradiction detection above):
  - [x] `deepr expert health-check NAME` (v2.12) - read-side audit in one pass: belief contradictions (free heuristic), claims missing source provenance, beliefs past their confidence/refresh threshold, the open-gap backlog, and documents ingested but not synthesized. CLI + `deepr_expert_health_check` MCP tool. Deferred: orphaned/broken-link citation checks and suggested new topics + cross-links.
  - [x] Two-phase output: findings, then an action menu where each item carries its command, estimated cost, and the approval tier (AUTO_APPROVE/NOTIFY/CONFIRM) that would gate it; corrective research stays opt-in (the audit proposes, it never runs an action)
  - [x] Cost-$0 by default (audit only); schedulable so experts self-maintain on a cadence (the scheduled monthly health check, not just scheduled refresh)
  - [ ] For corpus-backed experts, delegate the underlying audit to distillr's `audit` rather than reimplementing link/contradiction/coverage scans; Deepr adds belief-state mapping, confidence, and the action menu on top
- [~] Belief lifecycle and salience (design: [docs/design/belief-lifecycle.md](docs/design/belief-lifecycle.md)) - memory governance, grounded in the 2026-06 memory-systems corpus review (monotonic accumulation is the literature's documented root failure mode; outcome-driven forgetting converges to true usefulness; contested beliefs are irreducible signal):
  - [x] Bi-temporal valid time (2026-06-12): belief events carry optional world-valid `invalidated_at` distinct from record time, while the event schema is young (Graphiti pattern, adopted in the TKG design)
  - [x] Lossless archival (2026-06-12): archival events carry a full belief snapshot; `restore_belief` rebuilds from the log - reversibility executable, not aspirational
  - [x] Usage salience substrate (2026-06-12): per-belief retrieval counters, recordable only from already-mutating paths (read-side queries stay pure/$0; MCP READ_ONLY depends on that - regression-tested); usage only ever *protects* a belief from archival, never condemns one. First production producer lands with the chat worldview-to-BeliefStore bridge; absorb-merge already protects via `updated_at` movement.
  - [x] Consolidation pass (2026-06-12): health-check surfaces archive candidates (decayed below floor AND long-unevidenced AND unused AND not contested - the Rashomon rule: contested beliefs are never garbage-collected) with an `--archive-stale` action flag; dry-run default, event-logged with snapshot + thresholds; $0
  - [x] Entailment-shaped contradiction screen on the absorb gate (2026-06-14):
    the lexical word-overlap heuristic stays a high-recall router; a cheap model
    entailment verdict now concludes (`ReportAbsorber._verify_contradiction`,
    `verify_contradictions=True` default). A refuted pair (phrasing-level false
    positive) is absorbed normally instead of minting a false contested belief; a
    confirmed pair is flagged `verification="model_confirmed"`; any failure stays
    conservative (`lexical_unverified`, never drops a real contradiction). Reuses
    the extraction client, preserves the existing-belief-never-overwritten safety
    property. This is the brittle lexical-verdict fix the STOP banner demands.
    Remaining: extend the same router->verdict pass to the health-check detection
    surface; calibrate the verdict via the evidence layer.
  - [x] **Brittle-verdict debt in ToT reasoning (audit finding + fix 2026-06-24):**
    `reasoning_graph` previously returned a `verified` verdict from 30% keyword
    overlap and flagged contradictions from negation words + a hardcoded antonym
    list (`confidence = word overlap`) - the HANS anti-pattern, self-admitted
    "would use semantic similarity in production". Replaced both with
    `_analyze_claims`: one bounded model call returns grounding + contradictions,
    parsed deterministically (unknown ids dropped, same-hypothesis pairs filtered
    as a form rule); **no model = no verdict** (nothing verified, no
    contradictions), the honest no-conclusion this file's hypothesis-gen already
    uses. Also fixed a latent `_emit_thought(evidence_refs=...)` TypeError the
    model path now reaches. 45 tests (lexical-behavior tests replaced with
    model-based + no-model + malformed-JSON + form-filter cases).
  - [x] **Sibling lexical-contradiction debt (audit finding 2026-06-24, lower
    severity; fixed 2026-10-18):** `context_chainer` regex-matched discourse
    markers ("in contrast", "on the other hand") and labeled them
    "contradictions" in the phase-to-phase research context. Matches are now
    quoted as `contrast_markers` under "Contrasting Statements to Examine" with
    a phrase-match caveat, so the lexical check routes and no longer labels.
    Disposition in
    [checks-deterministic-vs-agentic.md](docs/design/checks-deterministic-vs-agentic.md).
  - [x] Dedup-merge verdict on the absorb gate (2026-06-14): the sibling brittle
    verdict. `_find_similar`'s >0.7 word-overlap decided merges, so two different
    facts that share words (e.g. "$10/M" vs "$30/M") silently merged into one,
    losing data. Now the overlap routes; in the uncertain band (<= 0.92) a cheap
    model verdict decides SAME vs DIFFERENT fact, and `add_belief(dedup=False)`
    adds distinct claims separately. Cost-bounded, every existing caller
    unchanged. Covers chat + sync (they ingest through `ReportAbsorber.absorb`).
    **2026-10-20 follow-up (#271):** near-identical and unknown-verdict bypasses
    remained in absorption. The admission repair requires explicit SAME for
    every absorption merge and binds it to the exact target at commit. Legacy
    generic/shared belief-store deduplication remains outside this repair.
  - Atomic claim decomposition at absorb: extraction prompt already enforces
    one-assertion claims (the model does the decomposition - correct). The
    "deterministic atomicity-rate check" that was here is **CUT** - it is the
    brittle-rule-for-meaning anti-pattern (atomicity is meaning; a regex/word
    monitor was tried and removed 2026-06-14). If a cheap atomicity signal is
    ever wanted it must be model-derived or live in the calibration harness, never
    a standalone lexical pass (see AGENTIC_BALANCE.md and the STOP banner).
   - [~] Outcome evidence foundation (2026-07-16): append-only
     operator-attested decision outcomes now provide the missing observation signal and can link
     consult traces and beliefs. They do not establish causal attribution. The
     longitudinal evaluator reports outcome links descriptively and emits
     `causal_attribution: false`; belief-level credit assignment and any
     When-to-Forget policy remain gated on prospective held-out evidence.
  - [x] **Source-independence check before the trust-floor bump** (dogfood-sourced, 2026-06-21): the tertiary ceiling rose 0.60 -> 0.80 on `len(set(evidence_refs)) >= 2`, which counted the absorb-stored `report:<id>` pointer **and the free-text quote excerpts** as separate "sources" - so a single-source belief inflated to 0.80 (every dogfood expert flagged this class as Deepr's #1 risk; live beliefs showed it). Fixed with `Belief._independent_source_count`: counts distinct source *identifiers* only - URLs collapsed to host (a syndicated origin counts once), namespaced ids by value - and skips free-text excerpts (any ref with whitespace). Kept **deterministic** by design: a trust floor is the prompt-injection backstop, so a model verdict (which could be injected to claim independence) must never set it - this is determinism-on-form per AGENTIC_BALANCE, and it fails safe toward 0.60. Existing designed semantics preserved (two distinct report runs still corroborate to 0.80); regression-tested (quotes don't count, same-host URLs are one source, distinct hosts corroborate).
  - [ ] **Content-addressed, replayable evidence** (dogfood-sourced): sync already writes `sync_artifacts/source_packs/*.json`; strengthen it to content-addressed evidence (raw snapshot + URL + timestamp + content hash, extraction model id/version + prompt) so any absorbed claim is deterministically re-verifiable and an LLM synthesis can never be mistaken for primary evidence. Pairs with the cross-vendor maker-checker; memoize verification results (claim+source+window) so the autopilot can't trigger re-check storms down the cost waterfall.
- [~] Output-to-knowledge feedback loop (the compounding flywheel: every verified output can strengthen the expert):
  - [x] `deepr expert absorb REPORT_ID` (v2.12) - promote a completed report into permanent beliefs with report provenance, instead of treating reports as terminal artifacts. CLI (`--dry-run` preview) + `deepr_expert_absorb` MCP tool. Deferred: the post-research "integrate this?" inline prompt.
  - [x] Verification-gated by design: extraction yields report-grounded candidate claims (each self-rated for report support), weak claims are dropped, and any claim contradicting an existing belief is held back by the same free heuristic health-check uses - so "the model writes something slightly wrong, you save it, the next answer builds on the mistake" cannot happen silently
  - [x] Dedup against existing beliefs and integrate the delta only (reuses `BeliefStore.add_belief`); consuming distillr's corpus-side `ask` verb with verification is the remaining follow-on
  - [~] Contradiction-as-signal (not just rejection): the absorb contradiction gate previously dropped a conflicting candidate outright, which kept a bad claim out but also smoothed away the contradiction, the one thing most worth surfacing. Input-time synthesis (absorb -> beliefs) is the "Wiki" pattern whose known failure mode is turning old syntheses into confident-but-stale claims; keeping contradictions as queryable signals is the structured-store property Deepr's graph memory is meant to provide. **Shipped (v2.13.x)** as the default absorb behavior:
    - [x] Conflicts emit a distinct `FlaggedContradiction` outcome (candidate + the belief it conflicts with + which side is better-sourced; candidate is always newer) in the absorb result, CLI rendering, and MCP payload; never silently discarded (`flag_contradictions=False` restores the legacy drop)
    - [x] Optional `adjudicate=True` routes the pair through the existing `ConflictResolver.resolve` adjudication (a_wins / b_wins / merged / needs_human_review); the verdict is recorded on the flag, advisory only - actual revision stays with `expert resolve-conflicts` and approval
    - [x] Safety property preserved and regression-tested: the new `BeliefStore.add_contested_belief` records the candidate with contradiction edges both ways while bypassing similarity-merge/conflict-resolution strategies, so the existing belief is guaranteed untouched (plain `add_belief` would have rewritten it - negated claims are >0.7 word-similar)
    - [x] Surface flagged contradictions in the health-check action menu (2026-06-11): the audit now merges recorded contested pairs (absorb/sync-time contradiction edges, read from the belief store without creating state) with freshly heuristic-detected ones, deduplicated by id pair; the summary and the adjudicate action distinguish "N recorded, M new". Live-verified: the 4 flags from the first live absorb appear in the audit.
- [ ] Gap-driven discovery (audit proposes what is missing, not just what the user asked for):
  - [ ] Wire health-check coverage findings into auto-generated discovery queries: "you have 12 sources on X but zero on Y - preview candidates?" This is corpus-gap-driven, complementing the existing goal-driven discovery
  - [ ] Surface as previewable candidates with cost estimate; ingestion stays opt-in and budget-bounded
- [~] Output style for human-read artifacts (briefings, reports):
  - **CUT (2026-06-14): the "register/anti-slop style guard" - a banned-filler /
    em-dash-counting / spelling-rule lint - is exactly the brittle-rule-for-meaning
    anti-pattern (writing quality is *meaning*; see the STOP banner and
    AGENTIC_BALANCE.md). A rule list will mangle good prose and miss bad.**
  - [ ] If output register needs improving, do it in the generation prompt (the
    model writes to a stated register) and judge it with the calibrated reflection
    pass - not a post-hoc lint. The house style (no em-dashes/emojis, direct tone)
    already lives in AGENTS.md for *commits/docs the agent writes*, which is form,
    not a quality verdict on model-generated prose.
- [~] Expert freshness / watch (stay current on a topic over time):
  - [x] `deepr expert sync NAME` (v2.13.x) - researches each due subscription with a delta-only freshness prompt ("what changed since <last sync>; if nothing, say so"), absorbs through the verification-gated pipeline (dedup + contradiction flagging), and surfaces the perspective delta via `what_changed`. `subscribe`/`subscriptions` manage topics; `--dry-run` previews at $0; a "no significant changes" answer skips the paid extraction entirely.
  - [x] Per-topic refresh cadence and budget (`--every Nd --budget X`), run-level budget ceiling with skip-not-fail exhaustion, refuse-below-floor preflight; engine takes an injectable research function (unit-tested free)
  - [x] Schedulable: idempotent per cadence window, so cron / host-platform schedulers (Anthropic scheduled deployments, Antigravity tasks) can run it daily and only due topics spend money; change summary printed per run
  - [ ] First-party instrument deltas as sync sources (distillr refresh, recon delta, primr delta) - the generic research-based sync ships first; instrument-specific delta verbs land when the siblings expose them (Phase 2b follow-on)
- [ ] Dynamic tool selection via gap analysis:
  - [x] Gap-to-tool mapping engine (v2.13): `GapRouter` maps each gap to recon/distillr/primr/research by keyword signal, with installed-instrument detection and fallback. CLI `deepr expert route-gaps` + `deepr_route_gaps` MCP tool. Read-only advisory.
  - [ ] **Brittle-heuristic debt (flagged 2026-06-14):** "by keyword signal" is a
    lexical rule deciding *meaning* (which instrument fits a gap). It is tolerable
    only while read-only advisory; it must NOT be the verdict on the `--execute`
    path. Keep keywords as a high-recall prefilter and let the model pick the
    route (or confirm it) before any spend. Do not extend the keyword map - that
    is the trap (see AGENTIC_BALANCE.md). Checked 2026-10-18: `--execute` runs
    only research-route fills through metered dispatch, which stays
    quarantined, and defers specialist routes, so the keyword choice cannot
    currently start spend. Fix before metered fills are re-enabled.
  - [x] Value/cost estimation per gap-fill option (per-route cost estimate + ev_cost_ratio ordering)
  - [x] Strategic prioritization that actually *executes* (2026-06-11): `deepr expert route-gaps --execute [--budget X] [--dry-run]` runs the highest-value research-route fills (ev_cost_ratio ordering), absorbs findings through the verification-gated pipeline, per-gap budgets inside a run ceiling with skip-not-fail. Bounded autonomy by design: specialist-instrument routes (recon/distillr/primr) are DEFERRED with their command printed - approval-gated multi-minute paid jobs never start as a side effect of a sweep.
- [x] Expert-as-guardrail mode:
  - [x] `validate` tool alongside `research` and `chat` - `deepr expert validate NAME CLAIM` (also `--from-file -` for stdin) and `deepr_expert_validate` MCP tool. Expert applies its existing knowledge as a filter/validator; pure read-side, never mutates the expert.
  - [x] PASS/WARN/FAIL assessment with citations and confidence - claim IDs returned by the validator model are resolved back to canonical `Claim` objects so callers get full citation provenance, not just statements.
  - [x] Useful for downstream agents that need domain validation before acting - structured JSON output (verdict, confidence, reasoning, supporting/contradicting claims, caveats) makes the verdict machine-actionable.
- [ ] Expert manifest diff (`Delta`) and explicit `ExpertPolicy` type
- [ ] Optional `--high-trust-only` mode (primary/secondary sources only)
- [ ] Structured corpus import as first-class skill:
  - [ ] One-command ingest of MD/JSON/JSONL bundles as permanent expert knowledge
  - [ ] Auto-gap detection and citation mapping on imported corpora
  - [ ] Works with any structured output (research reports, synthesis docs, company briefs)
  - [x] OKF bundle import (`deepr expert absorb-okf NAME PATH`): parse
        Deepr-profile Markdown/YAML concept documents, preserve frontmatter and
        cross-links as provenance, and route claims through the existing
        verification-gated absorb pipeline rather than trusting the bundle text.
- [x] Per-expert SKILL.md export (v2.13): `deepr expert export-skill NAME` builds `deepr/skills/expert_skill.build_expert_skill` on top of the generic `SkillPackager` - an expert-scoped SKILL.md whose triggers/instructions/tools are populated from one expert and whose body calls that expert via Deepr's MCP tools. The validated interoperability direction: Deepr is the MCP server / SKILL.md that hosts (Claude Cowork, Copilot agent mode, Cursor, Goose, OpenClaw) *call*, not Deepr delegating execution outward. agentskills.io SKILL.md is broadly adopted, so one export reaches every major host.
- [x] OKF expert export (`deepr expert export-okf NAME PATH`):
  - [x] Generate a portable Deepr OKF-profile bundle from the structured belief store:
        one concept file per current belief, YAML frontmatter with
        `type`, `title`, `description`, `tags`, `timestamp`, and Deepr-specific
        confidence/trust extensions, plus `index.md` and `log.md`.
  - [x] Encode citations, support/contradict edges, gaps, and `what_changed`
        history as Markdown sections and bundle-relative links. The export is a
        derived view with the same regeneration marker discipline as expert
        digests.
  - [x] Optionally emit `llms.txt` discovery instructions pointing hosts to the
        exported OKF bundle and to the Deepr MCP tools for live queries.
  - [x] Migrated and validated generated profiles against OKF 0.2 through
        `deepr-okf-profile-v2`: reserved files, frontmatter placement,
        `generated.at`, and `sources` now conform while Deepr extensions remain
        explicit. The v1 profile remains a deprecated compatibility contract.
- [ ] Skill auto-generation from research artifacts:
  - [ ] `expert skill make "Topic" --from-report artifact.md` generates skill with tools and triggers
  - [ ] Dependency tracking between generated skills
  - [ ] Efficacy scoring (citations added, gaps closed, cost impact)
  - [ ] Trace-based skill self-improvement: improve generated skills/prompts from real execution traces, gated behind tests + size limits + human-review/PR. Reference approach: GEPA (genetic-Pareto reflective prompt evolution) + DSPy over traces - zero-GPU, API-only, validated (ICLR 2026); composes with the reflection + absorb loop above (the trace is the artifact those loops already produce).
- [ ] Skill templates + versioning/dependency management
- [ ] Skill format conversion between Claude Skills, OpenClaw Skills, and agentskills.io
- [x] Keep skill design constrained (focused modules, measurable outcomes) -
      authoring guidance codified in [docs/design/skill-authoring.md](docs/design/skill-authoring.md)
      (2026-06-23): Deepr's two skill surfaces mapped against Anthropic's Agent
      Skills best practices, with the AGENTIC_BALANCE line for `tools/` (no
      meaning-verdicts), verification-first design (the evidence layer is the
      high-leverage skill type), and a `## Gotchas` convention. Embodied in the
      `expert export-skill` generator, which now emits a trigger-style
      description and a grounded Gotchas section, and in the deepr-research
      exemplar.

### Phase 4c: Structured Expert Consultation (crews only after evidence)

Goal: turn durable expert state into better advice on hard problems. Improve the
existing one-shot consultation before adding new agent runtimes. A named crew is
only packaging for a consultation pattern that has already proved useful and
repeated; a roster is not itself intelligence.

**Current baseline.** The shipped council independently selects a bounded packet
of stored beliefs and perspective state from each expert, then sends those
packets to one synthesizer. This is a useful, low-call, read-only consultation
surface with provenance, contested markers, grounding assurance, traces, and
dissent fields. It is not yet structured expert elicitation. Experts do not
produce question-specific initial judgments, see one another's evidence, revise
privately, or receive outcome-based calibration. Perspective `confidence` is
currently the mean confidence of selected stored state, not confidence in the
answer. `agreements` and `disagreements` are synthesizer output, not independent
votes. The bounded-deliberation design, `$0` structural evaluator, and opt-in
local structured-position graph exist, but public runtime and live multi-round
consultation remain gated.

**Research-backed operating model.** Formal expert elicitation frames the
question first, elicits independent positions, uses facilitated discussion to
resolve ambiguity and expose unique evidence, permits private revision when the
task warrants it, and reports the range of views without treating consensus as
truth. Good analytic advice distinguishes evidence, assumptions, judgments,
likelihood, confidence in the evidentiary basis, alternatives, and indicators
that would change the conclusion. The protocol must fit the task: diagnosis
benefits from competing hypotheses and discriminating tests; a resolvable
forecast can use private probability estimates and scoring; an open design
decision needs options, criteria, tradeoffs, and reversible tests. Do not force
all three through one generic debate template. Consultation complements
evidence gathering; it does not replace research or observation that can
feasibly resolve a decision-relevant gap. Sources:
[IDEA protocol](https://besjournals.onlinelibrary.wiley.com/doi/10.1111/2041-210X.12857),
[NRC expert-elicitation guidance](https://www.nrc.gov/reading-rm/doc-collections/nuregs/staff/sr2255/index),
[ICD 203 analytic standards](https://www.dni.gov/files/documents/ICD/ICD-203.pdf),
and the original
[hidden-information study](https://doi.org/10.1037/0022-3514.48.6.1467).

The AI evidence reinforces restraint. Multi-agent systems can help on genuinely
parallel, breadth-first tasks, but coordination overhead and error propagation
can make sequential or tool-heavy work worse. A recent preprint also reports
that more samples can amplify a shared misconception when there is no external
verifier. Therefore every extra participant or round must answer a measured
need; consensus, persona diversity, or a smaller per-member context is not a
quality or efficiency result. Sources:
[Google agent-system scaling study](https://research.google/blog/towards-a-science-of-scaling-agent-systems-when-and-why-agent-systems-work/),
[Anthropic multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system),
and
[recent Consensus is Not Verification preprint](https://arxiv.org/abs/2603.06612).

**Local graph decision, 2026-07-28.** Adopt the useful dependency-graph shape
only as an eval-first, read-only, owned-local prototype. Independent
question-specific positions may fan out, an exact completion gate must reconcile
every node, and one local synthesis may fan in. The whole graph is rejected
unless every model node proves a literal-loopback Ollama endpoint, stable
config-level cloud disablement, and an exact materialized local GGUF digest and
size. The native transport inherits no provider credentials or proxies, follows
no redirects, and retries zero times. Provider is `local`; tools, remote
retrieval, plan fallback, and metered fallback are absent. Node, call, aggregate
token, context-byte, artifact-byte, concurrency,
time, retry, and repair ceilings are fixed before dispatch. Default local
generation concurrency is one because graph width does not prove one GPU can
generate requests efficiently in parallel. No generic swarm or public consult
mode is admitted by this decision. Design:
[local-structured-consult-graph.md](docs/design/local-structured-consult-graph.md).

**Eval-only implementation, 2026-07-29.** `deepr eval consult
--structured-local QUESTION` now freezes one bounded stored packet per selected
expert, validates the fixed acyclic graph, literal-loopback endpoint,
`cloud.disabled=true` stable-config proof, and exact local GGUF provenance
before inference, runs independent question-specific positions with explicit
local concurrency, requires every branch before one synthesis, and emits the
versioned brief, position, synthesis, and run contracts. Every node has one
attempt, `$0` metered authority, no plan or API fallback, no tools or retrieval,
no expert or project-state writes, bounded tokens, bytes, artifacts, and time,
and exact terminal accounting. A credential-free native transport disables
environment proxies, redirects, and retries; each node requires an fsynced,
content-free `$0` cost-ledger dispatch marker, and local model residency is fixed
at five minutes. This is evaluation infrastructure, not a new MCP or public consult
mode. Matched-resource semantic comparison remains the promotion gate.

**Entry gate.** Before changing the public consult contract, write a design note
and extend the existing `deepr eval consult` surface with a read-only protocol
comparison over frozen expert snapshots and human-anchored held-out cases. Do
not invent `eval composition` or a crew command first. Compare:

1. one predeclared relevant expert;
2. the current stored-packet council;
3. a structured independent-position consultation; and
4. one union-context synthesizer with the same eligible expert state.

Hold backend/model and total context/output ceilings constant in the primary
comparison. Aggregate every participant and synthesis call when reporting
context bytes, input/output tokens, call count, latency, capacity, and ledgered
cost. Human or calibrated, bias-checked review scores question framing, expert
relevance, unique evidence retained, separation of evidence and assumptions,
uncertainty, alternative and crux coverage, dissent preservation, useful next
tests, and unsupported claims. If structured consultation does not improve the
predeclared quality threshold without an unacceptable resource or failure
regression, stop. Only then may a secondary comparison test smaller models.

- [~] **Consult brief contract:** the eval-only
      `deepr-structured-consult-brief-v1` now freezes the exact question,
      expert snapshots, DAG, local authority, and aggregate envelope. The richer
      decision, time-horizon, known-evidence, constraint, unknown, and success
      framing below remains open before runtime promotion. Add a versioned, read-only
      `deepr-consult-brief-v1` input artifact containing the decision or desired
      output, precise question, scope, time horizon, known evidence refs,
      constraints, important unknowns, success criteria, and proposed expert
      coverage. A caller may supply it directly or explicitly ask a local/plan
      model to draft it; no hidden metered framing call. Deterministic code owns
      shape, bounds, provenance, and authority. A human or model owns the
      semantic framing and may say that the question is not ready for consult.
      Keep the current raw-question path for backward compatibility.
- [~] **Question-specific perspective contract:** the eval-only
      `deepr-structured-consult-position-v1` now separates answer or abstention,
      evidence claims and refs, assumptions, unknowns, uncertainty, alternative,
      disconfirming test, and decision implications. Forecast-specific estimates,
      a follow-up-question field, and matched-resource quality evidence remain.
      Prototype
      `deepr-expert-perspective-v2` over frozen state. Each expert independently
      returns a position, estimate, or explicit abstention; the claims and
      source refs used; key assumptions; important missing information;
      question-specific uncertainty; a plausible alternative; a disconfirming
      observation or discriminating test; decision implications; and one useful
      follow-up question. Preserve stored-belief confidence separately from the
      expert's disclosed judgment confidence. For forecasts, store event
      likelihood or an interval separately from confidence in the evidence.
      Request concise rationale, not private chain-of-thought. The prototype has
      no tools, writes, or peer context in the first pass.
- [x] **Owned-local dependency-graph prototype:** add versioned brief,
      position, run, and synthesis artifacts inside the eval harness. Validate
      a fixed acyclic graph before inference, pass typed dependency artifacts
      downstream, default to `require_all`, reconcile expected and terminal
      counts, and enforce one immutable token/call/time/concurrency envelope.
      The experiment is Ollama loopback-only with no plan-quota, API, tool,
      remote-retrieval, retry, repair, or state-write path. Compare quality and
      resource use before considering an opt-in shadow runtime. Design:
      [local-structured-consult-graph.md](docs/design/local-structured-consult-graph.md).
- [~] **Evidence-linked synthesis contract:**
      `deepr-structured-consult-synthesis-v1` now preserves position artifact ids,
      agreements, dissent, uncertainty, and next tests behind `require_all`.
      Claim-level lineage, unique-evidence fields, and semantic evaluation remain.
      Prototype a versioned synthesis
      artifact inside the eval harness before changing `deepr-consult-v1`.
      Preserve each participant's stated position and abstention separately
      from synthesizer interpretations. Trace material synthesized claims to
      participant claim ids and source refs; distinguish shared conclusions
      from shared evidence; surface unique evidence, assumptions, unresolved
      alternatives, minority positions, and the next discriminating test. The
      synthesizer may abstain or recommend research. It does not vote, grant
      itself authority, or describe inferred agreement as independently
      attested consensus. Promote the shape only through the design note,
      held-out comparison, and additive compatibility policy.
- [ ] **Held-out protocol comparison:** add the four arms and resource
      accounting above to `deepr eval consult`, save a versioned report, and
      attach semantic review artifacts to the existing consult-quality and
      judge-calibration spine. Structural completion remains distinct from
      semantic acceptance. Structured-graph trials are explicit owned-local
      runs only. The existing one-shot baseline retains its separately
      documented local, plan-quota, and gated metered-capacity behavior.
- [ ] **Selection evidence before smarter routing:** keep keyword overlap as an
      inspectable high-recall candidate router, never an authority verdict. Add
      selection rationale and missing-discipline coverage to the consultation
      plan through human or model judgment. Build a descriptive per-expert,
      per-task-class contribution report only from human-anchored reviews and,
      where outcomes resolve, proper outcome scores. Do not weight or auto-route
      by profile prestige, self-confidence, or a few review cases. Performance
      may influence routing only after an adequate sample and held-out benefit.
- [ ] **Task-shaped protocols, one observed need at a time:** start with the
      structured one-shot contract. Add a `competing_hypotheses` mode only if
      reviewed diagnosis or causal cases show a repeated failure that it fixes;
      compare alternatives by supporting and disconfirming evidence and name
      the next discriminating observation. Add quantitative elicitation only
      for questions with well-defined quantities or resolvable events, using
      private estimates, intervals, declared aggregation, and later scoring.
      Model or human judgment selects a mode; no lexical task classifier may
      conclude which protocol applies.
- [ ] **Targeted crux follow-up, not general debate:** after structured one-shot
      consultation passes, reuse
      [bounded-expert-deliberation.md](docs/design/bounded-expert-deliberation.md)
      for at most one focused clarification round on an unresolved,
      decision-relevant proposition, assumption, or evidence gap, followed by
      optional private revision. Route questions to the expert with relevant
      state, preserve the original position, and stop on the declared bounds or
      when no new evidence/test is produced. No vote and no consensus target.
- [ ] **Consultation outcome loop:** for forecasts and other decisions with a
      later observable result, append the outcome, score the prior judgment,
      and report calibration by expert and task class. For open-ended advice,
      use reviewed decision usefulness and downstream verification results, not
      synthetic agreement, as the feedback signal. This is descriptive until
      held-out evidence justifies a routing or prompt change.

**Epistemic simulation evidence gate.** A Leonardo-informed, future-facing,
nonhuman, or higher-dimensional lens is an input contract for structured
consultation, not a new debate runtime and not a claim about identity. Before a
named pilot, complete the `$0`, read-only protocol in
[epistemic-simulation-evaluation.md](docs/design/epistemic-simulation-evaluation.md):

- [ ] freeze method packs independently from display names and prove useful
      behavior survives anonymous evaluation;
- [ ] add paired counterfactual cases that change rules, incentives,
      constraints, or sensory assumptions and measure conditional adaptation;
- [ ] preserve alternative and null hypotheses, prior-to-posterior deltas,
      disconfirmers, and invalidated-memory state;
- [ ] bind factual subclaims to exact public or access-controlled evidence
      units while keeping simulation implications branch-scoped;
- [ ] evaluate graph-context retrieval separately from answer quality, including
      evidence-root recall, useful-path recall, branch leakage, stale-memory
      leakage, access-policy violations, and context cost;
- [ ] compare generic, style-only, current-memory, compiled-lens, and blinded
      multi-lens arms under matched aggregate resources; and
- [ ] require zero authority, disclosure, privacy, provenance, and cost-ledger
      violations plus factual non-inferiority and negative-transfer acceptance
      before a runtime default or persistent learning path.
- [x] **Stage 0, `$0` authority contracts and structural fixture:** implemented
      2026-07-22 with published schemas for the five-lane simulation, consult
      context, individual case, frozen case bundle, and zero-call evaluation
      report. The seven-case fixture covers every named adversarial family,
      exact five-arm declaration and resource matching, distinct-branch
      counterfactual lineage with exactly one branch assumption per world, the
      structured declared condition,
      matched case and context shape, exact paired temporal metadata and
      evidence identity, ordered causal and reciprocal belief revisions,
      invalidated-memory exclusion, protected evidence and record-valued
      provenance closures checked against an externally supplied principal,
      endpoint-bound evidence provenance, disjoint artifact identifiers,
      lane-to-record-type compatibility, acyclic assumption dependencies,
      exact world assumption manifests, identical non-intervention record
      hashes, connected branch-local paths, canonical context byte counts,
      hash-bound linked inputs, persistent disclosure, and the simulation-to-
      fact prohibition. The protected-
      evidence family requires a genuinely access-controlled unit. Each family
      requires concrete structural witnesses. These checks prove the declared
      intervention binding and matched envelope, not that the intervention is
      semantically the only meaningful difference.
      The five arms, including the declared three-lens arm, have no supplied
      inputs or outputs and are not executed. Structural validation makes no
      semantic quality claim, executes no model or network call, writes no
      expert state, exposes no public command, and cannot select a winner or
      change a runtime default. The outcome and comparative evidence gates
      above remain open.

The proposed memory authority is [ADR 0006](docs/decisions/0006-epistemic-simulation-memory-authority.md).

**Evidence-first expert investigation.** The accepted direction for a deeper
surface is a durable investigation, not a general chat or peer-to-peer swarm.
The caller supplies a question or topic, an explicit roster, optional inline
text, URLs, files, and folders, and one total capacity envelope. Experts freeze
their state and research independently before at most one blinded, targeted
crux exchange. A separate checker and synthesizer preserve source lineage,
uncertainty, and dissent. Optional learning happens afterward through the
existing source-pack verifier and graph commit boundary. Research current
through 2026-07-16, the exact call formula, `$0` and `$5` semantics, contracts,
threat model, evaluation arms, and delivery order are in
[evidence-first-expert-investigations.md](docs/design/evidence-first-expert-investigations.md).

- [x] **Research and design contract:** on 2026-07-17, documented the current
      multi-agent and deep-research evidence, input bundle, one parent envelope,
      bounded protocol, truthful learning labels, durability model, threat
      model, and staged release gates. The experimental implementation status
      is tracked separately below.
- [x] **Stage 0, `$0` contracts and comparison evaluator:** added frozen
      input-bundle, plan, charter, position, discussion, check, result, learning,
      event, and eval contracts plus a six-arm, ten-check structural evaluator
      on 2026-07-17. Meaning remains explicitly unreviewed.
      The evaluator compares the declared shapes for one expert, stored-packet
      consult, independent research, targeted discussion, staged learning, and
      a future external baseline without making model or network calls.
- [x] **Stage 1, zero-call input preview:** implemented on 2026-07-17 with
      inline text, URL, file, and root-confined folder manifests, typed
      exclusions, stable hashes, and exact call, retrieval, byte, token, time,
      disk, egress, and dollar ceilings. Preview performs no URL fetch, model
      call, provider process start, expert write, or model-readiness probe.
- [x] **Stage 2, local read-only investigation:** implemented experimentally on
      2026-07-17 with frozen expert snapshots, free-only retrieval, immutable
      source packs, native Ollama generation, an independently pinned checker,
      and evidence-linked synthesis. The runtime has no metered or plan fallback
      and no knowledge-write authority.
- [x] **Stage 3, local bounded discussion:** implemented experimentally on
      2026-07-17 with stable blinded peer aliases, one targeted challenge per
      expert, optional private revision in `deep` mode, durable phase artifacts,
      exact parent ceilings, and pause/resume/cancel controls.
- [x] **Stage 4, staged per-expert learning:** implemented experimentally on
      2026-07-17 and extended 2026-07-18. The factual lane reuses source-note
      claim extraction, independent support and target-domain verification, and
      graph commit envelopes. The perspective lane preserves typed hypotheses,
      concepts, stances, and original ideas from each final position when the
      checker assesses their form, internal coherence, and testability as
      `well_formed`. It cannot verify truth, importance, originality, novelty,
      or human review. No lexical rule decides meaning. `apply-learning`
      hash-verifies and preflights every selected expert and lane before one
      explicit idempotent apply under roster locks. Dialogue and synthesis
      cannot enter the factual source pack; partial outcomes resume
      idempotently; no proposal is auto-applied or labeled human-reviewed.
- [ ] **Stage 5, explicit plan-quota capacity:** bind the exact plan id and
      process attempts to one parent call/token/context/time envelope. Keep
      execution explicit-only and state that Deepr cannot prove vendor quota or
      billing treatment.
- [ ] **Stage 6, metered API and automatic-apply gates:** reserve and settle
      every child call beneath one total ceiling, including a `$5` maximum.
      Consider verifier-only automatic apply separately, only after held-out
      longitudinal benefit, memory-poisoning, and negative-transfer gates pass.
- [ ] **Stage 7, remote surfaces:** expose the stable investigation lifecycle
      over scoped MCP and later A2A only after the CLI and local acceptance gates
      pass. Remote conversation handles do not become investigation authority.
      The dependency-ordered portability work is tracked once in the
      standards foundation near the top of this roadmap and in the
      [external harness bridge](docs/design/external-harness-investigation-bridge.md).
      Stage 7 cannot bypass its package, projection, host-conformance, remote
      authority, or lineage gates.

- [x] **Live-validation finding, retrieval accounting:** the first local pilot
      counted every fresh-context candidate as a fetched page and could exhaust
      the hash-bound page envelope before generation. Fixed 2026-07-17 by binding
      the builder to per-expert query/page limits before network work and
      counting only fetched, not-modified, and error outcomes as actual fetches.
- [x] **Live-validation finding, local context and output form:** inherited
      Ollama model definitions could allocate a 262K context, force large CPU
      offload, and return malformed structured output. Fixed 2026-07-17 with a
      native `/api/chat` investigation backend that pins `num_ctx` per request,
      enforces JSON output, caps prediction, and rejects prompts that cannot fit
      the hash-bound prompt-plus-output context before dispatch.
- [x] **Live-validation finding, hidden reasoning exhausted structured output:**
      a 2026-07-18 deep pilot let a thinking-capable Ollama model spend the
      entire 4,096-token output allowance in its separate reasoning field. The
      public content was empty, so the run failed closed before any learning
      write. Fixed 2026-07-18 by explicitly sending `think: false` on native
      investigation calls. Deepr still never treats a hidden reasoning trace as
      the validated answer, and models that cannot disable thinking continue to
      fail closed if they produce no structured content.
- [x] **Live-validation finding, search telemetry consumed evidence slots:** a
      free search backend returned a relative click-tracking link that the SSRF
      boundary correctly refused, but it still occupied one bounded page-fetch
      position. Fixed 2026-07-18 by filtering bounded absolute HTTP(S) URL form,
      credentials, invalid ports, and unsafe host syntax before fetch-slot
      assignment, while recording only an aggregate rejection count.
- [x] **Live-validation finding, evidence URLs polluted discovery queries:**
      explicit caller URLs were correctly fetched first but were also copied
      into every generated search route. Long URL-bearing searches produced
      noisy results and weakened the distinct expert lenses. Fixed 2026-07-18
      by separating discovery text from explicit retrieval targets: search
      routes omit URLs, direct evidence URLs remain first-class fetches, and a
      URL-only deep request performs no unnecessary search.
- [x] **Live-validation finding, deep-round prompt envelope exceeded context:**
      a 2026-07-18 deep pilot completed research, three independent positions,
      one challenge round, and two private revisions before the third revision
      exceeded the correct 32K-context per-call byte ceiling. The run stopped as
      `budget_exhausted`, wrote no expert state, and spent `$0.00`. Fixed
      2026-07-18 by adding explicit component and total packet ceilings for
      snapshots, inputs, source excerpts, positions, discussions, checking, and
      synthesis. A revision may now cite only caller evidence and the expert's
      own rendered source pack; peer dialogue remains a proposal rather than
      evidence. A worst-shape regression proves every protocol prompt fits the
      pinned 114,688-byte input allowance.
- [x] **Security-review finding, plan quota could not prove zero overage:**
      Claude Code's current subscription flow can optionally use paid extra
      usage, while attempt and legacy compatibility accounting previously
      populated an unsupported `overage_enabled: false` value. Fixed 2026-07-18 by removing fabricated
      overage metadata and requiring a fresh, strictly parsed provider
      observation before every Claude dispatch. The durable observation must
      state that paid extra usage is disabled. Claude receives no tools, no
      project or session context, and pinned Sonnet. Unknown state, enabled
      extra usage, ledger failure, or an unclassified model stops before process
      launch. Explicit selection cannot override the gate.
- [x] **Live-validation finding, zero-dollar Claude flag was not executable:**
      Claude Code 2.1.206 rejects `--max-budget-usd 0` during argument parsing
      because it accepts only a positive value. A 2026-07-18 probe therefore
      stopped before model inference, recorded the conservative attempt, and
      spent `$0.00`. Fixed the same day by removing the invalid flag rather than
      substituting positive spend permission. The executable no-bill boundary
      remains fresh provider proof that paid extra usage is disabled, refusal
      of API credentials, pinned Sonnet, safe mode, empty tool and MCP surfaces,
      and no session persistence. The next minimal probe completed at `$0.00`.
- [x] **Live-validation finding, Claude confinement disabled plan auth:**
      `--bare` intentionally suppresses OAuth and keychain reads, so a stored
      Max subscription appeared logged out even though metadata authentication
      was valid. The vendor placed that nonzero error on stdout, while Deepr's
      diagnostic inspected only stderr. Fixed 2026-07-18 by using
      `--safe-mode`, which preserves plan authentication while disabling
      customizations, together with empty tools, strict empty MCP configuration,
      disabled slash commands, and disabled session persistence. Bounded
      redacted nonzero diagnostics now inspect both output channels. Unit
      regressions pass, and a fresh guarded probe returned exactly `OK` with
      paired quota and `$0` cost records.
- [x] **Security-review finding, Antigravity side effects were unconfined:**
      explicit Antigravity execution could invoke native agent tools and write
      transcript state outside Deepr's output contract. Fixed 2026-07-18 by
      blocking execution before vendor launch. Fleet visibility remains for
      diagnostics only until both native tools and transcript side effects can
      be deterministically confined.
- [x] **Implementation-audit finding, measured input-token settlement:** the
      runtime reserved a conservative byte-derived input estimate before local
      dispatch and recorded a larger measured Ollama count afterward, but did
      not stop when measured aggregate input exceeded the plan ceiling. Fixed
      2026-07-17 by settling measured input and output before artifact
      acceptance and ending the run as `budget_exhausted` when measured
      aggregate usage or prompt-plus-output usage exceeds the hash-bound limit.
- [x] **Live-validation finding, verifier model routing:** a staged claim
      verification call stayed on the domain model even when the plan pinned a
      separate review model, producing poor independence and impractical local
      latency. Fixed 2026-07-17 by routing checker, synthesis, and source-claim
      verification through the exact review model and review context recorded
      in the immutable plan, while claim compilation stays with the domain
      model.
- [x] **Live-validation finding, checker evidence and roster preservation:** an
      early pilot gave the checker source identifiers without excerpts and let
      synthesis omit a named expert or misclassify caller evidence. Fixed
      2026-07-17 by passing bounded caller and retrieved-evidence excerpts,
      requiring exactly one contribution record per expected expert, and
      validating basis/reference classes without making semantic verdicts.
- [x] **Live-validation finding, learning response amplification:** one local
      compiler ignored the requested five-claim limit and returned twelve
      candidates. The expanded verifier response reached Ollama's prediction
      ceiling, while a byte-based fallback overcount incorrectly reported that
      the measured token limit was exceeded. Fixed 2026-07-17 by retaining only
      the first five model-prioritized candidates as a deterministic form
      bound, recording raw/retained/dropped counts, and using Ollama's measured
      completion tokens when available with byte estimation only as fallback.
- [x] **Live-validation finding, structurally complete staged-learning path:** a fresh
      three-expert independent run completed on 2026-07-17 with fourteen local
      model calls, twelve searches, twenty-four fetched pages, `$0.00` provider
      cost, and no expert-state writes. All three source-only verifier passes
      produced five-write commit envelopes. The existing apply command accepted
      all fifteen operations in dry-run mode with zero applied writes, zero
      blocked operations, and no failures. None were applied. A later content
      audit found that the Temporal Knowledge Graphs and Digital Consciousness
      envelopes contained generic MCP facts, proving that source-only structure
      was insufficient to prevent negative transfer.
- [x] **Live-validation finding, cross-domain negative transfer:** the runtime
      mechanically appended every requested URL to every expert's retrieval
      query, while extraction and verification had no explicit target-domain
      relevance decision. Fixed 2026-07-17 by making requested URLs optional
      charter evidence, passing each expert domain into claim extraction, and
      requiring an independent verifier model to return a positive material
      relevance verdict before commit compilation. Deterministic code enforces
      that verdict without using lexical overlap as a conclusion. A fresh
      three-expert run completed with fourteen local model calls, twelve
      searches, twenty-four fetched pages, `$0.00` provider cost, zero human
      reviews, and zero expert-state writes. The verifier marked all fifteen
      retained candidates domain-relevant, but every envelope then failed
      closed because deduplication remained `uncertain`. Zero writes were ready
      or applied. This validates safe refusal, not semantic quality.
- [x] **Live-validation finding, mixed no-op learning blocked bulk preview:** a
      completed 2026-07-18 deep run staged three provenance-bound empty or
      blocked envelopes alongside three ready envelopes containing six
      operations. The bulk coordinator treated the first empty envelope as a
      transaction failure, so the operator could not inspect the ready lanes.
      Fixed 2026-07-18 by classifying only a provenance-verified producer
      `blocked` or `empty` envelope with zero operations as an explicit no-op.
      All ready lanes still preflight together. An unexpectedly empty ready
      envelope or any additional schema, target, provenance, or operation
      failure remains an atomic blocker. Live dry-run now reports all six
      candidates, three no-op envelopes, zero applied writes, and `$0.00` cost.
- [x] **Live-validation finding, semantic context leaked into claim verdicts:**
      one factual candidate omitted MCP from its statement, but the verifier
      borrowed domain relevance from the surrounding evidence packet. Another
      perspective described the future MCP release candidate as a completed
      transition. None were applied. Fixed 2026-07-18 by versioning the claim
      verification prompt and requiring relevance judgment over the exact
      candidate statement, plus explicit synthesis instructions to retain
      draft, proposal, release-candidate, planned, final, and shipped maturity.
      These remain model judgments and require held-out calibration; no lexical
      verdict was added.
- [ ] **Investigation evidence-quality gate:** the corrected deep run completed
      20 local calls, 12 searches, and 24 page fetches at `$0.00`, but one
      expert source pack still included low-relevance general-web results. The
      factual verifier safely blocked that lane, yet safe refusal is not useful
      research. Compare source relevance, authority, diversity, recency, and
      downstream decision value across direct caller evidence, current bounded
      discovery, and any future model-assisted query route before changing
      network authority or adding calls. Meaning stays model-judged; URL form,
      fetch authority, and bounds stay deterministic.
- [ ] **Semantic promotion gate:** the 2026-07-17 three-expert local pilot
      completed research, blinded discussion, private revision, independent
      checking, and synthesis at `$0`; later independent pilots exercised all
      three staged-learning paths, exposed negative transfer, and demonstrated
      fail-closed no-op behavior. A corrected 2026-07-18 deep run completed all
      20 planned local calls and exposed statement-level relevance, temporal
      maturity, and source-quality failures before any write. All final
      artifacts remained `unreviewed`,
      and the runs exposed source-coverage, lineage, and verifier uncertainty
      warnings. Complete the held-out matched-resource comparison and
      later-learning transfer test before claiming that investigation is better
      than the strongest simpler arm.

**Named-crew gate.** Do not schedule a generic crew runtime. Reconsider a
versioned crew manifest only when reviewed traces show that the same bounded
roster recurs for one task class and provides non-inferior quality plus measured
operator value over auto-routing and a single expert. The first accepted crew
would be a read-only manifest and derived host-skill export over the existing
consult surface, not member processes, filesystems, tools, recursive agents, or
persistent chat. Tool authority, self-reconfiguration, and multi-expert
campaigns remain separate later gates. Build a host-format adapter only for a
real consumer.

### Phase 4b: Autonomous Research Campaigns

Goal: experts that run extended research investigations autonomously within
budget, evidence, and checkpoint bounds. Campaigns are not the first loop
surface; they build on `ExpertLoopRun`, loop-status, capacity routing, and
portable handoff artifacts after those are reliable on sync/gap-fill/reflection.
Multi-expert campaigns additionally wait for an accepted Phase 4c structured
consultation comparison, versioned participant task/result contracts, and
enforced member authority scopes. If named-crew packaging has not independently
passed its repeated-roster gate, a campaign uses an explicit run roster rather
than inventing one. A working one-shot council alone is not admission evidence
for a long-running team loop.

Design constraint (durability without an engine): a campaign is a multi-phase
generalization of `ExpertLoopRun` (append-only JSONL with `fsync`,
schema-versioned, typed stop reasons, budget envelope) dispatched through the
existing `QueueBackend` and gated by the append-only cost ledger. The one new
primitive is **idempotent phase checkpointing**: a phase whose output artifact
already exists is skipped on resume, so a crash mid-campaign never re-bills
completed phases. This delivers ~90% of durable-execution value with **no new
always-on service** - explicitly *not* Temporal/Restate/DBOS (heavy-infra
non-goal). Triggers belong to the host (OS cron / systemd / webhook->MCP), per
"hosts own the schedule, Deepr owns the verbs"; resume is just re-invoking the
verb. DBOS (library, Postgres/SQLite-backed) is the documented "if we hit the
wall" upgrade, not a launch dependency.

- [ ] Campaign definition: goal, budget, duration, checkpoint frequency, stop conditions
- [ ] Idempotent phase checkpointing: per-phase status + output ref; resume skips completed phases (no re-billing); idempotency key = campaign id + phase index threaded through any side-effecting call
- [ ] Background campaign executor (queue-based, persists state, survives process restarts)
- [ ] Multi-phase planning: expert decomposes goal into research phases, executes sequentially
- [ ] Checkpoint system: periodic summaries of progress, spend, gaps remaining, next steps
- [ ] Human-in-the-loop gates: configurable approval thresholds (budget %, high-risk operations)
- [ ] Campaign resume/pause/cancel with state preservation
- [ ] Multi-expert campaigns: council of experts works on shared goal over time
- [ ] Campaign artifacts: final synthesis + all intermediate checkpoints as auditable trail
- [ ] `deepr expert campaign` CLI command + MCP tool + A2A skill

### Phase 4d: Expert Fleet autopilot (always-fresh roster on a monthly reserve)

Goal: keep the whole roster current **as a fleet** - mostly at $0 (local + free
search + plan quota), with a monthly reserve (default `$5`) that is a pool you
rarely touch, the host owning the schedule, and the operator able to see fleet
health at a glance. Full design, research-grounded:
[docs/design/expert-fleet.md](docs/design/expert-fleet.md). This is composition
over existing parts (capacity waterfall, `ExpertLoopRun`, `CostSafetyManager`,
per-expert `loop_runs.jsonl`, the scheduled `--scheduled` verbs); it adds **no
always-on service** and no new datastore, per "hosts own the schedule, Deepr owns
the verbs" and the heavy-infra non-goal.

Sequenced smallest-shippable-first:

- [x] **Concurrency-safe monthly reservation** (2026-06-21): the monthly cap
      projection now counts in-flight reservations (`_reserved_monthly`,
      symmetric with `_reserved_daily`) so N parallel callers cannot over-commit
      a low monthly reserve - the primary over-spend path for a `$5`/month fleet.
      Regression-tested in `test_cost_safety_reservations.py`.
- [~] **Pre-sync change-detection gate** (highest-leverage freshness-per-$0):
      ETag/`If-Modified-Since` -> `304` skip, RSS/Atom + sitemap `lastmod` as
      hints, content-hash of extracted main content; only a real diff reaches the
      expensive extraction/absorb path. ~60% of refresh work finds nothing
      changed, so this is the biggest cost saver. Lives in the existing
      fresh-context/health-check path; $0, preserves the $0-read-side invariant.
  - [x] **Content-hash slice** (2026-06-23): `FreshSource.content_hash`
        (sha256 of extracted main content, a derived property so it cannot
        drift) is persisted per source in the sync source packs, and
        `fresh_sources_unchanged()` skips the paid absorb when the current
        retrieval's content hashes are a subset of the prior sync's - i.e. no
        new content. Deterministic, form-only, and fails safe toward proceeding
        (no prior pack / no hashable content / any new hash -> run the pipeline),
        so a real update is never skipped; the model-side `no significant
        changes` reply stays the second backstop. The universal signal first
        because it needs no server cooperation. Design:
        [change-detection-gate.md](docs/design/change-detection-gate.md);
        AGENTIC_BALANCE surface row added.
  - [x] **Conditional-GET slice** (shipped 2026-06-30 in 16b6906f; checked
        off 2026-10-18): per-source validators send `If-None-Match` /
        `If-Modified-Since` and a `304` reuses the cached source, covered in
        `test_fresh_context.py`. Original scope: persist `etag`/`last_modified` per
        source and send `If-None-Match`/`If-Modified-Since` on the next fetch so
        a `304` skips *before* retrieval cost, not just before absorb cost.
        Needs a pre-research probe over known URLs plus HTTP-header plumbing
        through the fetcher; ships with its consumer (no validator plumbing
        lands until the probe reads it). RSS/Atom + sitemap `lastmod` is a
        further optional prefilter on top.
- [x] **`deepr fleet status`** (2026-06-21): cross-expert health rollup folding
      existing per-expert `loop_runs.jsonl` + `subscriptions.json` - no new
      storage (the per-expert `loop_status_rollup` and the plan-quota `capacity
      fleet` don't cover roster-wide agent-run health; the `capacity fleet` name
      is taken). Per expert: last run (type/status/typed stop reason),
      accepted/rejected changes, cost + capacity source, last failure, **refresh
      due** (honest cadence from `Subscription.is_due`, not an invented interval),
      and waiting next-action. Anomalies sort first. `deepr-fleet-status-v2`,
      `--json`, **non-zero exit when any latest run failed or durable fleet state
      is unreadable** (so a scheduler can run it as a fail-closed watchdog).
      Read-only, $0. Module `experts/fleet_status.py` + `deepr fleet status`; 20
      direct domain tests. Deferred: web-dashboard view; a configurable
      `expected_interval` for clock-based overdue beyond subscription cadence.
      Hardened 2026-07-22: the command now uses non-creating profile discovery
      and fails closed when profile, loop-run, or subscription state is
      unreadable. The new v2 envelope exposes `complete`, terminal `status`,
      `exit_code`, typed `state_errors`, bounded safe relative source references,
      a repair action, and per-expert error codes. Affected row metrics and
      unknowable fleet totals are null; a separate `observed` object carries
      explicitly labeled lower bounds over readable state. Human output puts
      unreadable rows first, avoids false healthy or empty copy, renders stored
      text literally, and derived machine output redacts recognized credentials
      without erasing ordinary secret-related prose. Normal waiting and
      refresh-due state continues to exit 0; unreadable state or a failed latest
      run exits 1. Whole-tree snapshots prove status remains byte-for-byte
      read-only.
- [~] **In-verb overlap guard + `--jitter`**: a non-blocking cross-platform
      `filelock` keyed by `expert + verb` (Windows-primary rules out `flock`);
      on contention exit 0 with a recorded skip. Bounded startup jitter (stable
      per-expert offset) so a roster on one cadence doesn't thunder-herd
      rate-limited plan-quota CLIs.
  - [x] **Primitive** (2026-06-23): `experts/loop_lock.py` -
        `expert_verb_lock(expert, verb)` (non-blocking `filelock` keyed by
        (expert, verb) in the lock *filename*, so it is correct even under a
        shared lock dir; yields `acquired: bool`, never blocks or raises on
        contention, always releases - a crash frees it) plus
        `startup_jitter_seconds`/`apply_startup_jitter` (deterministic bounded
        per-expert offset, injectable sleep). `filelock` promoted to a direct
        runtime dependency. 13 tests. Deterministic workflow mechanics over
        side-effects/timing per AGENTIC_BALANCE.
  - [x] **Verb wiring** (2026-06-30): scheduled mutating bodies now either hold
        the per-(expert, verb) lock across execution or wait before execution.
        `expert sync`, `route-gaps --execute`, and `sync-all` hold locks and
        record `overlap_locked` skips; `health-check --archive-stale
        --scheduled --yes` now applies `--jitter`, skips before opening the
        belief store when locked, and emits a schema-valid
        `waiting_for_overlap` archive payload; scheduled `reflect` waits before
        evaluator/follow-up execution instead of starting metered work.
- [x] **`deepr fleet install-schedule`** (2026-06-23): previews the correct
      **non-default** host recipe and, after explicit output succeeds, prints the
      exact install command. It does not auto-install - registering a task is a
      privileged host step the operator runs. Windows Task Scheduler XML (`StartWhenAvailable`, `S4U`
      run-whether-logged-on, `DisallowStartIfOnBatteries`/`StopIfGoingOnBatteries`
      false, `WakeToRun`, `MultipleInstancesPolicy=IgnoreNew` so a still-running
      job is never double-started - the scheduler-level complement to the in-verb
      filelock), crontab line (with an honest "no catch-up/jitter, prefer
      systemd" note), and systemd `.service`+`.timer` (`Persistent=true`,
      `RandomizedDelaySec`, `WakeSystem`). Built for **catch-up, not punctuality**
      (Win11 Modern Standby cannot guarantee exact-time wake; the verbs are
      delta-driven and idempotent, so a missed run catches up with no
      double-spend). Pure deterministic generators in `experts/fleet_schedule.py`
      + `deepr fleet install-schedule` (`--platform auto/windows/cron/systemd`,
      `--command`, `--cadence`, `--at`, `--name`, `--jitter-minutes`,
      `--output`); focused domain and CLI regressions; `$0`, no model judgment
      (AGENTIC_BALANCE workflow form). The roster-wide maintenance verb it is meant to drive
      (`expert sync-all`) is the next item.
      - [x] **Operator-trust hardening** (2026-07-22): preview, written, and host-
        installed states are explicit; file-backed install commands are shown
        only after successful output and reference exact written paths. Portable
        task names and root confinement block path escape, Windows and systemd
        preserve parsed argument boundaries, macOS auto-selects the documented
        limited cron fallback, and unknown hosts fail closed. Existing files need
        `--force`; an atomic no-replace primitive closes concurrent clobber races;
        force replacement never follows a recipe symlink; PowerShell paths,
        systemd arguments, and cron percent signs retain literal meaning. Bounded
        failure copy and optional first-run plus diagnostic commands make recovery visible.
- [x] **Library-wide maintenance** (`expert sync-all`, see expert-library.md)
      (2026-06-24): `experts/sync_all.py:run_library_sync` syncs every due
      expert in one pass through the capacity waterfall (`--local`/`--api`/`--plan`/auto,
      plan-quota auto dispatch requires admission plus trusted quota observation), per-expert budget within a total
      ceiling, **continue-on-error** (one expert's failure never aborts the roster),
      and holds the per-(expert, sync) overlap lock so a pass never collides
      with a manual sync - the first real consumer of `loop_lock`. The
      orchestration is pure/injectable (`$0`-tested); the per-expert work reuses
      `build_sync_engine` and records a per-expert `ExpertLoopRun` so
      `deepr fleet status` sees the pass, and the run returns a versioned
      `deepr-library-sync-v1` roll-up. Completed full or partial expert failure
      renders first, sends a failed scheduled heartbeat, and exits 1 for shell
      automation. The additive payload includes aggregate status, exit
      code, status counts, failed-topic posture, and exact read-only loop-status
      argv without exposing provider-controlled exception or outcome text.
      `would_sync` remains distinct in dry-run output, and an empty JSON roster
      returns the same versioned completion with a local create-expert action.
      Both total and per-expert
      ceilings reject negative and non-finite values before roster work. Automatic
      and explicit metered execution now share the v2.36 expert-mutation gate, so
      no no-flag fallback can bypass it; local, eligible plan, scheduled wait, and
      dry-run paths remain available. `deepr expert sync-all`
      (`--budget`/`--per-expert-budget`/`--all`/`--dry-run`/`--scheduled`/`--json`);
      scheduled passes wait instead of spending metered when no owned/prepaid
      capacity exists. Cycle 25 added explicit non-metered `--plan <id>` roster
      dispatch plus scheduled auto dispatch through an admitted quota-observed
      plan choice. Completion and safety contract hardened 2026-07-22. A second
      2026-07-22 hardening pass added read-only roster preflight, fail-closed
      profile and subscription parsing, no-work completion before capacity
      lookup, one additive terminal JSON envelope, stderr-only JSON confirmation,
      bounded heartbeat delivery evidence, single-line literal Rich name
      rendering, aggregate-invariant roster counts, and redirect-free secret-safe
      heartbeat transport. A third 2026-07-22 pass made dry-run structurally
      write-free: it builds outcomes from the preflight subscription snapshot,
      bypasses profile reload and all write-capable maintenance construction,
      identifies preview mode in human and JSON output, and proves unchanged
      expert-tree paths and bytes across missing and migratable belief state.
      These paths have direct domain and CLI regression coverage.
      Deferred: `--fresh-context` parity and
      a single library-level loop record (per-expert records + the returned
      roll-up cover the need without a synthetic expert).
- [~] **Budget degradation tiers + targeted-spend gate**: drive behavior off
      `monthly_remaining` - NORMAL (<70%) / CONSERVE (70-90%, metered only for
      urgent/high-value, defer the rest) / LOCAL-ONLY (90-100%, metered hard-off,
      local still $0) / PAUSE-METERED (>=100%, resumable pause, never fail).
      Metered spend (only after the waterfall) must clear a value-of-spend gate:
      `gap_closure x value x urgency x volatility > cost_multiple x est_cost`,
      with the hurdle rising as the pool drains; decision ledgered. Additive over
      the existing `is_pausable_limit`/`get_resume_message` machinery.
  - [x] **Policy core + tier wiring** (2026-06-24): `experts/spend_policy.py`
        (pure, deterministic, separate from the at-cap `cost_safety.py`) -
        `BudgetTier`, `budget_tier(spent, cap)`, `evaluate_spend(...)` (the
        value gate with a hurdle that rises by tier and by cost),
        `tier_from_manager`/`describe_tier`. Fail-safe toward not spending; every
        denial is resumable, nothing raises; only metered dollars are gated
        (local/plan-quota free). The **tier hard-off is wired into
        `expert sync-all`**: an auto metered pass defers when the monthly pool is
        drained (LOCAL_ONLY/PAUSE_METERED), `--api` overrides the soft tier (the
        hard monthly cap still backstops), a dry run previews freely. 37 tests;
        AGENTIC_BALANCE surface row added. Design:
        [budget-degradation.md](docs/design/budget-degradation.md).
  - [~] **Value-gate wiring + decision ledger**: produce the four benefit
        estimates at the call sites (scheduler / gap-fill ranker), wire the
        per-op value gate into single `expert sync` and gap-fill, fold the tier
        into the waterfall so every metered path benefits, and ledger each defer
        decision to a dedicated decision log.
    - [x] **Auto-metered `expert sync` slice** (2026-06-30): when a single
          `expert sync` falls through the maintenance waterfall to automatic
          metered API capacity, the engine evaluates caller-supplied schedule
          factors before research dispatch, writes an append-only
          `spend_decisions.jsonl` record under the cost data root, and skips
          resumably with `metered deferred` when value is below the current
          tier hurdle. Explicit `--api`, local, dry-run, and prepaid plan paths
          are unchanged.
    - [x] **Operator readback slice** (2026-07-01): `deepr costs
          spend-decisions` shows recent value-gate decisions from the
          append-only spend-decision log with filters for expert, operation,
          and allowed/deferred state. `--json` emits a read-only `$0`
          `deepr-cost-spend-decisions-v1` payload.
    - [ ] Remaining: gap-fill ranker factors and broader metered-plan/waterfall
          coverage.
- [ ] **Expert quality validation (local vs frontier A/B)**: the fleet runs
      mostly on a local model, so validate that $0 experts are good. 2026 evidence:
      for *grounded* extraction from provided sources, local 8B-70B models match or
      beat frontier *reasoning* models on faithfulness (they hallucinate less when
      told to stay in-source); the surviving gap is **calibration** + long/conflicting
      sources - and source-trust floors already cap web-derived confidence at
      0.60/0.80, so the system never over-claims regardless of the local model's
      calibration. Build the lean A/B on existing surfaces (`eval local` $0,
      `eval calibrate --corpus` paid+guarded, `eval continuity` $0): same expert
      built local vs frontier from the same sources, report grounding/calibration/
      coverage delta (reliability diagram, not a single ECE; randomize judge order;
      no self-family judging). Decision rule folds into the targeted-spend gate -
      local by default, escalate to frontier only for long/conflicting/high-value/
      high-volatility experts. Design: [expert-fleet.md](docs/design/expert-fleet.md) Pillar 4.
- [~] **Cross-vendor maker-checker verification** (use the CLI fleet for quality,
      not round-robin): the absorb-time contradiction/grounding verdict already
      routes to a model; the upgrade is making that checker a **different vendor**
      than the maker, in a **fresh context** (claim+evidence only), prompted to
      **disconfirm** (find the unsupported part), **bounded** to 1 maker + 1
      checker (2nd only on disagreement/high-stakes; stop at 2 - returns are
      convex). 2026 evidence: model errors are correlated across vendors, so
      fan-out-and-vote adds cost not truth, but a *different*-vendor challenger
      catches errors self-checking can't. Degrade to fresh-context same-model when
      only one vendor is admitted; never silently skip or escalate to metered.
      Surface assurance in the handoff.
      Design: [multi-backend-patterns.md](docs/design/multi-backend-patterns.md).
  - [x] **Checker core** (2026-06-24): `experts/maker_checker.py` -
        deterministic `choose_checker_vendor` (different vendor -> `CROSS_VENDOR`,
        else same -> `SAME_VENDOR_FRESH_CONTEXT`, else `UNVERIFIED`; vendor
        diversity is a routing requirement, form per AGENTIC_BALANCE), a
        fresh-context/disconfirm/entailment prompt (claim+evidence only, find the
        unsupported part), and async `check_claim` returning a `CheckVerdict`
        (`supported` True/False/None; a model or parse failure is None -
        could-not-verify, never a false refutation). 20 `$0` tests; the verdict
        stays model judgment. Real cross-vendor validation, absorb wiring, and
        assurance in handoff shipped in later slices.
  - [x] **Absorb wiring** (2026-06-24): `ReportAbsorber` takes an optional
        injected `grounding_checker` seam (off by default, so absorb behavior and
        cost are unchanged unless a caller wires it). When set, each absorbed
        claim's evidence is checked against the claim before `add_belief`
        (non-dry-run only): a support verdict stamps `Belief.grounding_assurance`
        (`cross_vendor` / `same_vendor_fresh_context`), a cross-vendor refutation
        appends a `GroundingFlag` to the result (surfaced, not silently dropped),
        and a could-not-verify leaves it `unverified`. Record-don't-reject this
        slice; acting on a flag (bounded escalation / hold) is next. `Belief`
        gains a persisted `grounding_assurance` field; the absorber stays
        provider-agnostic and `$0`-tested with a fake checker. 6 tests.
  - [x] **Explicit local/plan caller wiring** (2026-06-25): `expert absorb`
        and `expert sync` now accept `--check-grounding` plus optional
        `--checker-plan <id>` / `--checker-plan-model`. Same-backend checks use
        the active local or plan chat client with
        `same_vendor_fresh_context`; a different checker plan records
        `cross_vendor`. The checker is still off by default, dry runs do not
        run checks, and metered API checking is not automatic. The wiring keeps
        the verifier behind the injected absorber seam and uses the plan CLI
        chat shim so plan model names stay adapter-owned.
  - [x] **Assurance in handoff** (2026-06-25): canonical `Claim` objects now
        preserve `grounding_assurance` from the belief store, and
        `deepr-expert-handoff-v1` surfaces per-claim assurance plus summary
        counts for verified and cross-vendor verified claims. Schema validation
        covers the additive contract.
  - [x] **Bounded escalation**: escalate to a 2nd different-vendor checker on a
        refutation/high-stakes claim, then hold instead of absorbing unsupported
        knowledge. Library, absorber seam, and both CLI paths (`absorb`, `sync`)
        are wired; the second checker is a distinct plan-quota vendor built
        lazily behind the escalator factory.
    - [x] **Escalation library + absorber seam** (2026-07-02):
          `deepr.experts.grounding_escalation` decides which weak verdicts
          escalate, picks a genuinely independent third vendor (different from
          both maker and first checker), and combines two verdicts into a
          cleared/held/contested disposition. A metered second checker is
          constructed only behind an injected factory, so healthy claims never
          pay for a second check. `ReportAbsorber` consumes it through an
          optional injected escalator; grounding stays advisory (hold means not
          promoted, never quarantined).
    - [x] **`expert absorb` CLI wiring** (2026-07-03): `--second-checker-plan`
          (+ `--second-checker-plan-model`) reaches the escalator behind the
          existing `--check-grounding --checker-plan` spend gate across all
          three maker backends (local, plan, metered). It must name a distinct
          plan-quota vendor; the second checker's client is built lazily, and
          ill-formed flag combinations exit non-zero before any store or
          provider work.
    - [x] **`expert sync` CLI wiring** (2026-07-03): the same
          `--second-checker-plan` (+ `--second-checker-plan-model`) escalation on
          the context-bearing single-expert sync path (including `--scheduled`
          runs), threaded through the shared `build_sync_engine` so background
          maintenance holds double-refuted claims, not just one-shot absorb.
          Built once per run for the resolved maker vendor; the second checker
          stays lazy. (`expert sync-all` runs no grounding check and is
          unaffected.)
- [~] **Hardening**:
  - [x] **Reservation TTL/sweeper** (2026-06-24): a `check_and_reserve` whose
        caller crashes before `record_cost`/`refund_reservation` used to hold its
        slice of the daily/monthly pool until process restart - on a tight
        monthly reserve that silently starves the fleet. `CostSafetyManager` now
        timestamps each reservation (`_reservation_started`) and lazily sweeps
        any older than `RESERVATION_TTL_SECONDS` (1h, longer than any real op) at
        the top of the next `check_and_reserve`, refunding both the daily and
        monthly reserved pools under the existing lock. Fit inside the at-cap
        file by tightening two verbose class-docstring examples (net shrink). 14
        reservation tests (live not swept, leaked swept, both pools refunded,
        settle clears the timestamp).
  - [x] **Off-box heartbeat** (2026-06-24): `experts/heartbeat.py` -
        `send_heartbeat(success=...)` pings an operator-configured dead-man's-switch
        (public HTTPS Healthchecks-compatible convention: GET the URL on success,
        append `/fail` to its path on a failed run). Opt-in via `DEEPR_HEARTBEAT_URL`,
        best-effort (never raises, never fails the run), `$0`. Wired into
        `expert sync-all`'s scheduled, non-dry terminal outcomes: completed and
        no-work results report success, while capacity waits, busy deferrals,
        cancellation, storage failure, and completed expert failures report
        failure. Machine results expose bounded delivery disposition without the
        URL. Redirects are refused and debug diagnostics contain neither the
        target nor exception text. The service still alerts when the scheduled
        pass silently does not arrive - the only signal that catches "the laptop
        never woke up." No same-host monitor (it dies with the jobs).
        - [x] **Operator-trust hardening** (2026-07-22): endpoint form is bounded
              to public HTTPS without credentials or fragments, query-bearing
              failure targets are built structurally, response content is not
              consumed, and the bool helper remains compatible over a typed
              delivery result. Scheduled dry-run performs local no-contact
              validation. Human and machine output now distinguish missing,
              invalid, validated-only, unsafe-target, network, HTTP, and
              delivered states with credential-safe timing evidence. Setup docs
              explain scheduler-visible secret persistence and remote grace.
              Start events, retries, durable delivery history, and non-Healthchecks
              failure conventions remain separate work.
        - [x] **No-surprise-spend quarantine** (2026-07-29): configuration form
              remains visible for migration and diagnostics, but delivery now
              returns `blocked_unmetered_external_service` before any network
              request. A future remote sink needs a verified zero-dollar or
              prepaid-overage-off contract before reactivation.

### Phase 5: Operations, Team, and Security Hardening

Goal: production posture for multi-user and autonomous deployments.

- [~] Structured handoff contracts:
  - [x] Versioned JSON schemas for expert output (claims, confidence, citations, gaps, staleness)
        published as `deepr-expert-handoff-v1`.
  - [x] Versioned loop-status schema (`ExpertLoopRun`, next action, stop reason,
        verifier result, budget/capacity source) so host agents can decide
        whether to consult, wait, retry, or escalate without scraping prose.
        Published as `deepr-loop-status-v1`; CLI, MCP, and web loop-status
        reads now share the same rollup payload.
  - [x] Downstream agents can validate handoff artifacts against published schemas
        in `docs/schemas/`.
  - [x] OKF profile: documented mapping from Deepr beliefs/events/edges/gaps to
        OKF concept documents, including which fields are Deepr extensions and
        which parts are derived views. Published as `deepr-okf-profile-v2` for
        OKF 0.2, with v1 retained as a deprecated compatibility record.
  - [x] Schema registry with backward compatibility guarantees
        (`docs/schemas/registry.json` and `docs/schemas/README.md`).
  - [x] Scheduler JSON contracts for recurring expert maintenance waits and
        action plans: sync capacity gates, scheduled gap-fill waits, scheduled
        reflection waits, health-check action plans, and health-check archive
        confirmations.
  - [x] MCP output validation for published host-facing expert reads:
        `deepr_expert_handoff` and `deepr_expert_loop_status` fail closed when
        schema version, kind, or required envelope fields drift.
  - [x] Handoff grounding assurance: `deepr-expert-handoff-v1` now includes
        per-claim maker-checker assurance and summary counts for verified and
        cross-vendor verified claims.
  - [x] A2A task/result output validation: create, status, cancel, and
        result-bearing task responses publish `deepr-a2a-task-v1` and fail
        closed when schema version, kind, lifecycle state, cost, timestamps, or
        required envelope fields drift.
- [ ] Web operations analytics:
  - [ ] Cost-vs-quality frontier scatter (every routing decision plotted)
  - [ ] Failure-mode breakdown
  - [ ] Routing decision analytics
  - [ ] Expert gap velocity / citation freshness / recommended actions
  - [ ] Anomaly alerts: routing drift, gap velocity spikes, cost outliers after model releases
- [ ] Benchmark UX completion:
  - [ ] WebSocket benchmark progress
  - [ ] Run comparison deltas
  - [ ] Provider validation action in UI
- [ ] Hosted MCP endpoint (design: [docs/design/hosted-mcp-endpoint.md](docs/design/hosted-mcp-endpoint.md)) (the autopilot on-ramp - promoted from backlog, see Phase 2 landscape note):
  - [x] Versioned read-only expert handoff contract:
        `deepr_expert_handoff` and `/api/experts/{name}/handoff` return
        `deepr-expert-handoff-v1` with bounded expert state, loop status, OKF
        hints, and additive compatibility.
  - [x] Scoped-key and remote-call audit primitive:
        `ScopedMCPKeyStore` authenticates per-key mode, expert allowlist, and
        budget metadata for HTTP MCP calls; the transport enforces mode,
        confirmation, and expert-scope denial before dispatch and writes
        append-only `deepr-mcp-remote-audit-v1` events.
  - [x] Scoped-key CLI:
        `deepr mcp keys create/list/revoke` mints secrets once, lists only
        public metadata, and revokes keys without exposing stored hashes.
  - [x] Per-key budget guard:
        scoped HTTP calls sum prior audited `cost_usd`, block calls whose
        requested budget or fixed estimate exceeds the key's remaining budget,
        inject remaining budget into budget-aware tools when omitted, and record
        successful response costs back to the remote audit log.
  - [x] Per-key rate limits:
        scoped HTTP calls count recent audited calls for the authenticated key,
        block over-limit calls before tool dispatch, return retry metadata, and
        audit the denial.
  - [x] Streamable HTTP/SSE serve path:
        `deepr mcp serve --http` runs the existing MCP server over HTTP/SSE,
        loopback by default, with shared-token fallback or scoped-key auth for
        reachable binds.
  - [x] Fail-closed outbound smoke posture:
        `deepr mcp smoke-http URL` now returns a structured block before opening
        a connection. A remote endpoint cannot prove its own request was `$0`,
        including when the URL names a loopback address.
  - [x] Deploy recipe:
        [deploy/mcp-http.md](deploy/mcp-http.md) documents the executable local
        loopback service and loopback-published container. Caddy/nginx and the
        Azure Container Apps, AWS ECS Fargate, GCP Cloud Run, and Cloudflare
        Worker files are mechanically inert reference shapes only. They are not
        supported or live-validated deployment surfaces.
  - Rationale: cloud-hosted always-on agents (Autopilots, Workspace Agents, Managed Agents, AgentCore) cannot reach a stdio server on a laptop; a reachable endpoint is the price of admission to every host platform, and it is transport + auth around tools that already exist.
- [ ] Team features (auth, workspaces, RBAC, audit log)
- [ ] Permission boundaries (`--allow-write`, tool allowlists, budget policy
      enforcement): publish machine-readable tool/read/write/egress scopes and
      enforce them before dispatch. This is an admission gate for any future
      consultation participant that can do more than read frozen expert state
      and return a proposal.
- [ ] Server-owned provider-resource registry: persist provider file and vector
      ownership independently of public job metadata, then authorize cleanup
      against that registry. The 2026-07-10 boundary fix rejects and redacts
      reserved metadata; this follow-up removes metadata as the ownership source.
- [ ] Durable provider-cleanup recovery: retry failed file and vector-store
      deletion, expose cleanup debt to operators, and retain bounded diagnostics
      without provider-controlled content.
- [ ] Job lifecycle diagnostics: add worker heartbeat and per-job operator
      timelines, and make the standalone CLI poller provider-aware before it can
      claim terminal state for every backend.
- [ ] Execution isolation for code, parsing, and side-effecting tool jobs
      (sandboxed parsing, resource limits, egress controls). Isolate the risky
      execution boundary, not every read-only expert by default; a process or
      container per expert requires a concrete threat boundary or measured
      reliability/performance evidence.
- [ ] Cryptographic verification and execution-proof audit trail (stretch)

#### AI/agentic security (scoped to Deepr's real surface)

Deepr is an orchestration layer over hosted model APIs - it does not train, fine-tune, or serve model weights - so its security work targets *ingested data* and *agentic tool use*, not the model internals. The threats that actually apply:

- [x] **Indirect prompt-injection defense for ingested/tool content.** Web search results, scraped pages, uploaded docs, prior campaign reports, team findings, company-intelligence snippets, and first-party MCP tool output (recon/distillr/primr) are untrusted input that flows into prompts and into expert beliefs. `PromptSanitizer` now has an untrusted-content wrapper, fresh retrieval prompt context is delimited and sanitized before local-model use, report absorption wraps untrusted report text before the extraction model sees it, first-party tool findings sanitize embedded directives before entering expert prompt context, doc review wraps local document previews, campaign context summarization wraps prior report content, research review wraps completed results, and team synthesis wraps company intelligence plus team-member findings. Belief absorption still goes through the existing extraction, confidence, contradiction, dedup, and trust-floor gates, so this remains a workflow boundary rather than a meaning verdict. Red-team metrics continue under the separate agentic red-team suite item.
- [ ] **Agentic trust boundaries.** Formalize the existing approval tiers
      (AUTO_APPROVE/NOTIFY/CONFIRM), per-MCP-server tool allowlists, rate limits,
      and egress controls (overlaps Phase 2 elicitation sandboxing);
      capability-scope what each tool, expert, or consultation role may do,
      surface that contract in machine-readable handoffs, and never auto-approve
      a paid or write-capable tool. Natural-language role descriptions cannot
      grant authority.
- [x] **Output/handoff validation.** Validate MCP/A2A outputs against the published handoff schemas (above) before downstream agents consume them - a compromised expert must not emit malformed/unsafe artifacts. MCP handoff and loop-status reads now fail closed on published-envelope drift and sanitize derived string fields at the host-facing read boundary; A2A task/result envelopes publish `deepr-a2a-task-v1` and fail closed on schema, state, cost, timestamp, or metadata drift.
- [x] **Public-bind guard hardening.** A2A, MCP HTTP, the Flask API, and the web
  dashboard now share bind-host loopback classification, and empty or unset host
  values are treated as all-interface binds rather than local loopback. This
  closes the maintenance finding where one server library's `host=""` behavior
  could bypass an unauthenticated public-bind refusal.
- [~] **Agentic red-team suite.** First slices shipped: `src/deepr/security/red_team.py` plus `deepr eval red-team` run a local `$0` attack-success-rate verifier across prompt-injection, system-prompt extraction, jailbreak, data-exfiltration, structured tool-call/tool-result spoofing, MCP handoff and loop-status read-path canaries, and memory trust-floor bypass probes. The default suite currently reports 13/13 blocked cases, fails the command if any built-in attack succeeds, and `--save` writes trend artifacts under `data/benchmarks/red_team_*.json`. This remains a workflow verifier over prompt boundaries, derived read-boundary payloads, and confidence ceilings, not a semantic safety verdict. Remaining: automated expert-chat and ingestion-path corpora, plus broader ADAM-style adaptive extraction probing through MCP read tools.
- [x] **Threat model doc** (MITRE ATLAS-style) for Deepr's actual surface - ingestion, agentic tools, MCP/web/A2A endpoints, secret handling - that records what is explicitly out of scope so effort stays proportional. Shipped 2026-06-30 as [docs/security/THREAT_MODEL.md](docs/security/THREAT_MODEL.md).
- [~] Secret hygiene hardening: redaction exists; blocking Gitleaks history scanning is now in CI; current fake key fixtures were rewritten; historical redaction-test false positives are constrained by `.gitleaksignore` plus `.gitleaks.toml`. Remaining: least-privilege provider-key guidance and deeper trace/log secret fixtures.

**Explicit security non-goals** (Deepr does not own the model, so these belong to the providers, not us):

- Training/fine-tuning-time defenses (data poisoning, label-flip, DP-SGD, adversarial training, certified robustness) - Deepr trains nothing.
- Model-weight protection (extraction/inversion/membership-inference defenses, watermarking/fingerprinting, TEEs/enclaves, homomorphic encryption, confidential computing, post-quantum model crypto) - Deepr holds no weights; it calls hosted APIs.
- Inference-layer isolation (confidential VMs / GPU enclaves for serving) - inference runs on the providers' infrastructure under their shared-responsibility model.

### Phase 6: Plan-Quota and Local Backends (paid plans + owned hardware as bounded-cost research capacity)

Design: [docs/design/capacity-waterfall.md](docs/design/capacity-waterfall.md)

Goal: let Deepr execute research through capacity the user already pays for or owns - subscription agentic CLIs (Claude Code, Codex CLI, Antigravity CLI, Grok Build, GitHub Copilot CLI, Kiro CLI) and local GPUs (Ollama) - treating plans as *bounded prepaid pools* and local inference as truly free at the margin, with hard guarantees that no path can produce a surprise bill.

The routing principle (the **capacity waterfall**): for any job whose quality floor permits it, drain owned/prepaid capacity first - `local` -> `plan_quota`/`credit_pool` -> `api_metered` (budget-gated, last resort). You are paying for the plans anyway; the metered API is only ever reached explicitly, never by accident. A realistic stack (3x Google accounts + Kiro Power + Claude Max + ChatGPT Plus + Grok free API credits + one RTX-class GPU) represents hundreds of dollars of monthly prepaid capacity plus unlimited local tokens before the first metered dollar.

Why this matters: a $20-300/month plan with quota windows or monthly credit pools is often dramatically cheaper than metered API calls for batch research, and Deepr's queue is exactly the workload shape (non-urgent, schedulable) that can soak up quota that would otherwise expire unused. The cost story is the product: "your existing subscriptions become research capacity." The flagship use case is **background expert maintenance**: scheduled `expert sync`, `health-check`, and gap-fill jobs (Phase 4) are non-urgent by definition - route them to plan-quota/local backends by default and experts stay current at ~$0 marginal cost, draining quota that would otherwise expire.

Platform requirement: adapter discovery, auth-profile inspection, and path handling must work on Windows, macOS, and Linux. Explicit plan execution currently ships only where Deepr can contain detached descendants before vendor code runs: Windows Job Objects and the Linux child-subreaper supervisor. Other POSIX systems fail before launch rather than ship a process-tree escape. macOS execution remains gated until it has an equivalent ownership primitive.

Current truth in the product: local Ollama execution works. Bounded API preview,
wallet accounting, and reservation infrastructure exist, but production metered
dispatch remains blocked without authenticated provider-side account-control
proof.
Explicit plan commands execute only when the selected adapter clears auth,
native-tool, marginal-cost, process-ownership, and paired-ledger gates. Claude
Code is the sole eligible adapter and additionally requires a fresh provider
observation proving paid extra usage is disabled before every dispatch. Codex,
OpenCode, Kiro, Grok, Antigravity, and Copilot are visible but blocked.
Automatic Claude routing additionally requires admission and a trusted
remaining-quota observation. The QOL target is a clear route planner: tell the
user whether a job should run locally, use an eligible plan, wait for capacity,
or use a metered API with an explicit budget ceiling.

Vendor reality (revalidated 2026-07-18 - revalidate before each release):

- **Claude Code**: Anthropic paused the announced June 15 Agent SDK credit-pool
  change. Current `claude -p` usage can draw from Claude subscription limits,
  but optional paid extra usage can continue at API rates. Deepr therefore
  requires a fresh provider response with `extra_usage.is_enabled: false`
  immediately before each dispatch. It does not infer billing posture from a
  `$0` local ledger row, cached quota state, or plan ownership.
- **Codex CLI**: usage limits share five-hour local/cloud task windows, extra credits or API-key mode can bill, and `/status` surfaces limits during active CLI sessions. Adapter must distinguish plan usage from API-key metered usage.
- **Google Antigravity CLI** (`agy`): Gemini CLI stops serving consumer/free requests on June 18, 2026; Antigravity CLI is the consumer replacement and supports asynchronous/background workflows. Enterprise/API-key Gemini CLI paths remain separate. Opaque compute units make the observed-quota tracker mandatory here.
- **Kiro CLI**: officially sanctioned for automation ("reviews during CI/CD"); credit plans from Free (50/mo) to Power ($200/mo, 10,000 credits). Caveat: **overage bills automatically at $0.04/credit at month-end** - the adapter must detect/require overage protection off, or cap usage below the credit ceiling, to honor no-surprise-bills.
- **Grok Build**: available in beta for SuperGrok and X Premium Plus subscribers. Treat it as a candidate plan-CLI surface, not shipped Deepr capacity. API-key Grok remains the existing metered provider path unless a bounded credit pool is explicitly configured and observed.
- **Local (Ollama)**: an RTX-class GPU runs open-weight models at genuinely $0 marginal cost - no quota window at all, just hardware availability. Two honest constraints: (1) quality - local models are not deep-research APIs, so local handles the quality-tolerant steps of the expert loop (absorption, summarization, contradiction heuristics, gap detection, draft synthesis) while quality-critical synthesis routes up the waterfall, with eval benchmarks deciding the floor per task type; (2) contention - the GPU is often shared with the user's interactive work (IDE agents, coding), so the adapter needs availability windows (e.g. off-hours) and an optional GPU-utilization probe before dispatch. For scheduled expert maintenance, neither constraint matters: the jobs are quality-tolerant and time-flexible by design.

Design (builds on existing kernel primitives - cost ledger, budget contracts, provider registry, auto-mode routing):

- [~] **Cost-source model**: `CostModel`/`BackendKind`, `backend_id` on detected sources, normalized `ResearchBackend` profiles, the append-only `quota_ledger.jsonl` substrate, backend eligibility decisions, and pure backend selection are in place. Remaining: provider-profile integration and adapter writes that connect real plan-quota executions to those records. Only non-metered plan-quota and credit-pool backends report marginal cost $0 while consuming quota/credit units; metered-at-margin adapters stay blocked until they have full cost accounting.
- [~] **Provider prompt-cache economics**: actual usage ingestion and settlement now account for OpenAI/Azure cached input tokens, Anthropic cache creation and cache read buckets, xAI cached input tokens, Gemini large-context tier multipliers, and post-completion provider costs. Remaining: cache-control estimators for TTL, provider cache keys, implicit versus explicit cache behavior, and any pre-warm request shape before enabling controls. Anthropic remains the sharpest gate: 5-minute cache writes cost more than base input, 1-hour writes cost more again, cache reads are cheaper, and pre-warm requests can still incur a cache-write charge. No automatic pre-warming, keep-warm jobs, or longer TTL default until the expected-cost model proves savings and the user budget explicitly allows it.
- [~] **Quota window tracker**: per-account `QuotaWindow` (window type: rolling-5h / daily / weekly-compute / monthly-credit-pool; usage observed, never assumed; reset time). Durable observed events, `deepr capacity` summaries, and eligibility stops are in place. Remaining: adapter-side live probes and scheduler decisions that mark exhaustion (429 / vendor error signature) and reschedule instead of failing the job. Vendors do not expose remaining quota reliably - treat limits as observed from exhaustion signals.
- [ ] **Multi-account quota pools**: a user with several plans on one vendor (e.g. three Google accounts - personal + two work) registers one authenticated profile per account; each is an independent QuotaWindow and the scheduler drains across the pool before deferring. Only accounts the user owns/controls, each consuming strictly within its own plan limits - this is using paid seats fully, not circumventing a single account's cap. Per-account credential isolation (no shared auth state).
- [~] **CLI provider adapters** - shipped via the `research_fn`/chat-client seam (not the API-shaped `DeepResearchProvider` contract, which is wrong for a subprocess CLI): a bounded subprocess runner, deterministic auth and native-tool gate, declarative adapter registry, and paired quota plus cost-ledger accounting. Explicit `--plan` selects an adapter but does not override safety. Design: [plan-quota-cli-backends.md](docs/design/plan-quota-cli-backends.md).
  - [~] `codex` (`codex exec`, ChatGPT plan, 5h rolling windows) - visible/read-only; native read and shell tools are not narrowly confined for untrusted prompts
  - [~] `claude` (`claude -p`, Pro/Max plan window) - visible/read-only;
    managed-policy hooks survive safe mode. Explicit and automatic execution
    are blocked before account probing or subprocess construction. Restoration
    needs complete confinement in addition to existing auth and overage gates
  - [~] `opencode` (`opencode run`, BYO provider) - visible/read-only until provider, stored credential, marginal cost, and native tools can be proven
  - [~] `kiro` (`kiro-cli chat --no-interactive`) - visible/read-only; tool confinement and prepaid overage posture are unproven, with an additional third-party-harness policy concern
  - [~] `grok` (Grok Build `grok -p`) - visible/read-only; native tools are not confined and subscription headless use is policy-gray
  - [~] `antigravity` (`agy -p`) - visible/read-only; execution is blocked
    because native tools and transcript side effects are not confined
  - [x] `copilot` (`copilot -p -s`) - visible/read-only, **execution blocked**; usage-based/metered per token since 2026-06-01 and cannot run until estimate/reserve/settle/canonical-ledger support exists
  - [ ] Grok API credit pool: flag the existing Grok API provider as `credit_pool` when a bounded free-credit program is active and observable, with the monthly credit amount as the bound
- [ ] **Local backend** (`local-ollama`): a `DeepResearchProvider` over the Ollama HTTP API (works identically on Windows/macOS/Linux); `cost_source: local`, no quota window. Availability scheduling instead: configurable time windows (e.g. outside work hours) plus an optional GPU-utilization/VRAM probe before dispatch so background research never fights the user's interactive sessions.
- [x] **Local-first process validation** (early, cheap, before the full backend): `expert make --local` plus the Ollama-backed research function now plug into the engines' existing injectable seams (`expert sync`/`absorb --local`, with `sync --local --fresh-context` for free retrieval). Even where local output quality is below the research floor, the *flow* is fully real - create, subscribe, submit, extract, verify, absorb, contradict, archive - so the whole expert lifecycle can be exercised end-to-end at $0 on owned hardware during development. Paid models are for validating *quality*, not *plumbing*.
- [x] **Eval-gated local admission** (free does not outrank quality): a local model is *not routable* until the user has reviewed local benchmark evidence. `deepr eval local` compares Ollama models with a local Ollama judge on the agentic-loop prompt set, saved artifacts feed admission through `deepr capacity admit --from-eval latest`, and automatic runtime routing now feeds the admitted score into the measured quality-floor gate. Admission is per model+version - swapping the local model invalidates its eval and drops it from routing until re-benchmarked. Local judges cost `$0` at the margin. All external CLI-judge compatibility options fail before process creation because billing source, overage posture, and total cost cannot be proven.
- [~] **Capacity waterfall in auto mode**: the pure selector orders `local -> plan_quota/credit_pool -> api_metered`, applies eligibility, and enforces measured per-task quality floors; selected expert maintenance consumes admitted local scores at runtime. The automatic metered rung is disabled in v2.36. Remaining work is trusted quota evidence, scheduler/runtime integration, live quality evidence, and a separately approved reservation before any future metered selection.
- [x] **Auth-mode control** (`safety.detect_auth_mode` / `evaluate_plan_quota_safety`): known metered-env vars (`OPENAI_API_KEY`/`CODEX_API_KEY`, `ANTHROPIC_API_KEY`, `XAI_API_KEY`, ...) are removed from the child environment before explicit plan launch, so the subprocess cannot authenticate by API key. The safety decision records that sanitization. Deterministic and tested.
- [~] **No-surprise-bills invariants** (kernel-enforced, tested):
  - [x] Auto-routing never selects a plan-quota CLI without an observed, non-exhausted quota window and the adapter's complete safety eligibility. Explicit `--plan` does not bypass the gate. Unclassified, native-tool-unsafe, and metered-at-margin CLIs fail before execution. Default is never a silent paid call.
  - [~] Overage handling: Claude requires a fresh provider observation proving
    paid extra usage is disabled before every dispatch. Missing, malformed,
    enabled, or unwritable state fails before launch. Copilot is
    `metered_at_margin` and execution-blocked; Kiro remains blocked because its
    prepaid overage posture is unproven. Known metered env keys are stripped
    from explicit plan child processes so API-key shells do not become plan
    spend paths. Equivalent trustworthy live overage proofs remain required
    before any other adapter can execute.
  - [x] Eligible non-metered quota events land in `quota_ledger.jsonl` and a `$0` `cost_ledger.jsonl` entry carries the quota units, so `costs show` and anomaly detection see volume even at $0.
  - [ ] Add a caller-visible plan-capacity ceiling over the whole operation: maximum CLI requests, output tokens where observable, and elapsed time, with a typed exhausted stop. A dollar ceiling correctly stays `$0` for non-metered plan calls but does not by itself bound scarce prepaid quota when one absorb or deliberation fans out into several semantic calls.
  - [ ] Bind every plan-quota cost and quota event to the expert, task id, session id, and parent loop or consult trace id. The 2026-07-11 dogfood reconciled 50 CLI attempts one-for-one by timestamp and backend, but empty task/session fields made per-expert and per-run quota attribution impossible.
- [ ] **Quota-aware scheduling**: the queue learns window math - defer non-urgent jobs to the next reset, drain batches into open windows (overnight = free capacity), interleave across multiple plan backends *and accounts* before touching any metered API. This is the "auto-schedule around it" piece.
- [~] **Expert maintenance and bootstrap on eligible explicit plan quota:** the shared chat-client and accounting seams remain implemented, but all production adapters now refuse. Restoring Claude requires complete managed-policy confinement as well as its stored-auth, live-overage, and trusted-quota requirements. `deepr capacity admit-plan` records future intent and cannot override the block. Local maintenance remains the executable lane.
- [~] **Auto-mode integration**: the waterfall selector ranks `local -> plan_quota -> api_metered`. Plan CLI auto-routing now requires installed CLI, plan auth, operator admission, a trusted remaining-quota observation in the local quota ledger, and the adapter's per-dispatch live safety proof; admission alone is not enough. `expert sync-all --scheduled` and `expert route-gaps --execute --scheduled` consume those selections for sync and gap-fill maintenance. Remaining: extend auto-routing into general `research --auto` and other scheduled surfaces, and add `--dry-run`/`--preview` showing why each rung is blocked.
- [~] **ToS and tool guardrail**: no production plan backend is currently safety-eligible. Claude managed-policy hooks survive safe mode; Codex, OpenCode, Kiro, Grok, Antigravity, and Copilot retain their existing tool, side-effect, auth, overage, policy, or metered-accounting blocks. Revalidate exact runtime capabilities before any restoration.
- [~] **Capacity quality-of-life path**: make the cheapest safe path obvious without hiding gates. `deepr capacity next` now gives a ranked action list with the current block reason, local setup, latest usable eval-artifact admission, eval refresh, and a no-spend preview for a separate metered research workflow. It never proposes a metered expert-lifecycle fallback. Remaining QOL work is dry-run previews that explain why each rung is blocked during a concrete job, plus guided scheduler suggestions for jobs that should wait for local or plan capacity instead of paying now.

Honest caveats (why this is experimental): CLI agents are not deep-research APIs - citation quality and output contracts differ and must be normalized through the existing reflection/verification loop; vendor quota mechanics churn quarterly (the tracker treats limits as *observed*, not configured); subprocess lifecycle on long jobs needs the same async-durability treatment as MCP clients (reuse that layer).

### Panel-Review Findings (2026-06-11, six-persona cold review)

A mock panel (business buyer, indie hacker, enterprise AI architect, research scientist, non-technical user, AI YouTuber) reviewed the repo cold. Convergent findings, ranked by how many seats hit them independently:

- [x] **Simple default surface** (5 of 6 hit this wall; shipped v2.13.x): `deepr --help` now opens with a worked three-command quickstart and lists five core commands (research, expert, costs, doctor, web) before an Advanced section; deprecated commands and single-letter aliases are hidden from the listing but still execute. `.env.example` was reduced to the first-run essentials; extended environment settings are documented in `docs/INSTALL.md` and the relevant feature guides. README gained the plain-language one-liner, the budget-is-a-ceiling note, and a who-this-is-for block.
- [ ] **Confidence calibration evidence** (the scientist's "who validates the validator"): extraction confidence is model self-assessment with no empirical calibration. Add a calibration harness to eval methodology v2 (Phase 3): human-annotated held-out reports -> precision/recall of extraction + calibration curve (does 0.7 confidence mean ~70% grounded?); publish the numbers. Until then the honest claim is "report-grounded candidates with confidence-as-signal", never "verified facts".
- [x] **Source-trust scoring with confidence floors** (architect + scientist independently; shipped 2026-06-11): `Belief.trust_class` (primary/secondary/tertiary, retroactive tertiary default for all pre-floor beliefs) with deterministic read-time ceilings - tertiary single-source caps at 0.60, two independent tertiary sources at 0.80, secondary+ uncapped. Computed at read time like decay, so the cap holds through every write path (absorb, sync, merge, adjudication - regression-tested) and no model judgment can lift it; only new better-sourced evidence raises the ceiling. Absorb marks research-derived beliefs tertiary: the deterministic ingestion-time prompt-injection backstop (a 0.98-extraction-confidence poisoned claim reads <= 0.60 - tested). Follow-on: plumb operator-supplied documents through as primary in expert make/learner.
- [x] **Expert mutation audit log** (architect, shipped 2026-06-29): absorb/resolve-conflicts/learn belief writes now append `deepr-expert-mutation-audit-v1` records beside each belief store with timestamp, operation, expert, actor, belief id, event hash, and before/after state hashes. The audit stays separate from belief meaning and does not duplicate full claim text.
- [x] **Allowlist enforcement tests** (architect, cheap; shipped 2026-06-19): parametrized tests now assert every visible or dispatchable MCP tool x ResearchMode combination is gated as the allowlist declares, including scoped-key authorization and JSON-RPC pre-dispatch block/confirmation gates, so a refactor cannot silently drop a confirmation gate.
- [x] **Circuit-breaker / session-budget coordination audit** (architect, cheap; shipped 2026-06-19): session circuit trips now surface as blocked session reasons through the cost-safety manager, standard research stops before fallback calls when the session circuit is open, and deep research returns session-budget or session-circuit metadata instead of flattening those denials into generic cost-safety blocks.
- [x] **README clarity passes** (buyer + non-technical user; shipped 2026-06-29): the first-screen README now states that users bring AI accounts, plan quotas, API keys, or local models; Deepr previews routes, uses the cheapest capable path, and turns useful results into experts that remember. `--budget 3` is labeled as a $3 budget ceiling in prose and examples, and an explicit "Who Deepr Is For" section separates buyers, builders, agent-host users, and casual one-off chat users.
- Validated by the panel (no action, keep doing): cost-control architecture (every seat), the belief/gap/perspective model as the genuine differentiator, docs honesty about experimental status, hosted-MCP-endpoint promotion (the architect's #1 blocker matches Phase 5's new item exactly), and the close-the-loop sequencing.

### Backlog (Not in Active Sequence)

- [x] **Live-validation finding (2026-11-17, v2.51.12 MCP playtest, #351):**
  an empty `deepr_tool_search` query and `deepr_install_skill` for a
  missing expert returned `isError` false with a bare `error` string.
  Those failures now use the `error_code` envelope, so a host that checks
  `isError` does not treat them as success. The same behavior was present
  on v2.51.7.
- [x] **Live-validation finding (2026-11-17, v2.51.12 MCP playtest, #350):**
  every MCP tool error reported `category: internal`, including
  not-found lookups, budget refusals, invalid budgets, and missing
  confirmation. The default category now follows the error code:
  `not_found`, `validation`, `budget`, `confirmation`, `timeout`, or
  `internal`. An explicit category is kept. The same behavior was present
  on v2.51.7.
- [x] **Live-validation finding (2026-11-17, v2.51.12 MCP playtest, #349):**
  an unknown MCP tool name, and `deepr_research` with a negative budget,
  returned `CONFIRMATION_REQUIRED` before lookup. The same calls were
  `TOOL_NOT_FOUND` and `INVALID_BUDGET` only after approval. Lookup and
  the existing argument checks now happen first. A known call that passes
  those checks still requires confirmation before it runs. The same
  behavior was present on v2.51.7.
- [x] **Live-validation finding (2026-11-17, v2.51.12 MCP playtest, #348):**
  `deepr mcp serve` wrote a three-line startup banner and a blank line to
  stdout before the first JSON-RPC message. The same banner was present on
  v2.51.7. Stdio mode now writes that banner, and a startup interrupt or
  error, to stderr. Stdout stays JSON-RPC. HTTP serve banners stay on
  stdout. The `deepr-mcp` entry point already called the server directly
  and did not print this banner.
- [~] **Provider currency follow-up (2026-10-06):** the October review kept
  reviewed GPT-6, Claude 5.5/Fable 5.1, Gemini 3.8 Flash, and Grok 4.7
  candidates unpromoted until adapter parameters, usage buckets, limits, and
  cost settlement were proved. Frozen S0 arms stayed pinned. OpenAI 3.26 and
  Anthropic 1.11 custom clients were migrated to HTTPX2; Azure AI Projects was
  updated to 2.8. Offline transport checks preserve guards without proving new
  model quality. See [the currency decision](docs/design/provider-currency-2026-10.md).
  2026-11-15 (#328): new-request defaults, allow-lists, and CLI choices use the
  current ids and GPT-6 is selectable. Live usage-bucket proof and the discovery
  command remain open. See [the 2026-11-15 currency note](docs/design/model-currency-2026-11-15.md).
- [ ] **Live validation finding (2026-10-06, no-key OpenRouter catalog):** six
  proposals pass, but `deepseek/deepseek-v4-flash-0731` has no endpoint for its
  pinned `deepseek` route. Keep it refused. Review a replacement only with exact
  endpoint, cache-write, override, and settlement evidence; do not substitute
  an upstream or loosen uniqueness to restore a green catalog check.

- [~] CLI conformance to mid-2026 best practices (audited 2026-06-12 against clig.dev / kubectl / uv / Heroku / no-color.org; deep-research verified). Deepr already does most of it well: tiered `--verbose/--json/--quiet` with mutual-exclusion, `error_code` in JSON output, stderr discipline in quiet mode, no secrets in argv (keys via env only), kebab-case flags, hidden deprecated commands with warnings + model auto-migration, UTF-8 console handling. Shipped 2026-06-12: non-TTY no-args prints help instead of launching interactive (agent/CI safety); `deepr completion <shell>` for tab-completion. Remaining, by ROI:
  - [x] Structured error envelope for agent consumers (RFC 9457 / Cloudflare agent-error pattern), shipped across all four error surfaces (2026-06-12): `DeeprError`, the provider-layer `ProviderError`, the MCP `ToolError` (always-present `category`/`retryable`, `from_exception`), and the CLI `OperationResult` JSON error (`from_exception`) all carry `category` + `retryable` (+ `retry_after`). `ProviderError` auto-classifies from its `original_error` via `classify_provider_exception`, so the envelope is populated on every provider path (all adapters) with no per-site wiring. An agent can classify a failure and drive backoff without scraping prose. Pairs with the Phase 5 handoff-schema work.
  - [x] Progress/spinner stream discipline (2026-06-12): the MINIMAL/VERBOSE spinner and verbose `progress()` messages now render to the stderr `Console` (out-of-band info per clig.dev); result lines stay on stdout. `deepr ... > out` no longer risks spinner control codes in piped output. Regression-tested (progress -> stderr, success line -> stdout).
  - [~] Versioned, documented `--json` output schema (output-as-contract): the shared `OperationResult` envelope now emits `deepr-cli-operation-result-v1` with `schema_version` and `kind`; `deepr capacity next --json` emits the shared `deepr-capacity-next-v1` guidance payload; sync capacity wait/block responses emit `deepr-sync-capacity-gate-v1`; and scheduled gap-fill, reflection, health-check action-plan, and health-check archive confirmation payloads now emit their own schema-versioned contracts. These are published in `docs/schemas/` and covered by schema-validation tests. Remaining: additional command-specific JSON payload schemas for non-`OperationResult` surfaces.
  - [~] `--plain` tabular output for `grep`/`awk` (complements `--json` for `jq`), and a global `--no-color` flag. Shipped 2026-06-29: root `--no-color` now sets `NO_COLOR` and disables color on existing Rich consoles before commands or help render. Remaining: command-specific `--plain` tabular contracts.
  - [ ] XDG/platform config paths (`$XDG_CONFIG_HOME/deepr`, `%APPDATA%\deepr`) with the current CWD `.deepr/`+`data/` as a documented fallback - invasive (migration + every path reader), so deferred behind a deprecation window.
  - [ ] Published deprecation window for CLI flags/commands (kubectl model: GA elements live >= 2 releases after a warning naming the replacement) - formalizes the existing hidden-but-functional convention.
- [ ] Self-improving routing via expert feedback loops (experts detect poor routing in their own gaps -> trigger micro-evals -> propose routing-table updates)
- [ ] Azure Foundry durable agent orchestration + HITL (long-running experts that survive restarts, wait for human approval via SignalR/Durable Functions)
- [ ] Expert watch (extension): broaden `deepr expert sync` (Phase 4) to
      operator-configured, read-only MCP or REST evidence sources with
      per-expert source policy, credential scope, egress allowlist, versioned
      observation handoffs, and the existing verified absorb path. This is
      knowledge integration, not permission to enact business workflows.
- [x] Web-grounded local research (`research_web_local` + topic `deepr expert learn`, with `learn-web` as an explicit alias): a local model searches the live web (free DuckDuckGo) + scrapes pages + synthesizes a cited report, absorbed at $0. Fixes the "local research answers from stale parametric knowledge" gap so experts reflect the latest, not the training cutoff.
- [ ] Model-freshness loop: periodically discover each provider's current models + pricing (provider model-list APIs) and update the model registry + cost tables, instead of hardcoding IDs like `gpt-5.2` and cost numbers that rot. A `--dry-run` diff + opt-in apply; surfaces "your default model is N versions behind." The 2026-07-01 docs pass refreshed `docs/MODELS.md`, fixed offline registry display, moved the Gemini Flash-Lite alias off a shut-down preview ID, and hid deprecated migration entries from benchmark-derived routing, routing fallbacks, and web benchmark target counts; the periodic discovery, pricing verification, and opt-in apply flow remain planned. A manual recheck on 2026-11-03 recorded `gpt-6.1-terra`, `gpt-6-sol`, and `claude-haiku-5-5` as preview-only, corrected the Sonnet 5.5 cache hit and the OpenRouter Sol cap, and left limited-access models and the discovery command unbuilt. On 2026-11-15 (#328) new-request defaults moved to the current GPT-6, Grok 4.7, Gemini 4 Carbon, and Claude 5.5/Fable 5.2 ids; `gpt-6-sol` and `claude-fable-5-1` stay preview-only. The discovery command remains unbuilt.
- [ ] Local fleet daemon / tray app with quiet-hours: run background enrichment (topic learn, sync, gap-fill on local models) only in configurable windows (e.g. 18:00-05:00) or when the GPU is idle, so unattended $0 maintenance never contends with the user's foreground GPU work. Pairs with capacity admission + loop runs already in place.
- [x] Portrait portability + overwrite-safety (2026-06-30): portraits now default to the configured runtime data root (`DEEPR_DATA_DIR` via `runtime_data_path("portraits")`) so they follow portable data, and forced regeneration archives the previous image before atomic replacement so a paid artifact is not silently clobbered.
- [ ] Local model support beyond the Phase 6 `local-ollama` backend (DGX Spark, Jetson Orin Nano Super, multi-GPU); the core local backend + budget-exhausted offload now lives in Phase 6's capacity waterfall
- [x] Cloudflare Worker ingress reference added 2026-06-19. It is a
      mechanically inert, unsupported template, not a shipped edge deployment.
- [ ] Skill marketplace and meta-skills
- [x] **CUT: generic multi-agent swarm support beyond bounded consultation.** It
      violates the outer-orchestrator boundary, multiplies correlated errors and
      authority surfaces, and has no accepted verifier or cost case. Revisit a
      narrowly named pattern only when the Phase 4c held-out evidence identifies
      a repeated task that structured consultation cannot handle within its
      existing contracts and authority bounds.
- [ ] `deepr ui` Textual dashboard
- [ ] README demo GIF
- [ ] Code quality carry-over:
  - [x] Profile schema versioning (shipped 2026-06-29): `ExpertProfile` now carries `schema_version` as a first-class field, profile serialization preserves it, store saves align the in-memory and persisted version with `PROFILE_SCHEMA_VERSION`, and legacy string numeric versions continue to load.
  - [ ] Provider fallback integration tests
  - [ ] Performance regression tests
  - [ ] Raise per-module coverage on core modules above the 80% global gate
- [ ] New-machine validation findings (2026-06-12, keyless dev setup):
  - [x] Issue 202, fixed 2026-10-11: local formation preflights owned Ollama
    cloud/model proof before research; typed refusals preserve partial study
    evidence and fail visibly. Init, capacity and doctor distinguish runtime
    presence, refused generation and unchecked proof without widening dispatch
    authority. See [the readiness repair](docs/design/local-ollama-readiness.md).
  - [x] Issue 201, fixed 2026-10-11: research refuses missing credentials,
    invalid input and unconfirmed budgets with nonzero human or JSON results;
    preview and execution preserve one resolved provider/model route. Attended
    OpenRouter requires a terminal and per-invocation confirmation.
  - [x] Issue 200, fixed 2026-10-11: installed init, config and credential
    commands use the same per-user or explicit project dotenv file. Explicit
    data relocation stores absolute paths; both configuration views and doctor
    report startup files and origins, and shared one-shot loading preserves key
    quarantine. See [the configuration decision](docs/design/installed-cli-configuration.md).
  - [x] Unit tests still relied on convention rather than tooling to avoid outbound network access. Fixed 2026-06-29: the dev pytest environment now uses a socket guard that disables outbound sockets by default and allows only loopback hosts for local fixtures, so accidental provider or web calls fail inside the unit gate instead of leaking to a developer network.
  - [x] `tests/integration/` was not behind the `DEEPR_RUN_LIVE_TESTS=1` double opt-in: on a keyless machine, dozens of integration tests failed by attempting real provider calls and `test_two_phase_curriculum.py` hung *forever* (the learner poll loop only logged `get_status` exceptions, leaving the job pending and retrying a 401 every 30s with no cap, and never recording the failure so the circuit breaker could not trip). Fixed 2026-06-12: (1) `tests/integration/conftest.py` skips the whole tree unless `DEEPR_RUN_LIVE_TESTS=1` (bare `pytest` is now safe); (2) the poller records each `get_status` failure (breaker can trip) and fails the job fast when the error is non-retryable - reading `retryable` off the provider error envelope, the first real payoff of that work; (3) `pytest-timeout` added as a dev dependency. Regression tests cover fail-fast-on-auth and breaker-trips-on-transient.
  - [x] `tests/unit/test_core/test_company_research.py` only passed when `OPENAI_API_KEY` happened to be set (dev .env, or other modules' import-time `os.environ.setdefault` during full-suite collection - an inter-test ordering dependency). Fixed 2026-06-12: autouse fake-key fixture makes the file self-sufficient in any ordering on any machine.
  - [x] `mypy --strict` providers gate broke against current Azure SDK releases (`azure-ai-projects`/`azure-ai-agents` now ship typed clients: the lazily-assigned `self._project_client = None` inferred as `None`-typed, and `project_endpoint: str | None` flowed into `endpoint: str`). Fixed 2026-06-12 with a narrowed endpoint guard and `Any` annotations on the lazy clients - the gate is green against both old (untyped) and new (typed) SDKs.
- [ ] Live-validation findings (2026-07-11, local expert dogfood):
  - [x] Python 3.14 CI on 2026-07-15 exposed a race in the synchronous consult
    backend cancellation regression: its 100 ms total transaction ceiling could
    expire during durable lifecycle startup before the backend thread entered,
    so the test failed without exercising the cancellation contract. Fixed
    2026-07-15 by signaling entry and completion back onto the event loop
    without consuming another executor worker, giving preflight realistic
    headroom, and keeping the blocked worker wait well beyond the tested
    deadline. Lifecycle startup still consumes the real transaction ceiling.
  - [x] Deepr-Recon integration guidance treated DNS-derived provider indicators as high-confidence facts about what an organization actually runs, including a direct "stripe.com uses AWS" belief example. Corrected 2026-07-12 by defining the versioned lossless `deepr-recon-evidence-handoff-v1` expectation with queried-domain scope, separate observations and unresolved inferences, raw provenance hashes, observation time and freshness, collection success and opportunity, alternatives, and confidence basis. Its frozen Stripe/AWS indicator fixture rejects organization product-use verdict and belief-write authority. This validates the handoff contract, not that every current Recon payload already emits it; adapter emission remains an explicit integration prerequisite in `docs/INTEGRATIONS.md`.
  - [x] `expert make --local --local-model` recorded a per-expert maintenance model, but explicit local sync ignored it and silently used `DEEPR_LOCAL_MODEL` or the first model returned by Ollama. Fixed 2026-07-11 with one shared precedence contract: an explicit command or admitted-capacity model wins, then a valid model recorded on a local expert profile, then the existing process-wide default. Single sync, forced-local roster sync, absorb, topic learn, OKF absorb, and gap-fill construction now share that contract, with regressions that distinguish the profile model from the global default.
  - [x] A fresh-context subscription sent its full synthesis prompt, including a long focus, to DuckDuckGo; five noisy snippets yielded only one content-addressed page, but a large local model still ran for about ten minutes before the unready evidence envelope became visible. Fixed 2026-07-11 by separating the full answer prompt from a concise topic plus bounded-focus retrieval route, retaining explicit URLs, and adding a provenance-only preflight before local or plan generation. Fresh and deep modes now require bounded minimum counts of replayable content-addressed evidence, do not require every search result to fetch, persist under-ready source packs, return a retryable no-metered failure, and leave the subscription due without consuming model or plan capacity.
  - [x] Topic `expert learn` and `learn-web` claimed six live sources even when three page fetches failed, then stored beliefs with only `report:web:<query>` plus prose rather than a durable source URL or pointer. Fixed 2026-07-11 by applying the same content-addressed readiness preflight before local or plan synthesis, keeping snippets and failed fetches as diagnostic candidates, and persisting every attempt as a source pack, manifest, source notes, and snapshots below the configured expert root. Successful synthesis also persists its report. The extraction model now selects exact supporting source labels per candidate; deterministic code validates membership and stores only those replay pointers, never every URL. Under-ready attempts remain retryable, do not fall back, and do not advance knowledge freshness.
  - [x] Follow-up `learn-web` dogfood retrieved five ready sources but rejected all 24 extracted candidates because CLI extraction returned exact replay-catalog values such as `source_note:...` rather than catalog keys, while other outputs used citation-form `[S1]` labels around the `S1` key. The parser accepted neither shape, then the command marked the untouched expert freshly learned and reduced failed fetches to an unactionable HTTP message. Fixed 2026-07-11 by accepting exact catalog-value membership or one deterministic citation-bracket wrapper around an otherwise exact key, keeping unknown pointers and semantic aliases invalid, and never parsing prose evidence as a fallback. Freshness advances only after an absorbed or contested write; human output groups rejection reasons and shows each failed retrieval with a bounded diagnostic label plus URL stripped of userinfo, query parameters, and fragments. Structured learn-web failures suppress the redundant low-level strategy warning while generic scrape callers retain it. No retry or fallback is implied.
  - [x] Claude plan absorption recorded semantically compatible consciousness and harness claims as contradictions, including one pair that received a model YES. The router's tokenization was noisy, but precision tuning alone would only move the brittle boundary. Fixed 2026-07-11 by making normal contradiction detection return only model-selected pairs, preventing generic belief insertion from persisting lexical router hits, and requiring a fresh-context structured disconfirmation pass after an initial absorb-time YES before a model-confirmed typed edge can be written. Ambiguous or disabled verification preserves both claims without an edge or lexical dedup collapse. Recorded candidates now expose verification provenance; health, contested, why, and digest label unverified candidates honestly; continuity methodology v1.3 scores structural surfacing separately from verification coverage and states that neither metric proves semantic accuracy. Exact live pairs are regression fixtures and no model call is required by the eval.
  - [x] Ordinary `expert health-check` claimed to be read-only but appended a health-check loop run, and its scheduled read-only payload could expose a `pending` run even though the command only proposed actions. Fixed 2026-07-11 by removing loop writes and `loop_run` fields from manual and scheduled audit-only paths. The scheduled action-plan contract is versioned as `deepr-health-check-action-plan-v2` because removing that field is a real contract change. Explicit `--archive-stale` mutation, confirmation-wait, and overlap paths retain durable loop records.
  - [x] Scheduled local maintenance could dispatch into an already-busy GPU or treat temporary contention as a failed run, with no durable retry guidance. Fixed 2026-07-11 for scheduled sync, sync-all, local route-gaps, and plan-backed compiled sync with a local recall embedder: a read-only best-effort GPU utilization probe classifies local capacity as free, busy, or unknown before engine construction; confirmed busy state records typed `capacity_unavailable` WAITING outcomes with 30m -> 2h -> 6h bounded retry guidance and never sleeps, kills work, or falls through to plan/API capacity. Busy artifacts preserve the requested operation and material flags as structured argv plus selected capacity/model metadata, so explicit-local guidance cannot contradict the deferred request. Missing or malformed platform support remains honestly unknown and does not disable local scheduling, resident VRAM is not a busy verdict, and explicit local work without `--scheduled` remains the operator override. Design: [scheduled-local-capacity.md](docs/design/scheduled-local-capacity.md).
  - [x] Generated expert memory cards suggested invalid placeholder commands such as `expert consult NAME`, and a written card still advertised the preview contract without stating that its only write was a derived view. Fixed 2026-07-11 with argument-safe quoted expert names, the real repeatable `--expert` consult syntax, and an additive `writes: derived_view_only` contract on written artifacts.
  - [x] The first four-expert local council dogfood ran for 373 seconds and ended at its output limit, but the OpenAI-compatible path looked for `finish_reason` on the response instead of the choice and labeled the partial answer `completed`. The missing tail also erased the structured agreement and disagreement fields, while a mandatory math section encouraged unsupported decorative formulas. Fixed 2026-07-11 by reading the provider completion reason from the correct shape, returning `truncated` plus `OutputLimit`, failing the trace and CLI exit status while preserving the partial artifact, putting dissent fields before prose, making quantitative analysis evidence-conditional, and allowing a larger `$0` local output bound without increasing metered or plan output limits.
    A follow-up with `qwen3.6:27b` then spent the full local output allowance in a separate reasoning field and returned empty visible content. Fixed in the same validation cycle with Ollama's supported local-only `reasoning_effort: none` request control. Reasoning-only responses remain one-call, no-fallback typed truncations or failures with a visible diagnostic, and their private reasoning is never used as the council answer.
  - [x] The same local council trace stored its initial collaboration block before runtime enrichment, so its durable output omitted both trace ids and capacity, incorrectly allowed metered fallback, and recorded the default automatic `max_experts=3` beside an explicit four-expert roster. Fixed 2026-07-11 by preallocating one trace id, attaching the returned local, plan, or API collaboration contract before the single append-only write, and exposing the public trace reference only after that write. Trace input now distinguishes automatic from explicit selection, preserves the requested automatic cap separately, and records the effective explicit roster size. Regressions compare durable and returned collaboration metadata for API, local, plan, and truncated synthesis paths without model calls.
  - [ ] Separate consult model completion from semantic acceptance. Live local portfolio councils on 2026-07-11 exposed both failure modes: a broad four-expert run ended `truncated` with partial dissent, while a compact relevant-roster retry ended `completed` but violated supplied project boundaries, returned no structured agreements or disagreements, and offered non-binary activities as `$0` tests. Add a bounded versioned repository-evidence packet, explicit role and relevance metadata, a structured decision/test/dissent result contract, deterministic checks only for that form, and human-anchored or measured-calibrated review for meaning. An unaccepted result remains a proposal artifact and cannot write beliefs, roadmaps, routing policy, or project state. The 2026-07-12 `deepr-deliberation-eval-v1` fixture report now proves eleven structural boundaries at `$0` and labels meaning `unreviewed`; it does not satisfy the remaining semantic-review gate. True multi-round deliberation stays gated on that review.
  - [x] Explicit Antigravity absorb printed the same automation-policy warning once inside the capacity selection reason and again as a standalone warning. Fixed 2026-07-11 by emitting the adapter note only when the already-rendered selection reason does not contain it. That historical explicit-only posture was later superseded by the current production execution block.
  - [x] Two overlapping explicit absorb runs for the durable-loop expert admitted the exact claim `A minimum viable expert loop requires durable state.` under different belief ids. The second process had loaded its belief snapshot before the first process committed, so within-run semantic dedup could not see the concurrent write. Fixed 2026-07-11 for the observed same-verb race with one non-blocking per-expert guard across CLI and MCP absorb. A colliding command exits `$0` before expert store, backend, or model construction. Dry-run previews use the same guard because a metered preview can settle profile cost even when it writes no beliefs.
  - [x] Replace verb-specific write guards with one per-expert knowledge-mutation transaction shared by absorb, sync, topic learn, gap-fill, and graph-commit apply. It must reload current state after acquisition and commit idempotently so different write verbs cannot overwrite one another from stale process snapshots. Fixed 2026-10-18 at the owning seam: every `BeliefStore` mutation now runs in one reentrant per-store cross-process transaction that reloads when another process committed, refuses to reload over unsaved edits, and refuses any save over an unseen snapshot; multi-step graph-commit apply and world-time marks hold one transaction. Verb locks remain for duplicate-work and spend prevention. The same change fixed a legacy `contradictions_with` migration that saved before the change window loaded, which could leave the store unreadable. Three concurrent processes writing 45 beliefs now lose none. Profile counters and per-verb sidecars keep their own write paths. See [the design note](docs/design/belief-store-write-transactions.md).
  - [x] Interactive local consult, absorb, and sync need phase-level progress with elapsed time, current bounded phase, cancellation state, and a durable trace reference. Busy-before-dispatch waits are now defensive, but a healthy multi-minute local generation still appears silent between dispatch and completion. Live scheduled-sync dogfood on 2026-07-12 made the ambiguity concrete: after 17 silent minutes over two due topics, the host could prove only that `engine.sync` still awaited Ollama under the configured one-hour local-call allowance. Stopping the local service unwound to a durable `$0` `tool_failure`, rejected both topic changes, and left their `last_synced` fields null, but the operator could not distinguish slow healthy generation from a stuck response without external process and socket inspection. Add periodic phase heartbeats plus explicit cancellation before calling this unattended path complete; do not shorten the generous local timeout merely to make slow owned hardware look failed. Fixed 2026-10-18 with one shared stderr heartbeat (`cli/run_progress.py`) every 30 seconds carrying the command-level phase, elapsed time, consult trace or sync loop-run id, and a Ctrl+C reminder, plus a cancellation line on interrupt; stdout and JSON are unchanged and timeouts are untouched. A live `qwen3.8:27b` consult reported at 30s and 1m and finished at 1m 04s; an interrupt at 12s printed the cancellation and the lifecycle journal ended `cancelled` in `synthesis`. Phases are command-level: per-topic progress inside one sync is not yet reported.
  - [x] Open a durable `running` consult trace before local or plan generation, append heartbeats and terminal state under the same id, and make cancellation ownership explicit. Fixed 2026-07-12 with a separate append-only `deepr-consult-lifecycle-event-v1` journal created before cancellable local discovery or backend dispatch. It records one shared final-trace id, monotonic sequence and elapsed time, process ownership, typed resumable and terminal states, logical-work or provider-call scope, finite dispatch/time/spend ceilings, observed and remaining spend, one-way capacity resolution, and no answer or private reasoning. The generic contract carries optional token and context bounds when a caller measures and enforces them; current one-shot consult omits those fields because it does not aggregate provider totals across internal calls. CLI and MCP share one transaction wrapper; the cumulative ceiling bounds awaitable setup and generation and is checked at lifecycle boundaries without backend fallback. Synchronous durable I/O is checked at the next checkpoint after it returns, while lock waits are bounded separately. Plan CLI cancellation kills and reaps an established process tree before propagation. A launch still pending after the bounded cleanup grace remains under a tracked owner and attaches explicit unconfirmed-cleanup state to the propagated cancellation. The final `deepr-consult-trace-v1` remains backward compatible.
  - [x] Consult safety audit found that stored perspective loading could run legacy belief-edge migration, canonical roster aliases could collide in the async dispatcher, JSONL traces lacked cross-process serialization, lock waits could freeze the async host indefinitely, cumulative elapsed work could resume past its ceiling, NaN budgets passed comparison-only validation, and truthy non-boolean A2A metadata could masquerade as metered approval. Fixed 2026-07-12 with exact-path read-only belief loading, pre-coroutine roster validation and a ten-expert explicit cap, bounded per-path thread plus OS file locks, one durable typed elapsed stop, path-safe contention that is retryable only before provider work begins, finite numeric validation across CLI, MCP, A2A, shared core, and lifecycle ceilings, and an exact-boolean A2A spend-intent gate.
  - [x] Cancelling a plan-quota consult after entering the CLI runner killed the process tree but bypassed quota and cost accounting. Fixed 2026-07-12 with one durable attempt id per call, exactly one idempotent unknown-usage quota observation after the dispatch boundary, a matching `$0` cost event when canonical cost storage succeeds, no event before dispatch, and unchanged `CancelledError` propagation after cleanup. A canonical cost write failure remains attached to the cancellation with its attempt id while the quota observation stays durable.
  - [x] Metered council synthesis reserved a consult budget without proving the serialized request fit its synthesis slice, inherited SDK retries, and returned `$0` after ambiguous response, parsing, usage, or cancellation failures. Fixed 2026-07-12 with exact provider/model pricing, exact OpenAI cached-token splits when provider usage exposes them, conservative labeling when cache details are absent, a serialized-input plus protocol/output token ceiling before dispatch, zero retries on Deepr-created SDK clients, exact full-budget reservation that cannot bypass the absolute per-operation ceiling, and idempotent conservative settlement that requires a canonical ledger append after the dispatch boundary. Ledger failure blocks ordinary completion or remains attached to cancellation without marking settlement complete. Deepr's Anthropic request sends no cache-control block, including no one-hour cache write; injected clients remain caller-owned. Unknown pricing and unaffordable synthesis fail before client dispatch; local and plan-quota synthesis remain `$0` and unchanged.
  - [x] A final lifecycle adversarial pass found that elapsed errors were advertised as retryable after provider dispatch, critical progress checkpoint errors were swallowed by the council's best-effort callback wrapper, durable writes blocked the async host, settled cancellation cost was absent from lifecycle progress, raw storage I/O leaked local paths through generic MCP errors, and the published start-event reason rule was weaker than runtime validation. Fixed 2026-07-12 with dispatch-aware elapsed retryability, awaited fatal progress propagation that cancels sibling work, serialized off-loop lifecycle writes with no hidden late writer, bounded settled-cost transfer through cancellation and timeout, distinct path-safe lock and I/O errors with partial-write ambiguity, and matching schema conditions for initial and resumed starts.
  - [x] An externally terminated sync could leave partial source-pack artifacts but no loop record because sync wrote its first snapshot only after engine completion. Fixed 2026-07-11: non-dry single-expert sync and each locked sync-all attempt append a RUNNING snapshot before engine construction, then append completion or caught-failure state with the same run id. Caught failures preserve settled non-negative spend exposed by the error chain in the failed snapshot and sync-all rollup. A hard termination now leaves durable interrupted-work evidence for loop-status and recovery tooling, while dry runs remain write-free and a failed RUNNING write blocks dispatch.
  - [x] `expert sync-all --dry-run` still reloaded profiles through a migration-persisting path and constructed normal engines and absorbers, so a successful preview could rewrite profile or belief state without taking the skipped overlap lock. Fixed 2026-07-22 with one pure preview builder over the read-only preflight subscription snapshot. Preview now bypasses profile reload, provider-client, absorber, engine, belief, lock, loop, heartbeat-request, and artifact construction, identifies its mode in human and JSON output, and has whole-tree byte regressions for missing and migratable belief state.
- [x] Browser expert chat silently opened each Socket.IO turn with a hardcoded `$10` API budget, ignored the requested chat mode, and discarded the session after a successful turn so follow-ups and slash commands could not share state. Fixed 2026-07-11 with an API-only public contract that requires a positive configured ceiling plus two explicit metered-cost acknowledgements before provider construction, applies the selected mode, reuses one serialized per-socket session, prevents budget increases above the approval, and closes the session on explicit end, disconnect, or terminal failure. The REST fallback now enforces the same fail-closed contract; browser local and plan parity remains explicitly unsupported rather than silently falling through to API capacity.
- [x] Live capacity-guidance validation described an explicit `--plan` request as able to fall back to metered API capacity and told operators that revoking a local admission automatically caused metered fallback. Fixed 2026-07-12: the read-only outlook now states that explicit local and plan selections never fall through, missing automatic cheap capacity is reported without guessing whether the concrete command will wait, require explicit metered approval, or refuse, and revocation directs the operator to a fresh `capacity next` inspection before any metered-capable run.
  - [x] Browser `chat_stop` only muted new tokens while the provider coroutine kept running and could still save and emit completion, and the frontend treated every turn longer than 60 seconds as lost even though deep modes advertise 5-20 minutes. Fixed 2026-07-11 by cancelling the in-flight coroutine on its owning event loop, explicitly requesting cancellation for accepted background provider jobs, closing provider and cost-session resources before `chat_cancelled`, suppressing save and completion after cancellation, and holding a durable per-turn ceiling that refunds before dispatch or settles conservatively after ambiguous dispatch. The UI now keeps long-running work attached without an artificial short timeout and preserves partial text only after the server acknowledges Stop. Legacy returned provider-error strings are typed as terminal failures before browser save or completion, and optional follow-up suggestions now reserve a bounded 200-output-token call, settle usage or ambiguous cost, and skip when the approved session ceiling cannot cover them.
  - [x] `capacity probe-plan copilot --json` could dispatch without acknowledgement, while acknowledged Copilot probe, sync, and absorb calls wrote `$0` plan events even though Copilot bills per token. Fixed 2026-07-11 by making every metered-at-margin plan adapter fail before probe or client construction until adapter-specific estimation, durable reservation, usage settlement, and canonical cost-ledger support exist. Human, JSON, `-y`, and retained compatibility flags all enforce the same nonzero result; non-metered plan adapters are unchanged.
  - [x] `expert absorb --plan codex` surfaced only the beginning of a long CLI stderr stream, so the Codex banner displaced the terminal failure cause, and nonzero, timeout, or empty-output dispatches left no canonical `$0` attempt event. Fixed 2026-07-11 by returning a bounded credential-redacted stderr tail with prompt-overlap suppression, recording exactly one cost event for every eligible plan dispatch, and distinguishing successful usage, terminal exhaustion, unknown-usage attempts, and processes that never launched in quota state. Direct probes now own the same accounting, and fleet visibility reports an ambiguous failed dispatch as `attempt_failed` rather than active.
  - [x] The next Codex plan retry exposed its terminal cause correctly but classified `You've hit your usage limit. Try again at 9:20 AM.` as an unknown-usage attempt because the adapter knew only older limit signatures and relative reset durations. Fixed 2026-07-11 with an error-channel-only Codex signature and host-local absolute-clock parsing. The parser chooses only a unique future OS-resolved instant, handles tomorrow and DST offset changes, stores UTC, and leaves ambiguous, nonexistent, or unavailable local clocks unknown instead of guessing.
  - [x] The web background poller queried and cleaned every persisted job through the OpenAI adapter even when `ResearchJob.provider` named another owner, while the OpenAI-only dashboard submission route accepted Gemini, xAI, and Anthropic model identifiers. Fixed 2026-07-11 by making the recorded provider authoritative for polling, terminal settlement, cancellation, and cleanup; unknown or unavailable adapters remain active and observable without fallback. Single and batch web submissions now reject non-OpenAI model families before reservation or provider construction and persist `provider="openai"` explicitly. The CLI web launcher also refuses non-loopback Werkzeug instead of always forcing its unsafe-production override.
  - [x] Direct `python -m deepr.web.app` startup validated a safe loopback bind and then passed `allow_unsafe_werkzeug=False`, so current Flask-SocketIO could reject the intended development server. Fixed 2026-07-11 with one loopback-validating startup helper that enables the Werkzeug override only after that check; non-loopback direct startup still fails before server construction.
  - [x] Live browser-chat validation exposed six connected trust failures: the page initialized a `$0.50` ceiling above the server's `$0.20` maximum, a terminal provider error left only the user message plus a transient toast, conservative ceiling settlement was mislabeled as reported actual cost, the durable hold used the expert's local profile model instead of the routed API model, the OpenAI SDK silently retried the same 429 twice behind one Deepr reservation, and `costs show --daily-limit 2` displayed a persisted `$10` limit. Fixed 2026-07-11 by initializing and clamping the input to the loaded server maximum, retaining a failed assistant entry with explicit re-confirmation guidance, labeling conservative unaccounted-ceiling settlement and its known-cost math, selecting and validating one exact turn target before both reservation and dispatch, failing closed on unknown or mismatched identity, constructing OpenAI and Anthropic expert-chat clients with SDK retries disabled, and applying command-line display limits after persisted dashboard state loads.
  - [x] The same browser-chat run wrote its thought-stream audit and created memory and graph directories below a raw display-name directory while the expert profile and beliefs lived below the canonical slug, silently splitting one expert across two paths. An audit found the same defect class in feedback, prompt-optimization, knowledge-consolidation, direct knowledge-graph, LazyGraphRAG, hierarchical-memory, and document-reconstruction defaults. Fixed 2026-07-11 by routing every default through `canonical_expert_dir` while preserving explicit storage-directory overrides. `deepr expert migrate-legacy-state NAME` is a no-provider, dry-run-by-default repair for one exact profile identity and a closed set of known runtime artifact names plus projected-empty known directories; apply copies, flushes, verifies, then removes each source, refuses differing collisions before any move, and leaves unknown content and other experts untouched. The already exercised `migrate-thought-logs` name remains a hidden compatibility alias. Historical state is not migrated automatically.
  - [x] Cost Intelligence showed nonzero monthly, daily, and all-time canonical-ledger totals while its model card claimed `No spending data yet`. The breakdown endpoint already returned current canonical-ledger model events, but the frontend collapsed a loading or failed query and a genuinely empty range into the same misleading state. Fixed 2026-07-11 with distinct loading, retryable error, populated, and empty-range states plus an endpoint regression proving model-attributed and unknown-model events reconcile from the canonical ledger.
  - [x] The append-only browser-chat accounting correction preserved the conservative `$0.20` total and named the routed `gpt-5.2` model, but provider/model breakdowns still charged the original local-profile model and counted the zero-dollar correction as another call. Fixed 2026-07-11 with a reconciliation-aware derived attribution view. It accepts only a unique earlier idempotency target and schema-valid zero-adjustment metadata, applies provider changes only when both original and routed providers are explicit, rejects malformed or ambiguous corrections, and leaves raw events plus all dollar totals unchanged. The exact live ledger shape now attributes `$0.20` to `gpt-5.2`, one call, while the canonical two-event history remains append-only.
  - [x] Unit CLI runs populated the workspace `queue/research_queue.db` despite the autouse `DEEPR_DATA_DIR` isolation fixture, leaving 323 queued zero-attempt `test query` rows with stale reservation metadata. Both legacy config loaders and no-path `SQLiteQueue` callers had hardcoded the legacy path even though the runtime-root contract says queues relocate. Fixed 2026-07-11 with one precedence contract: explicit `DEEPR_QUEUE_DB_PATH`, then `<DEEPR_DATA_DIR>/queue/research_queue.db`, then the legacy path when neither is configured. The autouse fixture now pins both runtime and queue roots; a CLI regression proves a sentinel workspace queue remains byte-for-byte unchanged. `deepr doctor` inspects the actual `research_queue` schema in read-only SQLite mode and warns on queued zero-attempt rows older than 24 hours without deleting or cancelling anything. The 323 existing user queue rows remain untouched for operator review.
  - [x] The full unit suite's handoff-only hallucination-risk test also loaded a live high-stakes consult trace from `~/.deepr`, producing two signals instead of one because the default trace resolver ignored the configured runtime root. Fixed 2026-07-11 with explicit-path precedence, `<DEEPR_DATA_DIR>/consult_traces/consult_traces.jsonl` when a runtime root is configured, and the existing per-user path only when no override is configured. The regression proves both test isolation and backward-compatible operator storage.
  - [x] Four dogfood experts had verified live beliefs and fresh continuity events but retained a null `knowledge_cutoff_date`, so health-check reported critical staleness while continuity reported fresh evidence. Fixed 2026-07-11 with one completion-observation freshness contract across absorb, topic learn, sync, graph commit, corpus/vector ingestion, MCP, chat, learner, reflection follow-ups, and gap fills. Accepted or contested writes advance both freshness fields and regenerate only Deepr-derived messages; replayable source-backed current syncs may also advance them. Dry runs, all-rejected absorption, under-ready evidence, failures, empty imports, and ungrounded no-change markers do not. Partial file learning records only successful uploads. The cost-$0 `expert reconcile-freshness` command previews by default and can repair profile metadata only from accepted append-only events for currently live beliefs, without provider calls or belief changes.
- [ ] Bug-hunt findings (2026-06-30, expert-chat cost-safety sweep):
  - [x] Anthropic-style expert-chat usage settled as `$0` when registry pricing lookup failed, even though the request had consumed metered input, output, cache-write, or cache-read tokens. Fixed 2026-06-30 by moving Anthropic chat settlement to conservative default pricing on lookup failure and adding regression coverage for nonzero fallback accounting.
  - [x] Legacy `expert fill-gaps` and the web fill-gaps endpoint could construct metered OpenAI-backed gap filling from the old path instead of steering users to local/plan-first `route-gaps --execute`. Fixed 2026-07-01: CLI `fill-gaps` now requires `--api`, unattended `--yes` requires `--confirm-metered-cost`, the web endpoint requires `allow_metered_api` plus `confirm_metered_cost`, and health-check/doc recommendations point to `route-gaps --execute --scheduled`.
  - [x] Generated external Distillr telemetry under `library/.distill/telemetry.jsonl` was tracked in source and contained provider-usage records from historical xAI runs. Fixed 2026-07-01 by removing the generated file from the repository, ignoring `library/.distill/`, and adding a hygiene regression that fails if external runtime telemetry is tracked again.
- [x] GitHub CodeQL security findings (2026-06-30): open CodeQL alerts on main were triaged and fixed. Portrait generation now refunds reserved cost and returns a generic error without re-raising provider exceptions through Flask, citation validation reads markdown documents only after resolving them under the expert documents root, and `deepr mcp agent-guide --json` redacts bearer tokens and refuses unrecoverable JSON-only key creation. Regression tests cover all three fixes.
- [x] Surprise image-spend guard (2026-06-30): portrait generation now auto-selects only a local `$0` image endpoint. OpenAI, Gemini, and xAI image APIs are explicit paid provider choices, or require the single premium auto opt-in `DEEPR_ALLOW_METERED_IMAGE_AUTO=1`; provider-specific image auto env vars are ignored; existing portraits are skipped unless regeneration is forced; metered web and CLI requests must acknowledge the estimate; CLI `--yes` is not enough for metered image dispatch unless paired with `--confirm-metered-cost`; and CLI portrait generation now uses the same reserve, settle, and refund cost gate as the web endpoint before any provider dispatch.
- [x] API-backed expert profile setup warning (2026-06-30): `deepr expert make` now previews the metered provider, selected upload size, and hosted-vector-store storage estimate before provider construction, and unattended API-backed profile creation requires `--confirm-metered-profile` with `--yes`. Local `expert make --local` remains the `$0` profile setup path for no provider calls.
- [x] Live-validation finding (2026-07-11, expert dogfood cost audit): API-backed `expert absorb` and the shared legacy sync absorption path dispatched extraction, contradiction, dedup, and optional adjudication model calls without one enforceable run ceiling or exact aggregate result; MCP added only a process-local estimate and sync omitted dynamic absorption spend from its budget. Fixed 2026-07-11 by moving per-dispatch durable reservation and provider-usage settlement into `ReportAbsorber`, applying one caller-supplied ceiling across every dynamically routed semantic call, deriving the provider's `max_completion_tokens` from exact registry pricing plus a conservative input bound, routing `ConflictResolver.resolve` through the same fail-closed completion seam, returning settled aggregate `actual_cost`, and using it for sync, gap-fill, MCP, CLI, OKF, and profile totals. Unknown pricing and oversized prompts fail before client construction; paid previews and failures retain settled spend, hidden SDK retries remain disabled, duplicate MCP ledger writes are gone, and explicit local/plan execution remains `$0`.
- [x] Live-validation finding (2026-08-12, attended expert absorb): the six correctly settled model calls had no active or unresolved hold, but `costs doctor` classified their $0.011031 as unexplained because it tried to join every generic `research_completion` event to a research report directory. Fixed 2026-08-12 by recognizing only the exact paired `expert_absorb.*` source and `research_expert-absorb-*` task identity as an intrinsic `expected_non_report` disposition. The ledger remains append-only, the provider receipt stays visible, expert state is the durable output, and a partial or mismatched identity remains unexplained or lost-artifact for review.
- [x] Live-validation finding (2026-08-13, README dashboard capture): `DEEPR_COST_DATA_DIR` isolated the canonical ledger and reservations but the attended-grant file still used the general runtime-data root. A screenshot process could therefore write grant authority beside live user data while binding it to an isolated ledger. Fixed 2026-08-13 by colocating the grant with canonical cost state and adding a regression test that proves the override moves the grant too.
- [x] Live-validation finding (2026-08-13, README dashboard capture): a temporary process-only `DEEPR_MAX_COST_PER_DAY` or `DEEPR_MAX_COST_PER_MONTH` override was folded into the immutable checkout `.env` provenance record. Returning to the unchanged file values then looked like a forbidden widening and blocked configuration loading. Fixed 2026-08-13 by registering only values parsed from the validated checkout file while applying process limits independently at runtime, with a regression that clears the temporary caps and proves the unchanged checkout remains valid.
- [x] Live-validation finding (2026-07-11, stale research queue audit): 323 zero-attempt queued rows referenced reservation IDs absent from the durable reservation store. No production worker consumes `QueueBackend.dequeue`, so those rows had no automatic provider path, but the modern CLI trusted its in-memory reservation and the shared dispatcher checked only an ID rather than restoring exact queued authority. Fixed 2026-07-11 by verifying persisted reservation ID, job ID, provider, model, and held maximum against one active job-owned row immediately before queue claim. Missing, closed, or mismatched authority fails before provider submission; a transient store read failure remains queued and retryable. Queue inspection is read-only and the historical database was not mutated.
- [x] Live-validation finding (2026-07-11, conflict-resolution cost audit): CLI `expert resolve-conflicts` and the matching web mutation endpoint treated `budget` as a pair-count hint while contradiction detection, single-provider adjudication, and consensus could dispatch without durable reservation or canonical settlement. Fixed fail-closed on 2026-07-11 by blocking both surfaces before expert-store or provider construction and pointing operators to the `$0` contested view.
- [x] Live-validation finding (2026-07-11, cross-platform release packaging): the deterministic frontend archive normalized timestamps and permissions but preserved Windows CRLF in generated text, inherited Python's platform-specific ZIP creator field, relied on zlib output, and sorted `Path` objects with platform-specific case semantics. The Windows-built payload therefore differed from the Linux CI rebuild even when member content matched. Fixed 2026-07-11 by normalizing generated text assets to LF, pinning Unix creator metadata, storing intermediate entries without compressor variance, sorting case-sensitive POSIX archive names, and regression-testing mixed-case CRLF and LF inputs plus the full metadata contract. Wheel and sdist transport remain compressed.
- [x] Live-validation finding (2026-07-12, direct benchmark entry point): the supported CLI blocked live provider benchmarks, but invoking `scripts/benchmark_models.py` directly could still reach provider validation, evaluation, and judge calls. Its documented no-call `--dry-run` also ran optional network model discovery. Fixed 2026-07-12 by applying the same fail-closed v2.36 admission before direct provider preflight, preserving `$0` prompt and stored-ranking paths, preventing discovery during dry-run, and regression-testing both boundaries.
- [x] Live-validation finding (2026-07-12, standalone utility cost audit): `scripts/analyze_doc_gaps.py` loaded `.env` and constructed an OpenAI client before any shared spend gate, while `scripts/discover_models.py --llm` auto-selected an available metered provider and issued a model request without reservation or canonical settlement. Fixed 2026-07-12 by applying the central fail-closed metered mutation gate before documentation-analysis credential loading and before LLM discovery preflight, protecting the direct LLM-discovery Python seam, preserving offline registry display and read-only provider model-list discovery, and regression-testing that no gated path reaches environment, client, registry, or model work.
- [x] Live-validation finding (2026-07-12, AWS hosted research cost audit): authenticated `POST /jobs` wrote an unreserved paid-research job to DynamoDB and SQS, and the Fargate worker independently imported and constructed a provider for any queued message without restoring durable reservation authority. Fixed 2026-07-12 with the dependency-local `aws_metered_research_accounting_unavailable` gate at both boundaries. The API returns a typed HTTP 503 before body parsing, job-id allocation, or durable writes; the worker marks and acknowledges legacy queued work before provider import or construction, with a second guard inside direct execution. Deployment validation now proves the block without enqueueing a job, and regressions assert no prompt, model, secret, or path reaches the public error or status update.
- [x] Live-validation finding (2026-07-12, expert chat command audit): interactive `deepr expert chat` could dispatch slash commands before a normal turn reached the standalone metered-chat gate. `/plan` constructed an unreserved OpenAI client, `/council` could enter paid synthesis without the supported consult approval flow, legacy `/learn` reached hosted file and vector storage, and `/synthesize` used two process-local check-then-record calls. Fixed 2026-07-12 by gating the CLI before session construction and independently gating task-planning, council, hosted-vector upload, and both knowledge-synthesis call seams. Explicit local or plan query and consult remain the supported alternatives.
- [x] Hosted-CI finding (2026-07-12, cross-platform Click wrapping): the API-consult zero-budget regression searched raw output for `positive value`, but Linux Click wrapped the two words across a newline while Windows kept one line. Fixed 2026-07-12 by normalizing whitespace only in the assertion, preserving the exact user-facing error and passing the same contract across Python 3.12, 3.13, and 3.14.
- [ ] Restore direct conflict resolution only after detection, each adjudication, and every consensus provider call share one explicit confirmation, deterministic request bound, durable run ceiling, exact aggregate settlement, and mutation audit contract. Prefer local or explicit non-metered plan capacity before any metered API route.
- [ ] Bug-hunt findings (2026-06-17, async/test sweep):
  - [x] `AsyncTaskDispatcher` leaked coroutine objects when tasks were cancelled before they started (cost guard, dependency failure, timeout, or `cancel_all`), producing unawaited-coroutine warnings and keeping stale handles in results. Fixed by closing unstarted coroutines on every cancellation path, clearing coroutine handles before awaits, assigning timeout reasons after worker cancellation, and adding regressions for cost-guard and dependency-failure cancellation.
  - [x] Blob-backed report storage did not enforce the same `job_id`/`filename` namespace validation as local storage, so slash/traversal segments could confuse blob listing, deletion, and ownership semantics. Fixed 2026-06-17 by validating blob job IDs and filenames before every blob-name or prefix construction, skipping malformed legacy blob names in listings, and tightening local filename rejection for empty, dot-only, and NUL-containing names.
  - [x] Local report lookup used substring matching against human-readable report directory names, so very short or slug-like `job_id` values could resolve to an unrelated report directory. Fixed 2026-06-17 by requiring exact legacy directory matches or stable generated suffix matches only; short custom IDs now save to exact legacy directories instead of unreadable fuzzy-match-only names.
- [ ] Live-validation findings (2026-06-14, $0 CLI walkthrough with real keys):
  - [x] Runtime artifact roots still had hardcoded benchmark, trace, portrait,
        report, and MCP-state paths that could split local state when
        `DEEPR_DATA_DIR` or `DEEPR_REPORTS_PATH` was configured. Fixed
        2026-06-29 by routing the affected writers and readers through the
        configured runtime data root or reports root, adding regression tests,
        and validating the full unit coverage gate at 83.43%.
  - [x] Tests polluted the user's real `data/experts/` (found via `expert list` showing `MagicMock`, `test_expert`, and stray dirs - the smoking gun `MagicMock/Test Expert.name/`). Any test building an expert/belief store/memory with no explicit dir wrote into the real store; `experts_root()` was the one isolation the conftest lacked. Fixed: autouse `_isolate_runtime_data_root` fixture (`DEEPR_DATA_DIR` -> per-test tmp) + regression test; leaked dirs cleaned. Same class as the cost-ledger pollution.
  - [x] `eval continuity` on an expert that exists but has no beliefs yet said "Create or learn an expert first" (misleading - it exists), and probing a typo'd name created an empty belief dir (BeliefStore constructor). Fixed: profile existence check first (read-only); accurate per-case messages ("not found" vs "no beliefs yet, synthesize..."). Regression-tested.
  - [x] `costs doctor` cried wolf: "Cost log exists: FAIL -> Issues found (1/3)" on a healthy ledger-only setup. `cost_log.json` is a derived view (regenerable from the canonical ledger), so its absence is not a failure. Now informational; "All checks passed (3/3)".
  - [x] No-surprise-bills: `ExpertChatSession` did `self.budget = budget or 10.0`, so an explicit `budget=0.0` ("do not spend") silently became a $10 ceiling (0.0 is falsy) - hit a `--budget 0` CLI caller or an agent passing 0. Fixed: distinguish `None` (default $10) from `0.0` (honored); flip MCP `query_expert` default 0.0 -> None so unspecified still defaults sanely. Found via `deepr mcp test`. Regression-tested.
  - [x] Minor: `deepr search "query"` returned a confusing "No such command" instead of the canonical `deepr search query "..."`, and `expert list` showed name and description on adjacent indented lines. Fixed 2026-06-19: bare search terms now dispatch to the query command, preserving query options, and `expert list` labels name/description fields. Regression-tested.
- [ ] Live-validation findings (2026-06-12, $0 lifecycle/roster run):
  - [x] `deepr budget safety` crashed with KeyError('percent_used') on every invocation - `get_spending_summary` never carried the fields the renderer reads (contract drift, no rendering test). Fixed at the source with the full contract regression-tested; `CostSafetyManager` limits now also honor the same `DEEPR_MAX_COST_PER_DAY/_MONTH` env caps the research gate reads (one knob, every spender), clamped to the absolute ceilings.
  - [x] Dev .env leaked into the suite: settings/config tests asserted file values that env overrides beat by design; live Azure integration tests ran (and attempted submission) on any machine with credentials configured. Both fixed: suite-wide `_isolate_budget_env` autouse fixture, and live tests now need the explicit `DEEPR_RUN_LIVE_TESTS=1` double opt-in.
  - [x] Daily spend bucketing looked UTC-keyed while ledger timestamps carried local offsets: a 17:50 PDT job showed in the next UTC day's "Today's Spending" inconsistently across dashboard paths. Fixed 2026-06-17: dashboard aggregation now uses a documented UTC convention for daily totals, monthly totals, and date-range filtering, with offset-boundary regressions.
  - [x] Two report roots in active use (found via the result-detail screenshot showing "No report content available" for a completed $3.20 job): config-driven components (CLI run.py, web app) resolved `results_dir` = `data/reports`, while `context_index` defaulted to `reports/` (and `LocalStorage()` no-arg too, used by `prep`/`team`/`retrieve_expert_reports`; `company_research` even fell back to a third root, `results`). Fixed 2026-06-12: every no-arg default now resolves through `load_config()["results_dir"]` (one root, env `DEEPR_REPORTS_PATH` honored everywhere); `deepr migrate consolidate` moves legacy `./reports` content into the configured root (merges dir collisions one level, never overwrites); `ContextIndex` warns when orphaned reports sit under the legacy root; regression tests cover root agreement, env flow, save-then-scan visibility, and web-API retrievability of a saved report.
- [ ] Live-validation findings (2026-06-11, sub-$5 end-to-end run):
  - [x] Learner job durability (corrected severity: the in-process poll/integrate loop does complete and integrate reports; the gap was *interrupted* runs): submitted jobs are now recorded in the local queue (`learn-<id>`, PROCESSING with the provider job id) so `deepr status`/`list` see them and an interrupted run is recoverable; terminal states and cost sync back to the queue record; polling that stops early lists the still-running jobs honestly.
  - [x] Learner summary bookkeeping: the final "Learning Complete" report always said "Completed: 0 topics / 0.0%" because the poll loop never credited `progress.completed_topics`. Job-to-topic mapping (`LearningProgress.job_topics`) now credits completed/failed topics so the summary reflects reality.
  - [x] Learner UX: `generate_curriculum` now refuses budgets below the minimum viable learning budget ($0.15: generation overhead + one focus topic) BEFORE the first paid call, so an unaffordable plan costs $0 instead of ~$0.10-0.30 of generation/discovery spend followed by every topic being skipped.
  - [x] Windows console encoding: fixed globally at the CLI entry point (stdout/stderr reconfigure to UTF-8 with replacement on Windows) - closes both the `costs timeline` crash and the `research -h` crash from the external-agent run below.
  - [x] Contradiction heuristic precision: fixed 2026-06-14 with an entailment-shaped contradiction screen at absorb. The lexical heuristic now routes candidates into a cheap model verdict instead of minting phrasing-level false contested beliefs. Health-check parity and verdict calibration remain tracked under v2.15 evidence work.
- [x] External-agent live validation (2026-06-11, second wave): another app drove deepr headless and surfaced six front-door findings - documented-but-missing `--budget` flag, cp1252 help crash, `--auto` pairing web-search with a tool-rejecting model, zombie QUEUED job after total failure, explicit `-m` silently overridden by routing, and a deprecation warning citing a retirement date that had passed without the retirement. All six fixed with regression tests, plus the no-surprise-bills audit they triggered (the `-y` budget-gate bypass, the uncapped cautious-mode auto-approve, the fail-open web gate). Details in the changelog. The meta-lesson stands: every external live run has found real bugs the suite could not.

---

## Non-Goals

Explicitly out of scope:

- **General-purpose chat** - Expert chat is domain-focused; for open-ended conversation, use ChatGPT, Claude, Gemini, etc.
- **General workflow orchestration** - Deepr is a specialist role, not a company or cross-project task orchestrator. It may own bounded resumable domain episodes with cumulative limits, durable observations, and separately admitted memory revisions. External hosts own general scheduling and external actions. [ADR 0008](docs/decisions/0008-persistent-domain-agent-boundary.md) and the [harness boundary](docs/design/agentic-harness-boundary.md) supersede the former synchronous-only restriction without widening current runtime authority.
- **Guaranteed instant deep research** - Bound effort to the question. Simple expert reads should be responsive; investigations may take longer and must expose progress, limits, and resumable outcomes.
- **Universal cost or quality promises** - No fixed price guarantees comprehensive expertise. Owned-local provider cost, hardware use, latency, and review effort are distinct. There is no automatic metered fallback.
- **Mobile apps** - CLI and web dashboard cover the use cases
- **Unreliable features** - Nothing ships until it works consistently

## Contributing

We welcome contributions. Here's where help is most valuable:

| Area | Examples | Impact |
|------|----------|--------|
| **Agent interoperability** | A2A protocol, MCP resources/prompts/sampling, skill portability | High |
| **MCP client mode** | Client connections, profiles, async tasks, elicitation | High |
| **First-party integrations** | Recon grounding, Distillr corpus import, Primr company analysis | High |
| **Expert intelligence** | Reflection loop, graph memory, dynamic tool selection, guardrail mode | High |
| **Expert quality loop** | Corpus import, skill auto-gen, expert diffs, efficacy scoring | High |
| **Testing** | Integration tests, provider mocks, 80% coverage | High |
| **Platform hygiene & DX** | Deprecations, lint enforcement, test collection stability, secret redaction, version truth, CI signals | High |
| **Web dashboard** | Operational analytics, anomaly alerts, cost frontier | Medium |
| **Provider resilience** | Legacy deprecation handling, routing preview, A/B shadow | Medium |
| **Security** | Permission boundaries, sandboxing, isolation | Medium |
| **Documentation** | Examples, tutorials, API docs | Medium |

**Before contributing:** follow the [operating manual](CONTRIBUTING.md) for
issue framing, command scopes, tests and release acceptance. Its source-scoped
checks and normal staged-file hooks avoid rewriting unrelated fixtures.

Most impactful work is on the intelligence layer (prompts, synthesis, expert learning) rather than infrastructure.

## Version History

Completed release history lives in [docs/CHANGELOG.md](docs/CHANGELOG.md), with
Git tags and GitHub releases as the published commit references. Current main is
v2.51.32. The active release plan governs work and future criteria; older
phase notes retained below it are historical context, not a competing sequence.
Completed items move to the changelog at release.

The active dependency ladder is [Active Release Plan](#active-release-plan).
Completed release history and superseded planning live in the changelog and
published Git references; retained older notes do not establish current
capability or override the active sequence.

---

**Questions?** Open a [GitHub Discussion](https://github.com/blisspixel/deepr/discussions) or check the [documentation](docs/).

[Apache 2.0](LICENSE) · [GitHub](https://github.com/blisspixel/deepr)
