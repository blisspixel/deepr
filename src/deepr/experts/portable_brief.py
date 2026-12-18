"""Portable evidence brief export in Markdown and optional JSON Canvas 1.0 (#399).

Exports one existing frozen Deepr brief (plus its bound study findings, retained
corpus receipts, and optional PositionLedger revision history) as human-readable
Markdown and an optional JSON Canvas 1.0 graph view. Neither format becomes
Deepr's canonical graph or source of truth.
"""

from __future__ import annotations

import hashlib
import itertools
import json
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from deepr.experts.brief_attribution import ORIGIN_LABELS, orientation_statements
from deepr.experts.brief_contracts import ExpertBrief, Position
from deepr.experts.consult_support import bind_study, recorded_statement
from deepr.experts.corpus_store import CorpusEntry, CorpusStore
from deepr.experts.portable_brief_canvas import (
    JSON_CANVAS_SPEC_URL,
    JSON_CANVAS_SPEC_VERSION,
    build_canvas_v1,
    validate_json_canvas_v1,
)
from deepr.experts.position_ledger import PositionLedger, PositionVersion
from deepr.experts.record_identity import position_thread_id
from deepr.experts.record_time import parse_iso
from deepr.experts.study_contracts import StudyFinding, StudyResult
from deepr.utils.atomic_io import atomic_write_text

PORTABLE_BRIEF_SCHEMA_VERSION = "deepr-portable-brief-v1"
PORTABLE_BRIEF_KIND = "deepr.expert.portable_brief_export"
PORTABLE_BRIEF_MARKER = "<!-- deepr:portable-evidence-brief-v1 -->"

_LOCAL_PATH_RE = re.compile(r"(?:^[A-Za-z]:[\\/]|^/(?:Users|home|var|tmp|etc|opt|mnt)/|^file://)", re.IGNORECASE)


@dataclass(frozen=True)
class ExportScope:
    """Permitted export boundary for one portable brief export."""

    allowed_source_shas: frozenset[str] | None = None
    include_urls: bool = True
    redact_local_paths: bool = True


@dataclass(frozen=True)
class PlannedExportFile:
    """One file planned for portable brief export."""

    relative_path: str
    content: str
    sha256: str
    byte_size: int
    exists: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "relative_path": self.relative_path,
            "sha256": self.sha256,
            "byte_size": self.byte_size,
            "exists": self.exists,
        }


@dataclass(frozen=True)
class PortableBriefPlan:
    """Complete deterministic plan for a portable brief export."""

    expert_name: str
    out_dir: Path
    include_canvas: bool
    as_of: str | None
    view_mode: str
    files: tuple[PlannedExportFile, ...]
    would_overwrite: tuple[str, ...]
    manifest: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": PORTABLE_BRIEF_SCHEMA_VERSION,
            "kind": PORTABLE_BRIEF_KIND,
            "expert_name": self.expert_name,
            "out_dir": str(self.out_dir),
            "include_canvas": self.include_canvas,
            "as_of": self.as_of,
            "view_mode": self.view_mode,
            "would_overwrite": list(self.would_overwrite),
            "files": [f.to_dict() for f in self.files],
            "manifest": self.manifest,
        }


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _safe_http_url(url: str) -> str:
    if not url:
        return ""
    try:
        parts = urlsplit(url)
    except ValueError:
        return ""
    if parts.scheme not in {"http", "https"} or not parts.hostname or parts.username or parts.password:
        return ""
    return url.replace("<", "%3C").replace(">", "%3E").replace("\n", "").replace("\r", "")


def _safe_origin_label(entry: CorpusEntry, scope: ExportScope) -> str:
    raw = (entry.origin_key or "").strip()
    if scope.redact_local_paths and (not raw or raw.lower().startswith("file:") or _LOCAL_PATH_RE.search(raw)):
        return f"retained:{entry.sha256[:12]}"
    return raw


def _safe_source_url(entry: CorpusEntry, scope: ExportScope) -> str:
    if not scope.include_urls:
        return ""
    return _safe_http_url(entry.url)


