# What should change when you return to a team of experts?

Research and design comparison, 2026-12-17. This extends the
[December review](tkg-harnesses-knowledge-2026-12-14.md) with a
[local experiment](../validation/returning-specialists-2026-12-17.md).
The [roadmap](../../ROADMAP.md#returning-expert-teams) owns the work.
[Supported Surface](../SUPPORTED_SURFACE.md) describes production.

## One decision, three visits

**First visit.** You ask whether to resend a parcel label after a timeout.
Hazel studies parcel policy. Silas studies kiosk reliability. Each chose a
name and described a way of working in our synthetic trial. Imagine meeting
them by portrait, seeing the questions each welcomes, then opening their
separate notebooks. Even if you ask about a retry, a useful first question
is whether the printer already acted. A colleague can challenge your framing.

**After the test.** A repeat at the same kiosk produced one label. A retry
at a different kiosk produced two. The reliability specialist should explain
why a local operation log misses that second request, show the test and
propose a check for a shared operation ID. The policy specialist has a
different problem. A retroactive change applies to guests at one site.
Neither a new uniform nor a new decal warrants a new operational conclusion.

**After a restart.** Ask what the team could have advised on October 7,
then ask how an amendment received October 10 changes our assessment of the
same shipment. Ask whether the retry lesson also applies to an unrelated
system with a shared durable receipt. A good answer retrieves the right
edition, explains the exception, checks the guarantee and identifies a
useful next test. This is a proposed workflow. The trial tested components
and answer packets. It did not run this dialogue or prove transfer.

## What working experts and teams do

| Finding | Consequence for Deepr | Failure to look for |
| --- | --- | --- |
| [Chi, Feltovich and Glaser](https://www.cmu.edu/teaching/resources/Research/cognitive/Chi1981.pdf) observed physicists grouping problems by underlying principles. The [National Academies review](https://www.nationalacademies.org/read/9853/chapter/5) describes knowledge tied to conditions of use. | Capture the mechanism, relevant cues and exceptions alongside the conclusion. Test two different domains with the same mechanism and two similar cases with different constraints. | The answer copies an earlier remedy because both questions mention retries. |
| [Kahneman and Klein](https://doi.org/10.1037/a0016755) link dependable intuition to recurring signals and informative feedback. [Research on adaptive expertise](https://pmc.ncbi.nlm.nih.gov/articles/PMC9859848/) examines how people handle unfamiliar situations. | Record a prediction before the outcome. Revisit assumptions and test a method on a new problem. Keep consequential advice provisional where feedback is weak. | A lucky outcome becomes a universal procedure. |
| [Liang, Moreland and Argote](https://web.mit.edu/curhan/www/docs/Articles/15341_Readings/Group_Performance/Liang_et_al_Group_vs_Individ_%281995%29_%20PersnltySocialPsychBulltn.pdf) studied how teams learn who knows what and how to coordinate. | Give the host a small directory of scopes, useful questions, currency and limits. Let a specialist explain a referral. | Every question goes to every member, or the best-known name always wins. |
| [Google Research's multi-agent comparison](https://research.google/blog/towards-a-science-of-scaling-agent-systems-when-and-why-agent-systems-work/) found that coordination effects depended on how the work decomposed. | Start focused. Compare independent work on separable questions against the same budget spent on one careful investigator. Include sequential controls. | Two copies of the same source appear to corroborate it, or coordination loses an exception. |

These human studies suggest tests for software. They cannot establish a
model's expertise. Preserve a beginner's willingness to question the premise
by asking which observation would overturn the current view. Also test
whether good advice survives a weak objection.

## What each expert owns

| Record | What exists | Next connection to prove |
| --- | --- | --- |
| Identity and personality | The [profile card](../../src/deepr/experts/expert_profile_card.py) asks for a name, voice, preferred lens, weaknesses and appearance. Reprofiling preserves an existing chosen name. [Portrait code](../../src/deepr/experts/portraits.py) can read that description. | Keep a stable owner across model switches and name collisions. Let tone and habits evolve transparently. Keep an optional portrait stable until an explicit replacement. A portrait cannot establish competence. |
| Library and wiki | [CorpusStore](../../src/deepr/experts/corpus_store.py) retains source text by digest. The [wiki renderer](../../src/deepr/experts/knowledge_wiki.py) produces linked views, a manifest and a current pointer per expert. | Navigate from a changed conclusion to both versions and the exact passages. Rebuild without losing authored notes. Surface unsupported and stale pages. |
| Graphs | The [evidence graph](../../src/deepr/experts/evidence_graph.py) connects records. The [perspective graph](../../src/deepr/experts/perspective_graph.py) shows reported shifts and pursuits. [Historical replay](../../src/deepr/experts/historical_evidence.py) reconstructs eligible events. | Trace the same revision across views. Keep source support attached to its version. A change in prose alone cannot settle whether a position changed. |
| Experience and skills | A decision can have a prediction, trace and outcome. [Playbooks](../../src/deepr/experts/playbooks.py) store reviewed procedures with limits. | Propose a method after observation, review it, demonstrate transfer and retire it safely when its assumptions break. Reading it grants no execution authority. |
| Working memory | Branches and takes retain work. Today's [council](../EXPERTS.md#work-with-a-returning-specialist) synthesizes stored perspectives. [Research lanes](../../src/deepr/experts/research_team.py) isolate short investigations. | Resume a bounded question across processes. Let persistent specialists contribute attributable evidence without handing over private notebooks or increasing the allowance. |

## A personal wiki and a temporal knowledge graph

[Karpathy's LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f)
keeps original material, interconnected pages and operating instructions.
Ingestion updates pages, queries can yield reusable insights, and linting
looks for gaps. An index helps navigation and a log explains activity.
Apply this cycle separately to each expert. Preserve Deepr's distinction
between the reviewed record and regenerable Markdown. If an answer suggests
a better explanation, propose a revision with its supporting passages.
Regenerate after approval. An answer citing yesterday's generated answer
adds no independent evidence.

[Zep and Graphiti](https://arxiv.org/html/2501.13956v1) illustrate the
value of modeling both event time and database history. For Deepr, retain
three questions for each scoped assertion in the temporal knowledge graph
(TKG). When did it apply? When was it observed? When was it recorded or
reviewed? Use the latter timestamps to reproduce what could actually have
been known. Retain unknown dates explicitly. An expired cache, an aging
confidence score and the end of a policy are different events.

The following example uses the synthetic Oak guest rule. Assume observation
and recording coincide in this example. The limit changes from 32 kg to 8 kg.

| Service date | Evidence cutoff | Defensible conclusion for 16 kg |
| --- | --- | --- |
| October 7 | October 7 | Permitted on the record available then. |
| October 7 | October 15 | The October 10 amendment applies from October 5. The retrospective answer changes to no. |
| October 7 | October 15, staffed service | Still permitted under the unchanged 50 kg limit. |

A graph can select eligible records. Deciding whether the amendment covers
the case still requires interpretation. [LongMemEval](https://arxiv.org/abs/2410.10813)
separates retrieval, reasoning across sessions, time, updates and abstention.
Add a check at each handoff from stored record to delivered passage to advice.
If the record was absent, improve retrieval. If present and misapplied,
investigate the question and reasoning before adding another index.

## Lessons from two harnesses

Source review only. No external code was installed or executed.

- **Pi** reconstructs the model's context from a selected session path in
  [session-manager.ts](https://github.com/earendil-works/pi/blob/f2fd9fe4f850b35e6ff15cab2929ba7dcdf03858/packages/coding-agent/src/core/session-manager.ts#L465-L586).
  Its [branch summary](https://github.com/earendil-works/pi/blob/f2fd9fe4f850b35e6ff15cab2929ba7dcdf03858/packages/coding-agent/src/core/session-manager.ts#L1650-L1675)
  records where a branch came from. Use Deepr's [existing branch manager](../../src/deepr/experts/conversation/branching.py).
  Carry the parent resource totals forward. Open the selected evidence again
  after compaction. A summary is a navigation aid.
- **Hermes 1.0.0** separates [recalled context](https://github.com/NousResearch/hermes-agent/blob/2e0157dd930767521e3f9ed1a7f61a7b59a0576d/agent/memory_context.py#L170-L186)
  from a new message. Its [delegation context](https://github.com/NousResearch/hermes-agent/blob/2e0157dd930767521e3f9ed1a7f61a7b59a0576d/agent/delegation_context.py#L29-L83)
  distinguishes child work from a dispatcher. Its [curator](https://github.com/NousResearch/hermes-agent/blob/2e0157dd930767521e3f9ed1a7f61a7b59a0576d/agent/curator.py#L210-L252)
  tracks method usage and protects pinned skills. For Deepr, label recalled
  material as fallible and preserve the caller's authority boundary. Use
  inactivity to suggest a review. A rare emergency procedure can still be
  sound, and a frequently used procedure can still be wrong.

## The smallest useful team contract

The external host owns scheduling and external effects under
[ADR 0008](../decisions/0008-persistent-domain-agent-boundary.md). Within
one approved question, test this sequence before expanding autonomy.

1. The host selects one specialist. Give it the question, stakes, relevant
   date, allowed sources, open uncertainties and remaining allowance. It
   identifies the strongest contrary interpretation and a reason to consult
   another member, if any.
2. Check relevant sources for changed editions, corrections and missing
   material. Record inspected versions and failed checks. A timestamp alone
   cannot establish currentness. Keep preparation separate from lasting writes.
3. Each invited member reads its own evidence independently. Share a scoped
   claim, source owner, hash, locator, exact permitted passage, dates,
   limitations and reason for disagreement. Withhold private content and
   report any resulting gap. The host must be able to stop and resume.
4. At the source owner, verify identities, dates and bytes before synthesis.
   Preserve conflicting interpretations, common origins and unanswered
   questions. Attribute advice and state what would change it. Do not count
   votes. Give the caller one usable recommendation or a discriminating test.
5. Record what happened. Review a proposed correction or method in each
   affected expert separately. Reject unrelated changes. Rerun the decision
   and a new case after restart. The [October failure](../validation/local-expert-learning-workflow-2026-10-28.md)
   shows why saving an outcome is insufficient.

## What Level 5 would mean

There is no common ladder. [Agno's v1 framework](https://github.com/agno-agi/agno-docs-v1/blob/main/introduction.mdx)
uses stateful workflows, the [Knight Institute framework](https://knightcolumbia.org/research/levels-of-autonomy-for-ai-agents)
uses the observer role, and [Fountain City's learning-agent framework](https://fountaincity.tech/resources/blog/do-ai-agents-actually-exist/)
emphasizes measured improvement.

Use [Deepr's own gates](../design/level-5-6-expert-maturity.md#rollout-gates).
Evaluate a bounded consultation, measured correction, justified self-model
update, compact working context and safe unattended refresh separately.
The first four can be investigated under supervision. The fifth requires
its own capacity, quality and change checks. Fleet orchestration and harness
changes have separate Level 6 gates. This comparison qualifies no level.
