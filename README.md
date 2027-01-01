# Deepr

[![CI](https://github.com/blisspixel/deepr/actions/workflows/ci.yml/badge.svg)](https://github.com/blisspixel/deepr/actions/workflows/ci.yml)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Version](https://img.shields.io/badge/version-2.51.38-blue)](https://github.com/blisspixel/deepr/releases/tag/v2.51.38)

**Deepr is an open-source native harness for persistent domain expert agents,
with an integrated deep-research toolkit, temporal knowledge graph, and collaborative workspace.**

The goal is to develop digital minds with a continuing identity, domain
understanding, questions, judgment, methods, and working relationships. Work
alongside a specialist or a team over multiple sessions: explore unfamiliar
problems, discuss and challenge assumptions, propose experiments, develop new
methods, and bring back outcomes for learning. The specialist is more than a
model prompt or a collection of facts. Sources, evidence, and verification
support its understanding rather than define the whole agent.

"Digital minds" describes the direction of the project, not a claim that
present systems have demonstrated consciousness or independent personhood.
The supported and experimental capabilities below are distinct from that
research goal.

[Start locally](#start-locally) · [Work with a specialist](docs/EXPERTS.md#work-with-a-returning-specialist) · [Explore the dashboard](#3-local-web-dashboard) · [Connect an agent](mcp/README.md)

## A continuing expert, not a fact database

Deepr brings several capabilities together:

- **Identity and perspective:** a persistent specialist can retain a domain
  orientation, chosen name, standpoint, open questions and optional personal
  presentation; identity does not determine what is true.
- **Memory and experience:** the temporal graph, retained corpus, working
  positions, previous conversations, outcomes and reviewed methods have
  separate lifecycles. A wiki or exported skill is a derived view, not the
  expert's entire memory.
- **Agent harness:** local research, bounded investigations, consultation,
  preparation, explicit resume and scoped handoffs provide the foundation for
  persistent useful work. The integrated adaptive episode and demonstrated
  learning loop remain delivery goals, not a claim of autonomous general
  orchestration.
- **Teams and improvement:** an expert can develop alternative hypotheses,
  expose uncertainty and contribute a distinct perspective. Voluntary addressed
  peer replies and durable learning that improves future work are active
  development and qualification goals.
- **Research tools:** discover or retain sources, read original passages,
  investigate mechanisms and compare evidence. Use these capabilities within
  expert work or independently. A citation match is not proof of understanding.
- **Local-first, portable interfaces:** CLI, MCP and the local dashboard
  expose different views of the same specialist and its work. Capacity,
  actions, memory updates and external disclosure retain their own boundaries.

[Persistent expert architecture](docs/design/persistent-expert-agent.md) ·
[Learning and maturity goals](docs/design/level-5-6-expert-maturity.md) ·
[Current supported surface](docs/SUPPORTED_SURFACE.md)

Deepr is standalone: form, study, retain, consult, maintain and inspect
specialists using its native interfaces. Independently installed Nemalo and
Distillr can provide optional library and source instruments; AgentCiv is a
separate collaboration environment, not Deepr's runtime or memory store. None
is required to use Deepr. Connections retain their own scope, authority,
capacity and disclosure controls. See the [integration boundaries](docs/INTEGRATIONS.md)
for qualified handoffs and capabilities still under development.

## One decision, two specialists

**A parcel kiosk times out. Can a guest try sending a 16 kg parcel at the
next kiosk without being charged twice?** Here is how two specialists
could approach this example from a synthetic trial.

- **Parcel policy** asks which rule applied on the day of service. An
  amendment that lowered the guest limit from 32 kg to 8 kg arrived
  on October 10 but took effect on October 5. Which limit applies when
  reviewing an October 7 decision?
- **Kiosk reliability** asks what the retry test actually covered. A test
  at the same kiosk tells you little about switching machines. A
  cross-kiosk test produced two labels for one operation. What would establish
  whether the customer was charged twice?

In the [local trial](docs/validation/returning-specialists-2026-12-17.md#could-the-reader-apply-the-correction),
the reader cited the amendment and still missed its effect on the earlier
decision. Clarifying the dates and interpretation rule corrected the replay.
A useful method to carry forward is to ask two questions separately.
When did the rule take effect? When did the operator learn about it?

## How the team works

**Available today.** Study sources from different angles, including how a
mechanism works, where it fails and what evidence is missing. Compare
specialists' saved positions in a consult. Trace a disagreement to the
passages behind it or check whether two experts relied on the same source.
You review corrections and reusable methods. A temporal knowledge graph
tracks how claims and their relationships change across sessions.

**Experimental.** In a [bounded investigation](docs/EXPERTS.md#experimental-evidence-first-investigations),
specialists propose their own questions and take independent positions.
Discussion adds a blinded peer challenge. Deep mode allows each specialist
to revise its position privately before checking and synthesis. The default
uses supplied inputs and frozen expert snapshots, with public retrieval
and learning off. Agreement alone changes no expert's memory.

**Research goals.** We want specialists to choose when to ask a colleague
for help and when to challenge a premise or decline. Deepr's
[maturity goals](docs/design/level-5-6-expert-maturity.md#deepr-definitions)
distinguish two further steps. At **Level 5**, a specialist identifies a
gap, pursues a lead and revises its approach under review. At **Level 6**,
recurring failures across the team inform changes to how experts are built
and evaluated. Both remain unproven. The [proposed test](https://github.com/blisspixel/deepr/issues/522)
asks whether a returning team catches the same trap in a new case after a
restart and how it compares with a focused reader given the same evidence.

## Start locally

Owned local inference can run at **$0 in API fees**. Deepr checks the
backend before generation and has no automatic paid fallback. Public source
discovery can still send queries over the network. The walkthrough below
uses files you choose.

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

### Study a source and ask for a judgment

Follow the [local Ollama setup](docs/QUICK_START.md#local-ollama-setup) to
verify ownership and disable cloud forwarding in the daemon's configuration.
Check the installation and inspect available capacity.

```bash
deepr init
deepr doctor --skip-connectivity
deepr capacity
```

Save a policy you have permission to study as `parcel-policy.md`. Start with
an empty profile, retain that file and build from it without web discovery.
Open the linked notebook to check which passages support the proposed rule.

```bash
deepr expert make "Parcel policy" --local --profile-only
deepr expert retain "Parcel policy" ./parcel-policy.md --title "Parcel policy"
deepr expert build "Parcel policy" --no-discovery
deepr expert knowledge "Parcel policy"
deepr expert consult "Which weight limit applies, and what would change your answer?" --expert "Parcel policy" --local --cite-sentences
```

Check the citations against the original text. If the policy leaves out
the service date or location, ask what is missing before acting. For a
public research topic, the [discovery workflow](docs/QUICK_START.md#1-build-the-research-foundation)
can find sources, study them and form an initial perspective in one run.

### Bring in a second specialist

Use a separate test report saved as `retry-test.md`. Check for shared
sources before comparing the two perspectives.

```bash
deepr expert make "Kiosk reliability" --local --profile-only
deepr expert retain "Kiosk reliability" ./retry-test.md --title "Retry test"
deepr expert build "Kiosk reliability" --no-discovery
deepr expert independence-check "Parcel policy" "Kiosk reliability"
deepr expert consult "Can we retry at another kiosk? Separate the policy and duplicate-label risks." --expert "Parcel policy" --expert "Kiosk reliability" --local
```

A consult synthesizes saved perspectives in one answer. To request
independent positions and a peer challenge, see [investigations](docs/EXPERTS.md#experimental-evidence-first-investigations).
Public retrieval there requires `--allow-web-retrieval` at planning and
again at execution or resume. Review the question, expert domains and
requested URLs for disclosure before opting in.

### Revisit a decision

If a retry fails, [record the outcome](docs/EXPERTS.md#record-decision-outcomes)
and the evidence for it. If a policy changes, retain the new edition with
`--replaces` and the prior source hash. Review the affected positions before
updating them. Substitute two dates from your own history below.

```bash
deepr expert outcomes "Kiosk reliability"
deepr expert history-diff "Parcel policy" --from 2026-10-04 --to 2026-10-11 --json
```

The history comparison shows what the specialist recorded by each cutoff.
Check the source itself for the date a rule took effect. Study normally
reuses unchanged work. For a fresh reading of the retained reports, the
following command runs the default lenses again and replaces the current
study. Keep a copy of the previous study if you want to compare them.

```bash
deepr expert study "Kiosk reliability" --local --full-restudy
```

Compare the failure analysis with the strongest case against your
explanation. What test could distinguish the two? Recording an outcome
alone leaves the expert's beliefs and procedures unchanged.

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

- Long-running local `deepr_consult_experts` calls support
  MCP Tasks (`tasks/get`, `tasks/cancel`), `notifications/progress` heartbeats,
  synchronous `idempotency_key` deduplication, and `notifications/cancelled`.
- `deepr_query_expert` defaults to `backend="local"`. An explicit `backend="api"` fails closed before provider dispatch.
- Generate a scoped fleet or host configuration via `deepr mcp seat-profile` or
  `deepr mcp host-profile openclaw`, and verify offline conformance anytime
  with `deepr mcp conformance --json`.

See [MCP Integration Guide](mcp/README.md) and [MCP Agent Guide](docs/MCP_AGENT_TEST_GUIDE.md).

### 3. Local Web Dashboard

<details>
<summary>Expert Hub demo with three seeded profiles</summary>

![Expert Hub in demo mode with Ledger, Meridian and Keel, three placeholder icons and zero presentation-ready experts](assets/expert-hub.png)

This [demo](scripts/create_demo_experts.py) uses synthetic records and
preset names. The icons are placeholders. A specialist can choose a
display name and describe a portrait after studying its subject,
or decline. A local render needs separate approval. See the
[identity and portrait checks](docs/EXPERTS.md#qualifying-a-self-portrait-for-the-expert-hub).

</details>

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
| ![Deepr Settings](assets/settings.png) | ![Historical illustrative Deepr CLI Demo (legacy promotion is now held)](assets/cli-demo.png) |

The CLI illustration above predates the current reviewed-promotion hold. It is not a live receipt; its historical hash-only TKG example is no longer an available mutation path.

</details>

---

## Research and maintenance reference

Use `deepr expert status NAME` to see where work stopped. Use
`deepr expert memory-status NAME` to distinguish retained documents, study
coverage, working positions and the temporal knowledge graph. Rebuilding
the wiki leaves the underlying evidence and reviewed history intact.

<details>
<summary>Commands for sources, revisions, identity and handoff</summary>

Replace capitalized arguments with your own values. Local generation still
requires an admitted model. Public catalog searches disclose the supplied
query or identifier.

| Task | Command and scope |
| --- | --- |
| Find an existing specialist | `deepr expert discover QUERY` searches local work and declared domains. |
| Look up metadata | `deepr expert scholarly-lookup --doi DOI` or `--pmid PMID` sends public identifiers to Europe PMC. |
| Find a work | `deepr expert discover-nemalo NAME QUERY` searches a public catalog without downloading files. |
| Retain a passage | `deepr expert retain-nemalo NAME --library DIR --asset ID --unit N` reads a local unit. `--from-json FILE` imports a capture without rechecking the bytes. See [receipts](docs/SUPPORTED_SURFACE.md#nemalo-retention). |
| Check a local library | `deepr expert sync-nemalo NAME --library DIR` previews new excerpts. Add `--apply` to retain them. |
| Study a changed source | `deepr expert study NAME --local --incremental` reuses unchanged chunks. `deepr expert brief NAME --local --delta` reconciles positions. |
| Read the evidence during a consult | Add `--allow-corpus-tools` to a single named local consult for bounded search and verified passage reads. |
| Trace a retraction | `deepr expert retraction-impact NAME --source SHA256` lists affected beliefs and positions. |
| Identify a deciding assumption | `deepr expert crux-audit NAME --from-file SPEC.json` ranks checks by their potential decision impact. |
| Review a proposed change | `deepr expert promote-beliefs NAME` previews unreviewed legacy candidates. `--apply` currently holds pending authenticated claim-level reviews and exact preview binding; existing state is unchanged. |
| Reconsider a failed decision | `deepr expert reflect-outcomes NAME --stage-playbooks` stages draft procedures for review. |
| Check identity readiness | `deepr expert profile NAME --preview` shows whether the specialist can reflect on its identity. `deepr expert portrait NAME --preview` checks a separate image step. |
| Check local capacity | `deepr capacity readiness` reports text and image readiness without generation. |
| Find an earlier exchange | `deepr expert search-conversations NAME QUERY` searches saved turns. |
| Share selected work | `deepr expert export-positions NAME` exports current positions. `deepr expert export-brief NAME --out DIR --canvas` writes a Markdown brief and JSON Canvas. |
| Reuse work across projects | Follow the [scoped handoff example](docs/EXPERTS.md#work-with-a-returning-specialist) to authorize a specific question and source scope. |
| Inspect a campaign | `deepr fleet campaign-status --manifest FILE` reads progress across specialists. |
| Check behavior under changed evidence | `deepr eval counterfactual-replay` runs four offline checks. |

</details>

---

## Capacity & Spend Boundary

Deepr enforces a non-renewing ceiling for authorized provider spend.
Local runs have no automatic metered fallback.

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
- **Local `Qwen4-35B-A3B` practitioner ablation & validation:** [Qwen4 Practitioner Ablation (2026-12-26)](docs/validation/qwen4-35b-practitioner-ablation-2026-12-26.md) and [Qwen4 Local Specialist Validation (2026-12-25)](docs/validation/qwen4-local-specialist-validation-2026-12-25.md) - `$0.00` RTX 4090 runs verifying pinned 2-shard `llama_cpp` admission, `brief_json_schema` (`3/3` grounded falsifiable positions at `114.16 tok/s`), historical hash-only TKG belief/edge promotion (now superseded as an admission path), failed-outcome reflection + playbook approval, 7-layer practitioner consult recall, and warm KV slot reuse (`2,079 -> 29` evaluated prompt tokens at `131.02 tok/s`).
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
