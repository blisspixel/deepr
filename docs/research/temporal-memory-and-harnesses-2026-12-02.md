# When should a domain expert rely on memory?

Evidence review, 2026-12-02, against Deepr v2.51.14. The decision is whether
maintained graph state improves a later consequential answer over rereading the
same available sources. A second decision is whether a caller can inspect why
the answer changed. These require different experiments.

## What recent work changes

| Primary evidence | Result and boundary | Consequence for Deepr |
| --- | --- | --- |
| [Rasmussen et al., Zep, 2025](https://arxiv.org/html/2501.13956v1) | Graphiti separates event chronology from ingestion chronology and retains historical relationships. The authors evaluate their service on conversational recall. | Model a correction discovered today that applies to last month. Ask separately what applied then and what could have been known then. A recall score cannot qualify expert advice. |
| [Gastinger et al., IJCAI 2024](https://ijcai.org/proceedings/2024/444) | A recurrence baseline ranked first or third on three of five temporal link forecasting datasets. Repetition can account for apparent gains. | Include a last-known applicable statement as a cheap baseline. Forecasting future links has a different target from reconstructing a past recommendation. Separate repeated from genuinely revised claims. |
| [Huang et al., November 2026 revision](https://arxiv.org/html/2608.15008v2) | Eleven memory methods in one harness, three backbones, four benchmark suites. More retrieval could help factual QA and harm sequential decisions. The common harness excludes some systems with distinctive controllers. | Compare storage policies inside a fixed harness, then separately compare complete systems. Measure the action taken after recall. Attribute construction, maintenance and read costs separately. |
| [Islam et al., LEDGER, November 16 preprint](https://arxiv.org/html/2611.20927v1) | Evaluates evidence delivered as well as answers. The synthetic task and its authority policy were designed together. On the LongMemEval subset the best differences lie within uncertainty. | Inspect which evidence crossed the cutoff and which evidence the answer used. Include credible disagreement where a universal source-priority rule would give the wrong conclusion. |
| [Xu et al., HoMe, November 25 preprint](https://arxiv.org/html/2611.34624v1) | Session versions and execution traces locate failures during harness optimization on ReMe and two benchmarks. Adaptive reuse of evaluated cases makes subsequent measurements dependent. | Save the first failing stage, expose development cases explicitly, and use untouched worlds after a change. Keep the evaluator, fixtures and promotion decision outside the editable harness. |
| [Cross-scenario diagnostics, AACL 2026](https://aclanthology.org/2026.aacl-long.211/) and [serving-cost study, August 2026](https://arxiv.org/abs/2608.11879) | Raw-text search is competitive in some settings. Repeated conversation also incurs construction and serving costs. Results depend on retrieval access, answer model and workload length. | Give the fresh reader access to the same bytes and search allowance. Report total work over repeated questions and the number of consultations needed to recover any upfront indexing cost. |

These are selected primary studies located through targeted searches for
temporal graph evaluation, memory under change and memory-harness comparisons.
The review includes proceedings and explicitly identified preprints. It is a
decision review, without a systematic-literature coverage or replication claim.
The [observation manifest](../validation/artifacts/discovery-handoff-2026-12-02/sources.json)
identifies the retrieved source bytes and observation times.

## Three clocks and the graph Deepr has

Suppose a release note published September 4 says a change applied from
September 1. An expert retrieves it September 6 and admits a revised position
September 8. A retrospective answer about September 2 may cite the note.
An account of what the expert could justify on September 2 must exclude it.
On September 7 the expert could have inspected the note even though its
last recorded position still said something else. Preserve publication,
observation and record timestamps alongside any explicit world-valid interval.

- [Temporal edge reads](../../src/deepr/experts/perspective.py) filter qualifiers
  on a relationship by validity and observation time. Missing validity endpoints
  are unbounded for filtering. An open interval alone cannot establish that a
  source is current. Edge endpoints in this view refer to the loaded store.
- [Position history](../../src/deepr/experts/position_ledger.py) reconstructs
  positions by record time. Migrated undated versions can appear across the
  available history. Report unknown historical support when the original
  observation or version is missing.
- [Corpus storage](../../src/deepr/experts/corpus_store.py) retains source
  material. A support path should terminate in a retained version and a passage
  locator. Two recommendations, two chunks of the same paper, and a summary
  derived from either all share an origin. Count derivation roots and surface
  conflicting passages. Determining whether independent roots corroborate a
  particular claim still requires judgment.
- [Consultation context](../../src/deepr/experts/consult_context.py) and the
  [prompt builder](../../src/deepr/experts/consult_prompt.py) determine what
  the reader actually sees. Save the packed bytes. An excellent edge that fell
  outside the context window supplied no evidence for that answer.

A [local replay on the released store implementations](../validation/artifacts/temporal-replay-2026-12-02/result.json)
makes the distinction observable. On April 1 a fixture recorded one source,
one edge and one position. On April 8 a second source restated that edge and
the same position. On April 10 the position changed. We queried April 4 both
before and after the later writes. The edge kept only the April 1 time
qualifier, but its aggregate provenance then named both sources. The ledger
selected the original stance, now annotated with the later corpus fingerprint
and April 10 supersession. These are valid retrospective annotations. Passing
either whole row to an as-known-at reader would reveal future information.
The probe measured returned fields only. It did not establish that the
consultation prompt delivers those fields. The [replay script](../validation/artifacts/temporal-replay-2026-12-02/replay.py)
uses a temporary belief store and the existing ledger serializer. From the
checkout with the locked environment active, run
`python docs/validation/artifacts/temporal-replay-2026-12-02/replay.py`.
Compare the two snapshots and cutoff to the retained result.

This supports an incremental engineering decision. Keep the existing stores.
Use a graph traversal when a named question needs a chain of revision,
dependency or source lineage. Preserve identity, bounded traversal, dangling
links and source versions in the result. Compare the path to a chronological
source lookup on the same question before adding another graph backend.
The [existing S2 contract](../design/persistent-expert-agent.md#temporal-knowledge-graph-contract)
owns historical fidelity.

## Testing what the graph contributes

Xiang et al. evaluate graph construction, retrieval and generation across
tasks ranging from local fact lookup to contextual synthesis. Han et al.
compare graph-based and conventional retrieval across question answering
and summarization. The choice of task and level of aggregation changes the
comparison. Neither study evaluates whether a later consultant revises domain
advice correctly. [GraphRAG-Bench, ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/6c9e01d6cefbbf4cdd265032550e767f-Abstract-Conference.html)
and [Han et al., November 7 revision](https://arxiv.org/abs/2502.11371v4).

Use three controls on the *same* frozen text chunks and reader. Retrieve
passages without traversing edges, traverse the qualified graph, then remove
the revision or derivation edges while retaining nodes and text. Include
cases that require two hops and cases answerable from one passage. Equalize
the evidence budget. A gain that survives removal of the relevant edges needs
an explanation other than path reasoning. Precompute which passages were
available at each cutoff so an index built from later text cannot leak future
vocabulary, summaries or entity merges into the earlier arm.

Treat a captured source version as an entity, its extraction as an activity,
and the publisher or reviewer as an attributed agent. These distinctions can
be expressed in existing records. Test a same-name pair that must stay
distinct, two syndicated copies sharing an origin, a cycle, a dangling
endpoint and two edges whose valid intervals never overlap. Require bounded
termination and a traceable path for the claimed time. Where identity or
intervals are unknown, expose that uncertainty. Record rebuild cost and
whether replaying the same inputs produces the same derived view. This
uses the W3C provenance vocabulary as a modeling reference. It requires no
RDF service. [W3C PROV-O](https://www.w3.org/TR/2013/REC-prov-o-20130430/)

## A falsifiable evaluation for S1, S2 and S4

1. Before collection, freeze independent source worlds, decisions and rubrics.
   Within each world pair a question before a correction, hindsight about the
   same date, and a current recommendation. Include a version that stays valid,
   a retraction, duplicated recommendations, a genuinely unresolved dispute
   and a missing primary passage. Keep one fresh world for confirmation.
2. Compare a fresh source reader, a last-applicable-record lookup, and the
   maintained expert. Supply the same eligible source snapshot, question,
   answer model, context allowance and tool budget. Give the fresh reader a
   way to search. In a separate diagnostic supply the exact supporting spans
   to estimate what a reader can do when retrieval succeeds.
3. Bind source bytes, lineage, stage outputs, prompt, model digest, answer and
   reviewer rationale. Attribute a failure to source availability, admission,
   retrieval, packing, interpretation or action only where receipts distinguish
   those stages. Check that replay at an earlier cutoff excludes later records
   even when the same claim text reappears.
4. Score decision support, warranted abstention, retained qualifications,
   attribution, harmful recommendations and correct revision separately.
   Report paired wins, ties, losses and failures per **independent world**.
   Keep repeated variants in the same cluster. With enough worlds, use paired
   uncertainty intervals resampling worlds. With few, publish the individual
   cases. Count all attempted cases and report reviewer disagreement.
5. Preserve latency, tokens, auxiliary calls, failures and resource budgets
   across writing, maintenance and reading. A faster read can still cost more
   over a short-lived expert. Count both cold and warm starts. A critical
   unsupported action or leakage of later evidence blocks promotion even if
   average recall improves.

The existing [48-cell pilot](../validation/expert-baseline-2026-10-25.md)
did not establish practical memory benefit. The [December local diagnostic](../validation/discovery-handoff-2026-12-02.md)
found a narrower problem: even a source-typed record with a missing transcript
can prompt an invented attribution. A four-call follow-up on a new world
found no action-level gain from withholding recommendation text. These findings give the next controlled
trial a specific failure to detect. The held-out prepared-advice comparison
remains the next qualification gate.

### Delivery decision

For a bounded reader, derive a fetch-date span from the distinct source hashes
whose passages survived packing. A source selected at assembly can later lose
its place to a position or its supporting evidence. Preserve the original
assembly and the prepared capture. Recomputing the summary from the delivered
hashes keeps those two records independently inspectable. Carry an explicitly
recorded source kind beside a passage so a reader can distinguish commentary
from a manual. The label supplies attribution context and conveys no judgment
about authority. Filtering by keywords in the question would neither bind a
historical snapshot nor decide which passage supports a particular claim.

The W3C provenance model treats primary-source status as a relationship.
That distinction gives #315 a concrete test. For a question about what D
recommended, D's comment is direct evidence. For a question about what the
speaker said, the same comment records D's interpretation. A second comment
repeating D adds a derivation to trace. The video passage, if later recovered,
would supply a separate opportunity to check the attribution. A graph test
should preserve these identities across admission and a reader test should
ask both questions against the same corpus.
[PROV-DM sections 5.2.3 and 5.2.4, W3C Recommendation](https://www.w3.org/TR/2013/REC-prov-dm-20130430/#term-primary-source)

For a held-out consultation, have the reviewer first restate the answer's
consequential claim in context. Then show the identified passage and ask
whether it supports that whole claim, including who said it, the applicable
version and its time scope. Record ambiguity before judging support. This
adapts the two-stage AIS annotation method to a temporal reader. The
[Distillr handoff test](../design/distillr-source-handoff.md) isolates an
earlier question that a semantic reviewer cannot repair: whether the selected
passage was available to the reader in the first place.
[Rashkin et al., *Measuring Attribution in Natural Language Generation Models*](https://aclanthology.org/2023.cl-4.2/).

### Separating access to evidence from interpretation, 2026-12-03

Wu et al. evaluate reading strategies after supplying only the evidence
sessions. This holds the retrieved material fixed while varying what the
reader does with it. Their task concerns conversational memory. For Deepr,
the analogous control gives a fresh reader the exact retained passage and
question. A second comparison gives both readers the *same packed context*
to isolate reading behavior. Mixing these comparisons would attribute
information lost during admission to the model that later answered.
[LongMemEval, Figure 6](https://proceedings.iclr.cc/paper_files/paper/2025/file/d813d324dbf0598bbdc9c8e79740ed01-Paper-Conference.pdf)
and [observed source identity](../validation/artifacts/retained-workshop-2026-12-03/source.json).

The Oriel case illustrates the difference. The evidence sufficient to
support a labeling rule omitted the speaker and timestamp that a later
question needed. The fresh reader received them in the excerpt. Treat the
interrupted retained-source build as an attempted case and report what its
recovery cost. Scoring only successful answers would hide the cost of
constructing a consultable expert. In a held-out comparison, record both
the fraction of attempted cases that produced an answer within budget and
the attribution judgment on the answers that arrived.
[Observed Oriel handoff](../validation/discovery-handoff-2026-12-02.md#retaining-the-transcript-before-study-2026-12-03).
