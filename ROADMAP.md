# Deepr Roadmap

> Bounded active decision entrypoint for current work, qualified state,
> prerequisites, and exit evidence. Model names and pricing authority live in
> [`src/deepr/providers/registry.py`](src/deepr/providers/registry.py) and
> [docs/MODELS.md](docs/MODELS.md); method claims live in
> [docs/APPROACH.md](docs/APPROACH.md); shipped runtime boundaries live in
> [docs/SUPPORTED_SURFACE.md](docs/SUPPORTED_SURFACE.md); historical trials,
> superseded status notes, and archived phase plans live in
> [docs/roadmap/HISTORY.md](docs/roadmap/HISTORY.md).

## Current Status (v2.51.35)

| Scope | Qualified state today | Exact source / evidence | Next gate before promotion |
| --- | --- | --- | --- |
| **Current release (`v2.51.35`)** | Immutable tagged CLI, sdist, wheel, and Agent Plugins `1.1.0` (`56` MCP tools, `7 built-in skills`, `uv 0.14.0`, CPython `3.15.3`, `12,350+ unit tests`, `80% minimum threshold`). Adds Wave 1 `$0` practitioner context compilation + native `llama.cpp` runtime resolver (`#499`), exact `nemalo v0.6.0` PDF evidence replay (`#498`, `#500`), live `SkillCapabilityProjection` skill alignment (`#497`, `#501`), Wave 2 closed-loop outcome reflection, TKG belief/edge promotion, and Nemalo library watch/discovery (`#502`) qualified at `$0.00` on `Qwen4-35B-A3B` (`UD-IQ4_XS`), plus Wave 3 v2 practitioner demo state and refreshed dashboard/CLI screenshots. Preserves security hardening (`#494`), Waves 0-3 (`#467`, `#468`, `#471`, `#474`-`#484`), bounded `ROADMAP.md` (`#490`), fail-closed Brave mock contract (`#470`, `LIVE_BRAVE_DISCOVERY_ENABLED = False`), and offline PQ release plan (`#488`, `PRODUCTION_PQ_SIGNING_ENABLED = False`). | [v2.51.35 changelog](docs/CHANGELOG.md#25135---2026-12-26), [Qwen4 practitioner ablation](docs/validation/qwen4-35b-practitioner-ablation-2026-12-26.md), [Nemalo v0.6.0 validation](docs/validation/nemalo-v060-pdf-evidence-2026-12-26.md), [Qwen4 local validation](docs/validation/qwen4-local-specialist-validation-2026-12-25.md), [Dec 25 local waves](docs/validation/local-specialist-waves-2026-12-25.md), [Cross-project reuse](docs/validation/cross-project-specialist-reuse-2026-12-25.md), [History archive](docs/roadmap/HISTORY.md) | Live Brave execution (`#470`), production PQ key custody (`#488`), and default-on S1 prepared consultation (`v2.52`) stay gated until exit evidence passes. |
| **Blocked / deferred maintenance (`#335`, `#412`)** | `0` known vulnerabilities (`pip-audit`, `npm audit`). `anthropic 2.25.0` held on `opentelemetry-api`; `typescript 7.x` held on `@typescript-eslint/parser <6.1.0`; optional stdio GHCR image gated behind unset `DEEPR_STDIO_FIRST_TAG`. | [.github/dependabot.yml](.github/dependabot.yml), [Install guide](docs/INSTALL.md#docker-installation-optional) | Upstream dependency compatibility (`#335`) and owner registry visibility/tag decision (`#412`). |

## Active Release Plan

Provisional sequence; no milestone promotes automatically by calendar date.
Each release target stays open until its exit evidence passes without widening
paid defaults (`$5` fail-closed ceiling, `$0` local first).

| Target / stage | User-visible outcome | Unresolved prerequisite and exit gate |
| --- | --- | --- |
| **v2.51 / S0: baseline evidence** | Four-arm comparison of fresh research, static history, compiled state, and maintained state. | Completed as a bounded measurement without establishing a general memory benefit ([validation log](docs/validation/expert-baseline-2026-10-25.md)). |
| **v2.52 / S1: prepared consultation** | Default consultation checks current evidence before advising, with explicit partial/offline disclosure. | Opt-in CLI/MCP `--prepare-python` shipped; default-on promotion awaits held-out semantic review proving practical guidance quality over stored-only context ([living-expertise.md](docs/plans/living-expertise.md)). |
| **v2.53 / S2: durable temporal learning** | Episode evidence enters reviewed canonical learning without future leakage across cutoffs. | Bitemporal reads, history packs/diffs, and position lineage shipped; end-to-end reviewed admission trials stay open. |
| **v2.54 / S3: perspective and inquiry** | Experts explain shifts, dissent, and next inquiry paths using non-executable reviewed methods. | Playbooks and `ShiftProposal` shipped; longitudinal judgment evidence stays open. |
| **v2.55 / S4: repeated-use proof** | One maintained expert demonstrates useful, current guidance through supervised renewal on a held-out history. | Requires S1-S3 plus independent blind comparison against a fresh source-supplied baseline retaining null/failed cases. |
| **Later 2.x / S5 & Deferred** | Bounded self-maintenance, hosted/remote controls, and larger agent teams. | Blocked until S4 benefit, recovery, capacity confinement, and spend controls pass explicit owner gates. |

## Order of operations

Do expert memory operations in order (inspection & world-time bounds ->
retained-byte evidence & ATMS lineage -> reviewed revision -> derived wiki /
exports) so stores never overwrite provenance or mistake confidence decay for
truth ([expert-currency-order.md](docs/design/expert-currency-order.md)). Detailed
2026-10-17 through 2026-10-22 step logs live in
[docs/roadmap/HISTORY.md](docs/roadmap/HISTORY.md#order-of-operations).

### Persistent expert agent delivery

[ADR 0008](docs/decisions/0008-persistent-domain-agent-boundary.md) and
[persistent-expert-agent.md](docs/design/persistent-expert-agent.md) keep Deepr
as the persistent domain specialist (resumable domain episodes with cumulative
limits) while host harnesses own cross-project orchestration. Current active
work moves sequentially through contract/failure-map specs, read-only adaptive
episodes (`S1`), temporal revision (`S2`), non-executable reviewed procedures
(`S3`), supervised local comparisons, and held-out `S4` proof. Detailed
checklists live in
[docs/roadmap/HISTORY.md](docs/roadmap/HISTORY.md#persistent-expert-agent-delivery).

### Living expertise and evolving perspective

- **Agentic rule:** Read [docs/plans/AGENTIC_BALANCE.md](docs/plans/AGENTIC_BALANCE.md)
  before adding any rule or agentic surface. Determinism guards form and side
  effects (schema, types, ranges, spend, writes, control flow); calibrated model
  judgment owns meaning.
- **Honest evidence rule:** Preparation must separate observations,
  interpretations, hypotheses, and recommendations, permit reasoned dissent,
  and keep claim support estimates distinct from currentness or expertise.
  [validation ceiling: `$10` cumulative across validation instruments, `$0`
  default path].
- **Returning specialist surface (`#417`-`#419`, `#484`):** Cross-project
  specialist reuse is qualified locally for read-only discovery, scoped handoff,
  and replay without duplicating canonical memory
  ([cross-project reuse log](docs/validation/cross-project-specialist-reuse-2026-12-25.md)).

### Returning expert teams

Wave 1-4 specialist team trials (`#416`-`#419`, `#484`) confirmed that a focused
single-context reader currently ties or outperforms multi-specialist teams at
lower token/call cost (`focused` remains default). Full Dec 17-22 wave tables,
matched-budget trial numbers, and open follow-ups are preserved verbatim in
[docs/roadmap/HISTORY.md](docs/roadmap/HISTORY.md#returning-expert-teams).

### Next bounded sequence, reviewed 2026-10-22

Historical anchor preserved: S0 48-cell collection and S1 prototype slice are
archived with original defects and `STOP - no brittle junk` discipline in
[docs/roadmap/HISTORY.md](docs/roadmap/HISTORY.md#next-bounded-sequence-reviewed-2026-10-22).
Wrong or failed development configurations remain explicitly labeled there rather
than erased.

### Version and release discipline

- Patch versions fix safety, packaging, documentation, or dependency issues
  without widening spend/mutation authority; minor releases require their named
  gate to pass.
- Exact green `main` commits are tagged (`v*`) so
  [`.github/workflows/release.yml`](.github/workflows/release.yml) builds and
  publishes immutable assets + `SHA256SUMS` atomically
  ([CONTRIBUTING.md](CONTRIBUTING.md#version-and-release-progression)).

## Detailed Promotion Gates

Stable, experimental, and blocked surface details live in
[docs/SUPPORTED_SURFACE.md](docs/SUPPORTED_SURFACE.md) and the full historical
promotion checklists in
[docs/roadmap/HISTORY.md](docs/roadmap/HISTORY.md#detailed-promotion-gates):

- **Runtime & tooling baseline:** Functional with 56 tools on dual-era MCP
  (`2026-07-28` + legacy), Agent Plugins `1.1.0`, and inventory/scaffolding for
  7 built-in skills (Python/MCP `run-skill` remains quarantined).
- **Works-now operational summary:** MCP server with 56 tools, local `$0` Ollama
  and pinned native `llama.cpp` execution, read-only web dashboard (12 pages),
  append-only `CostLedger`, and CI coverage enforcement (`80% minimum threshold`
  branch coverage on Python 3.11-3.15).

## Quick Links

| Document | Role |
| --- | --- |
| [docs/APPROACH.md](docs/APPROACH.md) | Method claims, evidence boundaries, and refusals |
| [docs/SUPPORTED_SURFACE.md](docs/SUPPORTED_SURFACE.md) | Stable, experimental, blocked, and portable surface |
| [docs/plans/AGENTIC_BALANCE.md](docs/plans/AGENTIC_BALANCE.md) | Determinism vs calibrated model judgment |
| [docs/plans/living-expertise.md](docs/plans/living-expertise.md) | S0-S5 contracts and dependability acceptance cases |
| [docs/EXPERTS.md](docs/EXPERTS.md) | Retaining, studying, auditing, and consulting experts |
| [docs/MODELS.md](docs/MODELS.md) | Registry, lifecycle notices, and OpenRouter checks |
| [docs/security/THREAT_MODEL.md](docs/security/THREAT_MODEL.md) | Trust boundaries, quarantine, and severity calibration |
| [docs/CHANGELOG.md](docs/CHANGELOG.md) | Release-by-release implementation log |
| [docs/roadmap/HISTORY.md](docs/roadmap/HISTORY.md) | Full historical roadmap archive (dated logs, `v2.43.1` superseded notes, Phase 1-6 plans) |

## Non-Goals

- General-purpose chat or cross-project task orchestration ([ADR 0008](docs/decisions/0008-persistent-domain-agent-boundary.md)).
- Unbounded automatic metered fallback or unverified quality promises.
- Mobile apps or features without deterministic boundary verification.

## Contributing

Follow [CONTRIBUTING.md](CONTRIBUTING.md) for issue framing, test scopes,
ratchets (`ruff`, `mypy --strict`, file size/complexity, paid API boundaries,
docs consistency), and release hygiene.

## Version History

Completed release history lives in [docs/CHANGELOG.md](docs/CHANGELOG.md), with
Git tags and GitHub releases as published commit references. Current main is
v2.51.35. Archival roadmap notes, dated diagnostics, and superseded baselines
live in [docs/roadmap/HISTORY.md](docs/roadmap/HISTORY.md).

---

[Apache 2.0](LICENSE) · [GitHub](https://github.com/blisspixel/deepr)
