# Deepr

[![CI](https://github.com/blisspixel/deepr/actions/workflows/ci.yml/badge.svg)](https://github.com/blisspixel/deepr/actions/workflows/ci.yml)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Version](https://img.shields.io/badge/version-2.51.31-blue)](https://github.com/blisspixel/deepr/releases/tag/v2.51.31)

**Build a team of specialists you can come back to.**

Deepr helps people and agent teams make recurring decisions in changing
domains. Each expert can keep its own sources, linked wiki, concepts,
reasoned positions, open questions and history. Ask for advice through the
CLI, web dashboard or MCP. Inspect what supports it, what changed and what
remains uncertain.

Imagine asking whether to retry a failed shipment. A policy specialist
checks which rule applied at that site on that date. A reliability specialist
asks whether the label already printed. After a test reveals duplicates,
you want both to remember the result, revise only the affected advice and
explain when the lesson transfers. That last step is the
[learning goal we are testing](docs/research/returning-expert-teams.md).

**Available today.** A specialist can study retained sources, choose a
name, describe its voice and portrait, and record a change in perspective.
Follow its [dated position history](docs/EXPERTS.md) to see what changed
and which questions remain open. A profile is
optional. Refreshing one keeps the chosen name and appearance. With a
local image tool configured, the CLI can render a missing portrait.

**In development.** A returning team should recognize who has relevant
experience, check for changes before advising, disagree constructively
and improve its methods through reviewed outcomes. Reliable learning across
sessions and a benefit from adding specialists are still open questions.

Deepr runs on owned local models after verifying that cloud forwarding is off.
You can inspect plan quota, but production plan adapters cannot run yet.
There is no automatic fallback to paid APIs. External orchestrators are optional and may
consult Deepr through the CLI or the local-only fleet-seat profile
(`deepr mcp seat-profile`) without gaining spend, mutation, or workflow
authority. See [Supported Surface](docs/SUPPORTED_SURFACE.md) for what runs
today and [Approach](docs/APPROACH.md) for method claims and refusals.

## Build a durable expert fleet

<p align="center">
  <img src="assets/expert-hub.png" width="100%" alt="Deepr Expert Hub showing a working roster of 49 experts, 25 of them flagship, each card exposing positions, studied findings, retained sources, and recorded stance shifts" />
</p>

The pictured roster is one operator's local working set (49 experts, 25
flagship), showing positions, studied findings, retained source counts, and
recorded stance shifts from durable state. It is not a clean-install default
and not proof of improved judgment; `deepr expert health` grades thin state
honestly, and reports, digests, and linked wikis remain regenerable views of
structured expert state. See the
[validation record](docs/validation/local-workflows-2026-09-05.md) and
[living-expertise criteria](docs/plans/living-expertise.md).

## Install

Windows PowerShell:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://raw.githubusercontent.com/blisspixel/deepr/main/scripts/install.ps1 | iex"
```

Linux and macOS:

```bash
curl -fsSL https://raw.githubusercontent.com/blisspixel/deepr/main/scripts/install.sh | bash
```

Installers pull the wheel from the latest GitHub Release, check it against
the SHA-256 that release publishes before changing anything, and preserve an
existing `uv` or `pipx` installation (fresh installs prefer `uv` with the
managed CPython pin in [.python-version](.python-version); `pipx` supports
CPython 3.11 through 3.15). See [Install](docs/INSTALL.md) for source builds,
Agent Plugins host setup, and container images.

## Quick start

Before local generation, disable Ollama cloud forwarding in the **Ollama daemon
user's** `.ollama/server.json` (preserving other settings) and restart Ollama:

```json
{"disable_ollama_cloud": true}
```

See [local Ollama setup](docs/QUICK_START.md#local-ollama-setup) for Linux
service paths, desktop apps, and SSH-forwarded local hardware. Then initialize
and build your first local expert at `$0`:

```bash
deepr init
deepr doctor --skip-connectivity
deepr capacity
deepr expert make "My Domain Expert" --local -d "The decisions this expert supports"
deepr expert knowledge "My Domain Expert"
deepr expert consult "What should we decide next?" --expert "My Domain Expert" --local
```

- If a name is missing, run `deepr expert list` to see the exact names.
  A missing expert exits with code 2 and prints recovery steps on stderr.
- Use `--profile-only` for an empty expert profile or `--no-discovery` to study
  only retained UTF-8 files (`deepr expert retain --kind ...`).
- Use `deepr expert build NAME` to retry an incomplete foundation (completed
  study chunks are checkpointed and reused), `deepr expert status NAME` to
  inspect progress, `deepr expert knowledge NAME` to regenerate linked
  Markdown without model calls, `deepr expert export-positions NAME` to export
  a capped `$0` positions packet with replacement warnings, `deepr expert
  independence-check` to audit cross-expert source-origin independence at `$0`,
  `deepr expert retraction-impact` for ATMS source-retraction blast-radius
  audits, `deepr expert crux-audit` for EVPI crux sensitivity and `$0` lookup
  routing, and `deepr eval counterfactual-replay` for offline epistemic probes.
- Opt into `--allow-corpus-tools` on single-expert `--local` consults to let
  the local model inspect retained corpus sources via bounded Okapi BM25
  search and SHA-256 verified reads without widening spend or write authority.
  See [Experts](docs/EXPERTS.md) for split-conformal abstention bounds,
  Murphy reliability/resolution regimes, and PAVA calibration details.
- Configuration and keys save to `~/.deepr/.env` by default (override with
  `DEEPR_ENV_FILE` or `deepr init --local-env`; inspect with
  `deepr config show`).
- For MCP hosts and agent teams, Deepr exposes 54 MCP tools over dual-era
  `2026-07-28` stdio and Streamable HTTP transports, offline conformance
  (`deepr mcp conformance`), and the portable Agent Plugins `1.0.0` package.
  See [Quick Start](docs/QUICK_START.md), [Experts](docs/EXPERTS.md), and the
  [MCP Agent Guide](docs/MCP_AGENT_TEST_GUIDE.md).

## Capacity and spend boundary

Deepr targets bounded *authorized* spend: no surprise bills, no automatic
metered fallback, and a total non-renewing ceiling rather than an open check.

| Class | Current posture |
| --- | --- |
| Local Ollama | Preferred for expert setup, maintenance, evaluation, and consultation after endpoint ownership and cloud-disable proof (`$0`, no wallet consumption). |
| Plan quota | Visible/read-only. All production plan-quota adapters are currently execution-blocked until process confinement is proven. |
| Metered API | No automatic fallback. Attended `deepr research --provider openrouter` runs one pinned no-tool completion after a stored key, owner ceiling, wallet credits, and `deepr budget authorize openrouter`. Other metered surfaces, MCP dispatch, and schedules stay blocked. |

| Spend control | Behavior |
| --- | --- |
| Default ceiling | `$5.00`, fail-closed |
| Raising the ceiling | `DEEPR_MAX_SPEND_CEILING_USD`, set by the operator only (capped at `$100`) |
| Lowering the ceiling | Honored immediately, never clamped back up |
| Auditability | Every spend source writes the append-only cost ledger; previews report the active ceiling |

Preview requests at `$0` without a key. The second command reads public
route metadata. The [December 21 check](docs/validation/openrouter-2026-12-21.json)
verified all 13 active OpenRouter catalog routes with zero paid requests
(see also the [$0 attended smoke posture](docs/validation/openrouter-attended-smoke-2026-12-21.md)).
Prices and availability change.

```bash
deepr research "Compare model families" --provider openrouter --model openai/gpt-6-luna --preview
deepr providers openrouter-check --model openai/gpt-6-luna
```

Only proceed if you intend to authorize paid work. Each confirmed request
rechecks the exact route before reserving funds. No automatic substitution
is allowed.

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

## Direction

See the [expert team walkthrough](docs/EXPERTS.md#work-with-a-returning-specialist),
[two-specialist trial](docs/validation/returning-specialists-2026-12-17.md)
and [next waves](ROADMAP.md#returning-expert-teams).

Deepr's goal is a persistent domain expert whose advice is earned through
evidence rather than tone: preparing for the question, distinguishing sourced
observations from interpretations and recommendations, preserving reasoned
dissent, and recording why positions change over time.

Current consultation uses stored expert state, with an experimental opt-in
Python preparation slice (`--prepare-python`). The next delivery milestones in
the [active release plan](ROADMAP.md#active-release-plan) target preparation
before advice by default (`v2.52`), durable temporal learning (`v2.53`),
perspective and inquiry (`v2.54`), and repeated-use value evaluation (`v2.55`).
For release-by-release history, see [docs/CHANGELOG.md](docs/CHANGELOG.md); for
evaluation criteria and validation records, see
[docs/plans/living-expertise.md](docs/plans/living-expertise.md).

## Documentation

- [Approach](docs/APPROACH.md) - method contract, claims, and refusals
- [Supported Surface](docs/SUPPORTED_SURFACE.md) - what runs today vs experimental and planned
- [Install](docs/INSTALL.md) - release installers, source setup, Agent Plugins, and containers
- [Quick Start](docs/QUICK_START.md) - local Ollama setup, retaining sources, and first expert loop
- [Capacity and Cost](docs/CAPACITY.md) - local, plan-quota, and metered spend boundaries
- [Experts](docs/EXPERTS.md) - study, briefs, consultation, currency, and linked notebooks
- [MCP Agent Guide](docs/MCP_AGENT_TEST_GUIDE.md) - 54 MCP tools, Tasks extension, and conformance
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
gate in `pyproject.toml` with branch measurement enabled.

## License

[Apache 2.0](LICENSE)
