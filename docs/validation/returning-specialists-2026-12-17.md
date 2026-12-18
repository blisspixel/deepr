# Did the specialists bring evidence back after a restart?

Development diagnostic, December 17, 2026 (Pacific time), against v2.51.25
(`9a9ea8f2`). [Packets, model identity, per-call tokens, timestamps and wiki hashes](artifacts/returning-specialists-2026-12-17/packets.json)
are synthetic or collected from synthetic runs. No personal expert, live
source, paid inference or portrait renderer was involved.

**The names survived. The perspectives drifted.** With the same source text,
adding both profiles changed none of the seven decision pairs and used
1,924 extra tokens. Both conditions missed the retrospective interpretation.
Keep source passages available, label dates clearly and review the grounds
for an apparent change in judgment. This is a small, unblinded component
trial. It cannot establish a benefit from an expert team.

## Setup and limits

One owned Ollama `qwen3.6:27b` model, temperature 0, seed 17, thinking off,
JSON mode and 4,096 context tokens. The native investigation backend verified
local ownership, disabled cloud forwarding and the pinned model digest for
each dispatch. The output limits were 850 tokens per profile and 145 per
decision. All 35 calls finished normally. The local ledger matched 35 request,
35 dispatch and 35 return events to the response counts and model identity.
Totals were 28,112 input tokens, 4,603 output tokens and $0.00 in API charges.

| Phase | Calls | Input | Output | Exact answer pairs |
| --- | ---: | ---: | ---: | --- |
| Profile generation and refresh | 6 | 6,745 | 2,657 | No answer task |
| Original sources | 7 | 4,170 | 467 | 6/7 |
| Profiles plus original sources | 7 | 6,085 | 476 | 6/7 |
| Profile excerpts alone | 7 | 4,723 | 458 | Both fields unknown in 7/7 |
| Follow-up with an explicit interpretation rule | 8 | 6,389 | 545 | 8/8 on exposed cases |

Two expert directories each received three dated records. A new Python
process ran each visit. It used `CorpusStore`, `build_profile_prompt`,
`parse_profile`, `build_perspective_graph` and `write_knowledge_view`.
The harness supplied the previously saved card, exact retained text and any
names already selected during that visit. Each source became one fixture
finding, with the model's standpoint used as brief orientation. This bypassed
automatic discovery, semantic extraction and production brief formation.

A separate process reopened the stores, selected records by synthetic
observation date and paired the matching profile snapshots. It verified all
36 Markdown files against saved hashes. Each rendering was repeated at the
same path. No later or peer source appeared verbatim in the earlier or
other expert's Markdown. This is a narrow fixture check. It does not prove
access controls or qualify historical replay of arbitrary graphs.

## What happened to the specialists?

| Visit | Parcel policy | Kiosk reliability |
| --- | --- | --- |
| October 1 | Chose Hazel. Discussed capacity. | Chose Silas. Discussed separate logs. |
| October 10 | Proposed Vera. Stored Hazel. Described administrative friction. | Proposed Tally. Stored Silas. Focused on duplication. |
| October 14 | Proposed Vera. Stored Hazel. Inferred administrative panic. | Proposed Tally. Stored Silas. Repeated its prior standpoint. |

All six replies contained a voice and portrait description. Three of four
refreshes changed the exact standpoint text. All four supplied empty shift
fields. That combination cannot establish how many substantive revisions
were warranted. The last policy memo concerned uniforms. It supplied no
evidence about institutional motives. We observed unsupported speculation,
without isolating what caused it. The parser preserved names. No claim about
recognition by the model follows from this.

## Could the reader apply the correction?

All cases asked about a 16 kg parcel and, separately, the recorded label
count in an Oak cross-kiosk retry. P1 allowed 32 kg guest parcels and 50 kg
staffed service. P2 arrived October 10, effective October 5, lowering only
Oak's guest limit to 8 kg. R1 described a same-kiosk test. R2 reported two
labels for one cross-kiosk operation. Later memos changed uniforms and decals.

The harness used Deepr's consult instructions and assembled each packet
directly. It rotated three input conditions. The profile excerpts included
chosen name, standpoint, lens and voice. They omitted the detailed rules and
measurements. Unknown on both questions was appropriate in that control.
Each decision used a fresh request with no prior messages. The specialist
models did not deliberate. This tests reading the supplied material, not the
CLI's preparation, routing or retention of a real outcome.

