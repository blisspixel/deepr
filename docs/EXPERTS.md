# Expert System Guide

> **Note**: Model names and capabilities live in the registry (`../src/deepr/providers/registry.py`), the single source of truth. AI moves fast - verify at provider websites.

## Overview

A persistent expert is intended to be a continuing domain-specialized digital
agent, not a collection of retrieved facts. Work with a specialist over time:
discuss problems, understand its standpoint and methods, explore its questions,
investigate alternatives, ask what would change its position and bring the
outcome of useful work back for learning.

Its retained research library, hypotheses, open questions, positions and
reviewed methods carry across sessions. Optional self-described identity and
presentation, the temporal graph, the readable wiki, scoped interactions and
experience records have distinct roles. They support the expert's evolving
understanding; no one record or generated answer constitutes the expert's
whole identity. Current runtime and learning limits are documented below.

Choose how the team works on a question. A consult synthesizes stored
perspectives. An [experimental investigation](#experimental-evidence-first-investigations)
lets specialists frame their own questions and challenge a peer's reasoning
within a fixed budget. You control what becomes durable knowledge. Local
execution requires an admitted backend. Plan quota is visible only and
autonomous metered expert work is blocked.

Those records are infrastructure. The product target is an expert that develops
through study, judgment, prospective prediction, observed outcomes, and
review-gated revision, then transfers what it learned to future problems.
Accumulated state, graph size, and recall are not substitutes for measured
improvement in judgment.

Every serious expert should start with an explicitly unreviewed blueprint draft
that names its proposed mission, non-goals, real decision use cases, source
policy, update cadence, and held-out acceptance cases. A zero-call preflight
validates structure and packages the draft for review without claiming semantic
quality or authority. Only an operator-attested applied blueprint becomes
canonical evaluation intent. Later, operator-attested outcome records capture
whether an expert-supported decision succeeded, failed, was mixed, or remains
unresolved. Deepr does not verify reviewer identity or claim human authorship.
Neither canonical artifact authorizes spend, provider dispatch, belief changes,
routing changes, or external actions.

`deepr expert memory-card NAME` previews a generated `EXPERT.md` orientation
view. Add `--write` to atomically write it under the expert directory. The card
is a `$0`, read-only derived view over profile, manifest, belief events,
self-model state, and metacognitive perspective state such as original ideas.
It is useful for humans and host agents, but it is never canonical memory and
should not be hand-edited as authority.

The planned [expert agent session](design/persistent-expert-agent.md) connects
these stores to model-directed evidence inspection, investigation, experience,
and reviewed procedure reuse. Identity and personality can persist while
conclusions change. Conversation history, working episode state, and admitted
knowledge have separate authority. This is not a claim that a new session
command or unrestricted skill execution is available.

## Work with a returning specialist

Start with one recurring decision and name the specialist responsible for it.
For an existing expert with retained sources, the following example assumes
an owned local model and an expert filed as `Parcel policy`. Substitute a name
from `deepr expert list`. Profiling makes a local model call and saves a card.
The knowledge command regenerates Markdown from the existing study and brief.

```bash
deepr expert list
deepr expert profile "Parcel policy" --local
deepr expert knowledge "Parcel policy"
deepr expert currency "Parcel policy"
deepr expert consult "Which rule applies at Oak, what changed and what would you verify?" --expert "Parcel policy" --local
```

**Meet the specialist.** The optional milestone profile (`--milestone`
once a usable research foundation exists, or `--preview` to check readiness at
`$0`) asks the model for its own chosen name, voice, appearance, standpoint,
open questions, limits, and self-chosen `portrait_brief` (or `--decline` to opt
out cleanly). Use the filed name for commands even if the expert introduces
itself as Hazel. A later profile pass keeps the chosen name and appearance. Voice
can change. Updating or creating a card never silently auto-renders a portrait;
preview and render explicitly with `deepr expert portrait "Parcel policy" --preview`
and `deepr expert portrait "Parcel policy" --provider local_cli` when an attested
`$0` local image backend is configured. If two experts propose the same new name or someone edits this card during a
refresh, retry after checking the saved cards. A damaged shift history
stops the refresh before generation. Preserve the original file and recover
a known good copy before retrying. A changed standpoint must
identify the prior view and explain the change. Check the evidence before accepting
a claim of growth or assuming that an empty history means nothing changed.

**Keep the filed name stable.** Choose it before adding material. The
Python method `ExpertStore.rename` can correct an idle registration with
only a profile and its empty folders. Once the expert has a personal card,
documents, playbooks or other records, keep its existing filed name.
Moving a directory cannot migrate the owner recorded in those files.
If an older installation already moved an expert, preserve the whole
directory and recover a verified backup under its original name before
refreshing. Do not discard its history to make the new name work.

**Open its notebook.** Follow the generated `knowledge/INDEX.md` pointer
inside that expert's directory. Trace a position to findings and retained
sources. Check dates, missing support and unresolved citations. Keep authored
notes separately. Generated pages may be rebuilt. The evidence graph connects
records, the perspective graph describes the expert's reading of them, and
time filters limit which records are eligible for a particular question.

When a position ledger contains versions, follow **Read each recorded
position and revision** in the generated index. Read the earlier stance,
its condition for reconsideration and any unresolved dissent. A position
missing from a later brief may simply have gone unstated. A link to current
reasoning appears only for a live version with the same thread and stance.
Use the original ledger for exact records and the earlier wiki for the
original citations. Regenerating the wiki does not generate a portrait.

**Compare two visits.** Use the same saved expert name at both cutoffs.

```bash
deepr expert history-diff "Parcel policy" --from 2026-10-04 --to 2026-10-11 --json
```

Add `--belief ID` to restrict the comparison to that claim and its incident
relationships. A text filter resolves the earlier wording first, then the
later wording if necessary. Prefer the stable ID for ambiguous wording.
Omit the filter to compare all positions as well. The summary counts all
matching relationships. If `edges.details_truncated` is true, the response
includes at most 200 additions and 200 removals. Narrow the question by
claim or edge type to inspect individual relationships.

**Ask for another perspective.** If a second expert exists, name both
explicitly. Today's council reads stored perspectives and runs a synthesis.
Members do not exchange turns. For example, ask which parts of a proposed
retry require a policy check and which require an experiment.

```bash
deepr expert consult "Should we resend after a lost acknowledgement? Separate the two risks." --expert "Parcel policy" --expert "Kiosk reliability" --local
```

**Return after a decision.** Use the outcome and review commands below to
compare the recommendation with what actually happened. Check that the next
answer uses the relevant correction and preserves any exceptions. Recognizing
when to ask a colleague, initiating a refresh and learning a transferable
procedure across visits are [team development goals](research/returning-expert-teams.md).
See the [local trial](validation/returning-specialists-2026-12-17.md) for
what survived a restart and what still needs review.

**Reuse a specialist across projects without duplicating state (#484).** Keep one
canonical specialist store (`stable_expert_id`) and let independent projects
discover and hand off bounded evidence at `$0`:

```bash
deepr expert discover "idempotency retry webhook" --scope protocol --json
deepr expert brief-handoff "Archive Specialist" --project-id proj-b --host-id claude --authorize-scope --allowed-origin docs.method.example --private-marker SECRET_A --inapplicable-context legacy_only --question "What applies in Project B?" --json
```

`deepr expert discover` (and 56th MCP tool `deepr_expert_discover`) matches on
declared domain, description, brief orientation, settled/live claims, open
questions, limitations, and study findings, never by chosen name or portrait,
and abstains with `no_relevant_specialist` rather than auto-creating a placeholder.
`deepr expert brief-handoff` requires `--authorize-scope`. The project ID
alone grants no access. An origin must match a complete, case-sensitive
origin key or the exact HTTP(S) hostname. A parent domain, path fragment
or search parameter cannot authorize another host. Choose the smallest
source set you want the other project to see.

For a repeat visit, take the full lowercase `sha256` from a previously
authorized `durable_base_expertise.permitted_sources` record. Repeat
`--source-sha256` for each required source.

```bash
deepr expert brief-handoff "Archive Specialist" --project-id proj-b --authorize-scope --source-sha256 "$SOURCE_SHA256" --question "Which retry assumptions changed?" --json
```

Every requested version must still be active, readable, hash-verified and
within the origin, private marker and observation cutoff (`--as-of`) filters.
Otherwise the command returns `abstained=true` without a partial handoff.
`utf8_bytes` and the digest describe retained text with LF line endings.
An original PDF or other acquired file has its own identity.

Check `source_shas` for all sources linked to a claim or revision. Current
positions require a matching brief and study. When a new position is
recorded, Deepr saves the original source digests with it. Handoffs omit
older revisions that lack these links. A later study can reuse the same
finding ID for different evidence.

When you use \`--belief\` with \`history-pack\` or \`history-diff\`, Deepr skips
the separate position ledger. Positions have no belief IDs. Omit the filter
to include the expert's positions at the requested cutoff.

A narrower scope omits general orientation, settled statements, open gaps
and commentary such as dissent and revision reasons. Those fields lack
individual source links. Check `scope_audit.unattributed_context_withheld`
before interpreting a blank field. A brief can list verified sources
without any transferable claims. A valid hash establishes text identity
alone. Review the original evidence and disagreements before acting.

Use `--inapplicable-context` to flag exceptions and `--temp-context` for
ephemeral notes. The command leaves canonical memory unchanged and grants
no permission to execute tools or publish the result. Use
`evaluate_returning_vs_fresh_study` in `deepr.experts.cross_project_reuse` to
compare returning specialists against fresh investigators on valid claims,
duplication, decision-changing misses, and negative-outcome recall without
conflating raw recall or stale claims with expertise. See the
[cross-project reuse validation record](validation/cross-project-specialist-reuse-2026-12-25.md).

### Qualifying a self-portrait for the Expert Hub

The current demo roster is seeded. A screenshot of a returning specialist
needs a separate record for [#527](https://github.com/blisspixel/deepr/issues/527)
and [#522](https://github.com/blisspixel/deepr/issues/522). This is the
acceptance checklist for a future local run.

1. Start with a consenting, persistent specialist in an approved workspace.
   Inspect `deepr expert profile NAME --preview --json`. Keep the filed ID
   stable. An admitted local milestone reflection may choose a display name,
   language, standpoint and portrait brief or decline. Keep the original
   response and card revision privately. A decline or absent brief ends the
   portrait workflow. Never fill it in for the specialist.
2. Review `deepr expert portrait NAME --preview --json` against that brief.
   Independently verify the local renderer, model bytes, outbound isolation,
   memory and exclusive capacity before authorizing one local render. Retain
   the model digest and any seed the renderer exposes alongside
   `portrait_receipt.json`. Verify the card revision, prompt, manifest,
   model ID, PNG hash, dimensions and zero-cost ledger entry. A preview
   records no completed render.
3. Reopen the same specialist after restart. Capture the working Expert Hub
   and profile with the chosen name and matching local image. Record the app
   revision, image and capture digests. Review visible fields, browser chrome
   and metadata for private content. Keep the capture private until the
   owner approves the exact public version.
4. For a public roster, qualify **at least four distinct specialists**.
   Aim for six to eight across different disciplines if enough volunteer.
   Verify every visible name and image against its own saved card and local
   receipt after restart. Capture the actual roster in one view without
   filling gaps with fixtures. A decline stands even if it delays publication.
5. Evaluate research separately. Retain the specialist's own question,
   evidence, disagreement or abstention, correction and delayed blinded
   transfer result. A portrait establishes presentation continuity only.

## Current capabilities and the next milestone

Experts retain sources, studied findings, positions, reasoning, perspective
history, and research pursuits. Explicit maintenance can acquire fresh context
and submit verified changes. Generated notebooks and memory cards expose that
state; their regeneration does not establish new learning.

Default consultation uses stored expert state. Experimental Python preparation
is explicit: `deepr expert consult -e NAME --prepare-python request.json`, or
MCP `deepr_consult_experts` with a `preparation` object. It requires one named,
formed expert, local synthesis, zero budget and the existing full installation. It checks only caller-declared
package/version coordinates through release-specific PyPI metadata and index
data; it does not inspect an installed environment or establish comprehensive
advisory, interpreter-support or API coverage. See the
[request contract](design/prepared-consultation.md#first-opt-in-slice-one-python-environment).
Temporary evidence and final-delivery receipts remain in private operation
storage; canonical expert state is unchanged. Failed or duplicate preparation
does not silently fall back to stored-only advice. Default-on preparation and
semantic useful-answer qualification remain open after the recorded bounded
  [live smoke and answer review](validation/prepared-consultation-2026-10-25.md).
  Windows preparation requires the existing full extra for private ACL support;
  unsupported installations refuse private work. Explicit
fresh-context maintenance remains a separate canonical update.

The [October 25 baseline pilot](validation/expert-baseline-2026-10-25.md)
completed all 48 answers with model review, without establishing a practical
memory benefit or human-calibrated semantic acceptance.

The [active roadmap](../ROADMAP.md#active-release-plan) sequences baseline
measurement, prepared consultation, finding history and temporal retrieval,
perspective synthesis, then repeated-use proof. The
[delivery plan](plans/living-expertise.md) defines acceptance and recovery.
Automatic outcome-driven learning and proven longitudinal benefit remain
planned; inspectable records alone do not establish them.

The point is not to preserve old answers. A stale expert can be worse than no
expert because it may confidently carry forward assumptions it does not know are
wrong. Deepr treats older beliefs and summaries as revisable priors, then uses
freshness checks, contradiction surfacing, perspective deltas, and watchlists to
find where the expert needs to update its understanding.

## Quick Start

Before using any local generation command, set `disable_ollama_cloud` to `true`
in the Ollama daemon user's `~/.ollama/server.json`, preserving other settings,
and restart that daemon. The standard Linux system service uses
`/usr/share/ollama/.ollama/server.json`; interactive and custom service homes may
differ. See [local Ollama setup](QUICK_START.md#local-ollama-setup).
An environment variable alone is insufficient. Deepr checks native
`/api/status` immediately before shared local requests and refuses unless it
reports `cloud.disabled=true` with source `config` or `both`.
Formation preflights before research. Capacity and connected doctor show the
same preliminary cloud/model evidence; offline doctor leaves it unchecked.
An observed ready state never replaces dispatch-time validation. A refusal
during study stops further calls, retains earlier completed lenses and chunks,
and records `capacity_refused` with a nonzero result instead of `parse_failed`.
Local OpenAI-compatible requests use a fixed credential allowlist,
ignore environment proxies, follow no redirects, and retry zero times. This
prevents a signed-in Ollama cloud model or ambient provider credential from
silently turning a local-labeled command into remote spend.

```bash
# Generate and edit an explicitly unreviewed purpose draft.
deepr expert blueprint "Azure Architect" --template --output expert-blueprint.json
# Perform every available deterministic pre-review check and save the result.
deepr expert blueprint "Azure Architect" --from-file expert-blueprint.json --output expert-blueprint-preflight.json
# Apply only after actual review, recording an operator attestation.
deepr expert blueprint "Azure Architect" --from-file expert-blueprint.json --apply --attested-by operator

# Create a local expert from documents.
deepr expert make "Azure Architect" --local --files docs/*.md

# Build a research foundation using free search and an installed local model
deepr expert make "UI Experience Expert" --local -d "UI/UX for agentic research tools"

# Consult stored expert knowledge on local capacity.
deepr expert consult "How should we review this architecture?" --expert "Azure Architect" --local

# Record the later observed decision result without changing expert knowledge.
deepr expert record-outcome "Azure Architect" --decision-id migration-2026 --summary "Choose the migration architecture" --result mixed --observation "Availability improved, but recovery time missed its target." --attested-by operator
deepr expert outcomes "Azure Architect"
# Join registered predictions, consult metadata, and current outcome observations in a read-only view.
deepr expert experience "Azure Architect"

# Inspect the original answer, delivered evidence and later observations.
# Select an outcome ID from the overview, or use an exact decision ID.
deepr expert review-decision "Azure Architect" --decision-id migration-2026
deepr expert review-decision "Azure Architect" --outcome-id OUTCOME_ID --compare-trace TRACE_ID --json

# Regenerate the expert's derived memory card for humans and host agents
deepr expert memory-card "Azure Architect" --write

# Ask Deepr for the highest-value next actions from current structural evidence
deepr expert next "Azure Architect"
```

Decision reviews print dated Markdown or the equivalent JSON packet without
writing expert state. Redirect stdout to save a derived review. Original answers,
context and all observations for the selected decision remain visible, including
superseded outcomes. Missing legacy evidence stays unavailable. An explicit
comparison reports recorded input changes; it never infers that advice changed,
improved or applies to the same environment. The review prompts remain unreviewed.

All production plan adapters are currently execution-blocked. Claude safe
mode does not confine managed-policy hooks. `deepr capacity` lists each
adapter's refusal; a zero-dollar budget does not override it. Use `--local`
for the supported expert workflow after owned-local capacity checks pass.

Knowledge pages show the quoted excerpts behind findings and each position's
recorded support label. New perspective statements distinguish studied sources,
broader knowledge and reasoning; older paragraphs say their origin was not
recorded. These labels and literal matches are inspectable signals, not a
qualification of the expert's advice. `expert knowledge` regenerates these
views without rewriting earlier immutable versions.

Consult prints the complete answer, Grounds, Support, Currency and Pushback.
It discloses missing data and model truncation. For one local expert, an explicit
model override wins, then the completed formation model while its published
artifacts match, then the original local profile and environment/inventory.
A failed first build remains visible in `status` and `health`; `next` prioritizes
formation over maintenance while a new local expert lacks its foundation.

Native Ollama completions used by local consult, study and investigation record
content-free `$0` intent, dispatch and terminal events in the configured cost
ledger. Refusals and cancellations remain visible; an interrupted dispatch
without a terminal receipt has an unknown outcome. Ledger failure blocks a new
dispatch or surfaces a settlement error. Prompts and answers stay in their
existing research/consult records, and inspection-only preflight writes no ledger.

## What Should This Expert Do Next?

```bash
deepr expert next "Azure Architect"
deepr expert next "Azure Architect" --limit 5 --json
```

The command reads operator-attested-blueprint presence, the current claim count,
freshness, open gaps,
contradictions, and durable loop outcomes, then returns a short list of
argument arrays. It costs `$0`, runs no recommended command, and changes no
state. The capacity check precedes scheduled compiled sync so the navigator
does not assume local Ollama is available or fall through to metered use.
`foundation`, `recovery`, `learning`, and `maintenance` are operational
navigation stages only. They are not semantic maturity scores and cannot prove
that an expert's perspective is accurate or improved.

## Creating Experts

### Define Purpose And Acceptance First

```bash
deepr expert blueprint "Expert Name" --template --output expert-blueprint.json
# Edit every blank required field, then create a non-authoritative preflight.
deepr expert blueprint "Expert Name" --from-file expert-blueprint.json --output expert-blueprint-preflight.json
# Apply only after actual review.
deepr expert blueprint "Expert Name" --from-file expert-blueprint.json --apply --attested-by operator
```

Templates are intentionally incomplete so a generic domain label cannot become
false precision. A completed draft uses `deepr-expert-blueprint-draft-v1`, not
the canonical blueprint schema. Preflight strictly validates, normalizes,
hashes, summarizes, and adds review questions without writing canonical state.
Its status is `structurally_valid_unreviewed`; it explicitly denies human-review
claims, semantic assessment, and scope authority. Apply appends a complete
operator-attested revision under the canonical expert directory and reapplying
identical content is idempotent. The canonical record says
`identity_verified: false` and `human_authorship_claimed: false`. A draft and
preflight can be prepared before the expert profile exists.
See [expert-purpose-and-value-loop.md](design/expert-purpose-and-value-loop.md)
for the contract and longitudinal evaluation plan.

### Basic Creation
```bash
deepr expert make "Expert Name" --local --files path/to/docs/*.md
```

### Local-Only Creation
```bash
deepr expert make "Expert Name" --local -d "Domain description"
deepr expert subscribe "Expert Name" "Domain topic"
deepr expert sync "Expert Name" --local --fresh-context -y
deepr expert sync "Expert Name" --local --deep-context -y
```

`--local` creates a profile and develops its research foundation by default:
bounded free search, retained sources, three study lenses, a reasoned brief,
evidence graph, and linked Markdown. `--files` adds UTF-8 seed documents;
binary documents need text conversion before the initial study. Use
`--no-discovery` to study only retained material or `--profile-only` to save
identity and seeds without inference. The local `--learn` flag is redundant;
the metered curriculum options remain refused.

`expert build NAME` retries an incomplete foundation with a new bounded record;
completed chunks are reused only when their effective source slices, lens,
prompt, chunk policy, native options and attested model digest match. A legacy
lens-only record is reread once. Default limits
are 12 queries, 12 URLs, 120,000 study characters, 40 model calls and 45 minutes.
Use `--max-minutes 360` to explicitly allow up to six hours of owned-local work,
or `--max-corpus-chars 60000` to explicitly study less retained material. These
options apply to `expert build` and `expert make --local`; they do not raise the
40-call ceiling. Matching retries reuse inspectable acquisition; use build's
`--refresh-sources` to deliberately reacquire it. No model, lens or corpus
reduction happens automatically. Failed chunks are retried, and a failed
checkpoint write stops execution before the next call.

`expert status NAME` shows the latest formation progress, completed/reused
chunks and measured approximate ETA. ETA starts unknown and calibrates from
actual completed work without a hidden inference probe. Predictions are
advisory because hardware contention and synthesis times vary. Builds remain
foreground processes; no durable detached CLI runner is shipped.

Capacity and doctor can observe AMD utilization and dedicated VRAM through
Linux DRM sysfs. Intel i915/xe devices are detected with unknown utilization
where no supported unprivileged counter exists. Dedicated iGPU VRAM is not its
complete shared-memory capacity. Connected doctor reports Ollama running-model
GPU residency when available; offline doctor makes no provider HTTP request.
Missing NVIDIA tools never establish CPU execution.

`expert knowledge NAME` regenerates linked Markdown from actual study, brief,
source and position-history records, with no model or network call. Inspect
`formation/current.json` and `formation/runs/<operation>/review.md` for progress,
failures and limitations. Research completion does not certify advice quality
or question-specific currentness. See [the formation design](design/expert-formation.md).
Checkpoint recovery is described in [the checkpoint design](design/formation-checkpoints.md).

The current safety gate also blocks provider-backed `expert refresh` and
`--synthesize`, API `fill-gaps` including consensus and deep modes, and API
`expert sync --compile-claims`. Paid `deepr eval calibrate --corpus` is gated;
`deepr eval calibrate --from` remains a `$0` read of existing graded pairs.
Each metered surface returns only after it has migrated to one durable per-call
and parent-run budget transaction with storage and tool pricing. Use the
supported local expert paths.

After creation, `deepr expert next NAME` is the shortest path through the
available controls. An empty local profile receives a subscription plus local
fresh-context compiled-sync plan; a stale or failed expert receives repair
actions before new unattended work.

### Record Decision Outcomes

```bash
deepr expert record-outcome "Expert Name" \
  --decision-id stable-decision-id \
  --summary "What was decided" \
  --result succeeded \
  --observation "What happened after the decision" \
  --attested-by operator \
  --trace-id optional-consult-trace \
  --evidence-ref optional-outcome-evidence
deepr expert outcomes "Expert Name" --json
```

Outcome observations are operator attestations, not deterministic conclusions
from text or proof of reviewer identity. Corrections append a new record with
`--supersedes`; earlier observations remain intact. The summary reports counts
and evidence linkage only. It does not infer semantic quality, update
confidence, learn a lesson, or change routing.

### Evaluate Longitudinal Expert Value

```bash
deepr eval expert-value "Expert Name" --template --output expert-value-review.json
# Run every case under the four frozen arms, add blinded operator semantic
# attestations, attest the protocol, then verify hashes and aggregate.
deepr eval expert-value "Expert Name" --from-file expert-value-review.json --output expert-value-report.json
deepr eval expert-value "Expert Name" --from-file expert-value-review.json --artifact-root ./eval-artifacts --output expert-value-verified.json
deepr eval expert-value "Expert Name" --from-file expert-value-review.json --json
```

The template binds to the exact latest blueprint revision and is intentionally
invalid until every source world, arm policy, trial artifact, measurement,
operator semantic attestation, and protocol attestation is complete. Both
attestation objects record `identity_verified: false` and
`human_authorship_claimed: false`; Deepr does not convert them into a
human-review claim. The four arms are `fresh_research`, `static_history`,
`compiled_expert`, and `maintained_expert`. Each blueprint acceptance case must
appear once under every arm, using a linear sequence of at least two hashed
source worlds that include supportive evidence, distractors, and noise.

The evaluator reports correctness, source relevance, factual support,
uncertainty calibration, false support, invalidated-belief reuse, abstention,
retention, forward and negative transfer, update latency, reviewer effort,
construction and maintenance cost, per-consultation cost, observed outcome
links, pairwise deltas, reproducible 95 percent paired-bootstrap intervals, and
cost-only break-even estimates. Failed updates remain in the completion
denominator without a fabricated latency. Stale-memory review applies after
any operator-attested invalidation in the case's world or its predecessors;
an empty later invalidation list does not clear that history. Earlier worlds
never inherit later invalidations. Execution timestamps must advance through
worlds within each arm, while isolated arms and blinded reviews may be
scheduled independently. It does not run an arm, infer a semantic
label, emit a superiority flag, rank arms, assess statistical sufficiency,
claim causal attribution, or change a default. Operator-attested mode does not
open referenced files or verify attester identity. `--artifact-root` is the
explicit independent mode: it
recomputes every declared SHA-256 digest within one root and rejects absolute
paths, traversal, root or symlink escape, missing files, conflicting
declarations, and mismatches before writing a report. References preserve
significant whitespace. The report builder verifies the current workbook's
artifacts during that invocation; Python callers pass `artifact_root`, not a
cached `artifact_verification` dictionary. Manifest bytes are verified, but
nested source inventories and answer-to-review assignments remain operator
responsibilities. Both modes cost `$0` and
make no model, provider, or network calls; external arm execution can consume
recorded local, plan, or paid capacity.

Use `--fresh-context` when a local sync needs current web grounding. Use
`--deep-context` when the topic needs broader source coverage before the local
model synthesizes. Both modes stay free inside Deepr: explicit URLs are fetched,
and DuckDuckGo is used only when the optional package is installed. A
`DEEPR_SEARXNG_URL` value is configuration-readable and visible in diagnostics,
but SearXNG dispatch is blocked because Deepr cannot prove that every configured
upstream engine has zero marginal cost. API-key search backends are not used.

Search receives the subscription topic plus a bounded focus, while the local
model retains the full synthesis prompt. Search-discovered fresh packs need
two content-addressed sources and deep packs need three before generation;
explicit URL review retains a one-source path. If retrieval is thinner, Deepr
persists the attempted source pack and returns a retryable no-metered failure
without calling the model or advancing the subscription cadence.

### Gated Metered Autonomous Learning

Nonlocal `expert make` and `--learn` fail closed while hosted storage,
curriculum calls, nested research, and absorption move to one durable parent-run
budget transaction. Use local profile creation plus local
maintenance:

```bash
deepr expert make "FDA Regulations" --local --files docs/*.pdf
deepr expert subscribe "FDA Regulations" "FDA regulatory changes"
deepr expert sync "FDA Regulations" --local --fresh-context -y
```

Plan-quota sync is blocked. Local sync has no metered fallback.

### Learning Curriculum

The gated `--learn` design uses a synthesis model to generate a curriculum. The
example below illustrates the intended preview, not a dispatchable path:

```
Learning Curriculum (10 topics):
1. FDA 510(k) clearance process     Est: $0.20, 10 min
2. Pre-market approval requirements Est: $0.25, 12 min
3. Quality system regulations       Est: $0.15, 8 min
...

Total: $2.45
Budget limit: $5.00  WITHIN BUDGET

Proceed? [y/N]
```

## Expert Query and Chat

Standalone metered expert chat remains gated. `deepr expert chat`, browser
Socket.IO/REST chat, and `deepr_query_expert backend=api` fail closed before a
provider dispatch. This release does not claim live metered chat validation.
Restoration requires durable reserve, dispatch-mark, and settlement for every
provider call, hard output ceilings, all auxiliary calls charged to the parent
session budget, and serialized turns per session.

### Available Read-Only Paths
```bash
deepr expert consult "How should we handle tenant isolation?" --expert "Azure Architect" --local
deepr expert consult "Which assumptions need evidence?" --expert "Azure Architect" --local
```

MCP hosts can call `deepr_query_expert` with explicit `backend=local`.
Local queries compile stored expert context into one read-only,
no-tool turn and never fall through to a metered API. API council synthesis
exposes bounded contract inputs only; production metered dispatch is blocked in
the current release even with explicit approval and a positive budget.

For an agent-host workflow, call `deepr_list_experts`, then choose one of these
explicit local paths:

- `deepr_query_expert` with `backend=local` for one read-only turn.
- `deepr_consult_experts` with `synthesis_backend=local` for a one-shot bounded
  council over stored expert packets.
- `deepr_start_expert_conversation`, then
  `deepr_continue_expert_conversation`, for durable local-only continuation.
  Inspect with `deepr_get_expert_conversation` and close or purge with
  `deepr_close_expert_conversation`.

The MCP server process must reach its owned loopback Ollama runtime. The durable
conversation tools use opaque application handles, scoped ownership,
idempotency keys, optimistic versions, frozen expert snapshots, retention, and
no metered fallback. See [MCP Agent Test Guide](MCP_AGENT_TEST_GUIDE.md) for the
copy-ready host sequence and [MCP Integration Guide](../mcp/README.md) for stdio,
inbound loopback HTTP, scoped-key, and fail-closed outbound-validation posture.

### Gated Interactive Design

The interactive design can trigger research when it recognizes knowledge gaps,
but its metered provider dispatch is disabled:

```
You: How should we handle OneLake security for multi-tenant SaaS?

Expert: "I don't have specific guidance on this. Let me research..."

[Triggers: standard_research "OneLake multi-tenant security SaaS"]
[Cost: $0.15]

Expert: "Based on my research, there are three approaches:
1. Workspace-per-tenant isolation
2. Lakehouse-per-tenant with RLS
3. Shared lakehouse with strict RLS
..."
```

### Intended Metered Research Tiers

These tiers describe the gated interactive design. They do not dispatch through
a provider API. Use owned local capacity for current
execution and write-free preview for paid request envelopes.

| Tier | Cost posture | Use Case |
|------|--------------|----------|
| `quick_lookup` | Preview-only when metered | Simple factual questions |
| `standard_research` | Preview-only when metered | Moderate complexity |
| `deep_research` | Preview-only when metered | Complex topics |

Exact price and latency depend on the current provider, model, search tools,
and response bounds. The provider registry and preflight estimate are
authoritative; this guide intentionally does not hardcode volatile dollar or
time ranges.

### Gated Slash Commands and Chat Modes

The interactive design includes 27 slash commands (use `/` in web, `\` in
CLI). These commands do not authorize a metered provider dispatch.
Chat modes describe the intended expert behavior:

- **`/ask`** - Quick answers from knowledge base only
- **`/research`** - Default mode with all tools available
- **`/advise`** - Structured consulting recommendations with pros/cons
- **`/focus`** - Always-on chain-of-thought reasoning for complex analysis

Other useful commands:
- `/compact` - Summarize earlier messages to free token budget for longer sessions
- `/council "question"` - Consult multiple experts on cross-domain questions (see Expert Council below)
- `/plan "question"` - Break complex queries into parallel subtasks with live progress
- `/remember <text>` - Pin facts to the session context
- `/status` - Show session stats (messages, tokens, mode, budget remaining)
- `/help` - List all available commands

### Approval Flows

Expensive operations require approval before proceeding. The system uses three tiers:

| Tier | Behavior | Example |
|------|----------|---------|
| Auto-approve | Proceeds immediately | KB search, standard research |
| Notify | Shows cost, proceeds unless budget critically low | Deep research under $1 |
| Confirm | Blocks until user approves or denies | Deep research over $1, council over $3 |

These compatibility policy tiers are not spend authority. The production
metered-dispatch quarantine wins even after approval. In the web UI,
confirmation appears as an inline card in the chat. In CLI, it is a simple y/n
prompt.

### Context Compaction

Long conversations can exhaust the model's token budget. The `/compact` command summarizes earlier messages while keeping recent context intact:

```
/compact
# Compacted: 32 messages -> summary (kept last 4 messages)
```

The system suggests compaction automatically after 30+ messages or when estimated tokens exceed 80K.

## Preview a Curriculum

API curriculum `expert plan` is gated. It cannot yet bind curriculum
generation and every resulting call to one durable run ceiling. Use the `$0`
structural navigator instead:

```bash
deepr expert next "Azure Architect" --json
```

## Managing Experts

```bash
# List all experts
deepr expert list

# Get expert details
deepr expert info "Azure Architect"

# Delete expert
deepr expert delete "Azure Architect" --yes
```

## Updating Knowledge

### Manual Learning
```bash
# Research a topic and add to expert
deepr expert learn "Azure Architect" "Azure AI Agent Service 2026"

# Upload additional files
deepr expert learn "Azure Architect" --files new_docs/*.md
```

Topic learning and the explicit `expert learn-web` alias require two fetched,
content-addressed sources before local synthesis. Supplying a URL keeps
the one-source review path. Every attempt writes a source pack, manifest,
source notes, and snapshots below the configured expert root; successful runs
also write the synthesized report. Sparse retrieval exits retryably before a
model call and does not advance knowledge freshness. During absorption the
model selects the supporting source label for each candidate claim, and Deepr
stores only that durable source-note pointer rather than attaching every search
result to every belief.

### Fill Knowledge Gaps
```bash
# Preview the proposed work before execution.
deepr expert route-gaps "Azure Architect" --execute --local --dry-run --top 3
```

API `fill-gaps`, including consensus and deep modes, fails closed.
Use `route-gaps --execute --local` with admitted local capacity.

### Resume Paused Learning
`deepr expert resume NAME` works without the optional document packages at
lookup. A missing name returns exit code 2 with list and local creation
commands on stderr. Only DOCX conversion needs the [docs extra](INSTALL.md).
For an existing expert, direct API resume stays blocked pending the shared
durable transaction. Saved progress remains intact. Use
`deepr expert sync NAME --local` for separate local maintenance.

### Absorb a Report into Knowledge
Promote a completed research report into the expert's permanent beliefs instead
of leaving it a terminal artifact. Verification-gated: report-grounded claims are
extracted and weak claims dropped. The free word-overlap heuristics only *route*.
An initial model YES receives a fresh-context structured disconfirmation pass;
only two agreeing judgments can record a model-confirmed contradiction edge, so
phrasing-level false contradictions are not recorded as contested beliefs and
deduplication requires an explicit SAME verdict for every proposed merge,
including near-identical wording. Different, malformed or unavailable verdicts
preserve separate claims; disabling verification cannot authorize a merge.
The exact pair is checked again under the store lock before combining it.
Genuine conflicts are flagged
contested (the existing belief is never overwritten without approval); the rest
are integrated (deduped) with the report id as provenance. Metered runs apply
one `--budget` ceiling across extraction and every dynamically routed semantic
verdict, then report aggregate settled cost. Local inference remains `$0`.
```bash
# Preview what would be absorbed (writes nothing)
deepr expert absorb "Azure Architect" <job_id> --dry-run

# Absorb (REPORT_ID is the job id, same one you pass to --context; see deepr search)
deepr expert absorb "Azure Architect" <job_id> --min-confidence 0.7 --budget 0.10
```

### Reflect on a Report (quality gate)
Self-evaluate a report against its question before relying on or absorbing it:
scores grounding, completeness, calibration, and directness, then returns a
verdict (accept / revise / re-research) with issues and follow-up queries. A
natural pre-step to `absorb`. Normal metered reflection fails closed;
the scheduled capacity waterfall can run on admitted local capacity or
return a wait payload without spending.
```bash
deepr expert reflect "Azure Architect" <job_id> --scheduled
deepr expert reflect "Azure Architect" <job_id> --depth 2 --scheduled --json
```

## Knowledge Maintenance

### Health Check
Read-only, cost-$0 audit of an expert's knowledge state: freshness, recorded
contradiction candidates plus advisory router hits, claims missing source
provenance, decayed beliefs, lifecycle
archive candidates, the open-gap backlog, and documents ingested but never
synthesized. Prints findings plus a recommended-action menu (each action shows
its command, estimated cost, and the approval tier that would gate it).
Audit-only human and scheduled JSON output does not create a loop run or imply
that a recommended action is executing. Scheduled JSON uses
`deepr-health-check-action-plan-v2`. Explicit `--archive-stale` is a separate
mutation path and retains durable confirmation, overlap, and completion records.
Schedulable for periodic self-maintenance.
```bash
deepr expert health-check "Azure Architect"
deepr expert health-check "Azure Architect" --json   # structured, for agents
```

### Reconcile Missing Freshness Metadata

If a legacy or interrupted accepted write left an expert with live beliefs but
no knowledge cutoff, preview a cost-$0 reconciliation from the append-only
belief event log. The command accepts only an accepted create, update, or
revision event for a belief that is still live. `--apply` updates profile
freshness metadata and regenerates a Deepr-derived system message; it does not
call a provider, edit beliefs, or replace a custom system message.

```bash
deepr expert reconcile-freshness "Azure Architect"
deepr expert reconcile-freshness "Azure Architect" --apply -y
```

### Lifecycle Archival (consolidation pass)
Belief stores must not grow monotonically - the documented root failure mode
of agent memory. The audit lists beliefs eligible for archival, and
`--archive-stale` archives them ($0, no LLM). A belief qualifies only if it
passes every gate: decayed below the confidence floor, not updated or
re-evidenced in 90+ days, no recorded usage, and not a side of an open
contradiction (contested beliefs are signal, never garbage). Every archival is
event-logged with a full snapshot, so it is reversible belief-by-belief.
```bash
deepr expert health-check "Azure Architect" --archive-stale     # confirm first
deepr expert health-check "Azure Architect" --archive-stale -y  # no prompt
```
Design: [docs/design/belief-lifecycle.md](design/belief-lifecycle.md).

### Route Gaps to Instruments (and Execute the Fills)
Advisory by default (read-only, $0): map each open knowledge gap to the best
instrument to fill it - recon (infrastructure), distillr (academic), primr
(strategic), or general research (default) - with availability, cost estimate,
and rationale. With `--execute`, the highest-value research-route fills
actually run (budget-bounded, skip-not-fail) and their findings absorb through
the verification-gated pipeline. Specialist-instrument routes are deliberately
deferred with their command printed - paid multi-minute jobs never start as a
side effect of a sweep.
```bash
deepr expert route-gaps "Azure Architect"
deepr expert route-gaps "Azure Architect" --execute --dry-run    # preview, $0
deepr expert route-gaps "Azure Architect" --execute --local --budget 0 -y
```

### Stay Current: Subscriptions and Sync
Subscribe an expert to topics with a refresh cadence and per-sync budget; sync
researches only what is DUE with a delta-only prompt ("what changed since the
last sync; if nothing meaningful, say exactly so"), absorbs through the
verification gate, and reports the perspective delta. Idempotent per cadence
window - run it from cron or a host platform's scheduler and only due topics
spend money. A "no significant changes" answer skips the paid extraction.
```bash
deepr expert subscribe "Azure Architect" "Azure Landing Zone updates" --every 7 --budget 0.50
deepr expert subscriptions "Azure Architect"          # list, with due markers
deepr expert sync "Azure Architect" --dry-run         # preview, $0
deepr expert sync "Azure Architect" --local -y        # run due topics locally
```

### Auto Re-Research from Reflection
When `expert reflect` finds a report weak, it emits follow-up queries. With
`--execute-followups` they actually run (same budget discipline) and absorb -
reflection stops being advisory exactly when the report needs reinforcement.
```bash
deepr expert reflect "Azure Architect" <job_id> --execute-followups --scheduled --budget 0 -y
```

## Temporal Perspective Queries

Three read-side, cost-$0 queries expose belief changes, supporting history,
and open conflicts through CLI and MCP. These are one part of the expert's
larger understanding, alongside concepts, explanations, reasoned positions,
research experience, and open questions:

### What Changed (re-sync)
The perspective delta since a timestamp: beliefs added / revised / contested /
archived, each with its reason and current snapshot. The cheap way for you (or
a host agent) to catch up with an expert instead of re-reading everything.
Exact with no window limit on stores with the belief event log.
```bash
deepr expert what-changed "Azure Architect" --since 7d
deepr expert what-changed "Azure Architect" --since 2026-06-01 --json
```

### Contested (recorded candidates)
Recorded contradiction candidates with both sides' claims, confidence,
provenance, and `model_confirmed` or `unverified` assurance are surfaced
deliberately, never smoothed into a narrative. The assurance label describes
the verification process, not independent semantic ground truth.
Resolution stays with `expert resolve-conflicts`.
```bash
deepr expert contested "Azure Architect"
```

### Why (introspection)
Why the expert believes something: evidence roots, the confidence trajectory
from the append-only event log, supporting/derived-from chains walked over the
typed belief graph, and any recorded contradiction candidates with assurance.
Accepts a belief id or claim
text (fuzzy matched). Use it to debug trust in a claim instead of taking the
confidence number on faith.
```bash
deepr expert why "Azure Architect" "landing zone subscription vending"
deepr expert why "Azure Architect" belief-a1b2c3 --depth 3 --json
```

### Recall Boundary
Local recall is a router, not a verdict. Belief, concept, and original-idea
recall candidates return `candidate_only` metadata for the next verifier or
context-selection step. Original-idea candidates are labeled as
`perspective_state`, carry the non-factual promotion policy, and cannot become
verified external facts without a later review or graph-commit path. Belief
recall can use a persisted local vector index when a caller supplies an
already-gated query embedding or asks for an explicit local `$0` query
embedding with `--local-embedding-model`; stale claim vectors are ignored, and
embedding generation remains explicit. Operators can refresh the local
belief-vector index from precomputed vectors with
`deepr expert refresh-semantic-recall --embeddings-json`, or compute the
vectors through a local Ollama embedding model at `$0` with
`--local-embedding-model`; neither path calls a metered embedding provider,
and the precomputed path reports the declared upstream estimate separately
from Deepr spend. Claim verification can
carry recall hits as read-only `recall_context`; the concrete sync verifier now
uses that context in its bounded prompt, and still owns support, contradiction,
deduplication, temporal scope, and edge judgment.
`deepr expert sync --local --compile-claims --recall-embedding-model MODEL` embeds
ready claim statements through the same local `$0` Ollama embedder so verifier
recall context can use the indexed belief vectors; if the local embedder fails,
recall degrades to lexical routing without blocking the gated verification
call. The persisted claim-verification sidecar records the exact recall
packets the verifier prompt used, so each packet's `method` field shows which
route actually produced it.
Host agents can call MCP `deepr_semantic_recall` for the same read-only
boundary.
```bash
deepr expert semantic-recall "Azure Architect" "subscription vending guardrails" --json
deepr expert semantic-recall "Azure Architect" "gpu deployment bottleneck" --query-embedding "[0.1,0.9]" --embedding-model local-test --no-lexical-fallback --json
deepr expert semantic-recall "Azure Architect" "gpu deployment bottleneck" --local-embedding-model nomic-embed-text --no-lexical-fallback --json
deepr expert refresh-semantic-recall "Azure Architect" --embedding-model local-test --embeddings-json ./belief-vectors.json --json
deepr expert refresh-semantic-recall "Azure Architect" --local-embedding-model nomic-embed-text --json
deepr eval recall "Azure Architect" --cases ./recall-cases.json --local-embedding-model nomic-embed-text --save
deepr expert sync "Azure Architect" --local --compile-claims --recall-embedding-model nomic-embed-text -y
```

### Self-Model (read-only current state)
Build a derived `deepr-expert-self-model-v1` record from the profile and
manifest. It reports capabilities, limits, current goals, calibration, learning
strategy, continuity, blockers, unresolved risks, and a bounded current-focus
packet for consults, sync learning loop records, and sync capacity waits. It
does not change goals, write expert state, or run a model.
```bash
deepr expert self-model "Azure Architect"
deepr expert self-model "Azure Architect" --focus-limit 3 --json
```

### Memory Card (generated `EXPERT.md`)
Preview or regenerate a durable orientation card for humans and host agents.
It includes identity policy, current stance, explicitly tagged theories and
insights, self-research agenda, what would change the expert's mind, agency
scope, calibration, goals, beliefs, gaps, contradictions, collaboration
guidance, and update policy. The card is derived from structured expert state,
costs `$0`, and is not canonical memory.
```bash
deepr expert memory-card "Azure Architect"
deepr expert memory-card "Azure Architect" --write
deepr expert memory-card "Azure Architect" --json
```

### Memory Lifecycle, Nemalo Handoffs, Portraits, and Campaign Receipts

Inspect progress, retained bytes, study coverage and proposed identity
steps without generating a profile or rendering a portrait.

```bash
deepr expert status "Azure Architect"
deepr expert memory-status "Azure Architect" --json
deepr expert profile "Azure Architect" --preview --json
deepr expert portrait "Azure Architect" --preview --json
deepr fleet campaign-status --manifest campaign.json
```

For a bounded [Nemalo import](SUPPORTED_SURFACE.md#nemalo-retention),
use `deepr expert retain-nemalo "Azure Architect" --from-json evidence.json --json`.
This writes a captured excerpt without rechecking the source bytes.
`deepr expert scholarly-lookup --doi DOI --json` sends the supplied public
DOI to Europe PMC for metadata only. Use `--pmid` for a PubMed ID.

Follow the [milestone and portrait checks](#qualifying-a-self-portrait-for-the-expert-hub)
before requesting a local reflection or image. For a single local consultation,
add `--cite-sentences --check-citations` to request an advisory citation check.

### Monitor (read-only proposal review)
Build a derived `deepr-metacognitive-monitor-v1` artifact from the self-model,
recent loop runs, and sanitized consult trace candidates. It emits
`review_required` proposals for self-model blockers, calibration review, failed
learning loops, capacity blocks, and gap/eval candidates. It does not apply
goal, strategy, prompt, tool, or skill changes.
```bash
deepr expert monitor "Azure Architect"
deepr expert monitor "Azure Architect" --json
```

### Promote Monitor Proposals (reviewed gap/eval promotion)
Preview or apply one selected monitor proposal. Preview is the default and
writes nothing. `--apply` is required to promote a `gap_or_eval_candidate` into
the metacognition gap backlog, a local eval-case artifact under
`data/benchmarks`, or both. Other proposal types stay review-only until their
own verifier-gated commands exist.
```bash
deepr expert promote-monitor "Azure Architect" meta_abc123 --target gap
deepr expert promote-monitor "Azure Architect" meta_abc123 --target gap --apply
deepr expert promote-monitor "Azure Architect" meta_abc123 --target eval --apply --json
deepr expert promote-monitor "Azure Architect" meta_abc123 --target both --apply
```

### Review Consult Quality (scored review artifact)
Score one sanitized consult quality case from a trace candidate. The command
costs `$0` and makes no model call. A human or calibrated-model judge supplies
the semantic scores; Deepr validates only schema, score ranges, known failure
labels, reviewer presence, and the acceptance policy. Preview is the default.
`--apply` writes a `deepr-consult-quality-review-v1` artifact, and accepted
reviews can promote a gap, an eval case, or both. This path never commits
beliefs.
```bash
deepr expert consult-traces --json
deepr expert review-consult-quality "Azure Architect" consult_abc123 \
  --score uses_expert_state=5 \
  --score surfaces_uncertainty=5 \
  --score preserves_dissent=5 \
  --score actionability=5 \
  --score grounded_when_factual=5 \
  --score original_thought=5 \
  --reviewer operator \
  --decision accept \
  --target both
deepr expert review-consult-quality "Azure Architect" consult_abc123 \
  --score uses_expert_state=5 \
  --score surfaces_uncertainty=5 \
  --score preserves_dissent=5 \
  --score actionability=5 \
  --score grounded_when_factual=5 \
  --score original_thought=5 \
  --reviewer operator \
  --decision accept \
  --target both \
  --apply
```

`deepr expert judge-consult-quality` runs the same review path with an explicit
calibrated-model judge. Only `--local-judge-model MODEL` is executable, through
local Ollama at `$0`. Plan-quota CLI, arbitrary CLI, and `--api-provider` judge
requests fail before process or provider construction because Deepr cannot
independently prove their billing source, overage posture, or total cost. Deepr
stores only validated review fields and calibrated judge metadata, not the raw
judge response or raw trace answer.

The legacy `--plan` and `--plan-model` judge options remain parseable for
compatibility but do not run provider metadata probes or start a model process.
Generic Claude plan capacity elsewhere in Deepr does not grant judge authority.

### Propose Self-Model Updates (review record)
Preview or write a verifier-gated self-model update review record for a
self-model-related monitor proposal. The command costs `$0`, never calls a
model, and never mutates the derived self-model. `--apply` writes an append-only
`deepr-expert-self-model-update-v1` artifact only after deterministic gates pass
for proposal type, target path, evidence refs, human review, zero cost, no
authority expansion, and no derived self-model mutation.
```bash
deepr expert propose-self-model "Azure Architect" meta_def456
deepr expert propose-self-model "Azure Architect" meta_def456 --apply --json
```

### Accept Self-Model Updates (outcome evidence gate)
Preview or write a separate acceptance artifact for a recorded self-model
update. Acceptance requires explicit outcome evidence refs such as
`loop_run:...`, `eval:...`, `source_pack:...`, or `human_review:...`, plus a
reviewer. `--apply` writes `deepr-expert-self-model-update-acceptance-v1`;
accepted records are later attached to sync loop-run context as read-only
guidance. They do not grant new authority or mutate the derived self-model.
```bash
deepr expert accept-self-model "Azure Architect" data/self_model_updates/azure-architect/self_model_update_meta_def456_20260626_120000000000.json --outcome-evidence loop_run:loop_123 --reviewer operator
deepr expert accept-self-model "Azure Architect" data/self_model_updates/azure-architect/self_model_update_meta_def456_20260626_120000000000.json --outcome-evidence loop_run:loop_123 --outcome-evidence human_review:review_1 --reviewer operator --apply --json
```

### Digest (browsable derived view)
Compile the belief store into a browsable Markdown digest: beliefs by domain
sorted by confidence, recorded contradiction candidates with both sides and
verification assurance, graph stats. $0, no
LLM call, byte-stable for an unchanged store. The digest is a derived view -
the belief store stays canonical, and the CLI refuses to overwrite a digest
that lost its derived-view marker (a hand-edited artifact must never silently
become canonical knowledge).
```bash
deepr expert digest "Azure Architect"            # writes <knowledge dir>/digest.md
deepr expert digest "Azure Architect" --print
```

## Sharing Experts as Skills

Package an expert as an installable agentskills.io SKILL.md for any compatible
host (Claude Code, Codex CLI, Gemini CLI, VS Code Copilot, Cursor, OpenClaw).
The skill triggers on the expert's domain and consults it through Deepr's MCP
tools - so the host needs a running Deepr MCP server with this expert present.
```bash
deepr expert export-skill "Azure Architect"                 # -> ./skills/deepr-expert-azure-architect/SKILL.md
deepr expert export-skill "Azure Architect" -o ~/.claude/skills/azure
deepr expert export-skill "Azure Architect" --print         # preview to stdout
```

## Export/Import

### Export for Sharing
```bash
deepr expert export "Azure Architect" --output ./exports/
```

Creates a portable package:
- Documents
- Worldview/beliefs
- Metadata
- README

### Import Expert
```bash
deepr expert import "New Expert" --corpus ./exports/azure_architect/
```

## Expert Skills

Skills are domain-specific capability packages that describe tools and reasoning
methods for specialists. For example, `financial-data` defines ratio
calculations and `code-analysis` defines dependency and complexity tools.
Listing, inspection, scaffolding, and installed skill metadata are available;
Python/MCP `run-skill` execution remains quarantined and these definitions do not
establish that a running expert can execute them. Reviewed, non-executable
methods and playbooks are a separate learning capability. A future tool-runtime
activation requires its own qualification, authority, and regression gates.

### Managing Skills

```bash
# List all available skills
deepr skill list

# List skills on a specific expert
deepr skill list "Financial Analyst"

# Install a skill
deepr skill install "Financial Analyst" financial-data

# Remove a skill
deepr skill remove "Financial Analyst" financial-data

# Show skill details
deepr skill info code-analysis

# Validate a legacy skill invocation. This exits blocked before tool loading.
deepr expert run-skill "Dev Lead" code-analysis complexity_report --args '{"code": "def foo(): pass"}'
```

### Creating Custom Skills

```bash
# Scaffold a new skill in ~/.deepr/skills/
deepr skill create my-custom-skill
```

This creates:
- `skill.yaml` - metadata, triggers, tool definitions
- `prompt.md` - domain-specific reasoning instructions
- `tools/` - Python tool implementations

Before writing one, read [docs/design/skill-authoring.md](design/skill-authoring.md) -
how to make a skill measurably good: narrow scope, trigger-style descriptions,
deterministic `tools/` (never a meaning-verdict), a verification-first design, and
a `## Gotchas` section seeded from real failures.

### Built-in Skills

| Skill | Tools | Purpose |
|-------|-------|---------|
| `web-search-enhanced` | `structured_extract` | Extract tables/facts from research text |
| `code-analysis` | `analyze_dependencies`, `complexity_report` | Dependency audit + cyclomatic complexity |
| `financial-data` | `calculate_ratios` | P/E, P/B, debt-to-equity, ROE, margins |
| `data-visualization` | `markdown_table`, `ascii_chart` | Format data as tables and charts |
| `distillr` | `find_insights`, `read_insight`, `research_gaps`, `discover`, `papers`, `learn_topic`, `site_batch`, `catch_up` | Source library search and digest inspection via `distill-mcp` (execution gated) |
| `primr` | `estimate_run`, `research_company`, `generate_strategy`, `estimate_strategy`, `check_jobs` | Approval-gated company intelligence via `primr-mcp` |
| `recon` | `lookup_tenant`, `analyze_posture`, `assess_exposure` | Passive domain intelligence via `recon` (`recon-tool`) |

### How Skills Work

- **Inventory disclosure**: Skill summaries, metadata, triggers, and tool names can
  be inspected without executing tool code.
- **Execution quarantine**: Python and MCP skill tools are blocked before module
  import, process creation, or network dispatch. The legacy `run-skill` command
  validates its request and exits nonzero with `SKILL_TOOL_EXECUTION_DISABLED`.
- **Three-tier storage**: Built-in skills ship with Deepr, user skills live in
  `~/.deepr/skills/`, and expert-local skills live in
  `data/experts/{name}/skills/`. Later tiers override earlier ones for inventory
  and authoring. They do not grant execution authority.

### Skill Definition Format

```yaml
name: my-skill
version: "1.0.0"
description: "What this skill does"
domains: ["finance", "analysis"]
triggers:
  keywords: ["earnings", "P/E ratio"]
  patterns: ["compare .+ stocks"]
prompt_file: "prompt.md"
tools:
  - name: my_tool
    type: python          # or "mcp" for external servers
    module: tools.my_tool
    function: run
    description: "What this tool does"
    cost_tier: free       # free/low/medium/high
budget:
  max_per_call: 0.50
  default_budget: 2.00
```

## Architecture

### Components

```
src/deepr/core/
├── contracts.py    # Canonical types: Claim, Gap, DecisionRecord, ExpertManifest, Source

src/deepr/experts/
├── profile.py      # Expert metadata, usage tracking, get_manifest()
├── curriculum.py   # Learning plan generation
├── learner.py      # Autonomous learning execution
├── chat.py         # Interactive Q&A with streaming, modes, compaction
├── commands.py     # Command registry, ChatMode, MODE_CONFIGS
├── command_handlers.py # 27 slash command handler functions
├── approval.py     # ApprovalManager with three-tier policies
├── council.py      # Multi-expert consultation and synthesis
├── task_planner.py # Hierarchical task decomposition
├── portraits.py    # Local portrait generation helpers and optional brief adapters
├── portrait_lifecycle.py # Self-described $0 portrait readiness, PNG validation, and receipts
├── constants.py    # Shared model names, tool identifiers, budget fractions
├── router.py       # Model selection
├── beliefs.py      # Belief formation, to_claim() adapter
├── metacognition.py # Gap awareness, to_gap() adapter
├── memory.py       # Conversation memory
├── synthesis.py    # Knowledge synthesis, to_claim()/to_gap() adapters
├── gap_scorer.py   # EV/cost ranking for knowledge gaps
├── thought_stream.py # Decision records, reasoning traces (with callbacks)
├── cost_safety.py  # Budget controls
└── skills/         # Expert skills system
    ├── definition.py  # SkillDefinition, SkillTool, SkillTrigger
    ├── manager.py     # Discovery, indexing, trigger matching
    └── executor.py    # Python + MCP tool execution
```

### Knowledge storage

An expert is the directory. `beliefs/beliefs.json` is the claim ledger beside
that directory's study and current view. Consult reads `hold/current` and
`noticed`, and it reports whether those citations reach a retained passage.

```
<experts-root>/<name>/
├── self.json           # who the expert is
├── corpus/             # retained sources
├── noticed/            # what the study found
├── hold/
│   ├── current.json    # the view a consult reads
│   └── history.jsonl
├── became/
├── attend/
├── met/
└── beliefs/            # claim ledger
```

Reads still accept the older `study.json` and `brief.json` paths. Writes use
the paths above. See [expert layout](design/expert-layout.md).

## Beginner's Mind Philosophy

Experts are prompted with intellectual humility:

1. **Admit gaps**: Say "I don't know" when uncertain
2. **Source transparency**: Distinguish knowledge sources
3. **Research-first**: Research instead of guessing
4. **Question assumptions**: Verify potentially outdated info
5. **Depth over breadth**: Better to research deeply than answer superficially

## Budget Protection

Multiple layers prevent runaway costs:

### Per-Session Limits

The fail-closed gate overrides metered chat session settings. Local
read-only query turns remain available. A future restored session
must reserve its full approved ceiling before every call, mark dispatch
durably, settle every outcome, bound output, charge auxiliaries to the same
parent budget, and serialize turns.

### Binding Limits

The effective per-job, daily, weekly, and monthly ceilings are the minimum of
all trusted operator authorities and fail closed to zero when authority or
accounting state is missing. Active examples in this guide never exceed a `$5`
monthly ceiling. Inspect the actual limits with `deepr costs limits` and
`deepr costs doctor`. A positive ceiling never authorizes the
production-frozen metered path.

### Pause/Resume
When learning hits limits, progress is saved. Direct API resume remains blocked.
See [Resume Paused Learning](#resume-paused-learning).

See [ARCHITECTURE.md](ARCHITECTURE.md#security) for full budget protection details.

## Advanced Features

### Claims and Confidence

Experts track structured **claims** - atomic assertions with confidence scores, source provenance, and contradiction tracking. Claims are canonical types defined in `core/contracts.py`:

- Each claim has a confidence score (0.0-1.0) with time-based decay
- Sources carry a `TrustClass` (primary, secondary, tertiary, self_generated) and content hash
- Claims track contradictions and supersession chains
- View claims via web API: `GET /api/experts/<name>/claims?min_confidence=0.7`

**Source-trust ceilings (deterministic, applied at read time like decay):**
a belief's displayed confidence is capped by its provenance tier, and no model
judgment can lift the cap - only new, better-sourced evidence can.

| Trust tier | Ceiling | Typical sources |
|---|---|---|
| tertiary, one source | 0.60 | web search results, research syntheses (the default) |
| tertiary, 2+ independent sources | 0.80 | the same claim absorbed from different reports |
| secondary / primary | uncapped | official docs, first-party instruments / operator-supplied documents |

Existing historical corpus entries retain their earlier recorded `trust_class`
until separately reviewed and reclassified; Deepr never bulk-migrates or
silently rewrites historical corpora, and refetching identical bytes preserves
the existing entry's tier.

This is also the deterministic backstop against ingestion-time prompt
injection: a single poisoned web result cannot mint a near-certain belief, no
matter how confidently the extraction rates it. Honest framing throughout:
extraction confidence means "how strongly this report supports the claim",
never "how likely the claim is true" - calibration evidence for those numbers
uses tie-invariant Barlow PAVA isotonic calibration (`IsotonicCalibrator`),
proper scoring rules (Brier score, Murphy 1973 reliability/resolution/uncertainty
decomposition, Brier Skill Score, and log-loss), and equal-mass adaptive ECE
over held-out or validated claim-outcome pairs (see
`docs/design/calibration-and-trust.md`). Calibration measurement also computes
finite-sample split-conformal selective abstention thresholds bounded by exact
one-sided Clopper-Pearson intervals (`compute_split_conformal_abstention`,
`clopper_pearson_upper`, gated at `n >= 30` observations) and Murphy regime
classification (`classify_murphy_regime`), routing calibration vs source
acquisition actions into `deepr expert next`.

Untrusted source and tool text is also bounded before it reaches model prompts:
fresh retrieval snippets, report text passed into absorption, first-party tool
findings, local document previews, prior campaign reports, completed research
summaries, company-intelligence snippets, and team findings are sanitized and
delimited as source data, not instructions. That boundary does not decide truth.
It only prevents embedded directives from blending into the instruction
hierarchy while the existing extraction, contradiction, dedup, and trust-floor
gates decide what becomes a belief (grounding checks are advisory and never
block a write).

Run `deepr eval red-team` to exercise the current local `$0` adversarial
canaries for those boundaries. The suite reports attack-success-rate for
prompt-boundary, MCP handoff and loop-status read-path, tool-spoofing, and
trust-floor probes, fails if a built-in attack succeeds, and can save a local
trend artifact with `--save`.

**Storage (the temporal knowledge graph):** the belief store is canonical -
`beliefs.json` (claims + typed edges: supports / contradicts / enables /
derived_from, with optional temporal contexts on edges) plus an append-only
`events.jsonl` recording every change.
Everything else (digest, SKILL.md export, reports) is a derived, regenerable
view.

### Knowledge Gap Scoring

Gaps are prioritized by **EV/cost ratio** - expected value relative to the estimated cost to fill:

```
ev_cost_ratio = expected_value / estimated_cost
expected_value = (priority / 5.0) + frequency_boost
estimated_cost = domain velocity lookup (fast=$0.25, medium=$1.00, slow=$2.00)
```

Higher-ratio gaps are filled first, making `expert route-gaps --execute --top N`
a rational allocation rather than arbitrary ordering. The legacy metered API
`expert fill-gaps` command fails closed. The local route remains available.

### Decision Records

Every executed workflow action, including routing decisions, source-trust
metadata, stop conditions, and gap-fill outcomes, can be captured as a
structured **decision record**:

- Type: routing, stop, pivot, budget, belief_revision, gap_fill, conflict_resolution, source_selection
- Includes: title, rationale, confidence, alternatives considered, evidence refs, cost impact
- Viewable via `--explain` flag in CLI (Rich table) and decision sidebar in Trace Explorer
- Queryable via web API: `GET /api/experts/<name>/decisions`
- Stored as `decisions.json` alongside `decisions.md` in expert logs

### Expert Manifests

An expert's full state is available as a typed **manifest** - a snapshot composing claims, scored gaps, decision records, and policies:

```bash
# Via MCP (for AI agents)
deepr_expert_manifest(expert_name="AI Policy Expert")
deepr_rank_gaps(expert_name="AI Policy Expert", top_n=5)
```

```bash
# Via web API
GET /api/experts/AI%20Policy%20Expert/manifest
```

The manifest includes computed properties: `claim_count`, `open_gap_count`, `avg_confidence`, and `top_gaps(n)`.

### Continuous Learning

Local maintenance can re-synthesize new knowledge.
Provider-backed `expert refresh` and `--synthesize` are gated pending
the shared durable parent-run budget transaction.

### Expert Council

Consult multiple experts on cross-domain questions. The system selects relevant
experts, or uses the explicit roster, independently selects a bounded packet of
stored state from each, and runs one synthesis over those packets. The result
contains agreements, disagreements, assumptions, risks, and a unified proposal.
Council members do not run model-generated turns and do not see one another's
output.

```bash
# Local bounded consult with an explicit saved artifact
deepr expert consult "Build vs buy?" --expert "Tech Architect" --expert "Business Strategist" --local --budget 0 --output ./build-vs-buy.json -y

# Ask where a second opinion matters.
deepr expert consult "Which assumption is weakest?" --expert "Tech Architect" --expert "Business Strategist" --local
```

Current expert perspectives are stored-state reads and make zero model calls.
Local synthesis records `$0` in Deepr. API mode keeps
bounded provider, model, consent, and budget inputs for compatibility, but
production metered synthesis is blocked before provider construction.
A positive budget cannot override that quarantine. Production plan adapters
are blocked even when quota is visible.

Auto-selection includes up to 10 experts, default 3, with a relevance floor;
explicit rosters use the same cap. Exact, case, and slug aliases for one
canonical expert are rejected before work starts. The returned contract states
`expert_generation_calls: 0`, `experts_exchange_turns: false`, and no belief or
graph write authority.

#### Consulting on owned local capacity ($0)

`deepr expert consult` and the `deepr_consult_experts` MCP tool share one core, so
an external agent gets the same versioned `deepr-consult-v1` artifact
(answer, each expert's perspective with confidence, agreements, dissent, cost).
Run the synthesis without touching a metered API key:

```bash
deepr expert consult "How do we keep expert knowledge current and cheap?" --local
deepr expert consult "Cost vs quality tradeoff?" --local --max-experts 8 --max-elapsed-seconds 600
```

`--local` runs synthesis on owned local capacity and disables live metered
fallback. `--plan claude` is currently blocked because managed-policy hooks
remain unconfined; all other production plan adapters are also blocked.
The preserved MCP selector is
`synthesis_backend: "plan" | "local"`. When Deepr asks its own experts, this is
a one-shot self-consult, not a recursive loop.

Long interactive `expert consult`, `expert absorb` and `expert sync` runs write
a line to stderr every 30 seconds with the current command-level phase,
elapsed time, the consult trace or sync loop-run id, and a Ctrl+C reminder.
Interrupting prints how long the run took before it was cancelled. Runs shorter
than 30 seconds print nothing extra, and stdout and `--json` output are
unchanged. The heartbeat only observes: it never shortens the local timeout.

#### Eval-only structured local consultation

To test question-specific independent expert positions before one synthesis,
use the opt-in evaluation graph:

```bash
deepr eval consult --structured-local "Which control should we test first?" \
  --expert "Reliability Expert" \
  --expert "Security Expert" \
  --model qwen2.5:14b \
  --concurrency 1 \
  --save
```

Start the Ollama server with cloud disabled, for example by setting
`OLLAMA_NO_CLOUD=1` in the server process environment and restarting it. This
command then requires `/api/status` to report `cloud.disabled=true` from stable
`config`, and binds the exact selected model to a materialized local GGUF entry
with a positive byte size and SHA-256 digest. Cloud, unknown, remote-tagged,
digestless, and zero-size entries fail before generation.

The command uses a credential-free native Ollama transport on a validated
literal-loopback endpoint. It ignores OpenAI credentials and environment
proxies, follows no redirects, retries no request, fixes metered cost at `$0`,
disables plan and API fallback, and allows no tools or remote retrieval. It
writes no expert state. Each execution receives a unique run ID. Before each
model attempt it must append a content-free, fsynced `$0` cost-ledger marker
bound to that run; repeating the same question therefore creates distinct
accounting evidence. A content-free terminal marker reconciles node and
transport-attempt counts through failure, timeout, and cancellation. A ledger
failure blocks inference or terminal completion. Model
residency is fixed at five minutes. Synthesis runs only when every position
completes with a valid artifact. The saved
`deepr-structured-consult-run-v1` record reconciles every expected node and
reports reserved tokens, context bytes, artifact bytes, model provenance,
transport attempts, ambiguous usage, whole-run elapsed time, and peak local
concurrency. Local electricity, heat, VRAM, and wall time remain real resources
even though provider-invoice cost is zero.

This is not yet an MCP tool or a replacement for `deepr expert consult`. A
remote MCP caller can use the existing local one-shot or durable conversation
tools only when the Deepr server itself can reach its owned loopback Ollama
process. A cloud container without that process is not local capacity. See
[Local Structured Consult Graph](design/local-structured-consult-graph.md) for
the promotion gates.

Every CLI and MCP consult writes a local `deepr-consult-trace-v1` record for the
improvement loop: question, requested experts, selected context metadata, capacity
posture, checks run, output artifact, and first-class synthesis failure events.
It also opens `deepr-consult-lifecycle-event-v1` before cancellable local model
discovery or backend dispatch. The append-only journal uses the same trace id and
records phase heartbeats, process ownership, finite logical-work, time, and spend
ceilings, observed and remaining spend, one-way capacity resolution, and typed
cancellation or failure. The current one-shot wrapper does not measure aggregate
provider token or context totals, so it omits those optional lifecycle fields.
It stores no answer or private reasoning. CLI and MCP default the cumulative
elapsed ceiling to 600 seconds and allow up to 21,600 seconds. It bounds
cancellable setup and generation and is checked at lifecycle boundaries. CLI
and MCP durable operations run off the
event loop but are still awaited through cancellation, so no timed-out writer
continues invisibly. Cancellation never falls through to another backend.
Every local and cross-process trace lock wait is capped at five seconds. Active
lifecycle and final-trace writes also use the smaller remaining allowance.
Pre-dispatch contention is retryable; contention after provider work may have
run is non-retryable and path-safe until finalization-only resume exists. The
same rule applies to elapsed stops: only a stop before provider work is
retryable. Typed storage I/O failures distinguish an unambiguous pre-write
failure from a possibly partial append. A settled metered cancellation estimate
is copied into lifecycle spend evidence only after canonical settlement.
MCP consult results also return `structuredContent` for clients that support the
current MCP structured-result contract, while preserving text JSON for older
hosts.
When the consulted expert profile exists, the perspective context also includes a
bounded read-only `self_model` block with current goals, calibration, blockers,
risks, and the current-focus packet. This is trace and handoff metadata, not an
automatic goal update.
If the expert has active original ideas, consult context also includes
`deepr-expert-perspective-state-v1` and the council response labels those ideas
as planning inputs, not verified external facts. This lets a host agent ask for
creative expert synthesis while preserving the fact vs perspective boundary.
Validate the consult contract without remote dispatch:

```bash
deepr mcp validate-consult --json
deepr mcp validate-consult --live --synthesis-backend local --expert "AI Strategy Expert" --json
```

The validation report is `deepr-mcp-consult-validation-v1`. It checks schemas,
trace linkage, no-metered capacity posture, cost fields, dissent handling, host
action boundaries, and secret redaction. It does not score answer meaning.
URL-based validation returns `MCP_HTTP_CONSULT_VALIDATION_BLOCKED` before
opening a connection. Both managed-loopback and URL-based
`validate-conversation` also fail before network, server, socket, or model
executor construction. These outbound validators cannot treat an endpoint's
own cost metadata or a loopback address as independent proof. The inbound local
HTTP server and loopback container remain available to authenticated MCP clients
under scoped-key, budget, and tool gates.
Review those traces with:

```bash
deepr expert consult-traces --json
deepr expert self-model "AI Strategy Expert" --json
```

The review output is `deepr-consult-trace-candidates-v1`: sanitized gap and eval
candidates for failed or low-context consults. It does not expose the local trace
file path or dump raw trace payloads into the host artifact.

A successful consult does not automatically become a gap, subscription, claim,
or graph edge. Save the full artifact with `--output`, review its unknowns, and
add source-seeking subscriptions explicitly. Never absorb council prose as
factual evidence. See
[Three Expert Council And Learning Workflow](THREE_EXPERT_COUNCIL.md) for a
copyable Temporal Knowledge Graphs, Digital Consciousness, and Model Context
Protocol setup with a strict `$5` monthly cap.

Before adding live expert-to-expert rounds, run:

```bash
deepr eval deliberation --json
```

This emits `deepr-deliberation-eval-v1` from eleven frozen-fixture structural
checks at `$0`. The report validates bounds, lineage, independent first
positions, targeted challenges, the default evidence-seeking skeptic, dissent
preservation, typed stops, inert untrusted text, and proposal-only authority.
The report marks semantic quality `unreviewed` and does not enable the generic
deliberation design. The separate experimental investigation runtime below has
its own exact provider-call, token, context, and lifecycle contract.

### Experimental Evidence-First Investigations

Use the investigation command for separate positions, a blinded challenge
and a checked synthesis. By default, specialists work from supplied local
inputs and frozen expert snapshots. The local model still needs independent
admission. This example keeps public retrieval and learning off.

```powershell
deepr expert investigate plan "What should Deepr improve next?" `
  --expert "Temporal Knowledge Graphs" `
  --expert "Digital Consciousness" `
  --expert "Model Context Protocol" `
  --local-model "qwen2.5:14b" `
  --review-model "qwen3-coder:30b" `
  --protocol discuss `
  --learning off `
  --budget-usd 0 `
  --out .\investigation-plan.json
deepr expert investigate run .\investigation-plan.json
deepr expert investigate status <run-id>
deepr expert investigate inspect <run-id>
```

The plan preview makes zero model calls and zero network requests. The first
runtime supports native Ollama only, exact `$0` provider cost, and no fallback.
It owns one aggregate call, search, page, token, context, elapsed, disk, and
cost envelope across the entire roster. Pause, resume, and cancel operate on
durable phase artifacts.

Staged learning requires an online plan. Use `--allow-web-retrieval`
on plan, run and resume only for a question, expert domains and URLs
approved for public retrieval. Add `--learning stage` when planning. Each expert
gets a separate compiler and verifier attempt over retrieved source evidence;
the result may be ready, blocked, or a no-op. Conversation, agreement, checker
prose, and synthesis are never evidence. No expert state is written until a
positive graph commit envelope is separately previewed and explicitly applied.
Extraction receives the target expert domain, and a separate verifier model
must judge a candidate materially relevant before deterministic code can admit
it. Word overlap never decides relevance.
The model orders candidates by usefulness. Deterministic form enforcement then
retains at most the first five per expert and records raw and dropped counts
before the separate verifier runs.

Both the answer and local model check remain semantically `unreviewed`. Do not
describe either as human-reviewed. Run `deepr eval investigation --json` for
the `$0` structural gate, then use held-out semantic comparison before making a
quality claim. See
[Three Expert Council And Learning Workflow](THREE_EXPERT_COUNCIL.md) for the
complete input, context, control, and staged-apply workflow.

## Limitations

- Early-stage software - more testing needed
- Vector search quality depends on document quality
- Standalone metered agentic chat is gated. Local read-only
  turns cannot launch research.
- Deliberation and consult traces are derived proposal artifacts, not authority
  to spend, call tools, or write beliefs.
- Experimental investigation artifacts have the same proposal-only boundary.
  Local completion and automatic verification do not establish answer quality
  or human review.

## See Also

- [FEATURES.md](FEATURES.md) - Full command reference
- [MODELS.md](MODELS.md) - Model selection guide
- [../ROADMAP.md](../ROADMAP.md) - Development priorities

## Machine-readable inspection

`deepr expert list --json` emits the same stored inventory as the human view:
claim and document counts, conversation and research totals, dates and the
recorded knowledge status. Claim confidence estimates are not expertise grades.
The [inventory schema](schemas/expert-inventory-v1.json) describes this view.

Before a versioned consultation result exists, `expert consult --json`
refusals include `status: error` and an `error` object with `code`, `message`,
`category`, `retryable` and `hint`. Missing local capacity keeps exit code 2
and points to `deepr capacity --probe`. Completed or incomplete consultation
artifacts retain their existing `deepr-consult-v1` contract and exit codes.
No inspection command grants research, spend or learning authority.

Additional `$0` read-only inspection and bounded local lookup commands:

- `deepr expert export-positions NAME` (and MCP `deepr_export_expert_positions`)
  exports a capped positions view with retained source hashes and replacement
  warnings without mutating canonical beliefs.
- `deepr expert independence-check [NAMES...] [--json]` (and MCP
  `deepr_check_expert_independence`) audits canonical URL origin
  deduplication, replacement-chain resolution, echo corroboration across
  experts, pairwise Jaccard source overlap, and source version skew (`$0`,
  `writes_canonical_state: false`, `semantic_verdict: false`).
- `deepr expert consult ... --local --allow-corpus-tools` runs an opt-in
  single-expert local consultation loop with Okapi BM25 (`k1=1.5`, `b=0.75`)
  passage search, SHA-256 verified corpus reads, and a duplicate-tool-call
  guard. The `corpus_tools` receipt separates retrieved candidates, snippets
  or passages delivered to the helper, and hashes explicitly chosen in its
  final answer. Missing or invalid selections yield no citations. Snippets
  are for discovery. Only nonempty opened text included in a bounded
  observation goes into the supplement alongside a separately labeled
  unverified summary. `in_supplement` reports assembly. Check the consultation
  outcome for synthesis dispatch. A hash verifies bytes at lookup time,
  without establishing currentness at final answer time or claim support.
- `deepr expert retraction-impact NAME --source ... [--json]` (and MCP
  `deepr_check_retraction_impact`) traces deterministic ATMS-style
  source-retraction blast radii across `supports`, `enables`, and
  `derived_from` belief graphs, cycles, trust-ceiling drops, affected
  `contradicts` edges, and brief positions (`$0`, read-only,
  `writes_canonical_state: false`, `semantic_verdict: false`).
- `deepr.experts.bitemporal_retrieval` (`retrieve_bitemporal_spans` /
  `hybrid_rank_bitemporal_spans`) performs `$0` read-only Reciprocal Rank
  Fusion over Okapi BM25 and optional dense embeddings across verified raw
  corpus chunks while failing closed on `observed_at <= as_of` and
  `[valid_from, valid_until)` before ranking. With `as_of`, attached belief
  IDs come from open revision events at that observation cutoff. Without it,
  they use current support. A digest links only its cited edition. A literal
  location must resolve to one retained edition. Shared hosts and ambiguous
  locations supply no link. A later recorded supersession date is withheld
  until its observation cutoff. Links alone do not verify a claim.
- `deepr eval counterfactual-replay [--json] [--output PATH]` runs four
  offline `$0` synthetic probes (cutoff isolation, defeater retraction cascade,
  echo vs independent origin invariance, irrelevant memo stability) in
  isolated temp storage without touching production expert stores.
- `deepr expert crux-audit NAME --from-file SPEC.json [--json]` evaluates
  per-assumption EVPI (`deepr-crux-table-v1`) and routes high-stakes or
  decision-flipping uncertainty toward `$0` `--local --allow-corpus-tools`
  lookup rather than unbudgeted spend or silent guessing.


### Explicit local embedding profiles

Raw embedding inputs remain the default. To use model-specific query/document
prefixes, refresh and query with the same profile and dimensions:

```bash
deepr expert refresh-semantic-recall "Expert Name" --local-embedding-model nomic-embed-text:v1.5 --embedding-profile auto --json
deepr expert semantic-recall "Expert Name" "Question" --local-embedding-model nomic-embed-text:v1.5 --embedding-profile auto --json
deepr eval recall "Expert Name" --cases cases.json --local-embedding-model nomic-embed-text:v1.5 --embedding-profile auto --json --save
```

`auto` selects `nomic-v1` for Nomic and `embeddinggemma-fact-checking-v1` for
EmbeddingGemma 2; unknown models stay raw. Gemma supports an explicit
`--embedding-dimensions 256` (also 128, 512 and native 768). Truncated Gemma
vectors are normalized. Indexing and queries must use the same model, profile
and dimension contract. A change makes old vectors stale and requires explicit
refresh; canonical beliefs stay unchanged. Earlier records without a profile
mean `none`. Existing route-preference reports must be reevaluated after index
identity changes. Raw maintenance/MCP readers cannot reuse a profiled index.

Calls remain owned-local, cloud-disabled and recorded at `$0`, including failures.
No model is pulled automatically. See the [measured subset comparison](validation/local-embedding-profiles-2026-10-18.md)
for actual results and limits; profile support does not establish expert quality.
