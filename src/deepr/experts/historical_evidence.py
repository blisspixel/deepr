"""Strict point-in-time historical evidence packing (S2 boundary).

Unlike ``perspective.temporal_edges`` (an edge-qualifier inspector that renders
live current endpoints from ``store.beliefs``), this module reconstructs every
endpoint strictly from retained revision history recorded at or before the
requested record cutoff ``observed_until``.

Invariants:
- Post-cutoff belief revisions, confidence changes, evidence additions, and
  archivals cannot alter a strict packet packed at an earlier record cutoff T.
- Pre-cutoff revisions are reflected in chronological order.
- If an endpoint's historical status or confidence cannot be established from
  retained revision evidence (for example, a legacy belief without an event
  log), its historical status is marked ``"unknown"`` and live store fields are
  never copied into the strict packet.
- A relationship is included only if this store had recorded it at or before
  the cutoff. The observation time inside a temporal context is supplied by
  the writer and may be earlier than the write, so it cannot place a record.
- Existing ``temporal_edges`` qualifier APIs remain untouched.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from deepr.experts.belief_edges import (
    EDGE_TYPES,
    Edge,
    filter_edge_provenance_for_contexts,
)
from deepr.experts.belief_support import independent_source_count, recorded_support, trust_ceiling
from deepr.experts.beliefs import BeliefChange, BeliefStore
from deepr.experts.edge_temporal import parse_iso_temporal
from deepr.experts.expert_layout import part_in
from deepr.experts.position_ledger import PositionLedger, load_ledger
from deepr.experts.record_time import contains

HISTORICAL_DIFF_SCHEMA_VERSION = "deepr-historical-diff-v1"
HISTORICAL_DIFF_KIND = "deepr.expert.historical_diff"

_DEFAULT_LIMIT = 50
_MAX_LIMIT = 200
_WORD_PUNCT = ".,;:!?'\"()[]{}"


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _parse_iso_instant(field: str, value: str | datetime | None) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return _as_utc(value)
    parsed = parse_iso_temporal(str(value).strip())
    if parsed is None:
        raise ValueError(f"{field} is not ISO 8601: {value!r}")
    return parsed


def _store_change_history(store: BeliefStore) -> tuple[list[BeliefChange], bool]:
    """Return retained belief change records and whether the history window may be truncated."""
    if store.has_event_log:
        return list(store.iter_events()), False
    changes = list(store.changes)
    return changes, len(changes) >= 100


def _require_iso_instant(label: str, value: str | datetime) -> datetime:
    parsed = _parse_iso_instant(label, value)
    if parsed is None:
        raise ValueError(f"{label} is required for strict historical evidence packing")
    return parsed


def _events_for_belief(changes: list[BeliefChange], belief_id: str) -> list[tuple[datetime, int, BeliefChange]]:
    matched = [
        (_as_utc(change.timestamp), idx, change) for idx, change in enumerate(changes) if change.belief_id == belief_id
    ]
    matched.sort(key=lambda item: (item[0], item[1]))
    return matched


def _apply_change_event(change: BeliefChange, current_claim: str | None) -> tuple[str, str | None, float | None]:
    if change.change_type == "archived":
        return "archived", (change.old_claim or current_claim), None
    claim = change.new_claim if change.change_type in ("created", "restored") else (change.new_claim or current_claim)
    confidence = round(max(0.0, min(1.0, float(change.new_confidence))), 3)
    return "open", claim, confidence


def _missing_endpoint_state(
    belief_id: str,
    *,
    has_future_events: bool,
    window_truncated: bool,
) -> dict[str, Any]:
    if has_future_events and not window_truncated:
        return {
            "belief_id": belief_id,
            "claim": None,
            "confidence": None,
            "status": "not_yet_recorded",
            "history_status": "not_yet_recorded",
            "last_observed_at": None,
            "evidence_refs": [],
            "disclosure": "No retained revision evidence exists for this endpoint at or before the cutoff.",
        }
    reason = (
        "Legacy change window is truncated and no retained event establishes this endpoint at the cutoff."
        if window_truncated
        else "Endpoint historical status and confidence cannot be established from retained revision evidence; "
        "live state is omitted."
    )
    return {
        "belief_id": belief_id,
        "claim": None,
        "confidence": None,
        "status": "unknown",
        "history_status": "unknown",
        "last_observed_at": None,
        "evidence_refs": [],
        "disclosure": reason,
    }


def _reconstruct_from_events(
    belief_id: str,
    belief_events: list[tuple[datetime, int, BeliefChange]],
    *,
    as_of: datetime,
    window_truncated: bool = False,
) -> dict[str, Any]:
    """Replay only revision events at or before ``as_of``; never read live ``store.beliefs``."""
    prior = [(ts, change) for ts, _idx, change in belief_events if ts <= as_of]
    if not prior:
        return _missing_endpoint_state(
            belief_id,
            has_future_events=bool(belief_events),
            window_truncated=window_truncated,
        )

    claim: str | None = None
    confidence: float | None = None
    status = "unknown"
    last_observed_at: datetime | None = None
    evidence_refs: list[str] = []
    trust_class: str | None = None

    for ts, change in prior:
        last_observed_at = ts
        if change.snapshot is not None:
            evidence_refs, trust_class = recorded_support(change.snapshot)
        else:
            # Legacy deltas give a reference but cannot establish a replacement's tier.
            if change.change_type in ("created", "restored") or (change.new_claim and change.new_claim != claim):
                evidence_refs, trust_class = [], None
            token = str(change.evidence or "").strip()
            if token and token not in evidence_refs:
                evidence_refs.append(token)
        status, claim, confidence = _apply_change_event(change, claim)

    independent_sources = independent_source_count(evidence_refs)
    ceiling = trust_ceiling(trust_class, independent_sources) if trust_class else None
    effective_conf = round(min(confidence, ceiling), 3) if confidence is not None and ceiling is not None else None

    return {
        "belief_id": belief_id,
        "claim": claim,
        "confidence": confidence,
        "effective_confidence": effective_conf,
        "trust_class": trust_class,
        "trust_ceiling": ceiling,
        "independent_source_count": independent_sources,
        "status": status,
        "history_status": "reconstructed",
        "last_observed_at": last_observed_at.isoformat() if last_observed_at is not None else None,
        "evidence_refs": evidence_refs,
    }


def reconstruct_endpoint_as_of(
    store: BeliefStore,
    belief_id: str,
    *,
    as_of: str | datetime,
) -> dict[str, Any]:
    """Reconstruct one endpoint belief strictly from revision evidence at or before ``as_of``."""
    cutoff = _require_iso_instant("as_of", as_of)
    changes, truncated = _store_change_history(store)
    events = _events_for_belief(changes, belief_id)
    return _reconstruct_from_events(belief_id, events, as_of=cutoff, window_truncated=truncated)


def reconstruct_beliefs_as_of(
    store: BeliefStore,
    *,
    as_of: str | datetime,
    include_archived: bool = False,
) -> dict[str, dict[str, Any]]:
    """Reconstruct all beliefs with retained revision evidence at or before ``as_of``."""
    cutoff = _require_iso_instant("as_of", as_of)
    state = _Cutoff(_History(store), cutoff)
    return state.beliefs(include_archived=include_archived)


class _History:
    """One read of the event stream for all cutoffs in a single request."""

    def __init__(self, store: BeliefStore):
        changes, self.truncated = _store_change_history(store)
        self.events: dict[str, list[tuple[datetime, int, BeliefChange]]] = {}
        for idx, change in enumerate(changes):
            self.events.setdefault(change.belief_id, []).append((_as_utc(change.timestamp), idx, change))
        for group in self.events.values():
            group.sort(key=lambda item: item[0])  # Stable sort preserves append order for equal timestamps.
        self.edge_ids = {key for edge in store.edges.values() for key in (edge.src_id, edge.dst_id)}


class _Cutoff:
    """Share replay within this cutoff only. Exact lookups never require a claim scan."""

    def __init__(self, history: _History, at: datetime):
        self.history = history
        self.at = at
        self._cache: dict[str, dict[str, Any]] = {}

    def endpoint(self, bid: str) -> dict[str, Any]:
        if bid not in self._cache:
            self._cache[bid] = _reconstruct_from_events(
                bid, self.history.events.get(bid, []), as_of=self.at, window_truncated=self.history.truncated
            )
        return self._cache[bid]

    def resolve(self, ref: str) -> str | None:
        ref = ref.strip()
        if not ref:
            return None
        if ref in self.history.events or ref in self.history.edge_ids:
            return ref
        return _resolve_historical_belief_id(ref, self.beliefs(include_archived=True))

    def beliefs(self, *, include_archived: bool, selected: str | None = None) -> dict[str, dict[str, Any]]:
        result = {}
        for bid in [selected] if selected is not None else sorted(self.history.events):
            state = self.endpoint(bid)
            if state["status"] == "open" or (include_archived and state["status"] == "archived"):
                result[bid] = state
        return result


def _context_matches(
    context: dict[str, str],
    *,
    valid_at: datetime | None,
    observed_since: datetime | None,
    observed_until: datetime,
) -> bool:
    if valid_at is not None:
        if not contains(context.get("valid_from", ""), context.get("valid_until", ""), valid_at.isoformat()):
            return False
    observed_at = parse_iso_temporal(context.get("observed_at", ""))
    if observed_at is None:
        return False
    if observed_since is not None and observed_at < observed_since:
        return False
    return observed_at <= observed_until


def _resolve_historical_belief_id(
    belief_ref: str,
    reconstructed_by_id: dict[str, dict[str, Any]],
) -> str | None:
    ref = belief_ref.strip()
    if not ref:
        return None

    ref_words = {w.strip(_WORD_PUNCT) for w in ref.lower().split()} - {""}
    if not ref_words:
        return None

    best: tuple[float, str] | None = None
    for belief_id, entry in sorted(reconstructed_by_id.items()):
        claim = entry.get("claim")
        if not isinstance(claim, str) or not claim:
            continue
        claim_words = {w.strip(_WORD_PUNCT) for w in claim.lower().split()} - {""}
        matched = 0
        for rw in ref_words:
            if rw in claim_words:
                matched += 1
            elif len(rw) > 3 and any((cw.startswith(rw) or rw.startswith(cw)) and len(cw) > 3 for cw in claim_words):
                matched += 1
        coverage = matched / len(ref_words)
        if coverage >= 0.6 and (best is None or coverage > best[0]):
            best = (coverage, belief_id)
    return best[1] if best else None


def _strict_edge_status(source: dict[str, Any], target: dict[str, Any]) -> str:
    statuses = {source["status"], target["status"]}
    if statuses == {"open"}:
        return "open"
    if "unknown" in statuses or "not_yet_recorded" in statuses:
        return "unknown"
    return "archived"


def _pack_edge(
    edge: Edge,
    contexts: list[dict[str, str]],
    *,
    source: dict[str, Any],
    target: dict[str, Any],
    recorded_until: datetime,
) -> dict[str, Any]:
    provenance, unattributed = filter_edge_provenance_for_contexts(
        edge, contexts, filters_active=True, recorded_until=recorded_until
    )
    sorted_contexts = sorted(
        (dict(ctx) for ctx in contexts),
        key=lambda ctx: (
            ctx.get("observed_at", ""),
            ctx.get("valid_from", ""),
            ctx.get("valid_until", ""),
            ctx.get("temporal_scope", ""),
        ),
    )
    row: dict[str, Any] = {
        "edge_type": edge.edge_type,
        "source": source,
        "target": target,
        "source_belief_id": edge.src_id,
        "target_belief_id": edge.dst_id,
        "status": _strict_edge_status(source, target),
        "provenance": provenance,
        "temporal_contexts": sorted_contexts,
    }
    if unattributed:
        row["unattributed_legacy_provenance"] = unattributed
        row["provenance_disclosure"] = (
            "Legacy edge provenance without per-observation timestamps cannot be placed "
            "before the cutoff and is excluded from provenance."
        )
    return row


_EdgeKey = tuple[str, str, str]
_EdgeMatch = tuple[Edge, list[dict[str, str]]]


def _pack_match(match: _EdgeMatch, view: _Cutoff) -> dict[str, Any]:
    edge, contexts = match
    return _pack_edge(
        edge,
        contexts,
        source=view.endpoint(edge.src_id),
        target=view.endpoint(edge.dst_id),
        recorded_until=view.at,
    )


def _collect_matched_edges(
    store: BeliefStore,
    *,
    resolved_id: str | None,
    belief_ref: str,
    clean_edge_type: str,
    valid_at_dt: datetime | None,
    observed_since_dt: datetime | None,
    observed_until_dt: datetime,
) -> dict[_EdgeKey, _EdgeMatch]:
    if belief_ref.strip() and resolved_id is None:
        return {}
    candidate_edges = store.edges_for(resolved_id) if resolved_id is not None else list(store.edges.values())
    matched_edges: dict[_EdgeKey, _EdgeMatch] = {}
    for edge in sorted(candidate_edges, key=lambda item: (item.edge_type, item.src_id, item.dst_id)):
        if clean_edge_type and edge.edge_type != clean_edge_type:
            continue
        if not edge.temporal_contexts:
            continue
        contexts = [
            dict(ctx)
            for ctx in edge.temporal_contexts
            if edge.context_recorded_by(ctx, observed_until_dt)
            and _context_matches(
                ctx,
                valid_at=valid_at_dt,
                observed_since=observed_since_dt,
                observed_until=observed_until_dt,
            )
        ]
        if contexts:
            matched_edges[(edge.edge_type, edge.src_id, edge.dst_id)] = (edge, contexts)
    return matched_edges


def load_history_ledger(directory: Path, expert_name: str, belief_ref: str) -> PositionLedger | None:
    """Only an expert-wide request can read positions. They have no belief IDs."""
    if belief_ref.strip():
        return None
    return load_ledger(part_in(directory, "hold_history"), expert_name=expert_name)


def pack_historical_evidence(
    store: BeliefStore,
    *,
    observed_until: str | datetime,
    valid_at: str | datetime | None = None,
    observed_since: str | datetime | None = None,
    edge_type: str = "",
    belief_ref: str = "",
    limit: int = _DEFAULT_LIMIT,
    ledger: PositionLedger | None = None,
    expert_name: str = "",
) -> dict[str, Any]:
    """Pack a strict point-in-time historical evidence packet as of ``observed_until``.

    Every endpoint belief field (claim, confidence, status, evidence_refs,
    last_observed_at) is reconstructed strictly from revision events at or
    before ``observed_until``; post-cutoff writes to live beliefs cannot leak
    into the packet, and endpoints without retained revision evidence are
    explicitly marked ``"unknown"``.
    """
    observed_until_dt = _require_iso_instant("observed_until", observed_until)
    valid_at_dt = _parse_iso_instant("valid_at", valid_at)
    observed_since_dt = _parse_iso_instant("observed_since", observed_since)
    if observed_since_dt is not None and observed_since_dt > observed_until_dt:
        raise ValueError("observed_since must be earlier than or equal to observed_until")

    clean_edge_type = edge_type.strip()
    if clean_edge_type and clean_edge_type not in EDGE_TYPES:
        raise ValueError(f"edge_type must be one of {', '.join(EDGE_TYPES)}")

    bounded_limit = max(1, min(int(limit), _MAX_LIMIT))
    history = _History(store)
    view = _Cutoff(history, observed_until_dt)
    resolved_id = view.resolve(belief_ref)
    matched_edges = _collect_matched_edges(
        store,
        resolved_id=resolved_id,
        belief_ref=belief_ref,
        clean_edge_type=clean_edge_type,
        valid_at_dt=valid_at_dt,
        observed_since_dt=observed_since_dt,
        observed_until_dt=observed_until_dt,
    )

    matched_belief = view.endpoint(resolved_id) if resolved_id is not None else None
    returned = [_pack_match(matched_edges[key], view) for key in list(matched_edges)[:bounded_limit]]
    packet: dict[str, Any] = {
        "packet_boundary": "strict_historical",
        "expert_name": expert_name or store.expert_name,
        "filters": {
            "observed_until": observed_until_dt.isoformat(),
            "valid_at": valid_at_dt.isoformat() if valid_at_dt is not None else "",
            "observed_since": observed_since_dt.isoformat() if observed_since_dt is not None else "",
            "edge_type": clean_edge_type,
            "belief_ref": belief_ref,
            "limit": bounded_limit,
        },
        "matched_belief": matched_belief,
        "total_edges": len(matched_edges),
        "returned_edges": len(returned),
        "edges": returned,
        "window_truncated": history.truncated,
    }
    if ledger is not None and not belief_ref.strip():
        packet["positions"] = [version.to_dict() for version in ledger.as_of(observed_until_dt.isoformat())]
    return packet


def _belief_changed(before: dict[str, Any], after: dict[str, Any]) -> bool:
    return (
        before.get("claim") != after.get("claim")
        or before.get("confidence") != after.get("confidence")
        or before.get("trust_class") != after.get("trust_class")
        or before.get("effective_confidence") != after.get("effective_confidence")
        or before.get("evidence_refs") != after.get("evidence_refs")
    )


def _diff_belief_maps(
    before_map: dict[str, dict[str, Any]],
    after_map: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    added: list[dict[str, Any]] = []
    revised: list[dict[str, Any]] = []
    archived: list[dict[str, Any]] = []
    restored: list[dict[str, Any]] = []
    added_then_archived: list[dict[str, Any]] = []
    unchanged_count = 0

    for bid in sorted(set(before_map) | set(after_map)):
        before = before_map.get(bid)
        after = after_map.get(bid)
        b_status = before["status"] if before is not None else None
        a_status = after["status"] if after is not None else None
        if b_status is None and a_status == "open" and after is not None:
            added.append(after)
        elif b_status is None and a_status == "archived" and after is not None:
            # Created and withdrawn inside the window: absent at both ends, but it happened.
            added_then_archived.append(after)
        elif b_status == "open" and a_status == "archived" and before is not None and after is not None:
            archived.append({"belief_id": bid, "before": before, "after": after})
        elif b_status == "archived" and a_status == "open" and before is not None and after is not None:
            restored.append({"belief_id": bid, "before": before, "after": after})
        elif b_status == "open" and a_status == "open" and before is not None and after is not None:
            if _belief_changed(before, after):
                b_conf = before.get("confidence")
                a_conf = after.get("confidence")
                delta = (
                    round(a_conf - b_conf, 3)
                    if isinstance(b_conf, (int, float)) and isinstance(a_conf, (int, float))
                    else None
                )
                prior_refs = set(before.get("evidence_refs") or ())
                added_refs = [ref for ref in (after.get("evidence_refs") or ()) if ref not in prior_refs]
                revised.append(
                    {
                        "belief_id": bid,
                        "before": before,
                        "after": after,
                        "claim_changed": before.get("claim") != after.get("claim"),
                        "confidence_delta": delta,
                        "added_evidence_refs": added_refs,
                    }
                )
            else:
                unchanged_count += 1
    return {
        "added": added,
        "revised": revised,
        "archived": archived,
        "restored": restored,
        "added_then_archived": added_then_archived,
        "unchanged_count": unchanged_count,
    }


def _diff_edges(
    store: BeliefStore,
    before: _Cutoff,
    after: _Cutoff,
    edge_type: str,
    belief_ref: str,
    resolved: str | None,
) -> dict[str, Any]:
    """Compare all matching identities before bounding the returned details."""

    def matches(view: _Cutoff) -> dict[_EdgeKey, _EdgeMatch]:
        return _collect_matched_edges(
            store,
            resolved_id=resolved,
            belief_ref=belief_ref,
            clean_edge_type=edge_type,
            valid_at_dt=None,
            observed_since_dt=None,
            observed_until_dt=view.at,
        )

    left, right = matches(before), matches(after)
    added = sorted(right.keys() - left.keys())
    removed = sorted(left.keys() - right.keys())
    return {
        "added": [_pack_match(right[key], after) for key in added[:_MAX_LIMIT]],
        "removed": [_pack_match(left[key], before) for key in removed[:_MAX_LIMIT]],
        "total_added": len(added),
        "total_removed": len(removed),
        "details_truncated": max(len(added), len(removed)) > _MAX_LIMIT,
        "unchanged_count": len(left.keys() & right.keys()),
    }


def _diff_positions(
    ledger: PositionLedger | None,
    from_iso: str,
    to_iso: str,
) -> dict[str, Any] | None:
    if ledger is None:
        return None
    before_by_q = {v.question: v.to_dict() for v in ledger.as_of(from_iso)}
    after_by_q = {v.question: v.to_dict() for v in ledger.as_of(to_iso)}
    added = [after_by_q[q] for q in sorted(set(after_by_q) - set(before_by_q))]
    removed = [before_by_q[q] for q in sorted(set(before_by_q) - set(after_by_q))]
    revised: list[dict[str, Any]] = []
    unchanged_count = 0
    for q in sorted(set(before_by_q) & set(after_by_q)):
        if before_by_q[q] != after_by_q[q]:
            revised.append({"question": q, "before": before_by_q[q], "after": after_by_q[q]})
        else:
            unchanged_count += 1
    return {"added": added, "revised": revised, "removed": removed, "unchanged_count": unchanged_count}


def diff_historical_evidence(
    store: BeliefStore,
    *,
    from_as_of: str | datetime,
    to_as_of: str | datetime,
    edge_type: str = "",
    belief_ref: str = "",
    ledger: PositionLedger | None = None,
    expert_name: str = "",
) -> dict[str, Any]:
    """Compare two strict point-in-time cutoffs strictly from retained revision history ($0)."""
    from_dt = _require_iso_instant("from_as_of", from_as_of)
    to_dt = _require_iso_instant("to_as_of", to_as_of)
    if from_dt >= to_dt:
        raise ValueError("from_as_of must be strictly earlier than to_as_of")

    clean_type = edge_type.strip()
    if clean_type and clean_type not in EDGE_TYPES:
        raise ValueError(f"edge_type must be one of {', '.join(EDGE_TYPES)}")
    history = _History(store)
    before, after = _Cutoff(history, from_dt), _Cutoff(history, to_dt)
    # Resolve a prefix once. A correction can change the words, but not the target ID.
    resolved = before.resolve(belief_ref) or after.resolve(belief_ref)
    if belief_ref.strip() and resolved is None:
        belief_diff = _diff_belief_maps({}, {})
    else:
        belief_diff = _diff_belief_maps(
            before.beliefs(include_archived=True, selected=resolved),
            after.beliefs(include_archived=True, selected=resolved),
        )
    edge_diff = _diff_edges(store, before, after, clean_type, belief_ref, resolved)
    # Positions have no belief ID. Do not include unrelated ledger entries in a scoped result.
    position_diff = None if belief_ref.strip() else _diff_positions(ledger, from_dt.isoformat(), to_dt.isoformat())

    result: dict[str, Any] = {
        "schema_version": HISTORICAL_DIFF_SCHEMA_VERSION,
        "kind": HISTORICAL_DIFF_KIND,
        "packet_boundary": "strict_historical_diff",
        "expert_name": expert_name or store.expert_name,
        "from_as_of": from_dt.isoformat(),
        "to_as_of": to_dt.isoformat(),
        "cost_usd": 0.0,
        "writes_canonical_state": False,
        "window_truncated": history.truncated,
        "beliefs": belief_diff,
        "edges": edge_diff,
        "summary": {
            "beliefs_added": len(belief_diff["added"]),
            "beliefs_revised": len(belief_diff["revised"]),
            "beliefs_archived": len(belief_diff["archived"]),
            "beliefs_restored": len(belief_diff["restored"]),
            "beliefs_added_then_archived": len(belief_diff["added_then_archived"]),
            "beliefs_unchanged": belief_diff["unchanged_count"],
            "edges_added": edge_diff["total_added"],
            "edges_removed": edge_diff["total_removed"],
            "edges_unchanged": edge_diff["unchanged_count"],
        },
    }
    if position_diff is not None:
        result["positions"] = position_diff
        result["summary"]["positions_added"] = len(position_diff["added"])
        result["summary"]["positions_revised"] = len(position_diff["revised"])
        result["summary"]["positions_removed"] = len(position_diff["removed"])
    return result


__all__ = [
    "HISTORICAL_DIFF_KIND",
    "HISTORICAL_DIFF_SCHEMA_VERSION",
    "diff_historical_evidence",
    "pack_historical_evidence",
    "reconstruct_beliefs_as_of",
    "reconstruct_endpoint_as_of",
]
