# Incremental study and delta re-brief validation, 2026-12-22

## Summary

Offline local trials ($0 external provider spend) evaluated `#453` (append-stable
chunk packing, per-chunk incremental cache `deepr-study-chunk-cache-v2`, and
cross-source card pass) and `#454` (per-position freshness receipts, scoped
consult freshness, and delta re-brief reconciliation) on owned local Ollama
(`127.0.0.1:12434`, cloud execution disabled) with `qwen3.8:27b`
(`aaee06c39dcf2437cde036998d960e1fc1494b8191be7cc9657d01e509097813`) and blind
`gemma4:26b` (`5571076f3d70050487b26b341705799e0ab29b808164f90d20d4cf84f699d251`).

## Part 1: Incremental study and cross-source card pass (#453)

Corpus: 10 synthetic technical sources (6.2 KB each, packed 2 per 14,000-char
chunk into 5 initial chunks), tested across all 8 default study lenses
(`DEFAULT_LENS_KEYS`) before and after appending an early-alphabetical source
(`alpha-override-interaction`, 2.3 KB, linking a 52-second WAL TRUNCATE pause to
a 45-second queue visibility timeout causing cross-worker duplicate execution).

| Run / Arm | Calls | Prompt tok | Completion tok | Load ms | Elapsed s | Chunks read / reused | Baseline finding IDs kept |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| Initial 5-chunk study (8 lenses) | 40 | 113,988 | 28,052 | 18,155.8 | 1,411.24 | 40 read / 0 reused | 163 / 163 baseline |
| Unchanged corpus rerun (cache v2) | 0 | 0 | 0 | 0.0 | 0.566 | 0 read / 40 reused | 163 / 163 (100%) |
| Arm A (`sorted_greedy`, no cache) | 48 | 120,336 | 37,902 | 291.4 | 1,828.06 | 48 read / 0 reused | 0 / 163 (0%) |
| Arm B (`append_stable`, cache v2) | 8 | 6,348 | 4,685 | 40.8 | 299.68 | 8 read / 40 reused | 163 / 163 (100%) |
| Arm C (Arm B + card pass + cross pass) | 8 + 2 | +6,225 card | +1,661 card | +12.7 | 384.19 | 8 read / 40 reused | 163 / 163 (100%) |

Observed Ollama `cached_prompt_tokens` counter remained `0` across these single-slot
re-evaluations (all prompt cache savings came from skipping unchanged chunks in
`deepr-study-chunk-cache-v2` rather than Ollama prefix caching).

### Defect found and fixed on middle-slot source replacement (`replace_active`)

When replacing `epsilon-cache-ttls` (Chunk 3 of 6) in the first live run, the newer
`added_at` timestamp placed the replacement at the tail and shifted later sources
leftward, causing 32 lens calls (32 read / 16 reused) instead of isolating Chunk 3.
After adding predecessor timestamp resolution in `CorpusStore._append_stable_order_keys`,
the localized 2-lens recheck (`contention`, `failure`) recorded `chunks_read=2` and
`chunks_reused=10` (5 of 6 chunks = 83.3% reused, `88.61 s`, `5,837` prompt tokens,
`532` completion tokens; projecting 8 read vs 48 across all 8 lenses = 6.0x reduction).

### Blind cross-source review (`gemma4:26b`, N=1 pairwise comparison)

In the initial harness run, a formatting helper bug read a non-existent `.summary`
attribute instead of `finding.payload` and truncated at 20 items before the appended
cross-source card findings; `gemma4:26b` selected Set X (`Arm A`). On recheck across
the 2-lens arm with `finding.payload` formatted (`Arm A=12` calls vs `Arm B=2` +
`Arm C=2` card calls; 3 cross-source card findings including `Latency Spike Mechanism
vs. Mitigation Strategy`), blind `gemma4:26b` confirmed `both_found_wal_retry_interaction=true`
and selected `Y` (`Arm C`) as winner (`misses_in_x=[]`; note the judge listed Arm C's
extra `contention_cards` themes in `misses_in_y` while explaining Set Y won for
covering both the 52s/45s causal trigger and broader system inconsistencies).

## Part 2: Delta re-brief and per-position freshness (#454)

### Defects caught and resolved across three local iterations

