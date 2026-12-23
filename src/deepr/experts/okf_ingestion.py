"""Window-bounded OKF bundle ingestion planning for ReportAbsorber.

Parses validated OKF concept documents, extracts validated frontmatter source
entries (without executing scripts or trusting bundle claims as verified state),
skips empty-body concepts explicitly, and packs consecutive concepts inside the
local context budget with per-unit replayable ``source_ref_catalog`` mappings.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any

import yaml

from deepr.experts.okf_contract import (
    parse_markdown_frontmatter,
    read_bounded_markdown_bundle,
    validate_okf_documents,
)

DEFAULT_OKF_UNIT_MAX_CHARS = 14_000
DEFAULT_OKF_UNIT_MAX_CONCEPTS = 8

_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_SOURCE_ID_UNSAFE_RE = re.compile(r"[^A-Za-z0-9._-]+")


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


@dataclass(frozen=True)
class OKFSourceEntry:
    """One validated frontmatter source entry attached to an OKF concept."""

    source_id: str
    resource: str


@dataclass(frozen=True)
class OKFSkippedConcept:
    """Record describing why an OKF concept document did not enter extraction."""

    path: str
    reason: str

    def to_dict(self) -> dict[str, str]:
        return {"path": self.path, "reason": self.reason}


@dataclass(frozen=True)
class OKFIngestionUnit:
    """One window-bounded extraction unit from an OKF bundle."""

    unit_id: str
    report_id: str
    report_text: str
    concept_paths: tuple[str, ...]
    concept_digests: tuple[str, ...]
    source_ref_catalog: dict[str, str] | None = None
    concept_sources: tuple[tuple[str, tuple[OKFSourceEntry, ...]], ...] = ()


@dataclass(frozen=True)
class OKFIngestionPlan:
    """Complete unit plan for absorbing an OKF bundle without exceeding context limits."""

    source_path: Path
    report_id: str
    bundle_digest: str
    files: list[str]
    concept_count: int
    units: tuple[OKFIngestionUnit, ...]
    skipped_concepts: tuple[OKFSkippedConcept, ...] = ()
    uncataloged_concepts: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_path": str(self.source_path),
            "report_id": self.report_id,
            "bundle_digest": self.bundle_digest,
            "files": list(self.files),
            "concept_count": self.concept_count,
            "units_count": len(self.units),
            "skipped_concepts": [item.to_dict() for item in self.skipped_concepts],
            "uncataloged_concepts": list(self.uncataloged_concepts),
        }


def split_okf_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    parsed = parse_markdown_frontmatter(text, allow_leading_comments=True)
    if parsed.error:
        return {}, text
    return {str(key): value for key, value in parsed.fields.items()}, parsed.body


def is_okf_concept_doc(relative_path: str, fields: Mapping[str, Any]) -> bool:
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


def _load_validated_okf_concepts(
    path: Path,
) -> tuple[Path, str, list[tuple[str, dict[str, Any], str, str]]]:
    bundle_read = read_bounded_markdown_bundle(path)
    if bundle_read.violations:
        raise _okf_ingestion_error(bundle_read.violations)
    if bundle_read.root is None:
        raise ValueError(f"Cannot ingest OKF bundle: {path} [path_unreadable]: no bundle root")

    base = bundle_read.root
    content_validation = validate_okf_documents(dict(bundle_read.documents))
    if content_validation.violations:
        raise _okf_ingestion_error(content_validation.violations)

    concepts: list[tuple[str, dict[str, Any], str, str]] = []
    digest = sha256()

    for relative_path, text in bundle_read.documents:
        fields, body = split_okf_frontmatter(text)
        if not is_okf_concept_doc(relative_path, fields):
            continue
        concepts.append((relative_path, fields, body, text))
        digest.update(relative_path.encode("utf-8"))
        digest.update(b"\0")
        digest.update(text.encode("utf-8", errors="replace"))
        digest.update(b"\0")

    if not concepts:
        raise ValueError(f"No OKF concept documents found in {path}")

    return base, digest.hexdigest()[:12], concepts


def _sanitize_source_id(raw_id: Any, resource: str) -> str:
    candidate = _SOURCE_ID_UNSAFE_RE.sub("-", str(raw_id or "")).strip("._-")
    if candidate:
        return candidate[:40]
    return f"s-{sha256(resource.encode('utf-8')).hexdigest()[:8]}"


def _extract_source_pair(item: Any) -> tuple[Any, str] | None:
    if isinstance(item, Mapping):
        raw_res = item.get("resource")
        if not isinstance(raw_res, str) or not raw_res.strip():
            return None
        raw_id = item.get("id") if isinstance(item.get("id"), str) else ""
        return raw_id, raw_res.strip()
    if isinstance(item, str) and item.strip():
        return "", item.strip()
    return None


def parse_okf_frontmatter_sources(fields: Mapping[str, Any]) -> tuple[OKFSourceEntry, ...]:
    raw_sources = fields.get("sources")
    if not isinstance(raw_sources, list):
        return ()
    entries: list[OKFSourceEntry] = []
    seen_pairs: set[tuple[str, str]] = set()
    used_ids: dict[str, str] = {}
    for item in raw_sources:
        extracted = _extract_source_pair(item)
        if extracted is None:
            continue
        raw_id, resource = extracted
        clean_id = _sanitize_source_id(raw_id, resource)
        if clean_id in used_ids and used_ids[clean_id] != resource:
            clean_id = f"{clean_id[:31]}-{sha256(resource.encode('utf-8')).hexdigest()[:8]}"
        if (clean_id, resource) in seen_pairs:
            continue
        seen_pairs.add((clean_id, resource))
        used_ids[clean_id] = resource
        entries.append(OKFSourceEntry(source_id=clean_id, resource=resource))
    return tuple(entries)


def _effective_concept_body(body: str) -> str:
    return _HTML_COMMENT_RE.sub("", body).strip()


def _format_okf_unit_header(base: Path, unit_label: str, concept_count: int) -> list[str]:
    return [
        "# OKF Import Corpus",
        "",
        f"Source path: {base}",
        f"Unit: {unit_label}",
        f"Concept documents in unit: {concept_count}",
        "",
        "These OKF concept documents are source text for Deepr's verified absorb gate.",
        "Only claims grounded in the concept body or frontmatter citations should be absorbed.",
        "",
    ]


def _render_okf_concept_block(
    *,
    relative_path: str,
    concept_digest: str,
    fields: dict[str, Any],
    body: str,
    source_labels: tuple[tuple[str, OKFSourceEntry], ...],
) -> str:
    title = str(fields.get("title") or fields.get("description") or Path(relative_path).stem)
    lines = [
        f"## OKF concept: {title}",
        "",
        f"Source file: {relative_path}",
        f"Concept digest: {concept_digest}",
        "",
    ]
    if source_labels:
        lines.append("Replayable source labels (cite these exact labels in source_refs):")
        for label, entry in source_labels:
            lines.append(f"- [{label}] ({entry.source_id}): {entry.resource}")
        lines.append("")
    lines.extend(
        [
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
    return "\n".join(lines)


_PreparedConcept = tuple[str, dict[str, Any], str, str, tuple[OKFSourceEntry, ...]]


def _build_unit_from_batch(
    *,
    base: Path,
    bundle_name: str,
    bundle_digest: str,
    unit_index: int,
    total_single_uncataloged: bool,
    batch: list[_PreparedConcept],
    cataloged: bool,
) -> OKFIngestionUnit:
    unit_id = f"u{unit_index:03d}"
    report_id = (
        f"okf:{bundle_name}:{bundle_digest}"
        if (not cataloged and total_single_uncataloged)
        else f"okf:{bundle_name}:{bundle_digest}:{unit_id}"
    )
    catalog: dict[str, str] | None = {} if cataloged else None
    concept_sources: list[tuple[str, tuple[OKFSourceEntry, ...]]] = []
    blocks = _format_okf_unit_header(base, unit_id, len(batch))
    next_label_idx = 1

    for relative_path, fields, body, concept_digest, sources in batch:
        assigned: list[tuple[str, OKFSourceEntry]] = []
        if catalog is not None:
            for entry in sources:
                label = f"S{next_label_idx}"
                next_label_idx += 1
                catalog[label] = f"okf:{bundle_digest}:{concept_digest}#{entry.source_id}"
                assigned.append((label, entry))
        concept_sources.append((relative_path, sources))
        blocks.append(
            _render_okf_concept_block(
                relative_path=relative_path,
                concept_digest=concept_digest,
                fields=fields,
                body=body,
                source_labels=tuple(assigned),
            )
        )

    return OKFIngestionUnit(
        unit_id=unit_id,
        report_id=report_id,
        report_text="\n".join(blocks),
        concept_paths=tuple(item[0] for item in batch),
        concept_digests=tuple(item[3] for item in batch),
        source_ref_catalog=catalog,
        concept_sources=tuple(concept_sources),
    )


def _pack_concept_batches(
    items: list[_PreparedConcept],
    *,
    max_unit_chars: int,
    max_unit_concepts: int,
) -> list[list[_PreparedConcept]]:
    if not items:
        return []
    batches: list[list[_PreparedConcept]] = []
    current: list[_PreparedConcept] = []
    current_chars = 400
    for item in items:
        relative_path, fields, body, concept_digest, sources = item
        sample_labels = tuple((f"S{idx}", entry) for idx, entry in enumerate(sources, 1))
        block_chars = len(
            _render_okf_concept_block(
                relative_path=relative_path,
                concept_digest=concept_digest,
                fields=fields,
                body=body,
                source_labels=sample_labels,
            )
        )
        would_exceed_chars = bool(current) and (current_chars + block_chars > max_unit_chars)
        would_exceed_count = bool(current) and (len(current) >= max_unit_concepts)
        if would_exceed_chars or would_exceed_count:
            batches.append(current)
            current = [item]
            current_chars = 400 + block_chars
        else:
            current.append(item)
            current_chars += block_chars
    if current:
        batches.append(current)
    return batches


def build_okf_ingestion_units(
    path: Path,
    *,
    max_unit_chars: int = DEFAULT_OKF_UNIT_MAX_CHARS,
    max_unit_concepts: int = DEFAULT_OKF_UNIT_MAX_CONCEPTS,
) -> OKFIngestionPlan:
    """Pack OKF concept documents into window-bounded extraction units with source catalogs."""
    if max_unit_chars < 512:
        raise ValueError("max_unit_chars must be at least 512")
    if max_unit_concepts < 1:
        raise ValueError("max_unit_concepts must be at least 1")

    base, bundle_digest, raw_concepts = _load_validated_okf_concepts(path)
    cataloged_items: list[_PreparedConcept] = []
    uncataloged_items: list[_PreparedConcept] = []
    skipped: list[OKFSkippedConcept] = []
    uncataloged_paths: list[str] = []

    for relative_path, fields, body, text in raw_concepts:
        if not _effective_concept_body(body):
            skipped.append(OKFSkippedConcept(path=relative_path, reason="no_body"))
            continue
        concept_digest = sha256(f"{relative_path}\0{text}".encode("utf-8", errors="replace")).hexdigest()[:12]
        sources = parse_okf_frontmatter_sources(fields)
        entry: _PreparedConcept = (relative_path, fields, body, concept_digest, sources)
        if sources:
            cataloged_items.append(entry)
        else:
            uncataloged_items.append(entry)
            uncataloged_paths.append(relative_path)

    cataloged_batches = _pack_concept_batches(
        cataloged_items,
        max_unit_chars=max_unit_chars,
        max_unit_concepts=max_unit_concepts,
    )
    uncataloged_batches = _pack_concept_batches(
        uncataloged_items,
        max_unit_chars=max_unit_chars,
        max_unit_concepts=max_unit_concepts,
    )
    total_single_uncataloged = not cataloged_batches and len(uncataloged_batches) == 1

    units: list[OKFIngestionUnit] = []
    unit_index = 1
    for batch in cataloged_batches:
        units.append(
            _build_unit_from_batch(
                base=base,
                bundle_name=base.name,
                bundle_digest=bundle_digest,
                unit_index=unit_index,
                total_single_uncataloged=False,
                batch=batch,
                cataloged=True,
            )
        )
        unit_index += 1
    for batch in uncataloged_batches:
        units.append(
            _build_unit_from_batch(
                base=base,
                bundle_name=base.name,
                bundle_digest=bundle_digest,
                unit_index=unit_index,
                total_single_uncataloged=total_single_uncataloged,
                batch=batch,
                cataloged=False,
            )
        )
        unit_index += 1

    return OKFIngestionPlan(
        source_path=base,
        report_id=f"okf:{base.name}:{bundle_digest}",
        bundle_digest=bundle_digest,
        files=[item[0] for item in raw_concepts],
        concept_count=len(raw_concepts),
        units=tuple(units),
        skipped_concepts=tuple(skipped),
        uncataloged_concepts=tuple(uncataloged_paths),
    )


def build_okf_ingestion_corpus(path: Path) -> OKFIngestionCorpus:
    """Parse OKF concept Markdown into source text for ReportAbsorber."""
    base, bundle_digest, concepts = _load_validated_okf_concepts(path)
    report_id = f"okf:{base.name}:{bundle_digest}"
    lines = _format_okf_unit_header(base, "bundle", len(concepts))
    for relative_path, fields, body, _text in concepts:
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
        files=[relative_path for relative_path, _, _, _ in concepts],
        concept_count=len(concepts),
    )
