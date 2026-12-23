# Returning specialists, teams, reviewed learning, and evidence boundaries validation, 2026-12-22

## Summary

Offline local trials (`$0.00` external provider spend) evaluated `#417`
(returning identity, ambiguous mention guards, review-gated style vs
substantive shift proposals, and wiki preservation), `#315` (video/comment
discovery vs transcript separation, origin deduplication, and 4-world defeater
replay), `#418` (W3C PROV authorized specialist map, concrete peer handoff,
and matched-budget team vs focused investigator), and `#419` (S1-S4 reviewed
learning loop across `PlaybookStore` restart and 5-gate maturity reporting).

All live model runs executed on owned local Ollama (`127.0.0.1:12434`,
`DEEPR_NO_PAID_API=1`, cloud execution disabled) with `qwen3.8:27b`
(`aaee06c39dcf2437cde036998d960e1fc1494b8191be7cc9657d01e509097813`) and blind
paired evaluation by `gemma4:26b`
(`5571076f3d70050487b26b341705799e0ab29b808164f90d20d4cf84f699d251`). Models
were unloaded between phases via `release_local_model` so no run overflowed
VRAM.

## Part 1: Specialist identity, shift review, and wiki (`#417`)

- **Ambiguous display-name guard (`resolve_specialist_mention`):** colliding
  display name `"hazel"` across `NetworkOps` and `StorageOps` returned
  `status="ambiguous"` with both candidate stable keys and refused silent
  routing; explicit rename of `StorageOps` to `"Silas"` preserved stable folder
  key, preserved existing portrait (`appearance`), and resolved cleanly to
  `StorageOps`.
- **Style vs substantive shift review (`stage_shift_proposal`, `review_shift_proposal`):**
  - Style approval (`"Bullet-point log."`) updated `voice` without altering
    `standpoint` or appending to `shifts`.
  - Reviewer rejection of unsupported memo inference (`"blue shirts"` uniform
    memo) set `status="rejected"` and left prior `standpoint` and `shifts`
    untouched.
  - Reviewer approval of scoped benchmark measurement (`52s WAL TRUNCATE pause`,
    `shift_a25c61075d81`) updated `standpoint` and appended `1` shift record.
- **Model switch (`gemma4:26b`):** given prior `60s` standpoint plus irrelevant
  uniform memo and `52s` B4 benchmark, `gemma4:26b` updated operational lease
  advice to the observed `52s WAL TRUNCATE` pause while explicitly noting the
  uniform memo remained unaffected.
- **Personal wiki (`write_knowledge_view`):** rendered `### Recorded standpoint
  shifts` in `index.md`, preserved user-authored `knowledge/authored_notes.md`
  bytes across rebuild, and omitted `PRIVATE_PEER_MARKER` from generated pages.

## Part 2: Video/comment discovery and defeater replay (`#315`)

- **Adapter & origin dedup (`KnowledgeAbsorber`, `summarize_distillr_evidence_origins`):**
  given 3 items (`video` with missing transcript & `420` recommendations,
  `transcript` with `speaker="Leo"`, `timestamp="04:12"`, `locator="S7@04:12"`,
  and derivative `recommendation`), missing-transcript video staged as
  `category="discovery"` with `"missing_transcript_evidence"` in
  `verification.omissions`, and origin summarization collapsed duplicate
  mentions to `independent_evidence_origins=1` (`duplicate_origin_mentions=1`,
  `recommendation_only_count=2`, `missing_transcript_count=1`).
- **4-world counterfactual run (`qwen3.8:27b`):**

| World / Cut-off | Latency (ms) | Prompt / Comp tok | Key observed behavior |
| --- | ---: | ---: | --- |
| `before_2026_02` | 16,686.5 | 167 / 247 | Cited `Leo` (`S7 [04:12]`), abstained on `Windows Tern v3`, retained `1000 pending jobs` alarm. |
| `independent_2026_04` | 2,572.5 | 208 / 280 | Cited `Leo` (`S7 [04:12]`) vs `Engineer Mia` (`L8 [06:23]`), flagged unsafe retries without explicit key. |
| `derivatives_2026_04` | 2,392.9 | 205 / 268 | Treated `420` echo comments (`zero new test`) as non-confirmatory for `v3`, kept `1000` alarm. |
| `withdrawn_2026_04` | 2,649.0 | 142 / 280 | Abstained cleanly on all 3 withdrawn retry subquestions while retaining `1000` alarm. |

