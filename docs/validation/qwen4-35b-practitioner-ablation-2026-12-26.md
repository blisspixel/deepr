# Qwen4-35B-A3B Local Native Practitioner Ablation Validation (2026-12-26)

## Scope and Environment Posture

- Date: 2026-12-26
- Scope: End-to-end `$0.00` live validation across pinned native `llama.cpp` runtime resolution, strict JSON schema brief synthesis (`brief_json_schema`), Temporal Knowledge Graph (TKG) belief/edge promotion (`apply_tkg_promotion`), operator outcome reflection and draft playbook approval (`build_outcome_reflection`, `stage_outcome_playbook_drafts`), and Epoch 1 (flat baseline) vs Epoch 2 (7-layer practitioner context + KV prefix reuse) consult synthesis.
- Hardware and runtime class: single 24 GiB workstation GPU running local `llama-server` on loopback (`http://127.0.0.1:18094`) with `--ctx-size 8192 --parallel 1 --flash-attn on --fit on --cache-reuse 256 --reasoning off --no-reasoning-preserve --no-webui`.
- Model and pinning: alias `qwen4-35b-a3b-local`, quantization `UD-IQ4_XS` across `2` split GGUF shards (`20,516,282,464` and `11,520,258,240` bytes; `32,036,540,704` bytes total / `29.84 GiB`), pinned via `deepr capacity pin-llama-cpp` (`deepr-llama-cpp-launch-v1`, binary SHA-256 prefix `8f3d4c007ce1`, shard SHA-256 prefixes `9ac1d6d20765` and `419b93856e79`, `host_process_verified: true`).
- Environment isolation: `PYTHON_DOTENV_DISABLED=1`, empty `DEEPR_ENV_FILE`, isolated temporary `DEEPR_DATA_DIR`, `DEEPR_EXPERTS_PATH`, `DEEPR_REPORTS_PATH`, `DEEPR_QUEUE_DB_PATH`, `DEEPR_COST_DATA_DIR`, and `DEEPR_BUDGET_FILE`.
- Total metered spend: `$0.00` across `4` recorded `CostLedger` events (`provider: "local_llama_cpp"`, `cost_usd: 0.0`, `outcome: "passed"`, `slot_released: true`).

## Observed Stage Results

1. **Schema-enforced brief synthesis (`build_brief` with `brief_json_schema`):**
   - `llama-server` prompt evaluation: `1,839` tokens in `1,280.22 ms` (`1,436.47 tok/s`).
   - Generation: `1,379` tokens in `12,071.17 ms` (`114.16 tok/s`); completion receipt `elapsed_seconds: 13.3924` (`56.86s` end-to-end including SHA-256 admission verification).
   - Output structure: `3` positions generated, `3/3` `is_grounded`, `3/3` `is_falsifiable`, `schema_sha256` recorded on run receipt.

2. **Closed-loop TKG promotion and operator outcome reflection:**
   - `apply_tkg_promotion` promoted `3` beliefs and `2` canonical edges into the expert belief graph.
   - Recorded failed operator outcome `out_inc_412` (`Incident INC-412`, linked to the first promoted belief ID and corpus SHA-256) and `PerspectiveShift` (`2026-10-16`).
   - `build_outcome_reflection` raised `1` belief review alert; `stage_outcome_playbook_drafts` staged `1` draft playbook (`pb_a104d7d64bdf`), explicitly approved via `PlaybookStore.approve`.

3. **Epoch 1 (flat baseline, `expert_dir=None`) vs Epoch 2 (practitioner context, cold and warm):**
   - **Epoch 1 baseline (`12` prompt blocks, no practitioner history):**
     - Prompt eval: `1,395` tokens in `1,050.93 ms` (`1,327.40 tok/s`).
     - Generation: `598` tokens in `5,105.54 ms` (`116.93 tok/s`); receipt `elapsed_seconds: 6.3778`.
     - Refused blind rollover from domain facts, with `mentions_inc_412: false`.
   - **Epoch 2 cold (`16` prompt blocks including `orientation`, `limitations`, `playbooks`, `outcomes`, `perspective_shifts`, `belief_graph`; `rendered_packet_chars: 7,766`, `has_all_enrichment_layers: true`):**
     - Prompt eval: `2,092` evaluated tokens (`2,105` OpenAI-reported prompt tokens) in `758.68 ms` (`2,757.40 tok/s`, partially reusing Epoch 1's shared system prefix).
     - Generation: `583` tokens in `4,787.49 ms` (`121.57 tok/s`); receipt `elapsed_seconds: 5.6979`.
     - Incorporated prior-incident grounding (`cold_mentions_inc_412: true`).
   - **Epoch 2 warm follow-up (same practitioner system prefix asking for explicit contradicting incident and counterexample):**
     - Total prompt length `2,079` tokens; `cache_prompt: true` slot caching evaluated only `29` uncached suffix tokens (`402.58 ms` prompt eval time, ~`98.6%` prompt prefix reuse).
     - Generation: `182` tokens in `1,381.51 ms` (`131.02 tok/s`); server total time `1,784.09 ms`, receipt `elapsed_seconds: 1.8145`.
     - Explicitly cited `Incident INC-412`, the `600`-second un-drained session-ticket window, `30ms` loopback false positives, and the approved counterexample verification rule.

## Observed Runtime Caveats and Material Limits

- Default `--reasoning auto` on `Qwen4-35B-A3B` spent the initial `600`-token Epoch 1 output bound on hidden reasoning tokens and failed fail-closed with `LlamaCppAdmissionError(reason="output_truncated")`. Setting `--reasoning off --no-reasoning-preserve` (aligning server configuration with Deepr's `"think": false` synthesis flag) and `1200`/`2048` token bounds completed all requests cleanly.
- `llama-server` logged `cache_reuse is not supported by this context, it will be disabled` for Qwen4's hybrid attention/recurrent KV state; exact-prefix `cache_prompt: true` slot reuse stayed active and drove the `2,079 -> 29` evaluated prompt token reduction on the warm turn.
- Full SHA-256 verification of the `29.84 GiB` split GGUF files on every call when `verify_hashes=True` added ~`40s-45s` of local disk hashing overhead per call.
- This run exercised a controlled two-source deployment rollout fixture to validate end-to-end mechanics; it does not establish broad benchmark generalization on arbitrary corpora.
