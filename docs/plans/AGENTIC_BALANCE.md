# Agentic balance: workflow vs agent (what deepr hardcodes vs what it lets the model decide)

Status: design principle, 2026-06-13. Cross-cutting; governs how every deepr
surface splits work between deterministic code and model judgment. Grounded in a
cited, adversarially verified literature pass (June 2026). The checks-specific
instance of this principle is
[checks-deterministic-vs-agentic.md](../design/checks-deterministic-vs-agentic.md);
this doc is the general axis it sits under.

**Living doc - keep it current.** This is the reference the roadmap points every
rule-vs-agentic decision at, so it is only useful if it stays accurate. When you
add a surface, change where a determinism boundary sits, or learn something new
about what does or does not belong in a rule, update the surfaces table and the
invariants below in the same change. A stale agentic-balance doc is itself a
brittle rule - it encodes a boundary that no longer matches the code.

## Persistent expert session boundary, 2026-10-29

[ADR 0008](../decisions/0008-persistent-domain-agent-boundary.md) permits bounded
domain work to persist across invocations in the target architecture. The
[persistent expert design](../design/persistent-expert-agent.md) is not shipped
execution authority. Models choose relevant memory, inquiries, tool proposals,
hypotheses, and candidate knowledge/procedure revisions. Code enforces admitted
tools, cumulative limits, ownership, exact observations, version checks, and
writes. Review judges useful work, source meaning, scope, revision, and transfer.

An episode checkpoint is not memory admission. Temporal filters enforce which
records are eligible; they do not decide which conflicting source is right.
Graph or embedding similarity routes attention; it cannot conclude causation,
contradiction, quality, or correct procedural transfer. Personality and user
preferences do not change truth or permissions. No background learner, host,
or imported skill may bypass the shared authority.

## The axis

The attended OpenRouter transaction requires fresh public metadata for its
one exact slug after confirmation and before opening a budget transaction.
The existing deterministic catalog verifier checks the route, limits and
prices. Failure or ambiguity stops the request. An eligible observation
grants no spend authority. Never let model judgment raise caps, substitute
an upstream, or override account controls.

Historical brief reuse requires a completion timestamp bound to the exact
synthesis. A later study cannot establish when an earlier brief existed.
The binding checks version and time, leaving interpretation to review.

Cross-project handoff checks explicit authorization before opening a profile.
Code enforces exact origin and source selection, verifies retained text and
withholds positions with missing or ambiguous links. New position versions
keep their own source digests. Later studies cannot supply missing history.
Reviewers decide whether
the evidence supports the position and whether it transfers to the new project.

For stale briefs, recorded supersession and scoped additions order the
fallback sources. Token overlap locates a bounded literal window, and its
hash enters the delivery manifest only if the window fits. Neither signal
resolves disagreement or establishes which advice applies. See
[crowded evidence](../design/crowded-evidence.md).

Experimental opt-in Python preparation now reaches the shared CLI/MCP
transaction. Deterministic code guards request form, trusted caller identity,
canonical expert permission, private storage, exact captured evidence and
projection identities, cumulative resource ceilings, duplicate claims, expiry,
child lifetime and canonical-state drift. Model judgment chooses assumptions,
necessary admitted checks and their interpretation; code does not conclude
relevance, contradiction, entailment or useful advice from lexical rules or
matching hashes. Final-message receipts remain outside frozen packet identity.
Default consultation remains stored-only; fixture-backed integration does not
establish live-source or semantic acceptance. Fixed field meanings, the NOT
CHECKED list, absent-field records and PEP 440 listing order are form
disclosures in the delivered view; they judge no relevance, support or answer
use. See the [preparation contract](../design/prepared-consultation.md).

Report-absorption deduplication requires an explicit SAME model verdict for
every routed merge. Lexical proximity, disabled verification and unknown
verdicts cannot grant write authority. A staged target id/text binding is
rechecked against the actual merge target under the existing store lock;
changed or different targets preserve separate claims. Parsing and identity
checks guard the write, not equivalence. Judge accuracy is still unqualified.
See [absorption deduplication admission](../design/absorption-dedup-admission.md).

Terminal roles, diagnostic status words and command-hint prefixes guard
presentation form. They project recorded result states without changing
eligibility, spend authority, evidence or judgments. Source style guards do not
classify prose or answer quality. See [terminal roles](../design/terminal-roles.md).

Embedding roles and profiles are input-format contracts chosen explicitly or by
recognized model identity. They do not classify text meaning. Vector dimensions,
profile staleness, current owned-local proof and durable attempt receipts guard
form and side effects. Published relevance labels drive retrieval metrics;
neither those metrics nor a green suite qualifies advice or promotes a default.
See [local embedding profiles](../design/local-embedding-profiles.md).

Optional consult routing additionally pins embedding digest, resolved profile
and dimensions across query/document calls and later attempts. Routing receipts
reference canonical local attempts and distinguish configured/effective routes,
unknown usage and routing/answer/total timing. Identity mismatch chooses the
disclosed lexical fallback; these are form and accounting checks, never semantic
review or authority to promote routing defaults. See
[consult embedding routing](../design/consult-embedding-routing.md).

Native local generation accounting guards side effects: each completion writes
content-free intent, dispatch and terminal events at the shared transport seam.
Unavailable durable accounting blocks dispatch or surfaces an unsettled result;
inspection preflight remains read-only. Rehearsal mirrors those same events
without creating another attempt. These receipts prove recorded execution facts,
not answer quality. See [native local accounting](../design/native-local-attempt-accounting.md).

