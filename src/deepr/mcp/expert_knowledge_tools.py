"""Read-only $0 MCP tools for expert knowledge linting and strict S2 history packing."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from deepr.experts.beliefs import BeliefStore
from deepr.experts.consult_context import load_brief, load_study
from deepr.experts.conversation_search import search_conversations
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.cross_project_reuse import discover_reusable_specialists
from deepr.experts.expert_layout import part_in
from deepr.experts.historical_evidence import diff_historical_evidence, pack_historical_evidence
from deepr.experts.knowledge_linter import lint_expert_directory
from deepr.experts.memory_lifecycle_status import inspect_memory_lifecycle
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.playbooks import (
    ALLOWED_PLAYBOOK_STATUSES,
    PlaybookError,
    PlaybookStore,
    serialize_playbooks,
)
from deepr.experts.position_ledger import load_ledger
from deepr.experts.positions_export import (
    DEFAULT_MAX_CHARS,
    DEFAULT_MAX_POSITIONS,
    MAX_MAX_CHARS,
    MAX_POSITIONS,
    MIN_MAX_CHARS,
    build_current_positions_view,
)
from deepr.experts.profile import ExpertStore
from deepr.mcp.search.registry import ToolRegistry, ToolSchema

logger = logging.getLogger(__name__)

KNOWLEDGE_TOOL_SCHEMAS: tuple[ToolSchema, ...] = (
    ToolSchema(
        name="deepr_lint_expert",
        description=(
            "Run deterministic $0 structural, temporal, and provenance lint checks over an expert's "
            "retained stores (beliefs, corpus, study, brief). Emits findings and a reviewable proposed "
            "diff pack without making model calls or writing canonical state."
        ),
        input_schema={
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "expert_name": {"type": "string", "minLength": 1, "description": "Name of the expert to lint"},
            },
            "required": ["expert_name"],
        },
        category="experts",
        cost_tier="free",
    ),
    ToolSchema(
        name="deepr_search_expert_conversations",
        description=(
            "Find past turns in an expert's saved conversations. Every query word must appear in a "
            "turn; results are the raw turns, newest session first, with session id, turn index, "
            "role and dates. Lexical location, not a relevance or correctness verdict. Read-only and $0."
        ),
        input_schema={
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "expert_name": {"type": "string", "minLength": 1, "description": "Name of the expert"},
                "query": {"type": "string", "minLength": 1, "maxLength": 500, "description": "Words to find"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 200, "default": 20},
            },
            "required": ["expert_name", "query"],
        },
        category="experts",
        cost_tier="free",
    ),
    ToolSchema(
        name="deepr_expert_history_pack",
        description=(
            "Build a strict point-in-time historical evidence packet as of observed_until (ISO 8601). "
            "Reconstructs endpoint claims, confidence, status, and evidence strictly from retained "
            "revision history at or before observed_until without copying later live belief fields. "
            "Legacy endpoints without retained history are marked unknown. Read-only and $0."
        ),
        input_schema={
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "expert_name": {"type": "string", "minLength": 1, "description": "Name of the expert"},
                "observed_until": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Required ISO 8601 record-time cutoff (as-of instant)",
                },
                "valid_at": {
                    "type": "string",
                    "description": "Optional ISO 8601 world-validity instant",
                },
                "observed_since": {
                    "type": "string",
                    "description": "Optional ISO 8601 lower bound on observation time",
                },
                "edge_type": {
                    "type": "string",
                    "description": "Optional edge type: supports, contradicts, enables, or derived_from",
                },
                "belief_ref": {
                    "type": "string",
                    "description": "Optional belief id or claim text filter",
                },
                "limit": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 200,
                    "default": 50,
                    "description": "Maximum number of edges to return (1-200)",
                },
            },
            "required": ["expert_name", "observed_until"],
        },
        category="experts",
        cost_tier="free",
    ),
    ToolSchema(
        name="deepr_expert_history_diff",
        description=(
            "Compare two strict point-in-time historical cutoffs (from_as_of -> to_as_of, ISO 8601) "
            "strictly from retained revision history. Shows beliefs added/revised/archived/restored, "
            "edge additions/removals, and position revisions without copying live state. Read-only and $0."
        ),
        input_schema={
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "expert_name": {"type": "string", "minLength": 1, "description": "Name of the expert"},
                "from_as_of": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Earlier ISO 8601 record cutoff (T1)",
                },
                "to_as_of": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Later ISO 8601 record cutoff (T2, must be after from_as_of)",
                },
                "edge_type": {
                    "type": "string",
                    "description": "Optional edge type filter: supports, contradicts, enables, or derived_from",
                },
                "belief_ref": {
                    "type": "string",
                    "description": "Optional belief id or claim text filter",
                },
            },
            "required": ["expert_name", "from_as_of", "to_as_of"],
        },
        category="experts",
        cost_tier="free",
    ),
    ToolSchema(
        name="deepr_list_expert_playbooks",
        description=(
            "List S3 review-gated non-executable procedural playbooks for an expert ($0, read-only). "
            "Optionally filter by status (draft, reviewed, deprecated)."
        ),
        input_schema={
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "expert_name": {"type": "string", "minLength": 1, "description": "Name of the expert"},
                "status": {
                    "type": "string",
                    "enum": ["draft", "reviewed", "deprecated"],
                    "description": "Optional status filter",
                },
            },
            "required": ["expert_name"],
        },
        category="experts",
        cost_tier="free",
    ),
    ToolSchema(
        name="deepr_propose_expert_playbook",
        description=(
            "Stage a new S3 non-executable procedural playbook as a draft ($0, executes_code=False, "
            "self_modifying=False). Promotion to reviewed requires explicit operator CLI confirmation (--yes)."
        ),
        input_schema={
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "expert_name": {"type": "string", "minLength": 1, "description": "Name of the expert"},
                "title": {"type": "string", "minLength": 1, "maxLength": 200},
                "applicability": {"type": "string", "minLength": 1, "maxLength": 1000},
                "steps": {
                    "type": "array",
                    "minItems": 2,
                    "maxItems": 12,
                    "items": {"type": "string", "minLength": 1, "maxLength": 512},
                },
                "required_inputs": {
                    "type": "array",
                    "maxItems": 20,
                    "items": {"type": "string", "minLength": 1, "maxLength": 256},
                },
                "counterexamples": {
                    "type": "array",
                    "maxItems": 20,
                    "items": {"type": "string", "minLength": 1, "maxLength": 512},
                },
                "source_refs": {
                    "type": "array",
                    "maxItems": 50,
                    "items": {"type": "string", "minLength": 1, "maxLength": 256},
                },
                "note": {"type": "string", "maxLength": 512},
            },
            "required": ["expert_name", "title", "applicability", "steps"],
        },
        category="experts",
        cost_tier="free",
    ),
    ToolSchema(
        name="deepr_export_expert_positions",
        description=(
            "Build a capped, derived current-positions summary with retained source hashes and replacement flags "
            "from an expert's frozen brief for session start ($0, read-only, writes no files)."
        ),
        input_schema={
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "expert_name": {"type": "string", "minLength": 1, "description": "Name of the expert"},
                "max_chars": {
                    "type": "integer",
                    "minimum": MIN_MAX_CHARS,
                    "maximum": MAX_MAX_CHARS,
                    "default": DEFAULT_MAX_CHARS,
                },
                "max_positions": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_POSITIONS,
                    "default": DEFAULT_MAX_POSITIONS,
                },
            },
            "required": ["expert_name"],
        },
        category="experts",
        cost_tier="free",
    ),
    ToolSchema(
        name="deepr_check_expert_independence",
        description=(
            "Analyze cross-expert source origin independence, shared echo corroboration, pairwise Jaccard overlap, "
            "and stale-vs-successor divergence across two or more experts ($0, read-only, writes no canonical state)."
        ),
        input_schema={
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "experts": {
                    "type": "array",
                    "minItems": 1,
                    "maxItems": 16,
                    "items": {"type": "string", "minLength": 1},
                    "description": "List of expert names to analyze for origin overlap and version skew",
                },
            },
            "required": ["experts"],
        },
        category="experts",
        cost_tier="free",
    ),
    ToolSchema(
        name="deepr_check_retraction_impact",
        description=(
            "Compute deterministic ATMS source-retraction blast radius across an expert's beliefs, justification edges, "
            "and positions ($0, read-only, writes no canonical state)."
        ),
        input_schema={
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "expert_name": {"type": "string", "minLength": 1, "description": "Expert name"},
                "retracted_sources": {
                    "type": "array",
                    "minItems": 1,
                    "maxItems": 32,
                    "items": {"type": "string", "minLength": 1},
                    "description": "Retracted source URLs or corpus SHA-256 references",
                },
            },
            "required": ["expert_name", "retracted_sources"],
        },
        category="experts",
        cost_tier="free",
    ),
    ToolSchema(
        name="deepr_expert_memory_status",
        description=(
            "Inspect an expert's retained corpus, draft study/evidence graph (is_canonical_tkg=False), "
            "canonical temporal belief store, position history, and derived wiki cleanly ($0, read-only)."
        ),
        input_schema={
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "expert_name": {"type": "string", "minLength": 1, "description": "Expert name"},
            },
            "required": ["expert_name"],
        },
        category="experts",
        cost_tier="free",
    ),
    ToolSchema(
        name="deepr_expert_discover",
        description=(
            "Discover existing domain specialists by declared field, scope, open questions, retained evidence, "
            "freshness, limitations, and deliverables ($0, read-only; never auto-creates experts)."
        ),
        input_schema={
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "query": {"type": "string", "minLength": 1, "description": "Domain or question query"},
                "scope_filter": {"type": "string", "description": "Optional declared scope filter"},
                "max_results": {"type": "integer", "minimum": 1, "maximum": 50, "default": 10},
            },
            "required": ["query"],
        },
        category="experts",
        cost_tier="free",
    ),
)


def _error(
    error_code: str,
    message: str,
    *,
    category: str = "internal",
    retryable: bool = False,
) -> dict[str, Any]:
    return {"error_code": error_code, "category": category, "retryable": retryable, "message": message}


async def discover_domain_specialists(
    store: ExpertStore,
    *,
    query: Any = "",
    scope_filter: Any = None,
    max_results: Any = 10,
) -> dict[str, Any]:
    """Discover existing domain specialists by declared field/scope/evidence ($0, read-only)."""
    cleaned = str(query or "").strip() if isinstance(query, str) else ""
    if not cleaned:
        return _error("INVALID_REQUEST", "query must be a non-empty string", category="validation")
    if isinstance(max_results, bool):
        return _error("INVALID_REQUEST", "max_results must be an integer", category="validation")
    try:
        limit = int(max_results)
    except (TypeError, ValueError):
        return _error("INVALID_REQUEST", "max_results must be an integer", category="validation")
    if not 1 <= limit <= 50:
        return _error("INVALID_REQUEST", "max_results must be between 1 and 50", category="validation")
    if scope_filter is not None and not isinstance(scope_filter, str):
        return _error("INVALID_REQUEST", "scope_filter must be a string", category="validation")

    def _run() -> dict[str, Any]:
        return discover_reusable_specialists(
            cleaned,
            experts_root=store.base_path,
            scope_filter=scope_filter,
            max_results=limit,
        )

    try:
        return await asyncio.to_thread(_run)
    except (OSError, ValueError) as exc:
        logger.warning("Specialist discovery failed: %s", exc)
        return _error("DISCOVERY_FAILED", "Discovering domain specialists failed safely.")


async def get_expert_memory_status(store: ExpertStore, *, expert_name: str = "") -> dict[str, Any]:
    """Return read-only $0 draft-evidence-vs-canonical-TKG lifecycle breakdown."""
    if not isinstance(expert_name, str) or not expert_name.strip():
        return _error("INVALID_REQUEST", "expert_name is required", category="validation")
    name = expert_name.strip()

    def _run() -> dict[str, Any]:
        expert = store.load(name, persist_migration=False)
        if not expert:
            return _error("EXPERT_NOT_FOUND", f"Expert '{name}' not found", category="validation")
        return inspect_memory_lifecycle(
            expert.name,
            directory=canonical_expert_dir(expert.name, base_path=store.base_path),
            include_private_paths=False,
        )

    try:
        return await asyncio.to_thread(_run)
    except (OSError, ValueError, KeyError) as exc:
        logger.warning("Memory status check failed for %s: %s", name, exc)
        return _error("MEMORY_STATUS_FAILED", "Memory status inspection failed safely.")


async def get_expert_lint(store: ExpertStore, *, expert_name: str = "") -> dict[str, Any]:
    """Run read-only $0 knowledge lint checks for one expert."""
    name = str(expert_name or "").strip()
    if not name:
        return _error("INVALID_REQUEST", "expert_name is required", category="validation")

    def _run() -> dict[str, Any]:
        expert = store.load(name)
        if not expert:
            return _error("EXPERT_NOT_FOUND", f"Expert '{name}' not found", category="validation")
        report = lint_expert_directory(name, directory=canonical_expert_dir(name))
        return report.to_dict()

    try:
        return await asyncio.to_thread(_run)
    except (OSError, ValueError, KeyError) as exc:
        logger.warning("Knowledge lint failed for %s: %s", name, exc)
        return _error("LINT_EXPERT_FAILED", "Knowledge lint failed safely.")


async def search_expert_conversations(
    store: ExpertStore, *, expert_name: str = "", query: str = "", limit: int = 20
) -> dict[str, Any]:
    """Return saved conversation turns that contain every query word."""
    name = str(expert_name or "").strip()
    text = str(query or "").strip()
    if not name or not text:
        return _error("INVALID_REQUEST", "expert_name and query are required", category="validation")
    try:
        parsed_limit = int(limit)
    except (TypeError, ValueError):
        return _error("INVALID_REQUEST", "limit must be an integer", category="validation")
    if not 1 <= parsed_limit <= 200 or len(text) > 500:
        return _error("INVALID_REQUEST", "limit must be 1-200 and query at most 500 characters", category="validation")

    def _run() -> dict[str, Any]:
        expert = store.load(name)
        if not expert:
            return _error("EXPERT_NOT_FOUND", f"Expert '{name}' not found", category="validation")
        found = search_conversations(store.get_conversations_dir(expert.name), text, limit=parsed_limit)
        return {"expert_name": expert.name, **found.to_dict()}

    try:
        return await asyncio.to_thread(_run)
    except (OSError, ValueError) as exc:
        logger.warning("Conversation search failed for %s: %s", name, exc)
        return _error("SEARCH_CONVERSATIONS_FAILED", "Conversation search failed safely.")


async def get_expert_history_pack(
    store: ExpertStore,
    *,
    expert_name: str = "",
    observed_until: str = "",
    valid_at: str = "",
    observed_since: str = "",
    edge_type: str = "",
    belief_ref: str = "",
    limit: int = 50,
) -> dict[str, Any]:
    """Return a strict S2 point-in-time historical evidence packet for one expert."""
    name = str(expert_name or "").strip()
    if not name:
        return _error("INVALID_REQUEST", "expert_name is required", category="validation")
    cutoff = str(observed_until or "").strip()
    if not cutoff:
        return _error("INVALID_TEMPORAL_FILTER", "observed_until is required (ISO 8601)", category="validation")

    try:
        parsed_limit = int(limit)
    except (TypeError, ValueError):
        return _error(
            "INVALID_TEMPORAL_FILTER",
            "limit must be an integer between 1 and 200",
            category="validation",
        )

    def _run() -> dict[str, Any]:
        expert = store.load(name)
        if not expert:
            return _error("EXPERT_NOT_FOUND", f"Expert '{name}' not found", category="validation")
        expert_dir = canonical_expert_dir(name)
        belief_store = BeliefStore(name, storage_dir=expert_dir / "beliefs", read_only=True)
        ledger = load_ledger(part_in(expert_dir, "hold_history"), expert_name=name)
        packet = pack_historical_evidence(
            belief_store,
            observed_until=cutoff,
            valid_at=valid_at or None,
            observed_since=observed_since or None,
            edge_type=edge_type,
            belief_ref=belief_ref,
            limit=parsed_limit,
            ledger=ledger,
            expert_name=name,
        )
        packet["cost_usd"] = 0.0
        packet["writes_canonical_state"] = False
        return packet

    try:
        return await asyncio.to_thread(_run)
    except ValueError as exc:
        logger.warning("Invalid historical evidence filter for %s: %s", name, exc)
        return _error(
            "INVALID_TEMPORAL_FILTER",
            "Invalid temporal filter or unreadable position ledger.",
            category="validation",
        )
    except (OSError, KeyError) as exc:
        logger.warning("Historical evidence pack failed for %s: %s", name, exc)
        return _error("HISTORY_PACK_FAILED", "Historical evidence packing failed safely.")


async def get_expert_history_diff(
    store: ExpertStore,
    *,
    expert_name: str = "",
    from_as_of: str = "",
    to_as_of: str = "",
    edge_type: str = "",
    belief_ref: str = "",
) -> dict[str, Any]:
    """Compare two strict S2 point-in-time historical cutoffs for one expert ($0, read-only)."""
    name = str(expert_name or "").strip()
    if not name:
        return _error("INVALID_REQUEST", "expert_name is required", category="validation")
    t1 = str(from_as_of or "").strip()
    t2 = str(to_as_of or "").strip()
    if not t1 or not t2:
        return _error(
            "INVALID_TEMPORAL_FILTER",
            "from_as_of and to_as_of are required (ISO 8601)",
            category="validation",
        )

    def _run() -> dict[str, Any]:
        expert = store.load(name)
        if not expert:
            return _error("EXPERT_NOT_FOUND", f"Expert '{name}' not found", category="validation")
        expert_dir = canonical_expert_dir(name)
        belief_store = BeliefStore(name, storage_dir=expert_dir / "beliefs", read_only=True)
        ledger = load_ledger(part_in(expert_dir, "hold_history"), expert_name=name)
        return diff_historical_evidence(
            belief_store,
            from_as_of=t1,
            to_as_of=t2,
            edge_type=edge_type,
            belief_ref=belief_ref,
            ledger=ledger,
            expert_name=name,
        )

    try:
        return await asyncio.to_thread(_run)
    except ValueError as exc:
        logger.warning("Invalid historical diff filter for %s: %s", name, exc)
        return _error(
            "INVALID_TEMPORAL_FILTER",
            "Invalid temporal cutoff range or unreadable position ledger.",
            category="validation",
        )
    except (OSError, KeyError) as exc:
        logger.warning("Historical evidence diff failed for %s: %s", name, exc)
        return _error("HISTORY_DIFF_FAILED", "Historical evidence diff failed safely.")


async def list_expert_playbooks(
    store: ExpertStore,
    *,
    expert_name: str = "",
    status: str | None = None,
) -> dict[str, Any]:
    """List S3 review-gated non-executable procedural playbooks ($0, read-only)."""
    name = str(expert_name or "").strip()
    if not name:
        return _error("INVALID_REQUEST", "expert_name is required", category="validation")
    clean_status = str(status).strip() if status is not None and str(status).strip() else None
    if clean_status is not None and clean_status not in ALLOWED_PLAYBOOK_STATUSES:
        return _error("INVALID_REQUEST", "status must be draft, reviewed, or deprecated", category="validation")

    def _run() -> dict[str, Any]:
        expert = store.load(name)
        if not expert:
            return _error("EXPERT_NOT_FOUND", f"Expert '{name}' not found", category="validation")
        items = PlaybookStore(name, directory=canonical_expert_dir(name)).list_all(status=clean_status)
        payload = serialize_playbooks(name, items)
        payload["writes_canonical_state"] = False
        return payload

    try:
        return await asyncio.to_thread(_run)
    except (PlaybookError, OSError) as exc:
        logger.warning("Listing playbooks failed for %s: %s", name, exc)
        return _error("PLAYBOOKS_READ_FAILED", "Reading expert playbooks failed safely.")


async def propose_expert_playbook(
    store: ExpertStore,
    *,
    expert_name: str = "",
    title: str = "",
    applicability: str = "",
    steps: list[str] | None = None,
    required_inputs: list[str] | None = None,
    counterexamples: list[str] | None = None,
    source_refs: list[str] | None = None,
    note: str = "",
) -> dict[str, Any]:
    """Stage a draft S3 non-executable procedural playbook ($0; never auto-approved)."""
    name = str(expert_name or "").strip()
    if not name:
        return _error("INVALID_REQUEST", "expert_name is required", category="validation")

    def _run() -> dict[str, Any]:
        expert = store.load(name)
        if not expert:
            return _error("EXPERT_NOT_FOUND", f"Expert '{name}' not found", category="validation")
        record = PlaybookStore(name, directory=canonical_expert_dir(name)).propose(
            title=title,
            applicability=applicability,
            steps=steps or [],
            required_inputs=required_inputs or [],
            counterexamples=counterexamples or [],
            source_refs=source_refs or [],
            note=note,
        )
        return {
            "schema_version": "deepr-expert-playbook-proposal-v1",
            "kind": "deepr.expert.playbook_proposal",
            "expert_name": name,
            "executes_code": False,
            "self_modifying": False,
            "review_gated": True,
            "cost_usd": 0.0,
            "playbook": record.to_dict(),
        }

    try:
        return await asyncio.to_thread(_run)
    except PlaybookError as exc:
        logger.warning("Playbook proposal rejected for %s: %s", name, exc)
        return _error("INVALID_PLAYBOOK", "Playbook proposal validation failed.", category="validation")
    except OSError as exc:
        logger.warning("Playbook proposal write failed for %s: %s", name, exc)
        return _error("PLAYBOOK_WRITE_FAILED", "Staging playbook proposal failed safely.")


async def export_expert_positions(
    store: ExpertStore,
    *,
    expert_name: str = "",
    max_chars: int = DEFAULT_MAX_CHARS,
    max_positions: int = DEFAULT_MAX_POSITIONS,
) -> dict[str, Any]:
    """Return a capped derived current-positions view from an expert's brief ($0, read-only)."""
    name = str(expert_name or "").strip()
    if not name:
        return _error("INVALID_REQUEST", "expert_name is required", category="validation")
    if isinstance(max_chars, bool) or isinstance(max_positions, bool):
        return _error("INVALID_REQUEST", "max_chars and max_positions must be integers", category="validation")
    try:
        parsed_chars = int(max_chars)
        parsed_positions = int(max_positions)
    except (TypeError, ValueError):
        return _error("INVALID_REQUEST", "max_chars and max_positions must be integers", category="validation")
    if not MIN_MAX_CHARS <= parsed_chars <= MAX_MAX_CHARS or not 1 <= parsed_positions <= MAX_POSITIONS:
        return _error(
            "INVALID_REQUEST",
            f"max_chars must be {MIN_MAX_CHARS}-{MAX_MAX_CHARS} and max_positions 1-{MAX_POSITIONS}",
            category="validation",
        )

    def _run() -> dict[str, Any]:
        expert = store.load(name)
        if not expert:
            return _error("EXPERT_NOT_FOUND", f"Expert '{name}' not found", category="validation")
        directory = canonical_expert_dir(expert.name)
        brief = load_brief(part_in(directory, "hold_current"))
        if brief is None:
            return _error("BRIEF_NOT_FOUND", f"No readable brief found for '{expert.name}'", category="validation")
        study = load_study(part_in(directory, "noticed"))
        corpus_dir = directory / "corpus"
        corpus = CorpusStore(expert.name, storage_dir=corpus_dir, use_index_lock=False) if corpus_dir.is_dir() else None
        view = build_current_positions_view(
            expert_name=expert.name,
            brief=brief,
            study=study,
            corpus=corpus,
            max_chars=parsed_chars,
            max_positions=parsed_positions,
        )
        return view.to_dict()

    try:
        return await asyncio.to_thread(_run)
    except ValueError as exc:
        logger.warning("Invalid positions export request for %s: %s", name, exc)
        return _error("INVALID_REQUEST", "Invalid export bounds or expert brief state.", category="validation")
    except OSError as exc:
        logger.warning("Current-positions export failed for %s: %s", name, exc)
        return _error("EXPORT_POSITIONS_FAILED", "Exporting current positions failed safely.")


