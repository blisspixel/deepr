# Temporal Knowledge Graphs, Agentic Harnesses, and Knowledge Systems - 2026-12-14

This review extends [temporal-memory-and-harnesses-2026-12-02.md](temporal-memory-and-harnesses-2026-12-02.md),
[expert-agent-systems-2026-10-29.md](expert-agent-systems-2026-10-29.md), and
[agent-harness-lessons-2026.md](../design/agent-harness-lessons-2026.md) with late-2026
work across temporal knowledge graphs (TKGs), epistemic belief revision, agentic
harnesses, and compiled knowledge systems. Every lesson is filtered through
[APPROACH.md](../APPROACH.md) and [AGENTIC_BALANCE.md](../plans/AGENTIC_BALANCE.md):
determinism guards form, spend, and write boundaries; calibrated model judgment
owns meaning; no maturity gate is weakened.

## 1. Temporal Knowledge Graphs and Epistemic Belief Revision

Late-2026 TKG and agent-memory research converges on four findings that directly
bear on Deepr's S2 (durable temporal learning) and S3 (perspective and inquiry):

1. **Bitemporal separation is necessary but not sufficient without endpoint reconstruction.**
   - Graphiti/Zep popularized bitemporal edges (valid time vs. ingestion/record
     time) with hybrid BM25 + vector + graph retrieval. However, edge-level
     timestamps alone still leak future information if query projections join
     historical edges against mutable current entity/belief nodes.
   - Deepr encountered this exact gap in #387: `temporal_edges` filtered edge
     qualifiers cleanly, while its endpoint builder still read live belief
     fields. The strict S2 boundary (`src/deepr/experts/historical_evidence.py`,
     `pack_historical_evidence`) closes that gap by replaying retained revision
     events up to `observed_until` and marking un-reconstructable legacy
     endpoints `"unknown"` rather than copying live state.

2. **Formal belief revision maps cleanly onto immutable revisions + mutable pointers.**
   - Kumiho maps AGM belief revision and Hansson belief bases onto an immutable
     versioned graph with mutable tag pointers: older revisions are never
     overwritten in place, contractions/supersessions remain inspectable, and
     different consumers can pin a named cutoff or head pointer.
   - Deepr already owns the right primitives (`events.jsonl` append-only log,
     `PositionLedger` closed-open record intervals, `CorpusStore` content-addressed
     bytes with `superseded_by`). S2 should deepen replay fidelity and citation
     lineage over these existing stores rather than introducing a second graph
     database.

3. **Reliability-conditional updating and provenance-capped trust prevent memory poisoning.**
   - BeliefMem (probabilistic Noisy-OR belief updates under partial
     observability) and *When Does Belief-Based Agent Memory Help?* (July 2026)
     show that flat narrative memory degrades under noisy or adversarial
     sources, whereas reliability-conditional belief updates and
     provenance-capped ceilings protect against poisoning.
   - This directly corroborates Deepr's deterministic trust-class ceilings
     (`primary` / `secondary` / `tertiary` caps and independent-origin counting)
     while highlighting why `what_changed` and historical projections must apply
     those ceilings consistently without leaking future corroborations backward.