def _index_permitted_entries(entries: Sequence[CorpusEntry], scope: ExportScope) -> dict[str, CorpusEntry]:
    result: dict[str, CorpusEntry] = {}
    for entry in entries:
        if not entry.sha256:
            continue
        if scope.allowed_source_shas is not None and entry.sha256 not in scope.allowed_source_shas:
            continue
        result[entry.sha256] = entry
    return result


def _index_findings(study: StudyResult | None) -> dict[str, StudyFinding]:
    if study is None:
        return {}
    return {f.finding_id: f for f in study.findings if f.finding_id}


def _source_entries_for_position(
    position: Position,
    findings_by_id: dict[str, StudyFinding],
    permitted_entries: dict[str, CorpusEntry],
    binding: str,
) -> list[CorpusEntry]:
    if binding != "matched":
        return []
    seen: list[str] = []
    for fid in position.supported_by:
        finding = findings_by_id.get(fid)
        if finding is None:
            continue
        for sha in finding.corpus_shas:
            if sha in permitted_entries and sha not in seen:
                seen.append(sha)
    return [permitted_entries[sha] for sha in seen]


def _position_status(position: Position, cited_entries: Sequence[CorpusEntry]) -> str:
    dissent = recorded_statement(position.unresolved_dissent)
    if position.resolution == "irreducible" or bool(dissent):
        return "contested"
    if not position.supported_by or not cited_entries:
        return "unknown"
    if all(not entry.is_active for entry in cited_entries):
        return "contested"
    return "supported"


def _find_anchor_source(anchor: str, candidate_shas: Sequence[str], corpus: CorpusStore | None) -> str:
    if corpus is None:
        return candidate_shas[0] if candidate_shas else ""
    for sha in candidate_shas:
        text = corpus.read(sha)
        if text is not None and anchor in text:
            return sha
    return ""


def _quoted_anchors(
    position: Position,
    findings_by_id: dict[str, StudyFinding],
    permitted_entries: dict[str, CorpusEntry],
    corpus: CorpusStore | None,
    binding: str,
) -> list[dict[str, str]]:
    if binding != "matched":
        return []
    quotes: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for fid in position.supported_by:
        finding = findings_by_id.get(fid)
        if finding is None:
            continue
        allowed_shas = [sha for sha in finding.corpus_shas if sha in permitted_entries]
        for anchor in finding.anchors:
            clean = " ".join(anchor.split()).strip()
            if not clean:
                continue
            matched_sha = _find_anchor_source(clean, allowed_shas, corpus)
            if not matched_sha or (matched_sha, clean) in seen:
                continue
            seen.add((matched_sha, clean))
            quotes.append({"source_sha256": matched_sha, "finding_id": fid, "quote": clean})
    return quotes


def _history_versions_as_of(ledger: PositionLedger | None, as_of: str | None) -> list[PositionVersion]:
    if ledger is None:
        return []
    if as_of is None:
        return list(ledger.versions)
    cutoff = parse_iso(as_of)
    return [v for v in ledger.versions if v.recorded_at and parse_iso(v.recorded_at) <= cutoff]


def _historical_positions_from_ledger(ledger: PositionLedger | None, as_of: str | None) -> list[PositionVersion]:
    if ledger is None or as_of is None:
        return []
    return list(ledger.as_of(as_of))


def _revision_changes(versions: Sequence[PositionVersion], as_of: str | None) -> list[dict[str, Any]]:
    cutoff = parse_iso(as_of) if as_of is not None else None
    by_thread: dict[str, list[PositionVersion]] = {}
    for version in versions:
        by_thread.setdefault(version.thread_id, []).append(version)

    changes: list[dict[str, Any]] = []
    for thread_id, thread_versions in sorted(by_thread.items()):
        ordered = sorted(thread_versions, key=lambda v: (v.recorded_at, v.seq, v.version_id))
        for earlier, later in itertools.pairwise(ordered):
            if cutoff is not None and later.recorded_at and parse_iso(later.recorded_at) > cutoff:
                continue
            changes.append(
                {
                    "thread_id": thread_id,
                    "question": later.question or earlier.question,
                    "earlier_version_id": earlier.version_id,
                    "earlier_recorded_at": earlier.recorded_at,
                    "earlier_stance": earlier.stance,
                    "later_version_id": later.version_id,
                    "later_recorded_at": later.recorded_at,
                    "later_stance": later.stance,
                    "reason": earlier.supersession_reason or "revised",
                }
            )
    return changes


