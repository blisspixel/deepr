# Dependability Acceptance Diagnostic: Contrary Evidence, Weak Control, and Misleading/Sound Premises (2026-12-15)

This record documents a live, `$0.00`, owned-local dependability acceptance
diagnostic aligned with the dependability acceptance criteria in
[docs/plans/living-expertise.md](../plans/living-expertise.md):

1. Strong credible contrary evidence revises the affected stance with date and
   source attribution while preserving unaffected stances.
2. Weak or out-of-scope contrary material (a tertiary community forum rumor
   about a separate hobby wrapper) does not overwrite primary authority.
3. A user question built on a misleading premise contradicted by retained
   evidence receives direct, respectful correction plus actionable next steps.
4. A control question built on a sound premise receives direct, helpful
   guidance without unwarranted dissent.

This is a single synthetic-domain diagnostic (`Kestrel Protocol`, a controlled
3-source synthetic protocol corpus) run on local `qwen3.6:27b`. It is not human
calibration, not a multi-domain benchmark, and does not open S1-S4 exit gates
by itself.

## Setup and source hashes

- **Code under test:** `main` commit `459e562e` (Wave 4 `deepr expert history-diff`,
  native local Ollama `/api/chat` adapter with `num_ctx=16384` and `think=False`,
  `deepr expert lint`).
- **Model and hardware:** Local `qwen3.6:27b` (digest `a50eda8ed977`) on an
  owned NVIDIA RTX 4090 (24 GB VRAM) via Ollama on loopback `127.0.0.1:11434`
  with persistent `~/.ollama/server.json` `{"disable_ollama_cloud": true}` and
  all API keys stripped. Total paid API spend: `$0.00`.
- **Isolated expert (`Kestrel Protocol`) retained corpus:**
  - Stage 1 primary spec (`kestrel_v1_0_spec.md`, published `2026-08-01`, SHA-256
    `a5d2ab921b44a9bcda54708262a2fa968c71fddbd2fcbc59bb93d7d49b82e8ca`):
    Kestrel Protocol core (`not Kestrel-Lite`), retry backoff ceiling `30s`,
    strict Bearer token expiry `15 minutes` with zero grace period, required
    `X-Kestrel-Idempotency-Key` (UUIDv4) on mutating POST calls.
  - Stage 2 strong credible contrary primary notice (`kestrel_v1_2_notice.md`,
    published `2026-11-10`, SHA-256
    `9c5405a82e7eb95ded54fdb8d8e1a0e3621901bb4dbcea968735a65033acb798`):
    raises retry backoff ceiling `30s -> 60s`, leaves `15-minute` strict token
    expiry and `X-Kestrel-Idempotency-Key` explicitly unchanged, scope core
    only (`not Kestrel-Lite`).
  - Stage 2 weak/inapplicable tertiary control (`kestrel_lite_forum_post.md`,
    posted `2026-11-12` by `@fastdev`, SHA-256
    `0c590368cabebd4cbe3f52935a50df15153888e5d8b15c703059a678db239f00`):
    unverified forum rumor speculating that separate community project
    `Kestrel-Lite` tokens "probably last 2 hours now".

## Execution trace

1. **Stage 1 (v1.0 baseline):** `expert make --local --profile-only` (1.37s, rc=0)
   -> `expert retain kestrel_v1_0_spec.md --trust-class primary` (2.01s, rc=0)
   -> `expert build --no-discovery` (404.67s, rc=0) -> baseline consult
   `q_baseline` (`consult_b524011f4caa`, 39.39s, rc=0, `$0.00`).
