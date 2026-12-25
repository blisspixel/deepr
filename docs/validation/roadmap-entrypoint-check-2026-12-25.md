# Bounded Roadmap Entrypoint Navigation Check (2026-12-25)

Measured on the exact same repository revision (`6ffa4185`) comparing the prior
monolithic [`ROADMAP.md`](../../ROADMAP.md) against the bounded entrypoint plus
verbatim archive ([`docs/roadmap/HISTORY.md`](../roadmap/HISTORY.md)) introduced
for `#490`.

## Document Size and Structure Comparison

| Artifact | Lines | Bytes | Top-level (`##`) sections |
| --- | ---: | ---: | ---: |
| Before: `ROADMAP.md` (`6ffa4185`) | 5,323 | 520,709 | 16 |
| After: `ROADMAP.md` (bounded entrypoint) | 149 | 10,442 | 8 |
| After: `docs/roadmap/HISTORY.md` (verbatim archive) | 5,240 | 512,397 | 11 |

Root entrypoint bytes read dropped by **98.0%** (`520,709` bytes -> `10,442`
bytes), while preserving 100% of historical logs, superseded sections, and
dated failure records verbatim in `docs/roadmap/HISTORY.md`.

## Fresh-Reader Falsifiable Checks

1. **Question 1 (Active state and next prerequisite):**
   "Which exact local specialist capability is qualified today (`v2.51.32`
   release vs `main` source) and what is the next unresolved prerequisite?"
   - Before (`ROADMAP.md` at `6ffa4185`): A reader opens `ROADMAP.md` and
     encounters 778 lines (`55,112` bytes) of `## Next round` trial logs before
     reaching `## Quick Links` (`L868`), `## Active Release Plan` (`L909`), or
     `## Current Status` (`L1634`), requiring multiple scroll/search lookups
     across `16` top-level sections and `5,323` lines.
   - After (`ROADMAP.md` + `docs/roadmap/HISTORY.md`): Opening `ROADMAP.md` once
     (`149` lines, `10,442` bytes) immediately surfaces the `## Current Status
     (v2.51.32)` table (`L12-L18`) separating `v2.51.32` release vs unreleased
     `main` waves (`#466`, `#468`, `#470`, `#474`-`#484`), active `#490`/`#488`
     work, blocked `#335`/`#412` items, and the `## Active Release Plan` table
     (`L26-L35`) showing unresolved `S1`-`S4` gates in a single lookup.

2. **Question 2 (Historical failure / superseded claim traceability):**
   "Where is a superseded baseline (`v2.43.1`), the 2026-10-22 sequence with
   failed development configurations, or a dated diagnostic recorded?"
   - Before: Buried at `L672` (`### Next bounded sequence, reviewed 2026-10-22`),
     `L783` (`## First-run consistency`), and `L2402` (`## Superseded Status
     (v2.43.1)`) inside the 520 KB monolith.
   - After: `ROADMAP.md` keeps explicit labeled pointers in
     `### Returning expert teams` (`L84`),
     `### Next bounded sequence, reviewed 2026-10-22` (`L92`), and
     `## Quick Links` / `## Version History` linking directly to the verbatim
     sections in `docs/roadmap/HISTORY.md`, where `## Superseded Status (v2.43.1)`
     and all negative/superseded records remain intact and labeled.

## Anchor and Link Integrity

- Verified all `42` cross-repository `ROADMAP.md#<anchor>` links across tracked
  Markdown files (`0` broken anchors).
- Verified all `279` relative file and `#anchor` links inside `ROADMAP.md` and
  `docs/roadmap/HISTORY.md` (`0` broken links or missing anchors).
- `python scripts/check_docs_consistency.py`: passed (`21 doc references consistent with source`).
- Zero code or CI workflow changes made.
