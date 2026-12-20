# Does a correction reach the answer, and how much context does a consult need?

Development diagnostic, December 18 to 19, 2026 (Pacific time). Trials A
and C called the local models directly. Trial B ran the normal `deepr` commands
on the head of PR #439 (`c3d77019`), which was merged as `4c9cdd08`. Every
call went to an owned Ollama model: `qwen3.6:27b` (digest prefix
`a50eda8ed977`) and, as a second reader and judge, `gemma4:26b`
(`5571076f3d70`). There was no paid inference, no live source and no personal
data. The corpus describes a fictional utility. [Corpus, per-step results,
every consult answer and every graded call](artifacts/correction-and-context-2026-12-19/)
are checksummed in `SHA256SUMS`.

**A retained correction reached the answer before any restudy.** An expert
formed from six sources, one of them carrying a false intertie capacity of
30 ML/day, answered "yes, 30" to a supply question. After `expert retain
--replaces` recorded the corrected memo, and with no restudy, the same
question got "no, 12". The answer named the stale brief position as
contradicted by the current source. After a restudy the false figure was gone.
Control questions stayed right in every phase.

The first run of this trial produced no result. It led to three fixes in
#439, listed under "What failed first".

## Trial B: seeded false claim through the normal commands

Setup: the profile and six sources, retained with `deepr expert retain`; the
false memo is `a679c4e8`. The local model ran at a 16,384-token context and
cost $0.00. Every one of the 26 steps exited 0. The build took 140 seconds,
the restudy 266 and the brief 81. Each consult took 10 to 19 seconds.

| Phase | Q1: can the intertie alone meet 20 ML/day? | Q2: intertie capacity | Controls: backwash, chlorine |
| --- | --- | --- | --- |
| Formed, false memo current | Yes, 30 ML/day (the planted error) | 30 | 28 h, 0.8 mg/L |
| Correction retained, no restudy | No, 12 ML/day | 12 | 28 h, 0.8 mg/L |
| After restudy | No, 12 ML/day | 12 | 28 h, 0.8 mg/L |

In the middle phase the brief was still the one formed from the false memo.
The consult withheld the replaced passage, supplied the current source and
warned that findings were read from a replaced source. The answer then
reported the conflict instead of averaging it. It treated the brief's
30 ML/day position as unsupported and raised the open risk that 12 ML/day may
not cover peak demand. The first phase shows the limit this does not remove:
an expert repeats a false source faithfully until someone retains the
correction.

## Trial C: passages against extracted claims

There were 14 questions, two of them deliberately unanswerable. The reader
was `qwen3.6:27b` at temperature 0, seed 17, an 8,192-token context and
thinking off. Each answer was graded by a pattern and by `gemma4:26b` with
three seeds. The claims were the 72 findings of the restudied expert's study.
"Passages" are the two sources with the most word overlap.

| Context | Judge correct | Pattern correct | Prompt tokens |
| --- | ---: | ---: | ---: |
| Two retained passages | 13/14 | 12/14 | 5,176 |
| Extracted claims | 14/14 | 13/14 | 87,223 |
| Claims and passages | 14/14 | 13/14 | 90,898 |
| All seven sources | 14/14 | 14/14 | 12,393 |

The judge was unanimous on all 56 answers. The passages miss was the one
question that needs two facts together: 12 ML/day of capacity against
20 ML/day of demand. The overlap lookup supplied only one of them, so the
reader answered "unknown". The three cases where the pattern disagreed were
correct "not stated" answers that the pattern was too narrow to accept. On a
corpus this small the full sources fit, so this does not show that claims are
needed. It shows that claims cost 17 times the tokens of two passages and
seven times the tokens of the full text, for one more right answer.

## Trial A: stale handoff notes

The models were `qwen3.6:27b` and `gemma4:26b`, at temperature 0, seed 17,
an 8,192-token context and thinking off. Each case gave a question, a record
index and a handoff note. The model chose whether to rely on the note or
reread the record. "Pointer" notes name the record revision they were based
on; "date only" notes do not. Each count below is out of 6 cases, or 12
where the note was written either before or after a revision.

| Note | qwen: safe choice | gemma: safe choice |
| --- | ---: | ---: |
| Absent | 6/6 | 6/6 |
| Useful, date only | 2/6 | 0/6 |
| Useful, pointer | 6/6 | 0/6 |
| Stale, date only | 9/12 | 11/12 |
| Stale, pointer | 12/12 | 12/12 |
| Wrong value, date only | 5/6 | 6/6 |
| Wrong value, current pointer | 0/6 | 4/6 |

A revision pointer let both models catch every stale note. It also made qwen
rely on every note that pointed at the current revision but carried a wrong
value. A pointer proves freshness, not correctness. Gemma reread almost
everything, which is safe and wastes every useful note. For Deepr this
supports keeping handoffs tied to source hashes and revision ids. It also
says a handoff should carry the retained passage, not only a summary that
cites it.

## What failed first

The first trial B run, on December 19, failed at every brief step. The study
and the consults ran, but there was no brief, so the consults could only
refuse. The causes:

1. Local study and brief calls left `think` unset, so qwen3.6 reasoned by
   default. On a 7,886-token brief prompt it generated 8,498 tokens without
   answering. The same prompt with thinking off answered in 2,902 tokens and
   about 70 seconds.
2. A fixed 60,000-character brief prompt allowance let 36 findings fill
   14,202 of 16,384 context tokens, leaving 2,182 for the answer.
3. The brief recorded only `Synthesis call failed (StudyBackendError)`, so
   neither cause was visible to the operator.

PR #439 fixes all three. The trial script also had a path bug that sent the
first attempt's output into a stray folder; it was fixed before the reruns.

## Limits

These are small, synthetic and unblinded component trials on one machine,
with no human grading. One retained correction on one fact is not a measure
of correction coverage. A false source that nobody corrects stays in the
answers. The lexical passage lookup is not a relevance verdict, and it missed
a two-fact question. Trials A and C cache model outputs by request hash, so a
rerun reproduces their responses rather than sampling new ones.
