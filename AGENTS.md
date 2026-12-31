# Deepr

Multi-provider research automation that previews explicit local, plan-quota, and bounded API capacity, dispatches only when capability and cost are proven, and builds persistent domain experts from research, concepts, reasoned positions, source-linked knowledge, temporal history, and reviewed learning. Claim support estimates do not grade expertise; currentness and useful guidance require evidence. Global cheapest-first routing and automatic metered fallback are not shipped. See [README.md](README.md), [ROADMAP.md](ROADMAP.md) (active work), [docs/APPROACH.md](docs/APPROACH.md) (method contract), [docs/SUPPORTED_SURFACE.md](docs/SUPPORTED_SURFACE.md) (what runs today), and [CONTRIBUTING.md](CONTRIBUTING.md) (operating manual and Definition of Done).

## Layout and seams

Three layers under `src/deepr/`: kernel (`core/`, `providers/`, `queue/`, `routing/`, `observability/`), primitives (`experts/`, `services/`, `tools/`, `storage/`), and interfaces (`cli/`, `web/`, `mcp/`). Reuse the owning seam before adding another implementation:

- `config.py`: configured data, expert, report (`load_config()["results_dir"]` / `DEEPR_REPORTS_PATH`), and queue roots. Never hardcode `reports/`.
- `experts/profile_store.py`, `experts/beliefs.py`: profile and belief authority; `utils/atomic_io.py`: atomic files and locked durable JSONL appends.
- `experts/paths.py`, `experts/corpus_store.py`, `experts/formation.py`: expert identity, retained source bytes, and shared CLI/dashboard builds. `experts/consult_context.py` and `experts/consult_prompt.py` own evidence delivery; `experts/knowledge_wiki.py` owns derived linked Markdown.
- `providers/registry.py`, `backends/`, `experts/cost_safety.py`: model metadata, capacity admission, and spend authority. Interfaces do not create bypasses.
- `mcp/protocol_compat.py`, `mcp/protocol_dispatch.py`: shared wire validation and dispatch across transports; `skills/agent_plugin.py`: package validation.
- Sources of truth: `ROADMAP.md` for active work, `docs/APPROACH.md` for method claims, `docs/SUPPORTED_SURFACE.md` for shipped behavior, `docs/CHANGELOG.md` for releases. Source, tests, configuration, and lockfiles outrank stale prose.
- Agent scratch directory: `.agent/` (gitignored). Keep logs, intermediate research, codegraph indexes, and session handoffs there; never store credentials.

<!-- agent-baseline v1. Shared across repositories. Edit the canonical copy, not this block. -->
## Working agreements

### Start tidy, stop tidy
Work here may come from several agent tools, and sessions can end partway through a task.
- **Check first.** Before new work, run `git fetch --prune`, then check `git worktree list`, local and remote branches, and open PRs. Finish, merge or park leftover work instead of starting a parallel attempt. Squash merges hide merged work from ancestry, so check PR state, not only `git branch --merged`.
- **Checkpoint and hand off.** Commit and push at meaningful checkpoints. Before stopping, leave a short handoff note in the PR or commit message saying what is done and what is next.
- **Keep the tree clean.** Fixtures, scratch scripts, logs and generated output go only in the designated test or temp locations or this repository's gitignored agent scratch directory. Remove scratch artifacts before finishing.
- **Leave no orphans.** Merge promptly, delete merged branches, and close finished PRs and issues. Remove a worktree or branch only once its work is merged or pushed, never with `--force`. Run `git worktree prune` for entries whose directories are gone.
- **Goal state.** One `main` with CI passing. Never leave `main` red or work stranded on a side branch.
- **Ask when unclear.** If it is unclear whether leftover work should be finished, kept or removed, stop and ask instead of guessing.

### Evidence over assertion
- Done means the repository's own checks pass on the exact revision and the evidence matches the claim: a test, a smoke run, a measurement. Say which commands ran and what they showed.
- The author of a change never certifies its own work. Tests you wrote or changed are judged by CI or an independent reviewer, not by your summary.
- Never weaken, skip or delete a check, test or lint rule to get green. Fix the root cause, or stop and report.

### Stay current
- Use the latest stable release of dependencies, toolchains, actions and base images. Pins and lockfiles exist for reproducibility and are bumped by automation; they are never a reason to stay on an old version.
- Never downgrade or pin back to make CI pass. A hold needs a reason, a linked upstream issue and an expiry date, and is tracked as debt.
- Fix security advisories by updating.

### Privacy, spend and CI
- Privacy first: no telemetry, analytics or phone-home code. Network calls only for the product's stated purpose.
- No paid service calls, cloud resources or new spend without the owner's explicit approval. Add a dependency only with a stated need.
- Private repositories run CI only on the self-hosted runners, with no hosted fallback. Public repositories never use self-hosted runners.
- Never cancel CI runs, and never set `cancel-in-progress: true`.

### Writing and attribution
- No AI or tool attribution anywhere: no `Co-authored-by` trailer naming a tool, model or bot, no "Generated with" lines, and no tool names as credit in commits, PRs, issues, release notes, comments or docs.
- No em dashes, en dashes or emoji in anything written to the repository or forge.
- Instruction files name no individuals. Say "the owner" or "the maintainer".
<!-- end agent-baseline v1 -->

## Verify

Toolchain pins live in `.python-version`, `pyproject.toml`, `uv.lock`, `src/deepr/web/frontend/package.json`, `src/deepr/web/frontend/package-lock.json`, and `.github/workflows/ci.yml`. Do not restate version numbers here.

