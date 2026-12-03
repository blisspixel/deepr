# Deepr

[![CI](https://github.com/blisspixel/deepr/actions/workflows/ci.yml/badge.svg)](https://github.com/blisspixel/deepr/actions/workflows/ci.yml)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Version](https://img.shields.io/badge/version-2.51.18-blue)](https://github.com/blisspixel/deepr/releases/tag/v2.51.18)

**Persistent domain experts built from bounded, auditable research.**

Deepr develops inspectable expert understanding from retained research,
concepts, positions, reasoning, temporal relationships, and experience. It
prefers owned local models, then proven subscription quota, with no automatic
fallback to a paid API.

Deepr is for people and agent teams making recurring decisions in domains that
keep changing. Instead of rebuilding context for every run, they consult the
same inspectable expert state through the CLI or MCP and can see what changed,
what supports a position, and what remains unknown.

An outside orchestrator is optional. It may consult Deepr as a domain advisor
through the CLI or the local-only fleet-seat profile (`deepr mcp seat-profile`).
That consultation grants no spend, mutation, or workflow authority. Deepr does
not require a particular orchestrator, and listing a seat consumer does not
certify it. The [supported surface](docs/SUPPORTED_SURFACE.md) records the
seat limits.

The expert's knowledge base connects research, concepts, explanations, and
reasoned positions. Temporal records preserve changes; readable notebooks and
memory views make the accumulated understanding inspectable. The product goal
is an expert that develops through study, judgment, experience, and reviewed
revision, then performs better on future problems. Automatic outcome-driven
learning and longitudinal proof of better judgment remain roadmap work.

**The product target is a persistent domain agent.** An expert should be a
continuing research partner with a recognizable style, evolving perspective,
temporal knowledge, readable linked notes, experience, and reusable methods.
It should choose useful inquiries and produce practical work, then carry
reviewed learning into the next problem. The
[persistent expert design](docs/design/persistent-expert-agent.md) connects these
pieces through a bounded agent loop. That integrated session is planned; it
does not yet replace the separate working commands below.

The next user-facing milestone is **preparation before advice by default**:
check developments relevant to the question and environment, reconsider the
stored perspective, then answer from a dated context. Default consultation
uses stored expert state. An experimental opt-in Python preparation slice now
checks declared package/version coordinates through bounded PyPI metadata;
explicit fresh-context maintenance remains a separate canonical update.
See the [active sequence](ROADMAP.md#active-release-plan) and
[delivery plan](docs/plans/living-expertise.md) for the baseline, preparation,
durable learning, and repeated-use evidence gates.

## Build a durable expert fleet

<p align="center">
  <img src="assets/expert-hub.png" width="100%" alt="Deepr Expert Hub showing a working roster of 49 experts, 25 of them flagship, each card exposing positions, studied findings, retained sources, and recorded stance shifts" />
</p>

The pictured roster is one operator's working set: 49 experts, 25 of them
flagship. Each card exposes positions, studied findings, retained source
counts, and recorded stance shifts from durable state. Flagship membership is
user-curated local state. This is a real local roster, not a clean-install
default and not evidence of improved judgment; grades read thin state honestly,
and `deepr expert health` will say so. See the
[validation record](docs/validation/local-workflows-2026-09-05.md).

## Turn evidence into reusable judgment

Possessing information means retaining sources, notes, and earlier answers.
Becoming more dependable means using that information responsibly: preparing
for the actual question, explaining the basis and limits of advice, and
revising when credible evidence warrants it. Accumulated expertise carries
an obligation to prepare, explain, and revise. Confidence must be earned
through evidence and judgment, not an authoritative personality or the amount
the expert remembers.

The development standard and planned consultation gates require an expert to:

- Before consequential advice, inspect the question, relevant retained
  knowledge, source freshness, known disagreements, and gaps. Explain whether
  further research could materially change the answer, within permitted limits.
- Distinguish sourced observations, interpretations, hypotheses, and
  recommendations. Attribute ideas to their sources, preserve qualifications,
  and identify cultural or disciplinary scope rather than imply universal
  consensus. A confident writing style cannot erase these distinctions.
- Challenge a misleading premise respectfully and explain when a requested
  conclusion lacks support. Reasoned dissent is part of useful advice.
- Explain revisions: which evidence changed the view, what remains valid,
  what is uncertain, and which earlier conclusions need reconsideration.
  Preserve earlier positions and the reasons for changing them.

These are acceptance requirements, not a claim that every consultation already
meets them. Current consultation uses stored state; default preparation and
complete revision lineage remain planned. The proof must include advice
followed by credible contrary evidence, a case with a misleading premise, and a
controlled comparison with a fresh baseline supplied appropriate evidence.
A maintained knowledge base alone does not demonstrate better judgment. See
the [dependability acceptance cases](docs/plans/living-expertise.md#dependability-acceptance-cases).

An expert should help explain a field: what works, when it is appropriate,
where approaches break down, and why reasonable people disagree. For Python,
that includes language and runtime behavior, computer-science fundamentals,
testing and packaging, performance, security, and the tradeoffs behind advice.
Breadth must come from retained research and demonstrated answers.

Expertise is open-book: strong source content, organized notes, and quick access
to the original references matter as much as what the model recalls. Deepr's
retained library supplies inspectable detail behind its guidance. Default live
preparation and question-directed tool use remain the next delivery gate.

The profile opens on the expert's perspective, positions and reasoning,
supporting research, questions considered, and unresolved questions. Claim-level
support estimates remain available for inspection with their basis and limits;
they do not grade the expert's overall correctness. The
[Python exemplar and profile acceptance criteria](docs/plans/living-expertise.md#python-exemplar-and-profile-acceptance)
define what a replacement screenshot must demonstrate from real retained work.
The [dated Python validation](docs/validation/python-engineering-2026-09-20.md)
includes actual Markdown, a source-linked graph, source hashes, and reviewed
answers. That example has not passed its guidance gate; it is evidence for the
next repairs, not a qualified expert advertisement.
Reports, digests, and portable exports remain regenerable views of structured
expert state.

## Keep the spend boundary visible

Local and eligible plan-quota work stay at `$0` marginal API cost. Metered work
never becomes an automatic fallback and cannot turn the local wallet into an
open check.

The aim is bounded *authorized* spend, not zero spend. No surprise bills means
no bill you did not ask for; it does not mean no bills. A cap that can be
exceeded is not a cap, and a cap you cannot raise is not a control, it is a
wall. Deepr prefers local and plan capacity because that is cheapest, not
because paid work is forbidden.

The model is the cloud-platform budget cap: a **total** ceiling, not a blank
cheque and not a recurring allowance. A one-time `$20` cap stops at `$20`
forever; `$20` per month re-arms twelve times a year and is `$240` of annual
exposure, so a non-renewing provider limit is treated as the safer posture
rather than refused for lacking a reset.

| Control | Behaviour |
| --- | --- |
| Default ceiling | `$5.00`, fail-closed |
| Raising it | `DEEPR_MAX_SPEND_CEILING_USD`, set by the operator only |
| Upper bound on a raise | `$100`, so a typo cannot authorize a fortune |
| Lowering it | Honoured, never clamped back up |
| Auditability | The ceiling in force is reported in every contract summary |

Store an OpenRouter key with a hidden prompt, never as a command argument:

```bash
deepr keys set openrouter
deepr keys list
deepr keys check --provider openrouter
deepr budget set 5
deepr budget credits add --amount 5
deepr budget authorize openrouter
```

A stored key is optional paid capacity. `budget set 5` persists the owner
ceiling and the monthly window; it is not spend authority by itself. Wallet
credits are the non-renewing `$5` cap. `budget authorize openrouter` proves
the live key limit is a provider hard stop. MCP, schedules, and automatic
fallback stay blocked. Attended `deepr research --provider openrouter` can
then run one pinned completion under the wallet and ledger.

## Capacity

| Class | Current posture |
| --- | --- |
| Local Ollama | Preferred for expert setup, maintenance, evaluation, and consultation after endpoint ownership is proven. Records $0 and does not consume wallet capacity. |
| Plan quota | Visible/read-only. No production adapter is currently execution-eligible. Claude Code is blocked because managed-policy hooks can survive safe mode; other adapters retain their existing safety blocks. Subscription auth and disabled paid overage alone do not prove process confinement. |
| Metered API | No automatic fallback. Attended `deepr research --provider openrouter` can run one pinned no-tool completion after a stored key, wallet credits, and `budget authorize openrouter`. The attended absorb path still requires verified provider prepaid-no-overage or a hard provider ceiling, plus a cumulative Deepr wallet, a separate finite job ceiling, explicit confirmation, and a durable reservation. Other metered surfaces remain gated. |

A local wallet is cumulative operator authorization, not provider credit. Paid
dispatch also requires authenticated proof of provider-side prepaid capacity or
a hard stop with overage disabled. OpenRouter's current-key limit is that hard
stop for attended one-shot research. Other metered providers stay blocked
until their account-control verifiers land. Funding a wallet, setting a
budget, or approving a prompt cannot enable those other paths.

```bash
deepr capacity
deepr research "A bounded premium question" --provider openai --model gpt-6.1-sol --preview
deepr research "Compare model families" --provider openrouter --model qwen/qwen3.8-flash --preview
deepr research "A bounded premium question" --provider openrouter --model qwen/qwen3.8-flash --limit 0.50
deepr providers openrouter-check
deepr costs doctor
```

Current `deepr research` defaults keep web search off, and the attended
OpenRouter route uses no tools. These answers use model knowledge and supplied
context; they do not check live web sources. Human and JSON previews explain
whether a tool was disabled by the caller or by the existing cost boundary.
A previewed web-search request is not an admitted execution route.

OpenRouter catalog slugs can be previewed write-free. Automatic routing, expert
routing, and evaluation stay blocked. Explicit attended research can run one
pinned completion after `deepr budget authorize openrouter`. Omitting `--model`
defaults to `qwen/qwen3.8-flash`. Frontier OpenRouter slugs stay explicit. The public route
check needs no key; the separate current-key check uses a hidden prompt by
default and makes no inference request. An explicit checkout-local `.env`
source is documented for local use. Officially valid nullable limit controls
are reported honestly. A non-renewing total cap is accepted and reconciled
against lifetime usage. A key without a finite BYOK-inclusive limit at or
below the operator ceiling remains ineligible. Key inspection does not itself
fire inference.

See [Capacity and Cost](docs/CAPACITY.md) for the operating and billing
boundary, [Models](docs/MODELS.md#openrouter-preview-catalog) for provider-route
proposals and bounded price classes, and the
[OpenRouter design note](docs/design/openrouter-metered-gateway.md) for the
execution gates that remain.

## Install

Windows PowerShell:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://raw.githubusercontent.com/blisspixel/deepr/main/scripts/install.ps1 | iex"
```

Linux and macOS:

```bash
curl -fsSL https://raw.githubusercontent.com/blisspixel/deepr/main/scripts/install.sh | bash
```

Installers use the latest verified GitHub Release wheel and preserve an existing
uv or pipx installation. Fresh installs prefer uv with the managed CPython patch pinned in [.python-version](.python-version);
pipx requires an explicitly selected stable CPython 3.11, 3.12, 3.13, 3.14 or 3.15.
Install uv or pipx first using its official instructions. The scripts do not bootstrap
pip into a user site or system Python, and refuse conflicting managed copies.
Repair, `deepr upgrade`, and uninstall keep the same tool manager. PyPI
publication is not enabled. Pushing a version tag builds the wheel, sdist,
agent plugin archive, and `SHA256SUMS`, then creates that GitHub Release in
one step with those assets attached. A published release cannot take new
assets. The installers stop with a clear error when the wheel asset is missing.

## Quick start

v2.50.19 includes the formation and knowledge commands below. Install the
latest release above or follow [Quick Start](docs/QUICK_START.md#installation-2-minutes)
for a source installation.

Before local generation, configure the **Ollama daemon user's**
`.ollama/server.json`, preserving other settings:

```json
{"disable_ollama_cloud": true}
```

Restart Ollama. Interactive servers use your home; the standard Linux system
service uses `/usr/share/ollama/.ollama/server.json` and
`sudo systemctl restart ollama`. Desktop users quit and reopen Ollama.
See [local Ollama setup](docs/QUICK_START.md#local-ollama-setup) for manual servers,
custom service users, and owned remote hardware through an SSH local forward.
`OLLAMA_NO_CLOUD` alone does not meet Deepr's persistent-proof requirement.

```bash
deepr init
deepr doctor --skip-connectivity
deepr capacity
deepr expert make "My Domain Expert" --local -d "The decisions this expert supports"
deepr expert knowledge "My Domain Expert"
deepr expert consult "What should we decide next?" --expert "My Domain Expert" --local
```

`init`, `config set`, and `keys set` save to `~/.deepr/.env` by default, which
the installed CLI reads from any working folder. Set `DEEPR_ENV_FILE` to an
explicit project file to use it ahead of the user file. `init --local-env`
creates the current folder's `.env` and prints how to select it; ambient files
are not discovered automatically. `config show` and offline doctor name the
files read. Process variables win, and services need a restart after file edits.
The selected absolute configuration paths stay fixed until that restart.

`config show` separates the research workflow route from compatibility client
defaults, and shows requested and effective budget limits with the policy reason.
Init requests $1/job, $2/day and $5/month; paid limits can remain $0 until provider
authority is verified. `budget set` changes a ceiling and does not authorize a
provider. Offline doctor counts required, advisory, optional and unverified
checks separately; skipped local proof is never readiness.

A local consult with one explicitly named expert uses `--local-model` first,
then that local profile's recorded model, then `DEEPR_LOCAL_MODEL` and installed
inventory. CLI, MCP and A2A share this order without migrating the profile.
Automatic or mixed councils keep the global model choice. Unavailable pinned
models are refused until you install the model or explicitly choose another.

Local creation now develops a research foundation: bounded free web search,
retained sources, study of mechanisms and failures, a reasoned brief, an evidence
graph, and linked Markdown. It needs an installed local model and makes no paid
API call. Formation checks capacity before research; `deepr capacity` shows
local generation proof separately from detected model presence.
`doctor --skip-connectivity` leaves that proof explicitly unchecked.
Review the build record and practical answers before relying on its
guidance. A successful build is not a qualification score.

Use `--profile-only` for an empty profile or `--no-discovery` to study only
retained UTF-8 sources. `expert build NAME` retries an incomplete foundation;
`expert knowledge NAME` regenerates its linked notebook without model calls.
Retries reuse verified completed chunks and source acquisition. `expert status
NAME` shows formation progress and an approximate ETA after measured work is
available; an unknown ETA does not start a timing probe. For a slow local run,
explicitly use `expert build NAME --max-minutes 360`, or reduce the study budget
with `--max-corpus-chars 60000`. Both options also work with `expert make --local`.
The 40-call ceiling remains; completed chunks survive a bounded run that stops.
CLI builds run in the foreground; durable detached execution is not available.

Consultation selects bounded literal excerpts around the study's cited source
anchors, including evidence later in a document. Excerpt selection preserves
source references and does not certify that a claim is supported.

See [Quick Start](docs/QUICK_START.md) and [Supported Surface](docs/SUPPORTED_SURFACE.md)
for current workflows. The [MCP Agent Guide](docs/MCP_AGENT_TEST_GUIDE.md)
covers the 37 MCP tools, dual-era `2026-07-28` protocol, and
`deepr mcp conformance`. The [Agent Plugins install guide](docs/INSTALL.md#agent-plugins-hosts)
covers the portable skill and read-only MCP package, host PATH setup, and its
isolated expert workspace. OKF export and the OpenClaw host-profile reference
are documented in [Supported Surface](docs/SUPPORTED_SURFACE.md).

Current compatibility targets are MCP `2026-07-28` with the documented legacy
eras and published Agent Plugins `1.0.0`. See the
[compatibility verification record](docs/validation/research-review-2026-09-13.md)
for tested behavior and the distinction from draft standards and host certification.

## Direction

v2.51.18 lets you record a source kind when you first retain a file. For a
question about a speaker or timestamp, retain the transcript excerpt with its
locator and build from those bytes. File absorption alone can preserve the
rule while dropping who said it and when. [Retained-source workflow](docs/QUICK_START.md#retain-a-passage-for-attribution).

v2.51.17 distinguishes Distillr search previews, ingestion metadata and read
passages during staging. [Source handoff](docs/design/distillr-source-handoff.md).

v2.51.16 shows the recorded kind of a retained passage and scopes the fetch-date
summary to sources the reader actually receives.

v2.51.15 lets modern MCP hosts read the packaged research skill and verify its files.

v2.51.14 repairs MCP discovery and confirmation, local expert build recovery,
and first-install guidance. A trusted stdio host can preauthorize gated tools
through its launch configuration. See the [release notes](docs/CHANGELOG.md#25114---2026-12-02).

`claude-opus-4-5` retires on 2027-01-22, including
`claude-opus-4-5-20251101`. The successor is `claude-opus-5-5`. Explicit
requests stay on the requested id until that date. Haiku 4.5 stays undated.

v2.51.11 records the Gemini 2.5 Pro and Flash shutdown on 2026-12-01
and explains that Anthropic research is registered, not admitted.

v2.51.10 moves new-request defaults and reference deploy allowlists
to `gpt-6.1-sol`, `gpt-6.1-terra`, `gpt-6-luna`, and `gpt-6-astra`.

v2.51.9 publishes the GitHub Release with the wheel and SHA256SUMS attached,
so the README installer works again. v2.51.8 shipped without those assets
because the release was already published before the workflow could upload.

v2.51.8 publishes the wheel, sdist, agent plugin archive, and SHA256SUMS
on a version tag, so the README installer works (#326). `deepr init --yes`
stores the default reports path as an absolute `data/reports` directory
(#327).

v2.51.7 records the Claude Sonnet 4.5 retirement on 2026-11-30, including
`claude-sonnet-4-5-20250929`. From that date the API returns
`model_shut_down`. Explicit requests stay on the requested id. Opus 4.5 and
Haiku 4.5 stay undated. That release's reference deploy allowlists named
`gpt-5.6-sol` and `gpt-5.6-terra`.

v2.51.6 upgrades the locked transitive `pyasn1` from 0.6.4 to 0.6.5. The
0.6.4 decoder has four high-severity denial-of-service advisories
(CVE-2026-119194, CVE-2026-119195, CVE-2026-119196, CVE-2026-119197). The
dashboard lock moves `follow-redirects` from 1.16.1 to 1.16.2
(CVE-2026-116689). No spend, provider, or consultation behavior changes.

v2.51.5 makes opt-in preparation importable on a clean public install by
declaring `packaging`, which it imported without declaring (#309).

v2.51.4 lets opt-in preparation complete within its output budget (#304) and
fixes three prepared-view delivery defects found by the first completed
preparation on/off comparison, which judged preparation a regression (#306):
missing Python classifiers, a Deepr label read as a source field, and no
answer date in synthesis prompts. Preparation stays opt-in pending a fresh
comparison.

v2.51.3 keeps the expert's stored evidence in the synthesis prompt beside an
opt-in prepared view (#299), and keys brief excerpts so saved briefs cite
resolvable sources. The completed 2026-10-27 diagnostic made no improvement
claim; the next step is a fresh prepared-answer comparison.

v2.51.2 keeps an expert's own positions in the synthesis prompt ahead of
uncited reference passages when a prepared layer leaves little room, and fixes
a reservation-store initialization race (#296) that could refuse a reservation
spuriously under concurrent first use. A follow-up negative control
(2026-10-28) found that a prepared layer can still crowd the expert's stored
source out of the prompt (#299), fixed in v2.51.3.

v2.51.1 stops automatic routing from selecting shut-down or retiring models
and moves executable defaults to current registered models (#292). It also
repairs how evidence reaches the answering model: retained-copy fetch times and
publishers in consult evidence, source-verified excerpts in brief synthesis,
and PyPI preparation packets with provenance, fixed field meanings and a NOT
CHECKED list. A frozen local before/after diagnostic, partly halted by an
external service stop, met its improvement rule on one exposed case only;
material advice defects remain in both arms and no improvement claim is made.
See the [2026-10-27 record](docs/validation/advice-representation-2026-10-27.md).

v2.51.0 records the reviewed 48-cell baseline and experimental opt-in Python
preparation. The baseline did not establish a practical memory benefit. The
[preparation smoke](docs/validation/prepared-consultation-2026-10-25.md) retains
one failed trial and one operationally complete trial; independent whole-answer
review still finds material advice defects. Defaults remain stored-context-only.
The [brief replay](docs/validation/brief-clarification-2026-10-25.md) records
prompt clarifications and unresolved semantic defects rather than claiming
that more retained knowledge produces better judgment.

v2.50.46 repairs installer trust with patched uv/pip selections and managed
CPython 3.15.1. Existing environments and images need an explicit refresh; see
[the repair record](docs/validation/toolchain-trust-repair-2026-10-22.md).

v2.50.45 repairs rehearsal execution identity and pre-dispatch resume refusal.
Offline mixed-outcome checks retain failures and unknown usage in the existing
artifacts. Historical runs remain inspectable; this does not collect or accept
a new S0 baseline. See [the changelog](docs/CHANGELOG.md#25045---2026-10-22).

The [next bounded sequence](ROADMAP.md#next-bounded-sequence-reviewed-2026-10-22)
now follows the prospectively reviewed replacement pilot and the shipped
S0 integrity repair, alongside dependency-security maintenance. The
[October 25 reviewed pilot](docs/validation/expert-baseline-2026-10-25.md)
completed all 48 cells without establishing a practical memory benefit.
Experimental prepared consultation is opt-in through
`deepr expert consult -e NAME --prepare-python request.json` or MCP's
`preparation` object. It checks declared Python package coordinates using PyPI
metadata without changing canonical expert state. A bounded live smoke and independent matched-answer review are recorded;
material advice defects keep default-on and semantic qualification open.

v2.50.44 repairs complete finding admission, consult form-failure reporting and
source-complete diagnostic review. It publishes the completed negative packing
comparison while retaining the shipped dependency packer. See
[the changelog](docs/CHANGELOG.md#25044---2026-10-21).

The [2026-10-20 development review](docs/validation/evidence-review-2026-10-20.md)
completed the bounded correction measurement without establishing a memory win.
The [2026-10-21 follow-up](docs/validation/evidence-followup-2026-10-21.md)
completes the packing comparison as evaluated and rejected, including a four-call
placement pilot. The task retains 208 native attempts at `$0` direct provider API
cost; review-service usage and cost remain unknown. The rejected consult guidance,
group-ordering/reservation and soft-target candidates are unshipped. Compatible
committed repairs and the shipped dependency packer remain. v2.50.44
records this closeout; release and issue acceptance records carry exact-main CI
and public-install verification.
Word adherence and brief judgment quality remain active; the scoped October25
S0 pilot measurement is complete without a memory-benefit claim.

`deepr eval correction-survival-report` provides
read-only inspection of completed diagnostics by an explicit recorded recipe
hash. Original code identity stays visible after an update; answer review
remains separate. See [the historical review contract](docs/design/correction-survival-diagnostic.md#historical-review-after-a-code-update-2026-10-20-275).

v2.50.42 adds optional local embedding routing for consult findings
(`consult.embedding_model`, off by default) and lets the correction-survival
diagnostic answer through an attested local model. No execution, spend or
write authority is widened. See
[the changelog](docs/CHANGELOG.md#25042---2026-10-19).

v2.50.41 makes evidence loss visible at both prompt boundaries. Brief
synthesis now chooses findings one lens at a time instead of dropping whole
lenses at its cap, and records what it was shown. Consult keeps each position
with the evidence it cites and names missing support per position. A new `$0`
correction-survival diagnostic traces frozen correction cases stage by stage.
No execution, spend or write authority is widened. See
[the changelog](docs/CHANGELOG.md#25041---2026-10-19).

v2.50.40 keeps concurrent expert writes from overwriting one another's
beliefs, reports progress and cancellation during long local consult, absorb
and sync runs, sizes local KV fit from each model's attention metadata, and
lets a requested consult length outrank the default cap (improved, not
resolved). No execution, spend or write authority is widened. See
[the changelog](docs/CHANGELOG.md#25040---2026-10-18).

v2.50.39 repairs terminal hierarchy, startup motion and 60-column output, and
adds an optional companion for recorded workflow states. Hide it with root
`--no-companion` or `deepr config set cli.companion off`. Production dashboard
themes and fonts comply with the existing CSP; CI captures twelve routes in
both themes against isolated `$0` synthetic state. See the
[interface validation](docs/validation/dashboard-themes-2026-10-18.md).

v2.50.38 supports maintained CPython 3.11 through 3.15, with 3.15 as the
development and managed-install default. CI covers all five minors, native
Windows/macOS installation and the three locked container builds. Node uses
24.22.1 LTS. See the [runtime decision](docs/design/maintained-runtime-support.md).

v2.50.37 adds explicit local embedding roles and profile/dimension compatibility
checks. A frozen published-label comparison leaves defaults unchanged; all
embedding attempts are recorded at `$0`. See the [comparison and limits](docs/validation/local-embedding-profiles-2026-10-18.md).

v2.50.36 records native local completion attempts at the shared transport
boundary, including refusals and failures. Durable `$0` receipts contain no
prompt or answer text. Rehearsal reuses the same recorder; no execution gate or
expert-quality claim is widened.

v2.50.35 completes experience inspection with an explicit decision review:
original advice, recorded context, delivered prompts and later observations in
one dated Markdown/JSON packet. Comparison shows input changes only. Missing
legacy evidence and unreviewed judgments stay explicit; no expert state changes.

v2.50.34 aligns first-run guidance and generated records: release installation
comes first, noninteractive setup explains `--yes` before writing config, and
storage inspection shows absolute paths. Formation reviews link only produced
records. Currentness pages deduplicate identical notes for a matched study and
keep older brief history visibly separate. Canonical history is preserved.

v2.50.33 removes shut-down models from advertised choices while preserving
explicit historical IDs and lifecycle notices. Help derives retained defaults
and preview-only candidates from their owning registries. Gemini 2.5 is marked
prior-user-only, with no claimed shutdown or verified account access. Local
setup shows download size and estimates memory fit before suggesting a model.
Reviewed defaults, historical pricing and execution gates remain intact.

v2.50.32 makes setup inspection consistent: research previews explain web-search
limits, capacity reads create no quota files, and doctor and expert inventory
provide JSON with the same stored facts as their human views. No execution or
learning authority changes.

v2.50.31 makes the expert's evidence readable: linked finding pages quote the
retained excerpts, positions show their recorded support labels, and new brief
statements distinguish studied sources, broader knowledge and reasoning. Older
perspectives remain explicitly unattributed. Consult shows the complete answer,
grounds, support, currency and pushback. Failed first builds report their actual
study and one consistent retry step; consult selects the completed build's
model. These repairs do not establish advice quality. S0 remains the next gate.

v2.50.29 makes a consult report whether its citations reach the loaded study
and a retained passage. Local synthesis uses Ollama's native chat API at the
same 16384-token window study uses, with thinking disabled. Recorded live
items, unknowns, and dissent reach the prompt or are named when the prompt
limit omits them. `dissent_preserved` reports that delivery. It does not judge
the answer, and this release does not claim the expert got better.

v2.50.28 adds a read-only currency inspection and two explicit world-time
writes. `deepr expert currency` reports which live beliefs have an unknown
end, which were affirmed in force, and which have a recorded end. Decay stays
a rank. `close-claim` and `affirm-claim` require `--yes` and a retained
reason. Consult still uses stored state and does not certify currentness.
The same patch selects `gemini-4-argon`, `gemini-3.8-flash`, and
`gemini-3.5-flash-lite`. Gemini Deep Research uses
`deep-research-max-preview-04-2026` and stays gated because that agent has no
provider spend ceiling. Older Gemini ids remain priced for historical
settlement and are not selected.

v2.50.27 points deep-research defaults at the live OpenAI substitutes.
Retired model ids still validate and keep their historical wire names. Built-in
web search stays off when a context window is larger than the reserved 128k
input ceiling.

v2.50.26 repairs core-only installation on ordinary Python 3.13 with canonical
PyYAML and checks the core CLI, MCP and YAML surfaces on Python 3.12, 3.13 and
3.14. Published v2.50.25 assets remain unchanged.

v2.50.25 repairs local setup, durable formation recovery, configuration and
execution refusals, and installer ownership. Completed local study chunks survive
interruption and are reused only when their source, prompt and model still match.
These repairs preserve the existing cost and dispatch boundaries; practical
guidance qualification remains open.

v2.50.24 hardens A2A connection parsing, MCP scoped keys and subscriptions,
transport concurrency, dashboard auth, and scraping logs.

v2.50.23 updates reviewed model pricing and provider SDKs, excludes retired
models from direct selectors, and repairs OpenRouter price-limit serialization
and overrun settlement. Unknown model variants cannot inherit registered billing
contracts. New model candidates remain gated; the `$5` ceiling and attended-only
OpenRouter scope stay in force. The development standard now requires evidence,
preparation, attribution, revision, dissent, and calibrated uncertainty.

v2.50.22 adds `deepr eval expert-value-rehearsal`: the local four-arm
rehearsal with isolated worker inputs, blinded review binding, verified
resume and assembly of the value workbook, at `$0`. It also repairs local
study prompts, which had repeated every source three times. No review or
value result is claimed; baseline acceptance remains pending. The openly
substituted [2026-10-20 diagnostic](docs/validation/replacement-rehearsal-2026-10-20.md)
answered all 48 cells at `$0`, retaining one maintenance timeout and one call
with unknown usage. No rubric was approved before collection, so it cannot
serve as the S0 baseline. Its exploratory review packet remains unlabelled.

v2.50.21 adds a local-only fleet-seat profile (`deepr mcp seat-profile`)
so an external harness or host-side router can consult experts without a
spend tool, and stops advertising Claude as an executable `$0` plan.

v2.50.20 verifies prepared source-copy inventories before controlled comparisons.
It adds no inference, research dispatch or expert-memory writes.

v2.50.19 repairs local expert creation, preserves source and consultation
evidence, and presents reasoned perspective without an overall expertise
score. Practical guidance qualification remains open; current-source
preparation before each answer is still planned.
v2.50.18 added live OpenRouter key inspection, a binding owner ceiling,
`budget authorize openrouter`, and attended one-shot research under the
wallet and ledger. v2.50.17 added `deepr keys set openrouter`. v2.50.16
added an owner-raisable local spend ceiling and a non-renewing OpenRouter
total cap, plus local Lemonade portraits and the Delve mark. v2.50.15
corrected MCP and Agent Plugins compatibility and blocked Claude plan
execution until managed-policy commands can be confined. It did not enable
skill execution or a claim that expert memory helps.

**v2.51 measurement:** the [model-reviewed October 25 pilot](docs/validation/expert-baseline-2026-10-25.md)
is complete and did not establish a practical memory benefit. It is neither
human-calibrated acceptance nor evidence of improved expertise. The preserved
comparison is one blinded four-arm evaluation of whether a maintained
expert improves repeated decisions versus fresh research, static history, and
compiled state. That measurement comes first because Deepr's product claim is
durable judgment, not a larger agent runtime. Host wiring, expert-authored
skills, and broader paid APIs wait until that evidence exists.

The comparison holds the local answering model and permitted source access
fixed. It can measure maintained state under that setup, with preprocessing
and maintenance resources reported separately; it cannot establish superiority
over frontier web research. Any further run needs new held-out replacement inputs,
a prospectively reviewed rubric and phase limits, complete generation identity,
and exact blinded review bindings. The October diagnostic cannot become S0
through retrospective grading. The
[current research reassessment](docs/research/s0-s1-practice-2026-09-24.md#reassessment-2026-10-22)
explains the remaining gaps and acceptance criteria.

After the preserved baseline, v2.52 targets preparation before advice; v2.53
targets durable temporal learning; v2.54 develops perspective and inquiry; and
v2.55 tests repeated-use value. Broader execution follows demonstrated benefit
and its own authority gates. See [what's next and why](ROADMAP.md#active-release-plan).

The [local-first runtime proposal](docs/design/local-first-agent-runtime-options.md)
considers a creator for reusable expert skills and selected OKF knowledge,
plus an optional Cloudflare companion. Local execution and canonical knowledge
remain the default; hosted observation and execution are planned and gated.

## Documentation

- [Approach contract](docs/APPROACH.md) - what the method claims, refuses, and leaves experimental
- [Supported Surface](docs/SUPPORTED_SURFACE.md) - what currently runs
- [Install](docs/INSTALL.md)
- [Quick Start](docs/QUICK_START.md)
- [Capacity and Cost](docs/CAPACITY.md)
- [Experts](docs/EXPERTS.md)
- [MCP Agent Guide](docs/MCP_AGENT_TEST_GUIDE.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Models](docs/MODELS.md)
- [Threat Model](docs/security/THREAT_MODEL.md)
- [Roadmap](ROADMAP.md)
- [Changelog](docs/CHANGELOG.md)
- [Contributing](CONTRIBUTING.md)

## Development

```bash
uv sync --frozen --extra dev --extra full
python -m pytest tests/unit/ --ignore=tests/data -q --cov=deepr --cov-report=term
python -m coverage report
python -m ruff check src/deepr/
python -m ruff format --check src/deepr/
python scripts/check_file_sizes.py
python scripts/check_ratchets.py
python scripts/check_paid_api_boundaries.py
```

Activate `.venv` before these commands as described in
[Contributing](CONTRIBUTING.md#setup). Do not run bare `pytest`: integration
tests can contact real providers. The blocking unit suite requires at least
80 percent combined statement/branch coverage, with branch measurement enabled.

## License

[Apache 2.0](LICENSE)
