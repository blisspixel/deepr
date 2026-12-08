"""Typed belief-graph edge primitives."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from deepr.experts.edge_temporal import normalize_temporal_context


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
    """

    src_id: str
    dst_id: str
    edge_type: str  # one of EDGE_TYPES
    provenance: list[str] = field(default_factory=list)
    temporal_contexts: list[dict[str, str]] = field(default_factory=list)
    provenance_observations: list[dict[str, Any]] = field(default_factory=list)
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
            created_at=datetime.fromisoformat(data["created_at"]) if data.get("created_at") else _utc_now(),
        )


def filter_edge_provenance_for_contexts(
    edge: Edge,
    matched_contexts: list[dict[str, str]],
    *,
    filters_active: bool,
) -> tuple[list[str], list[str]]:
    """Return ``(provenance, unattributed_legacy_provenance)`` for a temporal edge view.

    When temporal filters are inactive, returns the full aggregate provenance
    for retrospective readability. When temporal filters are active, includes
    only provenance explicitly linked to one of ``matched_contexts`` and
    discloses any legacy provenance entries that lack observation links instead
    of silently leaking later writes into an earlier cutoff.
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
        if ctx in matched_contexts and prov not in matched_prov:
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
