# Portable Evidence Brief Export Comparison: Markdown vs Optional JSON Canvas 1.0 (2026-12-15)

Scope: issue `#399` ("Consider portable evidence briefs in Markdown and optional
JSON Canvas"). Deterministic `$0.00` offline comparison on a frozen synthetic
disagreement, stale-source, revision-history, and private-scope fixture
(`tests/unit/test_experts/test_portable_brief.py`).

This is a form-and-navigation comparison over a frozen fixture, not a live user
study and not third-party consumer testing.

## Method and fixture

- **Owning module:** `src/deepr/experts/portable_brief.py`
  (`deepr-portable-brief-v1`, CLI `deepr expert export-brief NAME --out DIR
  [--canvas] [--as-of ISO] [--dry-run] [--force] [--json]`, validator support
  in `src/deepr/experts/export_validation.py`).
- **Frozen synthetic fixture (`Tern Ops`):**
  - 1 supported position grounded in a primary v3 release note superseding an
    earlier v2 manual (`superseded_by` stale marker).
  - 1 contested (`irreducible`) position with explicit `unresolved_dissent`
    between a legacy v2 source and a secondary Lab A benchmark.
  - 1 unknown/deferred position (`macOS agents`, zero supporting sources).
  - 1 `PositionLedger` revision showing how the v2 stance was corrected by v3.
  - 1 out-of-scope private corpus source containing a local Windows file path
    and secret token marker to verify privacy filtering.
- **Constraints honored:** zero new dependencies, zero model calls, zero
  network calls, zero live refresh, zero external embeds (`link` nodes
  disallowed), zero vault config reads, zero import/write-back, and explicit
  overwrite refusal without `--force`.

## Markdown-only vs Markdown + JSON Canvas 1.0 comparison

| Criterion | Markdown-only (`brief.md`) | Markdown + JSON Canvas 1.0 (`brief.md` + `brief.canvas`) |
| --- | --- | --- |
| Answers what changed across revisions | Yes: dedicated `## What changed` section pairing earlier and later version IDs, dates, and stances. | Yes: adds explicit `revised_from` edges from superseded `[HISTORICAL]` nodes to live position nodes. |
| Identifies exact source receipts per position | Yes: per-position SHA-256 prefix, trust class, origin, fetch time, stale marker, plus source table. | Yes: identical SHA-256 receipts on source nodes linked via `supports` edges. |
| Distinguishes later correction from historical `--as-of` view | Yes: `--as-of 2026-02-01` exports v1 stance only with zero v3 leakage. | Yes: `--as-of 2026-02-01` emits v1 nodes only with zero v3 nodes/edges. |
| Separates quoted vs inferred statements | Yes: verbatim retained quotes tagged `` `[quoted]` ``; synthesis tagged `[inferred judgment]` / `[inferred]`. | Yes: quotes and `[inferred]` / `[contested]` labels preserved on nodes. |
| Distinguishes support vs contradiction | Textual badges (`supported`, `contested`, `unknown`) and dissent lines. | Explicit typed, color-coded edges (`supports`, `contradicts`, `superseded_by`, `revised_from`). |
| Privacy and export scope boundary | Zero leakage of out-of-scope private token or local filesystem paths. | Zero leakage of out-of-scope private token or local filesystem paths. |
| Format conformance vs tested consumer support | Universal plain-text Markdown; readable in any editor or terminal. | Validated programmatically against JSON Canvas 1.0 schema (`format_conformance: json-canvas-1.0-valid`); third-party consumer support is explicitly recorded as `tested_consumer_support: not_tested`. |

## Conclusion and recommendation

Keep **Markdown (`brief.md` + `manifest.json`) as the default** portable brief
export: it carries every revision, source receipt, status, and quoted-vs-inferred
distinction with universal tool-free readability. Keep **JSON Canvas 1.0
(`--canvas`) strictly opt-in** because its typed `supports` / `contradicts` /
`superseded_by` / `revised_from` edges help visual graph inspection on
contested multi-revision briefs without adding dependencies or canonical-state
ambiguity, while honestly reporting `tested_consumer_support: not_tested`.
