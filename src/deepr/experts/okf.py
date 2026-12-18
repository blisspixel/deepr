"""OKF bundle export for Deepr experts.

OKF is an interchange view, not authoritative expert state. This module
regenerates a portable Markdown/YAML bundle from the structured belief store
and manifest snapshot at $0, with no model or network calls.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from typing import Any

import yaml

from deepr.experts.belief_edges import Edge
from deepr.experts.beliefs import Belief, BeliefChange, BeliefStore
from deepr.experts.maker_checker import CheckAssurance, is_verified_assurance
from deepr.experts.okf_contract import (
    OKF_VERSION,
    parse_markdown_frontmatter,
    read_bounded_markdown_bundle,
    validate_okf_documents,
)
from deepr.experts.okf_publication import publish_okf_directory
from deepr.experts.perspective import contested as contested_query
from deepr.experts.record_time import parse_iso

OKF_SCHEMA_VERSION = "deepr-okf-v1"
OKF_PROFILE_SCHEMA_VERSION = "deepr-okf-profile-v2"
OKF_PROFILE_SCHEMA_PATH = "docs/schemas/okf-profile-v2.json"
OKF_MARKER = "deepr:okf derived-view regenerable"
OKF_GENERATOR_ACTOR = "process:deepr-export-okf"

_HTML_BANNER = f"<!-- {OKF_MARKER} -->\n<!-- DERIVED VIEW - do not hand-edit. The belief store is canonical. -->"
_SLUG_CHARS = re.compile(r"[^a-z0-9]+")


@dataclass(frozen=True)
class OKFBundle:
    """In-memory OKF export files keyed by bundle-relative path."""

    files: dict[str, str]
    concept_count: int
    gap_count: int
    event_count: int
    contested_count: int
    as_of: str


@dataclass(frozen=True)
class OKFWriteResult:
    """Result of writing an OKF bundle."""

    output_dir: Path
    files: list[str]
    concept_count: int
    gap_count: int
    event_count: int
    contested_count: int
    as_of: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "output_dir": str(self.output_dir),
            "files": list(self.files),
            "concept_count": self.concept_count,
            "gap_count": self.gap_count,
            "event_count": self.event_count,
            "contested_count": self.contested_count,
            "as_of": self.as_of,
            "schema_version": OKF_SCHEMA_VERSION,
            "okf_version": OKF_VERSION,
        }


@dataclass(frozen=True)
class OKFIngestionCorpus:
    """Parsed OKF concept documents prepared for verified absorption."""

    source_path: Path
    report_id: str
    report_text: str
    files: list[str]
    concept_count: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_path": str(self.source_path),
            "report_id": self.report_id,
            "files": list(self.files),
            "concept_count": self.concept_count,
        }


def _aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _append_aware(timestamps: list[datetime], value: datetime | None) -> None:
    timestamp = _aware(value)
    if timestamp is not None:
        timestamps.append(timestamp)


def _as_of(profile: Any, store: BeliefStore, manifest: Any, events: list[BeliefChange]) -> str:
    timestamps: list[datetime] = []
    for value in (getattr(profile, "created_at", None), getattr(profile, "updated_at", None)):
        _append_aware(timestamps, value)
    for event in events:
        _append_aware(timestamps, event.timestamp)
    for belief in store.beliefs.values():
        for value in (belief.updated_at, belief.grounding_verified_at):
            _append_aware(timestamps, value)
    for edge in store.edges.values():
        _append_aware(timestamps, edge.created_at)
    for gap in list(getattr(manifest, "gaps", []) or []):
        for value in (getattr(gap, "identified_at", None), getattr(gap, "filled_at", None)):
            _append_aware(timestamps, value)
    if not timestamps:
        return "never"
    return max(timestamps).isoformat()


def _slug(value: str, *, fallback: str) -> str:
    slug = _SLUG_CHARS.sub("-", value.lower()).strip("-")
    return slug[:80].strip("-") or fallback


def _concept_path(belief: Belief) -> str:
    prefix = _slug(belief.domain or "general", fallback="general")
    return f"concepts/{prefix}-{belief.id}.md"


def _yaml_value(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _frontmatter(fields: dict[str, Any]) -> str:
    lines = ["---"]
    for key, value in fields.items():
        lines.append(f"{key}: {_yaml_value(value)}")
    lines.append("---")
    return "\n".join(lines)


def _split_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    parsed = parse_markdown_frontmatter(text, allow_leading_comments=True)
    if parsed.error:
        return {}, text
    return {str(key): value for key, value in parsed.fields.items()}, parsed.body


def _doc(fields: dict[str, Any], body: list[str]) -> str:
    return "\n".join([_frontmatter(fields), _HTML_BANNER, "", *body, ""])


def _md_escape(value: str) -> str:
    normalized = " ".join(str(value).split())
    return normalized.replace("[", "\\[").replace("]", "\\]")


def _md_code(value: str) -> str:
    return _md_escape(value).replace("`", "'")


def _fmt_num(value: float) -> str:
    return f"{value:.3f}".rstrip("0").rstrip(".")


def _generated(at: str) -> dict[str, str]:
    generated = {"by": OKF_GENERATOR_ACTOR}
    if parse_iso(at) is not None:
        generated["at"] = at
    return generated


def _source_entries(evidence_refs: list[str]) -> list[dict[str, str]]:
    entries: list[dict[str, str]] = []
    seen: set[str] = set()
    for raw_ref in evidence_refs:
        resource = str(raw_ref).strip()
        if not resource or resource in seen:
            continue
        seen.add(resource)
        source_id = f"source-{sha256(resource.encode('utf-8')).hexdigest()[:12]}"
        entries.append({"id": source_id, "resource": resource})
    return entries


def _verification_event(belief: Belief) -> dict[str, str] | None:
    assurance = str(belief.grounding_assurance or "")
    verified_at = _aware(belief.grounding_verified_at)
    if not is_verified_assurance(assurance) or verified_at is None:
        return None
    actor = {
        CheckAssurance.CROSS_VENDOR.value: "process:deepr-cross-vendor-checker",
        CheckAssurance.SAME_VENDOR_FRESH_CONTEXT.value: "process:deepr-fresh-context-checker",
    }[assurance]
    return {"by": actor, "at": verified_at.isoformat()}


def _moment(as_of: str) -> datetime | None:
    return parse_iso(as_of)


def _sorted_beliefs(store: BeliefStore, as_of: str = "") -> list[Belief]:
    at = _moment(as_of)
    return sorted(
        store.beliefs.values(),
        key=lambda belief: (
            belief.domain or "",
            -belief.get_current_confidence(at),
            belief.claim,
            belief.id,
        ),
    )


def _edge_target(edge: Edge, source_id: str) -> str:
    return edge.dst_id if edge.src_id == source_id else edge.src_id


def _edge_line(edge: Edge, source_id: str, paths_by_id: dict[str, str], beliefs_by_id: dict[str, Belief]) -> str:
    target_id = _edge_target(edge, source_id)
    target = beliefs_by_id.get(target_id)
    label = _md_escape(target.claim if target else target_id)
    path = paths_by_id.get(target_id)
    provenance = ", ".join(edge.provenance) if edge.provenance else "unspecified provenance"
    if path:
        link = f"./{Path(path).name}"
        return f"- {edge.edge_type}: [{label}]({link})  `{provenance}`"
    return f"- {edge.edge_type}: {label}  `{provenance}`"


def _contradiction_provenance(store: BeliefStore, a_id: str, b_id: str) -> list[str]:
    provenance: list[str] = []
    for edge in store.edges.values():
        if edge.edge_type != "contradicts":
            continue
        if {edge.src_id, edge.dst_id} != {a_id, b_id}:
            continue
        for item in edge.provenance:
            if item not in provenance:
                provenance.append(item)
    return provenance


def _build_index(
    profile: Any,
    store: BeliefStore,
    manifest: Any,
    paths_by_id: dict[str, str],
    as_of: str,
    events: list[BeliefChange],
) -> str:
    beliefs = _sorted_beliefs(store, as_of)
    gaps = list(getattr(manifest, "gaps", []) or [])
    contested = contested_query(store, expert_name=str(profile.name))
    body = [
        f"# {profile.name}",
        "",
        "This OKF bundle is a regenerated Deepr derived view. The structured belief store remains canonical.",
        "",
        "## Profile",
        "",
        f"- Domain: {getattr(profile, 'domain', None) or 'general'}",
        f"- Description: {getattr(profile, 'description', None) or ''}",
        f"- As of: {as_of}",
        f"- Concepts: {len(beliefs)}",
        f"- Gaps: {len(gaps)}",
        f"- Open contested claims: {int(contested.get('open_count', 0) or 0)}",
        "",
        "## Concepts",
        "",
    ]
    if beliefs:
        for belief in beliefs:
            path = paths_by_id[belief.id]
            body.append(
                f"- [{_md_escape(belief.claim)}]({path}) "
                f"`{belief.domain or 'general'}, confidence {_fmt_num(belief.get_current_confidence(_moment(as_of)))}`"
            )
    else:
        body.append("- No beliefs recorded yet.")
    body.extend(
        [
            "",
            "## Bundle Views",
            "",
            "- [Knowledge gaps](gaps.md)",
            "- [Contested claims](contested.md)",
            "- [Change log](log.md)",
            "",
            "## Live Queries",
            "",
            f'- `deepr expert why "{profile.name}" <claim>`',
            f'- `deepr expert what-changed "{profile.name}" --since 7d`',
            f'- `deepr expert contested "{profile.name}"`',
        ]
    )
    return "\n".join([_frontmatter({"okf_version": OKF_VERSION}), _HTML_BANNER, "", *body, ""])


def _build_concept(
    profile: Any,
    belief: Belief,
    store: BeliefStore,
    paths_by_id: dict[str, str],
    as_of: str,
) -> str:
    updated_at = _aware(belief.updated_at)
    created_at = _aware(belief.created_at)
    sources = _source_entries(belief.supporting_refs)
    fields: dict[str, Any] = {
        "type": "deepr.okf.concept",
        "title": belief.claim,
        "description": belief.claim,
        "tags": [belief.domain or "general", belief.source_type, belief.trust_class],
        "generated": _generated(as_of),
        "deepr": {
            "schema_version": OKF_SCHEMA_VERSION,
            "source_expert": str(profile.name),
            "belief_id": belief.id,
            "confidence": round(belief.confidence, 6),
            "current_confidence": round(belief.get_current_confidence(_moment(as_of) or updated_at), 6),
            "trust_class": belief.trust_class,
            "source_type": belief.source_type,
            "evidence_refs": list(belief.supporting_refs),
            "grounding_assurance": belief.grounding_assurance,
            "contradictions_with": list(belief.contradictions_with),
        },
    }
    if sources:
        fields["sources"] = sources
    if verification := _verification_event(belief):
        fields["verified"] = verification
    citation_marks = "".join(f"[^{source['id']}]" for source in sources)
    body = [
        f"# {_md_escape(belief.claim)}",
        "",
        "## Claim",
        "",
        f"{_md_escape(belief.claim)}{citation_marks}",
        "",
        "## State",
        "",
        f"- Belief id: `{belief.id}`",
        f"- Domain: {belief.domain or 'general'}",
        f"- Confidence: {_fmt_num(belief.get_current_confidence(_moment(as_of) or updated_at))}",
        f"- Source type: {belief.source_type}",
        f"- Trust class: {belief.trust_class}",
        f"- Created: {created_at.isoformat() if created_at else ''}",
        f"- Updated: {updated_at.isoformat() if updated_at else ''}",
        "",
        "## Provenance",
        "",
    ]
    if sources:
        body.extend(f"- `{source['id']}`: `{_md_code(source['resource'])}`" for source in sources)
    else:
        body.append("- No source references recorded.")

    edges = sorted(
        store.edges_for(belief.id),
        key=lambda edge: (edge.edge_type, _edge_target(edge, belief.id), ",".join(edge.provenance)),
    )
    body.extend(["", "## Relations", ""])
    if edges:
        beliefs_by_id = store.beliefs
        body.extend(_edge_line(edge, belief.id, paths_by_id, beliefs_by_id) for edge in edges)
    else:
        body.append("- No typed edges recorded.")
    if sources:
        body.append("")
        body.extend(f"[^{source['id']}]: {_md_escape(source['resource'])}" for source in sources)
    body.extend(["", "[Back to index](../index.md)"])
    return _doc(fields, body)


def _build_gaps(profile: Any, manifest: Any, as_of: str) -> str:
    gaps = sorted(
        list(getattr(manifest, "gaps", []) or []),
        key=lambda gap: (
            bool(getattr(gap, "filled", False)),
            -float(getattr(gap, "ev_cost_ratio", 0.0) or 0.0),
            -int(getattr(gap, "priority", 0) or 0),
            str(getattr(gap, "topic", "")),
        ),
    )
    fields = {
        "type": "deepr.okf.gaps",
        "title": f"{profile.name} knowledge gaps",
        "description": "Open and filled knowledge gaps exported from the Deepr expert manifest.",
        "tags": [str(getattr(profile, "domain", "") or "general"), "gaps"],
        "generated": _generated(as_of),
        "deepr": {
            "schema_version": OKF_SCHEMA_VERSION,
            "source_expert": str(profile.name),
            "gap_count": len(gaps),
            "open_gap_count": sum(1 for gap in gaps if not bool(getattr(gap, "filled", False))),
        },
    }
    body = ["# Knowledge Gaps", ""]
    if not gaps:
        body.append("No knowledge gaps recorded.")
        return _doc(fields, body)

    for gap in gaps:
        status = "filled" if bool(getattr(gap, "filled", False)) else "open"
        body.extend(
            [
                f"## {getattr(gap, 'topic', '')}",
                "",
                f"- Gap id: `{getattr(gap, 'id', '')}`",
                f"- Status: {status}",
                f"- Priority: {getattr(gap, 'priority', 0)}",
                f"- Estimated cost: ${float(getattr(gap, 'estimated_cost', 0.0) or 0.0):.3f}",
                f"- Expected value: {_fmt_num(float(getattr(gap, 'expected_value', 0.0) or 0.0))}",
                f"- EV/cost ratio: {_fmt_num(float(getattr(gap, 'ev_cost_ratio', 0.0) or 0.0))}",
                "",
            ]
        )
        questions = list(getattr(gap, "questions", []) or [])
        if questions:
            body.append("Questions:")
            body.extend(f"- {question}" for question in questions)
            body.append("")
    return _doc(fields, body)


def _build_contested(profile: Any, store: BeliefStore, as_of: str) -> str:
    contested = contested_query(store, expert_name=str(profile.name))
    fields = {
        "type": "deepr.okf.contested",
        "title": f"{profile.name} contested claims",
        "description": "Recorded contradiction candidates exported with verification provenance.",
        "tags": [str(getattr(profile, "domain", "") or "general"), "contested"],
        "generated": _generated(as_of),
        "deepr": {
            "schema_version": OKF_SCHEMA_VERSION,
            "source_expert": str(profile.name),
            "open_count": int(contested.get("open_count", 0) or 0),
        },
    }
    body = ["# Contested Claims", ""]
    pairs = list(contested.get("pairs", []) or [])
    open_pairs = [pair for pair in pairs if pair.get("status") == "open"]
    if not open_pairs:
        body.append("No open contested claims recorded.")
        return _doc(fields, body)

    for index, pair in enumerate(open_pairs, 1):
        a = pair.get("a", {})
        b = pair.get("b", {})
        provenance = _contradiction_provenance(store, str(a.get("belief_id", "")), str(b.get("belief_id", "")))
        body.extend(
            [
                f"## Pair {index}",
                "",
                f"- A `{a.get('belief_id', '')}`: {a.get('claim', '')}",
                f"- B `{b.get('belief_id', '')}`: {b.get('claim', '')}",
                f"- Verification: {pair.get('verification', 'unverified')}",
                f"- Provenance: {', '.join(provenance) or 'unspecified'}",
                "",
            ]
        )
    return _doc(fields, body)


def _build_log(events: list[BeliefChange], as_of: str, paths_by_id: dict[str, str]) -> str:
    body = ["# Change Log", "", _HTML_BANNER, ""]
    if not events:
        body.append("No belief events recorded.")
        return "\n".join([*body, ""])

    current_date = ""
    ordered_events = sorted(
        events,
        key=lambda change: _aware(change.timestamp) or datetime.min.replace(tzinfo=UTC),
        reverse=True,
    )
    for event in ordered_events:
        event_time = _aware(event.timestamp)
        event_date = (
            event_time.date().isoformat()
            if event_time
            else (_moment(as_of) or datetime.min.replace(tzinfo=UTC)).date().isoformat()
        )
        if event_date != current_date:
            if current_date:
                body.append("")
            body.extend([f"## {event_date}", ""])
            current_date = event_date
        concept_path = paths_by_id.get(event.belief_id)
        belief_ref = f"[`{event.belief_id}`]({concept_path})" if concept_path else f"`{event.belief_id}`"
        change_label = _md_escape(str(event.change_type).replace("_", " ").title())
        body.append(f"* **{change_label}**: {belief_ref} - {_md_escape(event.new_claim or event.old_claim)}")
        if event.reason:
            body.append(f"  * Reason: {_md_escape(event.reason)}")
        if event.evidence:
            body.append(f"  * Evidence: `{_md_code(event.evidence)}`")
    return "\n".join([*body, ""])


def _build_llms(profile: Any, bundle_name: str) -> str:
    return "\n".join(
        [
            f"# {OKF_MARKER}",
            f"# {bundle_name}",
            "",
            "This directory is a regenerated Deepr OKF bundle. The structured belief store is canonical.",
            "",
            "- Start at ./index.md",
            "- Concept pages live in ./concepts/",
            "- Open gaps are in ./gaps.md",
            "- Contested claims are in ./contested.md",
            "- Belief history is in ./log.md",
            "",
            f'For live state, prefer Deepr MCP tools for "{profile.name}" when available.',
            "",
        ]
    )


def _is_concept_doc(relative_path: str, fields: dict[str, Any]) -> bool:
    return Path(relative_path).name not in {"index.md", "log.md"} and bool(str(fields.get("type", "") or "").strip())


def _okf_ingestion_error(violations: tuple[Any, ...]) -> ValueError:
    detail = "; ".join(
        f"{violation.path} [{violation.code}]: {violation.detail}"
        for violation in sorted(
            violations,
            key=lambda item: (item.path, item.code, item.detail),
        )
    )
    return ValueError(f"Cannot ingest OKF bundle: {detail}")


def build_okf_ingestion_corpus(path: Path) -> OKFIngestionCorpus:
    """Parse OKF concept Markdown into source text for ReportAbsorber."""
    bundle_read = read_bounded_markdown_bundle(path)
    if bundle_read.violations:
        raise _okf_ingestion_error(bundle_read.violations)
    if bundle_read.root is None:
        raise ValueError(f"Cannot ingest OKF bundle: {path} [path_unreadable]: no bundle root")

    base = bundle_read.root
    content_validation = validate_okf_documents(dict(bundle_read.documents))
    if content_validation.violations:
        raise _okf_ingestion_error(content_validation.violations)

    concepts: list[tuple[str, dict[str, Any], str]] = []
    digest = sha256()

    for relative_path, text in bundle_read.documents:
        fields, body = _split_frontmatter(text)
        if not _is_concept_doc(relative_path, fields):
            continue
        concepts.append((relative_path, fields, body))
        digest.update(relative_path.encode("utf-8"))
        digest.update(b"\0")
        digest.update(text.encode("utf-8", errors="replace"))
        digest.update(b"\0")

    if not concepts:
        raise ValueError(f"No OKF concept documents found in {path}")

    report_id = f"okf:{base.name}:{digest.hexdigest()[:12]}"
    lines = [
        "# OKF Import Corpus",
        "",
        f"Source path: {base}",
        f"Concept documents: {len(concepts)}",
        "",
        "These OKF concept documents are source text for Deepr's verified absorb gate.",
        "Only claims grounded in the concept body or frontmatter citations should be absorbed.",
        "",
    ]
    for relative_path, fields, body in concepts:
        title = str(fields.get("title") or fields.get("description") or Path(relative_path).stem)
        lines.extend(
            [
                f"## OKF concept: {title}",
                "",
                f"Source file: {relative_path}",
                "",
                "Frontmatter:",
                "```yaml",
                yaml.safe_dump(fields, allow_unicode=True, sort_keys=False).strip(),
                "```",
                "",
                "Body:",
                body or "(empty)",
                "",
            ]
        )

    return OKFIngestionCorpus(
        source_path=base,
        report_id=report_id,
        report_text="\n".join(lines),
        files=[relative_path for relative_path, _, _ in concepts],
        concept_count=len(concepts),
    )


def build_okf_bundle(
    profile: Any,
    store: BeliefStore,
    *,
    manifest: Any | None = None,
    include_llms: bool = True,
) -> OKFBundle:
    """Build a deterministic OKF bundle from structured expert state."""
    resolved_manifest = manifest if manifest is not None else profile.get_manifest()
    events = store.iter_events() if store.has_event_log else list(store.changes)
    as_of = _as_of(profile, store, resolved_manifest, events)
    beliefs = _sorted_beliefs(store, as_of)
    paths_by_id = {belief.id: _concept_path(belief) for belief in beliefs}
    contested = contested_query(store, expert_name=str(profile.name))

    files: dict[str, str] = {
        "index.md": _build_index(profile, store, resolved_manifest, paths_by_id, as_of, events),
        "gaps.md": _build_gaps(profile, resolved_manifest, as_of),
        "contested.md": _build_contested(profile, store, as_of),
        "log.md": _build_log(events, as_of, paths_by_id),
    }
    for belief in beliefs:
        files[paths_by_id[belief.id]] = _build_concept(profile, belief, store, paths_by_id, as_of)
    if include_llms:
        files["llms.txt"] = _build_llms(profile, str(profile.name))

    return OKFBundle(
        files=dict(sorted(files.items())),
        concept_count=len(beliefs),
        gap_count=len(list(getattr(resolved_manifest, "gaps", []) or [])),
        event_count=len(events),
        contested_count=int(contested.get("open_count", 0) or 0),
        as_of=as_of,
    )


def write_okf_bundle(bundle: OKFBundle, output_dir: Path, *, force: bool = False) -> OKFWriteResult:
    """Publish a complete, dedicated OKF export root.

    Existing output must match the exact path and content hashes in its Deepr
    publication manifest. ``force`` replaces the complete export root, so the
    caller must not use this destination for hand maintained content.
    """
    validation = validate_okf_documents(bundle.files)
    if not validation.valid:
        detail = "; ".join(
            f"{violation.path} [{violation.code}]: {violation.detail}" for violation in validation.violations[:5]
        )
        raise ValueError(f"Generated bundle does not conform to OKF {OKF_VERSION}: {detail}")
    unowned = [relative_path for relative_path, content in bundle.files.items() if OKF_MARKER not in content]
    if unowned:
        raise ValueError(f"Generated bundle files lack the Deepr ownership marker: {', '.join(sorted(unowned))}")

    root = publish_okf_directory(bundle.files, output_dir, force=force, okf_version=OKF_VERSION)

    return OKFWriteResult(
        output_dir=root,
        files=sorted(bundle.files),
        concept_count=bundle.concept_count,
        gap_count=bundle.gap_count,
        event_count=bundle.event_count,
        contested_count=bundle.contested_count,
        as_of=bundle.as_of,
    )
