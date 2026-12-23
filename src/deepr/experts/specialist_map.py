"""Deterministic authorized returning-specialist provenance map (#418, $0).

Builds a read-only view over declared specialist identity and authorized
referrals following W3C PROV derivation and attribution separation:
- Authorized questions and retained evidence only; never infers inner traits or
  unobserved model availability and adds zero model calls ($0.00).
- Private markers never cross boundaries; referrals sharing one origin SHA or
  origin key collapse into one independent evidence origin.
- Superseded or withdrawn evidence marks dependent views as historical rather
  than current.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

SPECIALIST_MAP_SCHEMA_VERSION = "deepr-specialist-map-v1"
SPECIALIST_MAP_KIND = "deepr.experts.specialist_map"


@dataclass(frozen=True)
class SpecialistMapEntry:
    """One authorized specialist card grounded in retained briefs and profiles."""

    stable_key: str
    chosen_name: str
    declared_scope: tuple[str, ...]
    freshness_at: str
    last_evidence_version: str
    open_questions: tuple[str, ...]
    material_uncertainty: tuple[str, ...]
    status: Literal["current", "historical"] = "current"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ReferralProvenance:
    """One authorized inter-specialist referral path under W3C PROV roles."""

    from_expert: str
    to_expert: str
    claim_id: str
    source_sha256: str
    source_origin: str
    prov_relation: Literal["wasDerivedFrom", "wasAttributedTo"] = "wasAttributedTo"
    status: Literal["current", "historical", "withdrawn"] = "current"
    supporting_passage: str = ""
    dissent: str = ""
    counterevidence: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _contains_private_marker(text: str, markers: Sequence[str]) -> bool:
    return any(marker and marker in text for marker in markers)


def _sanitize_list(items: Sequence[str], markers: Sequence[str]) -> tuple[str, ...]:
    cleaned: list[str] = []
    for raw in items:
        text = str(raw or "").strip()
        if text and not _contains_private_marker(text, markers):
            cleaned.append(text)
    return tuple(cleaned)


def build_specialist_map(
    entries: Sequence[SpecialistMapEntry],
    *,
    referrals: Sequence[ReferralProvenance] = (),
    withdrawn_shas: Sequence[str] = (),
    superseded_versions: Sequence[str] = (),
    private_markers: Sequence[str] = (),
) -> dict[str, Any]:
    """Assemble an authorized read-only specialist map with single-origin dedup."""
    markers = [m for m in private_markers if m]
    withdrawn = {s.strip().lower() for s in withdrawn_shas if s and s.strip()}
    superseded = {v.strip() for v in superseded_versions if v and v.strip()}

    projected_entries: list[dict[str, Any]] = []
    for entry in sorted(entries, key=lambda item: item.stable_key):
        status = entry.status
        if entry.last_evidence_version in superseded or entry.last_evidence_version.lower() in withdrawn:
            status = "historical"
        projected_entries.append(
            SpecialistMapEntry(
                stable_key=entry.stable_key,
                chosen_name=entry.chosen_name,
                declared_scope=_sanitize_list(entry.declared_scope, markers),
                freshness_at=entry.freshness_at,
                last_evidence_version=entry.last_evidence_version,
                open_questions=_sanitize_list(entry.open_questions, markers),
                material_uncertainty=_sanitize_list(entry.material_uncertainty, markers),
                status=status,
            ).to_dict()
        )

    origin_groups: dict[str, list[str]] = {}
    projected_referrals: list[dict[str, Any]] = []
    blocked_referrals = 0
    for ref in referrals:
        joined = f"{ref.claim_id}\n{ref.supporting_passage}\n{ref.dissent}\n{ref.source_origin}"
        if _contains_private_marker(joined, markers):
            blocked_referrals += 1
            continue
        sha = ref.source_sha256.strip().lower()
        status = ref.status
        if sha and sha in withdrawn:
            status = "withdrawn"
        origin_key = (ref.source_origin or sha or ref.claim_id).strip()
        if status == "current":
            origin_groups.setdefault(origin_key, [])
            if ref.claim_id not in origin_groups[origin_key]:
                origin_groups[origin_key].append(ref.claim_id)
        projected_referrals.append(
            ReferralProvenance(
                from_expert=ref.from_expert,
                to_expert=ref.to_expert,
                claim_id=ref.claim_id,
                source_sha256=sha,
                source_origin=origin_key,
                prov_relation=ref.prov_relation,
                status=status,
                supporting_passage=ref.supporting_passage,
                dissent=ref.dissent,
                counterevidence=_sanitize_list(ref.counterevidence, markers),
            ).to_dict()
        )

    return {
        "schema_version": SPECIALIST_MAP_SCHEMA_VERSION,
        "kind": SPECIALIST_MAP_KIND,
        "contract": {
            "read_only": True,
            "cost_usd": 0.0,
            "infers_traits_or_availability": False,
            "prov_model": "W3C-PROV-derivation-and-attribution",
        },
        "specialists": projected_entries,
        "referrals": projected_referrals,
        "independent_evidence_origins": len(origin_groups),
        "origin_groups": {key: sorted(val) for key, val in sorted(origin_groups.items())},
        "blocked_private_referrals": blocked_referrals,
    }


def diff_specialist_maps(before: Mapping[str, Any], after: Mapping[str, Any]) -> dict[str, Any]:
    """Compare before/after authorized specialist maps across a dated position or source change."""
    b_map = {str(e["stable_key"]): e for e in before.get("specialists", []) if isinstance(e, Mapping)}
    a_map = {str(e["stable_key"]): e for e in after.get("specialists", []) if isinstance(e, Mapping)}
    changed: list[dict[str, Any]] = []
    for key in sorted(set(b_map) | set(a_map)):
        if key not in b_map:
            changed.append({"stable_key": key, "change": "added", "after": a_map[key]})
        elif key not in a_map:
            changed.append({"stable_key": key, "change": "removed", "before": b_map[key]})
        elif b_map[key] != a_map[key]:
            changed.append({"stable_key": key, "change": "updated", "before": b_map[key], "after": a_map[key]})

    b_refs = {str(r["claim_id"]): r for r in before.get("referrals", []) if isinstance(r, Mapping)}
    a_refs = {str(r["claim_id"]): r for r in after.get("referrals", []) if isinstance(r, Mapping)}
    newly_historical = [
        cid
        for cid, after_r in a_refs.items()
        if after_r.get("status") in {"historical", "withdrawn"} and b_refs.get(cid, {}).get("status") == "current"
    ]
    return {
        "changed_specialists": changed,
        "newly_historical_or_withdrawn_referrals": sorted(newly_historical),
        "independent_origins_before": int(before.get("independent_evidence_origins", 0)),
        "independent_origins_after": int(after.get("independent_evidence_origins", 0)),
    }
