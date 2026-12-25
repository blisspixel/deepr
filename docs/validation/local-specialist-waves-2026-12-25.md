# Local $0 Specialist Validation (2026-12-25)

## Scope and Environment Posture

- Date: 2026-12-25 (UTC timestamps in receipts `14:25Z` to `14:40Z`)
- Host GPU: NVIDIA GeForce RTX 4090 (24,564 MiB VRAM total) sharing the card with an external local inference job during the run
- Environment isolation: `PYTHON_DOTENV_DISABLED=1`, empty `DEEPR_ENV_FILE`, isolated temporary `DEEPR_DATA_DIR`, `DEEPR_EXPERTS_PATH`, `DEEPR_REPORTS_PATH`, `DEEPR_COST_DATA_DIR`, `DEEPR_QUEUE_DB_PATH`, and `DEEPR_BUDGET_FILE`
- Total metered spend: `$0.00` across all checks (`total_cost_usd: 0.0`)

All commands exercised production CLI and backend modules against real local tools and models (`nemalo 0.5.1`, Ollama loopback status, local `FLUX.2 Klein Base 4B` manifest, native `llama.cpp` server binary and GGUF weights, and Flask readiness HTTP route) with paid/metered APIs untouched.

## 1. Local Doctor, Capacity, and Image Readiness (#482)

- `deepr doctor --skip-connectivity --json` (`deepr-doctor-v1`):
  - `status: "success"`, `required_passed: 12/12`, `errors: 0`, `warnings: 0`
  - `local_capacity_proof: "ready"`, `generation_tested: false`
- `deepr capacity --json`:
  - Ollama detected (`cloud_disabled: true`, `cloud_source: "both"`, 17 materialized local models indexed)
  - Separate local text (`state: "loadable"`) and fit check evaluated `granite3-guardian:8b` (`5.8G weights + 2.2G KV = 8.0G` against `2.0G` free VRAM -> `spill_risk`, `headroom_bytes: -7811446266`)
- `deepr capacity smoke-text --backend ollama --model qwen3.8:27b --json` (preview, `smoke-preview.json`):
  - `schema_version: "deepr-local-smoke-receipt-v1"`, `mode: "preview"`, `confirm_required: true`, `max_calls: 1`, `fallback_allowed: false`, `remote_allowed: false`, `cost_usd: 0.0`
- `deepr capacity smoke-text --backend ollama --model qwen3.8:27b --confirm --json` under GPU contention (`smoke-confirm-busy.json`):
  - Observed GPU busy (`peak utilization 63%`, threshold `35%`) and deferred cleanly without launching generation (`receipt_id: "a6acd5023dd34b38"`, `outcome: "deferred"`, `cancellation_settled: true`, `cost_usd: 0.0`)
- Offline readiness with local image manifest (`collect_local_readiness(skip_connectivity=True, include_private_paths=False)`):
  - `text_readiness_does_not_imply_image_readiness: true`
  - `text.state: "unknown"` under `--skip-connectivity` while `image` reported `backend: "local_cli"`, `state: "loadable"`, `attestation: "operator_attested_with_manifest"`, `model: "FLUX.2 Klein Base 4B"`, `manifest_sha256: "e47e2b0b2da753c6dbec1d4a7f3517029968ae4219dbf425157d664e0cbc544d"`

## 2. Sanitized Web Readiness Route (#482)

- Registered `register_capacity_readiness_api` on an isolated Flask test client and requested `GET /api/capacity/local-readiness`:
  - HTTP `200`, `text_state: "loadable"`, `image_state: "unconfigured"`
  - Host drive prefixes absent from JSON response (`has_c_drive: false`, `has_d_drive: false`) confirming `include_private_paths=False` sanitization

## 3. Native llama.cpp Admission, Split-GGUF Discovery, and Smoke Execution (#474)

- Split-GGUF shard discovery (`discover_gguf_shards`) on `<local-models>/Qwen4-35B-A3B-GGUF/UD-IQ4_XS/Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf`:
  - Discovered 2 shards cleanly with 0 VRAM consumed (`20,516,282,464` bytes + `11,520,258,240` bytes)
- Launched native `<runtime-root>/llama.cpp-b13171/llama-server.exe` bound strictly to loopback `127.0.0.1:18089` serving single GGUF `<local-models>/Hy-MT3-7B-GGUF/Hy-MT3-7B-Q4_K_M.gguf` in CPU-only mode (`-ngl 0 -c 2048 --no-webui --parallel 1`, using 0 MiB GPU VRAM so the external GPU job was undisturbed):
  - Pinned launch receipt built with full SHA-256 verification (`deepr-llama-cpp-launch-v1`, binary prefix `8f3d4c007ce18d85`, shard prefix `e08a5098918c6615`, `model_count: 1`, `loaded_id: "Hy-MT3-7B-Q4_K_M"`)
  - `verify_llama_cpp_admission_sync` verified live PID ownership, single-model `/v1/models`, and `/props`