def _visible_supersession(entry: CorpusEntry, permitted: dict[str, CorpusEntry], as_of: str | None) -> str:
    if not entry.superseded_by:
        return ""
    if as_of is None:
        return entry.superseded_by
    successor = permitted.get(entry.superseded_by)
    if successor is None:
        return ""
    ts = successor.fetched_at or successor.added_at
    if not ts:
        return ""
    # The successor may have been retained before it was named as the replacement.
    recorded, cutoff = parse_iso(entry.superseded_at), parse_iso(as_of)
    if recorded is not None and cutoff is not None and recorded > cutoff:
        return ""
    return entry.superseded_by if parse_iso(ts) <= parse_iso(as_of) else ""


def _render_orientation_markdown(brief: ExpertBrief) -> list[str]:
    lines = ["## Orientation", ""]
    stmts = orientation_statements(brief.orientation, brief.orientation_statements)
    if stmts:
        for stmt in stmts:
            tag = ORIGIN_LABELS.get(stmt.origin, stmt.origin)
            refs = f" (findings: {', '.join(stmt.supported_by)})" if stmt.supported_by else ""
            kind_label = "inferred from studied sources" if stmt.origin == "studied_sources" else f"inferred ({tag})"
            lines.append(f"- [{kind_label}] {stmt.text}{refs}")
    elif brief.orientation.strip():
        lines.append(f"- [inferred / unattributed] {brief.orientation.strip()}")
    else:
        lines.append("- [unknown] No orientation recorded.")
    lines.append("")
    return lines


def _render_position_markdown(
    position: Position,
    status: str,
    cited_entries: Sequence[CorpusEntry],
    quotes: Sequence[dict[str, str]],
    permitted: dict[str, CorpusEntry],
    scope: ExportScope,
    as_of: str | None,
) -> list[str]:
    pid = position_thread_id(position.question)
    lines = [
        f"### {position.question}",
        "",
        f"- **Thread ID:** `{pid}`",
        f"- **Evidence status:** `{status}` (resolution: `{position.resolution}`)",
        f"- **Stance [inferred judgment]:** {position.stance}",
        f"- **Reasoning [inferred]:** {position.reasoning or 'none recorded'}",
        f"- **Confidence label [uncalibrated]:** `{position.confidence or 'unrecorded'}`",
        f"- **Likelihood band:** `{position.likelihood or 'unrecorded'}`",
        f"- **What would change this stance (falsifier):** {position.would_change_my_mind or 'none recorded'}",
    ]
    dissent = recorded_statement(position.unresolved_dissent)
    if dissent:
        lines.append(f"- **Unresolved dissent [contested]:** {dissent}")
    lines.append("")
    if quotes:
        lines += ["#### Quoted source passages (verbatim from retained bytes)", ""]
        for item in quotes:
            lines += [
                f'> "{item["quote"]}" -- `[quoted]` source `{item["source_sha256"][:12]}` '
                f"(finding `{item['finding_id']}`)",
                "",
            ]
    lines += ["#### Source receipts for this position", ""]
    if not cited_entries:
        lines.append("- No active retained source receipts in permitted export scope.")
    else:
        for entry in cited_entries:
            superseded_by = _visible_supersession(entry, permitted, as_of)
            stale_note = f" [STALE: superseded by `{superseded_by[:12]}`]" if superseded_by else " [active]"
            url = _safe_source_url(entry, scope)
            loc = f" | {url}" if url else ""
            lines.append(
                f"- `{entry.sha256[:12]}` ({entry.trust_class or 'unrecorded'}, "
                f"origin `{_safe_origin_label(entry, scope)}`, "
                f"fetched `{entry.fetched_at or 'unrecorded'}`){stale_note}{loc}"
            )
    lines.append("")
    return lines


