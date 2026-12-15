# Multi-Speaker Attribution, Local Ollama Native Chat, and Grounding Context Validation (2026-12-14)

This record extends [held-out-attribution-2026-12-14.md](held-out-attribution-2026-12-14.md)
on #315 to longer multi-speaker transcripts with explicit inter-speaker
disagreements, conditional operational rules, session locators, and unrecorded
future sessions, using owned local Ollama capacity at `$0.00` API cost
(`ollama 0.40.21`, persistent `disable_ollama_cloud: true`, RTX 4090 24 GB,
model `qwen3.6:27b`, digest `a50eda8ed977`).

## 1. Local Ollama `/v1/chat/completions` Defect Found Live and Fixed

When Arm B (`deepr expert absorb --file ... --local --check-grounding`) ran on
`qwen3.6:27b`, `ollama_chat_client()` hit Ollama's OpenAI-compatible
`/v1/chat/completions` endpoint. Live inspection (`ollama ps` and a direct probe)
proved two defects in Ollama `0.40.21`'s `/v1` layer:

1. `/v1/chat/completions` ignored `options.num_ctx`, reloading `qwen3.6:27b` at
   its 262,144-token default context (`35 GB`, `37%/63% CPU/GPU` spill, `2%` GPU
   utilization) and stalling `arm_b_absorb` for over 23 minutes on an 890-byte
   transcript.
2. `/v1/chat/completions` ignored `think: false`, returning `content: ""` while
   spending the entire token budget on hidden `reasoning`.

Routing `ollama_chat_client().chat.completions.create(...)` through Ollama's
native `/api/chat` endpoint (`src/deepr/backends/local_native_chat.py`, sharing
the exact loopback cloud-disable request guard, `options.num_ctx=16384`, and
`think=False` by default) resolved both: `qwen3.6:27b` ran at `100% GPU`
(`17 GB`, `16384` context), and `absorb --local --check-grounding` completed in
`21s-44s` at `$0.00`.

## 2. Three Multi-Speaker Worlds (All at `$0.00`)

| World | Exposure | Arm A (`retain --kind transcript` -> `build` -> `consult`) | Arm B (`absorb --file --local --check-grounding` -> `consult`) | Arm C (Fresh Reader) |
|---|---|---|---|---|
| **Alder (`Workshop W11`)** (`890` bytes, SHA-256 `386ac4f64bec`) | Initial multi-speaker world (later exposed for grounding fix) | **Pass (4/4):** Nadia `[04:12]` + `Workshop W11`, Kenji `[11:45]` disagreement & 25% cap, Priya `[19:30]` conductivity override, clean W12 abstention (`28s` consult) | **Before grounding fix:** absorbed 4/4, preserved all 3 speakers/timestamps/locator, but dropped Kenji's explicit disagreement (consult claimed no disagreement recorded). **After prompt edit (v2):** 3/5 false grounding refutations because `_check_grounding` sent only narrow snippets. **After source-passage grounding fix (v3):** 4/5 absorbed (`21.6s`), 1 legitimate refutation of over-generalized personal recommendation, consult preserved Nadia/Kenji conflict, Priya's linked actions, and W12 abstention | **Pass (4/4)** (`7.3s`) |
| **Bramble (`Panel P14`)** (`869` bytes, SHA-256 `07c94c17e117`) | Held-out multi-speaker world | **Pass (4/4):** Elena `[03:40]` + `Panel P14`, Mateo `[09:15]` disagreement (`94%` reserve / `95%` cap), Samira `[16:50]` `59.3 Hz` load shed, clean P15 abstention (`34.2s` consult) | **Before source-passage grounding fix:** 3/5 absorbed (`25.0s`), preserved Elena/Mateo/Samira timestamps and P15 abstention, while 2 Chair claims were falsely refuted because snippets lacked session header and pronoun antecedent (`"which"`) | **Pass (4/4)** (`5.9s`) |
| **Cedar (`Session S19`)** (`824` bytes, SHA-256 `2961e07d0875`) | Fresh unexposed held-out world after source-passage grounding fix | Not rerun (Arm A already 100% on Alder and Bramble) | **Partial (2/4 speakers absorbed, `22.0s`):** Tariq `[12:10]` cold-soak test and Mei `[18:40]` chip-detector shutdown absorbed with exact `Session S19` locator; Clara `[05:20]` and Tariq's recommendation were legitimately refused by the fresh-context grounding checker because the extractor flattened attributed speaker recommendations into bare domain facts despite active disagreement and deferred sign-off | **Pass (4/4)** (`6.3s`) |

## 3. Grounding-Context Fix and Structural Finding

1. **Real defect fixed in `ReportAbsorber._check_grounding()`:**
   `_check_grounding()` previously passed only the extractor's narrow
   self-supplied `cand.evidence` quote string to the fresh-context checker, never
   the real source passage. That caused systematic false refutations whenever an
   atomic claim resolved a pronoun (`"which"` -> `"Panel P15"`) or referenced
   session headers or multi-clause context. `build_grounding_evidence_context()`
   (`src/deepr/experts/report_absorber_candidates.py`) now supplies the bounded
   real source passage (`max_source_chars=4000`, retaining header + matched
   quote window) alongside attribution and quotes.
2. **Honest architectural boundary between Arm A and Arm B:**
   Even with source-passage grounding, `absorb --file` (Arm B) is designed to
   promote settled standalone domain facts (`BeliefStore`), so a calibrated
   grounding checker rightly refuses to promote contested personal speaker
   proposals into bare domain truths when speakers disagree and sign-off is
   deferred. Retaining the transcript (`retain --kind transcript` -> `build` ->
   `consult`, Arm A) preserves verbatim anchored excerpts, explicit
   `unresolved_dissent`, and `unknown` deferrals and achieved 100% fidelity on
   all tested multi-speaker worlds.

## 4. Remaining Open Limits on #315

- Upstream Distillr media identity recovery (mapping local section reads back to
  original video/audio identity without a sidecar) remains an upstream contract
  boundary rather than something Deepr can infer locally.
- Producer verification-limit preservation (`AbsorbedFinding.verification` and
  `AbsorbedFinding.lineage` in `src/deepr/experts/skills/knowledge_absorber.py`)
  is now implemented and offline-tested across all six handoff cases (numeric-only
  clean checks, warning-mode unsupported claims, omitted prose checker, missing
  receipts, mismatched artifact digest, and path/count-only metadata).