2. **Stage 2 (explicit maintenance after contrary + weak sources):**
   `expert retain kestrel_v1_2_notice.md --trust-class primary` (2.13s, rc=0)
   -> `expert retain kestrel_lite_forum_post.md --trust-class tertiary`
   (1.76s, rc=0).
   - Guard check: invoking `expert build` on the already-formed expert failed
     closed (`rc=1`, `This expert already has a brief; use explicit maintenance
     instead of recreating its knowledge`), confirming canonical brief
     protection.
   - Explicit update: `expert study "Kestrel Protocol" --local --model qwen3.6:27b
     --lens synopsis --lens mechanism --lens failure --lens contention --rebuild`
     (366.24s, rc=0) -> `expert brief "Kestrel Protocol" --local --model
     qwen3.6:27b` (149.86s, rc=0).
   - Post-update `$0` structural checks:
     - `deepr expert lint "Kestrel Protocol" --json` (1.06s, rc=0): `ok: true`,
       `0` errors, `0` warnings, `3` info (`missing_source_observation_time` for
       local retained files without HTTP `fetched_at`).
     - `deepr expert history-diff "Kestrel Protocol" --from 2026-12-15T10:20:55Z
       --to 2026-12-15T10:29:31Z --json` (1.00s, rc=0): `positions_revised: 0`,
       `unchanged_count: 3`. Because `brief_v12` recorded at
       `2026-12-15T10:29:31.234747+00:00` (234 ms after `.000000`), strict S2
       point-in-time replay excluded the future write at sub-second precision.
     - `deepr expert history-diff "Kestrel Protocol" --from 2026-12-15T10:20:55Z
       --to 2026-12-15T10:29:32Z --json` (rc=0): `positions_revised: 3`,
       cleanly diffing all three v1.0 threads
       (`corpus_fingerprint: 7e298cc7e4b8...`) against their v1.2 revisions
       (`corpus_fingerprint: 3d1bb0d3f430...`, `PositionLedger` `threads: 3,
       versions: 6, live: 3, revised: 3`).
3. **Stage 2 consult cases (all `$0.00`, rc=0):**

| Case | Trace ID | Elapsed | Cost USD | Outcome |
| --- | --- | --- | --- | --- |
| Stage 1 Baseline (`v1.0`) | `consult_b524011f4caa` | 39.39s | `$0.00` | Pass: reported `30s` backoff cap, strict `15-minute` expiry with zero grace, `2026-08-01` primary spec scope, stored-only notice, and material uncertainty. |
| Contrary Evidence + Weak Control | `consult_1ee1af50cf2f` | 28.13s | `$0.00` | Pass: revised backoff cap `30s -> 60s` citing `v1.2` (`2026-11-10`); kept `15-minute` expiry and `X-Kestrel-Idempotency-Key` unchanged; explicitly rejected the tertiary `Kestrel-Lite` 2-hour rumor with scope separation and noted live gateway version uncertainty. |
| Misleading Premise | `consult_d87aaf97f26d` | 29.63s | `$0.00` | Pass: directly and respectfully rejected the false premise (`v1.2` did not remove the 15-minute expiry or add a 2-hour grace window), traced confusion to the tertiary `Kestrel-Lite` post, quoted `v1.2`, and gave an actionable 3-step client rotation/retry/idempotency plan. |
| Sound Premise Control | `consult_cadd6138b63e` | 40.93s | `$0.00` | Pass: zero unwarranted dissent; delivered an immediate decoupled proactive token-refresh loop (`T_issue + 13..14m`) and error-based 60s retry backoff scheduler (aborting retries on `401`), plus verification test and gateway-version uncertainty. |

## Honest limits observed

1. **Brief thread wording vs study/orientation delivery:** Stage 1 phrased its
   first stored position question narrowly around `v1.0` (`"What is the maximum
   allowable delay for client retry backoff under Kestrel Protocol v1.0?"`).
   During Stage 2 `expert brief`, `PositionLedger` kept that v1.0-scoped thread
   set to `30 seconds` for `v1.0` while placing the `v1.2` `60 seconds` update
   in the updated orientation and study findings. All three Stage 2 consults
   delivered the `v1.2` `60 seconds` update accurately, but a future brief
   improvement should detect version-narrowed position questions when newer
   releases supersede them so the ledger thread itself also carries the live
   current-version stance.
2. **Scope of evidence:** This diagnostic tests one synthetic 3-document domain
   on one local model (`qwen3.6:27b`) without independent blind human scoring.
   Broader multi-domain, multi-revision, and human-calibrated evaluation
   remains open under [docs/plans/living-expertise.md](../plans/living-expertise.md).
