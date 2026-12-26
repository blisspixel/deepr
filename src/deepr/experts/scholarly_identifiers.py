"""Exact scholarly identifier recognition and work-root grouping (#468).

Identifiers come strictly from explicit user/source declarations or verified
metadata. Never guess a DOI from a paper title, and never collapse distinct
papers into one work root merely because their summaries look similar.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from typing import Any

_DOI_RE = re.compile(r"(?:https?://(?:dx\.)?doi\.org/|doi:\s*)?(10\.\d{4,9}/[^\s\"'<>\]\[,]+)", re.IGNORECASE)
_PMID_RE = re.compile(
    r"(?:\bpmid\s*[:=]\s*|\bext_id\s*:\s*|pubmed\.ncbi\.nlm\.nih\.gov/|europepmc\.org/article/med/)([1-9]\d{0,11})\b",
    re.IGNORECASE,
)
_PMCID_RE = re.compile(r"\b(PMC[1-9]\d{0,11})\b", re.IGNORECASE)
_ARXIV_RE = re.compile(
    r"(?:\barxiv\s*:\s*|arxiv\.org/(?:abs|pdf|html)/)(\d{4}\.\d{4,5})(v\d+)?(?:\.pdf)?\b",
    re.IGNORECASE,
)
_ARXIV_OLD_RE = re.compile(
    r"(?:\barxiv\s*:\s*|arxiv\.org/(?:abs|pdf)/)([a-z-]+/\d{7})(v\d+)?(?:\.pdf)?\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ScholarlyIdentifier:
    """One normalized scholarly identifier extracted from text or URLs."""

    kind: str
    """doi | pmid | pmcid | arxiv"""
    value: str
    base_id: str
    version: str = ""

    @property
    def canonical(self) -> str:
        return f"{self.kind}:{self.value}"

    @property
    def work_key(self) -> str:
        return f"{self.kind}:{self.base_id}"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _clean_doi(raw: str) -> str:
    cleaned = raw.rstrip(".,;:)>").lower()
    if (
        not cleaned
        or ".." in cleaned
        or "\\" in cleaned
        or "?" in cleaned
        or "#" in cleaned
        or any(ord(ch) < 32 for ch in cleaned)
    ):
        return ""
    return cleaned


def extract_scholarly_identifiers(text: str) -> list[ScholarlyIdentifier]:
    """Recognize explicit DOI, PMID, PMCID, and arXiv IDs without title guessing."""
    raw = text or ""
    found: list[ScholarlyIdentifier] = []
    seen: set[str] = set()

    def _add(item: ScholarlyIdentifier) -> None:
        if item.canonical not in seen:
            seen.add(item.canonical)
            found.append(item)

    for match in _DOI_RE.finditer(raw):
        doi = _clean_doi(match.group(1))
        if doi:
            _add(ScholarlyIdentifier(kind="doi", value=doi, base_id=doi))

    for match in _PMID_RE.finditer(raw):
        pmid = match.group(1)
        _add(ScholarlyIdentifier(kind="pmid", value=pmid, base_id=pmid))

    for match in _PMCID_RE.finditer(raw):
        pmcid = match.group(1).upper()
        _add(ScholarlyIdentifier(kind="pmcid", value=pmcid, base_id=pmcid))

    for pattern in (_ARXIV_RE, _ARXIV_OLD_RE):
        for match in pattern.finditer(raw):
            base = match.group(1).lower()
            version = (match.group(2) or "").lower()
            _add(ScholarlyIdentifier(kind="arxiv", value=f"{base}{version}", base_id=base, version=version))

    return found


def canonical_work_root(
    identifiers: Sequence[ScholarlyIdentifier],
    *,
    declared_links: Mapping[str, str] | None = None,
    fallback_url: str = "",
) -> str:
    """Resolve explicit same-work root across preprints and published editions.

    ``declared_links`` maps canonical work keys (e.g. ``arxiv:2212.14787``) to a
    shared root key (e.g. ``doi:10.1371/journal.pcbi.1011465``) derived from
    explicit publisher/registry metadata. Absent an explicit link, distinct
    identifiers remain distinct works.
    """
    links = {str(k).lower(): str(v).lower() for k, v in (declared_links or {}).items()}
    priority = ("doi", "pmcid", "pmid", "arxiv")
    candidates = sorted(identifiers, key=lambda item: priority.index(item.kind) if item.kind in priority else 99)
    for item in candidates:
        for key in (item.canonical.lower(), item.work_key.lower()):
            if links.get(key):
                return f"work:{links[key]}"
    if candidates:
        return f"work:{candidates[0].work_key.lower()}"
    if fallback_url.strip():
        return f"url:{fallback_url.strip()}"
    return "work:unknown"


def _prefixed_field(item: Mapping[str, Any], key: str, prefix: str) -> str:
    raw = str(item.get(key) or "").strip()
    if not raw:
        return ""
    lowered = raw.lower()
    if lowered.startswith(f"{prefix}:") or lowered.startswith("http"):
        return raw
    return f"{prefix}:{raw}"


def summarize_work_editions(
    items: Sequence[Mapping[str, Any]],
    *,
    declared_links: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Count distinct work roots separately from document/edition rows."""
    groups: dict[str, list[str]] = {}
    unknown_count = 0
    for idx, item in enumerate(items):
        text_hint = " ".join(
            part
            for part in (
                str(item.get("url") or ""),
                str(item.get("final_url") or ""),
                str(item.get("title") or ""),
                _prefixed_field(item, "doi", "doi"),
                _prefixed_field(item, "pmid", "pmid"),
                _prefixed_field(item, "pmcid", "pmcid"),
                _prefixed_field(item, "arxiv_id", "arxiv"),
                str(item.get("sha256") or ""),
            )
            if part
        )
        ids = extract_scholarly_identifiers(text_hint)
        if not ids:
            unknown_count += 1
            label = str(item.get("sha256") or item.get("url") or f"item-{idx}")
            root = f"unlinked:{label}"
        else:
            root = canonical_work_root(ids, declared_links=declared_links, fallback_url=str(item.get("url") or ""))
            label = str(item.get("url") or item.get("sha256") or ids[0].canonical)
        groups.setdefault(root, []).append(label)

    duplicate_groups = {root: entries for root, entries in sorted(groups.items()) if len(entries) > 1}
    return {
        "total_items": len(items),
        "distinct_work_roots": len(groups),
        "unknown_work_root_count": unknown_count,
        "same_work_edition_groups": duplicate_groups,
        "dedup_collapsed_count": max(0, len(items) - len(groups)),
    }