async def check_expert_independence(
    store: ExpertStore,
    *,
    experts: list[str] | tuple[str, ...] | None = None,
) -> dict[str, Any]:
    """Measure cross-expert origin overlap, echo corroboration, and version skew ($0, read-only)."""
    from deepr.experts.epistemic_independence import MAX_EXPERTS_INDEPENDENCE, analyze_expert_independence

    if not isinstance(experts, list | tuple) or not experts:
        return _error("INVALID_REQUEST", "experts must be a non-empty list of expert names", category="validation")
    if len(experts) > MAX_EXPERTS_INDEPENDENCE:
        return _error(
            "INVALID_REQUEST",
            f"experts cannot exceed {MAX_EXPERTS_INDEPENDENCE} names",
            category="validation",
        )
    names = [str(item or "").strip() for item in experts]
    if any(not item for item in names):
        return _error("INVALID_REQUEST", "every expert name must be non-empty", category="validation")

    def _run() -> dict[str, Any]:
        canonical_names: list[str] = []
        for raw_name in names:
            expert = store.load(raw_name, persist_migration=False)
            if not expert:
                return _error("EXPERT_NOT_FOUND", f"Expert '{raw_name}' not found", category="validation")
            canonical_names.append(expert.name)
        return analyze_expert_independence(canonical_names)

    try:
        return await asyncio.to_thread(_run)
    except ValueError as exc:
        logger.warning("Invalid epistemic independence check request: %s", exc)
        return _error("INVALID_REQUEST", "Invalid expert independence request.", category="validation")
    except OSError as exc:
        logger.warning("Epistemic independence analysis failed: %s", exc)
        return _error("INDEPENDENCE_CHECK_FAILED", "Checking expert independence failed safely.")


