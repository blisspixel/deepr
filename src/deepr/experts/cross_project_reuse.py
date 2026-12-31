"""Read-only cross-project specialist discovery, scoped handoff, and baseline comparison (#484).

Reuses existing Deepr domain expertise across independently scoped projects and
agent harnesses at $0.00 without duplicating specialists, mutating canonical
memory, inferring authority from host project IDs, or leaking private project
context across boundaries.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any, cast
from urllib.parse import urlsplit

from deepr.experts.brief_contracts import ExpertBrief, Position
from deepr.experts.consult_context import load_brief, load_study
from deepr.experts.consult_support import bind_study, bound_findings
from deepr.experts.corpus_store import CorpusEntry, CorpusStore
from deepr.experts.edge_temporal import parse_iso_temporal
from deepr.experts.expert_layout import part_in
from deepr.experts.memory_lifecycle_status import inspect_canonical_tkg, inspect_memory_lifecycle
from deepr.experts.paths import expert_slug
from deepr.experts.position_ledger import LedgerUnreadableError, load_ledger, position_sources
from deepr.experts.profile import ExpertProfile, ExpertStore
from deepr.experts.study_contracts import StudyFinding
from deepr.security.output_safety import sanitize_host_facing_payload
from deepr.utils.security import InvalidInputError

CROSS_PROJECT_DISCOVERY_SCHEMA_VERSION = "deepr-specialist-discovery-v1"
CROSS_PROJECT_BRIEF_SCHEMA_VERSION = "deepr-cross-project-brief-v1"
CROSS_PROJECT_COMPARISON_SCHEMA_VERSION = "deepr-returning-vs-fresh-v1"

_WORD_RE = re.compile(r"[a-z0-9]+")
_SOURCE_SHA = re.compile(r"[0-9a-f]{64}")
_STOPWORDS = frozenset(
    "a an and are as at be by for from has have how in is it of on or that the this to was what when which with".split()
)


@dataclass(frozen=True)
class ProjectScopeBoundary:
    """Explicit authorization and isolation boundary for one consuming project episode."""

    project_id: str
    host_id: str = "cli"
    question: str = ""
    scope_authorized: bool = False
    allowed_origins: tuple[str, ...] = ()
    allowed_source_shas: frozenset[str] | None = None
    private_markers: tuple[str, ...] = ()
    inapplicable_contexts: tuple[str, ...] = ()
    temporary_context: tuple[str, ...] = ()
    as_of: str | None = None


@dataclass(frozen=True)
class SpecialistComparisonSide:
    """Measured outcome metrics for one arm of a returning-vs-fresh study."""

    label: str
    retrieved_sources: int
    distinct_origins: int
    duplicate_retrievals: int
    valid_claims: int
    invalid_or_stale_claims: int
    decision_changing_misses: int
    useful_transferable_insights: int
    negative_outcomes_retained: int
    setup_effort: str
    maintenance_effort: str
    latency_seconds: float
    cost_usd: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _tokenize(text: str) -> set[str]:
    return {tok for tok in _WORD_RE.findall((text or "").lower()) if tok not in _STOPWORDS and len(tok) > 2}


def _safe_store(experts_root: Path | None) -> ExpertStore:
    if experts_root is not None:
        return ExpertStore(base_path=str(experts_root), create=False)
    return ExpertStore(create=False)


def _read_json_contained(path: Path, root: Path) -> dict[str, Any] | None:
    if not path.exists() or path.is_symlink():
        return None
    try:
        resolved = path.resolve()
        root_resolved = root.resolve()
        if resolved != root_resolved and root_resolved not in resolved.parents:
            return None
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None
    return payload if isinstance(payload, dict) else None


def _contains_marker(text: str, markers: Sequence[str]) -> bool:
    lowered = text.casefold()
    return any(marker and marker.casefold() in lowered for marker in markers)


def _http_host(value: str) -> str:
    if "\\" in value or any(ord(c) < 33 or ord(c) == 127 for c in value):
        return ""
    try:
        parts = urlsplit(value)
        if parts.scheme not in ("https", "http") or parts.username is not None or parts.port == 0:
            return ""
        return parts.hostname or ""
    except ValueError:
        return ""


def _safe_locator(entry: CorpusEntry) -> str:
    # Do not publish opaque origin labels, file paths, userinfo, or URL parameters.
    candidate = entry.url or entry.origin_key
    if _http_host(candidate) and "?" not in candidate and "#" not in candidate:
        return candidate
    return f"retained:{entry.sha256}"


def _extract_profile_metadata(profile: ExpertProfile, directory: Path) -> dict[str, Any]:
    brief = load_brief(part_in(directory, "hold_current"))
    study = load_study(part_in(directory, "noticed"))
    self_card = _read_json_contained(part_in(directory, "self"), directory)
    lifecycle = inspect_memory_lifecycle(profile.name, directory=directory, include_private_paths=False)

    open_questions = [str(q).strip() for q in (brief.state.live if brief else []) if str(q).strip()]
    if brief and brief.positions:
        open_questions.extend(p.question.strip() for p in brief.positions if p.question.strip())
    card_questions = list((self_card or {}).get("open_questions") or [])
    open_questions.extend(str(q).strip() for q in card_questions if str(q).strip())
    dedup_questions = list(dict.fromkeys(q for q in open_questions if q))

    limitations = [
        str(u).strip()
        for u in ([*(brief.state.unknown if brief else []), *(brief.limitations if brief else [])])
        if str(u).strip()
    ]
    for card_key in ("where_it_is_weak", "limits", "refuses", "boundaries"):
        raw = (self_card or {}).get(card_key)
        if isinstance(raw, list):
            limitations.extend(str(item).strip() for item in raw if str(item).strip())
        elif isinstance(raw, str) and raw.strip():
            limitations.append(raw.strip())

    # Match strictly on substantive field, scope, and recorded knowledge; never on name or portrait.
    match_chunks = [
        str(profile.domain or ""),
        str(profile.description or ""),
        str(getattr(brief, "orientation", "") or ""),
        *list(brief.state.settled if brief else []),
        *dedup_questions,
        *(str(p.stance or "") for p in (brief.positions if brief else [])),
        str((self_card or {}).get("standpoint") or ""),
        str((self_card or {}).get("what_the_subject_is_about") or ""),
        *(str(item) for item in ((self_card or {}).get("glad_to_be_asked_about") or [])),
    ]
    if study:
        match_chunks.extend(f.title for f in study.findings[:30] if f.title)

    corpus_info = lifecycle.get("retained_corpus") or {}
    tkg_info = lifecycle.get("canonical_tkg") or {}
    freshness = (
        profile.last_knowledge_refresh.isoformat()
        if profile.last_knowledge_refresh
        else (profile.updated_at.isoformat() if profile.updated_at else "")
    )
    deliverables = {
        "has_corpus": int(corpus_info.get("source_count", 0) or 0) > 0,
        "has_study": study is not None,
        "has_brief": brief is not None and bool(brief.positions),
        "has_wiki": (directory / "knowledge" / "INDEX.md").is_file(),
        "canonical_tkg_populated": bool(tkg_info.get("populated", False)),
    }
    return {
        "stable_expert_id": expert_slug(profile.name),
        "domain": str(profile.domain or ""),
        "description": str(profile.description or ""),
        "chosen_name": str((self_card or {}).get("chosen_name") or ""),
        "declared_scope": [s for s in (profile.domain, profile.description) if s],
        "open_questions": dedup_questions[:12],
        "limitations": list(dict.fromkeys(limitations))[:10],
        "retained_sources": int(corpus_info.get("source_count", 0) or 0),
        "freshness_at": freshness,
        "deliverables": deliverables,
        "match_tokens": _tokenize(" ".join(match_chunks)),
        "scope_blob": " ".join(match_chunks).lower(),
    }


def discover_reusable_specialists(
    query: str,
    *,
    experts_root: Path | None = None,
    scope_filter: str | None = None,
    max_results: int = 10,
) -> dict[str, Any]:
    """Discover existing domain specialists by field, scope, evidence, and deliverables ($0)."""
    cleaned_query = (query or "").strip()
    if not cleaned_query:
        raise ValueError("A non-empty discovery query is required")
    capped_results = max(1, min(int(max_results), 50))
    query_tokens = _tokenize(cleaned_query)
    if not query_tokens:
        query_tokens = {tok for tok in _WORD_RE.findall(cleaned_query.lower()) if tok}
    scope_needle = (scope_filter or "").strip().lower()

    store = _safe_store(experts_root)
    profiles = store.list_all() if store.base_path.is_dir() else []
    ranked: list[tuple[int, int, str, dict[str, Any]]] = []
    for profile in profiles:
        directory = store.find_existing_dir(profile.name)
        if directory is None:
            continue
        meta = _extract_profile_metadata(profile, directory)
        if scope_needle and scope_needle not in meta["scope_blob"]:
            continue
        overlap = len(query_tokens & meta["match_tokens"])
        if overlap == 0:
            continue
        deliverable_score = sum(1 for flag in meta["deliverables"].values() if flag)
        ranked.append(
            (
                overlap,
                meta["retained_sources"] + deliverable_score,
                meta["stable_expert_id"],
                {
                    "stable_expert_id": meta["stable_expert_id"],
                    "expert_name": profile.name,
                    "chosen_name": meta["chosen_name"] or None,
                    "domain": meta["domain"],
                    "description": meta["description"],
                    "declared_scope": meta["declared_scope"],
                    "open_questions": meta["open_questions"],
                    "retained_sources": meta["retained_sources"],
                    "freshness_at": meta["freshness_at"],
                    "limitations": meta["limitations"],
                    "deliverables": meta["deliverables"],
                    "relevance_overlap": overlap,
                },
            )
        )

    ranked.sort(key=lambda row: (-row[0], -row[1], row[2]))
    matches = [row[3] for row in ranked[:capped_results]]
    payload: dict[str, Any] = {
        "schema_version": CROSS_PROJECT_DISCOVERY_SCHEMA_VERSION,
        "read_only": True,
        "generation_executed": False,
        "writes_canonical_state": False,
        "cost_usd": 0.0,
        "query": cleaned_query,
        "scope_filter": scope_filter or "",
        "match_status": "matched" if matches else "no_relevant_specialist",
        "auto_created": False,
        "selected_unrelated_fallback": False,
        "match_count": len(matches),
        "matches": matches,
        "message": (
            f"Found {len(matches)} domain specialist(s) matching declared scope and evidence."
            if matches
            else "No relevant domain specialist found for the declared scope/query; no expert was created or substituted."
        ),
    }
    return cast(dict[str, Any], sanitize_host_facing_payload(payload))


def _ordinary_file(path: Path, root: Path) -> bool:
    """Allow a configured root alias but no redirected or shared files beneath it."""
    try:
        expected = root.resolve(strict=True) / path.relative_to(root)
        return path.resolve(strict=True) == expected and path.is_file() and path.stat().st_nlink == 1
    except (OSError, RuntimeError, ValueError):
        return False


def _entry_is_permitted(entry: CorpusEntry, boundary: ProjectScopeBoundary, cutoff: Any) -> bool:
    if not all(isinstance(v, str) for v in (entry.sha256, entry.origin_key, entry.url, entry.title, entry.fetched_at)):
        return False
    if not _SOURCE_SHA.fullmatch(entry.sha256) or not entry.origin_key.strip():
        return False
    if boundary.allowed_source_shas is not None and entry.sha256 not in boundary.allowed_source_shas:
        return False
    if boundary.allowed_origins:
        host = _http_host(entry.url or entry.origin_key)
        if not any(
            allowed.strip() and (allowed == entry.origin_key or (host and allowed.lower() == host))
            for allowed in boundary.allowed_origins
        ):
            return False
    if cutoff is not None:
        observed = parse_iso_temporal(entry.fetched_at)
        if observed is None or observed > cutoff:
            return False
    combined = f"{entry.origin_key} {entry.url} {entry.title} {entry.fetched_at}"
    return not _contains_marker(combined, boundary.private_markers)


def _index_permitted_corpus(
    directory: Path, expert_name: str, boundary: ProjectScopeBoundary
) -> tuple[dict[str, CorpusEntry], dict[str, CorpusEntry], int]:
    corpus_dir = directory / "corpus"
    if not _ordinary_file(corpus_dir / "index.jsonl", directory):
        return {}, {}, 0
    cutoff = parse_iso_temporal(boundary.as_of) if boundary.as_of else None
    if boundary.as_of and cutoff is None:
        raise ValueError("boundary.as_of must be a valid ISO 8601 timestamp when supplied")
    try:
        store = CorpusStore(expert_name, storage_dir=corpus_dir, use_index_lock=False, strict_index=True)
    except (OSError, ValueError, TypeError):
        return {}, {}, 0
    permitted_active: dict[str, CorpusEntry] = {}
    permitted_all: dict[str, CorpusEntry] = {}
    excluded = 0
    for entry in store.entries.values():
        if not _entry_is_permitted(entry, boundary, cutoff):
            excluded += 1
            continue
        text = store.read_verified(entry.sha256)
        if not text or not text.strip() or _contains_marker(text, boundary.private_markers):
            excluded += 1
            continue
        # The corpus hash covers LF-normalized UTF-8, not the original file bytes.
        verified = replace(entry, byte_len=len(text.encode("utf-8")))
        permitted_all[entry.sha256] = verified
        if entry.is_active:
            permitted_active[entry.sha256] = verified
    return permitted_active, permitted_all, excluded


def _safe_position_shas(
    position: Position,
    findings_by_id: Mapping[str, StudyFinding],
    permitted: Mapping[str, CorpusEntry],
    markers: Sequence[str],
) -> list[str] | None:
    fields = (
        position.question,
        position.stance,
        position.reasoning,
        position.would_change_my_mind,
        position.unresolved_dissent,
        position.likelihood,
        position.confidence,
    )
    if any(not isinstance(value, str) or _contains_marker(value, markers) for value in fields):
        return None
    shas = position_sources(position.supported_by, findings_by_id)
    if not shas or any(sha not in permitted for sha in shas):
        return None
    for fid in position.supported_by:
        finding = findings_by_id[fid]
        if _contains_marker(f"{finding.title} {' '.join(finding.anchors)}", markers):
            return None
    return shas


def _build_claim_record(
    position: Position,
    shas: Sequence[str],
    permitted: Mapping[str, CorpusEntry],
    review_state: str,
    *,
    restricted: bool,
) -> dict[str, Any]:
    primary = permitted[shas[0]]
    return {
        "question": position.question,
        "claim": position.stance,
        "reasoning": "" if restricted else position.reasoning,
        "source_work": primary.title or _safe_locator(primary),
        "source_version": f"sha256:{primary.sha256}",
        "source_shas": list(shas),
        "locator": _safe_locator(primary),
        "observed_at": primary.fetched_at,
        "validity_scope": "current",
        "current_vs_historical": "current_within_scope",
        "strongest_disagreement": "" if restricted else position.unresolved_dissent,
        "would_change_my_mind": "" if restricted else position.would_change_my_mind,
        "confidence": position.confidence or "unspecified",
        "likelihood": position.likelihood or "unspecified",
        "review_state": review_state,
    }


def _collect_revisions(
    directory: Path,
    expert_name: str,
    markers: Sequence[str],
    permitted: Mapping[str, CorpusEntry],
    *,
    restricted: bool,
) -> list[dict[str, Any]]:
    ledger_path = part_in(directory, "hold_history")
    if not _ordinary_file(ledger_path, directory):
        return []
    try:
        ledger = load_ledger(ledger_path)
    except LedgerUnreadableError:
        return []
    if ledger.expert_name != expert_name:
        return []
    revisions: list[dict[str, Any]] = []
    for ver in ledger.versions:
        # A finding ID can mean something else in today's study. Never rebind history.
        shas = ver.source_shas
        if (
            ver.is_live
            or not ver.supported_by
            or not shas
            or any(not isinstance(sha, str) or sha not in permitted for sha in shas)
        ):
            continue
        if any(_contains_marker(v, markers) for v in asdict(ver).values() if isinstance(v, str)):
            continue
        revisions.append(
            {
                "source_shas": shas,
                "thread_id": ver.thread_id,
                "version_id": ver.version_id,
                "question": ver.question,
                "stance": ver.stance,
                "recorded_at": ver.recorded_at,
                "superseded_at": ver.superseded_at,
                "supersession_reason": "" if restricted else ver.supersession_reason,
                "change_reason": "" if restricted else ver.change_reason,
            }
        )
    return revisions


def _detect_inapplicable_rules(
    claims: Sequence[Mapping[str, Any]],
    inapplicable_contexts: Sequence[str],
) -> list[dict[str, str]]:
    needles = [item.strip() for item in inapplicable_contexts if item and item.strip()]
    if not needles:
        return []
    flagged: list[dict[str, str]] = []
    for row in claims:
        combined = f"{row.get('question', '')} {row.get('claim', '')} {row.get('reasoning', '')}".casefold()
        hits = [needle for needle in needles if needle.casefold() in combined]
        if hits:
            flagged.append(
                {
                    "question": str(row.get("question", "")),
                    "matched_inapplicable_marker": ", ".join(hits),
                    "applicability": "do_not_apply_without_reverification",
                }
            )
    return flagged


def _sanitize_episode_outcomes(outcomes: Sequence[Mapping[str, Any]], markers: Sequence[str]) -> list[dict[str, Any]]:
    cleaned: list[dict[str, Any]] = []
    for row in outcomes:
        summary = str(row.get("summary") or "")
        project_id = str(row.get("project_id") or "")
        if _contains_marker(f"{summary} {project_id} {row.get('outcome', '')}", markers):
            continue
        cleaned.append(
            {
                "project_id": project_id,
                "outcome": str(row.get("outcome") or "unknown"),
                "summary": summary,
                "promoted_to_base": False,
            }
        )
    return cleaned


def _abstained_brief(
    *,
    expert_name: str,
    stable_id: str,
    boundary: ProjectScopeBoundary,
    reason: str,
    request_digest: str,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "schema_version": CROSS_PROJECT_BRIEF_SCHEMA_VERSION,
        "read_only": True,
        "generation_executed": False,
        "writes_canonical_state": False,
        "host_project_id_grants_authority": False,
        "handoff_grants_external_write_authority": False,
        "handoff_grants_tool_execution": False,
        "handoff_grants_publish_authority": False,
        "replay_safe": True,
        "cost_usd": 0.0,
        "stable_expert_id": stable_id,
        "expert_name": expert_name,
        "chosen_name": "",
        "project_id": boundary.project_id,
        "host_id": boundary.host_id,
        "abstained": True,
        "abstention_reason": reason,
        "request_digest": request_digest,
        "durable_base_expertise": {"claims": [], "historical_revisions": []},
        "project_interpretations": {"inapplicable_rules": []},
        "temporary_episode_context": {
            "items": [],
            "persisted": False,
            "retained_in_corpus": False,
            "used_for_training": False,
        },
        "missing_evidence": [reason],
        "useful_next_step": "Supply explicit scope authorization, project_id, and bounded question before re-reading.",
        "episode_provenance": [],
    }
    return cast(dict[str, Any], sanitize_host_facing_payload(payload))


def _handoff_study(directory: Path, expert_name: str) -> tuple[ExpertBrief | None, str, dict[str, StudyFinding]]:
    """Read this expert's synthesis and resolve citations only against its exact study."""
    brief_path = part_in(directory, "hold_current")
    study_path = part_in(directory, "noticed")
    brief = load_brief(brief_path) if _ordinary_file(brief_path, directory) else None
    study = load_study(study_path) if _ordinary_file(study_path, directory) else None
    if brief and brief.expert_name != expert_name:
        brief = None
    if study and study.expert_name != expert_name:
        study = None
    try:
        return brief, bind_study(brief, study), bound_findings(brief, study, expert_name)
    except (TypeError, ValueError, AttributeError):
        return None, "mismatch", {}


