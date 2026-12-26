# Expert system reference

Deepr experts are persistent structured knowledge roles. Canonical state holds
beliefs, evidence, confidence, contradictions, temporal qualifiers, gaps,
perspective state, playbooks, outcomes, and loop records. Digests, memory
cards, handoffs, and skill exports are derived views.

## Read before answering

1. List experts and select a domain-relevant role.
2. Inspect its profile, beliefs, gaps, freshness, and grounding assurance.
3. Use one explicit local `$0` read-only query turn (`backend="local"`).
4. For cross-domain work, use a bounded local council (`synthesis_backend="local"`) and preserve disagreements.
5. Treat low confidence, stale evidence, and contested beliefs as visible
   uncertainty, not as an instruction to launch paid research automatically.

## Confidence is not truth

Confidence is evidence-conditioned state with trust floors and decay. It can be
useful for routing review, but it does not prove correctness. Report:

- source and observation time;
- whether support is same-vendor, cross-vendor, or unverified;
- contradictions and disconfirming signals;
- missing evidence and known gaps;
- whether semantic answer quality has human or calibrated-model review.

## Read-only consultation

`deepr_query_expert` works in the current release with `backend="local"`,
`agentic=false`, and explicit admitted local capacity (Ollama or pinned
`DEEPR_LLAMA_CPP_LAUNCH_RECEIPT`). All production plan-quota adapters are
execution-blocked. The turn compiles stored context and cannot write beliefs or
start tools.

`deepr_consult_experts` consults one or several experts with local synthesis
(`synthesis_backend="local"`). The output includes roster, perspectives,
agreements, disagreements, capacity, cost, trace, and host-action boundaries.
It is advice, not authority to mutate projects or expert state.

## Updating an expert

Use explicit `--local` workflows (`expert make --local`, `expert sync --local`,
`expert absorb --local`, `expert retain-nemalo`). A report is input evidence;
permanent changes require explicit verification and apply boundaries, and
derived artifacts never become canonical by editing them.

Do not claim that conversation alone caused continuous learning. Production
plan-quota workflows, standalone metered chat, API synthesis/refresh, metered
gap fill, metered reflection, API sync, and autonomous research stay gated.

## Local busy handling

Scheduled local work may persist a waiting result when GPU contention is
confirmed. Preserve the requested command and returned retry time. Deepr uses a
bounded 30-minute, 2-hour, then 6-hour retry cadence and does not sleep inside
the running command or switch capacity silently.

## Safety boundary

Deterministic code owns schemas, budgets, side effects, locks, provenance,
idempotency, and apply operations. Calibrated model or human judgment owns
semantic support, contradiction, deduplication, atomicity, and synthesis. A
lexical check may route a review but cannot decide truth.