async def check_retraction_impact(
    store: ExpertStore,
    *,
    expert_name: Any = None,
    retracted_sources: Any = None,
) -> dict[str, Any]:
    """Compute ATMS source-retraction blast radius for an expert ($0, read-only)."""
    from deepr.experts.belief_retraction import MAX_RETRACTED_SOURCES, analyze_retraction_impact

    name = str(expert_name or "").strip() if isinstance(expert_name, str) else ""
    if not name:
        return _error("INVALID_REQUEST", "expert_name must be a non-empty string", category="validation")
    if not isinstance(retracted_sources, list) or not retracted_sources:
        return _error("INVALID_REQUEST", "retracted_sources must be a non-empty list", category="validation")
    if len(retracted_sources) > MAX_RETRACTED_SOURCES:
        return _error(
            "INVALID_REQUEST",
            f"retracted_sources supports at most {MAX_RETRACTED_SOURCES} entries per call",
            category="validation",
        )
    if not all(isinstance(item, str) and item.strip() for item in retracted_sources):
        return _error("INVALID_REQUEST", "every retracted source must be a non-empty string", category="validation")
    cleaned_sources = [str(item).strip() for item in retracted_sources]

    def _run() -> dict[str, Any]:
        expert = store.load(name, persist_migration=False)
        if not expert:
            return _error("EXPERT_NOT_FOUND", f"Expert '{name}' not found", category="validation")
        return analyze_retraction_impact(expert.name, cleaned_sources)

    try:
        return await asyncio.to_thread(_run)
    except ValueError as exc:
        logger.warning("Invalid retraction impact request: %s", exc)
        return _error("INVALID_REQUEST", "Invalid retraction impact request.", category="validation")
    except OSError as exc:
        logger.warning("Retraction impact analysis failed: %s", exc)
        return _error("RETRACTION_IMPACT_FAILED", "Checking retraction impact failed safely.")