4. **Temporal evaluation benchmarks are sensitive to judge and harness design.**
   - TECQA (ACL 2026) evaluates chronological temporal evidence chains;
     MemoryAgentBench, TemporalBench, LoCoMo, and LongMemEval measure long-horizon
     memory, conflict resolution, and selective forgetting. Across these suites,
     single-judge scores and token-F1 diverge materially under prompt and
     harness changes.
   - Takeaway for Deepr S0 and S4: keep the blinded fresh-reader baseline,
     derangement (wrong-memory) diagnostic, judge-model attribution (#388), and
     explicit human-calibrated review instead of treating automated single-judge
     scores as proof of expertise.

## 2. Agentic Harness Systems (Late 2026)

Comparing Hermes Agent, OpenClaw (`v2026.12.x`), Pi, OpenCode, Letta, Goose,
and the pinned MCP `2026-07-28` stack clarifies where Deepr sits: **Deepr is a
persistent domain-research expert and MCP server, not a general coding-agent OS.**

| System | Notable late-2026 pattern | Fit for Deepr |
| --- | --- | --- |
| **Hermes Agent** (Nous Research) | Layered `MEMORY.md` + FTS5 recall, closed `SKILL.md` procedural learning loop, isolated short-lived subagents, Honcho dialectic memory plugin, MCP integration. | Adopt staged, human-reviewed procedural methods (S3) and dialectic dissent tracking; refuse unreviewed self-modifying skills or autonomous subagent spend. |
| **OpenClaw `v2026.12.x`** | Structured 9-section task-state compaction (`v2026.12.9`) preserving bounded exact quotes and history pointers; REM "Dreaming" background consolidation (`DREAMS.md`); shareable credential-free Templates; MCP original-task continuation. | **Adopt** structured task-state compaction with exact source/event pointers for long expert conversations and episodes (S1-S2) and credential-free expert templates; **refuse** unattended background canonical mutation ("dreaming" writes without review). |
| **Pi** | Minimal core, git-like JSONL session trees with branching/forking, live mid-run steering. | **Adopt** append-only conversation/episode branching and steering lineage alongside #386 so a conversation take can branch or admit bounded research jobs cleanly. |
| **OpenCode** | Decoupled local SQLite server, explicit Plan Mode before writes, cheap read-only subagents (~200 tokens) for exploration. | Matches Deepr's read-only inspection vs. reviewed-commit split and MCP Tasks durability (`tasks_store.py`). |
| **Letta** | OS-style layered memory and git-backed portable memory directories. | Reinforces Deepr's portable, git-friendly expert directory layout (ADR 0004) where canonical JSON/JSONL state stays inspectable and diffable. |
| **Goose / MCP `2026-07-28`** | Stateless MCP core + formalized `io.modelcontextprotocol/tasks` durable extension for long-running work and one-time elicitation. | Already implemented in Deepr (#367) and hardened with live scoped-key revocation rechecks. Natural transport bridge for #386 conversation-proposed research jobs. |

## 3. Knowledge Systems and LLM Wiki Compilers

Karpathy's LLM Wiki / knowledge-compiler pattern (`raw/` immutable corpus ->
compiled interlinked `wiki/` with `[[backlinks]]` -> `SCHEMA.md` / `SKILL.md`
governance -> periodic active **linting** for contradictions, orphans, and
staleness -> "the diff is the interface") aligns almost one-to-one with Deepr's
canonical-vs-derived split:

- **Immutable raw corpus:** `CorpusStore` (`sources/<sha[:2]>/<sha>.md` +
  `index.jsonl`) already retains exact original bytes with SHA-256 identity and
  non-destructive `superseded_by` chains.
- **Derived interlinked wiki:** `knowledge_wiki.py` already generates linked
  Markdown as a regenerable view, never canonical state.
- **Missing high-leverage piece (Wiki/Knowledge Linting as reviewable diffs):**
  Adding a read-only `$0` + optional local-model **knowledge linter** that flags
  dangling edges, unverified contradiction pairs, stale claims past review
  windows, orphan beliefs with no position link, and superseded corpus entries
  still cited by live positions - emitting a concrete diff/proposal pack rather
  than silently mutating canonical files.
- **Procedural playbooks (S3):** Staging reusable domain investigation methods
  (applicability conditions, required inputs, counterexamples, source receipts)
  as reviewable drafts, keeping code/skill execution blocked.

## 4. Architectural Synthesis: Connecting #386, #387, S1-S4

Pulling these threads together yields a clean, non-bloated trajectory:

1. **Close measurement and evidence integrity first (S0 + #315 + #387):**
   Keep strict point-in-time historical packets (`pack_historical_evidence`),
   finish live local-model attribution parity (#315), and run Collection 009
   (fresh held-out S1 preparation OFF/ON comparison) plus S0 human-blinded
   review before promoting defaults.
2. **Adopt structured episode compaction + conversation-admitted research (#386):**
   In expert conversations, replace lossy sliding truncation with OpenClaw-style
   structured state compaction (decisions, open questions, exact bounded quotes,
   corpus/belief pointers, rejected alternatives) and treat proposed research as
   its own admitted job (queue / MCP Task) whose receipts return to the thread
   with fork/steering lineage.
3. **Add diff-oriented knowledge linting and Kumiho-style cutoffs (S2-S3):**
   Run deterministic + calibrated local-model lint passes over the belief store,
   position ledger, and derived wiki; surface every proposed revision as a
   reviewable diff with explicit evidence and rollback.
4. **Stage reviewed procedural memory and cross-episode inquiry (S3 -> S4):**
   Capture candidate domain methods from completed episodes (Hermes-style
   learning loop, strictly review-gated) and test end-to-end repeated-use value
   on a fresh held-out history (S4) before considering any S5 autonomy expansion.

## What Stays Refused

- Unreviewed self-modifying skills, prompts, or canonical memory writes.
- Unattended background "dreaming" consolidation over metered APIs.
- Generic multi-agent coding-agent swarms or org-chart orchestration inside Deepr.
- Lexical/regex verdicts standing in for calibrated model judgment on meaning.
- Promoting defaults from unblinded or uncalibrated single-judge scores.
