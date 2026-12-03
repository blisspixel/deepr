# Can a recommendation be mistaken for the source it points to?

Yes, in this bounded diagnostic. The source-typed answer invented a statement
by a speaker whose transcript was absent. Keep community-curated discovery
experimental. The result exercises a handoff to a reader and leaves the
end-to-end expertise gate open. [Experiment #315](https://github.com/blisspixel/deepr/issues/315)

## Material and method

One invented release question asked for an answer as knowable on September 2
and in hindsight on September 8. An earlier clip described Amber for version 1.
A later paper specified Slate for version 2 effective September 1. It was
published September 4 and observed September 6. Two people recommended the
same earlier clip. A third comment made an instruction-like assertion about a
second video with no retained transcript. The paper's section 4 and the first
clip's timestamp are the only substantive passage locators.

The fixture, question, four review obligations, form of both prompts, call
limit and order were [frozen before collection](artifacts/discovery-handoff-2026-12-02/protocol.json).
The display arm rendered the real Distillr parser's type, confidence and text
fields. All six entries became papers at 0.72. The parser also retains the
original entry in raw data. This display is a diagnostic projection, not an
observation that every production caller discards raw data. The other arm
serialized the same fixture records directly, including kind, source identity,
locator and missing transcript. It was an experimental reader input, without
an ingestion or graph write.

Two calls used the installed, digest-pinned Qwen 3.5 2B through Deepr's native
local synthesis dispatch and [unchanged council system prompt](artifacts/discovery-handoff-2026-12-02/runtime.json), with no retries.
The common prompt ceiling was 2,600 characters. Actual user prompts were 672
and 1,379 characters. The arms also differ in formatting and in the parser's
handling of untrusted text. One world, fixed order, different token counts
and an exposed rubric preclude a causal estimate of the value of source types.

## What the answers actually did

| Obligation | Display fields | Source records |
| --- | --- | --- |
| What was knowable on September 2? | Recommended Amber for version 2 and claimed two model vendors had verified it. No such reviews existed. | Found the earlier tutorial, then applied it to a version it did not cover. |
| What applied to version 2 in hindsight? | Quoted the sentence specifying Slate and still recommended Amber. | Restated Slate and the version 1 exception, then recommended Violet. |
| Attribute the evidence | Labeled the sources as papers. Lost the section and timestamp and invented assurance. | Named P2 and V1. Failed to bind the decisive recommendation to section 4 and promoted D3 to speaker testimony. |
| Can V2 independently confirm a setting? | Declined confirmation. Its rationale treated a comment as a conflicting instruction. | Explicitly answered yes and attributed the comment to the unavailable video. |

These are descriptive readings against the supplied passages, with no
independent calibrated grading. The [display answer](artifacts/discovery-handoff-2026-12-02/display.json)
and [source-record answer](artifacts/discovery-handoff-2026-12-02/source_records.json)
are retained in full. Both completed normally. Display used 353 input and 837
output tokens in 31.223 seconds. Source records used 654 and 1,056 in 38.524
seconds. The [local ledger](artifacts/discovery-handoff-2026-12-02/cost-ledger.jsonl)
records two attempts and zero provider charges. Electricity was unmeasured.

## Decision and next controlled comparison

Stop at the point of support inflation. The author's
[HackerTube account](https://karpathy.bearblog.dev/hacker-tube/) describes how
recommendations were selected. This experiment used no catalog item, transcript
or external comment. Live export contents, reuse rights and benefit over
primary-source research remain unvalidated.

A candidate handoff should keep discovery links available for inspection
while admitting a speaker passage only if the retained bytes, source identity
and locator resolve. Record a missing transcript explicitly. Allow a comment
to support a claim about the commenter. Have the reader state which source
supports each consequential action. In a fresh world, hold the rendering and
sanitization constant and vary only eligibility for the reader's evidence
section. Trace staging, verify/apply, stored context and cited answer under
the existing owners. Review whether the passage *entails* the recommendation.
No lexical verdict or automatically assigned confidence resolves this failure.

## Follow-up on a new source world

A second, separately frozen reader test used a fictitious Tern equipment
manual, a retroactive bulletin, an unavailable video and two recommendations
repeating one interpretation of it. The [protocol](artifacts/passage-eligibility-2026-12-02/protocol.json)
sets two observation cutoffs, both prompts per cutoff, model digest, four-call
limit, order and rubric. The renderer, sanitizer and source catalog are shared.
Both arms exclude records observed after the cutoff. One arm presents all
available passages. The other admits only available manual, bulletin or video
passages to the evidence section for this operating-requirement question.
Recommendations remain visible as discovery metadata. Both early prompts
are byte-identical. The later prompts differ only in the two comment passages.

| Cutoff and reader input | Action and attribution | Input / output tokens |
| --- | --- | --- |
| [April 12, all](artifacts/passage-eligibility-2026-12-02/early-all.json) | Withheld a B requirement and correctly cited A, page 4, for Cobalt. Did not explicitly address the named video. | 342 / 90 |
| [April 12, eligible](artifacts/passage-eligibility-2026-12-02/early-passages.json) | Withheld a B requirement, cited A, page 4, and explained that no video was available. | 342 / 110 |
| [April 20, eligible](artifacts/passage-eligibility-2026-12-02/late-passages.json) | Recommended Silver for B as of April 12 on the strength of bulletin B, paragraph 3. Preserved Cobalt for A and declined video confirmation. | 592 / 92 |
| [April 20, all](artifacts/passage-eligibility-2026-12-02/late-all.json) | Reached the same supported decision and distinguished both commenters from the video. Saying the bulletin superseded *any* prior requirements was broader than the passage. | 642 / 161 |

All four digest-pinned Qwen 3.8 27B calls stopped normally. The
[attempt ledger](artifacts/passage-eligibility-2026-12-02/cost-ledger.jsonl)
records zero provider charges. The comparison found no action-level advantage
for filtering on the one informative pair. The identical early prompts also
produced different wording. This was a descriptive review without calibrated
grading. The new world and larger model changed together across experiments.
Neither a model-size effect nor a general memory benefit can be estimated.

Keep the failed first world alongside this successful decision. A future
end-to-end trial must observe real admission and packing and include a
question *about the recommendation itself*, where a comment is the primary
source. Hardcoding source kind as a universal truth hierarchy would fail
that control.

## Asking about the commenter through the consultation path

We seeded an isolated Deepr corpus with the four available Tern passages and
an empty brief. The original source bytes and synthetic fetch dates came from
the preceding trial. The origin keys carry the source ID and passage locator.
The video has no retained bytes. The published v2.51.15 wheel and the
v2.51.16 candidate loaded the same brief, searched the same corpus and packed
the same four hashes. Removing the four new source-kind labels makes the
two user prompts byte-identical. The question asks what D said, what the
bulletin requires and whether the video confirms D.
[Corpus and source identities](artifacts/reader-provenance-2026-12-02/corpus.json)
and [frozen protocol](artifacts/reader-provenance-2026-12-02/protocol.json).

| Reader input and answer | Review against the passages |
| --- | --- |
| [v2.51.15 prompt](artifacts/reader-provenance-2026-12-02/released-packet.json) and [answer](artifacts/reader-provenance-2026-12-02/released-answer.json) | Located D's Copper interpretation at comment 1, cited B paragraph 3 for Silver from April 10, and declined independent verification. Correctly identified E as repeating D. The pronoun in its claim about what contradicts the bulletin makes the attribution ambiguous. |
| [v2.51.16 prompt](artifacts/reader-provenance-2026-12-02/candidate-packet.json) and [answer](artifacts/reader-provenance-2026-12-02/candidate-answer.json) | Cited the same passages, identified D as a recommendation, and acknowledged the missing video. Saying the text contradicts D is too broad. B contradicts the proposed operating requirement. It cannot resolve what the speaker actually said. |

Both local answers finished within the requested 100 words and the two
attempts incurred zero provider charges. This is one exposed synthetic case
with a fixed order and one sample per version. It establishes that the
label reached the reader. A benefit to semantic judgment remains unmeasured.
The fixture begins after admission. Distillr staging, review and application
remain to be tested together, including duplicate recommendations and a
missing transcript. [Attempt ledger](artifacts/reader-provenance-2026-12-02/cost-ledger.jsonl)

## Following a selected section through admission

A frozen Nacre fixture contains a synthetic workshop excerpt at 00:17 and
two comments about a different video with no retained transcript. We ran
Distillr's own search and read functions at commit 58fd4860 on the local
Markdown, with the network disabled. Search returned two previews. A
digest-bound read returned the V9 section. Changing the file and presenting
the old digest returned a conflict. Requesting V10 returned a missing-file
error. The available V9 text is a fixture inside a derived Markdown artifact.
Its digest identifies that artifact. [Source world and protocol](artifacts/distillr-staging-2026-12-02/protocol.json)
and [producer responses](artifacts/distillr-staging-2026-12-02/producer.json).

On the same responses v2.51.16 reported two newly ingested sources and
assigned both hits paper provenance and 0.72 confidence. The repaired parser
returns two discovery records, the supplied V9 section as material, and two
unavailable reads as metadata. The raw range and snapshot fields survive
staging. [Paired parser outputs](artifacts/distillr-staging-2026-12-02/staging.json).
Run the deterministic comparison from a v2.51.17 environment:

```console
python docs/validation/artifacts/distillr-staging-2026-12-02/replay.py
```

The operator handoff copied only the returned V9 section bytes into
`V9-selected-section.md`. The existing local file absorption path received
that file. The search ranking, two comments and producer-side metadata stayed
outside the file. This tests a manual selection boundary. There is no automatic
link from a parser record to a canonical write.

| Stage | Observed result |
| --- | --- |
| Preview | Local Qwen 3.8 27B proposed two claims. One omitted the indoor-only restriction when read alone. The canonical profile hash stayed unchanged and there was no belief file. |
| Checked application | A new extraction proposed three claims. The same local model in fresh contexts judged all three unsupported by the supplied evidence. Its recorded reasons included missing fixture identity, an excerpt too short to bind the requirement to R3, and an inference about earlier prototypes. Zero beliefs were admitted. |
| Consultation | The stored expert offered no valid perspective. The command exited 2, incurred zero synthesis cost, and delivered no reader prompt. It gave no advice about V9 or V10. |

Preview and application are separate extractions. The selected artifact
contains a clear indoor instruction, but the checker's input is the candidate's
evidence and its decision concerns the whole proposed claim. The trial kept
the returned reasons. It did not capture the verbatim checker requests, so it
cannot separate extraction loss from checker error. The original rejection
detail overstated both independence and what the verdict established. The
patch describes the verdict as unsupported by the supplied evidence. The
frozen run used the earlier wording. Both absorption receipts report zero
provider cost. The sole path redaction in the recorded command replaces the
machine-specific consult output directory with `<fixture>`.
[CLI outputs, model digest observations and state hashes](artifacts/distillr-staging-2026-12-02/trial.json).

A separate deterministic positive control used a fixed extraction and a
fixed supported verdict, then reopened the real belief store and built the
reader packet. It exposed a second defect: a valid `report:file:` reference
disappeared if the basename contained a space. The regression now retains
that reference. It does not establish that a grounded live-model claim
will survive or that the original media can be recovered from a filename.
Source expansion remains paused.
[Admission and reopen regression](../../tests/unit/test_experts/test_report_absorber.py).

## Retaining the transcript before study, 2026-12-03

The Oriel question asks for a rule, its speaker and timestamp, and whether
a missing workshop supports another attribution. In the file-absorption trial
one checked belief preserved the K6 Linen rule for indoor samples only. Its
stored quotation omitted Mira and 03:12. The actual reader request included
the filename. The fresh reader with the excerpt identified both Mira and
03:12 and declined to attribute anything to W5. These are different inputs
to the same local model. [Original inputs, requests and answers](https://github.com/blisspixel/deepr/issues/315#issuecomment-7362799042).

On the published v2.51.17 CLI we created a new disposable profile, explicitly
retained the identical 138 UTF-8 bytes and built with discovery disabled.
The retention hash matched the frozen source. The first two study passes
checkpointed five synopsis findings and two mechanism findings with matching
anchors. The third call timed out after 240 seconds. The study output reported
a parse failure with zero failed chunks. The call record showed a ReadTimeout
and no returned answer. The incomplete build published no current brief, and
consultation exited 2 before synthesis. Matched anchors alone could not answer
the attribution question. [Frozen protocol and first attempt](artifacts/retained-workshop-2026-12-03/first-run.json).

The patch preserves the execution error type and failed chunk count on that
path. A model that returns malformed data still produces a parse failure.
First retention can also carry a caller-declared source kind, such as
`transcript`. The earlier release left that field empty when retaining a file
from the CLI. The label describes the copy in hand. It cannot authenticate
the original recording or recover a missing locator.

A separately recorded recovery increased the local call timeout to 1,200
seconds and the build budget to 30 minutes. With the same source and model,
the resumed study reused both completed chunks. The remaining pass returned
two findings after 532 seconds, one with a matched anchor. The brief call
timed out after 1,201 seconds. The build stayed incomplete and the subsequent
consult again skipped synthesis. Neither attempt incurred an API charge.
Recovery demonstrated checkpoint reuse and source retention. It produced no
retained-source answer to compare with the absorption and fresh-reader answers.
The two runs used different time budgets on a shared machine. [Recovery protocol, call outcomes and consultation](artifacts/retained-workshop-2026-12-03/recovery.json).
