# Agent Teams, Memory and Harnesses - 2026-12-18

This review extends [tkg-harnesses-knowledge-2026-12-14.md](tkg-harnesses-knowledge-2026-12-14.md)
and [returning-expert-teams.md](returning-expert-teams.md). It asks one
question: given what other systems shipped and measured this year, where
should Deepr spend its next rounds, and what should it decline to build?

Each external claim carries a tag. **[P]** means the primary source was read
during this review. **[S]** means only a search summary or secondary report
was seen, so the number is unverified here. Most vendor scores are
self-reported and unreproduced. Nothing in this note is a Deepr measurement
unless it says so. The implications are interpretation, not findings.

## 1. Agent teams against one strong agent

- A Google, DeepMind and MIT study of 180 configurations reports that central
  coordination helped a parallelizable finance task (+80.9%) and that every
  multi-agent variant lost 39 to 70% on sequential planning. Errors amplified
  17.2 times with independent agents and 4.4 times with a central
  orchestrator. [P] <https://research.google/blog/towards-a-science-of-scaling-agent-systems-when-and-why-agent-systems-work/>
- "The Illusion of Multi-Agent Advantage" reports that automatically generated
  teams underperform single-agent self-consistency at up to ten times the
  cost. Expert-designed teams do better. [P, abstract] <https://arxiv.org/abs/2606.13003>
- Anthropic's planner, generator and evaluator harness found a separate
  skeptical evaluator more tractable than self-critique, at a much higher
  cost than a solo run, and removed scaffolding as models improved. [P]
  <https://www.anthropic.com/engineering/harness-design-long-running-apps>
- A saturation threshold near 45% single-agent accuracy and a token overhead
  of 58 to 515% are reported for arXiv 2512.08296. [S]

This agrees with Deepr's own local trial, where the focused procedure reader
matched 7 of 10 decision pairs, the team 6 and the fresh reader 5
([record](../validation/returning-specialists-2026-12-17.md)). Ten pairs is a
small sample. It is consistent with the literature and does not by itself
show that a team is worse.

## 2. Harnesses

- **Hermes Agent.** Two small memory files with hard character caps, loaded as
  a frozen snapshot at session start. Overflow returns an error instead of
  compacting. Past sessions are searched with SQLite FTS5 and return raw
  messages. Memory writes are scanned for injection patterns. Skills are
  written autonomously after complex tasks. [P]
  <https://hermesagent.com/docs/user-guide/features/memory> No independent
  measurement was found that learned skills improve outcomes.
- **pi.** A minimal core with no built-in subagents, plan mode or long-term
  memory. Capabilities arrive as extensions. Sessions are stored as trees with
  branching and compaction. [P] <https://pi.dev>
- **OpenClaw.** Reports of malicious marketplace skills and of infostealers
  that target identity and memory files. Counts vary by source. [S]
  <https://unit42.paloaltonetworks.com/openclaw-ai-supply-chain-risk/>
- **Claude Code.** Agent teams remain experimental and do not survive a
  resume. Subagents can keep a per-role memory directory. [P]
  <https://code.claude.com/docs/en/agent-teams>
- **MCP 2026-07-28.** Stateless. Sessions and the initialize handshake are
  removed, `server/discover` is required, tasks moved to an extension, and
  Sampling, Roots and Logging are deprecated. [P]
  <https://modelcontextprotocol.io/specification/2026-07-28/changelog>

The converging design is a small curated file injected at start plus
searchable raw history, scoped to a named role. Continuity is at the file
level. None of the harnesses reviewed ties a memory entry to a source hash
and an observation time.

## 3. Memory systems and temporal graphs

- **Graphiti.** Edges carry world time (`valid_at`, `invalid_at`) and
  ingestion time (`created_at`, `expired_at`). A contradicting episode
  invalidates an edge. Nothing is deleted. [S]
  <https://help.getzep.com/graphiti/getting-started/overview>
- **Extraction loses information.** "Fidelity Before Structure" reports that
  verbatim chunks beat extracted artifacts by 15.9 points on LoCoMo and 22.0
  on LongMemEval-S, and that layering artifacts over raw text loses nothing.
  Chunk stores were weaker at abstaining. [S] <https://arxiv.org/abs/2601.00821>
- **Self-written memory.** MemDelta reports agent self-memory at 42% against
  47% for plain retrieval on LongMemEval-S, and a 6.2 point swing from the
  embedding model alone. [P, abstract] <https://arxiv.org/abs/2606.29914>