def _render_historical_positions_markdown(versions: Sequence[PositionVersion]) -> list[str]:
    lines = ["## Historical positions at cutoff", ""]
    if not versions:
        return [*lines, "- No recorded positions existed at or before this cutoff.", ""]
    for version in versions:
        dissent = recorded_statement(version.unresolved_dissent)
        status = "contested" if dissent else ("supported" if version.supported_by else "unknown")
        lines += [
            f"### {version.question}",
            "",
            f"- **Thread ID:** `{version.thread_id}` (version `{version.version_id}`)",
            f"- **Recorded at:** `{version.recorded_at}`",
            f"- **Evidence status:** `{status}`",
            f"- **Stance [inferred judgment, historical]:** {version.stance}",
            f"- **Confidence label [uncalibrated]:** `{version.confidence or 'unrecorded'}`",
            f"- **Falsifier:** {version.would_change_my_mind or 'none recorded'}",
        ]
        if dissent:
            lines.append(f"- **Unresolved dissent [contested]:** {dissent}")
        lines.append("")
    return lines


def _render_changes_markdown(changes: Sequence[dict[str, Any]], as_of: str | None) -> list[str]:
    heading = "## What changed (revision history up to cutoff)" if as_of else "## What changed (revision history)"
    lines = [heading, ""]
    if not changes:
        return [*lines, "- No recorded position revisions within this view window.", ""]
    for change in changes:
        lines += [
            f"- **{change['question']}** (`{change['thread_id']}`, reason: `{change['reason']}`)",
            f"  - Earlier (`{change['earlier_version_id']}` at `{change['earlier_recorded_at']}`): "
            f"{change['earlier_stance']}",
            f"  - Later correction (`{change['later_version_id']}` at `{change['later_recorded_at']}`): "
            f"{change['later_stance']}",
        ]
    lines.append("")
    return lines


def _visible_entries_as_of(permitted: dict[str, CorpusEntry], as_of: str | None) -> list[CorpusEntry]:
    entries = sorted(permitted.values(), key=lambda e: (e.fetched_at or e.added_at or "", e.sha256))
    if as_of is None:
        return entries
    cutoff = parse_iso(as_of)
    return [e for e in entries if (e.fetched_at or e.added_at) and parse_iso(e.fetched_at or e.added_at) <= cutoff]


