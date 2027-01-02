"""Optional Nemalo (nemaloevidence2) bounded evidence handoff (#478).

Consumes exact read-only ``nemalo content read --evidence --json`` envelopes or
runs the explicitly requested read-only CLI command over fixed argv lists
(``shell=False``). Never duplicates Nemalo's extractors or libraries, never
copies full books or private library manifests, preserves work-root uniqueness
so repeated excerpts from one work are never miscounted as independent studies,
and keeps journal-only ``byte_status: "not_revalidated"`` states honest.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from deepr.experts.corpus_content_quality import assess_acquired_content
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.nemalo_short_pdf import allows_short_pdf_quote
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.scholarly_identifiers import extract_scholarly_identifiers
from deepr.security.output_safety import sanitize_host_facing_payload
from deepr.utils.atomic_io import atomic_write_json

NEMALO_EVIDENCE_SCHEMA = "nemalo-evidence/1"
NEMALO_HANDOFF_RECEIPT_SCHEMA_VERSION = "deepr-nemalo-handoff-v1"
MAX_NEMALO_QUOTATION_BYTES = 65_536
_ASSET_ID_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_SUPPORTED_READ_STATUSES = frozenset({"complete_range", "partial_range", "ok", ""})
_PROVENANCE_MODES = frozenset({"from_json", "live_read", "live_replay"})
_DEFAULT_NEMALO_TIMEOUT_S = 30.0
_UNSET_UNIT: Any = object()


class NemaloHandoffError(ValueError):
    """Refused or invalid Nemalo evidence envelope (retains zero bytes)."""

    def __init__(self, message: str, *, reason: str = "invalid_nemalo_evidence", stale_binding: str = "") -> None:
        super().__init__(message)
        self.reason = reason
        self.stale_binding = stale_binding


@dataclass(frozen=True)
class ParsedNemaloEvidence:
    """Validated bounded excerpt and provenance metadata from nemalo-evidence/1."""

    asset_id: str
    library_id: str
    work_root: str
    title: str
    format: str
    extractor: str
    representation: str
    representation_id: str
    reference: str
    retrieval_sha256: str
    delivered_sha256: str
    metadata_sha256: str
    locator: dict[str, Any]
    selection: dict[str, Any]
    quotation: str
    byte_status: str
    gaps: tuple[dict[str, Any], ...]
    unsupported_units: tuple[int, ...]
    declared_rights: tuple[str, ...]
    declared_licenses: tuple[str, ...]
    edition: str
    read_depth: str
    same_work_dedup_key: str

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["gaps"] = list(self.gaps)
        payload["unsupported_units"] = list(self.unsupported_units)
        payload["declared_rights"] = list(self.declared_rights)
        payload["declared_licenses"] = list(self.declared_licenses)
        return payload


def _identity_pair(identity: Mapping[str, Any]) -> tuple[str, str]:
    raw_scheme = str(identity.get("scheme") or identity.get("type") or "").strip().lower()
    raw_val = str(identity.get("value") or "").strip()
    if raw_scheme and raw_val:
        return raw_scheme, raw_val
    raw_id = str(identity.get("id") or "").strip()
    if ":" in raw_id:
        prefix, rest = raw_id.split(":", 1)
        return prefix.strip().lower(), rest.strip()
    return raw_scheme, raw_id


def _derive_work_root(metadata: Mapping[str, Any], locator: Mapping[str, Any], asset_id: str) -> str:
    """Resolve one canonical work root from declared IDs without guessing similarity."""
    for identity in metadata.get("identities") or ():
        if not isinstance(identity, Mapping):
            continue
        scheme, val = _identity_pair(identity)
        if val:
            ids = extract_scholarly_identifiers(f"{scheme}:{val}" if scheme else val)
            if ids:
                return ids[0].work_key
            if scheme in {"isbn", "isbn13", "isbn10", "doi", "arxiv", "pmid", "pmcid"}:
                return f"{scheme}:{val.lower()}"
    work_decl = str(metadata.get("work_id") or "").strip()
    if work_decl:
        return work_decl
    resolved_asset = str(metadata.get("asset_id") or locator.get("asset_id") or asset_id).strip()
    return resolved_asset


def _extract_rights_and_edition(metadata: Mapping[str, Any]) -> tuple[tuple[str, ...], tuple[str, ...], str]:
    rights: list[str] = []
    licenses: list[str] = []
    for src in metadata.get("sources") or ():
        if not isinstance(src, Mapping):
            continue
        for item in src.get("declared_rights") or ():
            val = str(item or "").strip()
            if val and val not in rights:
                rights.append(val)
        for item in src.get("declared_licenses") or ():
            val = str(item or "").strip()
            if val and val not in licenses:
                licenses.append(val)
    edition = str(metadata.get("edition") or "").strip()
    return tuple(rights), tuple(licenses), edition


def _validate_locator(locator: Mapping[str, Any], *, expected_asset_id: str) -> dict[str, Any]:
    loc_asset = str(locator.get("asset_id") or "").strip()
    if not loc_asset or not _ASSET_ID_RE.match(loc_asset):
        raise NemaloHandoffError("Nemalo evidence locator missing valid asset_id", reason="invalid_locator")
    if loc_asset != expected_asset_id:
        raise NemaloHandoffError(
            "Nemalo evidence locator asset_id disagrees with holding asset_id",
            reason="asset_mismatch",
        )
    unit = locator.get("unit")
    start = locator.get("start")
    end = locator.get("end")
    if isinstance(unit, bool) or not isinstance(unit, int) or unit < 0:
        raise NemaloHandoffError("Nemalo locator must declare a non-negative integer unit", reason="invalid_locator")
    if start is not None or end is not None:
        if not isinstance(start, int) or not isinstance(end, int) or start < 0 or end < start:
            raise NemaloHandoffError("Nemalo locator byte range [start, end) is invalid", reason="invalid_locator")
    return {
        "schema_version": int(locator.get("schema_version") or 1),
        "asset_id": loc_asset,
        "unit": unit,
        "start": start,
        "end": end,
        "offset_unit": str(locator.get("offset_unit") or "utf8_bytes"),
        "page_label": str(locator.get("page_label") or ""),
        "member": str(locator.get("member") or ""),
    }


def _unwrap_cli_envelope(payload: Mapping[str, Any]) -> Mapping[str, Any]:
    outer_status = str(payload.get("status") or "").strip().lower()
    if outer_status == "ok" and isinstance(payload.get("data"), Mapping):
        inner = payload["data"]
        if any(key in inner for key in ("evidence", "status", "schema", "stale_binding")):
            return inner
    return payload


def _check_outer_result_status(payload: Mapping[str, Any]) -> Mapping[str, Any]:
    status = str(payload.get("status") or "").strip().lower()
    if status == "stale_reference":
        binding = str(payload.get("stale_binding") or "unknown")
        raise NemaloHandoffError(
            f"Nemalo returned stale_reference (stale_binding={binding}); zero quotation retained",
            reason="stale_reference",
            stale_binding=binding,
        )
    if status not in _SUPPORTED_READ_STATUSES:
        raise NemaloHandoffError(
            f"Nemalo read returned non-success status {status!r}; zero quotation retained",
            reason=status or "failed_read",
        )
    raw_ev = payload.get("evidence")
    if isinstance(raw_ev, Mapping):
        return raw_ev
    if payload.get("schema") == NEMALO_EVIDENCE_SCHEMA:
        return payload
    raise NemaloHandoffError(
        "Payload contains neither an 'evidence' envelope nor nemalo-evidence/1 fields", reason="missing_evidence"
    )


def _validate_reference_token(ref: str, *, allow_v1_reference: bool = False) -> str:
    cleaned = str(ref or "").strip()
    if not cleaned:
        raise NemaloHandoffError("Nemalo evidence missing portable evidence reference", reason="missing_reference")
    if cleaned.startswith("nemaloevidence2:"):
        return cleaned
    if cleaned.startswith("nemaloevidence1:"):
        if not allow_v1_reference:
            raise NemaloHandoffError(
                "Legacy nemaloevidence1: reference is path-bound and rejected by default; replay with nemaloevidence2:",
                reason="legacy_reference_refused",
            )
        return cleaned
    raise NemaloHandoffError(
        "Unsupported Nemalo reference prefix; expected nemaloevidence2:", reason="invalid_reference"
    )


def parse_nemalo_evidence_payload(
    payload: Mapping[str, Any],
    *,
    allow_v1_reference: bool = False,
    byte_revalidated: bool = True,
) -> ParsedNemaloEvidence:
    """Strictly validate one ``nemalo content read --evidence --json`` payload."""
    if not isinstance(payload, Mapping):
        raise NemaloHandoffError("Nemalo payload must be a JSON object")

    payload = _unwrap_cli_envelope(payload)
    evidence = _check_outer_result_status(payload)
    if str(evidence.get("schema") or "") != NEMALO_EVIDENCE_SCHEMA:
        raise NemaloHandoffError(
            f"Unsupported Nemalo evidence schema {evidence.get('schema')!r}; expected {NEMALO_EVIDENCE_SCHEMA!r}",
            reason="unknown_schema",
        )

    metadata = evidence.get("metadata")
    if not isinstance(metadata, Mapping):
        raise NemaloHandoffError("Nemalo evidence missing holding metadata object", reason="missing_metadata")
    asset_id = str(metadata.get("asset_id") or payload.get("asset_id") or "").strip()
    if not _ASSET_ID_RE.match(asset_id):
        raise NemaloHandoffError("Nemalo evidence asset_id must be sha256:<64 hex>", reason="invalid_asset_id")

    locator_raw = evidence.get("locator")
    if not isinstance(locator_raw, Mapping):
        raise NemaloHandoffError("Nemalo evidence missing structured locator", reason="invalid_locator")
    locator = _validate_locator(locator_raw, expected_asset_id=asset_id)

    ref = str(evidence.get("reference") or "").strip()
    _validate_reference_token(ref, allow_v1_reference=allow_v1_reference)

    retrieval_sha = str(evidence.get("retrieval_sha256") or "").strip().lower()
    if not _SHA256_RE.match(retrieval_sha):
        raise NemaloHandoffError(
            "Nemalo evidence missing valid 64-hex retrieval_sha256 range digest", reason="invalid_range_digest"
        )

    # Nemalo source_text repeats the delivered text as the evidence quotation.
    # A text read need not include a delivered_sha256, so check both copies.
    if "text" in payload and "quotation" in evidence and payload["text"] != evidence["quotation"]:
        raise NemaloHandoffError("Nemalo quotation disagrees with returned text", reason="quotation_mismatch")
    quotation = str(evidence.get("quotation") or payload.get("text") or "")
    if not quotation.strip():
        raise NemaloHandoffError("Nemalo evidence quotation is empty; refused cleanly", reason="empty_quotation")
    q_bytes = quotation.encode("utf-8")
    if len(q_bytes) > MAX_NEMALO_QUOTATION_BYTES:
        raise NemaloHandoffError(
            f"Nemalo quotation exceeds bounded limit ({len(q_bytes)} > {MAX_NEMALO_QUOTATION_BYTES} bytes)",
            reason="oversized_quotation",
        )

    # A bound source quotation is not a fetched whole document. Preserve the
    # generic floor unless a complete, exact short PDF range is structurally bound.
    short_pdf = allows_short_pdf_quote(payload, evidence, quotation)
    quality = assess_acquired_content(quotation, url=asset_id, min_chars=1 if short_pdf else 20)
    if short_pdf and quality.pdf_marker_hits:
        raise NemaloHandoffError("Short PDF quotation contains raw PDF object syntax", reason="unusable_content")
    if not quality.usable:
        raise NemaloHandoffError(
            f"Nemalo quotation failed content-quality guard ({quality.reason}); refusing binary/PDF syntax dump",
            reason="unusable_content",
        )

    coverage = evidence.get("coverage") if isinstance(evidence.get("coverage"), Mapping) else {}
    gaps = tuple(dict(item) for item in (coverage.get("gaps") or ()) if isinstance(item, Mapping))
    unsupported_units = tuple(int(u) for u in (coverage.get("unsupported_units") or ()) if isinstance(u, int))
    rights, licenses, edition = _extract_rights_and_edition(metadata)

    # Journal checks explicitly carry byte_status='not_revalidated'; never upgrade blindly.
    recorded_byte_status = str(metadata.get("byte_status") or "not_revalidated")
    effective_byte_status = "not_revalidated" if not byte_revalidated else recorded_byte_status

    work_root = _derive_work_root(metadata, locator, asset_id)
    titles = [str(t).strip() for t in (metadata.get("titles") or ()) if str(t or "").strip()]
    title = titles[0] if titles else f"Nemalo {asset_id[:19]}"
    raw_sel = evidence.get("selection")
    selection = dict(raw_sel) if isinstance(raw_sel, Mapping) else {}

    actual_delivered_sha = hashlib.sha256(q_bytes).hexdigest()
    raw_delivered_sha = evidence.get("delivered_sha256")
    if raw_delivered_sha is not None and str(raw_delivered_sha).strip():
        supplied_sha = str(raw_delivered_sha).strip().lower()
        if not _SHA256_RE.match(supplied_sha) or supplied_sha != actual_delivered_sha:
            raise NemaloHandoffError(
                "Nemalo evidence delivered_sha256 did not match quotation bytes",
                reason="delivered_sha256_mismatch",
            )

    return ParsedNemaloEvidence(
        asset_id=asset_id,
        library_id=str(metadata.get("library_id") or "").strip(),
        work_root=work_root,
        title=title,
        format=str(metadata.get("format") or ""),
        extractor=str(evidence.get("extractor") or ""),
        representation=str(evidence.get("representation") or ""),
        representation_id=str(evidence.get("representation_id") or ""),
        reference=ref,
        retrieval_sha256=retrieval_sha,
        delivered_sha256=actual_delivered_sha,
        metadata_sha256=str(evidence.get("metadata_sha256") or ""),
        locator=locator,
        selection=selection,
        quotation=quotation,
        byte_status=effective_byte_status,
        gaps=gaps,
        unsupported_units=unsupported_units,
        declared_rights=rights,
        declared_licenses=licenses,
        edition=edition,
        read_depth="excerpt",
        same_work_dedup_key=f"nemalo-work:{work_root}",
    )


def _validate_cli_flag_value(value: str, *, field: str) -> str:
    cleaned = str(value or "").strip()
    if not cleaned or cleaned.startswith("-") or any(ord(ch) < 32 for ch in cleaned):
        raise NemaloHandoffError(
            f"Unsafe or option-like value for {field}",
            reason="invalid_cli_argument",
        )
    return cleaned


def _require_non_negative_int(value: Any, *, field: str, reason: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise NemaloHandoffError(f"{field} must be a non-negative integer", reason=reason)
    return value


def _validate_selection_args(
    *,
    unit: Any,
    text_offset: int | None,
    max_bytes: int,
    representation: str | None,
    evidence_reference: str | None,
) -> int:
    if evidence_reference is not None and str(evidence_reference).strip():
        if unit is _UNSET_UNIT or unit is None:
            raise NemaloHandoffError(
                "Evidence-reference replay requires an explicit --unit matching the original selection",
                reason="ambiguous_selection",
            )
        if not (representation or "").strip():
            raise NemaloHandoffError(
                "Evidence-reference replay requires an explicit --representation matching the original selection",
                reason="ambiguous_selection",
            )
    if unit is None:
        raise NemaloHandoffError(
            "Explicit non-negative integer unit is required; refusing broad or ambiguous read",
            reason="ambiguous_selection",
        )
    resolved_unit = (
        0 if unit is _UNSET_UNIT else _require_non_negative_int(unit, field="unit", reason="invalid_selection")
    )
    if text_offset is not None:
        _require_non_negative_int(text_offset, field="text_offset", reason="invalid_selection")
    if (
        isinstance(max_bytes, bool)
        or not isinstance(max_bytes, int)
        or max_bytes < 4
        or max_bytes > MAX_NEMALO_QUOTATION_BYTES
    ):
        raise NemaloHandoffError("max_bytes must be within 4..65536", reason="invalid_bounds")
    return resolved_unit


def _build_nemalo_read_argv(
    resolved_bin: str,
    library_dir: Path,
    asset_id: str,
    *,
    unit: int,
    text_offset: int | None,
    max_bytes: int,
    representation: str | None,
    evidence_reference: str | None,
    allow_v1_reference: bool = False,
) -> list[str]:
    lib_arg = _validate_cli_flag_value(str(library_dir), field="library_dir")
    argv = [
        str(resolved_bin),
        "content",
        "read",
        lib_arg,
        "--root",
        lib_arg,
        "--asset",
        asset_id,
        "--unit",
        str(unit),
        "--max-bytes",
        str(max_bytes),
        "--evidence",
        "--json",
    ]
    if text_offset is not None:
        argv.extend(["--text-offset", str(text_offset)])
    if representation:
        argv.extend(["--representation", _validate_cli_flag_value(representation, field="representation")])
    if evidence_reference:
        validated_token = _validate_reference_token(evidence_reference, allow_v1_reference=allow_v1_reference)
        argv.extend(["--evidence-reference", _validate_cli_flag_value(validated_token, field="evidence_reference")])
    return argv


def _check_subprocess_result(completed: subprocess.CompletedProcess[str]) -> dict[str, Any]:
    raw_out = (completed.stdout or "").strip()
    if not raw_out:
        detail = (completed.stderr or "").strip()[:200]
        raise NemaloHandoffError(
            f"nemalo exited {completed.returncode} with empty stdout: {detail}",
            reason="nemalo_exec_failed",
        )
    try:
        data = json.loads(raw_out)
    except json.JSONDecodeError as exc:
        raise NemaloHandoffError("nemalo returned malformed JSON", reason="malformed_output") from exc
    if not isinstance(data, dict):
        raise NemaloHandoffError("nemalo output must be a JSON object", reason="malformed_output")

    unwrapped = _unwrap_cli_envelope(data)
    if str(unwrapped.get("status") or "").strip().lower() == "stale_reference":
        binding = str(unwrapped.get("stale_binding") or "unknown")
        raise NemaloHandoffError(
            f"Nemalo returned stale_reference (stale_binding={binding}); zero quotation retained",
            reason="stale_reference",
            stale_binding=binding,
        )
    if str(data.get("status") or "").strip().lower() == "error":
        code = str(data.get("error_code") or "nemalo_exec_failed").strip()
        msg = str(data.get("error_message") or data.get("error") or f"nemalo exited {completed.returncode}")
        raise NemaloHandoffError(f"nemalo returned error ({code}): {msg}", reason=code)
    if completed.returncode != 0:
        detail = (completed.stderr or "").strip()[:200]
        raise NemaloHandoffError(
            f"nemalo exited {completed.returncode}: {detail}",
            reason="nemalo_exec_failed",
        )
    return data


def _selection_limit(parsed: ParsedNemaloEvidence) -> int | None:
    """A short read cannot reveal the requested byte limit."""
    limit = parsed.selection.get("max_bytes")
    if not isinstance(limit, int) or not 4 <= limit <= MAX_NEMALO_QUOTATION_BYTES:
        return None
    return limit if len(parsed.quotation.encode("utf-8")) <= limit else None


def _verify_response_matches_request(
    parsed: ParsedNemaloEvidence,
    *,
    asset_id: str,
    unit: int,
    text_offset: int | None,
    max_bytes: int,
    representation: str | None,
    evidence_reference: str | None,
) -> None:
    if parsed.asset_id != asset_id:
        raise NemaloHandoffError(
            "Nemalo returned asset_id did not match requested asset_id", reason="response_asset_mismatch"
        )
    if parsed.locator.get("unit") != unit:
        raise NemaloHandoffError(
            "Nemalo returned locator unit did not match requested unit", reason="response_unit_mismatch"
        )
    if (
        "unit" in parsed.selection
        and _require_non_negative_int(parsed.selection["unit"], field="selection unit", reason="response_unit_mismatch")
        != unit
    ):
        raise NemaloHandoffError(
            "Nemalo returned selection unit did not match requested unit", reason="response_unit_mismatch"
        )
    # Nemalo's omitted text offset defaults to zero for this ordinary PDF range.
    # Keep older long-quotation behavior unchanged.
    expected_offset = 0 if text_offset is None and len(parsed.quotation.strip()) < 20 else text_offset
    if expected_offset is not None and parsed.locator.get("start") != expected_offset:
        raise NemaloHandoffError(
            "Nemalo returned start offset did not match requested text_offset", reason="response_offset_mismatch"
        )
    if representation:
        rep_sel = parsed.selection.get("representation")
        if parsed.representation != representation or (rep_sel and str(rep_sel) != representation):
            raise NemaloHandoffError(
                "Nemalo returned representation did not match requested representation",
                reason="response_representation_mismatch",
            )
    if _selection_limit(parsed) != max_bytes:
        raise NemaloHandoffError(
            "Nemalo returned max_bytes did not match requested bound", reason="response_bounds_mismatch"
        )
    if evidence_reference and parsed.reference != evidence_reference.strip():
        raise NemaloHandoffError(
            "Nemalo returned evidence reference did not match requested replay reference",
            reason="response_reference_mismatch",
        )


def run_nemalo_content_read(
    *,
    library_dir: Path,
    asset_id: str,
    unit: int | None = _UNSET_UNIT,
    text_offset: int | None = None,
    max_bytes: int = 4096,
    representation: str | None = None,
    evidence_reference: str | None = None,
    allow_v1_reference: bool = False,
    executable: str | None = None,
    timeout_seconds: float = _DEFAULT_NEMALO_TIMEOUT_S,
) -> dict[str, Any]:
    """Invoke local installed ``nemalo content read --evidence --json`` cleanly with zero shell."""
    if not _ASSET_ID_RE.match(asset_id):
        raise NemaloHandoffError("--asset must be sha256:<64 lowercase hex>", reason="invalid_asset_id")
    resolved_unit = _validate_selection_args(
        unit=unit,
        text_offset=text_offset,
        max_bytes=max_bytes,
        representation=representation,
        evidence_reference=evidence_reference,
    )
    if library_dir.is_symlink() or not library_dir.is_dir():
        raise NemaloHandoffError(
            "Nemalo library directory must be an existing non-symlink directory", reason="invalid_library"
        )

    resolved_bin = executable or shutil.which("nemalo")
    if not resolved_bin:
        raise NemaloHandoffError("nemalo executable not found on PATH", reason="nemalo_unavailable")

    argv = _build_nemalo_read_argv(
        resolved_bin,
        library_dir,
        asset_id,
        unit=resolved_unit,
        text_offset=text_offset,
        max_bytes=max_bytes,
        representation=representation,
        evidence_reference=evidence_reference,
        allow_v1_reference=allow_v1_reference,
    )

    try:
        completed = subprocess.run(  # noqa: S603 - explicit non-shell argv list to installed CLI
            argv,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=timeout_seconds,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise NemaloHandoffError("Nemalo content read timed out", reason="nemalo_timeout") from exc
    except (OSError, subprocess.SubprocessError) as exc:
        raise NemaloHandoffError(f"Failed executing nemalo content read: {exc}", reason="nemalo_exec_failed") from exc

    data = _check_subprocess_result(completed)
    parsed = parse_nemalo_evidence_payload(data, allow_v1_reference=allow_v1_reference)
    _verify_response_matches_request(
        parsed,
        asset_id=asset_id,
        unit=resolved_unit,
        text_offset=text_offset,
        max_bytes=max_bytes,
        representation=representation,
        evidence_reference=evidence_reference,
    )
    return data


def parse_nemalo_evidence_check(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Validate ``nemalo library evidence-check --json`` without promoting bytes to revalidated."""
    if not isinstance(payload, Mapping):
        raise NemaloHandoffError("Expected nemalo-evidence-check/1 payload", reason="unknown_schema")
    inner = _unwrap_cli_envelope(payload)
    if inner.get("schema") != "nemalo-evidence-check/1":
        raise NemaloHandoffError("Expected nemalo-evidence-check/1 payload", reason="unknown_schema")
    # Library evidence checks inspect journals only and never revalidate source bytes.
    byte_status = "not_revalidated"
    items = inner.get("items") or []
    return sanitize_host_facing_payload(
        {
            "schema": "nemalo-evidence-check/1",
            "library_id": str(inner.get("library_id") or ""),
            "byte_status": byte_status,
            "operations_sequence": int(inner.get("operations_sequence") or 0),
            "narration_sequence": int(inner.get("narration_sequence") or 0),
            "items": [dict(i) for i in items if isinstance(i, Mapping)],
            "limitations": list(inner.get("limitations") or []),
        }
    )