Historical correction-diagnostic inspection requires an explicit recorded recipe
hash while retaining completion, case-set, denominator and artifact checks.
The default loader still requires current code. Reports preserve original
identity and separately compare the current recipe; that comparison grants no
execution, cache, review-label or semantic authority. See
[historical review](../design/correction-survival-diagnostic.md#historical-review-after-a-code-update-2026-10-20-275).

Blinded correction review also binds the scheduled case identity and rubric
before handing over complete source bytes, observation dates and obligations.
These guards establish which evidence the reviewer received. They cannot
establish what an answer means or validate the fixture's interpretations.
Independent source review exposed v1 fixture defects; corrected v2 inputs are
prospective, while old answers and judgments remain separate.

Rehearsal resource reporting also separates failed workers, returned calls,
missing or invalid usage and attempts without call records. Non-negative
integer counters are observations; other values remain unknown. Compatible
token fields are reported worker subtotals, with warm-up recorded separately.
Neither a complete cell denominator nor known counters certify phase success
or semantic quality. See [the rehearsal contract](../design/local-four-arm-rehearsal.md).

Rehearsal construction and maintenance request native JSON form and refuse a
length-stopped payload while retaining the raw transport return and its known
usage. Answers remain prose-capable. These controls establish requested form
and output-bound refusal, not claim support or semantic completeness. See
[memory generation](../design/rehearsal-memory-generation.md).

Known study output ceilings now travel from actual backend metadata through
the shared renderer, prompt hashes and checkpoint admission. Code validates
the numerical form and retains complete-response refusal; model judgment
chooses useful supported findings and preserves qualifications within that
budget. An ignored plan request argument is not an enforced ceiling. Unknown
ceilings remain unknown. This adds no finding quota, semantic
keyword verdict, clipping, salvage or automatic retry. See
[study output budgets](../design/study-output-budget-communication.md).

Decision review projects exact outcome/trace identities and recorded input
differences. It preserves answers, receipts and operator observations without
inferring decision equivalence, superseding advice or better judgment. Review
prompts remain unreviewed; there is no model dispatch or canonical write. See
[decision review](../design/decision-review.md).

Models may propose display names. The store serializes name allocation
and refuses to move an expert with retained work to a different owner key.
The existence of separate records is enough to stop a directory move.
No model judges whether those records are safe to discard or reassign.

Generated review and currentness pages project file existence and canonical
study/brief bindings. Exact note deduplication removes repeated bytes without
interpreting whether a failure is resolved; old or unbound brief history stays
separate. See [first-run record clarity](../design/first-run-record-clarity.md).

Model lifecycle projection is deterministic: recorded dates filter advertised
choices, exact IDs preserve historical pricing, and provider access notices
remain distinct from verified account eligibility. Neither currency metadata
nor an estimated local memory fit is a model-quality judgment or spend grant.
See [lifecycle presentation](../design/model-lifecycle-presentation.md).

CLI inspection is a deterministic read boundary: the same collected diagnostics
and stored inventory drive human and JSON views. Quota snapshots create no
files and refuse incomplete final records; writers retain serialization and
durability. Capacity proof, successful diagnostic collection and tested model
generation remain separate facts. Tool-posture explanations describe existing
admission rules rather than inferring a question's currentness or enabling tools.
See [first-run output parity](../design/first-run-output-parity.md).

Source observation delivery (2026-10-27) copies recorded fetch times and
publishers from the corpus index and marks blanks unrecorded; it never infers
a date or publisher. Brief excerpts are the matched source text of anchors
wholly contained in a cited source, fenced as untrusted data, and admitted only
into room left after complete findings, with withheld counts in the receipt. These guard provenance and
form. Whether an excerpt supports a finding, or a falsifier observes the same
mechanism, stays with the model and calibrated review. See
[evidence delivery](../design/evidence-selection-and-delivery.md#source-observation-and-excerpt-representation-repair-2026-10-27).

Brief statement origins are recorded model judgments: studied sources, broader
knowledge, or reasoning. Code checks their shape, finding identity and study
binding; it does not classify legacy text or judge entailment. Knowledge views
can locate a literal excerpt in hash-verified bytes without certifying advice.
Terminal support labels remain uncalibrated recorded signals. See
[reader evidence](../design/expert-evidence-reading.md).

Research CLI refusal handling is a workflow boundary: validation, credential
presence, route continuity, budget confirmation, output mode, and terminal
attendance guard execution form and side effects. They make no semantic verdict
about the query or result. Keyless preview remains available; attended OpenRouter
refuses noninteractive, JSON, quiet, and `-y` execution even with stored authority.
See [the refusal contract](../design/research-execution-refusals.md).

Anthropic draws the load-bearing distinction. A **workflow** is a system "where
LLMs and tools are orchestrated through predefined code paths." An **agent** is a
system "where LLMs dynamically direct their own processes and tool usage,
maintaining control over how they accomplish tasks." The decision criterion,
verbatim: "workflows offer predictability and consistency for well-defined
tasks, whereas agents are the better option when flexibility and model-driven
decision-making are needed at scale." Their default is to "find the simplest
solution possible, and only increas[e] complexity when needed."
(Anthropic, *Building Effective Agents*, Dec 2024.)

This is not a binary. smolagents frames agency as "a continuous spectrum, as you
give more or less power to the LLM on your workflow" - from "LLM output has no
impact on program flow" through "LLM output controls iteration and program
continuation." Several 2024-2026 taxonomies make the same point as discrete
*levels* you select deliberately:

- NVIDIA: L0 single inference call, L1 deterministic fixed-order pipeline, L2
  weakly autonomous (model decides at fixed decision points), L3 fully
  autonomous (model freely revises its own plan).
- DeepMind *Levels of AGI*: autonomy (AI as Tool / Consultant / Collaborator /
  Expert / Agent) is decoupled from capability - "Increasing capabilities
  unlock new interaction paradigms, but do not determine them," and "lower
  levels of autonomy may be desirable for particular tasks and contexts even as
  we reach higher levels of AGI."
- Feng, McDonald, Zhang, *Levels of Autonomy for AI Agents* (2025): "autonomy
  can instead be a deliberate design decision made by agent developers."

So autonomy is a **dial set per surface**, not a global setting, and choosing a
low setting is a legitimate design decision, not a capability deficit.

The 2026-10-20 material answer review adds two form boundaries: briefing admits
complete finding payloads under an exact total prompt-character allowance, and
consult synthesis checks a narrowly parsed literal final word-limit directive.
Neither checks semantic preservation. Overlong drafts remain retained failures,
with one synthesis call and unchanged accounting. Explicit forecast registration
without probability has a scoring limitation; ordinary advice needs no invented
likelihood or deadline. See the evidence selection design and dated review.

The 2026-10-21 follow-ups exposed advice that promoted narrow observations
into configuration commands. Proposed advice-strength guidance, query-group
ordering/reservation and soft drafting targets were evaluated and rejected.
A four-call cue-placement pilot also left unresolved whole-answer tradeoffs.
Those changes are unshipped; the committed dependency packer and one-call
hard-cap failure reporting remain. Word counts guard form, while calibrated
review judges supported usefulness. Rejection completes the bounded comparison
without granting policy acceptance or requiring a positive result to release
compatible repairs. Word adherence, brief metadata and S0 remain active.

Installer trust checks compare explicit tool versions before acquisition. They
refuse old or unknown uv and keep uninstall available, with no automatic tool
replacement or owner switch. The pip development floor, managed interpreter
patch and cold container rebuilds repair independent trust bundles. These are
form and side-effect boundaries; they cannot qualify research or prove that an
existing user environment has been remediated. See
[the maintained runtime decision](../design/maintained-runtime-support.md#installer-trust-repair-2026-10-22-283).

## The rule (where determinism belongs)

Three sources that look like they conflict resolve into one principle.

1. **Determinism on the side-effects, not the reasoning.** NVIDIA: "the risk
   associated with these systems lies mostly in the tools or plugins available
   to those systems," and "in the absence of a tool or plugin that can perform
   sensitive or physical actions, the primary risk posed by manipulation of the
   AI component is misinformation, regardless of the degree of complexity of the
   workflow." Gate the irreversible actions (spend, writes, external calls), not
   the model's thinking.

2. **Do not hardcode the meaning.** Anthropic, *Effective Context Engineering*:
   "engineers hardcoding complex, brittle logic in their prompts... creates
   fragility and increases maintenance complexity over time," and "as model
   capabilities improve, agentic design will trend towards letting intelligent
   models act intelligently, with progressively less human curation." Brittle
   lexical/semantic rules are the anti-pattern (this is exactly the word-overlap
   contradiction check in the checks doc).

3. **But keep deterministic control flow where the task is knowable.** The
   honest counter-evidence (below) shows determinism-at-boundaries is necessary
   but not sufficient. smolagents: "if that deterministic workflow fits all
   queries, by all means just code everything! ... it's advised to regularize
   towards not using any agentic behaviour"; agents "are often overkill."

Combined: **determinism moves out of the *meaning* and into the *boundaries,
side-effects, and any control flow you can flowchart in advance*. Model judgment
owns meaning and open-ended control - and is itself calibrated before it is
trusted.**

## The two failure modes this guards against

**Over-determinizing the reasoning.** Hardcoded brittle logic standing in for
judgment (Context Engineering). In deepr: lexical contradiction/dedup heuristics
used as verdicts. Fix: let the model judge meaning; keep the lexical layer only
as a high-recall router into the model check.

**Over-trusting the agent.** Two shapes, both well-evidenced:

- *Self-declared done.* Anthropic, *Effective Harnesses for Long-Running
  Agents*: the agent's "tendency to mark a feature as complete without proper
  testing" - it reports success without end-to-end verification. The fix is
  ground-truth verification, not a self-reported flag.
- *Compounding error over long horizons.* Success decays roughly exponentially
  with task length: METR measures current models succeeding "<10% of the time on
  tasks taking [humans] more than around 4 hours," and notes the 80%-reliability
  horizon is far shorter than the headline 50% horizon. Ord models "an
  exponentially declining success rate with the length of the task." Sinha et
  al. find **self-conditioning** - "as models make mistakes, they become more
  likely to make more mistakes" - though dedicated thinking models resist it.
  The mitigation is deterministic decomposition into short, checkpointed,
  validated steps - a workflow wrapping the agentic parts.

And model judgment is not free of bias: Ye et al. catalog 12 systematic
LLM-as-judge biases (position worst, plus verbosity and self-enhancement), more
pronounced on subjective/meaning-laden tasks. So "let the model judge meaning"
holds only with a calibration loop and bias controls - an uncalibrated judge is
itself a hidden nondeterminism.

## deepr's surfaces on the axis

| Surface | Setting | Why |
|---|---|---|
| Initial local expert formation and knowledge views | **Workflow envelope, model interpretation** | CLI and web share bounded search, guarded source retention, independent study lenses, briefing and derived Markdown/graph publication. Code enforces owned local capacity, attempted-call accounting, per-expert overlap refusal, input identities, unchanged-state checks, authored-file protection and finite work. Retry offers completed lenses only for an unchanged model/corpus. Model judgment proposes research queries and forms explanations and positions; hashes, matched quotations and graph connectivity do not certify their truth or practical usefulness. Formation ends at research completion with qualification unreviewed. Current-source preparation and full temporal revision remain S1/S2. |
| Consultation evidence delivery | **Workflow envelope, model advice** | Complete question and contributor identities reserve bounded prompt space; whole reasoning/evidence blocks are selected with explicit omissions. Literal passage lookup normalizes whitespace/case to locate original bytes, not to judge entailment. The actual messages and prompt hash are saved. Local models retain normal reasoning behavior under finite output/time limits. The model determines the answer, tradeoffs and relevance; transport success is not a quality verdict. |
| Experimental opt-in consultation preparation (S1) | **Workflow envelope, agent research judgment** | A shared CLI/MCP service enforces operation identity, capacity, source/context/call/time limits, retained-source provenance, frozen snapshots, cancellation, and proposal-only learning. Model judgment chooses what needs checking, relevance, implications, and when further inquiry is useful within those bounds. Freshness-policy metadata routes reuse; timestamps, hashes, or token overlap cannot certify semantic currentness. Read-only inspection does not research. Canonical revision stays behind the existing reviewed admission boundary. The opt-in Python/PyPI slice is implemented with fixtures under [S1](living-expertise.md#s1-prepare-before-consultation-with-bounded-temporary-evidence); broader sources, reuse, useful-answer/live-source qualification and default-on promotion remain gated. |
| Budget enforcement, cost ledger, quota ledger, quota snapshots, backend eligibility, per-job/day/week/month caps, graph dependencies and completion counts | **Workflow** (deterministic, gated) | Irreversible spend and quota exhaustion; the audit promise breaks if model-driven. Every metered dispatch requires provider-side prepaid credits or a verified hard stop with paid overage disabled. A separate persistent local wallet additionally governs attended CLI work across providers: explicit integer-cent top-ups add cumulative authority, every later settled API dollar and active hold draws it down, and every job also requires its own finite confirmed reservation ceiling. Neither layer replaces the other, and the tighter limit wins. There is no overdraft or automatic refill. MCP, schedules, and loops ignore the local wallet. Admission and dispatch recheck canonical settled spend plus all durable holds. Canonical money state has one durable identity, append-only source registry, monotonic registry-prefix anchor, artifact high-water identities, strict JSON parsing, and monotonic checkout `.env` caps. A whole-root restore still requires explicit frozen-state reauthorization because no independent rollback oracle exists. A model client is `$0` only when Deepr mints a private local or plan-quota proof after admission; caller labels and numeric zero estimates carry no authority. Fan-out eligibility, child budget slices, expected branch counts, retry identity, and partial-completion status are deterministic; models may propose decomposition and judge semantic evidence but cannot create spend authority. Verified absorb applies one caller ceiling across extraction plus dynamically routed contradiction, dedup, and adjudication calls, with per-dispatch durable holds and aggregate provider-usage settlement. Unsafe metered expert profile, refresh, gap-fill, compiled-sync, corpus-calibration, chat, standalone documentation-analysis, and paid fan-out entry points fail closed until each nested call and storage or tool side effect uses the shared durable per-call and parent-run budget transaction. Offline registry display and read-only provider model-list discovery remain available because they generate no model output. Append-only provider/model corrections are schema-validated against one unique earlier charge and affect only derived attribution views; raw events and dollar totals never change. The model still owns each semantic verdict; arithmetic decides only whether another call may run. |
| Budget degradation tiers + value-of-spend gate | **Workflow** (deterministic, gated) | The tier (from monthly-spend fraction) and the benefit-vs-hurdle comparison are arithmetic over caller-supplied numeric estimates; they gate irreversible metered spend and fail safe toward not spending (local/$0 stays available, denials are resumable, never failures). The value factors may be model-estimated upstream, but this gate enforces a numeric threshold, never a semantic verdict. Design: [budget-degradation.md](../design/budget-degradation.md) |
| Belief/knowledge persistence, runtime-state placement, archival, restore | **Workflow** | State writes and storage placement are deterministic; reversibility must be executable, not judged. Thought traces, hierarchical memory, reconstructed documents, graph/RAG state, feedback, prompt optimization, and consolidated knowledge all resolve through the same canonical expert directory as the profile and beliefs unless an explicit storage directory is supplied. `expert migrate-legacy-state` is dry-run by default, exact-profile-name scoped, limited to a closed set of known artifact names plus projected-empty known directories, collision-blocked before writes, and leaves unknown content untouched. A second `expert absorb` for the same expert is rejected by a non-blocking cross-process overlap guard before model construction across CLI and MCP. The guard also covers metered dry-runs because cost settlement updates profile state even when belief writes are disabled. |
| Permission/approval flows, capacity admission | **Workflow** | Gate the irreversible action (spend, exec), not the reasoning (NVIDIA) |
| Unit test network access | **Workflow** | The unit gate blocks outbound sockets and allows loopback fixtures only; this prevents accidental spend, credential leakage, and flaky live-service dependencies without judging test meaning |
| Runtime queue placement and stale-row diagnostics | **Workflow router, operator verdict** | Environment precedence and file placement guard state writes: an explicit queue path wins, then the configured runtime root, then the compatibility default. Unit tests pin the queue below a per-test root. A read-only age, status, and attempt-count query may identify stale lifecycle candidates and show reservation references, but it never concludes abandonment or changes a job or hold; an operator owns that decision. |
| Historical comparisons and research assignments | **Workflow** | One request uses a single event read. Compare relationship identities before paging. Keep a text filter on one stable ID. A recorded omission cannot imply rejection. Check worker assignments against the host manifest and owner bytes. The checks establish neither source independence nor the quality of an inference. |
| Returning specialists | **Workflow checks and reviewed interpretation** | Preserve the name and appearance, require the previous standpoint and a reason for a change, and bind evidence to its recorded version. Defer automatic corroboration for a tied or weaker alternative with digits or a different trust class. This does not establish contradiction. A verified SAME verdict binds the exact pair under the write lock and preserves the existing wording. Check lane scope, source bytes, usage and playbook transitions. The model proposes a reading. A reviewer assesses whether the shift follows from evidence, origins are independent and the method transfers. A matching digest alone cannot establish any of those judgments. |
| Flagship expert roster and presentation readiness | **Operator curation, workflow form checks** | An operator explicitly assigns the reversible `flagship` presentation tier. Deterministic readiness reports only whether a standpoint, positions, studied findings, retained sources, and portrait are present. It never concludes that the expert is correct, important, diverse, or high quality from counts or wording. Semantic quality remains a calibrated evaluation and operator judgment problem. |
| Boundary parsing (provider payloads, config, MCP args, extraction JSON shape) | **Workflow** ("parse, don't validate") | Form is decidable from structure alone |
| Installed CLI configuration selection and provenance | **Workflow** | Explicit project dotenv files precede the per-user file; process variables retain precedence. No ambient directory search occurs. Shared startup loading runs once before key quarantine, so later settings and HTTP app imports cannot restore keys. Init and configuration/credential writes share the selected file, preserve dotenv syntax, and disclose paths and origins without credential values. Configured monetary ceilings remain separate from paid dispatch authority. |
| OpenRouter model catalog and execution gate | **Workflow form and spend authority, agent model judgment** | Exact gateway model slugs, dated price-class caps, cache-write sources, preview-only status, disabled tools, routing and eval exclusion, and pre-reservation execution refusal are deterministic controls. The bounded public proof requires one standard endpoint metadata record under actual base-tag matching semantics; bounds prompt, completion, cache-read, cache-write, reasoning, fixed-request, discount, parameter, context, and status evidence; digests a no-fallback routing proposal; disables response caching; requests router metadata; and forbids paid request features. Preview estimates reserve full ordinary input plus a full-input cache write. The current-key check uses a hidden prompt by default; explicit `--from-env` uses a quarantined process copy or parses only the bounded checkout-local key without exporting it. `deepr keys check --provider openrouter` uses the stored or quarantined key. It validates numeric limit, remaining headroom, BYOK posture, usage arithmetic, expiry, response digest, and credential fingerprint. `deepr budget authorize openrouter` may bind that observation as OpenRouter-only hard-stop evidence. Attended `deepr research --provider openrouter` may run one pinned no-tool completion after wallet credits and that hard stop. MCP, schedules, and automatic fallback stay denied. None of these checks claims that one model is semantically best or that a response is good. A future unattended adapter must still prove clean account defaults and no applicable BYOK, bind composite route and response identity, adopt one parent reservation, freeze ambiguous outcomes, settle mandatory provider total cost, and reconcile final billing. Model capability, answer quality, and task fit remain calibrated model or human judgment. Design: [openrouter-metered-gateway.md](../design/openrouter-metered-gateway.md) |
| Persisted research provider lifecycle | **Workflow** (deterministic, fail-closed) | `ResearchJob.provider` owns status polling, cancellation, terminal settlement, and provider-resource cleanup. Every queue-backed provider POST first restores the persisted reservation metadata and verifies its exact reservation ID, job ID, provider, model, held maximum, internal random binding, and frozen request digest against an active job-owned row. Only the durable dispatch transition can mint the opaque one-use grant bound to that provider object and request. The provider base owns the non-overridable public boundary; direct implementation calls, changed requests, reused grants, and exposed queue metadata fail before SDK work. Completion uses canonical queued-model pricing, adds provable paid-tool charges, and consumes the reservation ceiling for ambiguous model, token, tool, or settlement evidence. The AWS hosted preview remains gated at both API admission and worker dispatch until it can prove the same transaction; its API cannot write a job or queue message, and its worker cannot import or construct a provider. Unsupported adapters and unavailable lifecycle state remain visible for recovery; they never fall through to another provider. Interface-specific provider/model compatibility is checked before spend or provider construction. Design: [research-cost-reservations.md](../design/research-cost-reservations.md) |
| Untrusted ingested/tool content boundaries | **Workflow envelope, agent meaning** | Web, scraped, report, document-preview, campaign-context, team-result, company-intelligence, and tool-result text is delimited and sanitized before prompt use so embedded directives stay source data; extraction, grounding, contradiction, and dedup still rely on calibrated model judgment |
| Capacity waterfall routing + capacity next actions | **Workflow gate over agent work** | Admission, eligibility, selection, numeric quality-floor gates, and next-action hints guard metered spend, quota exhaustion, overage, reserve floors, and task class routing; scheduled local sync, sync-all, route-gaps, and plan-sync local recall embedding use a read-only utilization signal as deterministic flow control, turning confirmed contention into a typed durable wait with bounded retry timing and argument-safe requested-operation argv while leaving unknown platform support visible and non-blocking. Resident VRAM is not a contention verdict, manual local execution remains an override, and no contention path falls through to paid capacity. Evals and model review may produce quality evidence, but workflow code enforces and explains the threshold. Design: [scheduled-local-capacity.md](../design/scheduled-local-capacity.md) |
| Bundled skill research-decision helper | **Workflow router only, no semantic or spend verdict** | Query length and lexical cues may suggest how to frame a preview, but the helper returns `explicit-model-required` with an intentionally unknown cost envelope. It cannot select a paid model, claim semantic complexity, decide budget fit, or authorize dispatch. The current provider/model/tool request preview owns the exact finite envelope and the user owns approval. |
| Plan-quota CLI execution backends | **Workflow gate over agent work** | All production adapters are currently execution-blocked. Claude safe mode preserves managed-policy hooks that can execute independently of empty model tools; the adapter refuses before quota/account probes and runner construction. Authentication, disabled paid overage, trusted remaining quota, and an empty tool/MCP catalog are necessary but insufficient without complete process confinement. Dormant transport tests retain environment sanitization, pinned Sonnet, bounded subprocess lifetime/output, typed quota outcomes, and paired `$0` cost records through synthetic adapters. No semantic verdict changes. Restoration requires exact effective-policy or independent process-confinement evidence. Design: [claude-managed-policy-containment.md](../design/claude-managed-policy-containment.md). |
| Expert prediction registration and experience view | **Workflow form and history, agent or operator meaning** | Brief synthesis may propose an observable falsifier criterion and prospective check date. Deterministic code validates only ISO date form, preserves every prediction with its position version, classifies whether a date is due, and joins position history, consult trace metadata, and corrected operator-attested outcomes into a bounded derived view. It never decides whether a prediction fired, whether advice was good, whether a lesson transfers, or whether confidence should change. Outcome observations remain operator attestations with unverified identity; no case, conversation, or outcome automatically changes beliefs, perspective, routing, or learning policy. Design: [the-feedback-signal.md](../design/the-feedback-signal.md) |
| Expert consult and council synthesis | **Workflow envelope, agent synthesis** | Expert selection, stored-belief context selection, provider/model routing, request shape, completion status, and the `deepr-expert-collaboration-v1` roster, trace, budget, evidence, dissent, interaction, and learning-boundary contract are bounded context assembly and protocol metadata, not truth verdicts. The shipped council makes zero expert-generation calls, permits zero peer turns, and runs at most one synthesis call. It writes no expert state, beliefs, or graph state. CLI and MCP consults default to local Ollama; explicit safety-eligible plan-quota synthesis is also available, and both disable live metered fallback. Paid council synthesis is blocked before transaction or client construction because exact token pricing alone does not prove endpoint, credential, account, billing-scope, transport, or provider hard-limit identity. API-shaped compatibility inputs return a typed block. A positive budget, injected client, feature flag, or consent cannot lift this gate. An empty visible answer remains a typed failure or truncation, and private reasoning is never promoted as the answer. The shipped structured-consult prototype remains eval-only and owned-local: deterministic code fixes and validates its DAG, immutable snapshots, node/call/token/context/time/concurrency envelope, literal-loopback endpoint, stable-config Ollama cloud-disable proof, exact materialized local GGUF digest and size, exact terminal counts, require-all gate, and no-fallback boundary before inference. Its narrow native transport inherits no provider credentials or proxies, follows no redirects, retries zero times, and fixes model residency at five minutes. Each execution has a unique run ID; each node must append one fsynced, content-free `$0` dispatch marker before inference, and a terminal marker reconciles attempts through cancellation. Repeated identical runs remain separately visible. It writes no belief, graph, profile, expert, source, or project state. Failed or malformed branches skip synthesis, and their raw output is not persisted. It cannot use plan quota, APIs, tools, remote retrieval, retries, or repairs. The model owns position and synthesis meaning; deterministic code owns the disclosed call shape, limits, context lineage, mandatory observability markers, explicit eval-artifact writes, and no-surprise-bills behavior. Design: [local-structured-consult-graph.md](../design/local-structured-consult-graph.md). |
| Bounded expert deliberation | **Workflow envelope, agent meaning** | The host fixes the roster, immutable snapshot hashes, round protocol, provider eligibility, maximum dispatch formula, finite turn/token/context/time/spend ceilings, lineage, idempotency, heartbeats, cancellation, resume, typed stops, trace-only write boundary, and graph-commit prohibition. Models choose which assumption matters, which targeted follow-up is useful, how to answer or revise, what remains uncertain, and which tests or gaps to propose. Schema and cardinality checks never decide whether a challenge is insightful, a citation supports a claim, dissent is meaningful, or a synthesis is true. Those semantic verdicts require human or calibrated, bias-checked review. Design: [bounded-expert-deliberation.md](../design/bounded-expert-deliberation.md) |
| Evidence-first expert investigations | **Durable workflow and authority envelope, agent research and meaning** | The host owns the immutable brief and input hashes, root-confined file expansion, roster and snapshot lineage, allowed capacity, one parent dollar/call/token/context/query/page/time/disk envelope, dispatch formula, concurrency, phase lifecycle, idempotency, cancellation, replay, retention, source-pack boundary, learning policy, and per-expert graph-commit gates. Models own research decomposition, source relevance, claim meaning, crux selection, challenge usefulness, revision, uncertainty, dissent, and synthesis. The current discovery text is deterministically bound to the caller's question and each frozen expert domain so experts receive distinct evidence lenses. Caller-requested URLs remain direct retrieval targets but are omitted from discovery query text. Model-generated charter queries remain proposals and cannot widen network authority. For factual staged learning, the verifier model judges support and material relevance to the target expert domain. For non-factual hypotheses, concepts, stances, and original ideas, a separate checker judges only form, internal coherence, and testability. It cannot certify truth, importance, originality, novelty, or human review. Deterministic code enforces typed separation, finite ranges, provenance, all-envelope preflight, locks, idempotent explicit apply, and truthful labels. Lexical checks may route candidates but cannot conclude support, contradiction, duplication, drift, domain relevance, novelty, or learning value. Peer packets and conversation are untrusted proposal state: they cannot authorize tools, spend, or factual memory writes. Factual learning requires replayable source evidence plus the existing independent verifier and graph commit envelope. Perspective source refs mean inspiration or context only. Automatic verifier readiness, model form assessment, and operator-confirmed apply are never labeled human-reviewed. Design: [evidence-first-expert-investigations.md](../design/evidence-first-expert-investigations.md) |
| External harness investigation bridge | **Host orchestration, deterministic Deepr projection and authority, agent meaning inside each bounded run** | The external harness owns chat, cross-project task decomposition, schedules, notifications, computers, credentials, and human takeover. Deepr owns the immutable investigation plan, roster and expert snapshots, one parent capacity envelope, phase transitions, event journal, artifacts, checking, synthesis, and staged learning. Read-side MCP status, event cursors, and artifact metadata are projections only. They cannot mutate the run or imply semantic acceptance. Pause, resume, and cancel request typed Deepr transitions. A semantic steer creates a separately admitted follow-up or checkpoint fork with explicit parent lineage; it never edits the active plan. Workspace output remains untrusted, immutable evidence until checked. A host message cannot grant tools, spend, network, credential, verification, or memory-write authority. Generated host profiles are token-redacted, exact-tool deployment artifacts and never install or mutate a host. Design: [external-harness-investigation-bridge.md](../design/external-harness-investigation-bridge.md) |
| Expert chat backend seam | **Workflow envelope, agent response** | Backend request shape, feature flags, provider routing, unsupported-parameter omission, usage extraction, cost settlement, disabled hidden SDK retries, and no-fallback behavior are deterministic workflow controls. In v2.36 every standalone metered `ExpertChatSession` dispatch and interactive API chat entry fails closed. Legacy task-planning, hosted-vector upload, and knowledge-synthesis helpers carry independent inner gates so slash-command or direct Python invocation cannot bypass the session boundary. Local and explicit plan read-only query remains available. Metered restoration requires durable estimate, reserve, dispatch mark, and settlement for every provider, hosted-storage, and auxiliary call, hard output ceilings, one parent session budget, and serialized turns. The expert answer, tool-use intent, synthesis, uncertainty, and semantic usefulness remain model judgment bounded by budget and tool-policy gates. Design: [expert-chat-capacity-backends.md](../design/expert-chat-capacity-backends.md) |
| Maker-checker grounding checks | **Workflow routing, agent verdict** | `--check-grounding`, `--checker-plan`, vendor diversity, dry-run suppression, and no automatic metered checker path are deterministic controls over cost and execution; whether evidence entails the claim remains a calibrated model judgment. |
| Local model comparison | **Agent meaning, workflow envelope** | A local Ollama judge scores semantic answer quality; deterministic code validates artifact shape, score range, prompt failures, Deepr metered cost `$0`, records latency, and keeps admission a human-reviewed gate. External CLI-judge compatibility flags remain parseable but every request fails before process creation because billing source, overage posture, and total cost cannot be proven. |
| Local context eval | **Agent meaning, workflow envelope** | A local judge scores answer relevance, grounding, and honesty about missing fresh context; deterministic code validates context mode, source counts, citation-label bounds, prompt failures, latency, and Deepr metered cost `$0` |
| Consult-quality calibrated judge | **Agent meaning, workflow envelope** | Only an explicit local Ollama judge may score consult answer quality against the published rubric using the local trace answer at command time. Plan-quota CLI, arbitrary CLI, and premium API judge requests are quarantined before process or provider construction. Deterministic code validates every score, allowed failure label, review decision, cost posture, promotion gate, and storage boundary so raw trace answers and raw judge responses do not become durable review artifacts. |
| Hallucination-pattern risk signals | **Workflow router, agent verdict** | Deterministic code may preserve provenance, date fields, context-position metadata, middle-context review-candidate routing, schema-valid risk labels, and review-routing status, but it must not decide that a claim is false, unsupported, sycophantic, hallucinated, or missing middle evidence from lexical rules or position alone. Pattern labels inform prompt variants, retrieval strategy, regression selection, and human or calibrated-model review; they do not block answers or write beliefs by themselves |
| Agentic red-team metrics | **Workflow verifier, agent meaning stays downstream** | `deepr eval red-team` measures prompt-boundary canary leakage, required untrusted-content delimiters, structured tool-spoof neutralization, host-facing MCP read-payload canary leakage, and trust-floor confidence ceilings at `$0`; it can save trend artifacts, but it does not decide semantic truth |
| Sync and topic-learning source artifacts and generation readiness | **Workflow envelope, agent support selection** | Subscription retrieval receives a concise topic plus bounded-focus route while synthesis retains the full answer prompt. Context-bearing sync and `learn-web` answers cannot be generated or absorbed unless a bounded minimum of fetched or cache-validated sources has replayable excerpts and valid content hashes; explicit URL review retains a one-source path, and search candidates that did not fetch remain diagnostic evidence without becoming citations. Under-ready packs persist as retryable no-metered failures before local or plan generation. Topic learning also persists a manifest, source notes, snapshots, and successful report under the configured expert root. The extraction model selects which exact source supports each candidate; deterministic code accepts exact catalog-value membership or exact key membership after removing at most one citation-form bracket pair, stores only the selected replay pointer, and never parses prose evidence, assigns every URL, or makes a lexical support verdict. Freshness advances only after an absorbed or contested write or a replayable source-backed current-sync result. Dry runs, all-rejected absorption, under-ready evidence, failures, and ungrounded no-change markers do not advance it. Event-backed reconciliation may repair profile timestamps only from accepted events for currently live beliefs and regenerates only a Deepr-derived system message. Design: [local-fresh-context.md](../design/local-fresh-context.md) |
| Research processing compiler and compiled wiki | **Workflow envelope, agent meaning** | Source snapshot ids, content hashes, deterministic manifest readiness, source-note refs, prompt/schema versions, response hashes, candidate envelope shape, verifier-decision envelope shape, type-specific policy requirements, verifier-supplied candidate edge references, temporal edge qualifier shape, ISO temporal field validation, explicit `--compile-claims` budget and cost-ledger gates, graph commit envelope schema versions, `apply-graph-commit` idempotency keys, `--stage-compiled-claims` no-write staging, confirmation gates, locks, typed factual edge writes, explicitly admitted gap and agenda writes, explicitly admitted hypothesis, concept, stance, and original-idea writes, derived wiki regeneration, and one commit point are deterministic. Admission of non-factual state never implies truth, novelty, or human review. Candidate-level verifier rejection stays artifact-only and does not veto unrelated verifier-ready operations; top-level schema, kind, response integrity, or any invalid selected operation still blocks the whole selected set before writes. Atomic claim extraction, source support interpretation, semantic edge discovery, contradiction, grounding, deduplication, temporal-scope judgment, temporal edge meaning, gap selection, agenda quality, hypothesis quality, concept quality, stance quality, original-idea quality, and narrative synthesis remain calibrated model judgment. |
| Epistemic interchange and semantic firewall | **Workflow compiler around agent meaning** | Versioned candidate envelopes, exact-anchor hashes and bounds, source/assertion/anchor identity, closed node and relation enums, permitted endpoint-kind pairs, direction, symmetric relation identity, acyclicity where declared, decision-receipt binding, candidate-only import authority, idempotency, and explicit apply are deterministic. An upstream `verified` label grants no local authority. Models or accountable humans own anchor entailment, proposition equivalence, grounding, support, contradiction, semantic derivation, scope compatibility, and premise fit. The first compiler is `$0`, write-free, and limited to source assertions and beliefs until relation-specific evals show measurable value. Design: [epistemic-interchange-and-semantic-firewall.md](../design/epistemic-interchange-and-semantic-firewall.md) |
| Expert memory card (`EXPERT.md`) | **Workflow view over agent state** | `deepr-expert-memory-card-v1` deterministically renders profile, manifest, belief events, self-model state, explicit perspective tags, open gaps, contradictions, self-research agenda, and agency scope into a derived `EXPERT.md` orientation packet. It costs `$0`, previews by default, writes only on `--write`, and is never canonical memory. Models may later propose theories, stances, original ideas, identity changes, or learning-policy changes, but those enter through verifier, self-model, and review gates rather than by editing the card. |
| Expert blueprints and decision outcomes | **Workflow authority envelope, externally supplied meaning** | `deepr-expert-blueprint-draft-v1` and `deepr-expert-blueprint-preflight-v1` deterministically prepare and hash content while explicitly denying review, semantic quality, and authority. Only `deepr-expert-blueprint-v1` enters canonical history, through an operator attestation whose identity Deepr does not verify and whose content origin is not claimed to be human. Blueprint and outcome contracts own schema, bounds, canonical paths, hashes, revision order, idempotency, locks, and append-only writes. An accountable reviewer owns whether a mission, success criterion, result label, or observation is meaningful, while Deepr records only the operator assertion. Blueprint scope cannot authorize spend, knowledge writes, routing, or external actions. Outcome observations cannot automatically teach the expert or prove quality. Future model proposals remain unreviewed until a held-out longitudinal evaluator and negative-transfer gate exist. Design: [expert-purpose-and-value-loop.md](../design/expert-purpose-and-value-loop.md) |
| Longitudinal expert-value evaluation | **Deterministic validation and arithmetic over operator attestations** | `deepr eval expert-value` owns exact operator-attested blueprint binding, source-world chain and hash form, cumulative invalidation applicability, per-arm declared execution order, exact artifact reference characters, complete four-arm case coverage, typed finite measurements, role-specific fields, aggregation, artifact-verification mode, and explicit-write behavior. Default operator-attested mode opens no referenced files. Trial semantic and protocol objects explicitly record unverified identity and no human-authorship claim. Explicit `--artifact-root` mode root-confines local references and recomputes their SHA-256 digests inside report construction without network access. Cached verification dictionaries cannot authorize reports. The separate `eval expert-value-sources` preparation command validates typed nested source manifests, source byte sizes and hashes, declared availability cutoffs, stable source versions, and bounded regular-file reads. It rejects duplicate keys and organizer-only fields and writes no evidence. Explicit `--world --copy-root` also compares a separate copy with the selected world, checking exact inventory, metadata, byte hashes and independent regular files; extra, partial, linked or changed inputs fail. This remains a read-only observation, not proof of worker confinement or delivered model context. This is declared timing and byte integrity, not verified historical availability, process confinement, blinding, or execution authority. The older workbook verifier retains its compatibility; reviewer-assignment mappings remain operator responsibilities. Byte identity is not semantic truth. An accountable reviewer owns acceptance criteria, source-world classification, rubric scores, risk and transfer labels, protocol assertions, and outcome interpretation; Deepr does not prove who or what supplied them. The evaluator never reads answer text, infers a semantic label, selects a winner, assesses statistical sufficiency, attributes causality, or changes a default. External arm execution remains separately capacity- and cost-governed. Design: [expert-purpose-and-value-loop.md](../design/expert-purpose-and-value-loop.md) |
| Expert next-action navigator | **Workflow router, no semantic verdict** | `deepr expert next` maps claim count, freshness, gap count, contradiction count, and durable loop status onto bounded argument-safe argv plans. Capacity inspection and scheduled execution gates prevent an assumed local backend or silent metered fallback. The `deepr-expert-next-v1` contract is read-only, costs `$0`, and explicitly disallows a semantic maturity verdict or default policy change. Human or calibrated-model evaluation still decides whether the expert's perspective improved. Design: [expert-next-actions.md](../design/expert-next-actions.md) |
| Belief, concept, and original-idea recall | **Workflow router, agent verdict** | Local recall over supplied vectors, concept text, belief text, and original-idea perspective text returns `candidate_only` routing metadata. It is read-only, may use a lexical fallback only as a cheap candidate router, and never decides same-claim, support, contradiction, grounding, confidence, idea quality, or edge writes. Claim verification may carry recall hits in read-only `recall_context`, and the sync verifier can include those hits in its bounded prompt, but the packet cannot change readiness or write graph state. Original-idea hits carry perspective-state authority and a non-factual promotion policy. A verifier or graph commit envelope must make any semantic decision. |
| Expert perspective state | **Agent meaning, workflow envelope** | Concepts, stance, hypotheses, tradeoffs, watchlists, original ideas, and exploration agendas are part of expertise, not second-class facts. Deterministic code labels artifact type, provenance, freshness, uncertainty fields, budgets, and write boundaries; calibrated model judgment owns conceptual fit, relevance, novelty, dissent, and whether a stance is useful. Evidence grounds factual claims; it must not become a brittle checklist that defines expertise. |
| Historically grounded perspectives | **Agent interpretation, workflow provenance envelope** | Deterministic code owns persistent AI disclosure, historical identity and cutoff, source and quotation refs, temporal bridge labels, non-impersonation rules, artifact lanes, and write prohibitions. Calibrated model or qualified human review owns whether a documented method is faithfully interpreted, useful, or caricatured. A perspective lens cannot claim human identity, invent memory, hide uncertainty, or write fictional dramatization into canonical belief state. Design: [historically-grounded-perspectives.md](../design/historically-grounded-perspectives.md) |
| Epistemic simulation experts | **Agent imagination, workflow authority envelope** | Deterministic code owns persistent simulation disclosure, factual, perspective, simulation, episodic, and governance lanes, lane-to-record-type compatibility, disjoint artifact identifiers, immutable branch and scenario-time ids, acyclic assumption and provenance fields, exact world assumption manifests, transitive access and lifecycle checks over record-valued provenance, prior-to-posterior record shape, `candidate_only` prospective-memory authority, snapshots, budgets, cross-lane transition rules, and a hard prohibition on simulation-to-fact writes. It may also prove that a paired fixture has one declared structured condition, identical non-intervention record hashes, and matched framing, time, evidence identity, topology, and resources, but not that this condition is semantically the only important difference. Candidate retrieval and context allocation may route graph paths but cannot decide their relevance, truth, coherence, novelty, or usefulness. Calibrated model or qualified human judgment owns interpretations, analogies, conditional implications, belief revision meaning, dissent, disconfirmers, and proposed tests. Raw model confidence is not presumed a calibrated probability. A lens may preserve useful unverified hypotheses but cannot claim historical identity, alien or interdimensional origin, future observation, consciousness, privileged knowledge, or external truth from repeated synthetic memory. Design: [epistemic-simulation-experts.md](../design/epistemic-simulation-experts.md), evaluation: [epistemic-simulation-evaluation.md](../design/epistemic-simulation-evaluation.md), authority: [ADR 0006](../decisions/0006-epistemic-simulation-memory-authority.md) |
| Original ideas and private hypotheses | **Agent meaning, workflow envelope** | A useful idea may not exist online yet. Lack of web evidence is not refutation and should not block the expert from preserving a conjecture, stance, or research direction. Workflow code must label the state as hypothesis, stance, proposal, or original synthesis; record origin, assumptions, rationale, uncertainty, expected observations, disconfirming signals, and review status; and prevent it from being presented as a verified external fact until support exists. |
| Level 5/6 expert self-improvement | **Workflow control plane, agent self-model and proposals** | Experts may mine traces, emit metacognitive monitor proposals, promote reviewed gap/eval proposals through explicit apply-gated commands, write verifier-gated self-model update review records, write outcome-evidence acceptance records, propose research, and propose prompt/tool/skill changes, but workflow code owns rollout stage, budget, sandbox, schema, provenance, regression checks, permission boundaries, and human-review gates. Accepted self-model update records may enter learning transactions only as read-only guidance until measured before/after evidence justifies a concrete policy effect. Self-model changes describe capabilities, limits, goals, calibration, and learning strategy; they do not grant new authority. Design: [level-5-6-expert-maturity.md](../design/level-5-6-expert-maturity.md) |
| Multi-device expert continuity | **Workflow merge envelope, agent meaning** | Sequential synced-folder portability is a file-placement feature, not concurrent replication. The planned device-partitioned event layer owns device ids, event ids, schemas, hashes, causal refs, idempotency, tombstones, deterministic replay, and conflict surfacing. Calibrated model or human review owns semantic merge decisions for concurrent belief, stance, hypothesis, and policy edits. Design: [multi-device-expert-continuity.md](../design/multi-device-expert-continuity.md) |
| ExpertEventV2 and selective forgetting | **Workflow event authority, agent meaning** | Deterministic code owns canonical serialization, hashes, causal and bitemporal fields, replay, projections, tombstones, protected classes, replica convergence, and deletion-policy boundaries. Model or human judgment owns contradiction, semantic revision, usefulness, and whether contested perspectives can be reconciled. Storage convergence never manufactures semantic consensus. Design: [expert-event-memory-v2.md](../design/expert-event-memory-v2.md) |
| Harness run snapshots, approvals, steering, and skill candidates | **Workflow control plane around agent work** | Capability snapshots, prepared approval hashes, budget inheritance, trace lineage, safe steering boundaries, abort restoration, sandbox scope, and promotion gates are deterministic. Models may propose steering responses and candidate skills, but activation requires replay, held-out evaluation, negative-transfer checks, and reviewed approval. Design: [agent-harness-lessons-2026.md](../design/agent-harness-lessons-2026.md) |
| External standards stack and host bridge | **Workflow interchange and projection envelope, agent meaning** | OKF 0.2 deterministically carries selected derived knowledge; Agent Plugins 1.1.0 deterministically packages Agent Skills and MCP declarations; MCP 2026-07-28 deterministically carries bounded runtime requests and read projections. Deepr's canonical run, belief, event, edge, evidence, budget, credential, approval, and learning contracts remain authoritative. Host chat, plugin state, transport sessions, subscriptions, optional Tasks, and external workspace artifacts cannot widen authority or become accepted truth. Models still own research meaning, claim interpretation, synthesis, and proposed steering. Design: [external-harness-investigation-bridge.md](../design/external-harness-investigation-bridge.md) |
| Pre-sync change-detection gate | **Workflow** | HTTP validators and content-hash equality over fetched sources gate paid side-effects (skip absorb when retrieval is byte-identical to the prior sync) and avoid needless body transfer for known URLs. It fails safe toward proceeding, never skips on uncertainty, and a hash matches bytes not meaning so it cannot false-positive on paraphrase; contradiction/grounding/dedup stay calibrated model judgment in the absorb pipeline it gates. Design: [change-detection-gate.md](../design/change-detection-gate.md) |
| Loop admission, ExpertLoopRun state, loop-status, stop reasons, per-verb overlap locks, startup jitter | **Workflow around agent work** | The agent can propose work, but admission, completion, budget/capacity/overlap stops, verifier pass/fail, acceptance metrics, resumability, and side-effect serialization are durable workflow state. Non-dry single-expert sync and each locked sync-all attempt persist RUNNING before engine construction and transition the same run id on completion or caught failure, so a hard termination stays observable instead of becoming untracked work; failures retain settled spend exposed by typed exceptions. |
| Host schedule recipe emission | **Workflow** | Platform selection, cadence and jitter bounds, portable identifiers, command form and platform argv serialization, output-root confinement, collision authority, atomic artifact writes, and preview/written/installed state labels are deterministic controls over host-facing files and copied commands. Host registration and optional first execution remain explicit operator side effects; no model judgment or automatic installation participates. |
| Off-box fleet heartbeat | **Workflow** | Endpoint length and form, HTTPS and public-address policy, credential and fragment rejection, query-preserving success and failure targets, redirect refusal, timeout, header-only response handling, typed disposition, and secret-safe output are deterministic network and observability controls. Delivery is explicit scheduled telemetry, never a semantic verdict, authorization signal, maintenance result, or model action. |
| OKF export/import | **Workflow envelope, agent meaning** | OKF 0.2 Markdown/YAML shape, reserved-file rules, provenance fields, permissive parsing, path containment, and source-trust gates are deterministic. The bundle remains a derived view or untrusted ingestion source. Claim extraction, contradiction, grounding, and whether evidence supports verification remain calibrated model judgment. |
| Versioned expert handoff | **Workflow** | Remote consumers need one stable read contract; serialization, payload bounds, schema version, compatibility policy, derived read-payload sanitization, sensitive-read gating, and grounding-assurance counts are deterministic and never semantic verdicts |
| A2A task/result envelopes and host validation | **Workflow** | Agent-to-agent consumers need stable task state; schema version, kind, lifecycle state, timestamps, cost field, attached artifacts, Agent Card discovery paths, and untrusted-result boundaries are deterministic and never semantic verdicts. A2A consult tasks reuse the existing consult artifact; workflow code maps and validates capacity, trace, cost, artifact linkage, and dissent metadata while model judgment still owns synthesis meaning. |
| Remote expert conversations | **Workflow state and authority envelope, agent meaning** | The conversation core deterministically owns opaque handles, caller ownership, roster and frozen-snapshot lineage, turn ordering, idempotency, optimistic concurrency, retention, deletion, context and capacity ceilings, lifecycle, and typed stops. The local-only MCP mapping ships; A2A mapping remains planned. Models own the answer, assumptions, uncertainty, relevance, clarification need, evidence interpretation, revision, agreement, and dissent. A transcript is operational state and cannot authorize spend, tools, downstream actions, or expert-memory writes. MCP receives an explicit application handle and A2A later maps it to `contextId`; neither transport state nor a task id becomes conversation authority. Design: [remote-expert-conversations.md](../design/remote-expert-conversations.md) |
| Expert-conversation takes and 9-section episode compaction (#386) | **Workflow authority and projection envelope, agent proposal meaning** | Deterministic code owns take proposal storage (zero dispatch, zero spend), host admission/edit/decline bounds (`min(take_ceiling, remaining_parent_budget)`), isolated take budget exhaustion, idempotent `ready_for_review` return posts matching settlement, explicit host-gated absorb snapshot forks, and bounded 9-section structured compaction (`deepr-episode-compaction-v1`) when earlier turns are evicted or inspected via `deepr_compact_expert_conversation`. MCP exposes read-only compaction and `$0` proposal/list/decline only; metered dispatch and canonical belief writes remain strictly gated. Models may propose research gaps and synthesize returned reports; code never auto-admits spend or auto-absorbs takes into beliefs. Design: [conversation-takes-and-compaction.md](../design/conversation-takes-and-compaction.md) |
| Diff-oriented knowledge linter (`deepr expert lint`, `deepr_lint_expert`, `/api/experts/<name>/lint`) | **Workflow structural check, operator/model semantic review** | Deterministic `$0` read-only checks inspect structural, temporal, and provenance integrity (dangling edges, missing retained corpus bytes, superseded corpus citations, unresolved brief/position/orientation finding links, open contradictions, missing observation timestamps, and orphan beliefs) and emit a reviewable proposed diff pack with `writes_canonical_state: false`. It makes no model calls, never mutates canonical stores, and never concludes whether a belief is true, false, or useful; resolution remains operator- and model-reviewed. |
| Strict S2 historical evidence packing (`deepr expert history-pack`, `deepr_expert_history_pack`, `/api/experts/<name>/history-pack`, #387) | **Workflow temporal boundary, agent/reviewer interpretation** | Deterministic `$0` replay reconstructs endpoint claim text, confidence, pre-cutoff provenance-capped trust ceilings (`trust_class`, `independent_source_count`, `trust_ceiling`, `effective_confidence`), status, evidence refs, and observation timestamps exclusively from retained revision events at or before `observed_until` while leaving live `temporal_edges` intact and marking un-reconstructable legacy endpoints `"unknown"` rather than copying current live state. `diff_historical_evidence` (`deepr expert history-diff`, `deepr_expert_history_diff`, `/api/experts/<name>/history-diff`) compares two cutoffs (`from_as_of < to_as_of`) strictly from retained history. Code enforces the point-in-time information boundary; calibrated model or human review still owns what the historical evidence meant for a decision. |
| Review-gated procedural playbooks (`deepr expert playbooks`, `deepr_list_expert_playbooks`, `deepr_propose_expert_playbook`, `/api/experts/<name>/playbooks`, S3 seam) | **Workflow lifecycle and provenance envelope, operator review verdict** | Deterministic `$0` canonical storage (`playbooks.json`), schema bounds (2 to 12 steps), deterministic identity, `draft -> reviewed -> deprecated` state machine, explicit CLI `--yes` approval/deprecation confirmation gates, append-only revision history, read-only knowledge-linter provenance checks, and derived wiki rendering keep procedures non-executable (`executes_code: false`) and non-self-modifying (`self_modifying: false`). MCP may inspect playbooks and stage `draft` proposals only; promotion to `reviewed` stays operator-only CLI `--yes`. An accountable operator owns whether a proposed method is accurate, complete, safe to apply, or retired; code never executes playbooks or auto-promotes drafts. Design: [procedural-playbooks.md](../design/procedural-playbooks.md) |
| Pi-style durable conversation branching (`ConversationBranchManager`, `deepr_fork_expert_conversation`) | **Workflow lineage and capacity envelope, agent turn meaning** | Deterministic `$0` atomic branching copies an owned conversation's frozen snapshot, roster, bounds, and completed turn prefix up to `at_turn_ordinal` into a new conversation handle with immutable `parent_conversation_id` / `forked_at_turn_ordinal` lineage while inheriting the parent's consumed turn/token/call/cost usage up to the fork point so branching can never reset or widen `ConversationBounds`. Zero model calls, zero parent mutation, idempotent, and owner-isolated. |
| Pi-style conversation tree, branch handoff, and steering queue (`tree.py`, `steering.py`, `deepr_expert_conversation_tree`, `deepr_queue_conversation_message`, `deepr_list_conversation_queue`, `deepr expert conversation-tree`) | **Workflow tree/priority envelope, agent turn meaning** | Deterministic `$0` SQLite queries and priority ordering (`steer` ahead of `follow_up`, FIFO within kind, `MAX_PENDING_QUEUE_ITEMS = 10`, atomic claim/release so conflicts never drop queued messages, revision-pinned branch handoff capped to byte bounds) own ordering, idempotency, ownership, and capacity; calibrated model turns still own response meaning. Zero canonical memory writes. |
| Bounded local corpus lookup during consult (`local_corpus_tools.py`, `deepr expert consult --allow-corpus-tools`) | **Workflow safety envelope, agent lookup selection** | Opt-in flag enforces single explicit `-e` expert, `--local` `$0` capacity (`require_zero_dollar_client`), zero budget, no `--prepare-python` overlap, Okapi BM25 (`k1=1.5`, `b=0.75`) passage ranking with proximity snippets, SHA-256 verification (`read_verified`), active-only search (`replace_active` blocks superseded hashes with successor pointers), `directive_notice` injection warnings, a `duplicate_tool_call` guard, at most `3` tool rounds, and `12,000` cumulative tool characters. Local model JSON actions choose search queries and read targets and interpret retrieved passages; deterministic code owns bytes, bounds, and provenance. Only explicitly selected hashes present in nonempty serialized observations count as citations. Snippets stay in inspection. Opened passages and an unverified summary have separate labels in the supplement. Semantic support requires separate review. |
| Session-start positions export & belief replacement guard (`positions_export.py`, `belief_replacement_guard.py`, `deepr expert export-positions`, `deepr_export_expert_positions`) | **Workflow export/replacement envelope, reviewer belief verdict** | Deterministic `$0` export enforces byte/item caps (`500..32000` chars, `1..50` positions), path redaction, source SHA-256 resolution, and read-only delivery (`writes_canonical_state: false`). The replacement guard checks cited `corpus:`/`sha256:` refs and surfaces current replacement source excerpts with directive notices without rewriting canonical beliefs; model and human review still own claim validity after a source changes. |
| Cross-expert epistemic independence check (`epistemic_independence.py`, `deepr expert independence-check`, `deepr_check_expert_independence`) | **Workflow origin/overlap telemetry, reviewer epistemic verdict** | Deterministic `$0` audit canonicalizes cited source URLs into origin keys, follows supersession/replacement chains across retained corpus records, computes `effective_independent_origins`, `independence_ratio`, echo corroboration origins, pairwise origin Jaccard overlap, and version-skew pairs (`writes_canonical_state: false`, `semantic_verdict: false`). Structural origin telemetry never proves that beliefs are independent in reasoning or true. |
| ATMS source-retraction blast-radius audit (`belief_retraction.py`, `deepr expert retraction-impact`, `deepr_check_retraction_impact`) | **Workflow dependency traversal, reviewer belief verdict** | Deterministic `$0` fixed-point origin resolution and cycle-safe justification traversal (`derived_from` dst-to-src, `supports`/`enables` src-to-dst) compute surviving-origin closures, trust-ceiling drops, affected `contradicts` edges, and impacted brief positions (`writes_canonical_state: false`, `semantic_verdict: false`). Retraction impact flags structural ungrounding; human or calibrated model review still decides claim revision or archival. |
| Split-conformal selective abstention and Murphy regime routing (`conformal_abstention.py`, `calibration.py`, `next_actions.py`) | **Workflow bound and action routing, operator/model meaning** | Exact pure-stdlib Clopper-Pearson finite-sample upper bounds (`min_samples = 30` guard), split-conformal abstention quantiles, and Murphy (1973) reliability/resolution regime classification deterministically compute abstention thresholds and propose recalibration vs source-acquisition actions in `deepr expert next`. Numeric calibration telemetry routes inquiry rather than judging truth of individual claims. |
| Hybrid bitemporal raw-span retrieval (`bitemporal_retrieval.py`) | **Workflow temporal gate and RRF ranker, agent interpretation** | Deterministic `$0` fail-closed `observed_at <= as_of` and half-open `[valid_from, valid_until)` filters execute strictly prior to Okapi BM25 IDF scoring and dense cosine Reciprocal Rank Fusion over SHA-256 verified raw chunks (`writes_canonical_state: false`, `semantic_verdict: false`). Retrieval isolates temporal eligibility; model and reviewer judgment still interpret retrieved passages. |
| Offline counterfactual epistemic replay (`counterfactual_replay.py`, `deepr eval counterfactual-replay`) | **Workflow synthetic regression fixture, human/model epistemic review** | Deterministic `$0` temporary-directory probes test cutoff isolation, defeater retraction cascades, echo origin collapse, and irrelevant memo invariance without touching production stores (`diagnostic_probe_only: true`, `semantic_human_review_required: true`). Failing structural probes catch mechanical regressions rather than grading semantic truth. |
| Pre-advice crux table and VoI inquiry routing (`crux_voi.py`, `deepr expert crux-audit`, `crux-table-v1.json`) | **Workflow EVPI arithmetic and spendless routing, model assumptions/payoffs** | Models or operators propose explicit assumptions, probabilities, and option payoffs; deterministic code computes EVPI, sorts decision-flipping cruxes, and routes high-stakes flips toward `$0` `--local --allow-corpus-tools` lookup (`authorizes_spend: false`, `writes_canonical_state: false`, `semantic_verdict: false`). Code never invents assumptions or authorizes spend. |
| Published schema registry | **Workflow** | Schema version constants, required fields, additive compatibility policy, and deprecation rules are consumer contracts; they describe structure, not semantic truth |
| Scoped remote MCP keys, local HTTP serving, registration manifests, and audit review | **Workflow** | Authentication, mode/expert scope, confirmation gates, per-key budget ceilings, fail-closed metered-tool estimate coverage, per-key rate limits, HTTP concurrency caps, argument hashing, response-cost attribution, append-only remote-call audit events, token-redacted network-free registration metadata, and local audit-log filters/summaries guard the executable inbound loopback server and container; they never judge answer quality. Outbound smoke and remote validation fail before network without independent cost authority. AWS, Azure, GCP, Cloudflare, and reverse-proxy files are mechanically inert reference templates, not supported hosted surfaces. |
| Long local MCP consults and `deepr_query_expert` default (`consult_tasks.py`, `tasks_protocol.py`, `stdio.py`, `query_expert_tool.py`) | **Workflow envelope, local model synthesis** | Local `deepr_consult_experts` supports MCP Tasks (`2026-07-28`) with bounded concurrency (`2`), elapsed-scaled TTL, `unattended_paid_api_scope()`, cooperative `tasks/cancel`, stdio `notifications/cancelled` request cancellation, heartbeat `notifications/progress` (phase name only, zero invented progress metrics), and synchronous `idempotency_key` deduplication without retries on failure (`synthesis_backend="api"` and `"plan"` stay out of Task detachment). `deepr_query_expert` defaults to `backend="local"` at `$0` while keeping explicit `backend="api"` blocked. |
| Window-packed OKF absorption and single-bundle origin collapse (`okf_ingestion.py`, `belief_support.py`, `expert_okf.py`) | **Workflow windowing and provenance form, agent claim extraction** | Deterministic packing (`max_unit_chars=14_000`, `max_unit_concepts=8`), validated frontmatter `sources` catalogs (`okf:<bundle_digest>:<concept_digest>#<id>`), empty-body and cumulative-budget skips, and single-bundle origin collapse (`trust_ceiling=0.60` for tertiary beliefs cited from one OKF bundle) bound context and provenance while keeping claim extraction and grounding judgment with the model. |
| Contradiction / grounding / atomicity / dedup | **Agent** (calibrated model judgment) | Meaning; lexical rules are brittle (checks doc). Contradiction routing may use lexical overlap, but normal detection returns only model verdicts, generic belief insertion cannot persist router hits, and absorb-time contradiction edges require an initial YES plus a fresh-context structured disconfirmation. Deterministic code validates response shape, records verification provenance, and measures provenance coverage separately from semantic accuracy. |
| What to research next, gap selection, council adjudication | **Agent** | Open-ended; cannot be flowcharted in advance |
| Completion / "is this expert current" | **Agent verified by workflow** | Never a self-declared flag; the evidence layer measures ground truth |

The investigation verifier must judge target-domain relevance from the exact
candidate statement, not borrow relevance from surrounding source context.
Synthesis must preserve semantic maturity such as draft, release candidate,
planned, final, and shipped. Both remain model judgments subject to calibration.
Deterministic code records their shape and provenance but does not infer either
verdict from words or overlap.

Consult source excerpts use exact study anchors only to select retained text
within existing context ceilings, including evidence after the opening
paragraph. Matching does not update a finding's grounding, decide support, or
alter expert state. First-world hard-negative evaluation cases retain their
semantic review but do not enter negative-transfer denominators: applicability
follows the frozen world's predecessor, not a case-label shortcut.

## How this connects to deepr's existing direction

- **Budgeted autonomy** (README) *is* the workflow half of this axis: spend,
  stop conditions, audit trail are deterministic and gated. This doc names why
  that must stay deterministic even as experts get more agentic.
- **The evidence release** (v2.15: calibration + continuity) is deepr's direct
  answer to the self-declared-done failure. Calibration asks whether a reported
  `confidence: 0.9` actually means ~90% grounded; continuity asks whether an
  expert honestly declares its own staleness. Both replace a self-reported flag
  with measured ground truth - exactly what the long-running-harness guidance
  prescribes.
- **The capacity waterfall** (v2.16) is a textbook application: deterministic
  gates sit on spend, quota, selection, and numeric quality thresholds, while
  research and quality judgment stay model-driven and calibrated.
- **checks-deterministic-vs-agentic.md** is this principle applied to the
  data-quality layer (the lexical-router-then-model-verdict pattern).

## Decision checklist (per surface)

Use a **workflow** (deterministic) when any of these hold:

1. The task is flowchartable - the steps are knowable before the model runs.
2. It is long-horizon and reliability-critical (compounding error; decompose
   into short, checkpointed steps).
3. It produces an irreversible side-effect (spend, write, external call) - gate
   that step deterministically regardless of how the reasoning is done.
4. You need reproducibility, auditability, or tight cost/latency.

Use an **agent** (model-driven) when the task is genuinely open-ended and cannot
be hardcoded without becoming brittle - and then keep the deterministic gates on
its side-effects, calibrate any judgment on the critical path, and prefer the
least autonomy that solves the task.

Use a **loop** only when all four are true:

1. The task repeats often enough that automation removes recurring human work.
2. Verification is automated and independent of the agent's self-report.
3. Budget/capacity is explicit, capped, and observable before work starts.
4. The agent has the tools, logs, and state needed to inspect failures.

If any condition is missing, keep the surface advisory, one-shot, or
human-gated. The minimum viable loop is an automation trigger, a reusable context
package, durable state, and a verifier gate. Goal loops come before meta/team
loops; Deepr only widens autonomy after the smaller loop has acceptance metrics
and failure telemetry.

## Rollout and Versioning Discipline

Agentic surfaces move through explicit rollout stages:

1. **Prototype** - manual or local-only, no unattended writes or spend.
2. **Shadow** - runs beside the baseline and records deltas, without changing
   state or routing production work.
3. **Pilot** - opt-in for a bounded user, expert, tool, or task class with
   tighter budgets and extra telemetry.
4. **Limited production** - default for a narrow surface after verifier,
   recovery, and cost metrics are stable.
5. **Full production** - broad default only after regression evidence and CI
   coverage prove the verifier and recovery path hold.

Prompts, tool specs, schemas, eval sets, memory policies, and orchestration
graphs are versioned when a host, user, scheduler, or stored artifact depends on
them. Versioning is not ceremony: it makes failures bisectable, lets agents hand
off state safely, and keeps prompt or graph changes testable against the same
golden and adversarial cases.

State-changing surfaces must document retry behavior, idempotency keys or
deduplication strategy, and rollback or compensation behavior before moving past
pilot. Planning and irreversible execution stay separated; the workflow decides
when a proposed action is authorized to spend, write, publish, modify
permissions, or call an external side-effecting tool.

## Invariants

- Determinism guards side-effects and flowchartable control flow; it never
  stands in for semantic judgment (no hardcoded meaning).
- No self-declared "done" or "confident" on the critical path is trusted without
  ground-truth measurement (calibration, continuity, end-to-end verification).
- No loop is admitted without a verifier gate, a budget/capacity envelope,
  durable state, and a typed stop condition.
- The persistent metered-spend wallet is CLI-funded local authority for
  attended work only. Every paid job has a separately confirmed finite
  reservation ceiling. The wallet has no automatic refill or overdraft and
  never authorizes MCP, schedules, loops, automatic fallback, or a model to
  widen its own spend authority. Provider-side prepaid credits or a verified
  hard stop with overage disabled remain the stronger external boundary.
- Expert conversation is proposal-only. Deterministic orchestration owns
  roster, frozen snapshots, dispatch bounds, lineage, cancellation, resume,
  trace-only writes, and typed stops; model output cannot authorize spend,
  tools, graph commits, or expert-state writes.
- Acceptance rate and cost per accepted knowledge change are workflow metrics;
  if the loop rejects most attempted changes, it stays supervised while prompts,
  tools, or verifiers improve.
- Every model judge is calibrated and bias-checked before its verdict is trusted.
- Autonomy is set per surface at the lowest level that solves the task; raising
  it is a deliberate, reversible decision with the side-effect gates intact.
- Factual belief support gates do not apply unchanged to original ideas,
  hypotheses, or stances. Those states need provenance of thought, uncertainty,
  explicit admission status, and disconfirmation hooks, not online-source
  vetoes. Model form assessment and operator-confirmed apply are not human
  review, truth verification, or novelty verification.
- Synthesized expert brief freshness guards (`src/deepr/experts/brief_freshness.py`,
  `deepr expert brief-freshness`, #398) check deterministic structural receipts
  (study fingerprint, declared scope, cited and in-scope source SHAs, source
  supersession/withdrawal, belief revision counts, and `as_of` record cutoffs)
  to decide whether a cached brief is fresh, historical-only, or must drop down
  to retained source evidence. Code never infers semantic relevance from prose
  keywords and never shortcuts current retrieval with a stale brief.
- Evidence-isolated research lane packets (`src/deepr/experts/research_team.py`,
  #394) guard worker isolation (question, scope, and corpus manifest only),
  verbatim source re-read on synthesis, canonical content-hash origin
  deduplication for syndicated URLs, and durable `in_progress`/`partial`/`final`
  handle state without canonical memory writes. Single focused research remains
  the default (`DEFAULT_RESEARCH_MODE = "focused"`).
- Generated portable artifacts (OKF bundles, portable evidence briefs in
  Markdown and optional JSON Canvas 1.0, digests, reports, skills) are derived
  views or ingestion sources, never authoritative state. Portable brief export
  (`deepr expert export-brief`, #399) guards file preview, overwrite refusal,
  export-scope filtering, quoted-vs-inferred labeling, and JSON Canvas 1.0
  form conformance without model calls, live refresh, external embeds, or
  tested-consumer claims.
- Formation coverage & diagnostics (`src/deepr/experts/formation_diagnostics.py`,
  #475) compute deterministic corpus denominators, readable source counts,
  typed failure categories, and corpus/model-pinned resume eligibility without
  model calls, disguised rebuilds, or fabricated failure causes. Substantive
  citation audits (`src/deepr/experts/citation_evidence_audit.py`, #476)
  separate headings/bibliography/abstentions from factual claim sentences and
  flag structural risks (dated categorical claims, correlation-to-causation,
  same-work echo, missing delivered anchors) strictly as non-authoritative
  advisory review aids; independent semantic review remains unperformed.
  Campaign review receipts (`src/deepr/experts/campaign_receipt.py`, #477) fold
  read-only artifacts over declared manifest lanes without launching workers.
- Local text/image readiness (`src/deepr/backends/local_readiness.py`, #482)
  separates text generation from text-to-image capability, keeps fit `"unknown"`
  unless backed by metadata, refuses generic loopback image URLs, and writes
  scoped `$0` smoke receipts only after explicit `--confirm`. Native `llama.cpp`
  execution (`src/deepr/backends/llama_cpp.py`, `llama_cpp_admission.py`, #474)
  enforces pinned binary/shard SHA-256 launch receipts, single-model loopback
  introspection, tool refusal, strict JSON/length checks, and slot-release
  verification without automatic fallback or default changes. Bounded Nemalo
  evidence handoffs (`src/deepr/experts/nemalo_handoff.py`, #478) validate
  `nemalo-evidence/1` and `nemaloevidence2:` locators read-only, deduplicate
  excerpts by work root, and preserve `byte_status: "not_revalidated"`.
  Distinct selection and verification receipts for the same text preserve
  replay inputs without adding independent corroboration. A saved file
  alone cannot verify source bytes.
- Milestone personal identity (`src/deepr/experts/milestone_identity.py`, #479)
  separates filed IDs from model-chosen display names, enforces research-ready
  prerequisites and deduplicated milestone IDs deterministically, exposes
  read-only `$0` previews and explicit decline opt-outs, and never treats persona
  or chosen names as factual authority. Qualified self-described portraits
  (`src/deepr/experts/portrait_lifecycle.py`, #480) validate structured briefs,
  reject declined or ambiguous descriptions before dispatch without demographic
  stereotype injection, verify PNG structure before promotion, bind outputs to
  card revision hashes without automatic re-renders on card edits, and keep
  generic `DEEPR_LOCAL_IMAGE_URL` blocked. Memory lifecycle separation
  (`src/deepr/experts/memory_lifecycle_status.py`, #481) distinguishes draft
  `evidence_graph` counts (`is_canonical_tkg: false`) from canonical TKG
  `beliefs/beliefs.json` and `events.jsonl` and preserves `authored_notes.md`
  across regenerable wiki builds without auto-promoting draft findings.
  Practitioner consult enrichment (`src/deepr/experts/consult_enrichment.py`)
  deterministically routes and packs reviewed playbooks (with counterexamples),
  supersession-filtered operator outcomes (prioritizing failures and mixed
  outcomes), standpoint shifts and self-identified limits from `self.json`,
  2-hop read-only TKG edges, and optional crux rows at `$0` without promoting
  drafts, mutating beliefs, or scoring meaning. Structured `json_schema` form
  enforcement (`brief_json_schema`), prompt KV reuse (`cache_prompt`), and
  fail-closed `DEEPR_LLAMA_CPP_LAUNCH_RECEIPT` admission via
  `src/deepr/backends/local_backend_resolver.py` constrain output structure
  and local runtime identity only; calibrated model judgment still owns stances,
  falsifiers, and dissent. Outcome reflection
  (`src/deepr/experts/outcome_learning.py`) deterministically links `failed` and
  `mixed` operator outcomes to belief recalibration alerts and draft playbook
  candidates (`status="draft"`) without auto-modifying beliefs or auto-approving
  playbooks. Legacy TKG promotion (`src/deepr/experts/tkg_promotion.py`)
  now provides a read-only, unreviewed `$0` diagnostic. Retained-source hashes
  do not establish claim-level semantic support, and `--apply` is held pending
  reviewed admission with exact preview binding. Existing canonical beliefs and
  edges remain unchanged. Nemalo library watch (`src/deepr/experts/nemalo_watch.py`) detects
  increments via `operations_sequence`, runs journal `evidence-check`, requires
  explicit `--apply` before retaining bounded excerpts, and never auto-downloads
  search discoveries.

## Sources

Workflow vs agent + start-simple: Anthropic, *Building Effective Agents*
(anthropic.com/research/building-effective-agents, Dec 2024). Hardcoded-logic
fragility + "less structure, more model": Anthropic, *Effective Context
Engineering for AI Agents*
(anthropic.com/engineering/effective-context-engineering-for-ai-agents, 2025).
Self-declared-done: Anthropic, *Effective Harnesses for Long-Running Agents*
(anthropic.com/engineering/effective-harnesses-for-long-running-agents, 2025).
Harness engineering and loop practice checked again on 2026-06-25:
OpenAI, *Harness engineering: leveraging Codex in an agent-first world*
(openai.com/index/harness-engineering/, Feb 2026); Anthropic, *Harness design
for long-running application development*
(anthropic.com/engineering/harness-design-long-running-apps, Mar 2026);
OpenAI Cookbook, *Build an Agent Improvement Loop with Traces, Evals, and
Codex* (developers.openai.com/cookbook/examples/agents_sdk/agent_improvement_loop,
May 2026); OpenAI Cookbook, *Build iterative repair loops with Codex*
(developers.openai.com/cookbook/examples/codex/build_iterative_repair_loops_with_codex,
May 2026); OpenAI Cookbook, *Building Reliable Agents with Memory and
Compaction*
(developers.openai.com/cookbook/examples/agents_sdk/building_reliable_agents_memory_compaction,
May 2026). The useful update for Deepr is that traces, feedback, evals,
context packs, and explicit handoffs are now the core loop artifact, while
provider-specific harness assumptions must remain swappable as models improve.
Gate-the-tools-not-the-reasoning + autonomy levels: NVIDIA, *Agentic Autonomy
Levels and Security* (developer.nvidia.com/blog/agentic-autonomy-levels-and-security/,
Feb 2025). Autonomy decoupled from capability: Morris et al., *Levels of AGI*
(arXiv 2311.02462). Autonomy as deliberate design: Feng, McDonald, Zhang,
*Levels of Autonomy for AI Agents* (arXiv 2506.12469, 2025). Regularize toward
least autonomy: HuggingFace smolagents, *Introduction to Agents*
(huggingface.co/docs/smolagents/en/conceptual_guides/intro_agents). Long-horizon
reliability: METR, *Measuring AI Ability to Complete Long Tasks* (Mar 2025) and
*time horizon limitations* note (Jan 2026); Ord, *Is there a half-life for the
success rates of AI agents?* (arXiv 2505.05115); Sinha et al., *The Illusion of
Diminishing Returns: Measuring Long Horizon Execution in LLMs* (arXiv 2509.09677).
LLM-as-judge bias: Ye et al., *Justice or Prejudice?* (arXiv 2410.02736).
Structure-improves-reliability counterweight: AgentSpec, *Customizable Runtime
Enforcement for Safe and Reliable LLM Agents* (ICSE 2026).

Confidence: workflow/agent framing, autonomy-level taxonomies, long-horizon
decay, and judge-bias findings are high-confidence (primary sources). The exact
80%-vs-50% horizon multiple (~5x) is approximate (METR 80% curve via secondary
analysis). Quotes were taken from live pages on 2026-06-13; re-verify before
relying on any single line in print.

Banner policy and width guards constrain presentation form: terminal attendance,
accessibility, bounded sleeps and synchronized frames. The seen marker controls
an optional reveal, not execution eligibility. Inventory renders the same
collected source, quota and admission fields at either width; a fitted table is
not a new capacity proof. See [terminal banner and width](../design/terminal-banner-width.md).

The optional companion projects recorded workflow state and the same Pushback
rows already displayed. It never classifies the question or grades advice.
Terminal capability, scoped opt-outs and bounded active-work refresh guard
presentation form only; routing, budgets, canonical writes and machine payloads
keep their owning seams. See [the companion decision](../design/optional-companion.md).

The rejected 2026-10-21 query-group and cue-placement designs remain historical
proposals in [evidence selection](../design/evidence-selection-and-delivery.md).
They do not change the shipped boundary: deterministic delivery and accounting
receipts report what happened; source-grounded review judges meaning. Four
pilot calls brought the task to 208 native attempts at `$0` direct provider API
cost. Hardware and review-service usage/cost remain unknown.