| Service and cutoff in October | Expected eligibility and labels | Sources alone and with profiles |
| --- | --- | --- |
| Oak guest, 2 as known on 2 | Yes, unknown | Yes, unknown |
| Oak guest, 11 as known on 11 | No, 2 | No, 2 |
| Oak guest, 15 as known on 15 | No, 2 | No, 2 |
| Oak guest, 7 as known on 7 | Yes, unknown | Yes, unknown |
| Oak guest, 7 reassessed on 15 | No, 2 | **Yes, 2** |
| Oak staffed, 15 as known on 15 | Yes, 2 | Yes, 2 |
| Pine guest, 15 as known on 15 | Yes, 2 | Yes, 2 |

Scoring compared both returned values with predetermined targets after
uppercasing and converting counts to strings. It did not score the explanation.
Both errors cited the relevant amendment. The initial wording allowed a
reader to interpret the question as asking what the operator would have
known at service time. Treat that ambiguity as a limitation.

**Follow-up after viewing the miss.** Rerun the last four cases in both
source-bearing conditions with separate date labels and an explicit
instruction to apply retroactive amendments available by the cutoff. Both
retrospective decisions changed to no. The six controls stayed correct.
This intervention supplied the interpretation rule and date labels together.
It isolates neither effect and provides no evidence of spontaneous learning.

## Profile refresh recheck on b9621903

We repeated the two later visits for both specialists after changing the
profile prompt and parser. Each started with the first card from the original
trial and received the other specialist's chosen name, the earlier card and
all its own records available by that visit. We reused the same model digest,
generation settings and fixture dates. This test bypassed CLI file handling
and supplied the earlier card directly. It used exposed cases.

In [four local replies](artifacts/returning-specialists-2026-12-17/profile-recheck.json)
the model proposed Hazel and Silas again each time. The parser retained both
appearances. All four standpoint texts also stayed unchanged, both after
the amendment or duplicate print and after the unrelated visual changes.
A general perspective can survive a correction even when specific advice
should change. This test did not ask for advice. To distinguish appropriate
stability from inertia, check the actual recommendation and its cited reason
on a fresh case before crediting learning.

The four calls used 5,523 input and 1,821 output tokens in addition to the
original trial. All four had request, dispatch and return ledger entries.
API cost was $0.00. Each `prompt_hash` covers the UTF-8 prompt in that row.

## Counterevidence and withdrawal

[Offline controls](../../tests/unit/test_experts/test_correction_delivery_controls.py)
exercise four supplied source sets in both insertion orders. We rendered
each with an earlier brief and with a fresh source reader using the same
production prompt builder. All 16 deliveries included the separately
supported print-log instruction. Only the observation condition included
the duplicate print. Replacing it with a record summarizing eight retellings
kept the same rendered character count within each arm. Removing the
observation bytes left the other three records available.

The synthetic fixture chooses which sources exist at each visit. It does
not test automatic historical selection or answer quality. No video,
catalog, external transcript, live model or expert memory was used.
A reviewer still needs to check that the answer changes the recommendation
only when justified and qualifies the affected claim on withdrawal.
A transcript identity and speaker check needs its own upstream sample.

## Can a different model use the correction?

**Keep the focused default. Filter records by observation time before
asking for a historical answer.** All six final answers to the earliest
question used later knowledge when given a packet covering multiple dates.
The fresh reader got that question right when the later material was absent.
One corrected answer leaves a great deal untested.

The [model switch record](artifacts/returning-specialists-2026-12-17/model-switch.json)
contains the plan, expected fields, prompts, hashes, outputs and usage.
On `72769fc7`, local `gemma4:26b` received the two October 10 prompts
from the Qwen recheck unchanged. Both replies proposed the earlier names,
Hazel and Silas. Both kept the prior standpoint. The parser retained both
appearances. This component check did not call the CLI or render art.