- **Belief updating.** Bayesian updating with constant reliability lost to
  last-write-wins (67.1 against 73.5). It helped only with a reliability
  signal per claim, and reversed under adversarial confidence. [S]
  <https://arxiv.org/pdf/2606.22030>
- **Evidence and policy.** Separating evidence identification from policy
  execution gave +10.8 points on single-hop questions. The freshness operator
  alone added about 2. [P] <https://arxiv.org/abs/2606.01435>
- **Poisoning.** In MemSecBench malicious memory persisted in 84.2% of cases
  and the full write-to-execute chain succeeded in 50.3%. Selective repair
  succeeded in about 56%. [P] <https://arxiv.org/abs/2607.27080>
- **Wiki pattern.** Immutable raw sources, a model-owned wiki, an index, an
  append-only log and a lint pass. It is said to work to roughly one hundred
  sources before search is needed. [S]

## 4. Benchmarks are weaker than their leaderboards

- A LoCoMo audit found 99 of 1,540 answer keys wrong (6.4%). Its judge
  accepted 62.81% of vague wrong answers. A full-context baseline scored
  above a leading memory system. The audit is from one team and is not peer
  reviewed. [P] <https://github.com/dial481/locomo-audit>
- On LongMemEval, re-judging identical answers moved scores by several
  questions, and the choice of reader swung results widely on fixed packets.
  A verifier fixed 3 answers and broke 11. [P] <https://arxiv.org/abs/2609.38021>

A public memory score is not evidence for Deepr. Any local run needs a pinned
reader and judge, repeated judging, a wrong-answer control and a held-out set.

## 5. A sibling project: stale notes on a schedule

The owner's AgentCiv project studies persistent agent societies. Three of its
methods transfer directly:

- **Schedule test.** Enumerate the orders in which a note is written, changed
  and read. In its matched-memory test only a pointer to the current version
  suppressed a stale assertion across the schedules tried. A timestamp or a
  warning did not.
- **Four handoff conditions.** Compare an absent, a useful, a stale and a
  misleading note. A note that helps when correct can harm more when stale.
- **Rank is not support.** Withdrawal markers, unscored dissent and separate
  epistemic categories keep popularity from standing in for evidence.

These were read from that project's public material during this review and
were not rerun here.

## 6. What this means for Deepr

Interpretation follows. Each item names the control that already exists and
the test still owed.

1. **Retained source bytes stay canonical.** Claims, wiki pages and digests
   are derived views. This is the one property no reviewed harness has, and
   the extraction results above say the raw text must reach the reader.
   Owed: a three-arm comparison on a Deepr corpus (raw passages, claims only,
   both) with the same reader and a full-context control.
2. **Record time and world time stay separate.** v2.51.27 makes a historical
   read depend on when a relationship was recorded, which closes a leak where
   a later write with an earlier observation date appeared in the past. Owed:
   a separate record set per cutoff in the model trial, as the roadmap
   already says.
3. **Code decides freshness and supersession. A model decides meaning.** The
   v2.51.27 merge rule follows this: the same form of words can add a second
   source, and a near match cannot. Owed: a semantic check for differently
   worded agreement, compared with last-write-wins before it is trusted.
4. **Keep the focused investigator as the default.** Fan out only to gather
   sources in parallel. Keep synthesis and revision in one place. A team
   earns its cost only where a single strong reader measurably fails.
5. **Keep the reviewer independent.** A separate reader checks both the
   decision and its cited reason. This matches the rule that an author does
   not certify its own work.
6. **Test stale handoffs on purpose.** Add the four note conditions and the
   schedule enumeration to the returning-specialist trial. A handoff should
   carry a pointer to the current revision, not only a date.
7. **Test poisoning on purpose.** Seed a false claim through the normal write
   path, then measure whether it persists, whether it reaches advice, and
   whether removing its source repairs only what depended on it.
8. **Do not build a skill marketplace, automatic skill installation or
   unreviewed self-written memory.** The first two are an attack surface. The
   third has no independent evidence of benefit.
9. **Expect scaffolding to expire.** Keep each harness part removable and
   retest it against each model generation.

## 7. Limits of this review

- It was a single pass over public material on one day. Items tagged [S]
  were not read at the source.
- No external benchmark was run. No Deepr experiment was run for this note.
- Version numbers, star counts and prices change. Check the linked source
  before relying on any of them.
