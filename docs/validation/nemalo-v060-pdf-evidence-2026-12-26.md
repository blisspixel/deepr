# Nemalo v0.6.0 Exact Evidence-Reference Replay and PDF Binding Validation (2026-12-26)

## Scope and Environment Posture

- Date: 2026-12-26
- Issue: `#498` (`Fix exact Nemalo evidence-reference replay and qualify v0.6.0 PDF evidence binding`)
- Pinned binary verified against release `SHA256SUMS`: `nemalo` `v0.6.0` (`windows/amd64`, commit `a1ef2f7cdee7ee10b0b8b989694817a2d67ec914`, `nemalo_0.6.0_windows_amd64.zip` SHA-256 `689550e5317351ef4784952c4fc777580bc35945082a1ccf0425696d447ff8d7`)
- Environment isolation: `PYTHON_DOTENV_DISABLED=1`, empty `DEEPR_ENV_FILE`, isolated temporary `DEEPR_DATA_DIR`, `DEEPR_EXPERTS_PATH`, `DEEPR_REPORTS_PATH`, `DEEPR_QUEUE_DB_PATH`, `DEEPR_COST_DATA_DIR`, and `DEEPR_BUDGET_FILE`
- Total metered spend: `$0.00` (no model calls, no network access, no GPU work, no user library files)

## Synthetic Two-Page PDF Fixture and Library Setup

- Fixture: uncompressed two-page PDF 1.4 (`1,649` bytes, imported asset ID `sha256:485e54a7d240aed2682c795c97089b2fdb3aa0bb6af43020a722c776c0dce4bf`, isolated library `library:e30918fec55d005c2874f875b333aca0`):
  - Page `0` (`--unit 0`): `PageOneAlphaMarker: deterministic baseline evidence on page zero.` (`65` UTF-8 bytes)
  - Page `1` (`--unit 1`, nondefault target page): 12 positioned `BT..ET` fragments (with `PageTwo`, `Beta`, and `Marker:` aligned horizontally on `y=720`, followed by 9 single-word lines ending `cleanly.`) plus embedded grayscale XObject `/Im1 Do`.

## Observed CLI Outcomes (`deepr expert retain-nemalo` against real `nemalo.exe v0.6.0`)

1. **Page `1` live read with `--representation pdf-text/1` (`--unit 1 --max-bytes 512`):**
   - `provenance_mode: "live_read"`, `live_bytes_verified: true`, `byte_status: "not_revalidated"`
   - `extractor: "nemalo.pdf.text/1"`, `locator: {unit: 1, start: 0, end: 87, offset_unit: "utf8_bytes"}`
   - `delivered_sha256`: `65cd0b17242504890a92b057e61ac880c0e515d166d03ae2a5cdecd8e02129d3`
   - `range_digest`: `aa47e2e185731623c43aa9e49f9f4fa55f4f809fe0847c96777d8cf4f37f68fa`
   - `same_work_dedup_key`: `"nemalo-work:sha256:485e54a7d240aed2682c795c97089b2fdb3aa0bb6af43020a722c776c0dce4bf"`, `independent_corroboration_count_increment: 1`
   - Recorded extraction gaps: `page-1-gap-0` (`element: "image"`, `reason: "Im1"`, `offset: 87`) and `page-1-gap-1` (`element: "fragmented_lines"`, `12 of 12` lines).
   - Page `0` marker `PageOneAlphaMarker` remained strictly absent from retained page `1` text.

2. **Page `1` live read with `--representation pdf-layout/1` (`--unit 1 --max-bytes 512`):**
   - `provenance_mode: "live_read"`, `live_bytes_verified: true`, `byte_status: "not_revalidated"`
   - `extractor: "nemalo.pdf.layout/1"`, `locator: {unit: 1, start: 0, end: 86, offset_unit: "utf8_bytes"}`
   - Positioned header fragments grouped into `"PageTwo BetaMarker:\n..."` while preserving non-text image gap `Im1` at offset `86`.
   - `delivered_sha256`: `72c5bbd4af329b67d626c62ed4b65ff24db5eda235f7dcc8bc0cee98973bfd98`
   - `range_digest`: `8547bc822837f0b91cfaa9856b8a71fc9474be132da656ecda8d434744cd7f1f`
   - `prior_excerpts_from_same_work: 1`, `independent_corroboration_count_increment: 0` (multiple representations of one PDF asset never increment independent study count).

3. **Exact `nemaloevidence2:` live replays (full page and sub-offset):**
   - Page `1` `pdf-layout/1` replay (`--unit 1 --text-offset 0 --max-bytes 512 --representation pdf-layout/1 --evidence-reference <ref>`): succeeded with `provenance_mode: "live_replay"`, `live_bytes_verified: true`, matching `delivered_sha256` and `range_digest`, `was_new_entry: false`.
   - Sub-offset page `1` read and replay at `--text-offset 20 --max-bytes 128 --representation pdf-layout/1`: both returned `locator: {unit: 1, start: 20, end: 86}`, matching `delivered_sha256` (`ba10d99f9b521d1012da2ff4ca8e4baa3ab3f61e3f774876338a271cbdb58603`) and `range_digest` (`4901dc94e1af255eb7ce772c7cbb6f99978b8203f0dbe8d9774ac17f120817f7`), with `provenance_mode: "live_replay"` on replay.

4. **Caller-imported `--from-json` and journal-only `evidence-check` separation:**
   - `--from-json <captured_layout.json>`: returned `provenance_mode: "from_json"`, `live_bytes_verified: false`, `byte_status: "not_revalidated"`, explicitly distinguishing imported JSON from live byte verification.
   - `nemalo library evidence-check` parsed via `parse_nemalo_evidence_check`: `schema: "nemalo-evidence-check/1"`, `byte_status: "not_revalidated"`, `operations_sequence: 2`, status `"current"` for the exact reference.

5. **Negative controls (exit non-zero, zero corpus or receipt writes):**
   - Wrong unit (`--unit 0` with page `1` reference): exit `1`, `Error: nemalo returned error (invalid_cursor): evidence reference does not match the selected metadata, content or bounded range`.
   - Wrong representation (`--representation pdf-text/1` with `pdf-layout/1` reference): exit `1`, `Error: nemalo returned error (invalid_cursor): ...`.
   - Wrong byte bound (`--max-bytes 64` with `512`-byte reference): exit `1`, `Error: nemalo returned error (invalid_cursor): ...`.
   - Wrong offset (`--text-offset 0` with offset-`20` reference): exit `1`, `Error: nemalo returned error (invalid_cursor): ...`.
   - Missing `--unit` on live read or replay: exit `1`, `Error: Explicit --unit is required for live Nemalo read or replay; refusing ambiguous default selection`.

## Material Limits Preserved

- Excerpt extraction has no OCR; scanned image pages and embedded image XObjects (`Im1`) remain explicit located gaps rather than decoded content.
- Returned `unit` slices and bounded byte caps never assert whole-document understanding or semantic quality.
- Retained `declared_rights` and `declared_licenses` remain descriptive metadata only and grant no redistribution or publication rights.
