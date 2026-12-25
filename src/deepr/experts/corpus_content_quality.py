"""Content quality and extraction sanity checks for acquired corpus material (#468).

Transport success (HTTP 200 and non-empty bytes) does not establish that an
extracted document contains readable prose. A PDF fetch can yield raw PDF
object/annotation dictionaries (e.g. ``/Type /Annot``, ``/Subtype /Link``,
``endobj``) or corrupted bytes; a web fetch can yield a cookie/JS shell.

Retaining raw PDF object syntax as source prose inflates readable-source counts
and leaks structural noise into study and consultation prompts. This module
classifies extracted text deterministically before retention while keeping any
explicitly retained raw bytes separate from parsed prose.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any

CONTENT_QUALITY_SCHEMA_VERSION = "deepr-corpus-content-quality-v1"

_PDF_OBJECT_MARKERS: tuple[re.Pattern[str], ...] = (
    re.compile(r"%PDF-\d\.\d"),
    re.compile(r"/Type\s*/(?:Annot|Page|Pages|Catalog|Font|XObject)\b"),
    re.compile(r"/Subtype\s*/(?:Link|Widget|Popup|Highlight)\b"),
    re.compile(r"/(?:Rect|Border|Dest|URI|Action|Annots|Contents|MediaBox)\s*(?:\[|<<|/)"),
    re.compile(r"\b\d+\s+\d+\s+obj\b"),
    re.compile(r"\bendobj\b"),
    re.compile(r"\bendstream\b"),
    re.compile(r"\bstartxref\b"),
)

_SENTENCE_RE = re.compile(r"[A-Za-z][^.!?]{15,}[.!?]")
_WORD_RE = re.compile(r"[A-Za-z]{2,}")
_NAV_BOILERPLATE_RE = re.compile(
    r"^(?:skip to (?:main )?content|sign in|log in|register|subscribe|accept (?:all )?cookies|"
    r"privacy policy|terms of (?:use|service)|javascript is (?:required|disabled)|"
    r"enable javascript|loading\.{0,3}|menu|search|close|home|back to top)$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ContentQualityReport:
    """Deterministic assessment of extracted document readability (never truth)."""

    usable: bool
    status: str
    """usable | too_short | too_large | unusable_content"""
    reason: str
    content_type: str
    extraction_representation: str
    """plain_text | raw_pdf_bytes | binary_corrupt | nav_shell"""
    read_depth: str
    """full_text | selected_sections | abstract | metadata | none"""
    coverage_gaps: tuple[str, ...]
    prose_char_count: int
    pdf_marker_hits: int
    detail: str

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["schema_version"] = CONTENT_QUALITY_SCHEMA_VERSION
        payload["coverage_gaps"] = list(self.coverage_gaps)
        return payload


def _count_pdf_markers(text: str) -> int:
    hits = 0
    for pattern in _PDF_OBJECT_MARKERS:
        hits += len(pattern.findall(text))
    return hits


def _control_char_ratio(text: str) -> float:
    if not text:
        return 0.0
    bad = sum(1 for ch in text if ch == "\ufffd" or (ord(ch) < 32 and ch not in ("\n", "\r", "\t")))
    return bad / len(text)


def _prose_metrics(text: str) -> tuple[int, int, float]:
    words = _WORD_RE.findall(text)
    prose_chars = sum(len(w) for w in words)
    ratio = prose_chars / max(len(text), 1)
    return prose_chars, len(words), ratio


def _is_navigation_shell(text: str) -> bool:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) < 5:
        return False
    boilerplate = sum(1 for line in lines if _NAV_BOILERPLATE_RE.match(line))
    sentences = len(_SENTENCE_RE.findall(text))
    return boilerplate >= max(3, len(lines) // 2) and sentences < 2


def assess_acquired_content(
    text: str,
    *,
    content_type: str = "",
    url: str = "",
    min_chars: int = 200,
    max_chars: int = 400_000,
    read_depth: str = "full_text",
) -> ContentQualityReport:
    """Assess whether fetched/extracted text is readable prose rather than PDF objects or shells."""
    normalized = (text or "").strip()
    resolved_type = (content_type or "").strip().lower()
    if not resolved_type and url.lower().endswith(".pdf"):
        resolved_type = "application/pdf"
    if not resolved_type:
        resolved_type = "text/plain"

    pdf_hits = _count_pdf_markers(normalized)
    prose_chars, word_count, prose_ratio = _prose_metrics(normalized)

    if normalized.startswith("%PDF-") or (pdf_hits >= 3 and (prose_ratio < 0.48 or word_count < 80)):
        return ContentQualityReport(
            usable=False,
            status="unusable_content",
            reason="pdf_object_syntax",
            content_type="application/pdf" if "pdf" not in resolved_type else resolved_type,
            extraction_representation="raw_pdf_bytes",
            read_depth="none",
            coverage_gaps=("unextracted_pdf_objects", "no_readable_prose"),
            prose_char_count=prose_chars,
            pdf_marker_hits=pdf_hits,
            detail=(
                f"Extracted body appears to be raw PDF object/link syntax ({pdf_hits} PDF marker(s), "
                f"{word_count} prose word(s)); excluded from readable corpus."
            ),
        )

    if _control_char_ratio(normalized) > 0.02:
        return ContentQualityReport(
            usable=False,
            status="unusable_content",
            reason="binary_or_control_bytes",
            content_type=resolved_type,
            extraction_representation="binary_corrupt",
            read_depth="none",
            coverage_gaps=("binary_or_corrupted_decoding",),
            prose_char_count=prose_chars,
            pdf_marker_hits=pdf_hits,
            detail="Extracted body contains excessive control or replacement bytes; excluded from readable corpus.",
        )

    if len(normalized) < min_chars:
        return ContentQualityReport(
            usable=False,
            status="too_short",
            reason="too_short",
            content_type=resolved_type,
            extraction_representation="plain_text",
            read_depth="none",
            coverage_gaps=("below_minimum_useful_length",),
            prose_char_count=prose_chars,
            pdf_marker_hits=pdf_hits,
            detail=f"{len(normalized)} chars of body; likely a nav shell or error page",
        )

    if len(normalized) > max_chars:
        return ContentQualityReport(
            usable=False,
            status="too_large",
            reason="too_large",
            content_type=resolved_type,
            extraction_representation="plain_text",
            read_depth="none",
            coverage_gaps=("exceeds_maximum_source_chars",),
            prose_char_count=prose_chars,
            pdf_marker_hits=pdf_hits,
            detail=f"{len(normalized)} chars exceeds maximum {max_chars}",
        )

    if _is_navigation_shell(normalized):
        return ContentQualityReport(
            usable=False,
            status="unusable_content",
            reason="navigation_or_link_shell",
            content_type=resolved_type,
            extraction_representation="nav_shell",
            read_depth="none",
            coverage_gaps=("navigation_or_cookie_shell_only",),
            prose_char_count=prose_chars,
            pdf_marker_hits=pdf_hits,
            detail="Extracted body consists primarily of navigation/cookie prompts without article prose.",
        )

    return ContentQualityReport(
        usable=True,
        status="usable",
        reason="ok",
        content_type=resolved_type,
        extraction_representation="plain_text",
        read_depth=read_depth,
        coverage_gaps=(),
        prose_char_count=prose_chars,
        pdf_marker_hits=pdf_hits,
        detail="Readable plain text",
    )