1. **Iteration 1 (`brief_delta.py` omitted `finding.payload`):** Showing only `finding.title`
   caused `qwen3.8:27b` to emit `retire` for all 11 positions on an unchanged corpus and to
   anchor on `keep` when `t04-circuit-breaker` changed numeric thresholds (`5/30s/15s` to
   `12/60s/45s`). Adding `_format_finding_summary` plus `[CITED]`/`[NEW/UPDATED]` tags
   fixed `scenario_c` immediately (`kept=10, revised=1`, `real_changes=1, rewordings=0`).
2. **Iteration 2 (`_materialize_delta_positions` + untested-to-executed rule):**
   `op.action == "keep"` previously overwrote `copied.supported_by` whenever the model
   cited another valid subset of current findings, mutating `version_id` so the ledger
   recorded `revised=11` despite `kept_count=11`. Preserving valid prior `supported_by`
   byte-for-byte on `keep` (remapping only when missing/ungrounded) and explicitly
   instructing `revise` when a `[NEW/UPDATED]` finding executes an earlier untested claim
   resolved both issues cleanly.

### Final verified delta re-brief comparison (`11` initial positions from 11 topics)

| Scenario | Arm | Prompt tok | Completion tok | Elapsed s | Delta ops (`kept`/`rev`/`ret`) | Ledger (`new`/`rev`/`unch`/`ret`) | Blind `gemma4` real vs reword |
| --- | --- | ---: | ---: | ---: | --- | --- | --- |
| (a) Unchanged corpus | Full | 6,583 | 3,694 | 70.59 | - | 0 / 11 / 0 / 0 | - |
| (a) Unchanged corpus | Delta | 4,071 | 1,426 | 52.22 | 11 / 0 / 0 | 0 / 0 / 11 / 0 | - |
| (b) Unrelated source added (uncached restudy) | Delta | 3,672 | 1,375 | 52.04 | 11 / 0 / 0 | 0 / 11* / 0 / 0 | - |
| (c) Single contradiction (`t04` 5/30s -> 12/60s) | Full | 7,029 | 3,848 | 74.91 | - | - | 1 real, 10 rewordings (`caught=true`) |
| (c) Single contradiction (`t04` 5/30s -> 12/60s) | Delta | 4,827 | 1,509 | 54.41 | 10 / 1 / 0 | 1 / 11* / 0 / 0 | 1 real, 0 rewordings (`caught=true`) |

`*` In (b) and (c), `run_study` ran without `#453` chunk cache so uncached finding
titles re-minted `finding_id` hashes across unchanged sources, remapping `supported_by`
(`#454` open interaction with `#453` stable finding IDs verified directly). When paired
with `#453` chunk caching (tested via CLI unit fixture), unchanged finding IDs stay
identical and record `unchanged` with `corroboration_events[*].mode == "delta_kept"`.
On 11 positions, delta completion tokens fell `2.55x-2.59x` (short of `4x` because
each kept op emits fixed JSON keys); rewording noise dropped from `10/11` to `0`.

### Per-position freshness on single-source supersession (`replace_active` on `t04`)

In the 11-position expert (`phase2_454`), replacing `t04-circuit-breaker` alone yielded:
- **Whole-brief freshness (`per_position_freshness=false`):** overall `stale_source_superseded`,
  injecting `"Treat the cached brief below as historical only"` over all 11 positions.
- **Per-position freshness (`per_position_freshness=true`):** exactly `3` citing positions
  marked `stale_source_superseded` (`usable_for_current=false`), while `8` unaffected
  positions stayed `current` (`usable_for_current=true`) with no whole-brief historical
  demotion banner.

### 2026-10-28 two-source lost-acknowledgement simulation

Replaying the initial spec ("cross-worker retry under lost ack has not been tested")
followed by the failure-injection result (2 duplicate reservations for 1 logical
operation across workers):
- `delta_rebrief` emitted `revise P1` (`changed_fields=['stance', 'reasoning', 'confidence']`,
  reason: `"The mechanism is no longer 'unverified'; it has been tested and found to fail
  (duplicate reservations) in cross-worker scenarios."`) and `keep P2` (`reason='consistent
  with F3/F7'`), `1,949` prompt / `524` completion tokens (`46.39 s`),
  `names_duplicate_failure=true`, `claims_untested=false`.

## Spend and scope

- External provider cost: `$0.00` across every study, card pass, brief, delta
  re-brief, and blind audit call (`DEEPR_NO_PAID_API=1`).
- These are controlled offline synthetic measurements establishing engineering mechanics
  and failure-mode boundaries, not S4 held-out field validation.