- Live CLI `python -m deepr.cli.main capacity smoke-text --backend llama_cpp --confirm --json`:
  - Run 1 (default GPU check while free VRAM momentarily available): `returncode: 0`, `receipt_id: "6c260721bde746e1"`, `outcome: "passed"`, `checks: {"structured_json_valid": true, "source_bound_positive": true}`, `elapsed_seconds: 14.317`, `cost_usd: 0.0`, `cost_authority: "owned_local_zero_dollar"`
  - Run 2 (`--allow-busy-gpu` for `-ngl 0` CPU-only check): `returncode: 0`, `receipt_id: "ab50f203fb874dc3"`, `outcome: "passed"`, `elapsed_seconds: 14.99`, `cost_usd: 0.0`
- Direct `LlamaCppBackend` async completion + cancellation test:
  - Strict JSON completion returned `{"status":"ok"}` (`11` prompt tokens, `6` completion tokens, `3.25 tok/s`, receipt `deepr-llama-cpp-run-v1`, `slot_released: true`, `cost_usd: 0.0`)
  - Task cancellation mid-generation settled cleanly (`cancelled_cleanly: true`, `unsettled_cancellation: false`)
  - `CostLedger` recorded `6` `local_llama_cpp` events with `total_cost_usd: 0.0`

## 4. Real Nemalo 0.5.1 Handoff, Memory Lifecycle, and Fail-Closed Previews (#478, #476, #479, #480, #481)

- Created a real synthetic EPUB, initialized an isolated Nemalo 0.5.1 library (`library:0308056f85fb2b47b429e014912e1b17`), imported the EPUB (`asset_id: "sha256:e919044d0209ffb3c5532bf35ed3ef84d5ecb529bb8006dff6f7ae1dc2ddfff1"`, `identities: [{"role": "edition", "id": "isbn:9780000000002"}]`), and exported `nemalo content read --evidence --json` (`nemalo-evidence/1`, `nemaloevidence2:...`).
- `deepr expert retain-nemalo "Nemalo Live Spec" --from-json <evidence-json> --json`:
  - `schema_version: "deepr-nemalo-handoff-v1"`, `cost_usd: 0.0`, `was_new_entry: true`, `corpus_sha256: "e0ae626d856cb4d4e5d9a733d8948a5db64d22412d32416eb2c7bef8461b3118"`
  - Preserved `same_work_dedup_key: "nemalo-work:isbn:9780000000002"`, `representation: "epub-text/2"`, `extractor: "nemalo.epub.text/2"`, and `byte_status: "not_revalidated"`
- `deepr expert memory-status "Nemalo Live Spec" --json`:
  - `schema_version: "deepr-memory-lifecycle-v1"`, `read_only: true`, `cost_usd: 0.0`, `writes_canonical_state: false`
  - Accurately distinguished `retained_corpus` (`status: "present"`, `source_count: 1`, `verified_bytes: 124`) from `study_coverage` (`status: "missing"`), `draft_brief` (`status: "missing"`), `evidence_graph` (`is_canonical_tkg: false`, `status: "missing"`), and `canonical_tkg` (`is_canonical_tkg: true`, `status: "empty"`, `active_beliefs: 0`)
- `deepr expert profile "Nemalo Live Spec" --preview --json` (`deepr-identity-stage-v1`):
  - Correctly refused premature identity reflection (`milestone_eligible: false`, `milestone_state: "ineligible_incomplete_research"`) while keeping `$0.00` preview explicit
- `deepr expert portrait "Nemalo Live Spec" --preview --json` (`deepr-portrait-readiness-v1`):
  - Correctly refused generation when no image backend or qualified card is present (`eligible: false`, `cost_scope: "blocked"`, `estimated_cost_usd: 0.0`)
- `deepr fleet campaign-status ... --json` (`deepr-campaign-receipt-v1`):
  - Reported `read_only: true`, `launches_workers: false`, `cost_usd: 0.0`, `counts_by_status: {"profile_only": 1}`, `publication_eligible: false`

## 5. Integration Defenses Found and Fixed During Live Validation

1. Real `nemalo 0.5.1` CLI JSON wraps evidence in a `{"schema_version": 1, "command": "content", "action": "read", "status": "ok", "data": {...}}` envelope and stores identifiers as `identities: [{"role": "edition", "id": "isbn:..."}]`. Updated `src/deepr/experts/nemalo_handoff.py` (`_unwrap_cli_envelope`, `_identity_pair`) with regression coverage in `tests/unit/test_experts/test_nemalo_handoff.py`.
2. `httpx` transport failures and malformed JSON responses inside `LlamaCppBackend._post_completion` now map to `LlamaCppAdmissionError` so `complete()` records `$0.00` failed `CostLedger` events and `deepr-llama-cpp-run-v1` receipts uniformly (`tests/unit/test_backends/test_llama_cpp_backend.py`).
3. Extracted shared `_parse_xml_bytes` in `src/deepr/experts/scholarly_resolver.py` so both Europe PMC OA full-text XML and arXiv Atom XML reject `<!DOCTYPE` and `<!ENTITY` declarations prior to parsing (`tests/unit/test_experts/test_scholarly_acquisition_468.py`).
