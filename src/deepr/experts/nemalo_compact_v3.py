"""Opt-in, compact Nemalo V3 PDF specimen validation and replay planning.

No acquisition, subprocess, corpus write, network, authority grant or legacy
upgrade. Structural match is not authenticated native replay or byte proof.
Existing nemalo_handoff V1/V2 retention remains unchanged.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import PurePath
from typing import Any, cast

MAX_ENVELOPE = (1 << 20) + 4096
MAX_QUOTE = 65536
MAX_OFFSET = 8 << 20
REP = "pdf-text/1"
EXTRACTOR = "nemalo.pdf.text/1"
PREFIX = "nemaloevidence3:"
HASH = re.compile(r"[0-9a-f]{64}\Z")
ASSET = re.compile(r"sha256:[0-9a-f]{64}\Z")
LIBRARY = re.compile(r"library:[0-9a-f]{32}\Z")
B64 = re.compile(r"[A-Za-z0-9_-]+\Z")
TOKEN_FIELDS = (
    "schema_version",
    "asset_id",
    "library_id",
    "holding_sha256",
    "metadata_sha256",
    "extractor",
    "representation_id",
    "retrieval_sha256",
)
META_FIELDS = {
    "schema",
    "library_id",
    "asset_id",
    "holding_sha256",
    "format",
    "recorded_bytes",
    "recorded_status",
    "byte_status",
    "titles",
    "languages",
    "identities_recorded",
    "identifiers_omitted",
    "identities",
    "sources",
    "recordings",
    "user_declarations",
}
DATA_REQUIRED = {
    "schema_version",
    "status",
    "asset_id",
    "catalog_id",
    "extractor",
    "representation_id",
    "text",
    "locator",
    "end_of_unit",
    "end_of_source",
    "limitations",
    "representation",
    "coverage",
    "evidence",
}
DATA_OPTIONAL = {"library", "source_path", "units", "continuation", "gaps", "unsupported_units"}
EV_REQUIRED = {
    "schema",
    "kind",
    "metadata",
    "metadata_sha256",
    "extractor",
    "representation",
    "representation_id",
    "selection",
    "quotation",
    "locator",
    "retrieval_sha256",
    "reference",
    "coverage",
    "limitations",
}
COV_REQUIRED = {
    "scope",
    "returned_units",
    "unsupported_units",
    "gaps",
    "extraction",
    "has_continuation",
    "end_of_unit",
    "end_of_source",
}
LOC_REQUIRED = {
    "schema_version",
    "asset_id",
    "extractor",
    "representation_id",
    "unit",
    "start",
    "end",
}
UNIT_REQUIRED = {"index", "kind", "package", "member", "linear", "text_bytes", "extraction"}
UNIT_OPTIONAL = {"page_label"}
SOURCE_OPTIONAL = {"source_id", "source_file", "declared_rights", "declared_licenses"}


class CompactV3Error(ValueError):
    """Unsupported, inconsistent or malformed compact source specimen."""


def _need(condition: bool, reason: str) -> None:
    if not condition:
        raise CompactV3Error(reason)


def _pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        _need(key not in out, "duplicate_json_key")
        out[key] = value
    return out


def _nonfinite(_: str) -> Any:
    raise CompactV3Error("nonfinite_json")


def _json(raw: bytes) -> Any:
    try:
        return json.loads(raw.decode("utf-8", "strict"), object_pairs_hook=_pairs, parse_constant=_nonfinite)
    except (UnicodeError, ValueError, RecursionError) as exc:
        if isinstance(exc, CompactV3Error):
            raise
        raise CompactV3Error("invalid_json") from exc


def _stable(value: Any) -> bytes:
    # Local comparison only. NEVER substitute for Nemalo's Go retrieval digest.
    try:
        return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode(
            "utf-8"
        )
    except (ValueError, TypeError, UnicodeError, RecursionError) as exc:
        raise CompactV3Error("invalid_comparison_value") from exc


def _obj(value: Any, required: set[str], optional: set[str], reason: str) -> dict[str, Any]:
    _need(type(value) is dict and required <= set(value) <= required | optional, reason)
    return cast(dict[str, Any], value)


def _int(value: Any, lo: int, hi: int, reason: str) -> int:
    _need(type(value) is int and lo <= value <= hi, reason)
    return cast(int, value)


def _string(value: Any, cap: int, reason: str, *, empty: bool = False) -> str:
    _need(type(value) is str and (empty or bool(value)), reason)
    checked = cast(str, value)
    try:
        data = checked.encode("utf-8", "strict")
    except UnicodeError as exc:
        raise CompactV3Error(reason) from exc
    _need(len(data) <= cap, reason)
    return checked


def _match(value: Any, regex: re.Pattern[str], reason: str) -> str:
    _need(type(value) is str and regex.fullmatch(value) is not None, reason)
    return cast(str, value)


def _note(value: Any, cap: int, reason: str, *, empty: bool = False) -> str:
    checked = _string(value, cap, reason, empty=empty)
    _need(not any(c in checked for c in ("\x00", "\r", "\n")), reason)
    return checked


def _declared_list(value: Any, reason: str, *, required: bool = False) -> None:
    _need(type(value) is list and len(value) <= 32 and (not required or bool(value)), reason)
    for item in value:
        _note(item, 2000, reason)


def _pdf_metadata(m: dict[str, Any]) -> None:
    # Go identitiesFrom is EPUB-only; the first compact-PDF slice excludes
    # any optional source identities and audio relationship declarations.
    _need(
        m["identities_recorded"] is False
        and type(m["identifiers_omitted"]) is int
        and m["identifiers_omitted"] == 0
        and m["identities"] is None,
        "unsupported_pdf_metadata_identities",
    )
    _declared_list(m["titles"], "invalid_metadata_titles")
    _declared_list(m["languages"], "invalid_metadata_languages")
    _need(m["recordings"] == [] and m["user_declarations"] == [], "unsupported_pdf_metadata_relationships")
    _need(type(m["sources"]) is list and 1 <= len(m["sources"]) <= 1024, "invalid_metadata_sources")
    for source in m["sources"]:
        row = _obj(source, {"kind"}, SOURCE_OPTIONAL, "unsupported_pdf_metadata_source_fields")
        _need(row["kind"] in ("file", "packet", "archive_member"), "invalid_metadata_source_kind")
        for key in ("source_id", "source_file"):
            if key in row:
                _note(row[key], 1000, "invalid_metadata_source_token")
        for key in ("declared_rights", "declared_licenses"):
            if key in row:
                _declared_list(row[key], "invalid_metadata_source_declarations", required=True)


def _strings(value: Any, reason: str) -> None:
    _need(type(value) is list and len(value) <= 1024, reason)
    for item in value:
        _string(item, 16384, reason, empty=True)


@dataclass(frozen=True)
class CompactSelection:
    representation: str
    max_bytes: int
    units: str
    unit: int | None  # Go omitempty: None means original key omitted, effective zero.
    text_offset: int | None

    @property
    def effective_unit(self) -> int:
        return self.unit or 0

    @property
    def effective_offset(self) -> int:
        return self.text_offset or 0

    def original(self) -> dict[str, Any]:
        out: dict[str, Any] = {"representation": self.representation}
        if self.unit is not None:
            out["unit"] = self.unit
        if self.text_offset is not None:
            out["text_offset"] = self.text_offset
        out["max_bytes"] = self.max_bytes
        out["units"] = self.units
        return out


@dataclass(frozen=True)
class CompactV3Specimen:
    """Ephemeral untrusted shape, not a corpus receipt or authority token."""

    reference: str
    asset_id: str
    library_id: str
    holding_sha256: str
    metadata_sha256: str
    representation_id: str
    retrieval_sha256: str
    selection: CompactSelection
    start: int
    end: int
    exact_locator_json: bytes
    exact_coverage_json: bytes
    quotation: str
    delivered_sha256: str
    comparable_sha256: str
    status: str
    byte_status: str = "not_revalidated"

    @property
    def reference_version(self) -> int:
        return 3


def _reference(value: Any) -> dict[str, Any]:
    s = _string(value, 2048, "invalid_reference")
    _need(s.startswith(PREFIX), "invalid_reference")
    tail = _match(s[len(PREFIX) :], B64, "invalid_reference_encoding")
    try:
        raw = base64.b64decode(tail + "=" * (-len(tail) % 4), altchars=b"-_", validate=True)
    except (ValueError, binascii.Error) as exc:
        raise CompactV3Error("invalid_reference_encoding") from exc
    _need(base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=") == tail, "noncanonical_reference_encoding")
    ref = _obj(_json(raw), set(TOKEN_FIELDS), set(), "invalid_reference_fields")
    _int(ref["schema_version"], 3, 3, "reference_version_mismatch")
    for key, pattern in (
        ("asset_id", ASSET),
        ("library_id", LIBRARY),
        ("representation_id", ASSET),
        ("holding_sha256", HASH),
        ("metadata_sha256", HASH),
        ("retrieval_sha256", HASH),
    ):
        _match(ref[key], pattern, "invalid_reference_identity")
    _need(ref["extractor"] == EXTRACTOR, "unsupported_extractor")
    # Fixed native Go struct order and strictly validated ASCII scalar fields;
    # no arbitrary JSON canonicalization or synthesis of a new reference.
    canonical = json.dumps({k: ref[k] for k in TOKEN_FIELDS}, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    _need(raw == canonical, "noncanonical_reference_json")
    return ref


def _selection(raw: Any) -> CompactSelection:
    s = _obj(raw, {"representation", "max_bytes", "units"}, {"unit", "text_offset"}, "unsupported_extended_selection")
    _need(s["representation"] == REP and s["units"] in ("selected", "none"), "unsupported_extended_selection")
    cap = _int(s["max_bytes"], 4, MAX_QUOTE, "invalid_selection_bound")
    # Present zero is not an original native serialized selection (omitempty).
    unit = _int(s["unit"], 1, 9999, "invalid_selection_unit") if "unit" in s else None
    off = _int(s["text_offset"], 1, MAX_OFFSET, "invalid_selection_offset") if "text_offset" in s else None
    return CompactSelection(REP, cap, s["units"], unit, off)


def parse_compact_v3_specimen(raw: bytes) -> CompactV3Specimen:
    """Only compact single PDF text range; no trust upgrades or writes."""
    _need(type(raw) is bytes and 0 < len(raw) <= MAX_ENVELOPE, "envelope_size")
    outer = _obj(_json(raw), {"schema_version", "command", "action", "status", "data"}, set(), "invalid_cli_envelope")
    _int(outer["schema_version"], 1, 1, "invalid_cli_version")
    _need(
        outer["command"] == "content" and outer["action"] == "read" and outer["status"] == "ok",
        "non_success_cli_result",
    )
    d = _obj(outer["data"], DATA_REQUIRED, DATA_OPTIONAL, "unsupported_result_fields")
    _int(d["schema_version"], 1, 1, "invalid_result_version")
    _need(d["status"] in ("complete_range", "partial_range"), "non_success_range")
    e = _obj(d["evidence"], EV_REQUIRED, set(), "unsupported_evidence_fields")
    _need(e["schema"] == "nemalo-evidence/1" and e["kind"] == "source_text", "unsupported_evidence_kind")
    ref = _reference(e["reference"])
    selection = _selection(e["selection"])
    m = _obj(e["metadata"], META_FIELDS, set(), "unsupported_metadata_fields")
    _need(
        m["schema"] == "holding-metadata/1" and m["format"] == "pdf" and m["recorded_status"] == "checked",
        "metadata_not_checked_pdf",
    )
    _need(m["byte_status"] == "not_revalidated", "unexpected_metadata_byte_status")
    _int(m["recorded_bytes"], 1, 256 << 20, "invalid_recorded_bytes")
    _pdf_metadata(m)
    for key in ("asset_id", "library_id", "holding_sha256"):
        _need(m[key] == ref[key], "reference_metadata_identity_mismatch")
    _need(
        d["asset_id"] == ref["asset_id"] and d["catalog_id"] == ref["library_id"], "reference_result_identity_mismatch"
    )
    for key in ("metadata_sha256", "retrieval_sha256", "extractor", "representation_id"):
        _need(e[key] == ref[key], "reference_evidence_identity_mismatch")
    _need(
        d["extractor"] == EXTRACTOR
        and d["representation_id"] == ref["representation_id"]
        and d["representation"] == e["representation"] == REP,
        "representation_mismatch",
    )
    loc = _obj(e["locator"], LOC_REQUIRED, {"offset_unit", "page_label"}, "unsupported_locator_fields")
    _need(d["locator"] == loc and _stable(d["locator"]) == _stable(loc), "locator_mismatch")
    _int(loc["schema_version"], 1, 1, "invalid_locator_version")
    _need(
        loc["asset_id"] == ref["asset_id"]
        and loc["extractor"] == EXTRACTOR
        and loc["representation_id"] == ref["representation_id"],
        "locator_identity_mismatch",
    )
    _need(loc.get("offset_unit", "utf8_bytes") == "utf8_bytes", "unsupported_locator_offset_unit")
    _need(_int(loc["unit"], 0, 9999, "invalid_locator_unit") == selection.effective_unit, "selection_unit_mismatch")
    start = _int(loc["start"], 0, MAX_OFFSET, "invalid_locator_start")
    end = _int(loc["end"], 1, MAX_OFFSET, "invalid_locator_end")
    _need(
        start == selection.effective_offset and start < end and end - start <= selection.max_bytes,
        "selection_range_mismatch",
    )
    if "page_label" in loc:
        _note(loc["page_label"], 1024, "invalid_printed_label")
    quote = _string(e["quotation"], MAX_QUOTE, "invalid_quotation")
    _need(quote == d["text"] and type(d["text"]) is str and bool(quote.strip()), "quotation_mismatch")
    qbytes = quote.encode("utf-8")
    _need(len(qbytes) == end - start, "quotation_range_length_mismatch")
    cov = _obj(e["coverage"], COV_REQUIRED, set(), "unsupported_coverage_fields")
    _need(
        cov["scope"] == "single_returned_range"
        and _stable(cov["returned_units"]) == _stable([selection.effective_unit]),
        "coverage_units_mismatch",
    )
    _need(
        cov["unsupported_units"] == []
        and cov["gaps"] == []
        and d.get("unsupported_units", []) == []
        and d.get("gaps", []) == [],
        "unsupported_gaps",
    )
    extraction = _obj(
        cov["extraction"],
        {"text", "known_gaps", "referenced_outside_range", "unknown"},
        set(),
        "unsupported_extraction_fields",
    )
    _need(_stable(d["coverage"]) == _stable(extraction), "coverage_extraction_mismatch")
    _need(
        extraction["known_gaps"] == [] and extraction["referenced_outside_range"] == [], "unsupported_extraction_gaps"
    )
    _need(
        extraction["unknown"] == ["Column reading order, layout, and text inside images are not established."],
        "unsupported_extraction_unknown",
    )
    for key in ("end_of_unit", "end_of_source"):
        _need(type(d[key]) is bool and type(cov[key]) is bool and d[key] == cov[key], "coverage_end_mismatch")
    _need(d["end_of_unit"] == (d["status"] == "complete_range"), "range_status_mismatch")
    _need(not d["end_of_source"] or d["end_of_unit"], "source_end_without_unit_end")
    _need(
        extraction["text"] == ("complete_selected_range" if d["end_of_unit"] else "bounded_selected_range"),
        "coverage_text_mismatch",
    )
    continuation = d.get("continuation", "")
    _string(continuation, 2048, "invalid_continuation", empty=True)
    _need(not continuation or B64.fullmatch(continuation) is not None, "invalid_continuation")
    _need(
        type(cov["has_continuation"]) is bool
        and cov["has_continuation"] == bool(continuation)
        and bool(continuation) == (not d["end_of_source"]),
        "coverage_continuation_mismatch",
    )
    if selection.units == "selected":
        _need(type(d.get("units")) is list and len(d["units"]) == 1, "selected_inventory_mismatch")
        unit_raw = d["units"][0]
        # A positive known_gaps can be outside a partial range, but this first
        # lane intentionally accepts only gap-free selected inventory. Go omits
        # zero known_gaps. The PDF emitter doesn't supply language/direction/parts.
        if type(unit_raw) is dict and "known_gaps" in unit_raw:
            raise CompactV3Error("unsupported_selected_unit_gaps")
        u = _obj(unit_raw, UNIT_REQUIRED, UNIT_OPTIONAL, "unsupported_unit_fields")
        _need(
            _int(u["index"], 0, 9999, "invalid_inventory_unit") == selection.effective_unit
            and u["kind"] == "pdf_page"
            and u["extraction"] == "supported_text"
            and u["package"] == ""
            and u["member"] == ""
            and u["linear"] == "yes",
            "selected_inventory_mismatch",
        )
        if "page_label" in u:
            _note(u["page_label"], 1024, "invalid_printed_label")
        text_bytes = _int(u["text_bytes"], 1, MAX_OFFSET, "invalid_unit_byte_count")
        _need(
            end <= text_bytes
            and (end == text_bytes) == d["end_of_unit"]
            and u.get("page_label") == loc.get("page_label"),
            "selected_inventory_range_mismatch",
        )
    else:
        _need(d.get("units", []) == [], "none_inventory_mismatch")
    for key in ("library", "source_path"):
        if key in d:
            _string(d[key], 4096, "invalid_local_path_field", empty=True)
    _strings(d["limitations"], "invalid_result_limitations")
    _strings(e["limitations"], "invalid_evidence_limitations")
    # Stable equality of every bounded native evidence/result field except host
    # paths (never returned or retained). This hash is NOT the native retrieval SHA.
    comparable = {"result": {k: v for k, v in d.items() if k not in {"library", "source_path"}}}
    return CompactV3Specimen(
        reference=e["reference"],
        asset_id=ref["asset_id"],
        library_id=ref["library_id"],
        holding_sha256=ref["holding_sha256"],
        metadata_sha256=ref["metadata_sha256"],
        representation_id=ref["representation_id"],
        retrieval_sha256=ref["retrieval_sha256"],
        selection=selection,
        start=start,
        end=end,
        exact_locator_json=_stable(loc),
        exact_coverage_json=_stable(cov),
        quotation=quote,
        delivered_sha256=hashlib.sha256(qbytes).hexdigest(),
        comparable_sha256=hashlib.sha256(_stable(comparable)).hexdigest(),
        status=d["status"],
    )


def plan_compact_v3_replay(
    specimen: CompactV3Specimen,
    *,
    executable: str,
    managed_library: str,
    expected_asset_id: str,
    expected_library_id: str,
    expected_holding_sha256: str,
    expected_reference: str,
    expected_selection: CompactSelection,
) -> tuple[str, ...]:
    """Pure argv only; caller independently verifies executable/root and authority."""
    _need(type(specimen) is CompactV3Specimen and specimen.byte_status == "not_revalidated", "invalid_specimen")
    _need(
        type(specimen.selection) is CompactSelection
        and _selection(specimen.selection.original()) == specimen.selection,
        "invalid_specimen_selection",
    )
    ref = _reference(specimen.reference)
    _need(
        all(
            getattr(specimen, key) == ref[key]
            for key in (
                "asset_id",
                "library_id",
                "holding_sha256",
                "metadata_sha256",
                "representation_id",
                "retrieval_sha256",
            )
        ),
        "invalid_specimen_identity",
    )
    _need(
        (specimen.asset_id, specimen.library_id, specimen.holding_sha256, specimen.reference, specimen.selection)
        == (expected_asset_id, expected_library_id, expected_holding_sha256, expected_reference, expected_selection),
        "operator_selection_mismatch",
    )
    for p in (executable, managed_library):
        _string(p, 4096, "invalid_operator_path")
        path = PurePath(p)
        _need(
            path.is_absolute()
            and str(path) == p
            and ".." not in path.parts
            and not any(ord(c) < 32 or ord(c) == 127 for c in p),
            "invalid_operator_path",
        )
    # PurePath canonical syntax is not a filesystem symlink/identity check.
    s = specimen.selection
    return (
        executable,
        "content",
        "read",
        managed_library,
        "--root",
        managed_library,
        "--asset",
        specimen.asset_id,
        "--representation",
        REP,
        "--unit",
        str(s.effective_unit),
        "--text-offset",
        str(s.effective_offset),
        "--max-bytes",
        str(s.max_bytes),
        "--units",
        s.units,
        "--evidence-reference",
        specimen.reference,
        "--evidence",
        "--json",
    )


def compare_compact_v3_replay(specimen: CompactV3Specimen, raw_replay: bytes) -> CompactV3Specimen:
    """Return equal untrusted specimen; caller must separately prove actual native replay."""
    second = parse_compact_v3_specimen(raw_replay)
    _need(type(specimen) is CompactV3Specimen and specimen == second, "replay_specimen_mismatch")
    return second
