# OKF Concept-by-Concept Extraction and Replayable Provenance

Status: Implemented (#457)
Date: 2026-12-22

## Problem and Baseline Measurement

Before this change, `deepr expert absorb-okf` rendered every non-reserved
Markdown file in an OKF bundle into one synthetic report via
`build_okf_ingestion_corpus` and ran one `ReportAbsorber.absorb` call with
`source_ref_catalog=None`:

1. Extraction is capped at `_MAX_CLAIMS = 25` per `absorb` call.
2. Local Ollama chat uses `DEFAULT_LOCAL_NUM_CTX = 16_384` tokens.
3. Without `source_ref_catalog`, every absorbed belief received only the
   bundle-level marker `report:okf:<dir>:<digest>` rather than replayable
   references to frontmatter `sources`.

Live `$0` baseline measured on local `qwen3.8:27b` (`Ollama 0.40.25`,
`num_ctx=16384`):

- Real `Model Context Protocol` export (`180` concept files, all `180` with
  `sources`, `505,769` rendered chars): failed at Ollama `/api/chat` with
  `HTTP 400 Bad Request` (`prompt is longer than the context length currently
  available to the model`).
- Synthetic `40`-belief (`78,343` chars) and `28`-belief (`54,887` chars)
  exports: failed with the same `HTTP 400` context-length error.
- Synthetic `10`-belief export (`corpus_concepts=12`, `20,467` chars): completed
  in `10.28s`, absorbed `10` beliefs, preserved `0` cited `sources` pointers
  (`evidence_refs` contained only `report:okf:...`, `attribution:`, and verbatim
  quotes).

## Design

### 1. Window-Bounded Ingestion Units (`okf.py`)

Keep `build_okf_ingestion_corpus(path)` intact for callers that inspect a single
bundle string, and add `build_okf_ingestion_units(path, max_unit_chars=14_000, max_unit_concepts=8)`:

- Skip concepts whose Markdown body (after stripping HTML comments) is empty,
  recording `{"path": relative_path, "reason": "no_body"}` in
  `concepts_skipped`.
- Parse frontmatter `sources` accepting both mappings with non-empty string
  `resource` (using optional `id`) and bare non-empty strings. Malformed or
  unrecognized entries are ignored so a concept without valid strings falls back
   cleanly to uncataloged handling rather than guessing.
- Pack cataloged concepts (those with one or more valid `sources`) separately
  from uncataloged concepts/views (`gaps.md`, `contested.md`, or source-less
  concepts) so every cataloged unit passes a `source_ref_catalog` to
  `ReportAbsorber.absorb` while uncataloged documents still pass with
  `source_ref_catalog=None`.
- Bound each unit by both character budget (`DEFAULT_OKF_UNIT_MAX_CHARS = 14_000`,
  keeping prompt + catalog + extraction response comfortably inside
  `num_ctx=16384` even for URL- and digest-heavy YAML) and concept count
  (`DEFAULT_OKF_UNIT_MAX_CONCEPTS = 8`, keeping per-unit claims below
  `_MAX_CLAIMS = 25`). A single oversized concept still forms its own unit so
  no concept is silently dropped.

### 2. Replayable Per-Source Pointers and Single-Bundle Origin Collapse

Each cataloged concept source is assigned a per-unit short label `S1`, `S2`, ...
mapped to a compact zero-whitespace pointer:

```text
okf:<bundle_digest>:<concept_digest>#<clean_source_id>
```

Because a bundle's listed `sources` are assertions made by that bundle rather
than independent verification by Deepr, `independent_source_count` in
`deepr.experts.belief_support` maps all `okf:<bundle_digest>:<concept_digest>#...`
(and `report:okf:<dir>:<bundle_digest>`) references sharing `<bundle_digest>`
to one origin key `okf_bundle:<bundle_digest>`. One OKF bundle therefore keeps a
`trust_ceiling("tertiary", 1) == 0.60` regardless of how many sources it cites,
while separate bundles or direct URL sources remain independent origins.

### 3. Cumulative Budgets and Coverage Reporting (`expert_okf.py`)

`deepr expert absorb-okf` iterates units in deterministic order, checks
`absorber_estimated_cost(absorber)` against remaining caller `budget` before each
unit, stops before overspending (recording remaining unit concepts in
`concepts_skipped` with `reason: "over_budget"`), aggregates `AbsorptionResult`
state cleanly, and returns a `coverage` summary in `--json`:

- `concepts_total`, `concepts_read`, `concepts_skipped`
- `units_count`, `units_absorbed`, `uncataloged_concepts`
- `candidates_per_unit`, `admitted_per_unit`
- `pointers_per_belief` (`min`, `max`, `avg`, `total`, `beliefs_with_pointers`)
- `missing_provenance_refusals`

## Non-Goals

- Does not change belief atomicity or promote imported OKF bundles above
  `tertiary` trust without verified independent corroboration.
- Does not modify the confirmation/spend authority boundary.

## Post-Implementation Verification ($0 Live `qwen3.8:27b`)

Measured after the single-event-loop multi-unit update on local `qwen3.8:27b`:

- `40`-belief Deepr `export-okf` -> `absorb-okf --local -y --json` round trip
  (42 total documents including `gaps.md` and `contested.md`): `51.21s`,
  `8` units (`concepts_read=42`, `concepts_skipped=[]`), `40` total candidate
  proposals, `34` absorbed (`min=2, max=2, avg=2.0`, `68` replayable
  `okf:...` pointers, `trust_ceiling=0.6` on all `34` beliefs), `6`
  `missing_replayable_provenance` refusals on `u005` (extra unlabeled
  proposals while all `6` `u005` target concepts still absorbed with pointers;
  `u002` returned `0` candidates under default local temperature on that run).
- Distillr-style OKF v0.2 bundle (`id`/`resource` object source, bare string
  source, plus an empty-body concept): `3.53s`, `concepts_total=3`,
  `concepts_read=2`, `concepts_skipped=[{"path": "empty.md", "reason": "no_body"}]`,
  `2/2` absorbed with exact `okf:` pointers (`#distillr-wal-1` and `#s-...`),
  `0` refusals, `trust_ceiling=0.6`.

