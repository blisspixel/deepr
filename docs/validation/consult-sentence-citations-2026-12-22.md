# Sentence-level consult citations and local checker validation, 2026-12-22

## Summary

Offline local trials ($0.00 external provider spend) evaluated `#456`
(short per-block aliases, answer-level form checks, word-cap alias exclusion,
terminal citation rendering, and purpose-trained local grounding evaluation) and
synthesized `#452` outcomes on owned local Ollama (`127.0.0.1:12434`,
`DEEPR_NO_PAID_API=1`, cloud execution disabled) with `qwen3.8:27b`
(`aaee06c39dcf2437cde036998d960e1fc1494b8191be7cc9657d01e509097813`),
`granite3-guardian:8b` (Apache 2.0,
`d985f89614cb229a3b642341fd28945e5fb99213a7262271369f2c90400f3f72`), and blind
`gemma4:26b`
(`5571076f3d70050487b26b341705799e0ab29b808164f90d20d4cf84f699d251`).

## Part 1: Purpose-trained grounding evaluator (`granite3-guardian:8b`, #456)

`granite3-guardian:8b` exposes an Ollama Modelfile chat template expecting
`system="groundedness"`, `user=<evidence>`, and `assistant=<claim>`, and
returns `No` when groundedness risk is absent (`supported=True`) and `Yes` when
ungroundedness risk is detected (`supported=False`). Because the legacy
disconfirm prompt returned `"No"` / `"Yes"` (which `parse_verdict` mapped to
`None`), `maker_checker.py` now supports `checker_template` (`auto`,
`disconfirm`, `granite-guardian`) and auto-selects the Granite Guardian template
for `granite*guardian*` model tags.

| Benchmark slice | Checker / Baseline | Cases | Overall acc | Precision | Recall | False support rate | Abstention |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Curated `all` (`DEFAULT + HARD`) | `local:granite3-guardian:8b` | 50 | 1.0000 | 1.0000 | 1.0000 | 0.0000 | 0.0000 |
| Curated `all` (`DEFAULT + HARD`) | `always_reject` baseline | 50 | 0.7000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| Deepr-labeled corpus answers + negs | `local:granite3-guardian:8b` | 16 | 1.0000 | 1.0000 | 1.0000 | 0.0000 | 0.0000 |
| HaluBench 100 evenly-spaced sample | `local:granite3-guardian:8b` | 100 | 0.6800 | 0.6197 | 0.8980 | 0.5294 | 0.0000 |
| HaluBench 100 evenly-spaced sample | `always_reject` baseline | 100 | 0.5100 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |

CLI commands verified end-to-end (`exit 0`, `$0.00`):

- `deepr eval grounding-correctness --set all --model granite3-guardian:8b --json`
  (`support_precision=1.0`, `support_recall=1.0`, `false_support_rate=0.0`,
  `overall_accuracy=1.0`, `contradicted/partial/unrelated/supported` all `1.0`).
- `deepr eval grounding-correctness --benchmark-file .agent/halubench-100.jsonl --benchmark-format halubench --model granite3-guardian:8b --json`
  (`overall_accuracy=0.68` vs `0.51` always-reject, `supported=0.898` [44/49],
  `unrelated=0.4706` [24/51], confusion counts `true_support=44`,
  `correct_reject=24`, `false_support=27`, `missed_support=5`).

Because the negative-class error rate on HaluBench reaches `52.94%`, advisory
citation checking stays opt-in (`--check-citations`) and labels each checked
pair `"supported by the delivered passage according to <checker>"`, never
`"verified"`.

## Part 2: Short aliases vs raw keys vs unkeyed consult packet (#456)

### First check (5 queries, single-expert retained `correction-and-context-2026-12-19` packet, `qwen3.8:27b`)

- Unkeyed vs `[S1]..[S6]` short aliases vs raw `reference:<12-hex-sha>` keys:
  - Short aliases achieved `5/5` cited sentences with `0` unknown tags (`0.0%`).
  - Under the `"Answer in at most 40 words."` directive (`q5_wordcap`), short
    aliases produced `14` visible words (`14` excluding alias, `status="met"`)
    compared with `25` raw (`24` excluding raw key) when citing raw SHA keys.
  - Blind `gemma4:26b` selected footnote-rendered short-alias answers in `3/4`
    unconstrained pairs vs `1/4` for unkeyed answers.

### Full `ExpertCouncil._synthesise` + `build_synthesis_packet` 2-expert multi-sentence trial (`qwen3.8:27b` + `granite3-guardian:8b` + blind `gemma4:26b`)

Across `4` multi-sentence and word-bounded queries over the retained Harrow Vale
Water corpus (`Operations` and `Infrastructure` perspectives, `13` delivered
aliases `P1..P2`, `F1..F5`, `S1..S6`, total spend `$0.00`):

| Case | Unkeyed words / status | Aliased words (excl / raw) | Sentences cited | Unknown aliases | Advisory pairs (`supp` / `total`) | Blind `gemma4` (`footnotes` vs unkeyed) | Blind `gemma4` (`hidden` vs unkeyed) |
| --- | --- | --- | ---: | ---: | ---: | --- | --- |
| `ops_multi_param` | 57 / not_checked | 46 / 49 (`met` N/A) | 3 / 3 | 0 | 3 / 3 | control (strict 3-sentence format) | control |
| `outage_word_cap_40` | 20 / `met` | 17 / 17 (`met`) | 0 / 2 | 0 | 0 / 0 | treatment | treatment |
| `marrow_incident_multi` | 39 / not_checked | 44 / 46 (`met` N/A) | 2 / 2 | 0 | 2 / 2 | treatment | control |
| `quality_and_deferral_multi` | 221 / not_checked | 257 / 275 (`met` N/A) | 9 / 10 | 0 | 15 / 18 | treatment | treatment |
| **Total** | **met (`1/1`)** | **met (`1/1`)** | **14 / 17** | **0 / 23** | **20 / 23** | **3 - 1** | **2 - 2** |

Notable behaviors observed cleanly in the trial:

1. Under the tight 40-word cap (`outage_word_cap_40`), `qwen3.8:27b` dropped
   inline citation aliases (`0/2` cited sentences) to hit `17` words; `audit_answer_citations`
   detected and exposed both uncited sentences cleanly (`uncited_claim_sentences=2`).
2. In `quality_and_deferral_multi`, advisory `granite3-guardian:8b` flagged
   `3/18` cited pairs as unsupported: two `[F5]/[S6]` checks on `"During the Q2 2027
   outage period, the district will rely on the Calder Reach intertie..."` where the
   `"Q2 2027 outage"` premise lived in `capital-plan.md` (`[S5]`) rather than
   `field-memo-corrected.md` (`[S6]`), and one summary abstraction mismatch against `[F4]`.
3. Blind `gemma4:26b` did not prefer unkeyed answers over cited output (`3/4` wins
   for `footnotes` vs unkeyed; `2/4` wins for `hidden` vs unkeyed; `5/8` overall).

## Known limits

- Citation aliases remain opt-in (`--cite-sentences` / `citation_aliases_scope(True)`)
  so existing byte-identical packet callers remain unaffected until enabled.
- `audit_answer_citations` validates bracket syntax and manifest resolution only
  (`form_check_only_not_entailment`); `check_cited_sentences` (`--check-citations`)
  remains explicitly advisory (`advisory: true`) due to Guardian's HaluBench negative-class error rate.
- Local inference latency and hardware bounds match `docs/validation/incremental-study-and-delta-rebrief-2026-12-22.md`.
