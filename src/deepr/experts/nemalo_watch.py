"""Continuous $0 Nemalo v0.6.0 library watch, delta sync, and discovery handoffs."""

from __future__ import annotations

import json
import shutil
import subprocess
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from deepr.experts.corpus_store import CorpusStore
from deepr.experts.nemalo_handoff import (
    MAX_NEMALO_QUOTATION_BYTES,
    NemaloHandoffError,
    parse_nemalo_evidence_check,
    retain_nemalo_evidence,
    run_nemalo_content_read,
)
from deepr.experts.paths import canonical_expert_dir
from deepr.security.output_safety import sanitize_host_facing_payload
from deepr.utils.atomic_io import atomic_write_json

NEMALO_WATCH_SCHEMA_VERSION = "deepr-nemalo-watch-v1"
NEMALO_DISCOVERY_SCHEMA_VERSION = "deepr-nemalo-discovery-v1"
ALLOWED_DISCOVERY_SOURCES = ("openalex", "europepmc", "archive", "openlibrary")
_WATCH_FILENAME = "nemalo_watch.json"
_SUPPORTED_FORMATS = {"pdf": "pdf-layout/1", "epub": "epub-text/2"}
_DEFAULT_TIMEOUT_S = 30.0


def _validate_flag_text(value: str, *, field: str) -> str:
    cleaned = str(value or "").strip()
    if not cleaned or cleaned.startswith("-") or any(ord(ch) < 32 for ch in cleaned):
        raise NemaloHandoffError(f"Unsafe or option-like value for {field}", reason="invalid_cli_argument")
    return cleaned


def _resolve_nemalo_bin(executable: str | None) -> str:
    resolved = executable or shutil.which("nemalo")
    if not resolved:
        raise NemaloHandoffError("nemalo executable not found on PATH", reason="nemalo_unavailable")
    return str(resolved)


