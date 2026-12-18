"""What an expert's recorded claims did over time, for the dashboard History tab."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from flask import jsonify

MAX_HISTORY_EVENTS = 200
_MAX_CLAIM_CHARS = 240

_LABELS = {
    "created": "Added",
    "updated": "Gained support",
    "revised": "Revised",
    "archived": "Archived",
    "restored": "Restored",
}


def _shorten(text: str) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= _MAX_CLAIM_CHARS else text[: _MAX_CLAIM_CHARS - 3].rstrip() + "..."


def history_events(changes: list[Any], *, limit: int = MAX_HISTORY_EVENTS) -> list[dict[str, Any]]:
    """Turn recorded claim changes into newest-first display events.

    Every event comes from the expert's own change log. Nothing is inferred:
    a store with no recorded changes yields no events.
    """
    events: list[dict[str, Any]] = []
    for index, change in enumerate(changes):
        kind = str(getattr(change, "change_type", "") or "changed")
        claim = getattr(change, "new_claim", "") or getattr(change, "old_claim", "") or ""
        when = getattr(change, "timestamp", None)
        if when is None or not claim:
            continue
        description = f"{_LABELS.get(kind, kind.replace('_', ' ').capitalize())}: {_shorten(claim)}"
        if kind == "revised" and getattr(change, "old_claim", "") and change.old_claim != change.new_claim:
            description += f" (was: {_shorten(change.old_claim)})"
        events.append(
            {
                "id": f"{getattr(change, 'belief_id', '')}:{index}",
                "type": kind,
                "description": description,
                "timestamp": when.isoformat(),
            }
        )
    events.sort(key=lambda event: event["timestamp"], reverse=True)
    return events[: max(0, limit)]


def expert_history_response(name: str, decode_name: Callable[[str], tuple[str | None, Any]]) -> Any:
    """Serve the recorded history for one expert, or the decoder's refusal."""
    from deepr.experts.beliefs import BeliefStore
    from deepr.experts.paths import canonical_expert_dir

    decoded, error = decode_name(name)
    if error is not None or decoded is None:
        return error
    directory = canonical_expert_dir(decoded)
    if not directory.is_dir():
        return jsonify({"error": f"Expert '{decoded}' not found"}), 404
    beliefs_dir = directory / "beliefs"
    if not beliefs_dir.is_dir():
        return jsonify({"events": []})
    store = BeliefStore(decoded, storage_dir=beliefs_dir, read_only=True)
    return jsonify({"events": history_events(list(store.changes))})