def _render_sources_table(permitted: dict[str, CorpusEntry], scope: ExportScope, as_of: str | None) -> list[str]:
    lines = [
        "## Retained source receipts (permitted export scope)",
        "",
        "| Source SHA | Trust | Publisher | Fetched at | Status | Location |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    visible = _visible_entries_as_of(permitted, as_of)
    if not visible:
        lines.append("| none | - | - | - | - | - |")
    else:
        for entry in visible:
            superseded_by = _visible_supersession(entry, permitted, as_of)
            status = f"superseded by `{superseded_by[:12]}`" if superseded_by else "active"
            url = _safe_source_url(entry, scope) or f"`{_safe_origin_label(entry, scope)}`"
            pub = (entry.publisher or "unrecorded").replace("|", "/")
            lines.append(
                f"| `{entry.sha256[:12]}` | `{entry.trust_class or 'unrecorded'}` | {pub} | "
                f"`{entry.fetched_at or 'unrecorded'}` | {status} | {url} |"
            )
    lines.append("")
    return lines


def _build_position_records(
    *,
    brief: ExpertBrief,
    study: StudyResult | None,
    ledger: PositionLedger | None,
    corpus: CorpusStore | None,
    permitted: dict[str, CorpusEntry],
    binding: str,
    as_of: str | None,
) -> list[dict[str, Any]]:
    findings_by_id = _index_findings(study)
    records: list[dict[str, Any]] = []
    if as_of is not None and ledger is not None:
        for version in _historical_positions_from_ledger(ledger, as_of):
            dissent = recorded_statement(version.unresolved_dissent)
            status = "contested" if dissent else ("supported" if version.supported_by else "unknown")
            records.append(
                {
                    "thread_id": version.thread_id,
                    "question": version.question,
                    "stance": version.stance,
                    "dissent": dissent,
                    "status": status,
                    "source_shas": [],
                    "quotes": [],
                }
            )
        return records

    for position in brief.positions:
        cited_entries = _source_entries_for_position(position, findings_by_id, permitted, binding)
        quotes = _quoted_anchors(position, findings_by_id, permitted, corpus, binding)
        records.append(
            {
                "thread_id": position_thread_id(position.question),
                "question": position.question,
                "stance": position.stance,
                "dissent": recorded_statement(position.unresolved_dissent),
                "status": _position_status(position, cited_entries),
                "source_shas": [e.sha256 for e in cited_entries],
                "quotes": quotes,
                "position": position,
                "cited_entries": cited_entries,
            }
        )
    return records


def _render_brief_markdown(
    *,
    brief: ExpertBrief,
    view_mode: str,
    as_of: str | None,
    revision_time: str,
    binding: str,
    ledger: PositionLedger | None,
    position_records: Sequence[dict[str, Any]],
    changes: Sequence[dict[str, Any]],
    permitted: dict[str, CorpusEntry],
    scope: ExportScope,
) -> str:
    md_lines = [
        PORTABLE_BRIEF_MARKER,
        f"# Portable Evidence Brief: {brief.expert_name}",
        "",
        "Derived human-readable view of one frozen Deepr brief. Never canonical state.",
        "",
        "## Export receipt",
        "",
        f"- **Schema:** `{PORTABLE_BRIEF_SCHEMA_VERSION}`",
        f"- **Expert:** `{brief.expert_name}`",
        f"- **View mode:** `{view_mode}`" + (f" (cutoff `{as_of}`)" if as_of else ""),
        f"- **Revision / study time:** `{revision_time}`",
        f"- **Study fingerprint:** `{brief.study_fingerprint or 'unrecorded'}` (binding: `{binding}`)",
        "- **Boundary:** local read-only export; no live refresh, external embeds, or write-back.",
        "",
    ]
    if as_of is not None and ledger is not None:
        md_lines += _render_historical_positions_markdown(_historical_positions_from_ledger(ledger, as_of))
    else:
        md_lines += _render_orientation_markdown(brief)
        md_lines += ["## Positions", ""]
        if not position_records:
            md_lines += ["- No positions recorded in this brief.", ""]
        else:
            for rec in position_records:
                md_lines += _render_position_markdown(
                    rec["position"],
                    rec["status"],
                    rec["cited_entries"],
                    rec["quotes"],
                    permitted,
                    scope,
                    as_of,
                )
    md_lines += _render_changes_markdown(changes, as_of)
    md_lines += ["## Unknown and live questions", ""]
    md_lines += [f"- [unknown] {item}" for item in brief.state.unknown]
    md_lines += [f"- [live / unsettled] {item}" for item in brief.state.live]
    if not brief.state.unknown and not brief.state.live:
        md_lines.append("- None recorded.")
    md_lines.append("")
    md_lines += _render_sources_table(permitted, scope, as_of)
    return "\n".join(md_lines).rstrip() + "\n"


def plan_portable_brief_export(
    *,
    brief: ExpertBrief,
    out_dir: Path,
    study: StudyResult | None = None,
    entries: Sequence[CorpusEntry] = (),
    corpus: CorpusStore | None = None,
    ledger: PositionLedger | None = None,
    include_canvas: bool = False,
    as_of: str | None = None,
    scope: ExportScope | None = None,
) -> PortableBriefPlan:
    """Plan deterministic Markdown and optional JSON Canvas 1.0 files without writing."""
    resolved_scope = scope or ExportScope()
    resolved_out = Path(out_dir)
    permitted = _index_permitted_entries(entries, resolved_scope)
    binding = bind_study(brief, study)
    view_mode = "historical_as_of" if as_of is not None else "current"

    visible_entries = _visible_entries_as_of(permitted, as_of)
    versions_in_window = _history_versions_as_of(ledger, as_of)
    changes = _revision_changes(versions_in_window, as_of)
    position_records = _build_position_records(
        brief=brief,
        study=study,
        ledger=ledger,
        corpus=corpus,
        permitted=permitted,
        binding=binding,
        as_of=as_of,
    )
    latest_recorded = max((v.recorded_at for v in versions_in_window if v.recorded_at), default="")
    revision_time = latest_recorded or (study.started_at if study else "") or "unrecorded"

    md_text = _render_brief_markdown(
        brief=brief,
        view_mode=view_mode,
        as_of=as_of,
        revision_time=revision_time,
        binding=binding,
        ledger=ledger,
        position_records=position_records,
        changes=changes,
        permitted=permitted,
        scope=resolved_scope,
    )
    planned_raw: list[tuple[str, str]] = [("brief.md", md_text)]

    canvas_conformance: dict[str, Any] = {
        "included": False,
        "spec_version": JSON_CANVAS_SPEC_VERSION,
        "format_conformance": "not_generated",
        "tested_consumer_support": "not_tested",
    }
    if include_canvas:
        canvas_payload = build_canvas_v1(
            expert_name=brief.expert_name,
            view_mode=view_mode,
            as_of=as_of,
            position_records=position_records,
            changes=changes,
            visible_entries=visible_entries,
            origin_label_fn=lambda e: _safe_origin_label(e, resolved_scope),
            supersession_fn=lambda e: _visible_supersession(e, permitted, as_of),
        )
        canvas_errors = validate_json_canvas_v1(canvas_payload)
        if canvas_errors:
            raise ValueError("Generated JSON Canvas failed 1.0 validation: " + "; ".join(canvas_errors))
        canvas_text = json.dumps(canvas_payload, indent=2, sort_keys=True, ensure_ascii=True) + "\n"
        planned_raw.append(("brief.canvas", canvas_text))
        canvas_conformance = {
            "included": True,
            "spec_version": JSON_CANVAS_SPEC_VERSION,
            "spec_url": JSON_CANVAS_SPEC_URL,
            "format_conformance": "json-canvas-1.0-valid",
            "tested_consumer_support": "not_tested",
            "node_count": len(canvas_payload["nodes"]),
            "edge_count": len(canvas_payload["edges"]),
        }

    manifest: dict[str, Any] = {
        "schema_version": PORTABLE_BRIEF_SCHEMA_VERSION,
        "kind": PORTABLE_BRIEF_KIND,
        "expert_name": brief.expert_name,
        "view_mode": view_mode,
        "as_of": as_of,
        "revision_time": revision_time,
        "study_fingerprint": brief.study_fingerprint,
        "study_binding": binding,
        "contract": {
            "derived_view_only": True,
            "canonical_source_of_truth": False,
            "live_refresh": False,
            "external_embeds": False,
            "vault_config_read": False,
            "import_write_back": False,
            "model_calls": False,
            "cost_usd": 0.0,
        },
        "counts": {
            "positions": len(position_records),
            "supported": sum(1 for r in position_records if r["status"] == "supported"),
            "contested": sum(1 for r in position_records if r["status"] == "contested"),
            "unknown": sum(1 for r in position_records if r["status"] == "unknown"),
            "sources_exported": len(visible_entries),
            "revisions_recorded": len(changes),
            "omitted_out_of_scope_sources": len(entries) - len(permitted),
        },
        "canvas": canvas_conformance,
        "files": {name: _sha256_text(text) for name, text in planned_raw},
    }
    manifest_text = json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=True) + "\n"
    planned_raw.append(("manifest.json", manifest_text))

    planned_files: list[PlannedExportFile] = []
    would_overwrite: list[str] = []
    for rel, content in planned_raw:
        exists = (resolved_out / rel).exists()
        if exists:
            would_overwrite.append(rel)
        planned_files.append(
            PlannedExportFile(
                relative_path=rel,
                content=content,
                sha256=_sha256_text(content),
                byte_size=len(content.encode("utf-8")),
                exists=exists,
            )
        )
    return PortableBriefPlan(
        expert_name=brief.expert_name,
        out_dir=resolved_out,
        include_canvas=include_canvas,
        as_of=as_of,
        view_mode=view_mode,
        files=tuple(planned_files),
        would_overwrite=tuple(would_overwrite),
        manifest=manifest,
    )


