"""Read-only $0 MCP tools for expert knowledge linting and strict S2 history packing."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from deepr.experts.beliefs import BeliefStore
from deepr.experts.expert_layout import part_in
from deepr.experts.historical_evidence import pack_historical_evidence
from deepr.experts.knowledge_linter import lint_expert_directory
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.position_ledger import load_ledger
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
)


def _error(
    error_code: str,
    message: str,
    *,
    category: str = "internal",
    retryable: bool = False,
) -> dict[str, Any]:
    return {"error_code": error_code, "category": category, "retryable": retryable, "message": message}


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


def register_knowledge_tools(registry: ToolRegistry) -> None:
    """Register read-only $0 knowledge lint and S2 history-pack MCP tools."""
    for schema in KNOWLEDGE_TOOL_SCHEMAS:
        registry.register(schema)


def knowledge_tool_dispatch(
    store: ExpertStore,
) -> dict[str, Callable[[dict[str, Any]], Awaitable[Any]]]:
    """Build tool-name dispatch entries for read-only knowledge tools."""
    return {
        "deepr_lint_expert": lambda args: get_expert_lint(store, **args),
        "deepr_expert_history_pack": lambda args: get_expert_history_pack(store, **args),
    }


__all__ = [
    "KNOWLEDGE_TOOL_SCHEMAS",
    "get_expert_history_pack",
    "get_expert_lint",
    "knowledge_tool_dispatch",
    "register_knowledge_tools",
]
