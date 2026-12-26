# Local Qwen4-35B-A3B Specialist Validation (2026-12-25)

Date: 2026-12-25 (UTC run completed 2026-12-26T06:45Z)
Host environment: Windows workstation (`NVIDIA GeForce RTX 4090`, `25,757,220,864` bytes total VRAM), Python `3.15.3`, local `llama-server` (`<runtime-root>/llama-server.exe`) serving a 2-shard split GGUF (`<local-models>/Qwen4-35B-A3B-GGUF/UD-IQ4_XS/Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf`) at `n_ctx=16384`.
Total metered API spend: `$0.00` (`DEEPR_MAX_COST_PER_MONTH=0`, `DEEPR_MAX_COST_PER_JOB=0`, provider keys stripped, `10` ledger events recorded, `total_cost_usd: 0.0`).

This validation record documents one attended `$0.00` hardware run of `deepr`'s pinned single-model `llama.cpp` backend and end-to-end specialist lifecycle against an isolated workspace.

## 1. Pinned 2-Shard Admission & Fail-Closed Preflight

- Launch receipt bound loopback endpoint, live local `llama-server` PID, executable SHA-256 prefix (`8f3d4c007ce18d85`), and both split GGUF shards (`20,516,282,464` bytes sha256 prefix `9ac1d6d207656af4` and `11,520,258,240` bytes sha256 prefix `419b93856e79a6f2`), alias `Qwen4-35B-A3B-UD-IQ4_XS`, quantization `UD-IQ4_XS` (`4.25 bpw`, `n_ctx=16384`).
- An initial attempt without `--alias Qwen4-35B-A3B-UD-IQ4_XS` failed closed at admission with receipt `a478486263aa46e3` (`Server loaded model '<redacted-path>' does not match pinned 'Qwen4-35B-A3B-UD-IQ4_XS'`), verifying both model-ID pinning and host-path scrubbing in emitted receipts.

## 2. Capacity Readiness Transition & Smoke Exercise

- `deepr capacity readiness --json` (before smoke): `primary_backend = "llama_cpp"`, `text.state = "loadable"`, `llama_cpp.smoke.outcome = "not_tested"`, GPU peak utilization `4.0%`, `vram_free_bytes = 3,082,813,440` while model weights remained resident.
- `deepr capacity smoke-text --backend llama_cpp --confirm --json`:
  - `receipt_id`: `50098eddadd14e28`
  - `outcome`: `passed` (`elapsed_seconds: 26.211`)
  - `checks`: `structured_json_valid: true`, `source_bound_positive: true`, `cancellation_settled: true`
  - `response_sha256`: `f5104dd90dc8d475cc95c050a0b6710a7f994eec38a6e13b0bc29b3baf88d77d`
  - `cost_usd`: `0.0` (`cost_authority: "owned_local_zero_dollar"`)
- `deepr capacity readiness --json` (after smoke): `text.state` transitioned from `loadable` to `exercised` (`smoke.tested = true`, `smoke.stale = false`, `cloud_admission = "pinned_loopback_receipt"`).

## 3. Product Defect Surfaced & Fixed During Live Run

- During initial brief synthesis passes (`max_tokens=4096`, then `max_tokens=8192`), study lenses emitted JSON items carrying model-authored `"id"` slug keys (such as `"id": "idempotency_key_as_dedup_gate"`). `render_payload_fields` in `src/deepr/experts/brief_selection.py` omitted `"name"`, `"title"`, and `"thread"`, but rendered `"id"` as a competing `id: ...` line directly below Deepr's authoritative `<lens>-<16hex>` `finding_id`.
- `Qwen4-35B-A3B` copied those slug strings into `positions[].supported_by`, causing `assemble_brief()` to drop unverified IDs cleanly (fail-closed) and reject the brief before forming the evidence graph.
- Fix applied in `src/deepr/experts/brief_selection.py` (`render_payload_fields` now excludes `"id"`, `"finding_id"`, and `"item_id"` case-insensitively) and `src/deepr/experts/brief.py` (clarified the leading `<lens>-<hex>` ID instruction in `_render_brief_prompt`), backed by regression unit test `test_render_finding_omits_competing_payload_id_fields`.

## 4. End-to-End Specialist Lifecycle Results

On an isolated specialist (`Qwen4 Protocol Specialist`, `3` retained corpus entries totaling `3,050` bytes with one private origin `project-a://legacy/notes` containing marker `INTERNAL_PROJECT_A_ONLY`):

| Stage | Command / Seam | Observed Result |
|---|---|---|
| Local formation | `form_expert(..., discover=False)` via `LlamaCppBackend` | `status: "research_complete"`, `stage: "review"`, `4` model calls in `83.26s`, `$0.00` |
| Study & brief grounding | `EvidenceGraph` | `20` findings, `6` positions, `48` edges, `unsupported_positions: 0`, `is_formed: true` |
| Memory separation | `deepr expert memory-status "Qwen4 Protocol Specialist" --json` | `retained_corpus`: `3` sources (`3,050` bytes); `evidence_graph` (`is_canonical_tkg: false`): `29` nodes / `48` edges; `canonical_tkg` (`is_canonical_tkg: true`): `1` active, `1` archived, `1` typed `contradicts` edge across `3` events and `3` mutation audits; `derived_wiki`: `knowledge/INDEX.md` (`is_canonical_authority: false`) |
| Discovery | `deepr expert discover "idempotency protocol retry" --json` | `match_status: "matched"`, `match_count: 1`, matched `Qwen4 Protocol Specialist` |
| Scoped handoff | `deepr expert brief-handoff "Qwen4 Protocol Specialist" --project-id project-b --authorize-scope ... --json` | `abstained: false`, `request_digest: "c68055e7b24c9934"`, `permitted_source_count: 2`, `excluded_out_of_scope_or_private: 1`, `study_binding: "matched"`, `claims_count: 3`, `private_marker_leaked: false` |
| Bounded consult | `LlamaCppBackend.complete` on scoped payload (`JSON`) | `request_id: "14b80e9f045548a4b4019b7ac6a4b59b"`, `3,991` in -> `570` out tokens in `5.2452s` (`135.77` tok/s), `slot_released: true`, cited `https://spec.protocol.example/v2.4`, `cost_usd: 0.0` |
| Spend ledger | `CostLedger.get_events()` | `10` events (`providers: ["local", "local_llama_cpp"]`), `total_cost_usd: 0.0` |

## 5. Teardown & Hygiene

- `llama-server` process terminated cleanly after validation, and temporary isolated state under `.agent/qwen4-validation` was removed cleanly.
