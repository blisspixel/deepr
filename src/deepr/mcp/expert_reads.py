"""Read-only expert MCP helper exports."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from deepr.experts.profile import ExpertStore
from deepr.mcp.expert_handoff import get_expert_handoff as get_expert_handoff
from deepr.mcp.expert_knowledge_tools import (
    get_expert_history_pack as get_expert_history_pack,
)
from deepr.mcp.expert_knowledge_tools import (
    get_expert_lint as get_expert_lint,
)
from deepr.mcp.expert_knowledge_tools import (
    knowledge_tool_dispatch as knowledge_tool_dispatch,
)
from deepr.mcp.expert_loop_status import get_expert_loop_status as get_expert_loop_status
from deepr.mcp.expert_semantic_recall import get_semantic_recall as get_semantic_recall
from deepr.mcp.expert_temporal_edges import get_temporal_edges as get_temporal_edges


def expert_read_dispatch(
    store: ExpertStore,
) -> dict[str, Callable[[dict[str, Any]], Awaitable[Any]]]:
    """Build tool-name dispatch entries for read-only $0 expert helpers."""
    return {
        "deepr_expert_loop_status": lambda args: get_expert_loop_status(store, **args),
        "deepr_semantic_recall": lambda args: get_semantic_recall(store, **args),
        "deepr_expert_handoff": lambda args: get_expert_handoff(store, **args),
        "deepr_temporal_edges": lambda args: get_temporal_edges(store, **args),
        **knowledge_tool_dispatch(store),
    }