def build_scoped_project_brief(
    expert_name: str,
    boundary: ProjectScopeBoundary,
    *,
    experts_root: Path | None = None,
    episode_outcomes: Sequence[Mapping[str, Any]] = (),
) -> dict[str, Any]:
    """Build a fail-closed, read-only portable brief scoped for one host project episode ($0)."""
    try:
        candidate_slug = expert_slug(expert_name)
    except InvalidInputError:
        candidate_slug = ""

    pins = boundary.allowed_source_shas
    if pins is not None and not all(isinstance(sha, str) and _SOURCE_SHA.fullmatch(sha) for sha in pins):
        raise ValueError("Each --source-sha256 must be a full lowercase SHA-256 digest")
    request_digest = hashlib.sha256(
        json.dumps(
            {
                "stable_expert_id": candidate_slug,
                "project_id": boundary.project_id,
                "question": boundary.question,
                "scope_authorized": boundary.scope_authorized is True,
                "source_shas": sorted(pins) if pins is not None else None,
                "origins": sorted(set(boundary.allowed_origins)),
                "as_of": boundary.as_of or "",
            },
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()[:16]

    if boundary.scope_authorized is not True or not boundary.project_id.strip() or not boundary.question.strip():
        return _abstained_brief(
            expert_name=expert_name,
            stable_id=candidate_slug,
            boundary=boundary,
            reason=(
                "Scope authorization, non-empty project_id, and question are required; host project_id alone "
                "does not grant record access."
            ),
            request_digest=request_digest,
        )

    store = _safe_store(experts_root)
    directory = store.base_path / candidate_slug
    profile = None
    if candidate_slug and _ordinary_file(directory / "profile.json", store.base_path):
        profile = store.load(expert_name, persist_migration=False)
    if profile is None:
        return _abstained_brief(
            expert_name=expert_name,
            stable_id=candidate_slug,
            boundary=boundary,
            reason=f"Expert '{expert_name}' not found; auto-creation on handoff is disabled.",
            request_digest=request_digest,
        )

    permitted, permitted_all, excluded_count = _index_permitted_corpus(directory, profile.name, boundary)
    if not permitted or (pins is not None and pins != permitted.keys()):
        return _abstained_brief(
            expert_name=profile.name,
            stable_id=candidate_slug,
            boundary=boundary,
            reason="Could not verify the requested active sources within the authorized project scope.",
            request_digest=request_digest,
        )

    brief, binding, findings_by_id = _handoff_study(directory, profile.name)
    card_path = part_in(directory, "self")
    self_card = _read_json_contained(card_path, directory) if _ordinary_file(card_path, directory) else None
    restricted = bool(pins or boundary.allowed_origins or boundary.as_of or excluded_count or binding == "mismatch")
    tkg_populated = not restricted and bool(inspect_canonical_tkg(directory).get("populated"))
    review_state = "advisory_and_recorded_brief" if tkg_populated else "advisory_unreviewed_base"

    claims: list[dict[str, Any]] = []
    if brief:
        for position in brief.positions:
            shas = _safe_position_shas(position, findings_by_id, permitted, boundary.private_markers)
            if shas is not None:
                claims.append(_build_claim_record(position, shas, permitted, review_state, restricted=restricted))

    revisions = _collect_revisions(
        directory, profile.name, boundary.private_markers, permitted_all, restricted=restricted
    )
    inapplicable_rules = _detect_inapplicable_rules(claims, boundary.inapplicable_contexts)
    missing_evidence = list(
        dict.fromkeys(
            [
                *[
                    u
                    for u in (brief.state.unknown if brief and not restricted else [])
                    if not _contains_marker(u, boundary.private_markers)
                ],
                *(["excluded_out_of_scope_sources"] if excluded_count else []),
            ]
        )
    )

    orientation_text = (
        str(brief.orientation or "")
        if brief and not restricted and not _contains_marker(brief.orientation, boundary.private_markers)
        else ""
    )
    chosen = (
        str(self_card.get("chosen_name") or "") if self_card and self_card.get("expert_name") == profile.name else ""
    )
    temp_items = [
        item.strip()
        for item in boundary.temporary_context
        if item.strip() and not _contains_marker(item, boundary.private_markers)
    ]
    digest_material = {
        "base_digest": request_digest,
        "permitted_shas": sorted(permitted.keys()),
        "claims": claims,
        "revisions": revisions,
    }
    full_digest = hashlib.sha256(json.dumps(digest_material, sort_keys=True).encode("utf-8")).hexdigest()[:16]

    payload: dict[str, Any] = {
        "schema_version": CROSS_PROJECT_BRIEF_SCHEMA_VERSION,
        "read_only": True,
        "generation_executed": False,
        "writes_canonical_state": False,
        "host_project_id_grants_authority": False,
        "handoff_grants_external_write_authority": False,
        "handoff_grants_tool_execution": False,
        "handoff_grants_publish_authority": False,
        "replay_safe": True,
        "cost_usd": 0.0,
        "stable_expert_id": candidate_slug,
        "expert_name": profile.name,
        "chosen_name": "" if _contains_marker(chosen, boundary.private_markers) else chosen,
        "project_id": boundary.project_id,
        "host_id": boundary.host_id,
        "question": boundary.question,
        "abstained": False,
        "abstention_reason": "",
        "request_digest": full_digest,
        "scope_audit": {
            "permitted_source_count": len(permitted),
            "excluded_out_of_scope_or_private": excluded_count,
            "study_binding": binding,
            "unattributed_context_withheld": restricted,
            "advisory_only_recall": not tkg_populated,
        },
        "durable_base_expertise": {
            "orientation": orientation_text,
            "settled": [
                s
                for s in (brief.state.settled if brief and not restricted else [])
                if not _contains_marker(s, boundary.private_markers)
            ],
            "claims": claims,
            "historical_revisions": revisions,
            "permitted_sources": [
                {
                    "sha256": entry.sha256,
                    "utf8_bytes": entry.byte_len,
                    "title": entry.title,
                    "locator": _safe_locator(entry),
                    "observed_at": entry.fetched_at,
                    "superseded_by": entry.superseded_by,
                }
                for entry in permitted.values()
            ],
        },
        "project_interpretations": {
            "project_id": boundary.project_id,
            "inapplicable_rules": inapplicable_rules,
        },
        "temporary_episode_context": {
            "items": temp_items,
            "persisted": False,
            "retained_in_corpus": False,
            "used_for_training": False,
        },
        "missing_evidence": missing_evidence,
        "useful_next_step": (
            "Independently verify permitted primary sources before acting in the target repository."
            if claims
            else "No in-scope claims bound to permitted sources; supply or authorize additional sources."
        ),
        "episode_provenance": _sanitize_episode_outcomes(episode_outcomes, boundary.private_markers),
    }
    return cast(dict[str, Any], sanitize_host_facing_payload(payload))


def evaluate_returning_vs_fresh_study(
    *,
    scenario: str,
    returning: SpecialistComparisonSide,
    fresh: SpecialistComparisonSide,
    same_allowed_sources: bool = True,
    same_model_budget: bool = True,
) -> dict[str, Any]:
    """Compare returning specialist vs fresh investigator fairly without inflating recall ($0)."""
    duplication_saved = max(0, fresh.duplicate_retrievals - returning.duplicate_retrievals)
    ret_net = (
        returning.valid_claims
        + returning.useful_transferable_insights
        - returning.invalid_or_stale_claims
        - returning.decision_changing_misses
    )
    fresh_net = (
        fresh.valid_claims
        + fresh.useful_transferable_insights
        - fresh.invalid_or_stale_claims
        - fresh.decision_changing_misses
    )
    if returning.valid_claims == 0 and returning.useful_transferable_insights == 0:
        verdict = "underperforming_or_irrelevant"
    elif ret_net < fresh_net or returning.decision_changing_misses > fresh.decision_changing_misses:
        verdict = "underperforming_or_irrelevant"
    elif ret_net > fresh_net or (
        ret_net == fresh_net and duplication_saved > 0 and returning.cost_usd <= fresh.cost_usd
    ):
        verdict = "returning_advantage"
    else:
        verdict = "parity"

    return {
        "schema_version": CROSS_PROJECT_COMPARISON_SCHEMA_VERSION,
        "cost_usd": 0.0,
        "scenario": scenario,
        "same_allowed_sources": same_allowed_sources,
        "same_model_budget": same_model_budget,
        "confounded": not (same_allowed_sources and same_model_budget),
        "verdict": verdict,
        "returning": returning.to_dict(),
        "fresh": fresh.to_dict(),
        "deltas": {
            "source_retrieval_duplication_delta": fresh.duplicate_retrievals - returning.duplicate_retrievals,
            "decision_changing_misses_delta": fresh.decision_changing_misses - returning.decision_changing_misses,
            "valid_claims_delta": returning.valid_claims - fresh.valid_claims,
            "invalid_or_stale_claims_delta": returning.invalid_or_stale_claims - fresh.invalid_or_stale_claims,
            "useful_transferable_insights_delta": (
                returning.useful_transferable_insights - fresh.useful_transferable_insights
            ),
            "latency_seconds_delta": round(returning.latency_seconds - fresh.latency_seconds, 3),
            "cost_usd_delta": round(returning.cost_usd - fresh.cost_usd, 6),
        },
    }
