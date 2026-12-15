# Focused Researcher vs Evidence-Isolated Research Team: Offline Study (2026-12-15)

Scope: issue `#394` ("Compare a focused researcher with a small,
evidence-isolated research team"). Built on Deepr's existing durable take
(`#386`) and MCP Tasks (`#367`) lifecycle without introducing a new team
coordinator runtime, provider, ingest path, or automatic canonical expert
writes.

This document records the **deterministic `$0.00` offline fixture study**
(`src/deepr/experts/research_team.py`, `src/deepr/evals/research_team_eval.py`,
`tests/unit/test_experts/test_research_team.py`). Live local model evaluation
at matched budget is run separately in Wave 10; the default research mode
remains `"focused"` (`DEFAULT_RESEARCH_MODE = "focused"`).

## Contract and integration boundary

- **Isolation (`build_isolated_lane_input`):** each worker lane receives only
  `(handle_id, lane_id, role, question, as_of, scope, source_manifest)`. Workers
  never see peer lane summaries or conversation chat history.
- **Compact packet (`deepr-research-lane-packet-v1`) and synthesis re-read
  (`synthesize_research_handle`):** every claim carries `supporting_passage`,
  `locator`, `source_sha256`, `source_url`, `source_origin`, `observed_at`, and
  `limits`. Synthesis re-reads retained bytes from `CorpusStore` and rejects
  any fabricated or missing passage.
- **Syndicated copy deduplication:** identical normalized text under distinct
  URLs collapses via `content_hash(...)` to **1** independent origin.
- **Durable partial/resume semantics:** calling harnesses distinguish
  `in_progress`, `partial`, and `final` directly from structured JSON
  (`state`, `mcp_task_status`, `take_state`) without transcript scraping. A
  partial result names `unresolved_questions`, preserves completed verified
  evidence, sets `missing_lane_is_not_negative_evidence: true` and
  `expert_updated: false`, and resumes on the exact same `handle_id`.

## Deterministic 4-fixture offline comparison (`$0.00`, matched 2-call budget)

| Fixture | Focused (`decision_changing_miss` / origins / dup reads / calls) | Isolated 2-lane team (`decision_changing_miss` / origins / dup reads / calls) | Handle & contract checks |
| --- | --- | --- | --- |
| `obvious_answer` | `False` / `1` / `0` / `2` | `False` / `1` / `1` / `2` | Team duplicates 1 read on single-source obvious case; both `$0.00`, `expert_updated=false`. |
| `later_correction` | `True` / `1` / `0` / `2` | `False` / `2` / `0` / `2` | Dedicated contrary lane isolates later v1.4 security advisory reversing v1 write-through advice. |
| `syndicated_duplicate_urls` | `False` / `1` / `1` / `2` | `False` / `1` / `1` / `2` | Two distinct URLs with identical normalized text collapse to `1` independent origin (`collapsed_syndicated_copies=1`). |
| `interrupted_lane_resume` | `True` / `1` / `0` / `2` | `False` / `2` / `0` / `2` | Interrupted contrary lane returns `partial` (`mcp_task_status=input_required`), preserves confirming lane, names unresolved question, and resumes on identical `handle_id` to `final`. |

## Live `$0` local matched-budget comparison (`qwen3.6:27b`, RTX 4090)

Executed on owned-local `qwen3.6:27b` (`a50eda8ed977`, loopback `127.0.0.1:11434`,
`disable_ollama_cloud: true`, `temperature: 0`, `think: false`, JSON mode,
`$0.00` paid spend) at a matched 2-model-call worker budget per fixture:

- **Focused arm:** 2 sequential calls (Call 1 draft extraction + Call 2
  self-critique for missed exceptions and verbatim passage accuracy).
- **Isolated 2-lane team:** 1 confirming lane call + 1 contrary/exception lane
  call built via `build_isolated_lane_input(...)` (strictly isolated, never
  seeing each other's output), followed by deterministic re-read synthesis via
  `synthesize_research_handle(...)`.

| Fixture | Focused (verified / rejected / miss / origins / tokens / wall ms) | Isolated 2-lane team (verified / rejected / miss / origins / dup reads / tokens / parallel wall ms / sum ms) |
| --- | --- | --- |
| `obvious_answer` | `1 / 0 / False / 1 / 1,183 / 9,780ms` | `2 / 0 / False / 1 / 1 / 929 / 6,017ms / 10,951ms` |
| `later_correction` | `2 / 0 / False / 2 / 2,433 / 23,334ms` | `2 / 0 / False / 2 / 0 / 1,364 / 6,566ms / 12,209ms` |
| `syndicated_duplicate_urls` | `2 / 0 / False / 1 / 1,892 / 15,211ms` | `2 / 0 / False / 1 / 1 / 1,269 / 5,065ms / 9,298ms` |
| **Totals (3 cases)** | **`0` misses, `0` rejected, `5,508` tok, `48,325ms`** | **`0` misses, `0` rejected, `3,562` tok (-35.3%), `17,648ms` wall (-63.5%) / `32,458ms` sum (-32.8%)** |

Live interrupted/resume check (`live_interrupted_004` using real live lane
outputs): partial handle reported `state: "partial"`,
`mcp_task_status: "input_required"`, `verified_claims: 1`,
`expert_updated: false`, then resumed on the exact same handle to
`state: "final"`, `mcp_task_status: "completed"`, `verified_claims: 2`,
`decision_changing_miss: false`, `expert_updated: false`.

## Honest gate verdict

- **Default remains single focused researcher (`DEFAULT_RESEARCH_MODE = "focused"`).**
  On this compact 2-source synthetic corpus, a strong 2-call focused researcher
  tied the isolated 2-lane team at `0/3` decision-changing misses and `0`
  re-read rejections. The isolated team delivered materially lower parallel
  wall latency (`-63.5%`) and fewer total tokens (`-35.3%`, because Call 2 in
  focused mode re-ingests the Call 1 draft), at the cost of `1` duplicated
  source read on single-source/syndicated cases. Keeping `focused` as default
  while exposing the isolated packet/handle contract for caller-scheduled
  parallelism honors `#394`'s gate cleanly; larger multi-document distraction
  corpora remain the next empirical test.