Install from the lockfile and activate `.venv` before running commands (on Windows, `. .venv/Scripts/Activate.ps1`; `[dev]` alone omits `[full]` imports required by test collection):

```bash
uv sync --frozen --extra dev --extra full
python -m pytest tests/unit/ --ignore=tests/data -q --tb=short -n auto --cov=deepr --cov-report=term-missing
python -m coverage report
python -m ruff check src/deepr/
python -m ruff format --check src/deepr/
python scripts/check_file_sizes.py
python scripts/check_ratchets.py
python scripts/check_paid_api_boundaries.py
python scripts/check_docs_consistency.py
python -m mypy --python-version "$(python -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')" --strict --no-warn-unused-ignores --ignore-missing-imports src/deepr/core src/deepr/providers src/deepr/mcp src/deepr/security src/deepr/queue src/deepr/storage src/deepr/tools src/deepr/routing src/deepr/worker src/deepr/webhooks src/deepr/a2a src/deepr/skills src/deepr/backends src/deepr/agents src/deepr/evals src/deepr/observability src/deepr/services
```

- CI also checks the minimum-supported Python floor environment described in `CONTRIBUTING.md`. Do not widen coverage omits, lower `fail_under`, or add `# type: ignore` to make a gate pass.

- Do not run bare `pytest`: `tests/integration/` hits real providers and can hang without keys. The unit suite must pass with no API keys, no `.env`, and outbound sockets blocked. `xfail` is disallowed in CI.
- Coverage enforces the threshold in `pyproject.toml` (`fail_under`, branch measurement enabled); do not lower it or widen omits. New code ships with tests; every bug fix ships with a regression test.
- For frontend changes, run from `src/deepr/web/frontend`: `npm ci`, `npm audit --audit-level=high`, `npm run lint`, `npm test`, `npx tsc --noEmit`, `npx vite build`, and the existing browser checks (`node qa/local-ui.mjs`, `python scripts/check_dashboard_themes.py`).
- For protocol or package changes, run conformance (`deepr mcp conformance --json`) and the clean-wheel stdio smoke scripts from `.github/workflows/ci.yml`.

## Repository gates

- **Rules vs agentic:** Read [docs/plans/AGENTIC_BALANCE.md](docs/plans/AGENTIC_BALANCE.md) before adding a rule or making a surface agentic, and update it when a boundary moves. Determinism guards form and side effects (schema, types, ranges, spend, writes, flowchartable control flow); calibrated model judgment owns meaning (contradiction, grounding, atomicity, dedup). Lexical checks may route but never conclude.
- **No unpaid/unattended paid API calls:** Never make paid API calls in development, tests, or incidental tool use. Unattended metered dispatch stays quarantined even when consent or budget flags are supplied. Attended `deepr research --provider openrouter` (one pinned no-tool completion after a stored key, owner ceiling, wallet credits, and `deepr budget authorize openrouter`) is the only live paid CLI path; MCP, schedules, and automatic fallback stay blocked. Active examples keep the binding monthly ceiling at `$5` or less.
- **Honest capacity posture:** Local Ollama (`expert make/sync/absorb --local`, `eval local`, `capacity admit`) works after ownership and cloud-disable proof. All production plan-quota adapters are currently execution-blocked (Claude Code managed-policy hooks survive safe mode; see [docs/design/claude-managed-policy-containment.md](docs/design/claude-managed-policy-containment.md)). Plan-quota tests exercise dormant wiring via synthetic adapters and real-registry refusal via unchanged production adapters. SearXNG search, off-box heartbeats, CLI judges (`--allow-cli-judge`), and Python/MCP `expert run-skill` stay blocked. Distinguish works now, visible/read-only, and planned.
- **Spend and derived views:** The cost ledger is append-only; every spend source writes it. Digests, wikis, reports, and `SKILL.md` exports are regenerable derived views, never canonical state.
- **Preparation, attribution, and revision:** Before consequential advice, inspect stakes, retained evidence, dates, versions, disagreements, and gaps without widening authority. Keep observations, interpretations, hypotheses, and recommendations distinct; enable respectful reasoned dissent; preserve revision history canonically. Quality claims require retained sources, hashes, observation times, delivered context, and accountable review (see [docs/plans/living-expertise.md](docs/plans/living-expertise.md)).
- **Issue closeout and merges:** Before manually closing an issue or merging an auto-closing PR, comment on the issue with code/PR links, exact checks run and results, user-visible outcomes against acceptance criteria, skipped checks, and material limits. A merge does not establish release, deployment, or semantic quality. Follow conventional commits, title-only squash merges, exact-head CI, and the release workflow in [CONTRIBUTING.md](CONTRIBUTING.md#branches-merges-and-hygiene).
- **Module shape and platform:** Avoid god-files and confetti splits; extract only named seams with tests (see [docs/design/module-shape-and-readability.md](docs/design/module-shape-and-readability.md)). Windows is a first-class platform: preserve UTF-8 handling and cross-platform paths. Keep workflow runs non-cancellable (`cancel-in-progress: false` only on real shared resources; enforced by unit tests).

## Deeper docs

- [docs/APPROACH.md](docs/APPROACH.md) - method claims and refusals
- [docs/SUPPORTED_SURFACE.md](docs/SUPPORTED_SURFACE.md) - executable surface today
- [docs/plans/AGENTIC_BALANCE.md](docs/plans/AGENTIC_BALANCE.md) - determinism vs model judgment
- [docs/plans/living-expertise.md](docs/plans/living-expertise.md) - living-expertise delivery gates
- [CONTRIBUTING.md](CONTRIBUTING.md) - workflow, Definition of Done, and release discipline
