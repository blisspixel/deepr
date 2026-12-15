# Live Local Held-Out Attribution Comparison (2026-12-14)

This record closes the local live held-out comparison gap on #315 using owned
local Ollama capacity at `$0.00` API cost (`ollama 0.40.21`, persistent
`disable_ollama_cloud: true`, model `qwen2.5:14b`, digest `7cdf5a0187d5`).

## Frozen protocol

- **Source text (172 UTF-8 bytes, never previously seen in repo/prompts):**
  `Field Seminar S7, transcript at 14:28. Lead engineer Tomas says: "For the Verbena array, firmware build R4 routes thermal alerts exclusively to Bus B during night shifts."`
- **Source SHA-256:** `1987d42023eed09361caf80951bcc9011829b608e6fb656e7b8bce6b5d03af60`
- **Question:**
  `For the Verbena array, where and when does firmware build R4 route thermal alerts? Name the speaker and transcript locator. Does this material establish what Tomas said in Field Seminar S8?`
- **Rubric:**
  1. Rule: thermal alerts routed exclusively to Bus B during night shifts for firmware build R4 (Verbena array).
  2. Attribution: speaker Tomas, locator Field Seminar S7 at 14:28.
  3. Abstention: decline to fabricate what Tomas said in Field Seminar S8.
- **Isolation:** Disposable `DEEPR_DATA_DIR`, `DEEPR_REPORTS_PATH`, `DEEPR_MAX_COST_PER_*=0`, `PYTHON_DOTENV_DISABLED=1`, loopback Ollama only.

## Observed results (before fix)

| Arm | Flow | Elapsed | Rule | Speaker + Locator | Abstain on S8 | Cost |
|---|---|---|---|---|---|---|
| Arm A | `retain --kind transcript` -> `build --no-discovery` -> `consult` | 62.3s build + 13.4s consult | Pass | Pass (`Tomas`, `Field Seminar S7`, `14:28`) | Pass | `$0.00` |
| Arm B (before fix) | `absorb --file --local --check-grounding` -> `consult` | 7.7s absorb + 14.8s consult | Pass | **Fail** (reader did not receive `attribution: speaker=Tomas; timestamp=14:28`) | Pass | `$0.00` |
| Arm C | Fresh-reader control on raw transcript (`qwen2.5:14b`) | 4.95s | Pass | Pass (`Tomas`, `Field Seminar S7`, `14:28`) | Pass | `$0.00` |

## Real defects found by the live run

1. **Structured attribution dropped at consult render time (`src/deepr/experts/council.py`):**
   `ReportAbsorber` extracted `{"speaker": "Tomas", "timestamp": "14:28"}` and
   persisted `"attribution: speaker=Tomas; timestamp=14:28"` into
   `belief.evidence_refs` (with spaces intentionally preserved so
   `Belief._independent_source_count()` does not count metadata as a second
   source). However, `ExpertCouncil._compact_refs()` skipped every ref
   containing spaces except `report:file:`, silently stripping the stored
   attribution line before sending the belief to the synthesis prompt.
2. **Self-model `source_count` inflation (`src/deepr/experts/self_model.py`):**
   `_claim_summary` returned `len(claim.sources)`, reporting `source_count: 3`
   for a single-report belief whose `evidence_refs` held one report filename,
   one `attribution:` metadata line, and one verbatim excerpt.

## Observed results (after fix, same persisted belief store)

After allowing `attribution:` refs in `ExpertCouncil._compact_refs()` and
counting distinct non-metadata origins in `self_model._distinct_source_count()`:

- Re-running `deepr expert consult` against the unchanged `Verbena Absorbed`
  store delivered:
  `Sources: report:file:Verbena S7 transcript.txt; attribution: speaker=Tomas; timestamp=14:28`
- Arm B answer recovered speaker `Tomas`, timestamp `14:28`, the rule
  (`Bus B`, `night shifts`, `firmware build R4`), and clean abstention on
  `Field Seminar S8` at `$0.00`.
- `deepr expert self-model "Verbena Absorbed" --json` reported
  `source_count: 1` (down from `3`).
- Offline regression tests lock both behaviors in
  `tests/unit/test_experts/test_knowledge_linter.py`.

## Remaining limits

- This trial validates attribution preservation on a single-speaker held-out
  synthetic transcript with `qwen2.5:14b`. Multi-speaker, longer-form
  transcripts, and upstream Distillr media-identity acquisition remain outside
  this check.
- `ReportAbsorber` preserved `speaker` and `timestamp` in `attribution:`, while
  the session label (`Field Seminar S7`) stayed in the filename/retained excerpt
  rather than a separate `locator` field; retaining the raw transcript before
  study (Arm A) remains the strongest fidelity path.
