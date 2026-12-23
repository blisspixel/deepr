# Incremental Study, Append-Stable Packing, and Card Pass (#453)

## Motivation and First-Check Evidence

Re-reading an entire expert corpus on every source addition or replacement scales cost with the full corpus instead of the change. Before implementation, the local $0 First Check measured the existing working set and a live 5-chunk trial on local `qwen3.8:27b`:

- Corpus scale on disk (`experts_root`, 26 studied experts): historical saved studies had median `1.0` chunk (`max = 12` on `python_code_quality` at `1110.6s`; 3-4 chunk studies elapsed `1391.6s` to `1810.9s`), while re-chunking all 26 active corpora under today's `14,000`-character local tier (`400,000`-character cap) puts `26/26` at `>= 5` chunks (median `28.5`, mean `26.5`, max `35`).
- Live 5-chunk timing (`~60KB` synthetic fixture, `contention` lens on local `qwen3.8:27b`): `46.90s` across 5 chunks (`json_ok=True` on `5/5`, prompt tokens `3033-3446`, completion tokens `616-1116`), projecting `~375.2s` (`6.3 min`) for 8 default lenses at 5 chunks and over 35 minutes at the median 28.5-chunk local corpus.
- Packing boundary shift after inserting one early-sorting source (`alpha-override`): under `sorted_greedy` `(origin_key, sha256)` packing, `0/6` chunk material identities remained unchanged (`100%` invalidation). Under `append_stable` `(added_at, sha256)` ordering, `4/5` chunks remained byte-identical (only the tail chunk changed).

## Contract Design

### 1. Append-Stable Packing vs Explicit Repack (`corpus_store.py`)
- `CorpusStore.load_study_material(..., packing="sorted_greedy")` and `iter_study_chunks(..., packing="sorted_greedy")` preserve the existing default sorting `(origin_key, sha256)` for full parity with existing callers and `--repack` runs.
- When `packing="append_stable"`, active sources are ordered deterministically by `(added_at, sha256)` before greedy chunk accumulation (`14,000` chars per chunk). Appending a new source never shifts earlier chunk boundaries; only the chunk receiving the addition or a replacement chunk receives a new material hash.
- Full repacking across sources remains explicitly available via `--repack` (or `packing="sorted_greedy"`).

### 2. Per-Chunk Incremental Reuse (`study_checkpoint.py`)
- Existing `deepr-study-chunks-v1` manifest validation stays intact for exact same-run crash recovery.
- Alongside exact-manifest resume, `StudyCheckpoint` persists content-addressed incremental records in `by_key/<key>.json` under `deepr-study-chunk-cache-v2`.
- Each per-chunk cache key binds strictly:
  - `lens`: lens key
  - `lens_prompt_sha256`: SHA-256 of the exact `StudyLens.prompt` + `output_field` + `max_output_tokens`
  - `chunk_material_sha256`: SHA-256 of ordered `material_identity(chunk)` (`source_sha256`, `text_sha256`, `chars`, `origin`, `title`, `publisher`)
  - `model_digest`: attested 64-hex local model digest (missing/non-hex digest fails closed and disables incremental cache reuse)
- Every cached file is checked at load time against exact schema keys, `response_sha256`, `response_items(response, output_field)`, finite duration bounds, and symlink exclusion. Any mismatch drops the single cached entry cleanly without poisoning other chunks.
- Changing model digest, lens prompt text, `max_output_tokens`, chunk contents, or passing `--full-restudy` (or `--rebuild`) forces re-reading the affected chunks. On an unchanged corpus with matching model digest and valid cache, `run_study` executes `0` model calls and preserves byte-identical `finding_id` values.

### 3. Observability and Accounting (`study_contracts.py`, `ollama_backend.py`)
- `LensOutcome` records additive `chunks_reused: int = 0` and `chunks_read: int = 0` fields (defaulting to `0` when absent in legacy JSON).
- `NativeOllamaInvestigationBackend` exposes `prompt_eval_cached_count` alongside `prompt_eval_count`, `eval_count`, and `load_duration` on `usage` / attempt metadata when returned by Ollama so cache hit economics are measurable.
- `StudyResult.limitations` states how many chunks were reused vs newly read.

### 4. Card Pass and Cross-Source Synthesis (`card_pass.py`)
- When enabled via `--card-pass`, `deepr expert study` maintains one cached `SourceCard` per active source via `run_card_pass(...)` (reusing unchanged SHA-256 cards, generating only missing/new ones).
- `run_cross_source_card_pass(...)` issues one bounded synthesis call across active `SourceCard`s to surface cross-source contention/synthesis findings across chunk boundaries (`lens="contention"` / `lens="change"`), then grounds every returned anchor against retained bytes in `CorpusStore` before admitting them as proposals into `StudyResult`.
- Cards route cross-document comparison; retained bytes remain canonical for anchor verification. Hosts and operators own when restudy or repack runs.
