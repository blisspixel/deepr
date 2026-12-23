# Per-Position Freshness Receipts and Delta Re-Brief Reconciliation (#454)

## Motivation and First-Check Evidence

Whole-brief re-synthesis and whole-brief freshness demotion penalize unchanged knowledge whenever a single source is added or corrected:

- Unchanged-corpus drift on real `build_study_backend` (`qwen3.8:27b`, snapshot of `agentic_harness_design`, 74 findings, 10 prior positions): re-brief pass 1 (`58.3s`) created 10 threads; re-brief pass 2 (`73.1s`) with zero corpus change recorded `ledger={'new': 0, 'revised': 10, 'unchanged': 0, 'not_restated': 0}`, with `10/10` positions recorded as `revised` strictly from prose rewording (`7/10` cited identical `supported_by` IDs).
- Positions-per-source blast radius (deterministic across 9 multi-position local experts): median cited source is referenced by `0.40` of an expert's positions (range `0.20` to `0.58`), confirming that whole-brief demotion unnecessarily degrades more than half of an expert's positions on a single source change.
- Live delta operation feasibility (`qwen3.8:27b`, 20 synthetic 9-position reconciliation cases): `20/20` (`100%`) valid operations on first pass (`0` unknown aliases, `0` unresolved keeps), and `10/10` must-revise cases caught (including the `2026-10-28` two-source failure-injection simulation case) with `0` anchoring misses.

## Contract Design

### 1. Shared Position-to-Source Mapping and Per-Position Receipts (`belief_retraction.py`, `brief_freshness.py`)
- Extract one shared deterministic helper mapping each `Position` (via `supported_by` findings' `corpus_shas` and optional `evidence_refs`) to source SHA-256 digests, reused across both `belief_retraction.py` and `brief_freshness.py` (never duplicate the mapping).
- Extend `BriefFreshnessReceipt` with optional additive `position_sources: dict[str, list[str]]` keyed by `position_thread_id(pos.question)` (preserved empty on legacy receipts so existing receipt contracts remain compatible) and `cited_belief_ids: tuple[str, ...]`.
- Extend `BriefFreshnessVerdict` with optional `position_statuses: dict[str, dict[str, Any]]` reporting per-position status (`current`, `stale_source_withdrawn`, `stale_source_superseded`, `stale_belief_revised`, `stale_in_scope_addition`), affected SHAs, and surviving origins alongside unchanged brief-level fields (`usable_for_current`, `status`, `reasons`, etc.).

### 2. Scoped Freshness Demotion (`briefed_perspective.py`)
- Preserve default whole-brief behavior unchanged unless `per_position_freshness=True` is requested (CLI `--per-position-freshness` or caller option).
- When enabled on a mixed brief (some positions affected, others citing unaffected surviving sources), only positions classified as stale receive a per-position historical notice and trigger retained fallback windows for changed sources; unaffected positions remain current rather than degraded.

### 3. Delta Re-Brief Reconciliation (`brief_delta.py`)
- Presents the full current positions under short prompt aliases (`P1`, `P2`, ... alongside full stance, confidence, likelihood, falsifier, dissent, and `supported_by`), current study finding aliases (`F1`, `F2`, ... mapped to `finding_id`), and changed findings/summary.
- Requires a non-empty `reasoning` evaluation before `ops` (`keep`, `revise`, `retire`, `add`).
- Validation rules (strict, fail closed):
  - Reject unknown `P*` or `F*` aliases, duplicate prior-position ops, or omitted prior `P*` decisions.
  - Reject `keep` or `revise` ops whose `supported_by` resolves to zero grounded current findings.
  - Reject `revise` ops without non-empty updated judgment fields (`changed_fields`).
- Retry discipline: if the first model response fails validation, issue at most one retry quoting the exact validation errors. If the second attempt still fails validation or JSON parsing, raise `DeltaRebriefError` cleanly with no silent fallback to full re-brief.
- Mechanical identity preservation: every accepted `keep` copies the prior `Position` object mechanically byte for byte (`supported_by` preserved unchanged when findings match, keeping `version_id` stable unless explicitly remapped via a revision).

### 4. Position Ledger Contracts (`position_ledger.py`)
- Add `REASON_RETIRED = "retired"` alongside `REASON_NOT_RESTATED`, `REASON_OPERATOR_RETIRED`, and `REASON_SOURCE_RETRACTED`. Explicit delta `retire` closes the thread with `supersession_reason = REASON_RETIRED` and optional `change_reason` (never masquerading as `not_restated`).
- Record optional `change_reason: str = ""` on new/closed `PositionVersion` entries (omitted from `to_dict()` when empty so legacy ledger tests stay exact).
- Distinguish independent corroboration from stance-visible keep corroboration: add optional `corroboration_mode` (`"independent"` for full re-brief matches, `"delta_kept"` for delta keeps) on `corroboration_events` (defaulting to `"independent"` when omitted in legacy records) so readers never conflate seeing-prior-stance keeps with independent re-derivation.

## S2 Principle Fit
- All delta operations emit reviewed state records only when invoked explicitly (`deepr expert brief --delta`).
- No background automation, no semantic auto-adjudication of contradictions, and $0 local capacity support preserved end to end.