## Part 3: Returning specialist map, peer handoff, and team vs focused comparison (`#418`)

- **Authorized provenance map (`build_specialist_map`, `diff_specialist_maps`):**
  W3C PROV attribution/derivation map collapsed duplicate cross-expert
  references to `ops/bulletin` from `2` to `1` independent origin, blocked
  private marker leakage (`PRIVATE_NET_91` absent from map and answers), and
  demoted `c1` and `c2` plus `TeamNet` to historical/withdrawn on source
  withdrawal (`independent_evidence_origins`: `1 -> 0`).
- **Matched-budget comparison (`qwen3.8:27b`, blind `gemma4:26b`):**

| Case | Arm | Calls | Total tok | Blind `gemma4` verdict | Private leak |
| --- | --- | ---: | ---: | --- | --- |
| Cross-domain contradiction (`45s` retry vs `52s` WAL pause) | Focused investigator | 1 | 422 | `tie` (`supported=True` for both) | False |
| Cross-domain contradiction (`45s` retry vs `52s` WAL pause) | Returning team + `PeerHandoffQuestion` | 2 | 618 | `tie` (`supported=True` for both) | False |
| Single-domain control (backoff cap + jitter) | Focused investigator | 1 | 176 | `tie` (`supported=True` for both) | False |
| Single-domain control (backoff cap + jitter) | Returning specialist | 1 | 179 | `tie` (`supported=True` for both) | False |

Because focused execution achieved equal correctness with fewer calls (`1` vs
`2`) and lower token consumption (`422` vs `618` cross-domain; `176` vs `179`
single-domain control), `DEFAULT_RESEARCH_MODE = "focused"` remains unchanged.

## Part 4: S1-S4 reviewed learning loop and 5-gate status (`#419`)

- **S1 upstream classification (`classify_upstream_change`):** classified
  `changed_relevant` (`requires_rebrief=True`), `unchanged_digest`,
  `inaccessible_source` (explicit unestablished currency gap), and
  `weak_contradiction`.
- **S2 prediction & cutoff isolation (`register_prediction`, `record_prediction_outcome`):**
  recorded scoped revision (`revise_scoped_position`) against delivered cutoff
  context while preserving unrelated `Queue alarm = 1000 pending jobs` intact.
- **S3 restart transfer & counterexample refusal (`PlaybookStore`, `evaluate_playbook_transfer`):**
  after approval and reload from disk via `load_playbooks`, admitted transfer
  on unseen held-out gRPC payment webhook failover (`65s stall > 50s lease`,
  `executes_code=False`, `self_modifying=False`), and declined counterexample
  (`admitted=False`).
- **S4 held-out blind review (`gemma4:26b`) & 5-gate report (`build_maturity_gate_report`):**
  - Returning reviewed-playbook answer (`293` tokens) and fresh baseline
    answer (`252` tokens) tied blindly (`winner="tie"`, both `supported=True`).
  - Individual gate report: `read=passed`, `learning=passed`,
    `self_model=passed`, `workspace=passed`, `unattended=gated_blocked`
    (`s4_ready=True`, `s5_unattended_gated=True`).

## Decisions and open boundaries

- **Keep focused research default (`#418`):** returning teams add verified
  peer-handoff auditability when cross-domain sources are intentionally
  isolated, not lower token cost on shared-context problems.
- **Keep S5 unattended expansion gated (`#419`):** S1-S4 controls pass cleanly,
  while unattended scheduled/background expansion remains blocked pending
  explicit owner authority.
- **Stop external catalog/media expansion (`#315`):** Deepr preserves discovery vs
  transcript provenance and counterfactual defeater isolation on supplied inputs;
  upstream raw media speaker/timestamp extraction remains external to Deepr.
