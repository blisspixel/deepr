# Deepr approach contract

Status: normative approach document for the open-source tool, updated 2026-10-29.

| Question | Document |
| --- | --- |
| What is the method? | **This file** |
| What currently runs? | [SUPPORTED_SURFACE.md](SUPPORTED_SURFACE.md) |
| What capacity classes exist? | [CAPACITY.md](CAPACITY.md) (no-surprise-bills) |
| What is active engineering work? | [ROADMAP.md](../ROADMAP.md) |
| What is aspirational only? | [VISION.md](VISION.md) |
| What changed in a release? | [CHANGELOG.md](CHANGELOG.md) |

This document freezes **what Deepr is as a method**: an open-source tool and
approach, not a shipping checklist and not a commercial product plan. If prose
elsewhere conflicts with this contract on claims or refusals, treat this file
as the approach-level source of truth until both are reconciled. If this
contract conflicts with [SUPPORTED_SURFACE.md](SUPPORTED_SURFACE.md) on *what
currently runs*, the supported surface wins for operators and host agents.

---

## 1. What this is

Deepr is an **open-source native harness for persistent domain expert agents**
with integrated research tools and durable, inspectable memory under explicit
capacity bounds. The product goal is a continuing specialist that develops
understanding, identity, questions, judgment, working perspectives and methods,
contributes to real work, and learns from outcomes under review.

Research tooling preserves what was observed, where it came from and when;
that is an enabling capability, not the definition of the agent. The harness
connects temporal knowledge, experience, conversation and bounded episodes.
A specialist can propose its own next question, articulate a position and
retain a reviewed method with explicit limits. A bounded run has a stopping
condition and a spending ceiling. A collaborator may decline or disagree.
This describes a continuing-agent direction, not established subjective
experience or personhood.

