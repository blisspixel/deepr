# Deepr

[![CI](https://github.com/blisspixel/deepr/actions/workflows/ci.yml/badge.svg)](https://github.com/blisspixel/deepr/actions/workflows/ci.yml)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Version](https://img.shields.io/badge/version-2.51.38-blue)](https://github.com/blisspixel/deepr/releases/tag/v2.51.38)

**Deepr is a research suite and a workspace for persistent domain specialists.**

Use the CLI, dashboard or MCP to compare sources, check which edition supports
a claim and trace what changed when an earlier source was replaced. A returning
specialist can keep its questions, methods, working positions and reasons for
revision across sessions. Owned local inference can run at $0 in API fees when
the backend passes admission.

The [expert guide](docs/EXPERTS.md#work-with-a-returning-specialist) explains
how to inspect a specialist's work. Bounded inquiry and blinded discussion
are experimental. Voluntary peer collaboration and level 5 autonomy remain
[research goals](ROADMAP.md#persistent-expert-agent-delivery). Their test is
whether revised judgment helps on unfamiliar decisions after a restart.

<p align="center">
  <img src="assets/expert-hub.png" width="100%" alt="Deepr Expert Hub showing three isolated $0 demo domain specialists (Ledger, Meridian, and Keel), each displaying grounded positions, studied findings, retained sources, and recorded perspective shifts" />
</p>

The pictured roster shows the isolated `$0` demo fleet (`3` seeded experts:
`Ledger` in Behavioral Economics, `Meridian` in Climate Science, and `Keel` in
Rust Systems Programming), displaying grounded positions, studied findings,
retained sources, and recorded perspective shifts while portraits stay absent
until explicitly confirmed. It is synthetic demo state rather than proof of
improved judgment; `deepr expert health` grades thin state honestly, and reports,
digests, and linked wikis remain regenerable views of structured expert state.
See the [validation record](docs/validation/local-workflows-2026-09-05.md) and
[living-expertise criteria](docs/plans/living-expertise.md).

---

## Why Deepr vs. RAG & Chat Memory

| Dimension | Standard RAG / Chat Memory | Deepr |
| --- | --- | --- |
| **Source integrity** | Top-k text chunks without byte provenance or replacement lineage | Retained bytes hashed with SHA-256, observation time, `[valid_from, valid_until)` windows, and explicit `--replaces` chains |
| **When evidence changes** | Silent staleness or expensive full re-indexing | Deterministic ATMS `retraction-impact` blast radius, `--incremental` study cache, and `--delta` per-position re-briefing |
| **Multi-expert sanity** | Blind parallel agents easily echo the same blog post or video | `independence-check` traces canonical source origins and flags echo corroboration while preserving reasoned dissent |
| **Grounded answers** | Uncited summaries or best-effort inline links | Opt-in `--cite-sentences` `[P*]` / `[F*]` / `[S*]` footnotes, BM25 SHA-256 corpus reads, and advisory grounding checks |
| **Spend safety** | Open-ended agent loops and surprise API bills | `$0` local Ollama first, fail-closed `$5` default monthly ceiling, zero automatic metered fallback, append-only cost ledger |
| **Portability & lock-in** | Proprietary vector SaaS or opaque prompt blobs | Regenerable Obsidian-linked Markdown wikis, JSON Canvas 1.0 exports, 56 MCP tools (`2026-07-28`), and Agent Plugins `1.1.0` |

---

## How the Evidence Loop Works

```mermaid
flowchart LR
    R["1. Retain Sources (SHA-256 + --replaces)"] --> S["2. Incremental Study (chunk cache v2)"]
    S --> B["3. Delta Brief (per-position freshness)"]
    B --> C["4. Consult (--cite-sentences + BM25 reads)"]
    C --> A["5. Audit (retraction-impact, independence, crux)"]
    A -->|Revise affected positions| B
    B --> Out["CLI / Web Dashboard / 56 MCP Tools / Wiki"]
```

**Honest boundary:**
- **Available today (`$0` local):** Full retain, incremental study, delta re-brief, sentence-cited consult, corpus-tool BM25 lookup, ATMS retraction audit, cross-expert independence audit, EVPI crux audit, counterfactual replay, linked wikis, web dashboard, and dual-era MCP (`2026-07-28` + Tasks).
- **Still in research / gated:** Whether returning specialist teams reliably outperform a focused single-context reader, unattended S5 self-modification, and production plan-quota CLI execution (currently blocked pending containment proof). See [Supported Surface](docs/SUPPORTED_SURFACE.md) and [Approach](docs/APPROACH.md).

---

## Install & 30-Second `$0` Quick Start

### Install

Windows PowerShell:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://raw.githubusercontent.com/blisspixel/deepr/main/scripts/install.ps1 | iex"
```

Linux and macOS:

```bash
curl -fsSL https://raw.githubusercontent.com/blisspixel/deepr/main/scripts/install.sh | bash
```

Installers pull the wheel from the latest GitHub Release, verify its published
SHA-256 before making changes, and preserve an existing `uv` or `pipx` setup
(fresh installs prefer `uv` with the CPython pin in
[.python-version](.python-version); `pipx` supports CPython 3.11 through 3.15).
See [Install](docs/INSTALL.md) for source builds, Agent Plugins host setup, and
local container builds.

### Build and consult your first `$0` local expert

Before local generation, disable Ollama cloud forwarding in the **Ollama daemon
user's** `.ollama/server.json` (preserving other settings) and restart Ollama:

```json
{"disable_ollama_cloud": true}
```

See [local Ollama setup](docs/QUICK_START.md#local-ollama-setup) for Linux
service paths, desktop apps, and SSH-forwarded local hardware. Then initialize,
verify `$0` local readiness, create an expert, build its wiki, and ask a
sentence-cited question:

```bash
deepr init
deepr doctor --skip-connectivity
deepr capacity
deepr expert make "Deployment Policy" --local -d "Release rollbacks, canary gates, and incident thresholds"
deepr expert knowledge "Deployment Policy"
deepr expert consult "Should we retry the failed US-West deploy?" --expert "Deployment Policy" --local --cite-sentences
```

Illustrative output shape with `--cite-sentences` and epistemic audits:

```text
Consult: Deployment Policy (local: qwen3.8:27b | $0.0000)

Hold automatic retries until label state at the US-West worker is checked [P1].
Prior runs showed duplicate webhook dispatches when queue depth exceeded 50 [S2].

Citations:
  [P1] position:idempotency-gate-v2 | source sha256:8f31c9.. | observed 2026-12-20
  [S2] source:incident-2026-12-19.md   | chunk #3 | sha256:4a9b02..

Audit (optional $0 checks):
  deepr expert retraction-impact "Deployment Policy" --source incident-2026-12-19.md
  -> Affected: 1 position, 2 claims (14 unchanged assertions left intact)
```

- Start clean or offline: pass `--profile-only` for an empty profile or
  `--no-discovery` to study only explicitly retained files (`deepr expert retain --kind ... --replaces ...`).
- Missing expert names exit with code `2`, print recovery steps on stderr, and
  point you to `deepr expert list`.

### Epistemic & Maintenance Toolkit

| Command / Flag | What it does (`$0` local / offline) |
| --- | --- |
| `deepr expert build NAME` / `status NAME` | Resume checkpointed study chunks (`deepr-study-chunk-cache-v2`), pass `--retry-resumable`, and inspect progress |
| `deepr expert memory-status NAME` | Inspect retained corpus vs study/brief/evidence-graph vs canonical TKG memory without mutation |
| `deepr expert retain-nemalo NAME --unit N` / `--from-json FILE` | Retain a bounded excerpt (`$0`). Live reads require `--unit`. Captures stay `not_revalidated`. See [JSON receipts and refusals](docs/SUPPORTED_SURFACE.md#nemalo-retention). |
| `deepr expert sync-nemalo NAME --library DIR` | Watch a local Nemalo library by `operations_sequence`, detect stale refs, and retain bounded excerpts with `--apply` (`$0`) |
| `deepr expert discover-nemalo NAME QUERY` | Read-only `nemalo search` across `openalex`/`europepmc`/`archive`/`openlibrary` flagging works already in corpus (zero downloads) |
| `deepr expert promote-beliefs NAME [--apply]` | Preview or commit strictly grounded, falsifiable brief positions and `contradicts`/`supports` edges into canonical TKG (`$0`) |
| `deepr expert reflect-outcomes NAME [--stage-playbooks]` | Link active failed/mixed operator outcomes to belief alerts and stage non-executable `draft` playbooks (`$0`) |
| `deepr expert profile NAME --preview` / `--milestone` | Preview or reflect optional specialist identity once usable research exists (`--decline` to opt out) |
| `deepr expert portrait NAME --preview` / `--provider local_cli` | Preview or render `$0` self-described portraits without hidden auto-render side effects |
| `deepr expert discover QUERY` | Search local specialists by declared domain, scope, evidence, and deliverable count at `$0` (read-only) |
| `deepr expert brief-handoff NAME --project-id ID` | Deliver origin-scoped durable base expertise across projects with zero leakage of private markers (`$0`) |
| `deepr expert scholarly-lookup IDENTIFIER` | Resolve exact DOI, arXiv, PubMed, or Semantic Scholar identifiers across Crossref, arXiv, and Europe PMC (`$0`) |
| `deepr capacity readiness` / `pin-llama-cpp` / `smoke-text` | Separate local text/image readiness, pin native single-model `llama-server` SHA-256 receipts, and run `$0` smoke probes |
| `deepr fleet campaign-status --manifest FILE` | Fold multi-wave specialist lanes into one read-only `deepr-campaign-receipt-v1` handoff |
| `deepr expert study --incremental` / `--repack` | Study only new/changed source chunks (`append_stable` packing + slot pinning) |
| `deepr expert brief --delta` | Update only positions whose underlying retained sources changed, recording `REASON_RETIRED` history |
| `deepr expert knowledge NAME` | Regenerate linked Markdown notebooks without model calls while preserving `authored_notes.md` |
| `deepr expert export-positions NAME` | Export capped session-start positions with source hashes and replacement warnings |
| `deepr expert export-brief NAME` | Export portable Markdown or JSON Canvas 1.0 briefs with scope filtering |
| `--allow-corpus-tools` | Let single-expert `--local` consults run bounded Okapi BM25 search and SHA-256 verified reads |
| `deepr expert retraction-impact` | Trace deterministic ATMS blast radius if a retained source is retracted or superseded |
| `deepr expert independence-check` | Detect cross-expert shared source origins and echo corroboration before consensus |
| `deepr expert crux-audit` | Surface highest-EVPI sensitivity cruxes and `$0` lookup routes before consequential advice |
| `deepr expert search-conversations` | Search saved expert turns with dates across prior sessions |
| `deepr eval counterfactual-replay` | Run deterministic 4-probe epistemic regression checks across source worlds |

See [Experts](docs/EXPERTS.md) for packed OKF concept ingestion, split-conformal
abstention bounds, Murphy reliability/resolution regimes, PAVA calibration, and
returning-specialist shift/provenance workflows (`ShiftProposal`, W3C PROV map,
and S1-S4 reviewed learning helpers).

---

## Three Ways to Use Deepr

### 1. CLI & Portable Knowledge Base

Run local workflows from any terminal and inspect everything as plain JSONL
plus Obsidian-compatible linked Markdown (`data/experts/<slug>/knowledge/`).
Generated digests, wikis, and `SKILL.md` exports remain derived, regenerable
views, while `knowledge/authored_notes.md` and canonical belief ledgers stay
preserved. Configuration and keys default to `~/.deepr/.env` (override via
`DEEPR_ENV_FILE` or `deepr init --local-env`; inspect with `deepr config show`).

### 2. MCP Hosts & Agent Teams

Deepr exposes 56 MCP tools over dual-era `2026-07-28` stdio and Streamable HTTP
transports, plus the portable Agent Plugins `1.1.0` package:

- **No 60s host timeouts:** Long local `deepr_consult_experts` runs support
  MCP Tasks (`tasks/get`, `tasks/cancel`), `notifications/progress` heartbeats,
  synchronous `idempotency_key` deduplication, and `notifications/cancelled`.
- **`$0` read-only default:** `deepr_query_expert` defaults to `backend="local"`;
  explicit `backend="api"` fails closed before provider dispatch.
- **Scoped delegation without spend authority:** Generate a least-privilege
  fleet or host configuration via `deepr mcp seat-profile` or
  `deepr mcp host-profile openclaw`, and verify offline conformance anytime
  with `deepr mcp conformance --json`.

See [MCP Integration Guide](mcp/README.md) and [MCP Agent Guide](docs/MCP_AGENT_TEST_GUIDE.md).

### 3. Local Web Dashboard

<details>
<summary>Visual tour: Expert Profile, Knowledge Audit, Cost Intelligence, Cited Results, Settings, and CLI</summary>

| Expert Profile (Perspective & Identity Stage) | Knowledge Audit (Memory Separation) |
| --- | --- |
| ![Deepr Expert Profile](assets/expert-profile.png) | ![Deepr Knowledge Audit](assets/knowledge-audit.png) |

| Cost Intelligence & Ceilings | Traceable Result Detail |
| --- | --- |
| ![Deepr Cost Intelligence](assets/cost-intelligence.png) | ![Deepr Result Detail](assets/result-detail.png) |

| Settings & Local Readiness | Terminal Workflow ($0 Local & $5 Cap) |
| --- | --- |
| ![Deepr Settings](assets/settings.png) | ![Deepr CLI Demo](assets/cli-demo.png) |

</details>

---

## Capacity & Spend Boundary

Deepr enforces bounded *authorized* spend: zero surprise bills, zero automatic
metered fallback, and a total non-renewing ceiling rather than an open check.

| Class | Current posture |
| --- | --- |
| Local Ollama & native `llama.cpp` | Preferred for expert setup, maintenance, evaluation, and consultation after endpoint ownership / cloud-disable proof or pinned `deepr-llama-cpp-launch-v1` admission (`$0`, no wallet consumption). |
| Plan quota | Visible/read-only. All production plan-quota adapters are currently execution-blocked until process confinement is proven. |
| Metered API | No automatic fallback. Attended `deepr research --provider openrouter` runs one pinned no-tool completion after a stored key, owner ceiling, wallet credits, and `deepr budget authorize openrouter`. Other metered surfaces, MCP dispatch, and schedules stay blocked. |

| Spend control | Behavior |
| --- | --- |
| Default ceiling | `$5.00`, fail-closed |
| Raising the ceiling | `DEEPR_MAX_SPEND_CEILING_USD`, set by the operator only (capped at `$100`) |
| Lowering the ceiling | Honored immediately, never clamped back up |
| Auditability | Every spend source writes the append-only cost ledger; previews report the active ceiling |

<details>
<summary>Opt-in attended OpenRouter CLI workflow (no automatic fallback)</summary>

Preview requests at `$0` without a key; `openrouter-check` reads public route
metadata only. The [December 21 check](docs/validation/openrouter-2026-12-21.json)
verified all 13 active OpenRouter catalog routes with zero paid requests
(see also the [$0 attended smoke posture](docs/validation/openrouter-attended-smoke-2026-12-21.md)).
Prices and availability change.

```bash
deepr research "Compare model families" --provider openrouter --model openai/gpt-6-luna --preview
deepr providers openrouter-check --model openai/gpt-6-luna
```

Only proceed if you intend to authorize paid work. Each confirmed request
rechecks the exact route before reserving funds, with zero automatic
substitution:

```bash
deepr keys set openrouter
deepr budget set 5
deepr budget credits add --amount 5
deepr budget authorize openrouter
deepr research "A bounded question" --provider openrouter --model openai/gpt-6-luna --limit 0.50
```

See [Capacity and Cost](docs/CAPACITY.md), [Models](docs/MODELS.md), and the
[OpenRouter design note](docs/design/openrouter-metered-gateway.md) for the
full billing and admission contract.

</details>

---

## Evidence Over Hype & Direction

Deepr treats claims as hypotheses tested on local hardware and publishes failed
or tied experiments alongside wins:

- **Citation & groundedness trials:** [Consult Sentence Citations (2026-12-22)](docs/validation/consult-sentence-citations-2026-12-22.md) - Granite Guardian scored `1.0000` (`50/50`) on synthetic checks and `0.6800` on HaluBench-100 with a `52.94%` false-support rate, keeping citation checks advisory.
- **Returning team & learning trials:** [Returning Teams & Evidence (2026-12-22)](docs/validation/returning-teams-learning-and-evidence-2026-12-22.md) and [Two-Specialist Trial (2026-12-17)](docs/validation/returning-specialists-2026-12-17.md) - focused single-context reading stayed equal on blind quality at lower token/call cost, so focused remains the default while multi-specialist evidence continues.
- **Correction & raw-context trials:** [Correction & Context Trials (2026-12-19)](docs/validation/correction-and-context-trials-2026-12-19.md) - retained corrections reached answers before restudy, and retained passages outperformed extracted claims alone.
- **Local `Qwen4-35B-A3B` practitioner ablation & validation:** [Qwen4 Practitioner Ablation (2026-12-26)](docs/validation/qwen4-35b-practitioner-ablation-2026-12-26.md) and [Qwen4 Local Specialist Validation (2026-12-25)](docs/validation/qwen4-local-specialist-validation-2026-12-25.md) - `$0.00` RTX 4090 runs verifying pinned 2-shard `llama_cpp` admission, `brief_json_schema` (`3/3` grounded falsifiable positions at `114.16 tok/s`), TKG belief/edge promotion, failed-outcome reflection + playbook approval, 7-layer practitioner consult recall, and warm KV slot reuse (`2,079 -> 29` evaluated prompt tokens at `131.02 tok/s`).
- **Nemalo `v0.6.0` exact PDF binding validation:** [Nemalo v0.6.0 PDF Evidence Validation (2026-12-26)](docs/validation/nemalo-v060-pdf-evidence-2026-12-26.md) - `$0.00` verification of `nemaloevidence2:` replay, explicit `--unit`/`--text-offset` binding, `pdf-layout/1` vs `pdf-text/1` same-work deduplication, and non-zero invalid-cursor rejection.

Current consultation defaults to stored expert state, with an experimental
opt-in Python preparation slice (`--prepare-python`). Upcoming milestones in the
[active release plan](ROADMAP.md#active-release-plan) target preparation
before advice by default (`v2.52`), durable temporal learning (`v2.53`),
perspective and inquiry (`v2.54`), and repeated-use value evaluation (`v2.55`).
For release history, see [docs/CHANGELOG.md](docs/CHANGELOG.md); for method
gates, see [docs/plans/living-expertise.md](docs/plans/living-expertise.md) and
[Returning Expert Teams](docs/research/returning-expert-teams.md).

---

## Documentation

- [Approach](docs/APPROACH.md) - method contract, claims, and refusals
- [Supported Surface](docs/SUPPORTED_SURFACE.md) - what runs today vs experimental and planned
- [Install](docs/INSTALL.md) - release installers, source setup, Agent Plugins, and containers
- [Quick Start](docs/QUICK_START.md) - local Ollama setup, retaining sources, and first expert loop
- [Capacity and Cost](docs/CAPACITY.md) - local, plan-quota, and metered spend boundaries
- [Experts](docs/EXPERTS.md) - study, briefs, consultation, currency, and linked notebooks
- [MCP Integration Guide](mcp/README.md) & [MCP Agent Guide](docs/MCP_AGENT_TEST_GUIDE.md) - 56 MCP tools, Tasks extension, and conformance
- [Architecture](docs/ARCHITECTURE.md) - package layers and canonical storage seams
- [Models](docs/MODELS.md) - registered models, lifecycle notices, and OpenRouter preview catalog
- [Threat Model](docs/security/THREAT_MODEL.md) - security boundaries and key quarantine
- [Roadmap](ROADMAP.md) - active release plan and priorities
- [Changelog](docs/CHANGELOG.md) - full release history
- [Contributing](CONTRIBUTING.md) - workflow, Definition of Done, and release discipline

## Development

```bash
uv sync --frozen --extra dev --extra full
python -m pytest tests/unit/ --ignore=tests/data -q --cov=deepr --cov-report=term
python -m coverage report
python -m ruff check src/deepr/
python -m ruff format --check src/deepr/
python scripts/check_docs_consistency.py
python scripts/check_file_sizes.py
python scripts/check_ratchets.py
python scripts/check_paid_api_boundaries.py
```

Activate `.venv` before running commands (see
[Contributing](CONTRIBUTING.md#setup)). Do not run bare `pytest`: integration
tests can contact real providers. The blocking unit suite enforces the coverage
gate in `pyproject.toml` with branch measurement enabled (`C901=133`, `S=10`).

## License

[Apache 2.0](LICENSE)