def _run_nemalo_json(argv: list[str], *, timeout_seconds: float = _DEFAULT_TIMEOUT_S) -> dict[str, Any]:
    if any("\x00" in part for part in argv):
        raise NemaloHandoffError("NUL byte rejected in CLI arguments", reason="invalid_cli_argument")
    try:
        completed = subprocess.run(  # noqa: S603 - explicit non-shell argv list to installed CLI
            argv,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=timeout_seconds,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise NemaloHandoffError(f"Failed executing nemalo: {exc}", reason="nemalo_exec_failed") from exc

    raw = (completed.stdout or "").strip()
    if not raw:
        detail = (completed.stderr or "").strip()[:200]
        raise NemaloHandoffError(
            f"nemalo exited {completed.returncode} with empty stdout: {detail}",
            reason="nemalo_exec_failed",
        )
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise NemaloHandoffError("nemalo returned malformed JSON", reason="malformed_output") from exc
    if not isinstance(payload, dict):
        raise NemaloHandoffError("nemalo output must be a JSON object", reason="malformed_output")
    if str(payload.get("status") or "").strip().lower() == "error":
        code = str(payload.get("error_code") or "nemalo_exec_failed")
        msg = str(payload.get("error_message") or payload.get("error") or code)
        raise NemaloHandoffError(f"nemalo returned error ({code}): {msg}", reason=code)
    if completed.returncode != 0:
        raise NemaloHandoffError(f"nemalo exited {completed.returncode}", reason="nemalo_exec_failed")
    data = payload.get("data")
    return dict(data) if isinstance(data, Mapping) else payload


def _load_watch_state(watch_path: Path) -> dict[str, Any]:
    if not watch_path.exists():
        return {}
    if watch_path.is_symlink():
        raise NemaloHandoffError("nemalo_watch.json cannot be a symlink", reason="invalid_watch_state")
    try:
        raw = json.loads(watch_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise NemaloHandoffError(f"Unreadable nemalo_watch.json: {exc}", reason="invalid_watch_state") from exc
    return raw if isinstance(raw, dict) else {}


def _check_prior_references(
    resolved_bin: str,
    lib_arg: str,
    refs: list[str],
    *,
    timeout_seconds: float,
) -> list[dict[str, Any]]:
    if not refs:
        return []
    argv = [resolved_bin, "library", "evidence-check", lib_arg, "--json"]
    for ref in refs[:100]:
        argv.extend(["--ref", _validate_flag_text(ref, field="evidence_reference")])
    raw = _run_nemalo_json(argv, timeout_seconds=timeout_seconds)
    checked = parse_nemalo_evidence_check(raw)
    return [item for item in checked.get("items") or () if str(item.get("status") or "") != "current"]


def _select_candidate_holdings(
    holdings: list[dict[str, Any]],
    *,
    retained_assets: set[str],
    representation: str | None,
    max_holdings: int,
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    eligible: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []
    for item in holdings:
        asset_id = str(item.get("id") or item.get("asset_id") or "").strip()
        if not asset_id or asset_id in retained_assets:
            continue
        fmt = str(item.get("format") or "").strip().lower()
        chosen_rep = representation or _SUPPORTED_FORMATS.get(fmt)
        if chosen_rep is None:
            skipped.append({"asset_id": asset_id, "reason": f"unsupported_format:{fmt or 'unknown'}"})
            continue
        if len(eligible) >= max_holdings:
            break
        eligible.append({"asset_id": asset_id, "format": fmt, "representation": chosen_rep})
    return eligible, skipped


def _apply_holdings(
    expert_name: str,
    *,
    library_dir: Path,
    resolved_bin: str,
    eligible: list[dict[str, Any]],
    unit: int,
    max_bytes: int,
    trust_class: str,
    corpus: CorpusStore | None,
    timeout_seconds: float,
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    receipts: list[dict[str, Any]] = []
    failures: list[dict[str, str]] = []
    for item in eligible:
        try:
            payload = run_nemalo_content_read(
                library_dir=library_dir,
                asset_id=item["asset_id"],
                unit=unit,
                max_bytes=max_bytes,
                representation=item["representation"],
                executable=resolved_bin,
                timeout_seconds=timeout_seconds,
            )
            receipt = retain_nemalo_evidence(
                expert_name,
                payload,
                corpus=corpus,
                trust_class=trust_class,
                provenance_mode="live_read",
                byte_revalidated=True,
            )
            receipts.append(receipt)
        except (NemaloHandoffError, ValueError, OSError) as exc:
            failures.append({"asset_id": item["asset_id"], "error": str(exc)})
    return receipts, failures


def sync_nemalo_library(
    expert_name: str,
    *,
    library_dir: Path,
    query: str | None = None,
    representation: str | None = None,
    unit: int = 0,
    max_holdings: int = 5,
    max_bytes: int = 4096,
    trust_class: str = "secondary",
    apply: bool = False,
    executable: str | None = None,
    expert_dir: Path | None = None,
    corpus: CorpusStore | None = None,
    timeout_seconds: float = _DEFAULT_TIMEOUT_S,
) -> dict[str, Any]:
    """Incrementally watch one local Nemalo library using ``operations_sequence`` ($0)."""
    if library_dir.is_symlink() or not library_dir.is_dir():
        raise NemaloHandoffError("library_dir must be an existing non-symlink directory", reason="invalid_library")
    if max_holdings < 1 or max_holdings > 20:
        raise NemaloHandoffError("max_holdings must be between 1 and 20", reason="invalid_bounds")
    if max_bytes < 4 or max_bytes > MAX_NEMALO_QUOTATION_BYTES:
        raise NemaloHandoffError("max_bytes must be within 4..65536", reason="invalid_bounds")
    if unit < 0:
        raise NemaloHandoffError("unit must be non-negative", reason="invalid_selection")

    resolved_bin = _resolve_nemalo_bin(executable)
    lib_arg = _validate_flag_text(str(library_dir), field="library_dir")
    resolved_dir = Path(expert_dir) if expert_dir is not None else canonical_expert_dir(expert_name)
    watch_path = resolved_dir / _WATCH_FILENAME
    prior = _load_watch_state(watch_path)

    status_data = _run_nemalo_json(
        [resolved_bin, "library", "status", lib_arg, "--json"], timeout_seconds=timeout_seconds
    )
    library_id = str(status_data.get("library_id") or "")
    op_seq = int(status_data.get("operations_sequence") or 0)
    prior_refs = list(prior.get("evidence_references") or []) if prior.get("library_id") == library_id else []
    stale_refs = _check_prior_references(resolved_bin, lib_arg, prior_refs, timeout_seconds=timeout_seconds)
    retained_assets = set(prior.get("retained_assets") or []) if prior.get("library_id") == library_id else set()

    if (
        prior.get("library_id") == library_id
        and prior.get("operations_sequence") == op_seq
        and not query
        and not stale_refs
    ):
        return sanitize_host_facing_payload(
            {
                "schema_version": NEMALO_WATCH_SCHEMA_VERSION,
                "expert": expert_name,
                "cost_usd": 0.0,
                "applied": False,
                "status": "up_to_date",
                "library_id": library_id,
                "operations_sequence": op_seq,
                "stale_references": [],
                "pending_holdings": [],
                "retained_receipts": [],
                "skipped_holdings": [],
            }
        )

    list_argv = [resolved_bin, "library", "list", lib_arg, "--json"]
    if query and query.strip():
        list_argv.extend(["--query", _validate_flag_text(query, field="query")])
    list_data = _run_nemalo_json(list_argv, timeout_seconds=timeout_seconds)
    holdings = [dict(h) for h in (list_data.get("holdings") or ()) if isinstance(h, Mapping)]
    eligible, skipped = _select_candidate_holdings(
        holdings, retained_assets=retained_assets, representation=representation, max_holdings=max_holdings
    )

    if not apply:
        return sanitize_host_facing_payload(
            {
                "schema_version": NEMALO_WATCH_SCHEMA_VERSION,
                "expert": expert_name,
                "cost_usd": 0.0,
                "applied": False,
                "status": "preview" if eligible or stale_refs else "up_to_date",
                "library_id": library_id,
                "operations_sequence": op_seq,
                "stale_references": stale_refs,
                "pending_holdings": eligible,
                "retained_receipts": [],
                "skipped_holdings": skipped,
            }
        )

    receipts, failures = _apply_holdings(
        expert_name,
        library_dir=library_dir,
        resolved_bin=resolved_bin,
        eligible=eligible,
        unit=unit,
        max_bytes=max_bytes,
        trust_class=trust_class,
        corpus=corpus,
        timeout_seconds=timeout_seconds,
    )
    new_assets = sorted(retained_assets | {r["asset_id"] for r in receipts})
    new_refs = list(dict.fromkeys([*prior_refs, *(r["reference"] for r in receipts if r.get("reference"))]))[:100]
    watch_state = {
        "schema_version": NEMALO_WATCH_SCHEMA_VERSION,
        "library_id": library_id,
        "operations_sequence": op_seq,
        "retained_assets": new_assets,
        "evidence_references": new_refs,
        "updated_at": datetime.now(UTC).isoformat(),
    }
    watch_path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(watch_path, watch_state, fsync=True, fsync_parent=True)

    return sanitize_host_facing_payload(
        {
            "schema_version": NEMALO_WATCH_SCHEMA_VERSION,
            "expert": expert_name,
            "cost_usd": 0.0,
            "applied": True,
            "status": "synced",
            "library_id": library_id,
            "operations_sequence": op_seq,
            "stale_references": stale_refs,
            "pending_holdings": eligible,
            "retained_receipts": receipts,
            "skipped_holdings": skipped,
            "failures": failures,
        }
    )


def discover_nemalo_sources(
    expert_name: str,
    *,
    query: str,
    source: str = "openalex",
    limit: int = 5,
    executable: str | None = None,
    expert_dir: Path | None = None,
    corpus: CorpusStore | None = None,
    timeout_seconds: float = _DEFAULT_TIMEOUT_S,
) -> dict[str, Any]:
    """Search public open catalogs via ``nemalo search`` without downloading files ($0)."""
    clean_query = _validate_flag_text(query, field="query")
    if source not in ALLOWED_DISCOVERY_SOURCES:
        raise NemaloHandoffError(
            f"Unsupported Nemalo discovery source {source!r}; expected one of {ALLOWED_DISCOVERY_SOURCES}",
            reason="invalid_source",
        )
    if limit < 1 or limit > 20:
        raise NemaloHandoffError("limit must be between 1 and 20", reason="invalid_bounds")

    resolved_bin = _resolve_nemalo_bin(executable)
    data = _run_nemalo_json(
        [resolved_bin, "search", clean_query, "--source", source, "--limit", str(limit), "--json"],
        timeout_seconds=timeout_seconds,
    )

    resolved_dir = Path(expert_dir) if expert_dir is not None else canonical_expert_dir(expert_name)
    store = corpus or (
        CorpusStore(expert_name, storage_dir=resolved_dir / "corpus")
        if (resolved_dir / "corpus" / "index.jsonl").exists()
        else None
    )
    existing_origins = {entry.origin_key.lower() for entry in store.active_entries()} if store is not None else set()

    candidates: list[dict[str, Any]] = []
    for item in data.get("results") or ():
        if not isinstance(item, Mapping):
            continue
        cid = str(item.get("id") or "").strip()
        doi = str(item.get("doi") or "").strip().lower()
        pmcid = str(item.get("pmcid") or "").strip().lower()
        in_corpus = any(
            marker and any(marker in orig for orig in existing_origins) for marker in (cid.lower(), doi, pmcid)
        )
        candidates.append(
            {
                "id": cid,
                "title": str(item.get("title") or "").strip(),
                "authors": list(item.get("authors") or ())[:5],
                "year": item.get("year"),
                "doi": doi,
                "pmcid": pmcid,
                "access_type": str(item.get("access_type") or ""),
                "retracted": bool(item.get("retracted", False)),
                "already_in_corpus": in_corpus,
                "evaluate_command": f"nemalo evaluate {cid}" if cid else "",
            }
        )

    return sanitize_host_facing_payload(
        {
            "schema_version": NEMALO_DISCOVERY_SCHEMA_VERSION,
            "expert": expert_name,
            "cost_usd": 0.0,
            "downloads_performed": False,
            "source": str(data.get("source") or source),
            "query": clean_query,
            "total": int(data.get("total") or len(candidates)),
            "candidates": candidates,
        }
    )


__all__ = [
    "ALLOWED_DISCOVERY_SOURCES",
    "NEMALO_DISCOVERY_SCHEMA_VERSION",
    "NEMALO_WATCH_SCHEMA_VERSION",
    "discover_nemalo_sources",
    "sync_nemalo_library",
]
