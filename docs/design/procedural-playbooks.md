# Review-Gated Procedural Playbooks (S3 Seam)

Status: shipped v1 canonical store, CLI, knowledge linter, derived wiki projection, and read-only Web v2 inspection (2026-12-14).

## Problem

Domain experts accumulate two distinct forms of reusable understanding:

1. **Declarative understanding** (concepts, findings, beliefs, reasoned positions, temporal history).
2. **Procedural investigation methods** (how to verify a lockfile, audit a release, diagnose a failure mode, or evaluate a recurring class of evidence).

Harness systems that let agents self-rewrite live prompts or auto-execute generated scripts create hidden authority drift and unreviewed regressions. Deepr's living-expertise contract (S3) requires reusable procedures to remain structured, inspectable, source-linked, non-executable, and explicitly review-gated.

## Contract (`deepr-expert-playbooks-v1`)

Canonical state lives at `<expert_dir>/playbooks.json` and is owned exclusively by `src/deepr/experts/playbooks.py`.

Every playbook carries:

- `playbook_id`: deterministic content-scoped identifier (`pb_<12-hex>`) derived from normalized title and applicability.
- `title`: short procedure name.
- `applicability`: explicit conditions under which the procedure applies.
- `required_inputs`: artifacts or facts required before running the steps.
- `steps`: 2 to 12 ordered non-executable investigation steps.
- `counterexamples`: cases or scope boundaries where the procedure does not apply.
- `source_refs`: linked corpus SHA-256 digests or episode/report references.
- `status`: strict lifecycle state (`draft` -> `reviewed` -> `deprecated`).
- `revision_history`: append-only transition records (`proposed`, `approved`, `deprecated`) with UTC timestamps and recorded rationale.

Every serialized payload explicitly asserts:

```json
{
  "executes_code": false,
  "self_modifying": false,
  "review_gated": true,
  "cost_usd": 0.0
}
```

## Authority boundaries

- **Zero code execution:** Playbooks are human- and model-readable checklists, never shell scripts, Python code, or tool grants.
- **Zero self-modification:** Models or operators may stage a new proposal only as `draft`. Promotion to `reviewed` and retirement to `deprecated` require explicit operator confirmation (`--yes`) and record an append-only revision event.
- **Zero spend:** Store management, linting, derived wiki rendering, and Web v2 inspection incur `$0.00` and make zero model calls.
- **Read-only linter integration:** `deepr expert lint` (`src/deepr/experts/knowledge_linter.py`) checks non-deprecated playbooks for missing corpus sources (`playbook_missing_corpus_source`), superseded corpus sources (`playbook_superseded_source`), reviewed playbooks missing counterexamples (`reviewed_playbook_missing_counterexamples`), and unreadable store files (`playbook_store_unreadable`).
- **Derived wiki projection:** `deepr expert knowledge` (`src/deepr/experts/knowledge_wiki.py`) projects playbooks into linked `playbooks/<hash>.md` pages when present, while leaving existing view identities unchanged when an expert has no playbooks.

## Interfaces

- **CLI (`$0`):**
  - `deepr expert playbooks list <expert> [--status draft|reviewed|deprecated] [--json]`
  - `deepr expert playbooks propose <expert> --title ... --applicability ... --step ... [--input ...] [--counterexample ...] [--source-ref ...] [--note ...] [--json]`
  - `deepr expert playbooks approve <expert> <playbook_id> [--note ...] --yes [--json]`
  - `deepr expert playbooks deprecate <expert> <playbook_id> --reason ... --yes [--json]`
- **Web v2 API (`$0`, read-only):**
  - `GET /api/experts/<name>/playbooks[?status=draft|reviewed|deprecated]` (returns 404 when no playbook store exists, 400 on invalid status filter, 200 JSON when present).

## Non-goals (not shipped in S3 v1)

- Automatic LLM proposal of playbooks from transcripts or consult runs without explicit operator review.
- Automatic injection of draft playbooks into consultation prompts without held-out evaluation showing improvement without negative transfer.
- Executable workflow graphs or MCP mutation tools for playbook approval.
