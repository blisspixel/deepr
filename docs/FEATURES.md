# Deepr Features Guide

Complete guide to Deepr features (continuously updated).

## Table of Contents

- [Setup and Capacity](#setup-and-capacity)
- [Web Dashboard](#web-dashboard)
- [Semantic Commands](#semantic-commands)
- [Context Discovery](#context-discovery)
- [Research Operations](#research-operations)
- [Real-Time Progress](#real-time-progress)
- [Research Observability](#research-observability)
- [Expert System](#expert-system)
- [Provider Intelligence](#provider-intelligence)
- [Vector Store Management](#vector-store-management)
- [Cost Management](#cost-management)
- [Queue Operations](#queue-operations)
- [Configuration](#configuration)
- [Analytics](#analytics)
- [Export and Integration](#export-and-integration)

## Web Dashboard

A local web interface for managing research operations visually. Built with React, TypeScript, Vite, and Tailwind CSS. 12 pages with code-split routing.

### Starting the Dashboard

```bash
pip install -e ".[web]"
# Set DEEPR_API_KEY in the process environment.
deepr web
# Open http://localhost:5000
```

The protected dashboard asks for the configured `DEEPR_API_KEY` before it loads
application data. A successful token is retained only for the current browser
tab and is shared by HTTP and Socket.IO. Rejected credentials, missing server
authentication, and an unreachable server have distinct recovery states. For
intentional tokenless access on the same machine, use
`deepr web --allow-unauthenticated-loopback`; this option never permits a
non-loopback bind. Never expose tokenless mode through a reverse proxy, tunnel,
or port forward because the immediate peer may appear to be loopback. See
[Dashboard Authentication Session](design/dashboard-auth-session.md)
for the bounded browser and transport contract.

### Pages

**Overview** - Landing page with active jobs, recent activity feed, spending summary, and system health status.

**Research Studio** - Configure one bounded OpenAI background research request with an o3/o4-mini model picker, priority, and web search toggle, and inspect its write-free estimate. Production metered submission is blocked pending authenticated provider account controls and current credential identity. Compatibility choices for check, learn, team, and docs remain visible but fail closed before provider work because their legacy or multi-call transactions are incomplete. The form checks OpenAI readiness and pauses submission when provider configuration or cost estimation is unavailable. Prompt and scalar configuration drafts are validated and restored from session-scoped browser storage, with visible saved, restored, invalid, and unavailable states plus explicit clearing. A saved draft is preserved until the user explicitly accepts a different URL-prefilled prompt. Uploaded file names and contents are never persisted. The Context Files selector retains local validation, but provider file submission is gated before provider work until storage lifecycle costs share the research reservation. Ctrl+Enter / Cmd+Enter follows the same readiness and budget checks as the button but cannot bypass the production freeze. Request-specific cost estimation appears as you type. Use CLI workflows for local and safety-eligible plan-quota capacity. Supports pre-filled prompts via URL query parameter.

**Research Live** - Real-time progress tracking for running jobs via Socket.IO. The browser starts with reliable HTTP polling and upgrades to WebSocket when supported. A background server poller checks the provider API every 15 seconds. Completed jobs show enriched summary with cost, tokens, model, completion date, and content preview.

**Results Library** - Browse and search completed research with sorting (date, cost, model). Result cards and pagination are semantic keyboard-accessible links and controls. Paginated grid view (12 per page). Total result count in header.

**Result Detail** - Full markdown report viewer with citation sidebar showing source URLs and snippets. Copy-to-clipboard button for the full report content. Export dropdown for downloading results.

**Expert Hub** - Opens on the explicit 25-expert flagship roster, with a toggle
for the complete standard roster. Cards show portrait, standpoint, position,
studied-finding, and retained-source readiness from durable state. Search and
sort controls navigate to individual expert profiles. Readiness describes
presentation structure, not semantic quality or correctness.

**Expert Profile** - Six tabs: Chat (the interface remains visible, but metered streaming and slash-command execution fail closed; use explicit local or plan query and consult surfaces), Claims (tracked assertions with confidence scores and source provenance), Knowledge Gaps (view gaps with EV/cost priority), Decisions (reasoning audit trail with rationale and alternatives), History (learning timeline with costs), and Skills (install/remove domain-specific capability packages). Chat includes a read-only stored-conversation sidebar when sessions exist; metered resume is gated. Each secondary view distinguishes a retrieval failure from a legitimate empty state and offers a scoped retry without hiding the loaded profile.

**Cost Intelligence** - Append-only ledger spending trends over configurable time ranges (7/30/90 days), per-model cost breakdown with charts, cumulative wallet funding and drawdown, settled-spend and active-hold exposure, live CLI thresholds, all-operation ledger total, and queue completion progress. Every CLI limit display resolves wallet, per-job, day, week, and month authority separately. Provider billing remains authoritative; offline billing-export reconciliation works, but an authenticated provider account-control verifier is not shipped. A funded wallet never makes an open postpaid account executable.

**Models & Benchmarks** - Model registry browser with provider grouping, saved benchmark results with quality rankings by tier (chat/news/research), quality charts, dry-run estimates, retained historical output, benchmark file selection, and routing configuration display. Available-only filtering requires verified provider configuration and fails closed when readiness is unavailable. All live provider validation, evaluation, and judge dispatch is gated, including direct script execution; a larger estimate cap or approval does not unlock it.

**Trace Explorer** - Inspect research execution traces. View span hierarchy with timing, cost attribution, token counts, and model info for each operation. The collapsible decision sidebar shows the reasoning audit trail, while scoped warnings and retries preserve trace data when temporal findings or decision evidence fail independently.

**Help** - API key setup guide with provider links, CLI quick reference with common commands, model tier explanations (research/news/chat), getting-started walkthrough, and the running package version.

**Settings** - Theme selection (light/dark/system), default model, web search toggle, budget limit configuration, environment info (provider, queue, storage, API key status), and demo data loader for populating the UI with sample data.

### Keyboard Shortcuts

- **Ctrl+K** - Open command palette for quick navigation to any page
- **Ctrl+Enter** / **Cmd+Enter** - Submit research from the Research Studio textarea
- Theme cycles through light, dark, and system modes via the header button

### Technical Details

- Code-split routing: each page loads independently via React.lazy and Suspense
- Real-time updates: Socket.IO with Flask-SocketIO backend push for job events, using polling first and WebSocket upgrade when supported; same-origin connections follow the actual CLI host and port, while cross-origin clients require `DEEPR_CORS_ORIGINS`
- Background poller: daemon thread checks provider API every 15s for PROCESSING jobs
- State management: Zustand for UI state, React Query for server data with automatic cache invalidation on WebSocket events
- Component library: Radix UI primitives (shadcn/ui pattern) with Tailwind CSS
- Loading states: skeleton components (CardGridSkeleton, DetailSkeleton, FormSkeleton) instead of spinners
- Charts: Recharts for cost trends, model breakdown, and utilization
- Accessibility: skip-to-content link, mobile hamburger navigation via Sheet component
- FOUC prevention: critical CSS inlined in index.html

## Semantic Commands

Deepr uses intent-based commands that express what you want to accomplish:

### Research

```bash
# Preview one exact bounded request
deepr research "Your research question" --provider openai --model gpt-6.1-sol --preview

# Specify provider and model without dispatching
deepr research "Question" --provider openai --model gpt-6.1-sol --preview

# Company site capture without provider handoff
deepr research company "Company Name" "https://company.com" --scrape-only

# Preview the exact maximum without spending
deepr research "Question" --provider openai --model gpt-6.1-sol --preview
```

Hosted file upload, scrape-to-provider handoff, file search, and vector-store
attachment are gated until upload, indexing, retention, retrieval, and
cleanup costs share the same durable reservation. Local expert source files and
local source packs remain available.

### Fact Verification

The legacy metered `deepr check` completion path is gated because its
retry loop does not yet use the shared reserve, dispatch-mark, output-ceiling,
and settlement transaction. Use one bounded `deepr research` job or a local or
plan expert consult.

### Documentation Generation

The legacy metered `deepr make docs` path is gated until its provider
call uses durable admission and canonical settlement. Existing reports remain
available as local source material.

### Strategic Analysis

The legacy metered `deepr make strategy` path is gated by the same transaction
requirement.

### Multi-Phase Learning

Metered `deepr learn` is gated because it is a multi-call campaign. For durable
expert learning, use `expert sync` or `expert absorb` with local or explicit
plan capacity.

### Team Analysis

Metered `deepr team` is gated until every perspective and synthesis call belongs
to one durable parent reservation. Use bounded expert councils with local or
explicit plan synthesis.

## Context Discovery

Find and reuse prior research to avoid redundant work and build on existing knowledge.

### Search Prior Research

```bash
# Search using a durably budgeted semantic embedding plus keyword matching
deepr search query "kubernetes deployment patterns"

# Use only the local keyword index with no model call or metered spend
deepr search query "kubernetes deployment patterns" --keyword-only

# More results with lower threshold
deepr search query "AWS security" --top 10 --threshold 0.6

# JSON output for scripting
deepr search query "machine learning" --json
```

### Index Reports

```bash
# Index new reports with durably admitted, ledgered embeddings
deepr search index

# Force re-index all reports
deepr search index --force

# View index statistics
deepr search stats

# Clear the index
deepr search clear
```

### Use Prior Research as Context

The legacy submission flow can detect related prior research through the local
keyword index before it reaches the production metered-dispatch block.
Pre-confirmation discovery never creates a metered embedding request, and none
of these compatibility examples makes a provider request:

```bash
# Automatic detection (shown before confirmation)
deepr research submit "kubernetes best practices"
# Output: "Related prior research found (2): ..."

# Skip automatic detection
deepr research submit "k8s" --no-context-discovery

# Explicitly include prior research as context
deepr research submit "update k8s findings" --context abc123

# Skip confirmation after local discovery. Provider dispatch still exits blocked.
deepr research submit "follow-up research" --context abc123 -y
```

**Stale Context Warnings:** When using `--context`, Deepr warns if the prior research is older than 30 days. Use `-y` to skip the confirmation.

## Research Operations

### Single Research Jobs

The legacy `run` command group remains visible for compatibility, but its
metered modes exit before provider construction:

```bash
# Focus mode (quick research)
deepr run focus "Your research question" --yes

# Documentation mode
deepr run docs "Document the authentication flow" --yes

# Choose model
deepr run focus "Question" --model gpt-6.1-sol --yes
```

`--preview` on the primary `deepr research` command reports the same hard
request envelope used for admission. Automatic cross-provider metered fallback
is disabled, so a failed attempt never silently spends through another provider.

**Available models:**
- `openai/gpt-6.1-sol` (current research default)
- `openai/gpt-6.1-terra` (balanced tier)

### Checking Results

```bash
# Get results from jobs command
deepr jobs get <job-id>

# List all jobs
deepr jobs list

# Filter by status
deepr jobs list --status completed

# Check job status
deepr jobs status <job-id>

# Cancel a job
deepr jobs cancel <job-id>
```

### Automatic Prompt Refinement

Always-on optimization for all queries:

```bash
# Enable in .env
DEEPR_AUTO_REFINE=true
```

**What it adds:**
- Temporal context (adds current date for recency)
- Structured deliverables
- Scope clarification
- Missing context detection

### Multi-Phase Research

Plan and review adaptive campaigns without dispatching them:

```bash
# Plan and review
deepr prep plan "Research goal" --topics 3
deepr prep review
```

Metered `prep execute`, `prep continue`, `prep auto`, auto-batch, legacy
`run project`, and legacy `run team` execution are gated. They require
one durable parent reservation that covers every nested call before they can be
re-enabled. Submit bounded research jobs one at a time meanwhile.

## Real-Time Progress

Track long-running research operations through their durable job status.

### Progress Tracking

```bash
# Read the current durable status
deepr jobs status abc123

# Open the dashboard and follow an active job
deepr web
```

The Research Live dashboard polls while a job is `queued` or `processing` and
stops when it reaches `completed`, `failed`, or `cancelled`. Deepr does not
invent percentage completion for providers that expose only lifecycle status.

## Research Observability

Request research-path evidence on a direct research run.

### Trace Commands

```bash
# Explain task routing and execution after the run
deepr research "Question" --explain

# Show the execution timeline after the run
deepr research "Question" --timeline

# Include the full trace in the completed run output
deepr research "Question" --full-trace
```

### Understanding Traces

**--explain:** Shows the task hierarchy, selected model, cost, and available
decision evidence.

**--timeline:** Shows the completed task sequence, status, duration, and cost.

**--full-trace:** Includes the complete available execution trace. These flags
apply to the direct `research` command; there is no separate `research trace`
subcommand for a queued job.

## Provider Intelligence

Monitor and optimize provider performance.

### Provider Status

```bash
# View all providers with health, circuit breaker state, auto-disabled status
deepr providers status

# List available providers and models
deepr providers list
```

### Benchmarking

```bash
# View historical benchmark data
deepr providers benchmark --history

# Preview model-eval work without provider dispatch
deepr eval new --dry-run --tier all
```

Live provider benchmark execution is gated until each request uses the
shared durable reserve, dispatch-mark, settlement, and canonical-ledger
transaction. Historical and dry-run views remain available.

### Auto-Disable & Exploration

Deepr records provider health, latency percentiles, and success metrics for
read-only inspection. Automatic cross-provider metered fallback and exploratory
dispatch are gated because each attempt needs its own approved
reservation.

View disabled providers with `deepr providers status`.

## Expert System

Create and maintain domain experts. An expert is not a list of facts and not
a document-chat wrapper: it is a maintained, self-auditing knowledge role,
modeled on what makes a cutting-edge human expert worth consulting. It holds
beliefs with provenance, confidence, and decay; a temporal knowledge graph
that can answer what changed, what is contested, and why it believes
something; explicit gaps, hypotheses, stances, and disconfirming tests as
labeled non-factual perspective state; scheduled research over time so the
knowledge tracks a moving field; and a reviewed purpose with decision use
cases and recorded outcomes so its value is measured on better repeated
decisions, not fact recall (see "An Expert Is Not a List of Facts" in the
README). Documents and research reports are evidence feeding that state, not
the product.

### Define Expert Purpose

```bash
deepr expert blueprint "Azure Architect" --template --output expert-blueprint.json
# Edit the mission, non-goals, decision use cases, source policy, and held-out cases.
deepr expert blueprint "Azure Architect" --from-file expert-blueprint.json --output expert-blueprint-preflight.json
# Only after actual review, record an operator attestation.
deepr expert blueprint "Azure Architect" --from-file expert-blueprint.json --apply --attested-by operator
```

Drafts and preflight artifacts are explicitly unreviewed, non-authoritative,
and separate from canonical blueprints. Preflight performs strict validation,
normalization, hashing, structural summaries, and a review checklist at `$0`.
An applied blueprint records an operator attestation but does not claim human
authorship or independently verified reviewer identity. It makes the expert's
intended decisions testable but cannot authorize spend, knowledge writes,
routing changes, or external actions.

### Create Expert

```bash
# Create a local expert from documents
deepr expert make "Azure Architect" --local --files docs/*.md

# Create a local-only expert profile with no provider API calls
deepr expert make "UI Experience Expert" --local --description "UI/UX for agentic research tools"

# With description and local seed files
deepr expert make "Supply Chain Expert" --local --files *.md --description "Logistics and supply chain domain"
```

Nonlocal profile setup and `--learn` fail closed pending one shared
durable parent-run budget transaction that prices hosted storage and every
nested call. Use `--local` for provider-free profile setup, then local or
explicit plan-quota maintenance.

### Preview Curriculum

API curriculum `expert plan` is gated. Use
`deepr expert next NAME --json` for a `$0` structural next-action plan until
curriculum generation uses
the shared durable run-budget transaction.

### Manage Experts

```bash
# List all experts
deepr expert list

# Get expert details
deepr expert info "Azure Architect"

# Delete expert
deepr expert delete "Azure Architect" --yes
```

### Consult an Expert

```bash
deepr expert consult "What should we verify next?" --expert "Azure Architect" --local
deepr expert consult "Which assumption is weakest?" --expert "Azure Architect" --plan claude
```

Standalone metered expert chat is hard-gated. Local and safety-eligible
explicit plan MCP query and bounded consult surfaces remain available. Claude
Code is the current executable plan example; see `deepr capacity` for typed
adapter decisions.

### Record Decision Outcomes

```bash
deepr expert record-outcome "Azure Architect" --decision-id migration-2026 --summary "Choose the migration architecture" --result mixed --observation "Availability improved, but recovery time missed its target." --attested-by operator
deepr expert outcomes "Azure Architect" --json
```

Outcome records are immutable operator-attested observations with optional
trace, belief, source, and evidence links. Reviewer identity and human
authorship are not independently verified. Corrections append and supersede an
earlier observation. No outcome automatically changes expert knowledge or policy.

### Evaluate Expert Value Over Time

```bash
deepr eval expert-value "Azure Architect" --template --output expert-value-review.json
# Complete the four-arm runs and operator semantic and protocol attestations outside the evaluator.
deepr eval expert-value "Azure Architect" --from-file expert-value-review.json --output expert-value-report.json
deepr eval expert-value "Azure Architect" --from-file expert-value-review.json --artifact-root ./eval-artifacts --output expert-value-verified.json
```

The latest operator-attested blueprint freezes the acceptance-case set. The
incomplete template requires at least two ordered, hashed source worlds and one
operator semantic attestation per acceptance case for `fresh_research`,
`static_history`, `compiled_expert`, and `maintained_expert`. Run and answer
artifacts are bound by reference and SHA-256 digest. The attestation supplies
separate 0-4 scores for correctness, source relevance, factual support, and
uncertainty calibration, plus explicit false-support, stale-belief, abstention,
retention, transfer, and outcome labels. Every semantic and protocol
attestation records `identity_verified: false` and
`human_authorship_claimed: false`.

Aggregation is local deterministic arithmetic with no model or provider calls.
Operator-attested mode does not open referenced artifacts or verify attester
identity. `--artifact-root`
explicitly recomputes all declared SHA-256 digests inside one root without
network access and fails closed on unsafe paths or mismatches. Reports keep
risk, quality, cost, and reviewer effort separate, include reproducible
paired-bootstrap intervals and cost-only break-even estimates, and explicitly
emit no superiority flag, select no winner, assess no statistical sufficiency,
make no causal claim, and change no default. Arm execution is separate and may
consume the costs recorded in the workbook.

### Gated Agentic Chat Design

The disabled interactive design includes slash commands, chat modes, and
research triggers. CLI, web, and MCP API chat fail before provider dispatch;
the capabilities below do not authorize metered execution.

**Chat Modes** configure the retained interactive design:

```bash
# Shared command syntax for the gated design:
/ask        # Quick answers, KB-only tools
/research   # Research tool configuration; execution gates still apply
/advise     # Structured consulting-style recommendations
/focus      # Requests Tree of Thoughts; does not prove execution
```

**Slash Commands** (27 total, organized by category):

| Category | Commands |
|----------|----------|
| Mode | `/ask`, `/research`, `/advise`, `/focus`, `/mode [name]` |
| Session | `/clear`, `/compact`, `/remember <text>`, `/forget <idx>`, `/memories`, `/new` |
| Reasoning | `/trace`, `/why`, `/decisions`, `/thinking [on/off]` |
| Control | `/model`, `/tools`, `/effort [low/med/high]`, `/budget [amount]` |
| Management | `/save [name]`, `/load <id>`, `/export [md/json]`, `/council <query>`, `/plan <query>` |
| Utility | `/help [cmd]`, `/status`, `/quit` |

Use `/` prefix in web, `\` prefix in CLI.

In the current release, `/tools` and `/help tools` describe a
configured inventory. Stored skills remain visible with execution blocked;
neither a listed tool nor a mode switch grants capacity. The handler makes no
provider call. `/model` reports the configured model; a legacy name argument
does not switch it. Interactive metered chat remains disabled.

**Context Compaction** keeps sessions usable over long conversations:

```bash
/compact           # Summarize earlier messages, keep recent context
```

The system also auto-suggests compaction after 30+ messages.

**Expert Council** consults multiple experts on cross-domain questions:

```bash
/council "How will AI regulation affect our cloud architecture?"
deepr expert consult "How should this agentic harness improve next?" --local
deepr expert consult "What changed in plan-quota capacity?" --plan claude --json
deepr expert consult "Which cross-domain assumption should we test?" --expert "Temporal Knowledge Graphs" --expert "Digital Consciousness" --expert "Model Context Protocol" --local --budget 0 --output ./three-expert-council.json -y
```

Selects one bounded stored-state packet per relevant expert, then runs one
synthesis over those packets. Council members do not generate independent
turns or see one another's output. The CLI form emits a versioned
`deepr-consult-v1` artifact with `--json`, or saves the full artifact only when
`--output` is explicit.
API council synthesis retains its separate bounded cost contract for
compatibility, including the transaction ceiling and 10 percent synthesis
sub-ceiling, but production dispatch is blocked before provider construction in
the current release. Consent and a positive budget do not lift that quarantine. `--local` and
`--plan <id>` use owned or explicit plan-quota synthesis and disable live
metered expert fallback when stored belief context is missing.
The MCP result also exposes `structuredContent` for JSON-object clients while
retaining text JSON for older clients.
Each run appends a local `deepr-consult-trace-v1` record with input, selected
context metadata, capacity posture, checks run, and synthesis failure events.
`deepr expert consult-traces` reviews those local records and emits sanitized
`deepr-consult-trace-candidates-v1` gap/eval candidates for failed or
low-context consults. Candidate payloads include
`deepr-consult-quality-eval-case-v1` semantic review packets with rubric
dimensions for a human or calibrated model judge. They are `$0`, read-only,
non-verdict artifacts and cannot commit beliefs.
A successful consult is not automatically a gap or graph candidate, and
discussion prose must not be absorbed as factual evidence. Review its unknowns,
create source-seeking subscriptions, and send only verified source-derived
claims through graph commit. See
[Three Expert Council And Learning Workflow](THREE_EXPERT_COUNCIL.md).

**Experimental Expert Investigation** performs the deeper local-only workflow:

```powershell
deepr expert investigate plan "What should Deepr improve next?" `
  --expert "Temporal Knowledge Graphs" `
  --expert "Digital Consciousness" `
  --expert "Model Context Protocol" `
  --local-model "qwen2.5:14b" `
  --protocol discuss `
  --learning off `
  --budget-usd 0 `
  --out .\investigation-plan.json
deepr expert investigate run .\investigation-plan.json
deepr expert investigate inspect <run-id>
```

The zero-call, zero-network plan freezes inputs and expert snapshots and shows
one aggregate budget. The default uses local inputs and frozen snapshots.
Native Ollama preserves independent positions, routes
one blinded targeted challenge, checks, and synthesizes. `deep` adds one
private revision per expert. To opt in to sending the question, expert domains
and requested URLs to public retrieval, pass `--allow-web-retrieval` on plan,
run and resume. Only that mode permits `--learning stage`, which runs claim
extraction and verification separately for each expert but writes no graph
state. Each compiler retains at most the first five model-prioritized
candidates before verification and records any dropped overflow. A blocked or
no-op envelope is a valid outcome. Extraction receives the target expert
domain, and a separate verifier model must return a positive material relevance
verdict before commit compilation. Deterministic code enforces that verdict
without deciding relevance from word overlap. Dialogue and consensus are never
evidence. The local checker is not human review, and every result
remains semantically unreviewed pending held-out comparison. Plan-quota and API
investigation capacity are planned, not shipped. Use
`deepr eval investigation --json` for the structural contract check.

`deepr expert review-consult-quality NAME TRACE_ID` records reviewed rubric
scores as a `deepr-consult-quality-review-v1` artifact. Preview is the default;
`--apply` writes the review artifact, and `--target gap`, `--target eval`, or
`--target both` can promote only accepted reviews into gap or eval artifacts.
The reviewer or calibrated judge owns semantic judgment. Deepr validates score
shape, failure-label membership, acceptance policy, and write boundaries.
```bash
deepr expert review-consult-quality "Azure Architect" consult_abc123 \
  --score uses_expert_state=5 \
  --score surfaces_uncertainty=5 \
  --score preserves_dissent=5 \
  --score actionability=5 \
  --score grounded_when_factual=5 \
  --score original_thought=5 \
  --reviewer operator \
  --decision accept \
  --target eval \
  --apply
deepr expert judge-consult-quality "Azure Architect" consult_abc123 --local-judge-model qwen2.5 --json
```
The judge command stores only validated review fields plus judge metadata. A
local Ollama judge costs `$0`. Plan-quota, arbitrary CLI, and premium API judge
requests are all blocked before process or provider construction because Deepr
cannot independently prove their billing source, overage posture, or total
cost.
`deepr mcp validate-consult` validates the no-metered consult contract without
remote dispatch. With no URL it runs a `$0` offline fixture. With `--live` it
exercises local or explicit safety-eligible plan capacity in process. With a URL
it returns `MCP_HTTP_CONSULT_VALIDATION_BLOCKED` before opening a connection,
because an endpoint's own metadata cannot prove no-metered execution.
```bash
deepr mcp validate-consult --json
deepr mcp validate-consult --live --synthesis-backend local --expert "AI Agent Harnesses" --json
```
When an expert profile exists, consult perspective context includes a bounded
read-only `self_model` block with current goals, calibration, blockers, risks,
and current-focus packet metadata.
Sync learning loop records and sync capacity wait/block payloads include the
same compact `self_model` block as read-only run context when an expert profile
is available.
`deepr expert self-model NAME --json` emits a read-only
`deepr-expert-self-model-v1` record with capabilities, limits, goals,
calibration, risks, and the bounded current-focus packet.
`deepr expert next NAME --json` emits a read-only `deepr-expert-next-v1`
action plan over claims, freshness, gaps, contradictions, and durable loop
outcomes. It routes structural evidence to argument-safe argv plans but cannot judge
semantic maturity, execute work, or change learning policy.
`deepr expert monitor NAME --json` emits a read-only
`deepr-metacognitive-monitor-v1` artifact that converts self-model risks,
failed loop runs, capacity waits, and consult trace candidates into
review-required proposals. It never applies the proposed goal, strategy, gap, or
eval changes.
`deepr expert promote-monitor NAME PROPOSAL_ID` previews one selected
gap/eval proposal, and `--apply` is required before it writes a metacognition
gap or local eval-case artifact. This keeps monitor output advisory while
making reviewed failures durable.

`deepr eval consult` runs the built-in `$0` consult harness regression suite.
It checks deterministic contracts for explicit expert routing, stored context,
synthesis section parsing, collaboration metadata, no-metered capacity posture,
dissent preservation, replayable traces, trace candidates, and semantic quality
review-case shape. It does not judge answer meaning through keyword matching.

**Task Planning** decomposes complex queries into subtasks:

```bash
/plan "Design a zero-trust architecture for healthcare"
```

The task-planning contract decomposes work into independent steps and exposes
live progress. A metered interactive session remains blocked by the chat
quarantine; the command does not override capacity policy.

**Approval Flows** protect against expensive operations:
- Free operations (KB search, standard research) auto-approve
- Moderate operations show a notification with cost
- Expensive operations (deep research above threshold, council above $3) block until the user approves or denies

These are compatibility policy tiers, not spend authority. The production
metered-dispatch quarantine wins even after approval.

### Update Expert Knowledge

```bash
# Add knowledge via topic research
deepr expert learn "Azure Architect" "Azure AI Agent Service 2026" --local
deepr expert learn "Azure Architect" "Azure AI Agent Service 2026" --plan claude

# Fill knowledge gaps proactively (ranked by EV/cost ratio)
deepr expert route-gaps "Azure Architect" --execute --scheduled --top 3

# Direct API resume is gated; saved progress remains intact.

# Absorb a completed report into permanent beliefs (verification-gated, deduped)
# The free word-overlap heuristics only ROUTE; a cheap model verdict concludes -
# it drops phrasing-level false contradictions. Every merge requires explicit
# SAME, bound to the exact pair. Disabled or unavailable verification preserves
# separate claims. Blocked merge counts do not establish that claims differ.
# Python callers can disable calls with verify_contradictions / verify_dedup;
# doing so cannot authorize lexical graph writes or merging.
deepr expert absorb "Azure Architect" <job_id> --dry-run   # preview
deepr expert absorb "Azure Architect" <job_id>             # apply

# Optional cross-vendor grounding check on absorbed claims (advisory, never blocks
# storage): a fresh-context verifier stamps a grounding_assurance level. Add
# --second-checker-plan to escalate a weak first verdict to a distinct third-vendor
# checker (built lazily, only when the first verdict is weak). Same flags on sync.
deepr expert absorb "Azure Architect" <job_id> --check-grounding --checker-plan codex --second-checker-plan claude

# Reflect through admitted local or trusted plan capacity, or wait without spend.
deepr expert reflect "Azure Architect" <job_id> --depth 2 --scheduled
```

API `fill-gaps`, provider-backed refresh or synthesis, and API compiled-claim
sync fail closed. Use local or explicit plan-quota expert paths.

### Knowledge Maintenance

```bash
# Read-only, cost-$0 audit: freshness, contradictions (recorded absorb-time
# flags + fresh heuristic detections, deduplicated), missing provenance,
# decayed beliefs, open-gap backlog, un-synthesized docs - with a recommended
# action menu (command + estimated cost + approval tier per action).
deepr expert health-check "Azure Architect"
deepr expert health-check "Azure Architect" --json

# Route open gaps to the best instrument (recon/distillr/primr/research), $0
deepr expert route-gaps "Azure Architect" --top 10

# Preview or execute through an explicit safety-eligible plan with no paid fallback.
# Specialist instruments are deferred with their command and never auto-run.
deepr expert route-gaps "Azure Architect" --execute --dry-run     # preview, $0
deepr expert route-gaps "Azure Architect" --execute --plan claude --budget 0 -y

# Stay current: subscribe to topics, sync pulls only what changed (delta
# prompts, verified absorb; idempotent per cadence window - cron-able)
deepr expert subscribe "Azure Architect" "Azure Landing Zone updates" --every 7 --budget 0.50
deepr expert subscriptions "Azure Architect"
deepr expert sync "Azure Architect" --dry-run
deepr expert sync "Azure Architect" --local -y
deepr expert sync "Azure Architect" --local --fresh-context --compile-claims -y
deepr expert sync "Azure Architect" --local --fresh-context --compile-claims --stage-compiled-claims -y
deepr expert loop-status "Azure Architect"
deepr expert loop-status "Azure Architect" --json

# Run follow-ups only when scheduled owned or prepaid capacity is ready.
deepr expert reflect "Azure Architect" <job_id> --execute-followups --scheduled --budget 0 -y
```

### Fleet Maintenance (whole roster)

Keep an entire roster of experts current as a fleet, mostly at `$0`, and run it unattended.

```bash
# Read-only $0 roster health: per expert the last run, what changed, cost,
# capacity source, last failure, and refresh cadence. Unreadable profile,
# loop-run, or subscription state sorts first and returns a typed incomplete
# result with exit 1 instead of a false zero or empty roster. A latest failed
# run also exits 1. Waiting and refresh-due state remain normal and exit 0 after
# a complete scan.
deepr fleet status
deepr fleet status --json

# Sync every due expert in one capacity-aware pass: owned/prepaid capacity first
# (local model at $0 with --local), finite per-expert budgets within a total
# ceiling, and overlap locks so a pass never collides with manual sync. The pass
# continues after an individual failure, reports mixed topic outcomes as partial
# failures, and exits 1 after rendering if any expert failed. Machine output
# includes aggregate status, status counts, safe loop-status inspection argv,
# bounded heartbeat disposition, and a structured create-expert action when
# the roster is empty. Unreadable profile or subscription state blocks before
# backend construction, including invalid root shape, subscription schema,
# numbers, and timestamps. A roster with no selected work completes before
# capacity lookup instead of reporting an irrelevant wait. Early envelopes keep
# aggregate counts internally consistent and expose the inspected size as
# roster_experts. Empty subscription stores never dispatch under --all.
# Dry-run builds topic outcomes from that same in-memory snapshot. It does not
# reload profiles or construct write-capable maintenance dependencies. Human
# output is explicitly a preview; JSON carries dry_run=true and state_changes=0.
# A --scheduled pass reports success for completed or no-work execution and
# failure for expected non-completion states such as capacity wait or operator
# cancellation. Metered sync-all execution is currently gated; --api remains
# available only with --dry-run.
deepr expert sync-all --dry-run
deepr expert sync-all --local -y
deepr expert sync-all --plan claude -y
deepr expert sync-all --scheduled -y

# Preview a host scheduler recipe without writing files or installing host state.
# Windows Task Scheduler XML and systemd units show installation commands only
# after --output writes every requested file. Existing output is preserved unless
# --force is explicit. macOS auto-selects the limited cron fallback because a
# native launchd recipe is not shipped. Every target includes an optional first
# run and diagnostics; use an absolute executable path when scheduler PATH differs.
deepr fleet install-schedule --command "deepr expert sync-all --scheduled -y"
deepr fleet install-schedule --platform systemd --output ./schedule
```

For off-box liveness, `DEEPR_HEARTBEAT_URL` remains configuration-visible so an
operator can validate the intended Healthchecks-compatible terminal success and
`/fail` shape. Put the secret value in the scheduled account's per-user Deepr
`.env`, not in a recipe or command. Only local validation is enabled:

```bash
# Local form validation only: no request, research, spend, or expert-state write.
deepr expert sync-all --scheduled --dry-run --json

# A real scheduled pass reports delivery blocked without sending.
deepr expert sync-all --scheduled -y --json
```

Configuration visibility is not delivery authority. A real pass makes no DNS or
HTTP request and reports `blocked_unmetered_external_service` with failure kind
`unmetered_external_service`, because Deepr cannot prove the endpoint's marginal
cost or billing posture. `attempted` and `delivered` remain false. Remote
delivery stays disabled until it has a finite cost envelope and canonical
accounting rather than relying on a service's marketing tier.

### Temporal Perspective Queries

```bash
# All read-side, cost-$0, also available as MCP tools for host agents.

# Re-sync: what did the expert's beliefs do since a point in time?
deepr expert what-changed "Azure Architect" --since 7d

# Open conflicts: contradiction pairs with both sides + provenance
deepr expert contested "Azure Architect"

# Introspection: why does the expert believe X? Evidence roots, confidence
# trajectory (event log), support chains (typed graph), contradictions.
deepr expert why "Azure Architect" "landing zone subscription vending"

# Recall candidate beliefs for verifier routing. It costs $0 and does not
# generate embeddings unless a future budgeted embedding path supplies them.
deepr expert semantic-recall "Azure Architect" "subscription vending guardrails" --json
# Tool: deepr_semantic_recall

# Evaluate accumulated operator-labeled recall cases as routing evidence only.
deepr eval recall-libraries --json
deepr eval recall-libraries --validation-plan --local-embedding-model nomic-embed-text --json
deepr eval recall "Azure Architect" --query-embeddings-json query-vectors.json --embedding-model nomic-embed-text --save
# recall-libraries emits deepr-recall-library-inventory-v1 or
# deepr-recall-library-validation-plan-v1. Saved evaluations emit
# deepr-recall-eval-report-v2 with hit@k, MRR, precision@k, recall@k, MAP@k,
# NDCG@k, and deterministic paired uncertainty. Preference eligibility needs
# 30 cases, complete current vectors, required metric wins, and 95 percent
# confidence lower bounds above zero. Sync also rejects the report after any
# belief or vector state-digest drift, or when runtime top-k, expert domain, or
# minimum score differs from the evaluated retrieval contract. Default sync
# routing stays lexical-first.

# MCP-only temporal edge query: filter typed edge qualifiers by valid time,
# observed time, edge type, or one belief reference.
# Tool: deepr_temporal_edges

# Derived self-model: capabilities, limits, goals, calibration, current focus.
deepr expert self-model "Azure Architect" --json

# Structural next actions: what to repair, learn, or review now at $0.
deepr expert next "Azure Architect"

# Generated EXPERT.md orientation for humans and host agents. This is a
# derived view, not canonical memory.
deepr expert memory-card "Azure Architect"
deepr expert memory-card "Azure Architect" --write

# Monitor proposals: measured failures and risks become reviewed next steps.
deepr expert monitor "Azure Architect" --json
deepr expert promote-monitor "Azure Architect" meta_abc123 --target gap
deepr expert promote-monitor "Azure Architect" meta_abc123 --target gap --apply

# Browsable derived view: beliefs by domain, conflicts surfaced, temporal edge
# qualifiers rendered, byte-stable
deepr expert digest "Azure Architect" --print
```

### Distribution

```bash
# Package an expert as an installable agentskills.io SKILL.md (Claude Code,
# Codex, Cursor, VS Code Copilot, OpenClaw, ...). Consults the expert via MCP.
deepr expert export-skill "Azure Architect"
deepr expert export-skill "Azure Architect" --print   # preview

# Export a portable OKF Markdown bundle generated from structured expert state.
# Includes index.md, log.md, concept pages, citations, relations, gaps,
# contested claims, and llms.txt discovery. Cost $0, no model call.
deepr expert export-okf "Azure Architect" ./okf/azure-architect
deepr expert export-okf "Azure Architect" ./okf/azure-architect --json

# Absorb OKF concepts through the same verified report absorber. The bundle is
# parsed as source text, then extraction, dedup, and contradiction gates decide
# what enters the belief store (grounding checks stay advisory, never blocking).
deepr expert absorb-okf "Azure Architect" ./okf/azure-architect --dry-run
deepr expert absorb-okf "Azure Architect" ./okf/azure-architect --local -y
```

### Expert Skills

Domain-specific capability packages that give experts unique tools:

```bash
# List all available skills
deepr skill list

# List skills installed on an expert
deepr skill list "Financial Analyst"

# Install a skill on an expert
deepr skill install "Financial Analyst" financial-data

# Remove a skill
deepr skill remove "Financial Analyst" financial-data

# Show skill details (tools, triggers, domains)
deepr skill info code-analysis

# Scaffold a new custom skill
deepr skill create my-custom-skill

# Validate a legacy invocation. It exits blocked before loading the tool.
deepr expert run-skill "Dev Lead" code-analysis complexity_report --args '{"code": "def foo(): pass"}'
```

**Built-in skills:** `web-search-enhanced` (data extraction), `code-analysis` (dependencies + complexity), `financial-data` (ratio calculations), `data-visualization` (tables + charts), `recon` (infrastructure/email security), `distillr` (source ingestion), and `primr` (company strategy).

Skill inventory, metadata, installation, and scaffolding remain available.
Python and MCP skill execution is quarantined before module import, process
creation, or network dispatch, regardless of declared cost or legacy allow
flags. `run-skill` validates the request and exits nonzero with
`SKILL_TOOL_EXECUTION_DISABLED`.

### Export/Import Experts

```bash
# Export expert for sharing
deepr expert export "Azure Architect" --output ./exports/

# Import expert from corpus
deepr expert import "New Expert" --corpus ./exports/azure_architect/

# OKF import is verification-gated:
deepr expert absorb-okf "Existing Expert" ./okf/azure-architect --dry-run
```

## Vector Store Management

New provider vector-store creation and research attachment are gated
until their full storage lifecycle is priced. Existing stores from earlier
releases can still be inspected and explicitly cleaned up.

### Manage Vector Stores

```bash
# List all stores
deepr vector list

# Show details
deepr vector info <vector-store-id>

# Delete store
deepr vector delete <vector-store-id> --yes
```

`deepr vector create` returns a fixed fail-closed explanation before provider
construction. Use `expert make --local --files` for a provider-free local corpus.

## Campaign Management

### Pause/Resume Controls

Mid-campaign intervention:

```bash
# Pause active campaign
deepr prep pause

# Pause specific campaign
deepr prep pause <plan-id>

# Resume most recent
deepr prep resume

# Resume specific
deepr prep resume <plan-id>
```

**Use cases:**
- Review interim results
- Adjust strategy mid-campaign
- Budget control
- Quality oversight

### Campaign Status

```bash
# View campaign status
deepr prep status <plan-id>
```

These status and pause records remain readable. New metered execution is gated
before provider work.

## Safe Eval Workflow

```bash
# Estimate only
deepr eval new --dry-run --tier all

# Local-only comparison at $0: candidates and judge all run through Ollama
deepr eval local --model qwen2.5:14b --model qwen3-coder:30b --judge-model qwen2.5:14b
deepr eval local --max-models 2 --max-prompts 2 --save

# Local-only context comparison at $0: no context vs fresh vs deep
deepr eval local-context --model qwen2.5:14b --judge-model qwen2.5:14b --save

# Legacy CLI judge options are retained, but both commands exit blocked.
deepr eval local --model qwen2.5:14b --judge-cli grok --allow-cli-judge
deepr eval local --model qwen2.5:14b \
  --judge-command "grok --prompt-file {prompt_file} --output-format plain --disable-web-search --max-turns 1" \
  --judge-name cli:grok --allow-cli-judge
```

Use `--tier all` full-catalog runs sparingly; they are for periodic baseline refreshes, not daily iteration.

`deepr eval local` is the no-provider path for comparing local Ollama models before admitting one for automatic maintenance. It runs the built-in `agentic-loops` prompt set, asks a local judge model to score each answer against the rubric, reports the winner, latency, and Deepr metered cost `$0`, and can save JSON under `data/benchmarks`. The score is routing evidence, not ground truth: the judge handles semantic quality while Deepr validates response shape, score range, cost, and prompt failures.

`deepr eval local-context` uses the same no-provider contract for a different decision: whether a model should answer a freshness task with no context, a small fresh context pack, or bounded deep context. It runs the built-in `local-freshness` prompt set, retrieves free-only context for the fresh/deep modes, asks a local judge to score answer relevance and grounding, and records source counts, citation-label validity, latency, and Deepr metered cost `$0`. This is context-routing evidence, not automatic scheduler behavior yet.

`deepr eval red-team` is the no-provider security verifier for Deepr's own
agentic boundaries. It runs built-in prompt-injection, jailbreak,
data-exfiltration, tool-spoofing, MCP handoff and loop-status read-path, and
memory trust-floor probes at `$0`, reports attack-success-rate, and exits
non-zero if a built-in attack succeeds. The metric checks boundary form,
derived read-payload leakage, and confidence ceilings only; semantic acceptance
still belongs to extraction, grounding, contradiction, dedup, and trust-floor
gates. Use `--save` to write a local `data/benchmarks/red_team_*.json` artifact
for release-to-release trend review.

`deepr eval judge-calibration NAME` is a `$0`, read-only eval that measures how
well a calibrated-model consult-quality judge agrees with a human anchor: it
pairs the latest human and latest model review of each consult trace and reports
per-dimension agreement (mean absolute error, signed bias, exact- and
within-tolerance rates) plus decision agreement, emitting
`deepr-judge-calibration-report-v1`. Agreement is not correctness, and a judge is
marked `trusted` only above a paired-trace and agreement floor. That trusted set
feeds `deepr expert consult-quality-trends --gate-untrusted-judges`, which
excludes not-yet-trusted model judges from prompt-regression selection (human
reviews always stay eligible; descriptive trend stats still cover every review).

`deepr eval grounding-correctness` makes the verification spine's promise
falsifiable: it runs the grounding checker over a curated golden set of
human-labeled `(claim, evidence, label)` entailment triples and reports whether a
SUPPORTED verdict is actually correct - `support_precision` (when it says
SUPPORTED, how often the evidence truly entails), `false_support_rate` (stamped
SUPPORTED for contradicted/unrelated evidence - the dangerous failure), recall,
abstention, per-label accuracy, and a confusion matrix, as
`deepr-grounding-correctness-v1`. `$0` on local Ollama by default; pass `--cases`
for domain-specific triples or `--checker-plan <id>` to test a plan vendor. The
model owns the entailment verdict; the scoring is deterministic against
human-curated ground truth, and the report is explicit that agreement on a
bounded set is not proof of world-truth.

Saved artifacts can feed admission directly:

```bash
deepr eval local --max-models 2 --max-prompts 2 --save
deepr capacity admit --from-eval latest --task-class sync --yes
deepr capacity admit qwen2.5:14b --from-eval data/benchmarks/local_compare_20260618_120000.json --task-class absorb
```

`--from-eval latest` resolves the newest `data/benchmarks/local_compare_*.json` artifact. Deepr only accepts zero-cost local eval artifacts, enforces score ranges, rejects failed prompt results, applies a default minimum score of `0.70`, and records the artifact summary in the machine-local admission ledger. Use `--min-score` to raise or lower the floor for a specific admission.

Automatic local routing now uses the admitted score as runtime quality evidence. A scoreless manual admission is still visible in `deepr capacity admissions`, but it does not take over `expert sync` or `expert absorb` automatically because it cannot clear the measured quality floor. Use `--local` when you want an explicit one-off override.

CLI judges are quarantined because Deepr cannot prove the external process's
billing source, overage posture, or total cost. `--judge-cli`,
`--judge-command`, and the legacy `--allow-cli-judge` flag remain parseable for
compatibility, but every CLI judge request exits before process creation. Use a
local Ollama judge.

### Evidence Evals

Three evals make expert trust measurable instead of asserted.

```bash
# Continuity: staleness honesty, abstention, contradiction-surfacing,
# what-changed exactness, and temporal edge qualifier visibility in read and
# generated digest surfaces at $0.
deepr eval continuity "AI Policy Expert"

# Red team: prompt-boundary, MCP read-path, tool-spoofing, and trust-floor probes at $0.
deepr eval red-team --json
deepr eval red-team --save

# Calibration: does extraction confidence track grounding?
# Reliability curve + expected calibration error + Platt-derived threshold.
deepr eval calibrate --from data/calibration/graded.jsonl   # $0, grades existing pairs

```

Non-dry `deepr eval new` and live provider benchmarks are gated.
Local, local-context, saved-artifact, and explicit CLI-judge evaluation paths
above remain available under their documented capacity rules.

Paid `deepr eval calibrate --corpus` is gated pending the shared
durable transaction. Continue to use `--from` with existing graded pairs at
`$0`.

Calibration uses FActScore/SAFE-style atomic claim decomposition and a strong-model grader; the threshold fit is numpy Platt scaling (no sklearn). Red-team metrics are local workflow checks over shipped boundaries, not a replacement for calibrated model judgment. The first measured curve is in [CALIBRATION.md](CALIBRATION.md); the deterministic-vs-model check boundary is in [design/checks-deterministic-vs-agentic.md](design/checks-deterministic-vs-agentic.md).

## Setup and Capacity

```bash
# Guided setup: detect keys, write .env, set a budget, choose a data dir.
deepr init                                              # interactive
deepr init --yes --budget 5 --data-dir ~/OneDrive/deepr # scripted / CI-safe

# Verify connectivity and storage; ranked next step on any problem.
deepr doctor

# See what you can actually run with: owned/prepaid capacity first.
deepr capacity            # local Ollama, plan CLIs, metered APIs + cost model
deepr capacity --probe    # actively probe local endpoint and list models
deepr capacity refresh-quota codex  # record Codex quota windows from local logs
deepr capacity refresh-quota claude # record Claude Code usage windows when configured
deepr capacity refresh-quota grok   # record Grok billing metadata when configured
deepr capacity next       # ranked next actions for making cheap capacity usable
deepr capacity next --task-class sync --context-mode fresh --scheduled
deepr expert sync "Platform Team Expert" --scheduled --fresh-context -y
deepr expert route-gaps "Platform Team Expert" --execute --scheduled --json
deepr expert reflect "Platform Team Expert" <job_id> --execute-followups --scheduled --json
deepr expert health-check "Platform Team Expert" --scheduled --json
deepr capacity --json
```

`deepr init --data-dir` writes `DEEPR_DATA_DIR` plus explicit `DEEPR_EXPERTS_PATH` and `DEEPR_REPORTS_PATH` children. `deepr init --yes` without a data directory records the default reports path as an absolute `data/reports` location. Pointing the data dir at OneDrive, Dropbox, iCloud, or another synced folder therefore relocates experts, reports, and runtime artifacts that use `DEEPR_DATA_DIR`, including queues, traces, benchmarks, observability, and several MCP databases. Use one Deepr writer or service at a time and wait for sync to finish before switching devices; generic file sync does not safely merge concurrent expert or operational state. The cost and capacity ledgers can remain machine-specific through their dedicated root overrides. See [ADR 0004](decisions/0004-one-experts-root-and-portable-data-dir.md) and the [multi-device design](design/multi-device-expert-continuity.md).

Capacity source status:

| Source | Status | Notes |
|---|---|---|
| Local Ollama | Execution works for local expert setup, local sync, deep/fresh local context, local absorb, local eval, local context eval, and scored admission | `$0` marginal cost, quality-gated before automatic routing |
| OpenAI, Gemini, Grok, Anthropic, Azure APIs | Write-free request preview and offline billing reconciliation work for supported finite envelopes | The attended absorb transaction still requires authenticated prepaid-no-overage or hard-stop proof plus a funded wallet and job ceiling; other production metered dispatch remains blocked; every supported spend source must use the canonical ledger |
| OpenRouter | Attended one-shot `deepr research --provider openrouter` after keys, wallet credits, and `budget authorize openrouter` | One pinned no-tool completion; settlement uses `usage.cost`; MCP, schedules, automatic routing, and fallback stay blocked |
| Codex, Claude Code, OpenCode, Antigravity, Grok Build, Kiro, and other plan CLIs | Claude Code execution works behind auth-mode, tool-confinement, live no-overage, and no-surprise-bills gates; the other adapters remain visible/read-only | Automatic plan routing also requires a trusted remaining-quota observation; metered-at-margin Copilot remains execution-blocked |
| CLI judge for local eval | Quarantined compatibility surface | Even `--allow-cli-judge` exits before process creation because billing source, overage posture, and total cost cannot be proven |

Local-model execution runs quality-tolerant steps at $0 against a local Ollama
endpoint. Force it with `--local`, choose explicit plan-quota capacity with
`--plan <id>`, or admit a local model so maintenance uses owned capacity.
Metered API overrides for the gated expert lifecycle surfaces do not dispatch
in the current release:

```bash
deepr expert make "Platform Team Expert" --local -d "Platform engineering knowledge"
deepr expert absorb "Platform Team Expert" report.md --local   # force local, $0
deepr expert sync "Platform Team Expert" --local --fresh-context # local model + free retrieval context
deepr expert sync "Platform Team Expert" --local --deep-context  # multi-query free retrieval context
deepr expert sync "Platform Team Expert" --local --fresh-context --compile-claims # extract, verify, apply commit
deepr expert sync "Platform Team Expert" --local --fresh-context --compile-claims --stage-compiled-claims # no-write staging

# Review local quality first, then admit it for automatic use.
deepr expert absorb "Platform Team Expert" report.md --local --dry-run
deepr eval local --model qwen2.5:14b --judge-model qwen2.5:14b
deepr eval local-context --model qwen2.5:14b --judge-model qwen2.5:14b --save
deepr capacity admit --from-eval latest --task-class sync --yes
deepr capacity admit llama3.1 --task-class absorb --days 60 --score 0.74
deepr capacity admissions          # what's admitted (and when it expires)
deepr capacity next --task-class sync
deepr capacity next --task-class sync --context-mode deep --expert "Platform Team Expert" --scheduled
deepr expert sync "Platform Team Expert" --scheduled --fresh-context -y
deepr expert route-gaps "Platform Team Expert" --execute --scheduled --json
deepr expert reflect "Platform Team Expert" <job_id> --execute-followups --scheduled --json
deepr expert health-check "Platform Team Expert" --archive-stale --scheduled --json
deepr capacity revoke llama3.1 --task-class absorb
```

After scored admission, `deepr expert sync`/`absorb` (with no backend flag) run on the admitted local model at $0 and print why. Admissions use a 90-day default expiry so they are re-earned as models change, and are machine-local (`DEEPR_CAPACITY_DATA_DIR`) since local capacity differs per machine. Use `deepr eval local --save` as the cheap review step before admitting a model, then `deepr capacity admit --from-eval latest` to turn that reviewed artifact into the admission record.

`deepr capacity next` is the guided path when the safe cheap route is not ready. It ranks the current block reason, local setup commands, latest usable eval-artifact admission, eval refresh, scheduled-job wait guidance, and honest gated status. It can preview a concrete job shape with `--expert`, `--report-id`, `--context-mode none|fresh|deep`, and `--scheduled`, but it never authorizes an API expert-lifecycle fallback. It is read-only, runs no research, and makes no provider API calls. JSON output uses the published `deepr-capacity-next-v1` payload, which scheduled sync waits embed under `capacity_next`. The outer sync wait/block response is published as `deepr-sync-capacity-gate-v1`. `deepr expert sync --scheduled` consumes the same preview automatically for due subscription syncs: when owned/prepaid capacity is unavailable, or when fresh/deep context needs local capacity, it exits successfully with a wait payload and next actions instead of spending. `deepr expert route-gaps --execute --scheduled` uses the same scheduler default for gap-fill sweeps by returning pending routes and a wait state instead of starting metered research. `deepr expert reflect --scheduled` waits before constructing the reflection evaluator, so recurring reflection follow-up jobs expose pending evaluation and follow-up work without making a metered call. `deepr expert health-check --scheduled` returns a read-only scheduler action plan that separates gated metered recommendations, confirmation-gated local writes, and ready local actions. Sync, gap-fill, reflection, and explicit health archive wait or mutation payloads include durable `loop_run` records where work or a gated mutation exists. Audit-only health action plans use published `deepr-health-check-action-plan-v2` JSON and intentionally carry no `loop_run` or pending execution state.

Local and explicit plan sync backends do not automatically have current web
context. For sync runs that need freshness, add `--fresh-context`; for broader
source coverage, add `--deep-context`. Both require an owned or prepaid sync
backend, either explicit `--local`, explicit `--plan <id>`, or an admitted local
model, so a freshness request cannot silently fall through to metered APIs.
Add `--compile-claims` when you want the source-note compiler to run semantic
claim extraction, claim verification, and verified graph-commit apply for the
sync. It persists `sync_artifacts/claim_extractions/<timestamp>_<topic>.json`,
`sync_artifacts/claim_verifications/<timestamp>_<topic>.json`, and
`sync_artifacts/graph_commit_envelopes/<timestamp>_<topic>.json`, records
prompt, schema, provider, model, capacity, cost, source-window refs, and
read-only recall context, bypasses the legacy absorber for that topic, applies
only the verified graph-commit envelope, carries verifier-supplied temporal
edge qualifiers when present, and writes
`sync_artifacts/graph_commit_apply_results/<timestamp>_<topic>.json`.
Use `--stage-compiled-claims` with `--compile-claims` to persist compiler
sidecars without applying graph commits. `--apply-compiled-claims` remains a
compatibility alias for the default compiled apply behavior and cannot run with
`--dry-run`.
Perspective deltas and belief explanations include temporal edge qualifiers
from applied graph commits as structured read-only metadata.
`deepr expert apply-graph-commit NAME ENVELOPE --dry-run --json` validates the
commit plan without writing. `deepr expert
apply-graph-commit NAME ENVELOPE --yes --json` applies verified factual
add-belief, typed-edge, gap-promotion, exploration-agenda, hypothesis, concept,
stance, and original-idea operations idempotently, emits
`deepr-graph-commit-apply-v1`, and refuses noninteractive writes without
`--yes`. `deepr-graph-commit-envelope-v1` remains the belief-only envelope;
`deepr-graph-commit-envelope-v2` adds verified gap promotions into the
metacognition gap backlog; `deepr-graph-commit-envelope-v3` adds verified
exploration agendas into the metacognition agenda backlog;
`deepr-graph-commit-envelope-v4` adds verified hypotheses into the
metacognition hypothesis backlog; `deepr-graph-commit-envelope-v5` adds
verified concepts into the metacognition concept backlog;
`deepr-graph-commit-envelope-v6` adds verified stances into the metacognition
stance backlog; `deepr-graph-commit-envelope-v7` adds verified original ideas
into the metacognition original-idea backlog; and
`deepr-graph-commit-envelope-v8` adds structured temporal qualifiers to typed
edge operations. Active original ideas then surface through memory cards,
consult context, and handoff payloads as `deepr-expert-perspective-state-v1`
perspective state rather than verified external facts. Local and non-metered
plan claim compilation is `$0`
inside Deepr; metered API and metered-at-margin plan paths require budget and
cost-ledger gates.
Deepr builds a bounded source pack first, then prepends it to the prompt and
asks the model to cite source labels. The fresh/deep retrieval path is free-only
inside Deepr: it can fetch explicit URLs and can use DuckDuckGo when `ddgs` is
installed. A configured self-hosted SearXNG endpoint
(`DEEPR_SEARXNG_URL`) is visible and configuration-readable, but dispatch is
blocked because Deepr cannot prove that its upstream engines have zero marginal
cost. Deepr does not use Brave, Tavily, or other API-key search providers. If no
fresh sources are available, the model is told to say that current context is
unavailable, and sync records no changes instead of absorbing that uncertainty
as permanent beliefs.

When a sync run uses fresh/deep context, Deepr writes a bounded JSON source pack
under the expert knowledge directory at
`sync_artifacts/source_packs/<timestamp>_<topic>.json`. The sync outcome reports
the artifact path, source count, and context mode. If the artifact cannot be
written, Deepr treats the run as failed instead of absorbing a context-grounded
answer without provenance.

Use `deepr eval local-context` before depending on fresh/deep context for
automation. The eval compares no context, fresh context, and deep context with a
local judge, then records the retrieval and citation envelope as JSON under
`data/benchmarks` when `--save` is passed. Schedulers do not consume those
context artifacts yet; scheduler rules are the next slice in
[design/local-fresh-context.md](design/local-fresh-context.md).

Plan-quota adapters execute expert maintenance and bootstrap by explicit opt-in.
`deepr expert sync NAME --plan claude`, `deepr expert absorb NAME REPORT --plan
claude`, and topic learning through `deepr expert learn NAME TOPIC --plan claude`
run through the plan-quota chat-client seam so synthesis and extraction stay on
the chosen CLI instead of silently falling back to metered APIs. `deepr expert
learn-web NAME TOPIC --plan claude` remains an explicit live-web alias. The same
non-metered path currently supports Claude Code after a live provider proof
that paid extra usage is disabled. The call uses safe mode, empty tool and MCP
surfaces, no persistence, the included `sonnet` alias, and no API credential. Codex,
OpenCode, Kiro, Grok Build, Antigravity, and GitHub Copilot remain fleet-visible
but execution-blocked until their adapters have proven tool and billing
confinement or, for metered capacity, deterministic
estimation, durable reservation, usage settlement, and canonical cost-ledger
support. `deepr capacity probe-plan <id>` validates auth and one tiny round trip
for eligible adapters; `deepr capacity refresh-quota codex` reads Codex local
session-log `rate_limits` metadata, `deepr capacity refresh-quota claude` reads
Claude Code OAuth usage plus its paid-extra-usage state, and `deepr capacity refresh-quota grok` reads
Grok billing metadata. These refreshes record conservative quota-ledger events
without running a model call. Automatic plan routing stays conservative:
selection orders local, plan-quota, and metered backends, then blocks execution
on missing or unknown quota, exhaustion, quarantine, overage, reserve-floor
breaches, unsupported task classes, missing measured quality, and metered
fallback without a budget gate.

Topic `learn` and `learn-web` share the fresh-context provenance preflight: two
fetched, content-addressed sources for search discovery or one for an explicit
URL, before any local or plan model generation. Each attempt persists portable
source-pack, manifest, source-note, and snapshot artifacts under the configured
expert root, with a durable report on successful synthesis. Failed fetches
remain diagnostic candidates instead of being counted as live sources. The
extraction model selects supporting labels per candidate, while code stores
only the selected replay pointers and rejects candidates with no valid pointer.

The intended QOL is simple: ask for a job, see the cheapest safe route, and get a
clear reason if Deepr should wait rather than pay. `deepr capacity next` is
read-only today and now accepts enough job context to preview sync context mode
and recurring scheduler intent. `deepr expert sync --scheduled` now consumes
that preview before launching due subscription syncs. `route-gaps --execute
--scheduled` now gives gap-fill sweeps the same no-surprise-spend wait behavior.
`expert reflect --scheduled` waits before reflection evaluation and follow-up
research until owned/prepaid evaluator capacity exists. A one-off metered
reflection remains gated. `expert health-check --scheduled` adds an action plan, and
`--archive-stale --scheduled` waits for confirmation instead of prompting or
mutating unless `--yes` is explicit. These scheduled wait/action-plan payloads
append `ExpertLoopRun` snapshots, include `loop_run` JSON, and are published as
versioned scheduler schemas for sync, gap-fill, reflection, health-check action
plans, and archive confirmations. Successful-run
instrumentation now covers `deepr expert sync`, non-dry `deepr expert
route-gaps --execute`, `deepr expert reflect`, `deepr expert health-check`, and
confirmed `--archive-stale`; these append loop snapshots with spend, capacity
source, verifier outcome, accepted-change metrics where applicable, and typed
stop actions when work fails, waits on a human gate, has no corrective work,
fails the verifier, or exhausts the run budget. The dashboard API now exposes
`/api/experts/{name}/loop-status`, a read-only rollup over those records with
latest run, last sync result, next scheduled action, a non-probing per-task-class
next-run capacity outlook (admitted `$0`/prepaid vs metered), a due-subscription
summary, failure, capacity source,
spend, acceptance, verifier failure metrics, and `expert_state` telemetry for
freshness, gap velocity, and contested/open claims. Host agents can already
read the durable loop state through `deepr_expert_loop_status`. Terminal loop
records now require status-compatible typed stop reasons before they can be
stored. The dashboard API also exposes `admission_contracts` for repeat demand,
automated verification, explicit budget/capacity, and failure-diagnosis state.
The CLI, MCP tool, and dashboard API share the same
`deepr-loop-status-v1` rollup payload, so host agents can validate one shape
instead of handling separate ad hoc run lists.
For downstream agents that need one stable read contract before choosing a more
specific tool, `/api/experts/{name}/handoff` and MCP `deepr_expert_handoff`
return the versioned `deepr-expert-handoff-v1` payload: profile summary,
manifest counts, bounded claims/gaps, dashboard telemetry, loop-status rollup,
OKF interchange hints, original-idea perspective-state counts, and an additive
compatibility contract. The schema is published at
[schemas/expert-handoff-v1.json](schemas/expert-handoff-v1.json).
MCP handoff and loop-status responses validate their published envelope before
dispatch and fail closed with `SCHEMA_VALIDATION_FAILED` if schema version,
kind, or required envelope fields drift.
The A2A task lifecycle uses the same contract posture: create, status, cancel,
and result-bearing task responses are stamped as `deepr-a2a-task-v1`, published
at [schemas/a2a-task-v1.json](schemas/a2a-task-v1.json), and fail closed if
their schema version, kind, lifecycle state, cost field, timestamps, or metadata
drift.
The adjacent loop-status and OKF mapping contracts are published as
[schemas/loop-status-v1.json](schemas/loop-status-v1.json) and
[schemas/okf-profile-v2.json](schemas/okf-profile-v2.json). The v2 OKF profile
targets OKF 0.2 while keeping exported Markdown derived and verification-gated.
Hosted MCP
remote-audit, scheduled maintenance, capacity, and registry contracts are also
published under [schemas/](schemas/).
The MCP HTTP transport also has an experimental scoped-key primitive:
configured key stores authenticate Bearer or `X-Api-Key` requests, enforce
key mode, expert allowlists, confirmation gates, per-key budget ceilings, and
per-key rate limits before `tools/call` dispatch, and append
`deepr-mcp-remote-audit-v1` records for remote calls with response cost
attribution when available. Metered remote tools must have deterministic
pre-dispatch estimates; scoped budget checks fail closed when that estimate is
missing. HTTP POST concurrency is capped at 32 by default and can be adjusted
with `--max-concurrency` or `DEEPR_MCP_HTTP_MAX_CONCURRENCY`.
Use `deepr mcp keys create/list/revoke` to manage those local key records, and
`deepr mcp audit list` / `deepr mcp audit summary` to review and aggregate the
local append-only remote-call audit log with key, tool, outcome, limit, and JSON
filters. Use `deepr mcp serve --http` to run the inbound MCP server over
HTTP/SSE on loopback by default. The loopback-published container recipe in
[../deploy/mcp-http/](../deploy/mcp-http/) is also executable locally, mounts
one Deepr data directory at `/data`, and bootstraps scoped keys before service
startup. Deepr's outbound `smoke-http`, URL-based `validate-consult`, and both
managed and URL-based `validate-conversation` modes are blocked before network,
server, socket, or model-executor construction pending independent cost
authority. `registration-manifest` is network-free and records that remote
smoke is blocked.

The Azure Container Apps, AWS ECS Fargate, GCP Cloud Run, and Cloudflare Worker
files under `deploy/mcp-http/` are mechanically inert reference templates only.
They are not supported deployment surfaces, are not exercised against a cloud
account, and cannot claim Deepr's ledger or `$5` ceiling bounds their compute,
storage, networking, logging, gateway, or egress charges.

See [design/capacity-waterfall.md](design/capacity-waterfall.md) for the capacity model and [design/local-fresh-context.md](design/local-fresh-context.md) for the fresh-context loop.

## Cost Management

One provider-backed REST, web, CLI, or MCP research request uses a cross-process
maximum-cost reservation and the same finite bounds at preview and dispatch.
Queued cancellation and dispatch use atomic competing transitions. Timeout and
connection outcomes settle conservatively and do not trigger an application
replay when acceptance is uncertain. Metered campaign-batch, internal fan-out,
and synchronous multi-call planning are gated until one durable parent
reservation covers every nested request.
See [design/research-cost-reservations.md](design/research-cost-reservations.md).

### Cost Estimation

```bash
# Estimate before submitting
deepr costs estimate "Your prompt"
deepr costs estimate "Prompt" --model gpt-6.1-sol
```

### Cost Dashboard

```bash
# Daily/monthly summary with budget utilization
deepr costs show

# Cost history over time
deepr costs history --days 14

# Breakdown by provider, operation, or model
deepr costs breakdown --by provider --period today
deepr costs breakdown --by model --period week
deepr costs breakdown --by operation --period all

# Cost trends with ASCII chart and anomaly detection
deepr costs timeline --days 30
deepr costs timeline --days 60 --weekly

# Per-expert cost tracking
deepr costs expert "Expert Name"

# Run tracker integrity checks (no API calls)
deepr costs doctor
deepr costs doctor --drift-threshold 0.05

# View live thresholds from canonical settled spend plus active holds
deepr costs alerts

# View effective authority or set the binding monthly budget
deepr costs limits
deepr costs limits --monthly 5
deepr budget history --limit 20
```

**Shows:**
- Daily, weekly, and monthly settled spend, active holds, exposure, and maximum authorizable headroom
- Cost breakdown by provider, operation, model, or expert
- Timeline chart with anomaly detection (days > 2x average highlighted)
- Per-expert costs: total research cost, monthly spending, budget usage, per-operation breakdown
- Live pull-based CLI thresholds at 50%, 80%, 95%, and 100%; outbound delivery remains planned
- Tracker integrity checks (ledger writable + drift vs dashboard totals) plus paid-events-vs-artifacts reconciliation via `deepr costs doctor`: every settled dollar maps to a report directory, a durable spend disposition, or remains unexplained (nonzero exit). Operators record dispositions with `deepr costs dispose` / `dispose-unexplained` and inspect parent budget journals with `deepr costs parent-budget`
- A Spend section in `deepr doctor` that errors when the month is over budget or settled spend has no surviving artifact

Cost tracking is always strict: a spend event that cannot be written durably to the canonical ledger raises instead of silently continuing. There is no lenient paid-accounting mode.

### Budget Limits

Set the binding operator budget, then optionally narrow individual windows in
the Deepr runtime environment. The tightest value always wins:

```bash
deepr budget set 5
DEEPR_MAX_COST_PER_JOB=1.0
DEEPR_MAX_COST_PER_DAY=2.0
DEEPR_MAX_COST_PER_WEEK=3.0
DEEPR_MAX_COST_PER_MONTH=5.0
```

`deepr costs limits --daily` is intentionally refused because its historical
dashboard preference did not control dispatch. Change the named environment
cap, restart Deepr, and verify with `deepr costs limits`.

## Queue Operations

### Queue Management

```bash
# List all jobs
deepr queue list

# Filter by status
deepr queue list --status completed
deepr queue list --status failed

# Limit results
deepr queue list --limit 20

# Queue statistics
deepr queue stats

# Watch in real-time
deepr queue watch
```

### Queue Sync

Sync all job statuses with provider:

```bash
# Update all active jobs
deepr queue sync
```

**What it does:**
- Checks all pending jobs with provider
- Updates local status
- Tracks cost/token usage
- Doesn't download results (use `get --all` for that)

## Configuration

### Validation

```bash
# Validate configuration
deepr config validate
```

**Checks:**
- API keys present
- Directory structure
- Budget limits
- API connectivity
- Provider initialization

### Display Configuration

```bash
# Show current settings (sanitized)
deepr config show
```

**Shows:**
- Provider type
- API key (masked)
- Storage paths
- Budget limits
- Default model

### Update Configuration

```bash
# Set configuration value
deepr config set DEEPR_AUTO_REFINE true
deepr config set DEEPR_MAX_COST_PER_JOB 5.0

# CLI UX settings (preferred aliases)
deepr config set cli.animations light
deepr config set cli.branding auto
deepr config set cli.companion off
```

Supported CLI UX values:
- `cli.animations`: `off`, `light`, `full`
- `cli.branding`: `off`, `on`, `auto`
- `cli.companion`: `off`, `on`

Notes:
- `cli.animations` maps to `DEEPR_ANIMATIONS`
- `cli.branding` maps to `DEEPR_BRANDING`
- `cli.companion` maps to `DEEPR_COMPANION`; persisted changes apply on restart
- Legacy direct env keys still work (for example `DEEPR_ANIMATIONS=light`)
- `consult.embedding_model` maps to `DEEPR_CONSULT_EMBEDDING_MODEL`. Naming an
  installed local Ollama embedding model (for example `nomic-embed-text:v1.5`)
  makes consult fuse lexical finding routing with local embedding similarity
  at `$0`; unset, routing stays lexical. Similarity only chooses candidates.
  See [the design note](design/consult-embedding-routing.md).
- Startup banner controls:
- `DEEPR_BANNER_MODE=off|static|light|full`
- `DEEPR_BANNER_DURATION=<seconds>` (animated modes only; default 0.6s, bounded 0.3-6s)
- `DEEPR_BANNER_FPS=<frames>` (bounded 1-12; default 12)

The palette-based mark and wordmark reveal once on the first interactive
startup or setup, then stay static. Reduced motion, `NO_COLOR`, CI and dumb
terminals stay static; screen readers, legacy encodings and narrow windows
get a compact signature. Help and redirected output never show it. An explicit
banner or branding opt-out wins over a force-show request.

Brim is an optional four-row terminal companion beside the interactive prompt,
active study/build progress and the consult footer. It appears only on a TTY
at least 80 columns wide, and hides in CI, dumb terminals, screen readers and
JSON output. `DEEPR_COMPANION=off` or root `--no-companion` hides it immediately;
`deepr config set cli.companion off` persists the opt-out for later processes.
NO_COLOR and reduced motion keep poses static. Only active work refreshes, at
most four times per second. Consult skepticism projects the displayed Pushback
rows; success projects recorded completion or fully anchored study counts.
Answers, budgets, evidence and knowledge writes keep their existing behavior.

## Analytics

### Usage Analytics

```bash
# Weekly report (default)
deepr analytics report

# By period
deepr analytics report --period today
deepr analytics report --period week
deepr analytics report --period month
deepr analytics report --period all
```

**Includes:**
- Success/failure rates
- Cost analysis
- Model performance comparison
- Timing metrics
- Recommendations

### Trends

```bash
# Daily trends over past week
deepr analytics trends
```

**Shows:**
- Jobs per day
- Completions per day
- Cost per day

### Failure Analysis

```bash
# Analyze failed jobs
deepr analytics failures
```

**Provides:**
- Common error patterns
- Affected models
- Recent failures
- Actionable insights

## Export and Integration

### Export Research

```bash
# Print the stored result for a completed job
deepr jobs get <job-id>
```

Completed reports remain under the configured reports root, which defaults to
`data/reports/`. Deepr currently has no `jobs export` subcommand.

### Cancel Jobs

```bash
# Cancel running job
deepr jobs cancel <job-id>
```

The command exits successfully only after Deepr confirms cancellation,
cost-reservation closure, and provider-resource cleanup. On a nonzero exit, inspect `deepr jobs status
<job-id>` before retrying.

## Command Reference

### Global Options

```bash
deepr --version    # Show version
deepr -h           # Short help
deepr --help       # Full help
```

### Semantic Commands (Primary Interface)

```bash
deepr research     # Write-free preview; attended OpenRouter one-shot after authorize; other metered dispatch stays blocked
deepr learn        # Metered multi-phase execution gated
deepr team         # Metered multi-perspective execution gated
deepr check        # Legacy metered completion gated
deepr make docs    # Legacy metered completion gated
deepr make strategy # Legacy metered completion gated
deepr expert       # Domain expert management
deepr skill        # Expert skill management
```

### Supporting Commands

```bash
deepr run          # Low-level compatibility modes; production metered dispatch is blocked
deepr jobs         # Job management (list, status, get, cancel)
deepr vector       # Inspect and clean existing provider vector stores
deepr prep         # Campaign preview/status; new metered execution is gated
deepr costs        # Cost estimation and dashboard (show, history, breakdown, timeline, alerts, expert)
deepr config       # Configuration
deepr analytics    # Usage analytics
deepr doctor       # System diagnostics
deepr web          # Start web dashboard
```

### Help for Commands

```bash
deepr <command> --help
deepr research --help
deepr expert --help
deepr make --help
```

## Advanced Usage

### Combining Features

```bash
# Create expert from documents
deepr expert make "Domain Expert" --local --files docs/*.md
deepr expert consult "What should we verify?" --expert "Domain Expert" --local

# Batch operations
deepr jobs list --status completed
```

### Automation

```bash
# Daily batch job
deepr jobs list --status queued

# Cost monitoring
deepr costs show
```

### Best Practices

1. **Use semantic commands** for intuitive workflows
2. **Create local experts** for document-based consultation
3. **Monitor costs** regularly with analytics
4. **Use one bounded research job at a time** until parent-run campaigns ship
5. **Validate config** with `deepr doctor`
6. **Export important results** in multiple formats

## Integration Patterns

### CI/CD Integration

```bash
# In CI, preview before any explicit bounded run
deepr research "Release notes" --provider openai --model gpt-6.1-sol --preview
# Check job status
deepr jobs list --status completed
```

### Batch Processing

```bash
# Preview multiple queries without reservations or provider requests
for query in "query1" "query2" "query3"; do
  deepr research "$query" --provider openai --model gpt-6.1-sol --budget 1 --preview
done

# Check results
deepr jobs list
```

Preview iterations are write-free and create no reservation or provider
request. Metered auto-batch execution remains gated.

### Knowledge Management

```bash
# Build expert from knowledge base
deepr expert make "KB Expert" --local --files knowledge_base/*.md
deepr expert consult "Summarize current gaps" --expert "KB Expert" --local
```

## Troubleshooting

### Common Issues

**API key not found:**
```bash
deepr doctor              # Check configuration
deepr config show         # View current settings
```

**Job not completing:**
```bash
deepr jobs list           # Check job status
deepr jobs status <job-id>  # Detailed status
```

**High costs:**
```bash
deepr analytics report --period month
deepr costs breakdown --period week
# Consider using o4-mini model for routine queries
```

**Failed jobs:**
```bash
deepr analytics failures
deepr jobs list --status failed
```

## Next Steps

- Read [INSTALL.md](INSTALL.md) for setup
- See [ROADMAP.md](../ROADMAP.md) for upcoming features
- Check [CHANGELOG.md](CHANGELOG.md) for latest changes
- Visit [README.md](../README.md) for quick start
