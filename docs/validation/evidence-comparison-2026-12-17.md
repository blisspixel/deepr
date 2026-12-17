# Which source actually changed the answer?

On December 17 the same local reader missed a correction in a crowded
packet, then found and cited it after a change to passage selection. Adding
a second researcher did not improve the decision score on a different set
of cases. Keep the simpler routes. Neither result establishes general
answer quality.

All 53 calls used the same owned Ollama model `qwen3.6:27b`, digest
`a50eda8ed977ab48a12431878896b27ffd5cef552c17af3317d9623b939a7f1e`,
temperature 0 and seed 17. The local ledger recorded 53 terminal events
and $0.00. Inputs were synthetic. There was no live ingestion, paid
endpoint, graph write or expert update. These are single observations with
an unblinded reading of the retained output. They cannot replace independent
review of an expert's judgments.

## Crowded Tern fallback (#408)

[Complete prompts, hashes, model output and token counts](artifacts/evidence-comparison-2026-12-17/packets.json)
cover eight answers. Use the same 16,000 character synthesis limit, then
append the same JSON answer instruction and cap output at 300 tokens. Each
fallback has four slots of up to 2,000 characters. Ordinary reference
lookup remains enabled. Six reprints precede the replacement. An appliance
update from outside the scope never reached either reader. The historical
control uses a separate pre-change snapshot. The unit test also checks a
cutoff applied to the later index.

| Question | v2.51.23 selection | Scoped windows |
| --- | --- | --- |
| Windows retries | Only v2. Missed v3. | Cited both versions, required explicit v3 keys. |
| Pilot | Missing correction and both field reports. | Cited both reports and the correction. Withheld pilot advice. |
| Before April | Correct v2 answer, no later source. | Same prompt and answer. |
| Refunds | Correctly limited the absence to supplied evidence. | Opened with an unsupported absolute denial, then qualified the uncertainty. Fail. |

For the first two questions delivery of all necessary changed passages
went from 0/2 to 2/2. Every returned citation prefix occurs in its prompt.
Counting a missing version, lost disagreement or unsupported opening as a
miss gives 2/4 versus 3/4 for advice with supporting citations. In the
refund case ordinary lookup already recovered the technical correction.
Repeating it added 1,902 characters without evidence about refunds. Total
prompt size rose from 24,926 to 30,495 characters across four questions.
Actual consumption varied within the same limit. No new
index, embedding call or persistent storage was needed.

The [regressions](../../tests/unit/test_experts/test_crowded_evidence.py)
exercise the production prompt and delivery manifest. The fallback scans
at most the first 240,000 characters of each selected text for a window.
It verifies identity over the whole retained text before selecting excerpts.
A changed file initially leaked back through ordinary reference lookup.
The final guard covers that path and finding quotations too. Missing bytes,
unseen versions and disagreement remain reasons to qualify advice.

## Isolated research lanes (#404)

[Cases, required decisions, raw calls, timings and reread outcomes](artifacts/evidence-comparison-2026-12-17/trial.json)
use the [frozen comparison](../design/crowded-evidence.md). Each case
has six slots. The focused second pass saw its first draft. The two other
arms used separate confirming and contrary contexts in serial or concurrently.
Each call to the synthesizer received only quotations checked by
`synthesize_research_handle`. The compact record preserves the handle in
the call IDs. A partial or failed handle still received an answer attempt to
measure abstention. Its missing evidence never counts as a verified result.

Each strategy used 15 calls, 60 worker reads (31 duplicate by content),
16 quotation rereads and zero rejected submitted quotations. Workers had
240 output tokens each and synthesis had 190. There was no additional
coordinator. Elapsed seconds include both passes, verification and answer.
They are measured wall times, including stalls on a shared machine.

| Strategy | Input / output tokens | Correction | Exception | Reprint | Control | Conflict |
| --- | --- | --- | --- | --- | --- | --- |
| Focused | 2822 / 1734 | 117.229 | 6.542 | 8.333 | 7.466 | 12.145 |
| Serial pair | 2501 / 1543 | 5.058 | 5.807 | 7.783 | 4.804 | 11.898 |
| Concurrent pair | 2501 / 1543 | 4.808 | 5.901 | 94.225 | 4.636 | 11.850 |

All three scored **3/5**. They correctly used the April override, counted
one prototype observation and preserved the seven minute control. All
opened the upload answer with an incorrect yes despite citing both limits.
On Fern, truncated worker JSON left no checked quote for the focused
answer and only one of the two speakers for each pair. All three withheld
a binding period. None supplied both name, time and value triples. One
worker also miscounted observations in intermediate prose. Only its exact
quotations reached synthesis. No fabricated quote or extra independent
observation survived into the final answers.

The median times across all attempts were 8.333, 5.807 and 5.901 seconds.
Do not infer a speedup from this run. Two stalls dominated the totals and
parallel requests to one local backend need not run simultaneously. The
exception and conflict never reached an acceptable answer within budget.

## Matched transcript replay (#315)

The [offline replay](../../tests/unit/test_evals/test_transcript_correction_replay.py)
sends four snapshots through production consult packing and the fresh-source
control. The independent log and derivative record have equal UTF-8 lengths,
labels and popularity. Both readers received exactly the authorized source
hashes and passages in all eight packets. The later test never entered the
earlier snapshot. Removing it left the original testimony and independently
sourced alarm threshold available. No model was called for this fixture.

The outstanding review must check whether readers condition retries on the
actual version, distinguish Leo's statement from Mia's field test, reject
derivatives as corroboration and retain the alarm when withholding advice.
The replay cannot verify upstream media identity or establish that a reader
uses the evidence correctly.
