# Deepr Documentation

> Model names and pricing live in the registry (`../src/deepr/providers/registry.py`),
> which is the single source of truth. AI moves fast - verify at provider
> websites and treat the registry, not prose, as canonical.

Organized by what you are trying to do: learn it, look something up, or
understand why it works the way it does.

## Getting started (learning)

1. **[APPROACH.md](APPROACH.md)** - Approach contract: claims, refusals, capacity classes, core loop
2. **[INSTALL.md](INSTALL.md)** - Installation and setup
3. **[QUICK_START.md](QUICK_START.md)** - Your first research job
4. **[EXAMPLES.md](EXAMPLES.md)** - Real-world usage examples
5. **[ROADMAP.md](../ROADMAP.md#active-release-plan)** - What is next and why (v2.51 value proof before more surface)

## Core reference (looking things up)

- **[SUPPORTED_SURFACE.md](SUPPORTED_SURFACE.md)** - Stable, experimental, gated, and portable surfaces
- **[FEATURES.md](FEATURES.md)** - Complete feature and command reference
- **[CAPACITY.md](CAPACITY.md)** - Local, plan-quota, metered API, scheduler, and no-surprise-bills behavior
- **[EXPERTS.md](EXPERTS.md)** - Domain expert system guide
- **[design/local-structured-consult-graph.md](design/local-structured-consult-graph.md)** - Eval-only bounded local expert-position graph and promotion gates
- **[MODELS.md](MODELS.md)** - Model selection and provider guide
- **[../mcp/README.md](../mcp/README.md)** - MCP server setup and tools
- **[MCP_AGENT_TEST_GUIDE.md](MCP_AGENT_TEST_GUIDE.md)** - No-surprise-cost agent test path and `deepr mcp conformance`
- **[MCP_A2A_INTEROP_CHECKLIST.md](MCP_A2A_INTEROP_CHECKLIST.md)** - Current MCP and A2A host interop review checklist

## Technical

- **[ARCHITECTURE.md](ARCHITECTURE.md)** - Technical architecture and security
- **[security/THREAT_MODEL.md](security/THREAT_MODEL.md)** - Repository threat model and severity calibration
- **[BENCHMARKS.md](BENCHMARKS.md)** - Model benchmarks, scoring methodology, results
- **[CALIBRATION.md](CALIBRATION.md)** - Measured extraction-confidence calibration (reliability curve, ECE, threshold)
- **[CHANGELOG.md](CHANGELOG.md)** - Version history

## Persistent expert planning

Read [what an expert is](design/what-an-expert-is.md), then the
[connected memory and harness design](design/persistent-expert-agent.md),
[primary-source research review](research/expert-agent-systems-2026-10-29.md), and
[active delivery sequence](../ROADMAP.md#persistent-expert-agent-delivery).
The [living-expertise plan](plans/living-expertise.md) retains promotion gates;
[ADR 0008](decisions/0008-persistent-domain-agent-boundary.md) records the
resumable domain-work boundary.

## Design notes and decisions (understanding why)

The reasoning behind contract-spanning choices, kept versioned with the code.

- **[APPROACH.md](APPROACH.md)** - Normative open-source approach contract
  (claims, refusals, capacity, epistemic state, composition).
- **[plans/AGENTIC_BALANCE.md](plans/AGENTIC_BALANCE.md)** - Cross-cutting
  principle: workflow vs agent, what deepr hardcodes vs lets the model decide
  (determinism on side-effects, not meaning).
- **[design/level-5-6-expert-maturity.md](design/level-5-6-expert-maturity.md)** -
  concrete gates for bounded self-improving experts, self-models,
  metacognitive monitoring, and the expert-fleet control plane.
- **[design/expert-next-actions.md](design/expert-next-actions.md)** -
  the `$0` structural navigator that turns current expert evidence into a short,
  argument-safe argv plan without claiming semantic maturity.
- **[design/multi-device-expert-continuity.md](design/multi-device-expert-continuity.md)** -
  the current sequential-device portability contract and staged path to
  device-partitioned, mergeable expert events.
- [Temporal memory and harness research, December 2026](research/temporal-memory-and-harnesses-2026-12-02.md) connects the three clocks, source lineage, matched baselines and a local attribution failure to the expertise gates.
- **[design/expert-event-memory-v2.md](design/expert-event-memory-v2.md)** -
  the proposed bitemporal event authority, deterministic replay, selective
  forgetting, and replica-convergence sequence.
- **[design/historically-grounded-perspectives.md](design/historically-grounded-perspectives.md)** -
  sourced Leonardo-informed and Beethoven-informed perspective lenses with a
  strict non-impersonation boundary.
- **[design/agent-harness-lessons-2026.md](design/agent-harness-lessons-2026.md)** -
  concrete lessons from current agent harnesses for run snapshots, approvals,
  steering, skill learning, and control-plane proof.
- **[design/coordination-failures-and-cheap-routing.md](design/coordination-failures-and-cheap-routing.md)** -
  how a Herdr or OpenRig seat, or a host-side cheap router, should call Deepr
  without Deepr becoming that runtime or that router.
- **[design/external-harness-investigation-bridge.md](design/external-harness-investigation-bridge.md)** -
  the projection-first integration plan for Grok Build, DeepSeek Harness,
  OpenClaw, NemoClaw, Codex, and workspace-equipped hosts without moving
  orchestration authority into Deepr.
- **[design/evidence-correlation-and-hypothesis-memory.md](design/evidence-correlation-and-hypothesis-memory.md)** -
  how Deepr uses correlation math for evidence dependence, hypothesis memory,
  freshness priority, and candidate routing without turning scores into meaning
  verdicts.
- **[design/expert-chat-capacity-backends.md](design/expert-chat-capacity-backends.md)** -
  how expert consult and chat should support local, plan-quota, and paid API
  backends without silent fallback or provider-shaped cost leaks.
- **[design/](design/)** - Design notes (the why, with literature grounding):
  belief lifecycle, temporal knowledge graph, calibration and trust,
  deterministic-vs-agentic checks, capacity waterfall, local fresh context,
  verified expert loops, hosted MCP endpoint, code health, web UI refinement.
- **[decisions/](decisions/)** - Architecture Decision Records (ADRs) and the
  [ADR log](decisions/README.md): the decision, and the alternatives rejected.

## Project direction

- **[../ROADMAP.md#active-release-plan](../ROADMAP.md#active-release-plan)** -
  dependency-gated version sequence with no calendar estimates.
- **[../ROADMAP.md](../ROADMAP.md)** - Development priorities and status (single source of truth for active work)
- **[INTEGRATIONS.md](INTEGRATIONS.md)** - First-party tool integrations (recon, distillr, primr)
- **[AGENTIC_VISION.md](AGENTIC_VISION.md)** - Agentic architecture, A2A protocol, reflection, campaigns
- **[VISION.md](VISION.md)** - Long-term direction (aspirational)

## Source of truth (avoid drift)

Volatile facts live in exactly one canonical place. Other docs link to it or
describe it qualitatively rather than restating the number, so a single update
keeps everything correct. `scripts/check_docs_consistency.py` (run in CI)
derives each number from the code and fails the build if a doc overstates it.

| Fact | Canonical home | Derived from |
|------|----------------|--------------|
| Model names / pricing | `src/deepr/providers/registry.py` | the registry itself |
| Test count, coverage gate | [../ROADMAP.md](../ROADMAP.md) "Current Status" | `tests/`, `pyproject.toml` `fail_under` |
| MCP tool count + breakdown | [../mcp/README.md](../mcp/README.md) | `src/deepr/mcp/server.py` `tool_dispatch` |
| Web page count | [FEATURES.md](FEATURES.md) | `src/deepr/web/frontend` routes |
| Skills, slash commands | [EXPERTS.md](EXPERTS.md) | `experts/commands.py`, skills dir |

The front-door [../README.md](../README.md) may quote headline counts; those
references are covered by the CI check so they cannot go stale. Secondary docs
(SECURITY, VISION, AGENTIC_VISION) should stay qualitative and link here.

## Archive

Historical docs, completed work, and superseded specifications follow the
[archive policy](ARCHIVE.md).

---

**Keeping current**: when new AI models are released, update the model registry
at `src/deepr/providers/registry.py` - never hardcode model names elsewhere. For
other volatile facts (counts, thresholds), see the "Source of truth" table
above and run `python scripts/check_docs_consistency.py` to verify docs match
the code.