Assess these capabilities separately. Compare an initial decision with a
later, blinded case after correction and restart. Check which evidence changed
the decision, whether the method transferred and when the specialist should
have abstained. A name, a prompt, a list of facts, the number of turns or a
unanimous vote cannot establish expertise. See the
[living expertise criteria](plans/living-expertise.md) and the
[persistent agent design](design/persistent-expert-agent.md) for the
experiments behind [bounded learning and team improvement](design/level-5-6-expert-maturity.md#deepr-definitions).

A standard consultation combines saved perspectives. The
[experimental investigation](EXPERTS.md#experimental-evidence-first-investigations)
adds bounded peer challenge. Whether the team can choose when to involve a
peer and improve a later decision remains an open question.

It is:

- a native bounded harness for continuing domain specialists: identity and
  perspective, inquiry, conversations and investigations, experience, proposed
  learning, reusable methods, and voluntary collaboration, with current
  implementation boundaries defined by the supported surface;
- a research and evidence toolkit that can also be used independently, and
  structured expert state (beliefs, gaps, contradictions, confidence, citations,
  provenance, temporal edges, stance, and related records);
- a capacity model that prefers owned local inference, then proven
  non-metered plan quota, and treats metered APIs as premium, fail-closed
  paths;
- a **role** for larger agent systems: produce handoff-ready artifacts under
  budget and authority contracts, usually via MCP, without claiming to be the
  host orchestrator.

It is not:

- a commercial product strategy, growth funnel, or market positioning deck;
- a guarantee of frontier one-shot answer quality against vendor deep-research
  products;
- a claim of general agent autonomy or consciousness;
- permission to run every command that appears in historical docs or design
  notes.

---

## 2. Core thesis

1. **Research is input; revisable expert state is the asset.** A report or chat
   transcript is evidence or a derived view, not the whole mind of the system.
2. **Cumulative understanding may improve recurring decisions.** This is the
   product hypothesis, not an established result. The v2.51 evaluation tests
   whether maintained state helps relative to fresh and simpler context.
3. **Capacity is a proof problem**, not a configuration preference. Presence of
   a CLI, API key, or positive budget is never spend authority.
4. **Determinism guards form and side-effects; model judgment owns meaning.**
   See [plans/AGENTIC_BALANCE.md](plans/AGENTIC_BALANCE.md).
5. **Unknown-wrongness is the hard problem.** Stale state is a prior to
   re-check, not an authority. Freshness, contradiction, and willingness to
   revise are part of the approach, not optional polish.
6. **Context is engineered.** Compact task context is assembled from
   canonical expert state. Raw corpus chunks are evidence inputs, not the
   expert itself.
7. **Consultation is an evidence workflow.** Independent positions, explicit
   uncertainty, and host-owned decisions beat forced consensus and agent-count
   theater.
8. **Derived views are regenerable.** Digests, wikis, and `EXPERT.md` cards
   are not canonical memory.
9. **Readiness is specific to the question.** The product target is preparation
   before advice: check relevant current developments and the caller's setting,
   reconsider the stored perspective, and expose what remains unchecked.
   Preparation and lasting learning have separate write boundaries. This is
   planned consultation behavior; the supported surface remains authoritative.

---

## 3. What the approach claims

When the corresponding surface is **stable** or **experimental but usable**
per [SUPPORTED_SURFACE.md](SUPPORTED_SURFACE.md), the approach claims:

| Claim | Meaning |
| --- | --- |
| Durable expert state | Domain experts can persist structured knowledge with provenance and revision-friendly records. |
| Local-first work | Expert setup, maintenance, evaluation, and consult paths can run on owned local models after endpoint ownership is proven. |
| Plan-quota honesty | Subscription/plan adapters execute only when auth, confinement, remaining quota, and paid-overage posture can be proven. Today only safety-eligible adapters run; others may be visible and blocked. |
| Fail-closed paid paths | Any metered dispatch requires verified provider prepaid-no-overage or a hard provider ceiling. The attended path additionally requires explicit cumulative wallet credits, a separate finite job ceiling, complete pricing, reservation, exact client, credential, endpoint, model, and transport binding. The wallet has no overdraft or automatic refill and is local authority, not provider credit. |
| Append-only spend memory | Settled cost events are not silently rewritten; reconciliation uses dispositions and offline billing evidence without inventing authority. |
| Handoff-ready outputs | Experts can emit structured artifacts (reports, beliefs, gaps, consult packets, loop status) suitable for hosts and other tools. |
| MCP as composition | Deepr can act as a tool/server role under MCP, including dual-era protocol support as documented for the release. |
| Separation of concerns | Kernel (execution, budget, routing), primitives (experts, tools, storage), and interfaces (CLI, web, MCP) stay layered so the method can be reused or forked. |

These claims are **method claims**. They do not assert that every listed
design note is implemented, or that every experimental surface is stable.

---

## 4. What the approach refuses

The approach deliberately refuses the following, even when convenient:

| Refusal | Why |
| --- | --- |
| Silent paid fallback | Automatic metered fallback hides capacity class and spend. |
| Budget as permission | A ceiling is a maximum, not authorization to dispatch. |
| Environment flags as spend authority | `DEEPR_*` allow flags do not replace hard cost proofs. |
| Lexical verdicts on meaning | Word-overlap, keyword, or regex checks may route; they must not conclude contradiction, grounding, quality, or similarity as truth. |
| Wiki or digest as canon | Generated prose is a view; writes go through verified absorb. |
| Graph size as quality | Count of nodes, reports, or self-confidence is not held-out proof. |
| Orchestrator monopoly | Deepr does not need to own the full agent workflow. |
| Phenomenal consciousness claims | Functional continuity and inspectable self-models only. |
| Unproven plan CLIs as plan capacity | Visibility is not executability. |
| Network side-effects when marginal cost is unknown | SearXNG, off-box heartbeats, and similar remain blocked until cost can be proven. |
| Impersonation or invented memory for historical lenses | Sourced method lenses only; no fake lived memory. |

If a future change violates a refusal, it must update this contract in the
same change and state what was traded away.

---

## 5. Capacity classes (approach-level)

Three classes. Execution always requires class-specific proof.

1. **Owned local** - preferred for expert lifecycle when the endpoint is owned
   and zero-dollar at the model-provider margin can be established.
2. **Prepaid plan quota** - allowed only with stored auth class, tool
   confinement, remaining-quota evidence where required, and live proof that
   paid extra usage is off for that dispatch.
3. **Metered API** - preview, accounting, and offline reconciliation are
   available. A narrow attended CLI surface may dispatch only under an
   authenticated provider prepaid-no-overage or hard-stop proof, an explicitly
   funded cumulative local wallet, a separately confirmed finite job ceiling,
   complete durable reservation, explicit per-call consent, and an exact
   Deepr-owned client binding. MCP, schedules, loops, automatic fallback, and
   other unattended work stay blocked until their additional execution
   envelope binds to the exact request.

Unknown, partial, or conflicting evidence **blocks**. Clean billing
reconciliation does not, by itself, unfreeze paid capacity.

---

## 6. Epistemic state (what "expert" means here)

A Deepr expert is a **persistent domain-specialized agent** with retained
knowledge, experience, reviewed methods, and a revisable perspective, acting
through bounded capabilities. Identity and communication style provide
continuity; they do not establish expertise. The target includes explanation,
investigation, useful work, and learning across sessions. Current runtime
support remains governed by Supported Surface.

Its expertise includes accumulated research, conceptual understanding,
reasoning, investigations, experience, and an evolving perspective. It should
orient a newcomer, explain connections and tradeoffs, offer grounded insights,
and choose useful further inquiry. Currency comes from substantive review of
what bears on the question; elapsed time and document counts cannot establish
it. Evidence-based retention of an older explanation is also a valid result.

| Kind of state | Requirement |
| --- | --- |
| Factual claim | Provenance and grounding expectations |
| Interpretive stance | Rationale and uncertainty |
| Hypothesis | Predicted observations or disconfirming signals |
| Gap / learning agenda | Why it is worth exploring |
| Contradiction | Model-judged under calibrated checks, not keyword theater |
| Temporal edge | World-valid, observed, and recorded time remain distinguishable; historical reads cannot use later evidence. |
| Experience | Attributed actions and observations linked to exact context and outcomes; success is not automatic causal proof. |
| Procedure | Versioned, scoped method with examples, limits, evidence, review, and rollback; instructions do not grant execution. |
| Identity and relationship | Purpose, style, preferences, and intellectual habits, separate from factual truth and capability authority. |
| Working episode | Recoverable task state and remaining cumulative limits, separate from admitted expert memory. |

Self-report from a model is evidence to interpret, never sole proof of
correctness, maturity, or consciousness.

---

## 7. Determinism vs judgment

Normative rule (full argument in
[plans/AGENTIC_BALANCE.md](plans/AGENTIC_BALANCE.md)):

- **Code owns:** schemas, types, ranges, spend, writes, process confinement,
  flowchartable control flow, receipt identity, reservation lifecycle.
- **Model owns:** meaning inside bounded frames - contradiction, grounding,
  atomicity, semantic dedup, synthesis judgment - after calibration where
  required.
- **Lexical signals may route.** They must not conclude.

---

## 8. Composition model

Deepr is designed to be **one specialist role**:

- Hosts (humans, IDEs, orchestrators) call tools or CLI with budget and
  authority envelopes.
- Deepr returns structured results, not permanent control of the outer loop.
- Natural language may carry intent inside a typed envelope; natural language
  is not the protocol of record.
- Default is shared process and shared contracts, not one OS process and
  recursive subagent stack per expert.

A bounded domain episode may persist across invocations. Each continuation
revalidates authority and retains cumulative resources; checkpoints do not
admit knowledge. External hosts own general business workflows, scheduling
triggers, and external actions. This refines the former synchronous-only
boundary without widening runtime permissions. See
[ADR 0008](decisions/0008-persistent-domain-agent-boundary.md) and
[the expert design](design/persistent-expert-agent.md).

For a [returning team](research/returning-expert-teams.md), keep authority
with each expert's original records. A shared directory can say who knows
what. A handoff can transmit a permitted passage, scope, uncertainty and
question. Neither operation approves a belief in another expert. Compare
the resulting advice with one focused investigation on the same budget.

---

## 9. Surface classes (how to read the tree)

| Class | Meaning |
| --- | --- |
| **Stable** | Approach contract plus supported surface: rely on it; breakages need migration notes. |
| **Experimental but usable** | Works and is tested; names or envelopes may still move before 3.0. |
| **Visible / read-only** | Inspectable or modeled; not an execution promise. |
| **Gated / fail-closed** | Code or docs may describe the path; runtime refuses until proofs exist. |
| **Design-only** | ROADMAP or `docs/design/` intent; not a claim of current capability. |

Operators and host integrators should read
[SUPPORTED_SURFACE.md](SUPPORTED_SURFACE.md) before assuming a path runs.

---

## 10. Core loop of the approach

The method, independent of any single UI:

1. **Define** an expert with purpose and scope.
2. **Ingest** evidence (research, absorb, sync) under explicit capacity.
3. **Compile** into canonical state (beliefs, gaps, edges, stance, ...).
4. **Work** on a question with bounded context and admitted tools: inspect,
   explain, inquire, propose experiments, and produce useful artifacts.
   Preserve observations, uncertainty, dissent, and resumable episode state.
5. **Learn** from evidence and outcomes: propose scoped revisions to knowledge,
   perspective, or methods, then apply through their separate admission gates.
6. **Refresh** against unknown-wrongness (staleness, watchlists, re-checks).
7. **Evaluate** with held-out or process measures where available; do not
   substitute graph size for proof.
8. **Hand off** structured artifacts to a human or host agent.

Any implementation that skips capacity proof, provenance, or revision
discipline is not following this approach even if it reuses the package name.

---

## 11. How to judge whether the approach is holding

The approach is holding when:

- the same domain can be revisited with **inspectable state change** over time;
- spend and capacity class are **reconstructible** from durable records;
- meaning judgments are not smuggled in as brittle string rules;
- hosts can compose Deepr without Deepr owning their workflow;
- docs distinguish **runs today** from **designed later**;
- unknown-wrongness is treated as a first-class loop (refresh, contradiction,
  revision), not an afterthought.

The approach is failing when:

- gated or design-only paths are described as general capability;
- ledgers, freezes, or capacity proofs are weakened for convenience;
- mechanical churn displaces evidence quality and calibration;
- derived prose becomes the only memory;
- "more agents" substitutes for better evidence and clearer authority.

This section is a quality bar for the method. It is not a growth metric and
not a release gate.

---

## 12. Related documents

| Document | Role |
| --- | --- |
| [SUPPORTED_SURFACE.md](SUPPORTED_SURFACE.md) | What currently runs and is portable |
| [CAPACITY.md](CAPACITY.md) | Capacity ladder and no-surprise-bills contract |
| [plans/AGENTIC_BALANCE.md](plans/AGENTIC_BALANCE.md) | Determinism vs model judgment |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Technical layout |
| [security/THREAT_MODEL.md](security/THREAT_MODEL.md) | Trust boundaries |
| [VISION.md](VISION.md) | Aspirational direction (not current capability) |
| [../ROADMAP.md](../ROADMAP.md) | Active work and design backlog |
| [../README.md](../README.md) | Entry point for the tool |

---

## 13. Change rule

Update this file when:

- a refusal is relaxed or added;
- the capacity proof model changes;
- the expert-state thesis changes;
- composition (role vs orchestrator) changes.

Do not use this file as a feature dump. Do not treat roadmap items as
approach claims until they land in [SUPPORTED_SURFACE.md](SUPPORTED_SURFACE.md)
or an explicit revision of this contract.
