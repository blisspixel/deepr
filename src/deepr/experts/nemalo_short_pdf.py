"""Strict structural gate for small, explicit PDF source quotations.

This is not a native replay proof or authority grant. Native reference replay
still occurs in Nemalo; captured JSON remains unverified in the handoff.
"""

from __future__ import annotations

import base64
import json
import re
from collections.abc import Mapping
from typing import Any

_SHA = re.compile(r"[0-9a-f]{64}\Z")
_ASSET = re.compile(r"sha256:[0-9a-f]{64}\Z")
_LIBRARY = re.compile(r"library:[0-9a-f]{32}\Z")
_PDF_EXTRACTORS = {
    "pdf-text/1": "nemalo.pdf.text/1",
    "pdf-layout/1": "nemalo.pdf.layout/1",
}


def _matches(pattern: re.Pattern[str], value: object) -> bool:
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def _bound_reference(evidence: Mapping[str, Any], metadata: Mapping[str, Any]) -> bool:
    # Compare the canonical token projection, never synthesize/substitute a
    # caller's reference or claim its retrieval digest has been revalidated.
    expected = {
        "schema_version": 2,
        "asset_id": metadata.get("asset_id"),
        "library_id": metadata.get("library_id"),
        "holding_sha256": metadata.get("holding_sha256"),
        "metadata_sha256": evidence.get("metadata_sha256"),
        "extractor": evidence.get("extractor"),
        "representation_id": evidence.get("representation_id"),
        "retrieval_sha256": evidence.get("retrieval_sha256"),
    }
    if not (
        _matches(_ASSET, expected["asset_id"])
        and _matches(_LIBRARY, expected["library_id"])
        and _matches(_ASSET, expected["representation_id"])
        and all(_matches(_SHA, expected[k]) for k in ("holding_sha256", "metadata_sha256", "retrieval_sha256"))
    ):
        return False
    canonical = json.dumps(expected, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    token = "nemaloevidence2:" + base64.urlsafe_b64encode(canonical).decode("ascii").rstrip("=")
    return evidence.get("reference") == token


def _bound_locator(
    payload: Mapping[str, Any], evidence: Mapping[str, Any], metadata: Mapping[str, Any], quote: str
) -> bool:
    locator = evidence.get("locator")
    outer = payload.get("locator")
    if not isinstance(locator, Mapping) or not isinstance(outer, Mapping):
        return False
    if any(
        type(item.get(k)) is not int for item in (locator, outer) for k in ("schema_version", "unit", "start", "end")
    ):
        return False
    unit, start, end = locator["unit"], locator["start"], locator["end"]
    return (
        locator == outer
        and locator["schema_version"] == 1
        and 0 <= unit <= 9999
        and 0 <= start < end <= 8 * 1024 * 1024
        and end - start == len(quote.encode("utf-8"))
        and locator.get("offset_unit") == "utf8_bytes"
        and locator.get("asset_id") == payload.get("asset_id") == metadata.get("asset_id")
        and locator.get("extractor") == payload.get("extractor") == evidence.get("extractor")
        and locator.get("representation_id") == payload.get("representation_id") == evidence.get("representation_id")
        and set(locator)
        <= {
            "schema_version",
            "asset_id",
            "extractor",
            "representation_id",
            "unit",
            "start",
            "end",
            "offset_unit",
            "page_label",
        }
    )


def _bound_selection(evidence: Mapping[str, Any], quote: str) -> bool:
    selection = evidence.get("selection")
    if not isinstance(selection, Mapping):
        return False
    locator = evidence["locator"]
    unit, offset, limit = selection.get("unit", 0), selection.get("text_offset", 0), selection.get("max_bytes")
    return (
        set(selection) <= {"representation", "unit", "text_offset", "max_bytes"}
        and selection.get("representation") == evidence.get("representation")
        and type(unit) is int
        and unit == locator["unit"]
        and type(offset) is int
        and offset == locator["start"]
        and type(limit) is int
        and 4 <= limit <= 65536
        and len(quote.encode("utf-8")) <= limit
    )


def _complete_range(payload: Mapping[str, Any], evidence: Mapping[str, Any]) -> bool:
    coverage = evidence.get("coverage")
    if not isinstance(coverage, Mapping):
        return False
    extract = coverage.get("extraction")
    units = coverage.get("returned_units")
    if not isinstance(extract, Mapping) or type(units) is not list:
        return False
    return (
        coverage.get("scope") == "single_returned_range"
        and len(units) == 1
        and type(units[0]) is int
        and units[0] == evidence["locator"]["unit"]
        and coverage.get("gaps") == []
        and coverage.get("unsupported_units") == []
        and payload.get("gaps", []) == []
        and payload.get("unsupported_units", []) == []
        and payload.get("coverage") == extract
        and extract.get("text") == "complete_selected_range"
        and extract.get("known_gaps", []) == []
        and payload.get("end_of_unit") is True
        and coverage.get("end_of_unit") is True
        and type(payload.get("end_of_source")) is bool
        and coverage.get("end_of_source") is payload.get("end_of_source")
        and type(payload.get("continuation", "")) is str
        and coverage.get("has_continuation") is bool(payload.get("continuation"))
        and bool(payload.get("continuation")) is (not payload["end_of_source"])
        and not any(key in payload for key in ("ranges", "resource", "audio", "audio_range", "mp4_audio", "breaks"))
    )


def allows_short_pdf_quote(payload: Mapping[str, Any], evidence: Mapping[str, Any], quote: str) -> bool:
    """Allow a short complete PDF range, not generic acquired prose."""
    metadata = evidence.get("metadata")
    rep = evidence.get("representation")
    if not isinstance(metadata, Mapping) or not isinstance(rep, str):
        return False
    return (
        0 < len(quote.strip()) < 20
        and payload.get("status") == "complete_range"
        and evidence.get("kind") == "source_text"
        and metadata.get("format") == "pdf"
        and rep in _PDF_EXTRACTORS
        and _PDF_EXTRACTORS[rep] == evidence.get("extractor")
        and rep == payload.get("representation")
        and quote == payload.get("text") == evidence.get("quotation")
        and _bound_locator(payload, evidence, metadata, quote)
        and _bound_selection(evidence, quote)
        and _complete_range(payload, evidence)
        and _bound_reference(evidence, metadata)
    )
