"""Derived capped current-positions export for host session start ($0).

Exports a bounded, deterministic Markdown summary of an expert's current
positions with retained source hashes and replacement flags so an external host
can orient at session start without loading full transcripts or treating a
derived view as canonical truth.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from deepr.experts.brief_contracts import ExpertBrief, Position
from deepr.experts.brief_freshness import evaluate_brief_freshness
from deepr.experts.consult_support import bind_study, recorded_statement
from deepr.experts.corpus_store import CorpusEntry, CorpusStore
from deepr.experts.record_identity import position_thread_id
from deepr.experts.study_contracts import StudyFinding, StudyResult
from deepr.utils.atomic_io import atomic_write_text

CURRENT_POSITIONS_SCHEMA_VERSION = "deepr-current-positions-v1"
CURRENT_POSITIONS_KIND = "deepr.expert.current_positions"
CURRENT_POSITIONS_MARKER = "<!-- deepr:current-positions-v1 -->"

DEFAULT_MAX_CHARS = 4000
MIN_MAX_CHARS = 500
MAX_MAX_CHARS = 32000
DEFAULT_MAX_POSITIONS = 10
MAX_POSITIONS = 50

_LOCAL_PATH_RE = re.compile(r"(?:^[A-Za-z]:[\\/]|^/(?:Users|home|var|tmp|etc|opt|mnt)/|^file://)", re.IGNORECASE)


@dataclass(frozen=True)
class ExportedPosition:
    """One position included in a current-positions export."""

    thread_id: str
    question: str
    stance: str
    falsifier: str
    unresolved_dissent: str
    resolution: str
    confidence: str
    likelihood: str
    source_shas: tuple[str, ...]
    replaced_sources: dict[str, str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "thread_id": self.thread_id,
            "question": self.question,
            "stance": self.stance,
            "falsifier": self.falsifier,
            "unresolved_dissent": self.unresolved_dissent,
            "resolution": self.resolution,
            "confidence": self.confidence,
            "likelihood": self.likelihood,
            "source_shas": list(self.source_shas),
            "replaced_sources": dict(self.replaced_sources),
        }


@dataclass(frozen=True)
class CurrentPositionsView:
    """Complete capped current-positions derived view for one expert."""

    schema_version: str
    kind: str
    expert_name: str
    study_fingerprint: str
    study_binding: str
    freshness_status: str
    usable_for_current: bool
    max_chars: int
    max_positions: int
    char_count: int
    included_positions: int
    total_positions: int
    truncated: bool
    omitted_positions: int
    positions: tuple[ExportedPosition, ...]
    sources: tuple[dict[str, str], ...]
    markdown: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "kind": self.kind,
            "expert_name": self.expert_name,
            "derived_view": True,
            "authoritative": False,
            "cost_usd": 0.0,
            "writes_canonical_state": False,
            "study_fingerprint": self.study_fingerprint,
            "study_binding": self.study_binding,
            "freshness_status": self.freshness_status,
            "usable_for_current": self.usable_for_current,
            "max_chars": self.max_chars,
            "max_positions": self.max_positions,
            "char_count": self.char_count,
            "included_positions": self.included_positions,
            "total_positions": self.total_positions,
            "truncated": self.truncated,
            "omitted_positions": self.omitted_positions,
            "positions": [item.to_dict() for item in self.positions],
            "sources": [dict(item) for item in self.sources],
            "markdown": self.markdown,
        }


def _compact(value: str, *, limit: int = 0) -> str:
    text = " ".join(str(value or "").split())
    if limit > 3 and len(text) > limit:
        return text[: limit - 3].rstrip() + "..."
    return text


def _safe_origin_label(entry: CorpusEntry) -> str:
    raw = (entry.origin_key or "").strip()
    if not raw or raw.lower().startswith("file:") or _LOCAL_PATH_RE.search(raw):
        return f"retained:{entry.sha256[:12]}"
    return _compact(raw, limit=120)


def _validate_bounds(max_chars: int, max_positions: int) -> tuple[int, int]:
    if isinstance(max_chars, bool) or not isinstance(max_chars, int):
        raise ValueError("max_chars must be an integer")
    if not MIN_MAX_CHARS <= max_chars <= MAX_MAX_CHARS:
        raise ValueError(f"max_chars must be between {MIN_MAX_CHARS} and {MAX_MAX_CHARS}")
    if isinstance(max_positions, bool) or not isinstance(max_positions, int):
        raise ValueError("max_positions must be an integer")
    if not 1 <= max_positions <= MAX_POSITIONS:
        raise ValueError(f"max_positions must be between 1 and {MAX_POSITIONS}")
    return max_chars, max_positions


def _collect_position(
    position: Position,
    findings_by_id: dict[str, StudyFinding],
    corpus: CorpusStore | None,
    study_binding: str,
) -> ExportedPosition:
    shas: list[str] = []
    replaced: dict[str, str] = {}
    if study_binding == "matched":
        for fid in position.supported_by:
            finding = findings_by_id.get(fid)
            if finding is None:
                continue
            for sha in finding.corpus_shas:
                if sha and sha not in shas:
                    shas.append(sha)
                    if corpus is not None:
                        entry = corpus.entries.get(sha)
                        if entry is not None and not entry.is_active:
                            replaced[sha] = corpus.current_successor(sha)
    return ExportedPosition(
        thread_id=position_thread_id(position.question),
        question=_compact(position.question),
        stance=_compact(position.stance),
        falsifier=_compact(recorded_statement(position.would_change_my_mind)),
        unresolved_dissent=_compact(recorded_statement(position.unresolved_dissent)),
        resolution=str(position.resolution or "single"),
        confidence=str(position.confidence or ""),
        likelihood=str(position.likelihood or ""),
        source_shas=tuple(shas),
        replaced_sources=replaced,
    )


def _source_rows_for_positions(
    positions: Sequence[ExportedPosition],
    corpus: CorpusStore | None,
) -> tuple[dict[str, str], ...]:
    ordered_shas: list[str] = []
    for pos in positions:
        for sha in pos.source_shas:
            if sha not in ordered_shas:
                ordered_shas.append(sha)
            successor = pos.replaced_sources.get(sha, "")
            if successor and successor not in ordered_shas:
                ordered_shas.append(successor)
    rows: list[dict[str, str]] = []
    entries = corpus.entries if corpus is not None else {}
    for sha in ordered_shas:
        entry = entries.get(sha)
        if entry is None:
            rows.append(
                {
                    "sha256": sha,
                    "status": "missing",
                    "origin": f"unindexed:{sha[:12]}",
                    "fetched_at": "unrecorded",
                    "superseded_by": "",
                }
            )
            continue
        successor = corpus.current_successor(sha) if (corpus is not None and not entry.is_active) else ""
        rows.append(
            {
                "sha256": sha,
                "status": "active" if entry.is_active else "replaced",
                "origin": _safe_origin_label(entry),
                "fetched_at": str(entry.fetched_at or "unrecorded"),
                "superseded_by": successor,
            }
        )
    return tuple(rows)


def _render_source_ref(sha: str, replaced_sources: dict[str, str]) -> str:
    if sha not in replaced_sources:
        return f"`{sha[:12]}`"
    successor = replaced_sources[sha]
    if successor:
        return f"`{sha[:12]}` [replaced -> `{successor[:12]}`]"
    return f"`{sha[:12]}` [replaced, no current successor]"


def _render_position_lines(index: int, pos: ExportedPosition) -> list[str]:
    lines = [
        f"### {index}. {pos.question} (`{pos.thread_id}`)",
        f"- **Stance:** {pos.stance}",
        f"- **Falsifier:** {pos.falsifier or 'none recorded'}",
    ]
    if pos.unresolved_dissent:
        lines.append(f"- **Dissent:** {pos.unresolved_dissent}")
    if pos.source_shas:
        refs = ", ".join(_render_source_ref(sha, pos.replaced_sources) for sha in pos.source_shas)
        lines.append(f"- **Sources:** {refs}")
    else:
        lines.append("- **Sources:** none matched in active study")
    lines.append("")
    return lines


def _render_header_lines(
    *,
    expert_name: str,
    study_fingerprint: str,
    study_binding: str,
    freshness: dict[str, Any],
    orientation: str,
    include_orientation: bool,
) -> list[str]:
    lines = [
        CURRENT_POSITIONS_MARKER,
        "---",
        f"schema_version: {json.dumps(CURRENT_POSITIONS_SCHEMA_VERSION, ensure_ascii=True)}",
        f"kind: {json.dumps(CURRENT_POSITIONS_KIND, ensure_ascii=True)}",
        f"expert: {json.dumps(expert_name, ensure_ascii=True)}",
        "derived_view: true",
        "authoritative: false",
        f"study_fingerprint: {json.dumps(study_fingerprint or 'unrecorded', ensure_ascii=True)}",
        f"study_binding: {json.dumps(study_binding, ensure_ascii=True)}",
        f"freshness_status: {json.dumps(str(freshness.get('status') or 'unknown'), ensure_ascii=True)}",
        f"regenerate: {json.dumps(f'deepr expert export-positions {json.dumps(expert_name)}', ensure_ascii=True)}",
        "---",
        "",
        f"# Current Positions: {_compact(expert_name, limit=120)}",
        "",
        "Derived view regenerated from the brief. Canonical state lives in Deepr expert stores.",
        "",
    ]
    if not freshness.get("usable_for_current", False):
        reasons = "; ".join(str(r) for r in (freshness.get("reasons") or ()))
        lines.append(
            f"> **Freshness notice ({freshness.get('status', 'unknown')}):** "
            f"{reasons or 'Brief evidence may be stale; re-check retained sources.'}"
        )
        lines.append("")
    if include_orientation and orientation:
        lines.append(f"**Orientation:** {orientation}")
        lines.append("")
    return lines


def _render_sources_lines(source_rows: Sequence[dict[str, str]]) -> list[str]:
    if not source_rows:
        return []
    lines = [
        "## Sources",
        "",
        "| Hash | Status | Origin | Fetched |",
        "| --- | --- | --- | --- |",
    ]
    for row in source_rows:
        status = row["status"]
        if row["superseded_by"]:
            status = f"replaced -> `{row['superseded_by'][:12]}`"
        origin = row["origin"].replace("|", "/")
        lines.append(f"| `{row['sha256'][:12]}` | {status} | {origin} | `{row['fetched_at']}` |")
    lines.append("")
    return lines


def _render_document(
    *,
    expert_name: str,
    study_fingerprint: str,
    study_binding: str,
    freshness: dict[str, Any],
    orientation: str,
    include_orientation: bool,
    included: Sequence[ExportedPosition],
    total_positions: int,
    max_chars: int,
    max_positions: int,
    corpus: CorpusStore | None,
) -> tuple[str, tuple[dict[str, str], ...]]:
    lines = _render_header_lines(
        expert_name=expert_name,
        study_fingerprint=study_fingerprint,
        study_binding=study_binding,
        freshness=freshness,
        orientation=orientation,
        include_orientation=include_orientation,
    )
    lines.extend(["## Positions", ""])
    if not included:
        msg = "No positions fit within max_chars." if total_positions else "No positions recorded in brief."
        lines.extend([f"- {msg}", ""])
    else:
        for index, pos in enumerate(included, 1):
            lines.extend(_render_position_lines(index, pos))
    omitted = max(0, total_positions - len(included))
    if omitted:
        lines.extend(
            [
                f"_Omitted {omitted} of {total_positions} position(s) (cap: {max_chars} chars, {max_positions} positions)._",
                "",
            ]
        )
    source_rows = _source_rows_for_positions(included, corpus)
    lines.extend(_render_sources_lines(source_rows))
    return "\n".join(lines).rstrip() + "\n", source_rows


def _trim_to_cap(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    suffix = "\n...[truncated to max_chars]\n"
    keep = max(0, max_chars - len(suffix))
    return text[:keep].rstrip() + suffix[: max(0, max_chars - min(keep, max_chars))]


def build_current_positions_view(
    *,
    expert_name: str,
    brief: ExpertBrief,
    study: StudyResult | None = None,
    corpus: CorpusStore | None = None,
    max_chars: int = DEFAULT_MAX_CHARS,
    max_positions: int = DEFAULT_MAX_POSITIONS,
) -> CurrentPositionsView:
    """Build a bounded, deterministic current-positions view from one frozen brief."""
    resolved_chars, resolved_positions = _validate_bounds(max_chars, max_positions)
    study_binding = bind_study(brief, study)
    entries = list(corpus.entries.values()) if corpus is not None else []
    freshness = evaluate_brief_freshness(brief, study=study, entries=entries).to_dict()
    findings_by_id = {f.finding_id: f for f in study.findings if f.finding_id} if study is not None else {}

    all_positions = tuple(_collect_position(pos, findings_by_id, corpus, study_binding) for pos in brief.positions)
    candidates = all_positions[:resolved_positions]
    orientation_snippet = _compact(brief.orientation, limit=min(400, resolved_chars // 4))

    chosen: list[ExportedPosition] = []
    for candidate in candidates:
        trial = [*chosen, candidate]
        rendered, _ = _render_document(
            expert_name=expert_name,
            study_fingerprint=brief.study_fingerprint,
            study_binding=study_binding,
            freshness=freshness,
            orientation=orientation_snippet,
            include_orientation=True,
            included=trial,
            total_positions=len(all_positions),
            max_chars=resolved_chars,
            max_positions=resolved_positions,
            corpus=corpus,
        )
        if len(rendered) <= resolved_chars:
            chosen = trial
        else:
            break

    include_orientation = True
    markdown, source_rows = _render_document(
        expert_name=expert_name,
        study_fingerprint=brief.study_fingerprint,
        study_binding=study_binding,
        freshness=freshness,
        orientation=orientation_snippet,
        include_orientation=include_orientation,
        included=chosen,
        total_positions=len(all_positions),
        max_chars=resolved_chars,
        max_positions=resolved_positions,
        corpus=corpus,
    )
    if len(markdown) > resolved_chars:
        include_orientation = False
        markdown, source_rows = _render_document(
            expert_name=expert_name,
            study_fingerprint=brief.study_fingerprint,
            study_binding=study_binding,
            freshness=freshness,
            orientation=orientation_snippet,
            include_orientation=include_orientation,
            included=chosen,
            total_positions=len(all_positions),
            max_chars=resolved_chars,
            max_positions=resolved_positions,
            corpus=corpus,
        )
    if len(markdown) > resolved_chars:
        markdown = _trim_to_cap(markdown, resolved_chars)

    omitted = max(0, len(all_positions) - len(chosen))
    return CurrentPositionsView(
        schema_version=CURRENT_POSITIONS_SCHEMA_VERSION,
        kind=CURRENT_POSITIONS_KIND,
        expert_name=expert_name,
        study_fingerprint=brief.study_fingerprint,
        study_binding=study_binding,
        freshness_status=str(freshness.get("status") or "unknown"),
        usable_for_current=bool(freshness.get("usable_for_current", False)),
        max_chars=resolved_chars,
        max_positions=resolved_positions,
        char_count=len(markdown),
        included_positions=len(chosen),
        total_positions=len(all_positions),
        truncated=omitted > 0 or (len(markdown) >= resolved_chars and markdown.endswith("[truncated to max_chars]\n")),
        omitted_positions=omitted,
        positions=tuple(chosen),
        sources=source_rows,
        markdown=markdown,
    )


def write_current_positions_view(
    view: CurrentPositionsView,
    out_path: Path,
    *,
    dry_run: bool = False,
    force: bool = False,
) -> dict[str, Any]:
    """Write a planned current-positions file atomically, refusing overwrite unless force=True."""
    target = Path(out_path)
    exists = target.exists()
    payload = {
        **view.to_dict(),
        "out_path": str(target),
        "would_overwrite": exists,
    }
    if dry_run:
        return {**payload, "written": False, "dry_run": True}
    if exists and not force:
        raise FileExistsError(f"Refusing to overwrite existing file: {target}. Pass --force to overwrite.")
    target.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(target, view.markdown, encoding="utf-8")
    return {**payload, "written": True, "dry_run": False}


__all__ = [
    "CURRENT_POSITIONS_KIND",
    "CURRENT_POSITIONS_MARKER",
    "CURRENT_POSITIONS_SCHEMA_VERSION",
    "DEFAULT_MAX_CHARS",
    "DEFAULT_MAX_POSITIONS",
    "MAX_MAX_CHARS",
    "MAX_POSITIONS",
    "MIN_MAX_CHARS",
    "CurrentPositionsView",
    "ExportedPosition",
    "build_current_positions_view",
    "write_current_positions_view",
]
