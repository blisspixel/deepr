"""Separate local text and image readiness, fit, and scoped $0 smoke receipts (#482).

Never triggers hidden inference, model loads, package installs, or network
downloads from ``collect_local_readiness``. Treats text-generation readiness and
text-to-image readiness as strictly distinct capabilities, keeps generic
``DEEPR_LOCAL_IMAGE_URL`` blocked, requires a valid pinned
``deepr-llama-cpp-launch-v1`` receipt before treating native GGUF inference as
admitted, reports ``unknown`` instead of guessing memory fit from file sizes,
and stores host-safe scoped smoke receipts (``deepr-local-smoke-receipt-v1``).
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import shutil
import struct
import time
import uuid
import zlib
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

from deepr.backends.capacity import (
    OllamaGenerationReadiness,
    OwnedLocalCapacityRefused,
    available_local_models,
    observe_local_ollama_generation,
    validate_owned_local_http_url,
)
from deepr.backends.llama_cpp_admission import (
    discover_gguf_shards,
    load_launch_receipt,
    verify_llama_cpp_admission_sync,
)
from deepr.backends.local_capacity import LocalCapacityObservation, LocalCapacityState, probe_local_gpu_occupancy
from deepr.backends.local_fit import estimate_fit, kv_bytes_per_token, parse_param_billions
from deepr.backends.local_native_chat import default_local_num_ctx
from deepr.backends.vram_report import VramReport, collect_vram_report
from deepr.config import runtime_data_path
from deepr.experts import lemonade_image, local_image_cli
from deepr.experts.portraits import LOCAL_IMAGE_URL_ENV
from deepr.observability.cost_ledger import CostLedger
from deepr.security.output_safety import sanitize_host_facing_payload, strip_host_paths
from deepr.utils.atomic_io import atomic_write_json

LOCAL_READINESS_SCHEMA_VERSION = "deepr-local-readiness-v1"
SMOKE_RECEIPT_SCHEMA_VERSION = "deepr-local-smoke-receipt-v1"
LLAMA_CPP_LAUNCH_ENV = "DEEPR_LLAMA_CPP_LAUNCH_RECEIPT"
LLAMA_CPP_MODEL_ENV = "DEEPR_LLAMA_CPP_MODEL"


def _smoke_receipts_dir() -> Path:
    return runtime_data_path("capacity/smoke_receipts")


def _receipt_path(modality: str, backend: str) -> Path:
    safe_backend = "".join(c if c.isalnum() or c in {"-", "_"} else "_" for c in backend)
    return _smoke_receipts_dir() / f"{modality}_{safe_backend}.json"


def load_smoke_receipt(modality: str, backend: str) -> dict[str, Any] | None:
    """Read a previously saved smoke receipt without creating directories."""
    path = _receipt_path(modality, backend)
    if path.is_symlink() or not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("schema_version") != SMOKE_RECEIPT_SCHEMA_VERSION:
        return None
    return data


def _save_smoke_receipt(receipt: Mapping[str, Any]) -> Path:
    modality = str(receipt.get("modality") or "unknown")
    backend = str(receipt.get("backend") or "unknown")
    path = _receipt_path(modality, backend)
    atomic_write_json(path, dict(receipt), fsync=True, fsync_parent=True)
    return path


def _inspect_ollama_tags(
    base_url: str, *, requested_model: str | None
) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    import httpx

    endpoint = validate_owned_local_http_url(base_url, service_name="Ollama")
    with httpx.Client(timeout=2.0, trust_env=False, follow_redirects=False) as client:
        tags_resp = client.get(f"{endpoint}/api/tags")
        tags_resp.raise_for_status()
        tags_payload = tags_resp.json()
        models = (
            [m for m in (tags_payload.get("models") or []) if isinstance(m, dict)]
            if isinstance(tags_payload, dict)
            else []
        )
        ps_resp = client.get(f"{endpoint}/api/ps")
        ps_models: list[dict[str, Any]] = []
        if ps_resp.status_code == 200:
            ps_json = ps_resp.json()
            if isinstance(ps_json, dict) and isinstance(ps_json.get("models"), list):
                ps_models = [m for m in ps_json["models"] if isinstance(m, dict)]
        target = requested_model or (str(models[0].get("name") or "") if models else "")
        show_info: dict[str, Any] | None = None
        if target:
            show_resp = client.post(f"{endpoint}/api/show", json={"name": target})
            if show_resp.status_code == 200 and isinstance(show_resp.json(), dict):
                show_info = show_resp.json()
        return models, {"running": ps_models, "show": show_info, "selected": target}


def _evaluate_fit(
    *,
    model_name: str,
    tags_entry: Mapping[str, Any] | None,
    show_info: Mapping[str, Any] | None,
    vram: VramReport,
    context_tokens: int,
) -> dict[str, Any]:
    if not model_name or tags_entry is None or vram.free_bytes <= 0:
        return {"status": "unknown", "reason": "Insufficient model weight or free VRAM metadata; refusing to guess."}
    size_bytes = tags_entry.get("size")
    if not isinstance(size_bytes, int) or size_bytes <= 0:
        return {"status": "unknown", "reason": "Model weight size is unknown."}
    raw_details = tags_entry.get("details")
    details: Mapping[str, Any] = raw_details if isinstance(raw_details, Mapping) else {}
    param_b = parse_param_billions(model_name, parameter_size=str(details.get("parameter_size") or ""))
    model_info = show_info.get("model_info") if isinstance(show_info, Mapping) else None
    kv_per_tok = kv_bytes_per_token(model_info) if isinstance(model_info, Mapping) else None
    if param_b <= 0 and not kv_per_tok:
        return {"status": "unknown", "reason": "Parameter count and attention KV metadata unavailable; fit is unknown."}
    fit = estimate_fit(
        name=model_name,
        weight_bytes=size_bytes,
        param_b=param_b,
        context_tokens=context_tokens,
        vram_bytes=vram.free_bytes,
        kv_per_token=kv_per_tok,
    )
    return {
        "status": "fits" if fit.fits else "spill_risk",
        "context_tokens": context_tokens,
        "quantization": str(details.get("quantization_level") or "unknown"),
        "weight_bytes": fit.weight_bytes,
        "estimated_kv_bytes": fit.kv_bytes,
        "free_vram_bytes": vram.free_bytes,
        "headroom_bytes": fit.headroom_bytes,
        "explanation": fit.explain(),
    }


def _check_smoke_staleness(
    receipt: Mapping[str, Any] | None,
    *,
    backend: str,
    model_id: str,
    context_tokens: int | None = None,
    manifest_sha: str = "",
) -> dict[str, Any]:
    if not receipt:
        return {"tested": False, "stale": False, "outcome": "not_tested", "receipt_id": ""}
    stale = False
    reasons: list[str] = []
    if model_id and receipt.get("model") != model_id:
        stale = True
        reasons.append("model_changed")
    if context_tokens is not None and receipt.get("context_tokens") != context_tokens:
        stale = True
        reasons.append("context_changed")
    if manifest_sha and receipt.get("manifest_sha256") != manifest_sha:
        stale = True
        reasons.append("manifest_changed")
    return {
        "tested": receipt.get("outcome") == "passed" and not stale,
        "stale": stale,
        "stale_reasons": reasons,
        "outcome": str(receipt.get("outcome") or "unknown"),
        "timestamp": str(receipt.get("timestamp") or ""),
        "receipt_id": str(receipt.get("receipt_id") or ""),
        "backend": backend,
    }


def _inspect_ollama_text_backend(
    *,
    skip_connectivity: bool,
    requested_model: str | None,
    context_tokens: int,
    vram: VramReport,
    ollama_generation: OllamaGenerationReadiness | None = None,
) -> dict[str, Any]:
    receipt = load_smoke_receipt("text", "ollama")
    if skip_connectivity:
        return {
            "backend": "ollama",
            "supported": True,
            "state": "unknown",
            "cloud_admission": "unverified",
            "materialized_models": [],
            "selected_model": requested_model or "",
            "fit": {"status": "unknown", "reason": "Offline (--skip-connectivity): HTTP probes skipped."},
            "residency": [],
            "smoke": _check_smoke_staleness(
                receipt, backend="ollama", model_id=requested_model or "", context_tokens=context_tokens
            ),
            "actionable_refusal": "Skipped local Ollama probe under --skip-connectivity.",
        }

    try:
        proof = ollama_generation if ollama_generation is not None else observe_local_ollama_generation()
    except Exception as exc:
        proof = OllamaGenerationReadiness(
            "unverified", f"Ollama probe unavailable: {strip_host_paths(str(exc))}", "unreachable"
        )
    base_url = os.getenv("OLLAMA_HOST") or "http://localhost:11434"
    tags: list[dict[str, Any]] = []
    meta: dict[str, Any] = {}
    if proof.reason not in {"endpoint_not_owned", "unreachable", "status_unavailable", "not_checked"}:
        try:
            tags, raw_meta = _inspect_ollama_tags(base_url, requested_model=requested_model)
            meta = raw_meta or {}
        except Exception:
            tags, meta = [], {}

    selected = requested_model or str(meta.get("selected") or "") or (proof.model or "")
    selected_entry = next((m for m in tags if str(m.get("name") or "") == selected), None)
    if proof.reason == "unreachable":
        state = "unconfigured"
    elif proof.status == "refused":
        state = "blocked"
    elif proof.status == "ready" and selected_entry is not None:
        smoke_status = _check_smoke_staleness(
            receipt, backend="ollama", model_id=selected, context_tokens=context_tokens
        )
        state = "exercised" if smoke_status["tested"] else "loadable"
    elif selected_entry is not None:
        state = "materialized"
    else:
        state = "unconfigured" if proof.reason != "endpoint_not_owned" else "blocked"

    fit = _evaluate_fit(
        model_name=selected,
        tags_entry=selected_entry,
        show_info=meta.get("show"),
        vram=vram,
        context_tokens=context_tokens,
    )
    residency = [
        {
            "model": str(r.get("model") or r.get("name") or ""),
            "size_bytes": int(r.get("size") or 0),
            "size_vram_bytes": int(r.get("size_vram") or 0),
        }
        for r in (meta.get("running") or [])
    ]
    return {
        "backend": "ollama",
        "supported": True,
        "state": state,
        "cloud_admission": "local_only_config"
        if proof.cloud_disabled
        else ("blocked_cloud_or_proxy" if proof.status == "refused" else "unverified"),
        "materialized_models": [str(m.get("name") or "") for m in tags if m.get("name")][:20],
        "selected_model": selected,
        "fit": fit,
        "residency": residency,
        "smoke": _check_smoke_staleness(receipt, backend="ollama", model_id=selected, context_tokens=context_tokens),
        "actionable_refusal": "" if proof.status == "ready" else proof.detail,
    }


def _inspect_native_llama_cpp(
    *,
    skip_connectivity: bool,
    context_tokens: int,
    include_private_paths: bool,
) -> dict[str, Any]:
    receipt_env = os.getenv(LLAMA_CPP_LAUNCH_ENV, "").strip()
    raw_gguf = os.getenv(LLAMA_CPP_MODEL_ENV, "").strip()
    smoke_receipt = load_smoke_receipt("text", "llama_cpp")

    if receipt_env:
        try:
            launch = load_launch_receipt(Path(receipt_env))
            state = "materialized"
            refusal = ""
            if not skip_connectivity:
                try:
                    verify_llama_cpp_admission_sync(launch, verify_hashes=False)
                except OwnedLocalCapacityRefused:
                    raise
                except Exception as exc:
                    raise OwnedLocalCapacityRefused(
                        f"llama.cpp server probe failed: {strip_host_paths(str(exc))}", reason="server_unhealthy"
                    ) from exc
                smoke = _check_smoke_staleness(
                    smoke_receipt,
                    backend="llama_cpp",
                    model_id=launch.model_id,
                    context_tokens=launch.context_tokens,
                )
                state = "exercised" if smoke["tested"] else "loadable"
            else:
                refusal = "Offline (--skip-connectivity): native llama.cpp live server probe skipped."
            return {
                "backend": "llama_cpp",
                "supported": True,
                "state": state,
                "cloud_admission": "pinned_loopback_receipt",
                "selected_model": launch.model_id,
                "shard_count": len(launch.shards),
                "quantization": launch.quantization,
                "fit": {"status": "unknown", "reason": "Manual GGUF telemetry depends on server launch parameters."},
                "smoke": _check_smoke_staleness(
                    smoke_receipt, backend="llama_cpp", model_id=launch.model_id, context_tokens=launch.context_tokens
                ),
                "actionable_refusal": refusal,
            }
        except OwnedLocalCapacityRefused as exc:
            return {
                "backend": "llama_cpp",
                "supported": True,
                "state": "blocked",
                "cloud_admission": "unverified",
                "selected_model": "",
                "fit": {"status": "unknown", "reason": str(exc)},
                "smoke": _check_smoke_staleness(smoke_receipt, backend="llama_cpp", model_id=""),
                "actionable_refusal": str(exc),
            }

    if raw_gguf:
        gguf_path = Path(raw_gguf)
        try:
            shards = discover_gguf_shards(gguf_path)
            return {
                "backend": "llama_cpp",
                "supported": False,
                "state": "materialized",
                "cloud_admission": "unqualified",
                "selected_model": gguf_path.name if not include_private_paths else str(gguf_path),
                "shard_count": len(shards),
                "fit": {
                    "status": "unknown",
                    "reason": "GGUF file exists on disk, but is unqualified without a pinned deepr-llama-cpp-launch-v1 receipt (#474).",
                },
                "smoke": _check_smoke_staleness(smoke_receipt, backend="llama_cpp", model_id=""),
                "actionable_refusal": "GGUF weights materialized without pinned llama.cpp launch receipt; inference refused (#474).",
            }
        except OwnedLocalCapacityRefused as exc:
            return {
                "backend": "llama_cpp",
                "supported": False,
                "state": "blocked",
                "cloud_admission": "unqualified",
                "selected_model": "",
                "fit": {"status": "unknown", "reason": str(exc)},
                "smoke": _check_smoke_staleness(smoke_receipt, backend="llama_cpp", model_id=""),
                "actionable_refusal": str(exc),
            }

    return {
        "backend": "llama_cpp",
        "supported": True,
        "state": "unconfigured",
        "cloud_admission": "not_configured",
        "selected_model": "",
        "fit": {"status": "unknown", "reason": "No pinned deepr-llama-cpp-launch-v1 receipt configured (#474)."},
        "smoke": _check_smoke_staleness(smoke_receipt, backend="llama_cpp", model_id="", context_tokens=context_tokens),
        "actionable_refusal": "",
    }


def _validate_manifest_file(path: Path, *, include_private_paths: bool = False) -> tuple[bool, str, str, str]:
    """Validate Artomate or FLUX.2 SHA-256 local image JSON manifest without network."""
    try:
        raw = path.read_bytes()
        manifest_sha = hashlib.sha256(raw).hexdigest()
        data = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        detail = str(exc) if include_private_paths else strip_host_paths(str(exc))
        return False, "", "", f"Image manifest unreadable: {detail}"
    if not isinstance(data, Mapping):
        return False, "", "", "Image manifest must be a JSON object."

    model_name = str(data.get("model_name") or data.get("model_family") or path.stem)
    listed_files: list[Mapping[str, Any]] = []
    for key in ("base_files", "encoder_files", "assets"):
        val = data.get(key)
        if isinstance(val, list):
            listed_files.extend(item for item in val if isinstance(item, Mapping))
    missing = [
        str(item.get("path") or "<unnamed>") for item in listed_files if not Path(str(item.get("path") or "")).is_file()
    ]
    if missing:
        return False, manifest_sha, model_name, f"Manifest references {len(missing)} missing local asset file(s)."
    return True, manifest_sha, model_name, ""


def _inspect_image_readiness(*, skip_connectivity: bool, include_private_paths: bool = False) -> dict[str, Any]:
    generic_url = os.getenv(LOCAL_IMAGE_URL_ENV, "").strip()
    if generic_url:
        return {
            "modality": "image",
            "backend": "generic_http_blocked",
            "supported": False,
            "state": "blocked",
            "attestation": "refused",
            "model": "",
            "manifest_sha256": "",
            "smoke": _check_smoke_staleness(None, backend="generic_http", model_id=""),
            "actionable_refusal": (
                f"{LOCAL_IMAGE_URL_ENV} remains blocked because a generic loopback URL cannot prove local-only image generation."
            ),
        }

    cli_name = local_image_cli.configured_cli()
    raw_manifest = os.getenv(local_image_cli.LOCAL_IMAGE_MANIFEST_ENV, "").strip()
    if cli_name or raw_manifest:
        smoke_receipt = load_smoke_receipt("image", "local_cli")
        exe_ok = bool(cli_name) and shutil.which(cli_name) is not None
        manifest_ok, manifest_sha, manifest_model, manifest_err = (
            _validate_manifest_file(Path(raw_manifest), include_private_paths=include_private_paths)
            if raw_manifest
            else (True, "", "", "")
        )
        if not exe_ok:
            return {
                "modality": "image",
                "backend": "local_cli",
                "supported": False,
                "state": "blocked",
                "attestation": "operator_attested",
                "model": manifest_model or os.getenv(local_image_cli.LOCAL_IMAGE_MODEL_ENV, ""),
                "manifest_sha256": manifest_sha,
                "smoke": _check_smoke_staleness(
                    smoke_receipt, backend="local_cli", model_id=manifest_model, manifest_sha=manifest_sha
                ),
                "actionable_refusal": f"Local image tool {cli_name or 'unconfigured'} is missing from PATH.",
            }
        if not manifest_ok:
            return {
                "modality": "image",
                "backend": "local_cli",
                "supported": False,
                "state": "blocked",
                "attestation": "operator_attested",
                "model": manifest_model,
                "manifest_sha256": manifest_sha,
                "smoke": _check_smoke_staleness(
                    smoke_receipt, backend="local_cli", model_id=manifest_model, manifest_sha=manifest_sha
                ),
                "actionable_refusal": manifest_err,
            }
        model_id = manifest_model or os.getenv(local_image_cli.LOCAL_IMAGE_MODEL_ENV, "") or "flux2-klein"
        smoke_state = _check_smoke_staleness(
            smoke_receipt, backend="local_cli", model_id=model_id, manifest_sha=manifest_sha
        )
        return {
            "modality": "image",
            "backend": "local_cli",
            "supported": True,
            "state": "exercised" if smoke_state["tested"] else "loadable",
            "attestation": "operator_attested_with_manifest" if manifest_sha else "operator_attested",
            "model": model_id,
            "manifest_sha256": manifest_sha,
            "smoke": smoke_state,
            "actionable_refusal": "",
        }

    if os.getenv(lemonade_image.LEMONADE_URL_ENV, "").strip():
        smoke_receipt = load_smoke_receipt("image", "lemonade")
        if skip_connectivity:
            return {
                "modality": "image",
                "backend": "lemonade",
                "supported": True,
                "state": "unknown",
                "attestation": "attested_local_recipe",
                "model": os.getenv(lemonade_image.LEMONADE_IMAGE_MODEL_ENV, ""),
                "manifest_sha256": "",
                "smoke": _check_smoke_staleness(smoke_receipt, backend="lemonade", model_id=""),
                "actionable_refusal": "Offline (--skip-connectivity): Lemonade server probe skipped.",
            }
        try:
            selection = lemonade_image.attested_model()
        except Exception:
            selection = None
        if selection is None:
            return {
                "modality": "image",
                "backend": "lemonade",
                "supported": False,
                "state": "blocked",
                "attestation": "unverified",
                "model": "",
                "manifest_sha256": "",
                "smoke": _check_smoke_staleness(smoke_receipt, backend="lemonade", model_id=""),
                "actionable_refusal": "No downloaded sd-cpp or thenoise local image model attested by Lemonade.",
            }
        model_id, checkpoint = selection
        smoke_state = _check_smoke_staleness(smoke_receipt, backend="lemonade", model_id=model_id)
        return {
            "modality": "image",
            "backend": "lemonade",
            "supported": True,
            "state": "exercised" if smoke_state["tested"] else "loadable",
            "attestation": "lemonade_attested_checkpoint",
            "model": model_id,
            "checkpoint": checkpoint,
            "manifest_sha256": "",
            "smoke": smoke_state,
            "actionable_refusal": "",
        }

    return {
        "modality": "image",
        "backend": "none",
        "supported": False,
        "state": "unconfigured",
        "attestation": "none",
        "model": "",
        "manifest_sha256": "",
        "smoke": _check_smoke_staleness(None, backend="none", model_id=""),
        "actionable_refusal": "No attested local text-to-image backend configured (optional; text workflows remain usable).",
    }


def collect_local_readiness(
    *,
    skip_connectivity: bool = False,
    model: str | None = None,
    context_tokens: int | None = None,
    include_private_paths: bool = False,
    ollama_generation: OllamaGenerationReadiness | None = None,
) -> dict[str, Any]:
    """Collect separate $0 text and image readiness without running generation."""
    ctx_tokens = context_tokens or default_local_num_ctx()
    vram = VramReport(detail="Skipped in offline mode") if skip_connectivity else collect_vram_report()
    occupancy = (
        LocalCapacityObservation(LocalCapacityState.UNKNOWN, "offline", "Skipped under --skip-connectivity")
        if skip_connectivity
        else probe_local_gpu_occupancy()
    )

    ollama_row = _inspect_ollama_text_backend(
        skip_connectivity=skip_connectivity,
        requested_model=model or os.getenv("DEEPR_LOCAL_MODEL") or None,
        context_tokens=ctx_tokens,
        vram=vram,
        ollama_generation=ollama_generation,
    )
    llama_cpp_row = _inspect_native_llama_cpp(
        skip_connectivity=skip_connectivity,
        context_tokens=ctx_tokens,
        include_private_paths=include_private_paths,
    )
    image_row = _inspect_image_readiness(
        skip_connectivity=skip_connectivity, include_private_paths=include_private_paths
    )

    primary_text = (
        llama_cpp_row
        if ollama_row["state"] in {"unconfigured", "unknown"}
        and llama_cpp_row["state"] not in {"unconfigured", "unknown"}
        else ollama_row
    )
    payload = {
        "schema_version": LOCAL_READINESS_SCHEMA_VERSION,
        "read_only": True,
        "cost_usd": 0.0,
        "generation_executed": False,
        "text_readiness_does_not_imply_image_readiness": True,
        "hardware": {
            "gpu": vram.gpu_name or "unknown",
            "vram_total_bytes": vram.total_bytes,
            "vram_free_bytes": vram.free_bytes,
            "occupancy": occupancy.to_dict(),
        },
        "text": {
            "modality": "text",
            "primary_backend": primary_text["backend"],
            "state": primary_text["state"],
            "backends": [ollama_row, llama_cpp_row],
        },
        "image": image_row,
    }
    return (
        cast(dict[str, Any], sanitize_host_facing_payload(payload, strip_paths=True))
        if not include_private_paths
        else payload
    )


def preview_local_smoke(
    *, modality: str, backend: str, model: str | None = None, context_tokens: int | None = None
) -> dict[str, Any]:
    """Build a bounded $0 smoke preview without executing generation or mutating disk."""
    ctx_tokens = context_tokens or default_local_num_ctx()
    return {
        "schema_version": SMOKE_RECEIPT_SCHEMA_VERSION,
        "mode": "preview",
        "confirm_required": True,
        "modality": modality,
        "backend": backend,
        "model": model or os.getenv("DEEPR_LOCAL_MODEL") or "auto",
        "context_tokens": ctx_tokens if modality == "text" else None,
        "resolution": "1:1" if modality == "image" else None,
        "max_calls": 1,
        "wall_time_limit_seconds": 120 if modality == "text" else 1800,
        "fallback_allowed": False,
        "remote_allowed": False,
        "cost_usd": 0.0,
    }


def _decompress_png_idat(idat_parts: list[bytes], width: int, height: int) -> bool:
    max_raw = min(64 * 1024 * 1024, height * (width * 8 + 1))
    decomp = zlib.decompressobj()
    raw = decomp.decompress(b"".join(idat_parts), max_raw + 1)
    return bool(raw) and len(raw) <= max_raw and not decomp.unconsumed_tail and decomp.eof


def _check_png_bytes(image_bytes: bytes) -> tuple[bool, tuple[int, int] | None]:
    """Validate PNG signature, chunk CRCs, IHDR dimensions, IDAT zlib decode, and IEND."""
    if len(image_bytes) < 24 or not image_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return False, None
    pos = 8
    width = height = 0
    saw_ihdr = saw_idat = saw_iend = False
    idat_parts: list[bytes] = []
    try:
        while pos + 12 <= len(image_bytes):
            length, ctype = struct.unpack(">I4s", image_bytes[pos : pos + 8])
            data_end = pos + 8 + length
            if data_end + 4 > len(image_bytes):
                return False, None
            data = image_bytes[pos + 8 : data_end]
            (crc,) = struct.unpack(">I", image_bytes[data_end : data_end + 4])
            if (zlib.crc32(ctype + data) & 0xFFFFFFFF) != crc:
                return False, None
            if ctype == b"IHDR" and len(data) >= 8:
                width, height = struct.unpack(">II", data[:8])
                saw_ihdr = 0 < width <= 8192 and 0 < height <= 8192
            elif ctype == b"IDAT":
                saw_idat = True
                idat_parts.append(data)
            elif ctype == b"IEND":
                saw_iend = True
                pos = data_end + 4
                break
            pos = data_end + 4
        if not (saw_ihdr and saw_idat and saw_iend and pos == len(image_bytes)):
            return False, None
        return (_decompress_png_idat(idat_parts, width, height), (width, height))
    except (struct.error, zlib.error):
        return False, None


async def _run_text_smoke_async(
    *,
    backend: str,
    model: str | None,
    context_tokens: int,
    allow_busy_gpu: bool,
) -> dict[str, Any]:
    occupancy = probe_local_gpu_occupancy()
    if occupancy.state == LocalCapacityState.BUSY and not allow_busy_gpu:
        receipt = {
            "schema_version": SMOKE_RECEIPT_SCHEMA_VERSION,
            "receipt_id": uuid.uuid4().hex[:16],
            "modality": "text",
            "backend": backend,
            "model": model or "",
            "context_tokens": context_tokens,
            "timestamp": datetime.now(UTC).isoformat(),
            "outcome": "deferred",
            "reason": f"GPU busy ({occupancy.detail})",
            "cancellation_settled": True,
            "cost_usd": 0.0,
        }
        _save_smoke_receipt(receipt)
        return receipt

    prompt = (
        'Source passage [S1]: "Deterministic tests recorded exactly 42 samples in 2026."\n'
        "Return strict JSON with keys: supported_fact (string grounded in S1) and unverified_count (number or null)."
    )
    started = time.monotonic()
    raw_text = ""
    chosen_model = model or ""
    effective_ctx = context_tokens
    vram = collect_vram_report()
    try:
        if backend == "llama_cpp":
            from deepr.backends.llama_cpp import LlamaCppBackend
            from deepr.experts.chat_backends import ExpertChatRequest

            receipt_path = os.getenv(LLAMA_CPP_LAUNCH_ENV, "").strip()
            if not receipt_path:
                raise OwnedLocalCapacityRefused(
                    "llama_cpp smoke requires DEEPR_LLAMA_CPP_LAUNCH_RECEIPT", reason="missing_receipt"
                )
            launch = load_launch_receipt(Path(receipt_path))
            chosen_model = launch.model_id
            effective_ctx = launch.context_tokens
            client_backend = LlamaCppBackend(launch)
            res = await client_backend.complete(
                ExpertChatRequest(
                    model=launch.model_id,
                    messages=[{"role": "user", "content": prompt}],
                    extra={"response_format": {"type": "json_object"}, "max_tokens": 256},
                )
            )
            raw_text = res.text
        else:
            from deepr.backends.local import ollama_chat_client

            if not chosen_model:
                installed = available_local_models()
                chosen_model = installed[0] if installed else ""
            if not chosen_model:
                raise OwnedLocalCapacityRefused(
                    "No materialized local Ollama model available", reason="model_unavailable"
                )
            client = ollama_chat_client()
            resp = await client.chat.completions.create(
                model=chosen_model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=256,
                response_format={"type": "json_object"},
                extra_body={"num_ctx": context_tokens, "think": False},
            )
            raw_text = str(resp.choices[0].message.content or "")
            CostLedger().record_event(
                operation="local_smoke_text",
                provider="local",
                cost_usd=0.0,
                model=chosen_model,
                idempotency_key=f"smoke-text:{uuid.uuid4().hex}",
                source="cli.capacity.smoke_text",
            )
        parsed = json.loads(raw_text)
        valid_json = isinstance(parsed, dict) and bool(parsed.get("supported_fact"))
        outcome = "passed" if valid_json else "failed"
    except Exception as exc:
        receipt = {
            "schema_version": SMOKE_RECEIPT_SCHEMA_VERSION,
            "receipt_id": uuid.uuid4().hex[:16],
            "modality": "text",
            "backend": backend,
            "model": chosen_model,
            "context_tokens": effective_ctx,
            "timestamp": datetime.now(UTC).isoformat(),
            "elapsed_seconds": round(time.monotonic() - started, 3),
            "outcome": "failed",
            "reason": str(exc)[:240],
            "cancellation_settled": True,
            "hardware": {"gpu": vram.gpu_name or "unknown", "vram_free_bytes": vram.free_bytes},
            "cost_usd": 0.0,
        }
        sanitized = cast(dict[str, Any], sanitize_host_facing_payload(receipt, strip_paths=True))
        _save_smoke_receipt(sanitized)
        return sanitized

    receipt = cast(
        dict[str, Any],
        sanitize_host_facing_payload(
            {
                "schema_version": SMOKE_RECEIPT_SCHEMA_VERSION,
                "receipt_id": uuid.uuid4().hex[:16],
                "modality": "text",
                "backend": backend,
                "model": chosen_model,
                "context_tokens": effective_ctx,
                "timestamp": datetime.now(UTC).isoformat(),
                "elapsed_seconds": round(time.monotonic() - started, 3),
                "outcome": outcome,
                "checks": {"structured_json_valid": valid_json, "source_bound_positive": "42" in raw_text},
                "response_sha256": hashlib.sha256(raw_text.encode("utf-8")).hexdigest(),
                "cancellation_settled": True,
                "hardware": {"gpu": vram.gpu_name or "unknown", "vram_free_bytes": vram.free_bytes},
                "cost_usd": 0.0,
                "cost_authority": "owned_local_zero_dollar",
            },
            strip_paths=True,
        ),
    )
    _save_smoke_receipt(receipt)
    return cast(dict[str, Any], receipt)


def run_text_smoke(
    *,
    backend: str = "ollama",
    model: str | None = None,
    context_tokens: int | None = None,
    allow_busy_gpu: bool = False,
) -> dict[str, Any]:
    """Run one bounded $0 text smoke probe and persist scoped receipt."""
    ctx_tokens = context_tokens or default_local_num_ctx()
    return asyncio.run(
        _run_text_smoke_async(
            backend=backend,
            model=model,
            context_tokens=ctx_tokens,
            allow_busy_gpu=allow_busy_gpu,
        )
    )


def run_image_smoke(*, backend: str = "local_cli", allow_busy_gpu: bool = False) -> dict[str, Any]:
    """Run one bounded $0 disposable image smoke probe and persist scoped receipt."""
    occupancy = probe_local_gpu_occupancy()
    if occupancy.state == LocalCapacityState.BUSY and not allow_busy_gpu:
        receipt = {
            "schema_version": SMOKE_RECEIPT_SCHEMA_VERSION,
            "receipt_id": uuid.uuid4().hex[:16],
            "modality": "image",
            "backend": backend,
            "model": "",
            "timestamp": datetime.now(UTC).isoformat(),
            "outcome": "deferred",
            "reason": f"GPU busy ({occupancy.detail})",
            "cancellation_settled": True,
            "cost_usd": 0.0,
        }
        _save_smoke_receipt(receipt)
        return receipt

    started = time.monotonic()
    vram = collect_vram_report()
    prompt = "Simple neutral ceramic cup on a plain wooden workbench, natural overcast window light."
    manifest_raw = os.getenv(local_image_cli.LOCAL_IMAGE_MANIFEST_ENV, "").strip()
    manifest_sha = ""
    manifest_model = ""
    if manifest_raw and Path(manifest_raw).is_file():
        _, manifest_sha, manifest_model, _ = _validate_manifest_file(Path(manifest_raw))
    receipt_id = uuid.uuid4().hex[:16]
    model_id = ""
    dispatched = False
    try:
        if backend == "lemonade":
            sel = lemonade_image.attested_model()
            model_id = sel[0] if sel else ""
            dispatched = True
            img_bytes = lemonade_image.render(prompt)
        elif backend == "local_cli":
            model_id = manifest_model or os.getenv(local_image_cli.LOCAL_IMAGE_MODEL_ENV, "").strip() or "flux2-klein"
            dispatched = True
            img_bytes = local_image_cli.render(prompt)
        else:
            raise ValueError(f"Unsupported image smoke backend {backend!r}; generic local HTTP remains blocked")
        decodable, dims = _check_png_bytes(img_bytes)
        receipt = sanitize_host_facing_payload(
            {
                "schema_version": SMOKE_RECEIPT_SCHEMA_VERSION,
                "receipt_id": receipt_id,
                "modality": "image",
                "backend": backend,
                "model": model_id,
                "manifest_sha256": manifest_sha,
                "timestamp": datetime.now(UTC).isoformat(),
                "elapsed_seconds": round(time.monotonic() - started, 3),
                "outcome": "passed" if decodable else "failed",
                "checks": {
                    "png_decodable": decodable,
                    "byte_len": len(img_bytes),
                    "dimensions": list(dims) if dims else None,
                    "png_sha256": hashlib.sha256(img_bytes).hexdigest(),
                },
                "cancellation_settled": True,
                "hardware": {"gpu": vram.gpu_name or "unknown", "vram_free_bytes": vram.free_bytes},
                "cost_usd": 0.0,
            },
            strip_paths=True,
        )
    except Exception as exc:
        receipt = sanitize_host_facing_payload(
            {
                "schema_version": SMOKE_RECEIPT_SCHEMA_VERSION,
                "receipt_id": receipt_id,
                "modality": "image",
                "backend": backend,
                "model": model_id,
                "manifest_sha256": manifest_sha,
                "timestamp": datetime.now(UTC).isoformat(),
                "elapsed_seconds": round(time.monotonic() - started, 3),
                "outcome": "failed",
                "reason": str(exc)[:240],
                "cancellation_settled": True,
                "cost_usd": 0.0,
            },
            strip_paths=True,
        )
    if dispatched:
        CostLedger().record_event(
            operation="local_smoke_image",
            provider=f"local_{backend}",
            cost_usd=0.0,
            model=model_id or backend,
            request_id=receipt_id,
            idempotency_key=f"smoke-image:{receipt_id}",
            source="cli.capacity.smoke_image",
            metadata={"backend": backend, "outcome": receipt["outcome"]},
            require_fsync=True,
        )
    _save_smoke_receipt(receipt)
    return cast(dict[str, Any], receipt)


__all__ = [
    "LLAMA_CPP_LAUNCH_ENV",
    "LLAMA_CPP_MODEL_ENV",
    "LOCAL_READINESS_SCHEMA_VERSION",
    "SMOKE_RECEIPT_SCHEMA_VERSION",
    "collect_local_readiness",
    "load_smoke_receipt",
    "preview_local_smoke",
    "run_image_smoke",
    "run_text_smoke",
]
