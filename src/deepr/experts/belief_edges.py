"""Typed belief-graph edge primitives."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from deepr.experts.edge_temporal import normalize_temporal_context, parse_iso_temporal


def _utc_now() -> datetime:
    return datetime.now(UTC)


# Edge types for the typed belief graph (TKG step 2, see
# docs/design/temporal-knowledge-graph.md). "contradicts" is symmetric;
# the others are directed src -> dst.
EDGE_TYPES = ("supports", "contradicts", "enables", "derived_from")
_SYMMETRIC_EDGE_TYPES = ("contradicts",)
CONTRADICTION_MODEL_CONFIRMED = "model_confirmed"
CONTRADICTION_UNVERIFIED = "unverified"


@dataclass
class Edge:
    """A typed relationship between two beliefs.

    Provenance accumulates: re-asserting the same relationship from a new
    report adds provenance to the existing edge instead of duplicating it
    (the dedup policy from the TKG design doc). ``provenance_observations``
    preserves per-observation source links so historical cutoffs exclude
    provenance added after the cutoff without losing retrospective history.

    ``observation_records`` holds the time this store first recorded each
    observation. A temporal context carries the times a source reports
    (when something held, when it was observed). Those are supplied by the
    writer and can be earlier than the write. Only the record time says
    what this store could have known at a cutoff.
    """

    src_id: str
    dst_id: str
    edge_type: str  # one of EDGE_TYPES
    provenance: list[str] = field(default_factory=list)
    temporal_contexts: list[dict[str, str]] = field(default_factory=list)
    provenance_observations: list[dict[str, Any]] = field(default_factory=list)
    observation_records: list[dict[str, Any]] = field(default_factory=list)
    created_at: datetime = field(default_factory=_utc_now)

    def key(self) -> tuple[str, str, str]:
        """Canonical identity. Symmetric types sort endpoints so A-B == B-A."""
        if self.edge_type in _SYMMETRIC_EDGE_TYPES:
            lo, hi = sorted((self.src_id, self.dst_id))
            return (lo, hi, self.edge_type)
        return (self.src_id, self.dst_id, self.edge_type)

    def touches(self, belief_id: str) -> bool:
        return belief_id in (self.src_id, self.dst_id)

    def record_observation(
        self,
        provenance: str = "",
        temporal_context: dict[str, str] | None = None,
        *,
        recorded_at: datetime | None = None,
    ) -> None:
        """Append provenance and temporal context while linking them when both are present."""
        clean_prov = str(provenance or "").strip()
        if clean_prov and clean_prov not in self.provenance:
            self.provenance.append(clean_prov)
        normalized = normalize_temporal_context(temporal_context)
        if normalized and normalized not in self.temporal_contexts:
            self.temporal_contexts.append(normalized)
        if clean_prov and normalized:
            obs = {"provenance": clean_prov, "temporal_context": normalized}
            if obs not in self.provenance_observations:
                self.provenance_observations.append(obs)
        if normalized and self._recorded_at(normalized, clean_prov) is None:
            # Keep the first record time. Asserting the same observation
            # again later does not make it older or newer.
            self.observation_records.append(
                {
                    "temporal_context": dict(normalized),
                    "provenance": clean_prov,
                    "recorded_at": _as_utc(recorded_at or _utc_now()).isoformat(),
                }
            )

    def _recorded_at(self, context: dict[str, str], provenance: str) -> datetime | None:
        for record in self.observation_records:
            if record["temporal_context"] == context and record["provenance"] == provenance:
                return datetime.fromisoformat(record["recorded_at"])
        return None

    def context_recorded_by(self, context: dict[str, str], cutoff: datetime) -> bool:
        """Whether this store had recorded ``context`` at or before ``cutoff``.

        An edge written before record times were kept has none to consult.
        Its own creation time is then the only evidence: an edge first
        written after the cutoff cannot have held any context before it.
        """
        cutoff = _as_utc(cutoff)
        times = [
            datetime.fromisoformat(record["recorded_at"])
            for record in self.observation_records
            if record["temporal_context"] == context
        ]
        if times:
            return min(times) <= cutoff
        return _as_utc(self.created_at) <= cutoff

    def provenance_recorded_by(self, context: dict[str, str], provenance: str, cutoff: datetime) -> bool:
        """Whether ``provenance`` was linked to ``context`` at or before ``cutoff``."""
        recorded = self._recorded_at(context, provenance)
        if recorded is None:
            return _as_utc(self.created_at) <= _as_utc(cutoff)
        return recorded <= _as_utc(cutoff)

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "src_id": self.src_id,
            "dst_id": self.dst_id,
            "edge_type": self.edge_type,
            "provenance": list(self.provenance),
            "created_at": self.created_at.isoformat(),
        }
        if self.temporal_contexts:
            out["temporal_contexts"] = [dict(context) for context in self.temporal_contexts]
        if self.provenance_observations:
            out["provenance_observations"] = [
                {
                    "provenance": str(item["provenance"]),
                    "temporal_context": dict(item["temporal_context"]),
                }
                for item in self.provenance_observations
            ]
        if self.observation_records:
            out["observation_records"] = [
                {
                    "provenance": str(item["provenance"]),
                    "temporal_context": dict(item["temporal_context"]),
                    "recorded_at": str(item["recorded_at"]),
                }
                for item in self.observation_records
            ]
        return out

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Edge:
        if not isinstance(data, dict):
            raise TypeError(f"Edge record must be a dict, got {type(data).__name__}")
        raw_obs = data.get("provenance_observations") or []
        observations: list[dict[str, Any]] = []
        if isinstance(raw_obs, list):
            for entry in raw_obs:
                if not isinstance(entry, dict):
                    continue
                prov = str(entry.get("provenance") or "").strip()
                ctx = normalize_temporal_context(entry.get("temporal_context"))
                if prov and ctx:
                    obs = {"provenance": prov, "temporal_context": ctx}
                    if obs not in observations:
                        observations.append(obs)
        raw_prov = data.get("provenance")
        raw_contexts = data.get("temporal_contexts")
        return cls(
            src_id=data["src_id"],
            dst_id=data["dst_id"],
            edge_type=data["edge_type"],
            provenance=list(raw_prov) if isinstance(raw_prov, list) else [],
            temporal_contexts=[
                normalized
                for raw in (raw_contexts if isinstance(raw_contexts, list) else [])
                if (normalized := normalize_temporal_context(raw))
            ],
            provenance_observations=observations,
            observation_records=_load_observation_records(data.get("observation_records")),
            created_at=datetime.fromisoformat(data["created_at"]) if data.get("created_at") else _utc_now(),
        )


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _load_observation_records(raw: Any) -> list[dict[str, Any]]:
    """Read stored record times, dropping any entry that is not well formed.

    A dropped entry falls back to the edge's creation time, which can only
    make a historical read more conservative.
    """
    records: list[dict[str, Any]] = []
    for entry in raw if isinstance(raw, list) else []:
        if not isinstance(entry, dict):
            continue
        context = normalize_temporal_context(entry.get("temporal_context"))
        recorded = parse_iso_temporal(str(entry.get("recorded_at") or ""))
        if not context or recorded is None:
            continue
        records.append(
            {
                "temporal_context": context,
                "provenance": str(entry.get("provenance") or "").strip(),
                "recorded_at": recorded.isoformat(),
            }
        )
    return records


def filter_edge_provenance_for_contexts(
    edge: Edge,
    matched_contexts: list[dict[str, str]],
    *,
    filters_active: bool,
    recorded_until: datetime | None = None,
) -> tuple[list[str], list[str]]:
    """Return ``(provenance, unattributed_legacy_provenance)`` for a temporal edge view.

    When temporal filters are inactive, returns the full aggregate provenance
    for retrospective readability. When temporal filters are active, includes
    only provenance explicitly linked to one of ``matched_contexts`` and
    discloses any legacy provenance entries that lack observation links instead
    of silently leaking later writes into an earlier cutoff. With
    ``recorded_until``, a source linked to a matched context after that
    record time is left out as well.
    """
    if not filters_active:
        return list(edge.provenance), []

    linked_all: set[str] = set()
    matched_prov: list[str] = []
    for obs in edge.provenance_observations:
        prov = str(obs.get("provenance") or "").strip()
        ctx = obs.get("temporal_context")
        if not prov or not isinstance(ctx, dict):
            continue
        linked_all.add(prov)
        if ctx not in matched_contexts or prov in matched_prov:
            continue
        if recorded_until is not None and not edge.provenance_recorded_by(ctx, prov, recorded_until):
            continue
        matched_prov.append(prov)

    unattributed = [item for item in edge.provenance if item not in linked_all]
    return matched_prov, unattributed


def contradiction_verification(edge: Edge) -> str:
    """Return provenance-backed assurance for one contradiction edge.

    This classifies the verification process, not whether the claims truly
    contradict. Only explicit model-verification provenance is confirmed;
    migrated, manual, legacy, and lexical-router edges remain unverified.
    """
    if edge.edge_type != "contradicts":
        raise ValueError("contradiction verification requires a contradicts edge")
    if any(
        item == "contradiction_verification:model_confirmed" or item.startswith("claim_verification:")
        for item in edge.provenance
    ):
        return CONTRADICTION_MODEL_CONFIRMED
    return CONTRADICTION_UNVERIFIED


normalized_edge_temporal_context = normalize_temporal_context


__all__ = [
    "CONTRADICTION_MODEL_CONFIRMED",
    "CONTRADICTION_UNVERIFIED",
    "EDGE_TYPES",
    "Edge",
    "contradiction_verification",
    "filter_edge_provenance_for_contexts",
    "normalized_edge_temporal_context",
]
