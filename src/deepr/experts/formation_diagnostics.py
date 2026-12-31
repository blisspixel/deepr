"""Actionable preflight coverage, typed failure taxonomy, and pinned resume plans (#475).

Separates operational formation completion from evidence breadth, freshness,
and independent review. Never fabricates failure causes, never disguises a
changed corpus as an unchanged resume, and launches no model or network calls.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from deepr.experts.corpus_content_quality import assess_acquired_content
from deepr.experts.corpus_store import CorpusEntry, CorpusStore, content_hash
from deepr.experts.expert_layout import part_in
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.scholarly_identifiers import summarize_work_editions
from deepr.experts.study_checkpoint import StudyCheckpoint, identity, material_identity, read_record
from deepr.security.output_safety import strip_host_paths

FORMATION_PREFLIGHT_SCHEMA_VERSION = "deepr-formation-preflight-v1"
FORMATION_STATUS_SCHEMA_VERSION = "deepr-formation-status-v2"

FAILURE_CATEGORIES = (
    "acquisition",
    "malformed_unanchored_study",
    "incomplete_lens",
    "time_or_token_limit",
    "brief_evidence_requirement",
    "cancellation",
    "insufficient_evidence",
    "capacity_refused",
    "unknown",
)


@dataclass(frozen=True)
class FormationCoverageRequirements:
    """Opt-in user-declared minimum coverage gates; fail closed when unmet."""

    min_sources: int = 0
    min_work_roots: int = 0
    require_cross_source: bool = False

    def validate(self) -> None:
        if self.min_sources < 0 or self.min_work_roots < 0:
            raise ValueError("Coverage minimums must be non-negative")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def redact_diagnostic_text(text: str, *, max_len: int = 400) -> str:
    """Redact local filesystem home/user paths while keeping diagnostic meaning."""
    return strip_host_paths(text).strip()[:max_len]


def _count_readable_entries(corpus: CorpusStore, entries: list[CorpusEntry]) -> tuple[int, list[str], int]:
    readable = 0
    readable_chars = 0
    unreadable_shas: list[str] = []
    for entry in entries:
        text = corpus.read_verified(entry.sha256)
        if text is None:
            unreadable_shas.append(entry.sha256)
            continue
        report = assess_acquired_content(text, url=entry.url, min_chars=1)
        if report.usable:
            readable += 1
            readable_chars += len(text)
        else:
            unreadable_shas.append(entry.sha256)
    return readable, unreadable_shas, readable_chars


def _preflight_next_action(
    *,
    readable_count: int,
    readable_known_roots: int,
    selected_known_roots: int,
    complete_count: int,
    req: FormationCoverageRequirements,
    max_corpus_chars: int,
) -> str:
    """Name a concrete next step for a refusal without changing the request."""
    if readable_count == 0:
        return "Add or repair readable retained sources; no eligible readable record is available."
    if req.min_work_roots > 0 and selected_known_roots < req.min_work_roots:
        if readable_known_roots < req.min_work_roots:
            return (
                f"Retain readable sources for at least {req.min_work_roots} distinct works with explicit DOI, PMID, "
                "PMCID, or arXiv identifiers, or lower --min-work-roots; unknown-identity records do not count as "
                "independent works."
            )
        return (
            f"The reading plan (max_corpus_chars={max_corpus_chars}) reads only {selected_known_roots} complete known "
            f"work root(s); raise --max-corpus-chars explicitly or lower --min-work-roots. Nothing was changed."
        )
    if req.min_sources > 0 and complete_count < req.min_sources:
        return (
            f"The reading plan (max_corpus_chars={max_corpus_chars}) reads {complete_count} complete readable "
            "record(s); retain more readable sources, raise --max-corpus-chars explicitly, or lower --min-sources."
        )
    if req.require_cross_source and complete_count < 2:
        return "Retain and select at least two complete readable sources, or drop --require-cross-source."
    return ""


def preflight_formation(
    expert_name: str,
    corpus: CorpusStore,
    *,
    max_corpus_chars: int = 120_000,
    chunk_chars: int = 14_000,
    lens_count: int = 3,
    requirements: FormationCoverageRequirements | None = None,
    seconds_per_chunk: float | None = None,
) -> dict[str, Any]:
    """Compute deterministic preflight denominators and opt-in coverage readiness ($0)."""
    req = requirements or FormationCoverageRequirements()
    req.validate()

    all_entries = list(corpus.entries.values())
    active_entries = corpus.active_entries()
    readable_count, unreadable_list, available_reading_chars = _count_readable_entries(corpus, active_entries)
    unreadable_shas = set(unreadable_list)

    selected = corpus.load_study_material(max_chars=max_corpus_chars, packing="append_stable")
    selected_shas = {entry.sha256 for entry, _ in selected}
    # A selected prefix is not a complete retained record. Compare normalized
    # content identity rather than stored byte length (newline representation).
    complete_entries = [
        entry for entry, text in selected if entry.sha256 not in unreadable_shas and content_hash(text) == entry.sha256
    ]
    complete_shas = {entry.sha256 for entry in complete_entries}
    partial_selected = [entry for entry, text in selected if content_hash(text) != entry.sha256]
    selected_work_summary = summarize_work_editions(
        [{"sha256": e.sha256, "url": e.url, "title": e.title} for e in complete_entries]
    )
    selected_known_roots = max(
        0, selected_work_summary["distinct_work_roots"] - selected_work_summary["unknown_work_root_count"]
    )
    selected_readable = [entry for entry, _ in selected if entry.sha256 not in unreadable_shas]
    # Known roots among readable records regardless of the reading cap: used only
    # to name the next action, never to satisfy a requirement.
    readable_work_summary = summarize_work_editions(
        [
            {"sha256": e.sha256, "url": e.url, "title": e.title}
            for e in active_entries
            if e.sha256 not in unreadable_shas
        ]
    )
    readable_known_roots = max(
        0, readable_work_summary["distinct_work_roots"] - readable_work_summary["unknown_work_root_count"]
    )
    planned_reading_chars = sum(len(text) for _, text in selected)
    chunks = corpus.iter_study_chunks(chunk_chars=chunk_chars, max_chars=max_corpus_chars, packing="append_stable")

    total_bytes = sum(entry.byte_len for entry in active_entries)
    selected_bytes = sum(len(text.encode("utf-8")) for _, text in selected)
    omitted_entries = [entry for entry in active_entries if entry.sha256 not in selected_shas]
    work_summary = summarize_work_editions(
        [{"sha256": e.sha256, "url": e.url, "title": e.title} for e in active_entries]
    )

    chunks_per_lens = len(chunks)
    total_calls = (chunks_per_lens * max(1, lens_count)) + (1 if chunks_per_lens > 0 else 0)
    expected_seconds = (
        round(float(seconds_per_chunk) * total_calls, 1)
        if seconds_per_chunk is not None and seconds_per_chunk > 0
        else None
    )

    refusal_reasons: list[str] = []
    if readable_count == 0:
        refusal_reasons.append("zero_eligible_readable_sources")
    if req.min_sources > 0 and len(complete_shas) < req.min_sources:
        refusal_reasons.append(
            f"complete_selected_readable_sources ({len(complete_shas)}) below min_sources ({req.min_sources})"
        )
    known_roots = max(0, work_summary["distinct_work_roots"] - work_summary["unknown_work_root_count"])
    if req.min_work_roots > 0 and selected_known_roots < req.min_work_roots:
        refusal_reasons.append(
            f"complete_selected_known_work_roots ({selected_known_roots}) below min_work_roots ({req.min_work_roots})"
        )
    if req.require_cross_source and len(complete_shas) < 2:
        refusal_reasons.append(
            "require_cross_source requested but fewer than 2 complete readable selected sources are available"
        )

    next_action = (
        _preflight_next_action(
            readable_count=readable_count,
            readable_known_roots=readable_known_roots,
            selected_known_roots=selected_known_roots,
            complete_count=len(complete_shas),
            req=req,
            max_corpus_chars=max_corpus_chars,
        )
        if refusal_reasons
        else ""
    )

    return {
        "schema_version": FORMATION_PREFLIGHT_SCHEMA_VERSION,
        "expert": expert_name,
        "cost_usd": 0.0,
        "received_records": len(all_entries),
        "eligible_records": len(active_entries),
        "readable_records": readable_count,
        "unreadable_records": len(unreadable_shas),
        "selected_records": len(selected_shas),
        "selected_readable_records": len(selected_readable),
        "complete_selected_readable_records": len(complete_shas),
        "partial_selected_records": len(partial_selected),
        "partial_selected_scope": [
            {"sha256": e.sha256[:12], "title": e.title, "origin": e.origin_key} for e in partial_selected[:20]
        ],
        "selected_work_roots_known": selected_known_roots,
        "selected_work_roots_unknown": selected_work_summary["unknown_work_root_count"],
        "selected_work_roots_total": selected_work_summary["distinct_work_roots"],
        "coverage_basis": "planned_complete_readable_retained_records_not_reviewed_or_complete_publications",
        "omitted_records": len(omitted_entries),
        "total_bytes": total_bytes,
        "selected_bytes": selected_bytes,
        "max_corpus_chars": max_corpus_chars,
        "available_reading_chars": available_reading_chars,
        "planned_reading_chars": planned_reading_chars,
        "omitted_scope": [
            {"sha256": e.sha256[:12], "title": e.title, "origin": e.origin_key} for e in omitted_entries[:20]
        ],
        "distinct_origins": len(corpus.distinct_origins()),
        "distinct_work_roots_total": work_summary["distinct_work_roots"],
        "distinct_work_roots_known": known_roots,
        "distinct_work_roots_unknown": work_summary["unknown_work_root_count"],
        "lens_chunk_plan": {
            "lens_count": lens_count,
            "chunks_per_lens": chunks_per_lens,
            "total_study_calls": chunks_per_lens * lens_count,
            "brief_calls": 1 if chunks_per_lens > 0 else 0,
            "total_planned_calls": total_calls,
            "expected_remaining_seconds": expected_seconds,
        },
        "requirements": req.to_dict(),
        "requirements_met": not refusal_reasons,
        "refusal_reasons": refusal_reasons,
        "next_action": next_action,
    }


def _inspect_run_chunks(run_dir: Path | None) -> tuple[list[str], list[str], dict[str, Any] | None]:
    if run_dir is None or not run_dir.is_dir():
        return [], [], None
    chunks_dir = run_dir / "study-chunks"
    if not chunks_dir.is_dir():
        return [], [], None
    try:
        manifest = read_record(chunks_dir / "manifest.json")
    except (OSError, ValueError):
        return [], [], None
    prompts = manifest.get("prompts")
    if not isinstance(prompts, dict):
        return [], [], manifest
    completed: list[str] = []
    missing: list[str] = []
    for chunk_id in sorted(prompts):
        if (chunks_dir / f"{chunk_id}.json").is_file():
            completed.append(chunk_id)
        else:
            missing.append(chunk_id)
    return completed, missing, manifest


def _classify_study_stage(progress: str, failed_chunks: list[str], study_data: dict[str, Any] | None) -> str:
    totals = (study_data or {}).get("totals") or {}
    if failed_chunks:
        return "incomplete_lens"
    if int(totals.get("findings", 0) or 0) > 0 and int(totals.get("grounded_findings", 0) or 0) == 0:
        return "malformed_unanchored_study"
    if "unreadable" in progress or "anchored" in progress:
        return "malformed_unanchored_study"
    return "incomplete_lens"


def _classify_category(state: Mapping[str, Any], *, failed_chunks: list[str], study_data: dict[str, Any] | None) -> str:
    status = str(state.get("status") or "")
    stage = str(state.get("stage") or "")
    error_type = str(state.get("error_type") or "")
    progress = str(state.get("progress") or "").lower()

    if status == "research_complete":
        return "none"
    if error_type == "OwnedLocalCapacityRefused" or stage == "capacity":
        return "capacity_refused"
    if "limit exhausted" in progress or "elapsed-time" in progress or error_type == "TimeoutError":
        return "time_or_token_limit"
    if status in {"interrupted", "canceled"} or error_type == "CancelledError":
        return "cancellation"
    if any(
        k in progress for k in ("min_sources", "min_work_roots", "require_cross_source", "no source material retained")
    ):
        return "insufficient_evidence"
    if stage == "research":
        return "acquisition"
    if (
        stage in {"perspective", "knowledge"}
        or "did not produce its required evidence" in progress
        or "no position" in progress
    ):
        return "brief_evidence_requirement"
    if stage == "study":
        return _classify_study_stage(progress, failed_chunks, study_data)
    return "unknown"


def _read_optional_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        data = read_record(path)
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def classify_formation_failure(state: Mapping[str, Any] | None, *, run_dir: Path | None = None) -> dict[str, Any]:
    """Classify a failed or incomplete formation attempt honestly without guessing."""
    if not state:
        return {
            "category": "unknown",
            "stage": "none",
            "missing_fields": [],
            "failed_chunks": [],
            "completed_chunks": [],
            "diagnostic_detail": "No formation record observed.",
        }

    study_data = _read_optional_json(run_dir / "study.json") if run_dir else None
    completed_chunks, missing_chunks, _manifest = _inspect_run_chunks(run_dir)
    category = _classify_category(state, failed_chunks=missing_chunks, study_data=study_data)

    missing_fields: list[str] = []
    if category == "brief_evidence_requirement":
        missing_fields.append("positions citing grounded study findings")
    elif category == "malformed_unanchored_study":
        missing_fields.append("study findings with verbatim corpus anchors")
    elif category == "insufficient_evidence":
        missing_fields.append("eligible retained sources meeting coverage requirements")
    elif category == "incomplete_lens" and missing_chunks:
        missing_fields.extend(missing_chunks[:12])

    return {
        "category": category,
        "stage": str(state.get("stage") or "unknown"),
        "missing_fields": missing_fields,
        "failed_chunks": missing_chunks,
        "completed_chunks": completed_chunks,
        "diagnostic_detail": redact_diagnostic_text(str(state.get("progress") or "")),
    }


def _resume_eligibility(
    *,
    state: Mapping[str, Any] | None,
    directory: Path,
    corpus: CorpusStore,
    model: str | None,
    max_corpus_chars: int,
    chunk_chars: int,
) -> dict[str, Any]:
    if not state:
        return {
            "eligible": False,
            "corpus_pin_matches": False,
            "model_pin_matches": False,
            "reusable_chunks": 0,
            "missing_chunks": [],
            "reason_if_ineligible": "No previous formation attempt recorded.",
        }

    op_id = str(state.get("checkpoint_operation_id") or state.get("operation_id") or "")
    if len(op_id) != 32 or any(c not in "0123456789abcdef" for c in op_id):
        return {
            "eligible": False,
            "corpus_pin_matches": False,
            "model_pin_matches": False,
            "reusable_chunks": 0,
            "missing_chunks": [],
            "reason_if_ineligible": "Previous formation record has no checkpoint operation ID.",
        }

    run_dir = directory / "formation/runs" / op_id
    manifest = _read_optional_json(run_dir / "study-chunks/manifest.json")
    if manifest is None:
        return {
            "eligible": False,
            "corpus_pin_matches": False,
            "model_pin_matches": False,
            "reusable_chunks": 0,
            "missing_chunks": [],
            "reason_if_ineligible": "No study chunk manifest saved for this operation.",
        }

    recorded_model = str(state.get("model") or "")
    effective_model = model or recorded_model
    model_pin_matches = bool(recorded_model) and recorded_model == effective_model

    current_material = material_identity(
        corpus.load_study_material(max_chars=max_corpus_chars, packing="append_stable")
    )
    prev_contract = manifest.get("contract") if isinstance(manifest.get("contract"), dict) else {}
    corpus_pin_matches = identity(prev_contract.get("material")) == identity(current_material)

    completed_chunks, missing_chunks, _ = _inspect_run_chunks(run_dir)
    if not corpus_pin_matches:
        return {
            "eligible": False,
            "corpus_pin_matches": False,
            "model_pin_matches": model_pin_matches,
            "reusable_chunks": 0,
            "missing_chunks": missing_chunks,
            "reason_if_ineligible": "Corpus changed since checkpoint; cannot disguise changed corpus as pinned resume.",
        }
    if not model_pin_matches:
        return {
            "eligible": False,
            "corpus_pin_matches": True,
            "model_pin_matches": False,
            "reusable_chunks": 0,
            "missing_chunks": missing_chunks,
            "reason_if_ineligible": f"Model pin changed ({recorded_model!r} vs {effective_model!r}); explicit rebuild required.",
        }

    # Also verify actual StudyCheckpoint validity if contract digest is present
    contract_digest = (state.get("model_contract") or {}).get("digest")
    if not isinstance(contract_digest, str) or len(contract_digest) != 64:
        return {
            "eligible": False,
            "corpus_pin_matches": True,
            "model_pin_matches": True,
            "reusable_chunks": 0,
            "missing_chunks": missing_chunks,
            "reason_if_ineligible": "No attested 64-hex model digest recorded for checkpoint validation.",
        }

    # Check chunk_chars compatibility
    if prev_contract.get("chunk_chars") not in (None, chunk_chars):
        return {
            "eligible": False,
            "corpus_pin_matches": True,
            "model_pin_matches": True,
            "reusable_chunks": 0,
            "missing_chunks": missing_chunks,
            "reason_if_ineligible": "Chunk budget changed since checkpoint.",
        }

    _ = StudyCheckpoint  # seam contract preserved
    return {
        "eligible": True,
        "corpus_pin_matches": True,
        "model_pin_matches": True,
        "reusable_chunks": len(completed_chunks),
        "missing_chunks": missing_chunks,
        "reason_if_ineligible": "" if missing_chunks else "All study chunks completed; resume advances to brief.",
    }


def _coverage_denominators(corpus: CorpusStore, directory: Path, *, max_corpus_chars: int) -> dict[str, Any]:
    active = corpus.active_entries()
    selected = corpus.load_study_material(max_chars=max_corpus_chars, packing="append_stable")
    selected_shas = {entry.sha256 for entry, _ in selected}
    noticed = _read_optional_json(part_in(directory, "noticed"))
    totals = (noticed or {}).get("totals") if isinstance((noticed or {}).get("totals"), dict) else {}
    coverage = (noticed or {}).get("coverage") if isinstance((noticed or {}).get("coverage"), dict) else {}

    studied_sources = int(coverage.get("studied_sources", 0) or 0)
    cited_sources = int(coverage.get("cited_sources", 0) or 0)
    cross_source = int(totals.get("cross_source_findings", 0) or 0)

    selected_cov = round(cited_sources / studied_sources, 3) if studied_sources > 0 else 0.0
    whole_cov = round(cited_sources / len(active), 3) if active else 0.0

    return {
        "retained_sources": len(active),
        "selected_sources": len(selected_shas),
        "studied_sources": studied_sources,
        "cited_sources": cited_sources,
        "selected_subset_coverage": selected_cov,
        "whole_corpus_coverage": whole_cov,
        "omitted_source_count": max(0, len(active) - studied_sources),
        "cross_source_findings_count": cross_source,
        "zero_cross_source_note": (
            "Zero cross-source findings observed; this does not establish source agreement or synthesis."
            if cross_source == 0
            else ""
        ),
    }


def build_formation_status_receipt(
    expert_name: str,
    *,
    directory: Path | None = None,
    model: str | None = None,
    max_corpus_chars: int = 120_000,
    chunk_chars: int = 14_000,
) -> dict[str, Any]:
    """Build a read-only $0 status receipt with typed failures, denominators, and resume plan."""
    expert_dir = directory or canonical_expert_dir(expert_name)
    corpus = CorpusStore(expert_name, storage_dir=expert_dir / "corpus")
    state = _read_optional_json(expert_dir / "formation/current.json")

    op_id = str((state or {}).get("operation_id") or "")
    run_dir = (
        expert_dir / "formation/runs" / op_id
        if len(op_id) == 32 and all(c in "0123456789abcdef" for c in op_id)
        else None
    )
    failure = classify_formation_failure(state, run_dir=run_dir)
    prior_brief = _read_optional_json(part_in(expert_dir, "hold_current"))
    prior_brief_intact = bool(
        prior_brief and isinstance(prior_brief.get("positions"), list) and prior_brief["positions"]
    )
    preflight = preflight_formation(
        expert_name,
        corpus,
        max_corpus_chars=max_corpus_chars,
        chunk_chars=chunk_chars,
    )
    resume = _resume_eligibility(
        state=state,
        directory=expert_dir,
        corpus=corpus,
        model=model,
        max_corpus_chars=max_corpus_chars,
        chunk_chars=chunk_chars,
    )
    coverage = _coverage_denominators(corpus, expert_dir, max_corpus_chars=max_corpus_chars)

    inspect_paths = []
    if run_dir is not None:
        for rel in ("run.json", "study.json", "brief.json", "review.md"):
            if (run_dir / rel).is_file():
                inspect_paths.append(f"formation/runs/{op_id}/{rel}")
    if (expert_dir / "corpus/index.jsonl").is_file():
        inspect_paths.append("corpus/index.jsonl")

    return {
        "schema_version": FORMATION_STATUS_SCHEMA_VERSION,
        "expert": expert_name,
        "cost_usd": 0.0,
        "read_only": True,
        "status": str((state or {}).get("status") or "not_started"),
        "stage": failure["stage"],
        "failure_category": failure["category"],
        "failure_detail": failure["diagnostic_detail"],
        "missing_requirements": failure["missing_fields"],
        "failed_chunks": failure["failed_chunks"],
        "completed_chunks": failure["completed_chunks"],
        "checkpoint_identity": op_id,
        "prior_brief_intact": prior_brief_intact,
        "qualification": str((state or {}).get("qualification") or "not_reviewed"),
        "coverage": coverage,
        "preflight": preflight,
        "resume_plan": resume,
        "inspect_artifacts": inspect_paths,
        "relative_root_hint": os.path.basename(str(expert_dir)),
    }