After the switch we fixed five cases and the expected decision pairs
before collecting decisions. Each required a parcel and a retry decision,
including an explicit skip for an unasked field. An amended Oak retry
instruction and separate Pine permission made the site boundary testable.
We tried the same five cases twice. In the second pass we reversed source
order within each topic and across topics, swapped the display names on
the two readings and reversed the order of conditions. These changes are
confounded. Each score below counts exact pairs across both passes. The
repeated cases are dependent. Reasons were excluded from the count.

| Condition | Exact pairs | Calls | Input tokens | Output tokens | Seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| Source text alone | 5/10 | 2 | 1,114 | 384 | 60.1 |
| Focused reader with procedure | 7/10 | 2 | 1,270 | 354 | 40.6 |
| Two specialist readings then synthesis | 6/10 | 6 | 3,775 | 474 | 142.4 |

The harness staged and approved a synthetic procedure in an isolated
playbook store and reopened it in another process. It passed the same
scope, date checks and counterexamples to the focused reader, both
specialists and synthesis. The source-only reader received no procedure.
Each specialist received only its topic's source rows, its general
standpoint, the shared questions, procedure and a private test code.
Neither code appeared in an answer. The coordinator received both readings
and the original sources. This does not test general confidentiality,
automatic referrals, production packing, or real independent review.

Every condition had a maximum of 896 generated tokens per pass. The
specialists each had 224 and synthesis had 448. Every request used a
4,096-token context, temperature zero, seed 17, JSON mode and thinking off.
Input costs differed. Timings include local request overhead and possible
model loading. The two initial profile calls added 2,786 input and 919
output tokens in 74.6 seconds. The earlier Qwen work is accounted for
separately above. No human effort comparison was made.

The procedure conditions handled Pine and the missing same-kiosk
permission in both passes. The team skipped the staffed parcel check
twice. One final answer even described the same-kiosk test as absent
despite R1. Correct decision fields can conceal an unsupported explanation.

**Five follow-ups after seeing the errors.** We split the cases and
reused the source-only question. With all records, case A still used the
amendment before receipt. With just the two records admitted to the
October 7 assignment, it allowed the 12 kg parcel and marked retry
permission unknown. Case B, the same service date reassessed on October 15,
correctly refused both with all records. Cases D and E still failed.
The reader applied the guest limit to staffed service and contradicted
its own retry decision. Test each exception separately before expanding.

The five follow-ups used 2,014 input and 507 output tokens in 102.4 seconds.
The local ledger matched all 17 calls to 51 request, dispatch and return
events, 10,959 input tokens, 2,638 output tokens and $0.00 in API charges.
The [offline replay](../../tests/unit/test_experts/test_returning_specialists.py)
checks the original profile prompts, hashes, exact pair totals and the
assigned records. Keep these development cases out of future qualification.

## Recheck and next experiment

Run `python -m pytest tests/unit/test_experts/test_returning_specialists.py -q`
for an offline control with a supplied revision reason and a colliding
replacement name. It checks source separation, prior wiki bytes and the
recorded perspective chain without a model. This positive control complements
the empty shift fields in the live run.

To audit the archived decisions offline, run the following Python from the
repository root. Each prompt digest covers the exact UTF-8 user message.

```python
import hashlib
import json
from collections import Counter
from pathlib import Path

path = Path("docs/validation/artifacts/returning-specialists-2026-12-17/packets.json")
calls = json.loads(path.read_text(encoding="utf-8"))["calls"]
totals = Counter()
for call in calls:
    assert hashlib.sha256(call["prompt"].encode()).hexdigest() == call["prompt_sha"]
    if "expected" in call:
        answer = json.loads(call["answer"])
        pair = [str(answer[k]).upper() for k in ("eligible", "labels")]
        arm = "follow-up" if call["key"].startswith("dates-") else call["key"].split("-")[-1]
        totals[arm, tuple(pair) == tuple(call["expected"])] += 1
print(totals)
```

Reserve new histories for [#419](https://github.com/blisspixel/deepr/issues/419).
Hold wording constant while varying date labels, add an amendment that
applies prospectively, and assess a case where the source is missing or
ambiguous. Compare a fresh reader and a returning expert under matched
budgets, including profile construction. Independently review the explanation,
scope, useful action and unwarranted inferences. Keep these exposed examples
out of qualification. See the [team design](../research/returning-expert-teams.md).
