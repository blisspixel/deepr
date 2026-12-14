# Expert-Conversation Takes and Structured Episode Compaction

Status: design and protocol-neutral core implementation for #386, 2026-12-14.
This document covers the durable conversation-take lifecycle and deterministic
episode compaction seam. It does not widen metered dispatch authority, bypass
operator budget gates, or allow automatic canonical belief writes.

## Problem and workflow boundary

An expert conversation pins a frozen expert snapshot and bounded turn budget so
chat turns stay fast, cheap, and replayable. When a turn discovers a genuine
evidence gap that requires real research, running that research inside the turn
blurs two distinct contracts: conversational turns (bounded, read-only) and
research jobs (separately reserved, long-running, potentially multi-source).

A **take** separates the two cleanly:

1. **Propose, do not dispatch.** A turn records a `ResearchProposal` (restated
   question, why the frozen snapshot cannot answer it, 3 to 7 plan steps,
   capacity route `local | plan | metered`, cost ceiling, and stop rule).
   Recording a proposal creates no job, no spend reservation, and no provider
   call.
2. **Admit separately.** The host accepts, edits, or declines the proposal.
   Admitting an edited proposal runs the edited version. Admission computes the
   remaining parent budget across all active and settled takes in the
   conversation, bounds the take's reservation by
   `min(proposal.cost_ceiling_usd, remaining_parent_budget_usd)`, and invokes
   the injected job submitter with explicit parent lineage
   (`conversation_id`, `source_turn_id`, `source_snapshot_id`, `take_id`).
3. **Run outside the turn.** The originating conversation remains open against
   its frozen snapshot. Exhausting a take's budget stops that take
   (`budget_exhausted`) without exhausting or closing the parent conversation.
   Multiple concurrent takes in the same conversation maintain independent
   lineage, ceilings, job IDs, reservations, and return posts.
4. **Return idempotently to the thread.** Settling a take verifies that the
   summary's `actual_cost_usd` matches settlement and writes one durable
   `ready_for_review` return post (`headline`, at most 3 `key_points`,
   `unverified_notes`, `actual_cost_usd`, `cost_ceiling_usd`, `report_ref`).
   A unique constraint on `take_id` guarantees that restarts and replays never
   duplicate the return post.
5. **Absorb only on explicit host action.** The conversation's frozen snapshot
   never changes when a take settles. Folding the take's findings into expert
   beliefs is a separate host action (`absorb_take`) that records a durable
   snapshot fork (`parent_snapshot_id -> new_snapshot_id`) so earlier turns
   stay replayable against their original snapshot.

## Structured episode compaction

Long conversations eventually exceed the recent-turn window (`MAX_RECENT_TURNS`).
Instead of silently dropping older turns or writing a free-form summary into
canonical memory, `build_episode_compaction_card` deterministically projects
completed turns and takes into a bounded 9-section episode state card
(`schema_version: "deepr-episode-compaction-v1"`):

1. `goal` (decision brief / episode framing)
2. `frozen_snapshot` (immutable snapshot id, hash, and roster)
3. `host_confirmed_decisions` (explicitly confirmed decisions only)
4. `decision_proposals` (source-linked proposals with `turn_id`)
5. `bounded_evidence_quotes` (exact bounded excerpts with `turn_id` / `sha256`)
6. `assumptions` (source-linked assumptions)
7. `dissent` (preserved unresolved disagreements)
8. `open_questions` (unresolved gaps and next questions)
9. `takes` (proposed, admitted, running, returned, absorbed, and declined takes)

Compaction is strictly derived and episode-scoped: it never writes to
`BeliefStore`, `CorpusStore`, or `PositionLedger`.

## Persistence, retries, and approval threshold

- **Persistence:** Additive SQLite tables (`conversation_takes`,
  `conversation_return_posts`, `conversation_snapshot_forks`) live alongside the
  existing v1 conversation tables under WAL mode and `BEGIN IMMEDIATE`
  transactions. Existing v1 conversation schema version (`user_version = 1`) is
  preserved for full backward compatibility.
- **Idempotency and retry:** Proposal admission refuses duplicate admission
  once a take leaves `proposed`. Settlement is idempotent per `take_id` when
  replayed with identical settlement payload and rejects conflicting replays.
- **Human-approval threshold:** Host confirmation is mandatory at two distinct
  boundaries: (a) admitting a proposed take (including any edits), and
  (b) absorbing a returned take into expert state and forking the snapshot.
