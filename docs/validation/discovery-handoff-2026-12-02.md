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