def _receipt_identity(receipt: Mapping[str, Any]) -> str:
    """Bind the complete sanitized evidence and verification context, excluding per-call bookkeeping."""
    volatile = {
        "receipt_file",
        "was_new_entry",
        "prior_excerpts_from_same_work",
        "independent_corroboration_count_increment",
    }
    stable = {key: value for key, value in receipt.items() if key not in volatile}
    encoded = json.dumps(stable, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _save_nemalo_receipt(directory: Path, receipt: dict[str, Any]) -> dict[str, Any]:
    """Reserve the original slot once. A distinct binding gets its own exact, repeatable name."""
    prefix = receipt["corpus_sha256"][:16]
    identity = _receipt_identity(receipt)
    for name in (f"{prefix}.json", f"{prefix}.{identity}.json"):
        path = directory / name
        current = {**receipt, "receipt_file": name}
        try:
            atomic_write_json(path, current, fsync=True, fsync_parent=True, overwrite=False)
        except FileExistsError:
            if path.is_symlink() or not path.is_file():
                raise OSError("Invalid Nemalo receipt file") from None
            try:
                saved = json.loads(path.read_bytes())
            except ValueError as exc:
                raise OSError("Unreadable Nemalo receipt") from exc
            if not isinstance(saved, dict):
                raise OSError("Invalid Nemalo receipt") from None
            # Never infer an old receipt's missing selectors or replace its original counters.
            if saved.get("receipt_file") != name or _receipt_identity(saved) != identity:
                continue
        return current
    raise OSError("Conflicting Nemalo receipt at exact selection path")


def retain_nemalo_evidence(
    expert_name: str,
    payload: Mapping[str, Any],
    *,
    corpus: CorpusStore | None = None,
    trust_class: str = "secondary",
    allow_v1_reference: bool = False,
    byte_revalidated: bool = True,
    provenance_mode: str = "from_json",
) -> dict[str, Any]:
    """Retain one validated bounded Nemalo excerpt into an expert's CorpusStore ($0)."""
    if provenance_mode not in _PROVENANCE_MODES:
        raise NemaloHandoffError(
            f"Invalid provenance_mode {provenance_mode!r}; expected one of {sorted(_PROVENANCE_MODES)}",
            reason="invalid_provenance_mode",
        )
    effective_byte_revalidated = False if provenance_mode == "from_json" else bool(byte_revalidated)
    live_bytes_verified = provenance_mode in {"live_read", "live_replay"} and effective_byte_revalidated
    parsed = parse_nemalo_evidence_payload(
        payload,
        allow_v1_reference=allow_v1_reference,
        byte_revalidated=effective_byte_revalidated,
    )
    limit = _selection_limit(parsed)
    if live_bytes_verified and limit is None:
        raise NemaloHandoffError("Invalid live byte bound", reason="response_bounds_mismatch")
    expert_dir = canonical_expert_dir(expert_name)
    store = corpus or CorpusStore(expert_name, storage_dir=expert_dir / "corpus")
    entry, was_new = store.add(
        parsed.quotation,
        origin_key=parsed.same_work_dedup_key,
        title=parsed.title,
        url=f"nemalo://{parsed.asset_id}#unit={parsed.locator['unit']}&ref={parsed.retrieval_sha256[:12]}",
        publisher=f"nemalo:{parsed.representation or 'evidence'}",
        kind="nemalo_excerpt",
        trust_class=trust_class,
        fetched_at=datetime.now(UTC).isoformat(),
    )

    # add() reloads the index under its lock. The pre-opened store can be out of date.
    prior_count = sum(
        item.origin_key == parsed.same_work_dedup_key and not (was_new and item.sha256 == entry.sha256)
        for item in store.active_entries()
    )
    note_by_mode = {
        "from_json": "Imported from caller-supplied JSON envelope only; live source bytes were not re-verified during retention.",
        "live_read": "Verified via live nemalo content read --evidence against the selected asset range; metadata byte_status reflects journal status separately.",
        "live_replay": "Verified via exact nemalo --evidence-reference replay bound to the requested unit, offset, representation, and byte cap.",
    }

    receipt: dict[str, Any] = {
        "schema_version": NEMALO_HANDOFF_RECEIPT_SCHEMA_VERSION,
        "expert": expert_name,
        "cost_usd": 0.0,
        "provenance_mode": provenance_mode,
        "live_bytes_verified": live_bytes_verified,
        "verification_note": note_by_mode[provenance_mode],
        "was_new_entry": was_new,
        "corpus_sha256": entry.sha256,
        "same_work_dedup_key": parsed.same_work_dedup_key,
        "prior_excerpts_from_same_work": prior_count,
        "independent_corroboration_count_increment": 1 if (was_new and not prior_count) else 0,
        "asset_id": parsed.asset_id,
        "library_id": parsed.library_id,
        "representation": parsed.representation,
        "extractor": parsed.extractor,
        "locator": parsed.locator,
        "max_bytes": limit,
        "range_digest": parsed.retrieval_sha256,
        "delivered_sha256": parsed.delivered_sha256,
        "reference": parsed.reference,
        "byte_status": parsed.byte_status,
        "read_depth": parsed.read_depth,
        "gaps": list(parsed.gaps),
        "unsupported_units": list(parsed.unsupported_units),
        "declared_rights": list(parsed.declared_rights),
        "declared_licenses": list(parsed.declared_licenses),
        "rights_note": "Recorded declarations only; retention grants no redistribution or publication right.",
    }
    return _save_nemalo_receipt(store.root / "nemalo", sanitize_host_facing_payload(receipt))


def retain_nemalo_from_sequences(
    expert_name: str,
    *,
    library_dir: Path,
    asset_id: str,
    units: Sequence[int] = (0,),
    max_bytes: int = 4096,
    trust_class: str = "secondary",
    executable: str | None = None,
) -> list[dict[str, Any]]:
    """Bounded read+retain helper for one explicit set of asset units (one at a time, $0)."""
    if not units:
        raise NemaloHandoffError("At least one unit index is required", reason="empty_units")
    receipts: list[dict[str, Any]] = []
    for unit in units:
        payload = run_nemalo_content_read(
            library_dir=library_dir,
            asset_id=asset_id,
            unit=unit,
            max_bytes=max_bytes,
            executable=executable,
        )
        receipts.append(
            retain_nemalo_evidence(expert_name, payload, trust_class=trust_class, provenance_mode="live_read")
        )
    return receipts


__all__ = [
    "MAX_NEMALO_QUOTATION_BYTES",
    "NEMALO_EVIDENCE_SCHEMA",
    "NEMALO_HANDOFF_RECEIPT_SCHEMA_VERSION",
    "NemaloHandoffError",
    "ParsedNemaloEvidence",
    "parse_nemalo_evidence_check",
    "parse_nemalo_evidence_payload",
    "retain_nemalo_evidence",
    "retain_nemalo_from_sequences",
    "run_nemalo_content_read",
]