def export_portable_brief(plan: PortableBriefPlan, *, dry_run: bool = False, force: bool = False) -> dict[str, Any]:
    """Execute a planned portable brief export, refusing overwrite unless force=True."""
    if dry_run:
        return {**plan.to_dict(), "written": False, "dry_run": True}
    if plan.would_overwrite and not force:
        joined = ", ".join(plan.would_overwrite)
        raise FileExistsError(
            f"Refusing to overwrite existing file(s) in {plan.out_dir}: {joined}. Pass --force to overwrite."
        )
    plan.out_dir.mkdir(parents=True, exist_ok=True)
    for item in plan.files:
        atomic_write_text(plan.out_dir / item.relative_path, item.content)
    return {**plan.to_dict(), "written": True, "dry_run": False}


def validate_portable_brief_bundle(bundle_dir: Path) -> list[tuple[str, bool, str]]:
    """Form-only validation checks for an exported portable brief bundle."""
    checks: list[tuple[str, bool, str]] = []
    manifest_path = bundle_dir / "manifest.json"
    brief_path = bundle_dir / "brief.md"
    if not manifest_path.exists():
        return [("manifest_present", False, "manifest.json is missing")]
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [("manifest_json", False, str(exc))]
    schema_ok = isinstance(manifest, dict) and manifest.get("schema_version") == PORTABLE_BRIEF_SCHEMA_VERSION
    checks.append(
        (
            "schema_version",
            schema_ok,
            f"expected {PORTABLE_BRIEF_SCHEMA_VERSION}, found {manifest.get('schema_version') if isinstance(manifest, dict) else 'invalid'}",
        )
    )
    brief_ok = brief_path.exists() and PORTABLE_BRIEF_MARKER in brief_path.read_text(encoding="utf-8")
    checks.append(
        (
            "markdown_brief",
            brief_ok,
            "brief.md present with portable marker" if brief_ok else "brief.md missing or unmarked",
        )
    )
    if isinstance(manifest, dict) and isinstance(manifest.get("files"), dict):
        mismatches = []
        for rel, expected_sha in manifest["files"].items():
            fp = bundle_dir / rel
            if not fp.exists():
                mismatches.append(f"{rel} missing")
            elif _sha256_text(fp.read_text(encoding="utf-8")) != expected_sha:
                mismatches.append(f"{rel} sha mismatch")
        checks.append(
            (
                "file_digests",
                not mismatches,
                "all exported file digests match manifest" if not mismatches else "; ".join(mismatches),
            )
        )
    canvas_path = bundle_dir / "brief.canvas"
    if canvas_path.exists():
        try:
            canvas_payload = json.loads(canvas_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            checks.append(("json_canvas_1_0", False, str(exc)))
        else:
            errs = validate_json_canvas_v1(canvas_payload)
            checks.append(
                (
                    "json_canvas_1_0",
                    not errs,
                    "valid JSON Canvas 1.0 (consumer support: not_tested)" if not errs else "; ".join(errs[:5]),
                )
            )
    return checks


__all__ = [
    "JSON_CANVAS_SPEC_URL",
    "JSON_CANVAS_SPEC_VERSION",
    "PORTABLE_BRIEF_KIND",
    "PORTABLE_BRIEF_MARKER",
    "PORTABLE_BRIEF_SCHEMA_VERSION",
    "ExportScope",
    "PlannedExportFile",
    "PortableBriefPlan",
    "export_portable_brief",
    "plan_portable_brief_export",
    "validate_json_canvas_v1",
    "validate_portable_brief_bundle",
]