def register_knowledge_tools(registry: ToolRegistry) -> None:
    """Register $0 knowledge lint, S2 history-pack/diff, and S3 playbook MCP tools."""
    for schema in KNOWLEDGE_TOOL_SCHEMAS:
        registry.register(schema)


def knowledge_tool_dispatch(
    store: ExpertStore,
) -> dict[str, Callable[[dict[str, Any]], Awaitable[Any]]]:
    """Build tool-name dispatch entries for knowledge and S3 playbook tools."""
    return {
        "deepr_lint_expert": lambda args: get_expert_lint(store, **args),
        "deepr_search_expert_conversations": lambda args: search_expert_conversations(store, **args),
        "deepr_expert_history_pack": lambda args: get_expert_history_pack(store, **args),
        "deepr_expert_history_diff": lambda args: get_expert_history_diff(store, **args),
        "deepr_list_expert_playbooks": lambda args: list_expert_playbooks(store, **args),
        "deepr_propose_expert_playbook": lambda args: propose_expert_playbook(store, **args),
        "deepr_export_expert_positions": lambda args: export_expert_positions(store, **args),
        "deepr_check_expert_independence": lambda args: check_expert_independence(store, **args),
        "deepr_check_retraction_impact": lambda args: check_retraction_impact(store, **args),
        "deepr_expert_memory_status": lambda args: get_expert_memory_status(store, **args),
        "deepr_expert_discover": lambda args: discover_domain_specialists(store, **args),
    }


__all__ = [
    "KNOWLEDGE_TOOL_SCHEMAS",
    "check_expert_independence",
    "check_retraction_impact",
    "discover_domain_specialists",
    "export_expert_positions",
    "get_expert_history_diff",
    "get_expert_history_pack",
    "get_expert_lint",
    "get_expert_memory_status",
    "knowledge_tool_dispatch",
    "list_expert_playbooks",
    "propose_expert_playbook",
    "register_knowledge_tools",
    "search_expert_conversations",
]
