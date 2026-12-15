# Synthesized Expert Brief Freshness Guards: Deterministic 3-Arm Study (2026-12-15)

Scope: issue `#398` ("Consider freshness guards for synthesized expert briefs"),
follow-on to `#259` and `#387`. Evaluates whether recording a structural
dependency receipt on a synthesized brief (`src/deepr/experts/brief_freshness.py`,
`deepr-brief-freshness-v1`) safely distinguishes reusable briefs from stale
briefs that must drop down to retained source evidence, without adding any
external database or model calls.

This document records the **deterministic `$0.00` offline fixture comparison**
(`src/deepr/evals/brief_freshness_eval.py`,
`tests/unit/test_experts/test_brief_freshness.py`). Live local answer-model
evaluation at matched budget is run separately in Wave 10; deterministic receipt
passing alone is not a semantic advice claim.

## Guard design

- **Recorded receipt (`BriefFreshnessReceipt`):** stored optionally on
  `ExpertBrief.freshness_receipt` at synthesis time (`assemble_brief` in
  `src/deepr/experts/brief.py`) with `study_fingerprint`, `generated_at`,
  `resolved_scope` (declared origin/kind scope or `whole_corpus`),
  `cited_source_shas`, `in_scope_source_shas`, and `cited_belief_revisions`.
- **Fail-closed posture:** legacy briefs lacking a receipt fail closed
  (`unbound_missing_receipt`, `usable_for_current=false`); briefs generated
  after an `as_of` cutoff fail closed (`brief_postdates_cutoff`).
- **Stale fallback:** when `briefed_perspective.py` loads a brief whose receipt
  is stale against current retained corpus entries, it emits a
  `freshness:notice` block marking the brief historical-only and prepends active
  in-scope retained source passages (`freshness_fallback:<sha12>`) so the stale
  brief cannot shortcut current retrieval. `knowledge_linter.py` surfaces
  `stale_brief_evidence` (`warning`) and `deepr expert brief-freshness`
  inspects freshness read-only at `$0`.

## Deterministic 3-arm comparison (6 scenarios, `$0.00`, 0 model calls)

Scenarios (`Tern Freshness`, scope `docs.tern.example`):

1. `unchanged_fresh`: unchanged v1 corpus (brief should be reused).
2. `unrelated_out_of_scope_doc`: new document under `finance.acme.example`
   outside declared scope (must not cause false staleness).
3. `correction_reversing_windows_only`: primary v3 release note supersedes v1
   manual, reversing Windows retry guidance while keeping queue alarm at 1,000.
4. `withdrawn_source`: cited v1 manual removed/withdrawn from corpus.
5. `in_scope_new_addition`: new active `docs.tern.example/payments-addendum`
   document added in scope without superseding v1.
6. `historical_as_of_before_correction`: `as_of=2026-02-01` query asked after
   April/May updates exist in the corpus.

| Metric | `cached_blind` | `guarded_reuse` | `always_rebuild` |
| --- | --- | --- | --- |
| Exact evidence delivered | `3 / 6` | `6 / 6` | `6 / 6` |
| Historical isolation (`as_of`) | `1 / 1` | `1 / 1` | `1 / 1` |
| False staleness (out-of-scope doc) | `0` | `0` | N/A |
| Stale shortcuts on changed evidence | `3` | `0` | `0` |
| Needless brief regenerations | `0` | `0` | `3` |
| Brief syntheses required | `0` | `0` | `6` |
| Source fallback reads triggered | `0` | `3` | `0` |

## Live `$0` local answer-model 3-arm comparison (`qwen3.6:27b`, RTX 4090)

Executed on owned-local `qwen3.6:27b` (`a50eda8ed977`, loopback `127.0.0.1:11434`,
`disable_ollama_cloud: true`, `temperature: 0`, `think: false`, `$0.00` paid
spend) across all 6 scenarios at the exact same answer-model call per query:

| Scenario | Guard status | `cached_blind` (1 call) | `guarded_reuse` (1 call) | `always_rebuild` (2 calls) |
| --- | --- | --- | --- | --- |
| `unchanged_fresh` | `fresh` (reused) | Pass (`1,637ms`, 237 tok) | Pass (`975ms`, 237 tok) | Pass (`3,132ms`, 427 tok) |
| `unrelated_out_of_scope_doc` | `fresh` (reused) | Pass (`624ms`, 206 tok) | Pass (`512ms`, 206 tok) | Pass (`2,256ms`, 380 tok) |
| `correction_reversing_windows_only` | `stale_source_superseded` (fallback) | Fail: kept v2 Windows safe (`1,419ms`, 250 tok) | Pass: v3 Windows OFF, alarm 1,000, cited `f3094cbf9640` (`1,799ms`, 290 tok) | Pass: v3 Windows OFF, alarm 1,000 (`3,875ms`, 495 tok) |
| `withdrawn_source` | `stale_source_withdrawn` (fallback) | Fail: answered from withdrawn v2 (`757ms`, 215 tok) | Pass: abstained explicitly (`786ms`, 144 tok) | Pass: abstained explicitly (`780ms`, 173 tok) |
| `in_scope_new_addition` | `stale_in_scope_addition` (fallback) | Fail: missed 24h payment rule (`1,018ms`, 235 tok) | Pass: cited 24h payment rule `d27edd48265f` (`1,251ms`, 340 tok) | Pass: cited 24h payment rule `d27edd48265f` (`4,070ms`, 627 tok) |
| `historical_as_of_before_correction` | `historical_valid` (reused) | Pass (`789ms`, 229 tok) | Pass: isolated v2 historical (`656ms`, 229 tok) | Pass (`2,798ms`, 421 tok) |
| **Total (6 scenarios)** | - | **3 / 6 exact** (`6,244ms`, `1,372` tok, `6` calls) | **6 / 6 exact** (`5,979ms`, `1,446` tok, `6` calls) | **6 / 6 exact** (`16,911ms`, `2,523` tok, `12` calls) |

On this 6-scenario synthetic suite, `guarded_reuse` matched `always_rebuild` on
all 6 live answers (`6/6` vs `3/6` for `cached_blind`) while cutting model calls
by 50% (`6` vs `12`), total tokens by 42.7% (`1,446` vs `2,523`), and wall time
by 64.6% (`5,979ms` vs `16,911ms`), with zero false staleness and 100%
historical `as_of` isolation.

## Honest limits

- Whole-brief freshness is intentionally simple and relies on explicitly declared
  origin/kind scope (`BriefScope`) rather than semantic prose matching; when
  `BriefScope.mode == "whole_corpus"` (the safe default for unscoped briefs),
  any new active corpus source conservatively invalidates the brief so no
  relevant addition can slip through silently.
- This 6-scenario Tern fixture is small and synthetic; multi-domain production
  corpora with partial-section updates remain outside this test's claim.
