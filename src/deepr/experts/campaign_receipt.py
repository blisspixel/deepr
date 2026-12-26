"""Read-only multi-expert research campaign receipt and review handoff (#477).

Folds explicitly declared manifest lanes over existing durable formation,
corpus, study, consult trace, and cost-ledger artifacts without launching work,
mutating state, or guessing completion from unrelated experts.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from deepr.config import experts_root as configured_experts_root
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.expert_layout import part_in
from deepr.experts.paths import canonical_expert_dir, expert_slug
from deepr.observability.cost_authority import default_cost_data_dir
from deepr.observability.cost_ledger import CostLedger
from deepr.security.output_safety import sanitize_host_facing_payload, strip_host_paths
from deepr.utils.security import InvalidInputError, is_contained_path

CAMPAIGN_MANIFEST_SCHEMA_VERSION = "deepr-campaign-manifest-v1"
CAMPAIGN_RECEIPT_SCHEMA_VERSION = "deepr-campaign-receipt-v1"

CAMPAIGN_STATUSES = (
    "planned",
    "profile_only",
    "prerequisites_unmet",
    "active",
    "completed_synthesis",
    "incomplete",
    "canceled",
    "stale",
    "unknown_or_missing",
    "independently_reviewed",
    "publication_ineligible",
)


def _redact_path(value: str, *, include_private_paths: bool) -> str:
    return value if include_private_paths else strip_host_paths(value)


def _is_safe_lane_artifact(path: Path, directory: Path) -> bool:
    try:
        if directory.is_symlink():
            return False
        rel = path.relative_to(directory)
    except ValueError:
        return False
    cur = directory
    for part in rel.parts:
        cur = cur / part
        if cur.is_symlink():
            return False
    try:
        return is_contained_path(path.resolve(strict=False), directory.resolve(strict=False)) and path.is_file()
    except OSError:
        return False


def _validate_expert_id(expert_id: str, index: int) -> None:
    if not expert_id or "/" in expert_id or "\\" in expert_id or ".." in expert_id:
        raise ValueError(f"Campaign lane {index} has unsafe or empty 'expert_id'")
    if any(ord(ch) < 32 for ch in expert_id) or Path(expert_id).is_absolute():
        raise ValueError(f"Campaign lane {index} has invalid characters in 'expert_id'")
    try:
        expert_slug(expert_id)
    except InvalidInputError as exc:
        raise ValueError(f"Campaign lane {index} has invalid 'expert_id': {exc}") from exc


def load_campaign_manifest(path: Path) -> dict[str, Any]:
    """Load and strictly validate a declared campaign manifest."""
    if path.is_symlink() or not path.is_file():
        raise ValueError("Campaign manifest must name an existing regular file")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or payload.get("schema_version") != CAMPAIGN_MANIFEST_SCHEMA_VERSION:
        raise ValueError(f"Campaign manifest schema_version must be {CAMPAIGN_MANIFEST_SCHEMA_VERSION!r}")
    lanes = payload.get("lanes")
    if not isinstance(lanes, list) or not lanes:
        raise ValueError("Campaign manifest must declare a non-empty 'lanes' list")
    for idx, lane in enumerate(lanes):
        if not isinstance(lane, dict):
            raise ValueError(f"Campaign lane {idx} must be a mapping")
        expert_id = str(lane.get("expert_id") or "").strip()
        _validate_expert_id(expert_id, idx)
    return payload


def _read_json_checked(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    if path.is_symlink():
        return None, f"symlink:{path.name}"
    if not path.exists():
        return None, None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, ValueError):
        return None, f"unreadable:{path.name}"
    if not isinstance(data, dict):
        return None, f"invalid_type:{path.name}"
    return data, None


_FORM_STATUS_MAP = {
    "running": "active",
    "canceled": "canceled",
    "cancelled": "canceled",
    "incomplete": "incomplete",
    "interrupted": "incomplete",
}


def _lane_status(
    *,
    lane: Mapping[str, Any],
    profile: dict[str, Any] | None,
    formation: dict[str, Any] | None,
    noticed: dict[str, Any] | None,
    hold: dict[str, Any] | None,
    is_stale: bool,
    state_errors: list[str],
    has_sources: bool,
) -> str:
    if state_errors or profile is None:
        return "unknown_or_missing"
    if str(lane.get("review_status") or "").strip().lower() == "independently_reviewed":
        return "independently_reviewed"
    pub_blocked = str(lane.get("publication_status") or "").strip().lower() == "ineligible" or bool(
        lane.get("publication_blocked")
    )
    if pub_blocked:
        return "publication_ineligible"
    if is_stale:
        return "stale"
    form_status = str((formation or {}).get("status") or "")
    if form_status in _FORM_STATUS_MAP:
        return _FORM_STATUS_MAP[form_status]
    if hold is not None and isinstance(hold.get("positions"), list) and hold["positions"] and noticed is not None:
        return "completed_synthesis"
    if lane.get("prerequisites_met") is False or (
        formation is None and not has_sources and lane.get("requires_sources")
    ):
        return "prerequisites_unmet"
    return "profile_only" if formation is None else "incomplete"


def _resolve_lane_dir(expert_id: str, experts_root: Path | None) -> tuple[Path, list[str]]:
    base = (experts_root if experts_root is not None else configured_experts_root()).resolve(strict=False)
    try:
        directory = canonical_expert_dir(expert_id, base_path=base)
    except (InvalidInputError, ValueError):
        return base / "invalid-expert", ["unsafe_expert_path"]
    if directory.is_symlink() or not is_contained_path(directory.resolve(strict=False), base):
        return directory, ["unsafe_expert_path"]
    return directory, []


def _summarize_lane(
    lane: Mapping[str, Any],
    *,
    experts_root: Path | None,
    ledger_cost_by_expert: Mapping[str, float],
    include_private_paths: bool,
) -> dict[str, Any]:
    expert_id = str(lane["expert_id"]).strip()
    directory, state_errors = _resolve_lane_dir(expert_id, experts_root)

    profile, err = _read_json_checked(directory / "profile.json") if not state_errors else (None, None)
    if err:
        state_errors.append(err)
    formation, err = _read_json_checked(directory / "formation/current.json") if not state_errors else (None, None)
    if err:
        state_errors.append(err)
    noticed, err = _read_json_checked(part_in(directory, "noticed")) if not state_errors else (None, None)
    if err:
        state_errors.append(err)
    hold, err = _read_json_checked(part_in(directory, "hold_current")) if not state_errors else (None, None)
    if err:
        state_errors.append(err)

    corpus: CorpusStore | None = None
    active_entries = []
    distinct_origin_count = 0
    if (
        not state_errors
        and not (directory / "corpus").is_symlink()
        and not (directory / "corpus/index.jsonl").is_symlink()
    ):
        corpus = CorpusStore(expert_id, storage_dir=directory / "corpus")
        active_entries = corpus.active_entries()
        distinct_origin_count = len(corpus.distinct_origins())
    current_shas = sorted(entry.sha256 for entry in active_entries)

    study_cov = (noticed or {}).get("coverage") if isinstance((noticed or {}).get("coverage"), dict) else {}
    study_totals = (noticed or {}).get("totals") if isinstance((noticed or {}).get("totals"), dict) else {}
    studied_shas = sorted(
        {
            sha
            for outcome in ((noticed or {}).get("outcomes") or [])
            if isinstance(outcome, dict)
            for f in (outcome.get("findings") or [])
            if isinstance(f, dict)
            for sha in (f.get("corpus_shas") or [])
        }
    )
    recorded_study_sources = int(study_cov.get("corpus_sources", len(studied_shas)) or 0)
    is_stale = bool(noticed is not None and current_shas and recorded_study_sources != len(current_shas))

    status = _lane_status(
        lane=lane,
        profile=profile,
        formation=formation,
        noticed=noticed,
        hold=hold,
        is_stale=is_stale,
        state_errors=state_errors,
        has_sources=bool(current_shas),
    )

    advisory_checks = lane.get("advisory_citation_check")
    if not isinstance(advisory_checks, dict):
        advisory_checks = {"checked_pairs": 0, "supported_count": 0, "unsupported_count": 0, "unverified_count": 0}

    artifact_refs = []
    for rel in ("formation/current.json", "noticed/current.json", "hold/current.json", "knowledge/INDEX.md"):
        candidate = directory / rel
        if not state_errors and _is_safe_lane_artifact(candidate, directory):
            artifact_refs.append(f"{directory.name}/{rel}" if not include_private_paths else str(candidate))

    slug_cost = ledger_cost_by_expert.get(_safe_slug(expert_id))
    cost_usd = slug_cost if slug_cost is not None else (formation or {}).get("api_cost_usd", 0.0)
    return {
        "expert_id": expert_id,
        "wave": int(lane.get("wave", 1) or 1),
        "role": str(lane.get("role") or ""),
        "status": status,
        "stage": str(
            (formation or {}).get("stage") or ("complete" if status == "completed_synthesis" else "unstarted")
        ),
        "publication_eligible": bool(lane.get("publication_eligible", False)),
        "independently_reviewed": status == "independently_reviewed",
        "corpus_at_study": {
            "source_count": recorded_study_sources,
            "cited_source_count": int(study_cov.get("cited_sources", len(studied_shas)) or 0),
        },
        "corpus_current": {
            "active_source_count": len(current_shas),
            "distinct_origins": distinct_origin_count,
            "drifted_since_study": is_stale,
        },
        "coverage": {
            "findings": int(study_totals.get("findings", 0) or 0),
            "grounded_findings": int(study_totals.get("grounded_findings", 0) or 0),
            "cross_source_findings": int(study_totals.get("cross_source_findings", 0) or 0),
            "failed_anchors": sum(
                int(f.get("ungrounded_anchor_count", 0) or 0)
                for outcome in ((noticed or {}).get("outcomes") or [])
                if isinstance(outcome, dict)
                for f in (outcome.get("findings") or [])
                if isinstance(f, dict)
            ),
        },
        "advisory_citation_check": {
            "checked_pairs": int(advisory_checks.get("checked_pairs", 0) or 0),
            "supported_count": int(advisory_checks.get("supported_count", 0) or 0),
            "unsupported_count": int(advisory_checks.get("unsupported_count", 0) or 0),
            "unverified_count": int(advisory_checks.get("unverified_count", 0) or 0),
        },
        "cost_usd": round(float(cost_usd or 0.0), 6),
        "updated_at": str((formation or {}).get("updated_at") or (profile or {}).get("last_active") or ""),
        "authored_notes_preserved": (
            not state_errors and _is_safe_lane_artifact(directory / "knowledge/authored_notes.md", directory)
        ),
        "artifact_refs": artifact_refs,
        "state_errors": state_errors,
        "diagnostic_note": _redact_path(
            str((formation or {}).get("progress") or ""), include_private_paths=include_private_paths
        ),
    }


def _safe_slug(expert: str) -> str:
    try:
        return expert_slug(expert)
    except (InvalidInputError, ValueError):
        return expert.strip().lower()


def _ledger_costs(ledger: CostLedger | None) -> dict[str, float]:
    """Read ledger costs without creating files or lockfiles when checking defaults."""
    totals: dict[str, float] = {}
    if ledger is not None:
        events = ledger.get_events()
        for ev in events:
            expert = str((ev.metadata or {}).get("expert") or "")
            if expert:
                slug = _safe_slug(expert)
                totals[slug] = totals.get(slug, 0.0) + float(ev.cost_usd or 0.0)
        return totals

    ledger_path = default_cost_data_dir() / "cost_ledger.jsonl"
    if not ledger_path.is_file():
        return totals
    try:
        for line in ledger_path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            row = json.loads(stripped)
            if not isinstance(row, dict):
                continue
            meta = row.get("metadata") if isinstance(row.get("metadata"), dict) else {}
            expert = str(meta.get("expert") or "")
            if expert:
                slug = _safe_slug(expert)
                totals[slug] = totals.get(slug, 0.0) + float(row.get("cost_usd", 0.0) or 0.0)
    except (OSError, json.JSONDecodeError, ValueError, TypeError):
        return totals
    return totals


def build_campaign_receipt(
    manifest: Mapping[str, Any],
    *,
    experts_root: Path | None = None,
    ledger: CostLedger | None = None,
    include_private_paths: bool = False,
    wave_filter: int | None = None,
    status_filter: str | None = None,
) -> dict[str, Any]:
    """Build a deterministic read-only campaign receipt over declared manifest lanes."""
    costs = _ledger_costs(ledger)

    all_lanes = [
        _summarize_lane(
            lane,
            experts_root=experts_root,
            ledger_cost_by_expert=costs,
            include_private_paths=include_private_paths,
        )
        for lane in (manifest.get("lanes") or [])
        if isinstance(lane, Mapping)
    ]
    filtered = [
        row
        for row in all_lanes
        if (wave_filter is None or row["wave"] == wave_filter) and (not status_filter or row["status"] == status_filter)
    ]

    counts_by_status: dict[str, int] = {}
    waves: dict[int, dict[str, int]] = {}
    for row in all_lanes:
        counts_by_status[row["status"]] = counts_by_status.get(row["status"], 0) + 1
        bucket = waves.setdefault(row["wave"], {"declared": 0, "completed": 0, "incomplete_or_missing": 0, "stale": 0})
        bucket["declared"] += 1
        if row["status"] in {"completed_synthesis", "independently_reviewed"}:
            bucket["completed"] += 1
        elif row["status"] == "stale":
            bucket["stale"] += 1
        else:
            bucket["incomplete_or_missing"] += 1

    payload = {
        "schema_version": CAMPAIGN_RECEIPT_SCHEMA_VERSION,
        "campaign_id": str(manifest.get("campaign_id") or "campaign"),
        "title": str(manifest.get("title") or "Research Campaign"),
        "read_only": True,
        "launches_workers": False,
        "cost_usd": round(sum(row["cost_usd"] for row in all_lanes), 6),
        "declared_lanes": len(all_lanes),
        "returned_lanes": len(filtered),
        "counts_by_status": dict(sorted(counts_by_status.items())),
        "waves": {str(k): v for k, v in sorted(waves.items())},
        "lanes": filtered,
    }
    return sanitize_host_facing_payload(payload) if not include_private_paths else payload


def render_campaign_markdown(receipt: Mapping[str, Any]) -> str:
    """Render a concise Markdown review handoff without mutating artifacts."""
    lines = [
        f"# Campaign Review Handoff: {receipt.get('title', 'Campaign')}",
        "",
        f"- Campaign ID: `{receipt.get('campaign_id', '')}`",
        f"- Declared lanes: {receipt.get('declared_lanes', 0)}",
        f"- Total API cost: ${float(receipt.get('cost_usd', 0.0)):.4f}",
        "",
        "## Waves",
        "",
    ]
    for wave_id, stats in (receipt.get("waves") or {}).items():
        lines.append(
            f"- Wave {wave_id}: {stats.get('completed', 0)}/{stats.get('declared', 0)} completed, "
            f"{stats.get('stale', 0)} stale, {stats.get('incomplete_or_missing', 0)} incomplete/missing"
        )
    lines.extend(
        [
            "",
            "## Lanes",
            "",
            "| Wave | Expert | Status | Stage | Corpus (Study/Now) | Cost |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
    )
    for lane in receipt.get("lanes") or []:
        study_n = (lane.get("corpus_at_study") or {}).get("source_count", 0)
        now_n = (lane.get("corpus_current") or {}).get("active_source_count", 0)
        lines.append(
            f"| {lane['wave']} | {lane['expert_id']} | {lane['status']} | {lane['stage']} | {study_n}/{now_n} | ${lane['cost_usd']:.2f} |"
        )
    return "\n".join(lines) + "\n"
