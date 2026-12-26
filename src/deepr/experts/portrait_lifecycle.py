"""Qualified $0 self-described portrait lifecycle, PNG verification, and receipts (#480)."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import struct
import zlib
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from deepr.experts.expert_layout import canonical_expert_dir, part_in
from deepr.experts.expert_profile_card import PortraitBrief
from deepr.experts.paths import expert_names_lock
from deepr.security.output_safety import sanitize_host_facing_payload
from deepr.utils.atomic_io import atomic_write_json

PORTRAIT_READINESS_SCHEMA_VERSION = "deepr-portrait-readiness-v1"
PORTRAIT_RECEIPT_SCHEMA_VERSION = "deepr-portrait-receipt-v1"
_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_RECEIPT_FILENAME = "portrait_receipt.json"


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _iter_png_chunks(data: bytes) -> tuple[list[tuple[bytes, bytes]], str]:
    offset = 8
    chunks: list[tuple[bytes, bytes]] = []
    while offset + 12 <= len(data):
        length = struct.unpack(">I", data[offset : offset + 4])[0]
        ctype = data[offset + 4 : offset + 8]
        payload_end = offset + 8 + length
        if payload_end + 4 > len(data):
            return [], "Truncated PNG chunk."
        payload = bytes(data[offset + 8 : payload_end])
        expected_crc = struct.unpack(">I", data[payload_end : payload_end + 4])[0]
        if (zlib.crc32(ctype + payload) & 0xFFFFFFFF) != expected_crc:
            return [], f"PNG CRC mismatch in chunk {ctype!r}."
        chunks.append((ctype, payload))
        offset = payload_end + 4
        if ctype == b"IEND":
            return chunks, ""
    return chunks, ""


def validate_png_bytes(data: bytes) -> dict[str, Any]:
    """Validate PNG signature, chunk CRCs, IHDR geometry, IDAT stream, and IEND cleanly."""
    if not isinstance(data, (bytes, bytearray)) or len(data) < 24 or data[:8] != _PNG_SIGNATURE:
        return {"valid": False, "error": "Output is missing the PNG file header signature."}
    chunks, chunk_err = _iter_png_chunks(bytes(data))
    if chunk_err:
        return {"valid": False, "error": chunk_err}
    if not chunks or chunks[0][0] != b"IHDR" or len(chunks[0][1]) != 13 or chunks[-1][0] != b"IEND":
        return {"valid": False, "error": "PNG structure missing IHDR or IEND."}
    width, height = struct.unpack(">II", chunks[0][1][:8])
    if width <= 0 or height <= 0 or width > 8192 or height > 8192:
        return {"valid": False, "error": "PNG dimensions are out of supported bounds."}
    idat_bytes = b"".join(payload for ctype, payload in chunks if ctype == b"IDAT")
    if not idat_bytes:
        return {"valid": False, "error": "PNG contains no compressed image data (IDAT)."}
    try:
        max_raw = min(64 * 1024 * 1024, height * (width * 8 + 1))
        decomp = zlib.decompressobj()
        raw = decomp.decompress(idat_bytes, max_raw + 1)
    except zlib.error as exc:
        return {"valid": False, "error": f"PNG image data stream is corrupt: {exc}"}
    if not raw:
        return {"valid": False, "error": "Decoded PNG pixel payload is empty."}
    if len(raw) > max_raw or decomp.unconsumed_tail or not decomp.eof:
        return {"valid": False, "error": "PNG image data exceeds safe decompressed bounds."}
    return {
        "valid": True,
        "width": int(width),
        "height": int(height),
        "byte_length": len(data),
        "sha256": hashlib.sha256(bytes(data)).hexdigest(),
    }


def _read_self_card(directory: Path) -> tuple[dict[str, Any] | None, str]:
    self_path = part_in(directory, "self")
    if not self_path.exists():
        return None, "absent"
    if self_path.is_symlink() or self_path.resolve().parent != directory.resolve():
        return None, "malformed"
    try:
        data = json.loads(self_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None, "malformed"
    if not isinstance(data, dict):
        return None, "malformed"
    return data, "present"


def compute_card_revision_hash(card_data: Mapping[str, Any]) -> str:
    """Return a deterministic SHA-256 hash of the card's identity and appearance fields."""
    relevant = {
        "chosen_name": str(card_data.get("chosen_name") or ""),
        "standpoint": str(card_data.get("standpoint") or ""),
        "voice": str(card_data.get("voice") or ""),
        "appearance": str(card_data.get("appearance") or ""),
        "portrait_brief": card_data.get("portrait_brief"),
        "identity_status": str(card_data.get("identity_status") or ""),
    }
    return hashlib.sha256(json.dumps(relevant, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def _resolve_portrait_file(expert_name: str, *, portraits_dir: Path | None) -> Path | None:
    from deepr.experts.portraits import _resolve_output_dir
    from deepr.utils.security import reserved_windows_device_stem

    root = _resolve_output_dir(portraits_dir)
    safe = (
        "".join(c if c.isalnum() or c in "-_ " else "" for c in expert_name).strip().replace(" ", "-").lower()
        or "portrait"
    )
    if reserved_windows_device_stem(safe):
        safe = f"expert-{safe}"
    candidate = root / f"{safe}.png"
    return candidate if candidate.exists() and candidate.is_file() else None


def _read_receipt(directory: Path) -> dict[str, Any] | None:
    path = directory / _RECEIPT_FILENAME
    if path.is_symlink() or not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None
    if not isinstance(data, dict) or data.get("schema_version") != PORTRAIT_RECEIPT_SCHEMA_VERSION:
        return None
    return data


def _detect_local_backend_status() -> dict[str, Any]:
    from deepr.experts import lemonade_image, local_image_cli
    from deepr.experts.portraits import LOCAL_IMAGE_URL_ENV

    if local_image_cli.is_available():
        manifest_raw = os.getenv(local_image_cli.LOCAL_IMAGE_MANIFEST_ENV, "").strip()
        model_label = os.getenv(local_image_cli.LOCAL_IMAGE_MODEL_ENV, "").strip() or "flux2-klein"
        manifest_sha = ""
        manifest_valid = True
        if manifest_raw:
            candidate = Path(manifest_raw)
            manifest_valid = candidate.is_absolute() and candidate.is_file()
            if manifest_valid:
                try:
                    manifest_bytes = candidate.read_bytes()
                    manifest_sha = hashlib.sha256(manifest_bytes).hexdigest()
                    parsed = json.loads(manifest_bytes.decode("utf-8"))
                    if isinstance(parsed, dict) and parsed.get("model_name"):
                        model_label = str(parsed["model_name"])
                except (OSError, ValueError):
                    manifest_valid = False
        return {
            "backend": "local_cli",
            "backend_status": "attested_local_cli" if manifest_valid else "invalid_config",
            "cost_scope": "operator_attested" if manifest_valid else "blocked",
            "model_id": model_label,
            "manifest_sha256": manifest_sha,
            "blocked_reason": "" if manifest_valid else "Invalid local image manifest configuration.",
        }

    lemonade_url = os.getenv(lemonade_image.LEMONADE_URL_ENV, "").strip()
    if lemonade_url:
        if lemonade_image.is_available():
            attested = lemonade_image.attested_model()
            resolved_model = (
                attested[0]
                if attested is not None
                else (os.getenv(lemonade_image.LEMONADE_IMAGE_MODEL_ENV, "").strip() or "lemonade")
            )
            return {
                "backend": "lemonade",
                "backend_status": "verified_lemonade",
                "cost_scope": "measured_verified",
                "model_id": resolved_model,
                "manifest_sha256": "",
                "blocked_reason": "",
            }
        return {
            "backend": "lemonade",
            "backend_status": "model_missing",
            "cost_scope": "blocked",
            "model_id": os.getenv(lemonade_image.LEMONADE_IMAGE_MODEL_ENV, "").strip(),
            "manifest_sha256": "",
            "blocked_reason": "Lemonade local server or requested model checkpoint is not verified.",
        }

    generic_url = os.getenv(LOCAL_IMAGE_URL_ENV, "").strip()
    if generic_url:
        return {
            "backend": "local",
            "backend_status": "blocked_generic_loopback",
            "cost_scope": "blocked",
            "model_id": "",
            "manifest_sha256": "",
            "blocked_reason": "Generic DEEPR_LOCAL_IMAGE_URL stays blocked because loopback proxies cannot prove $0 local execution.",
        }

    return {
        "backend": "none",
        "backend_status": "none",
        "cost_scope": "blocked",
        "model_id": "",
        "manifest_sha256": "",
        "blocked_reason": "No attested or verified $0 local image backend is configured.",
    }


def _evaluate_card_description(
    card_data: Mapping[str, Any] | None, file_state: str
) -> tuple[str, PortraitBrief | None, str]:
    if file_state != "present" or card_data is None:
        return file_state, None, ""
    appearance = str(card_data.get("appearance") or "").strip()
    brief = PortraitBrief.from_dict(card_data.get("portrait_brief"))
    if brief is not None:
        if brief.declined:
            return "declined", brief, ""
        if brief.is_ambiguous() and not appearance:
            return "ambiguous_description", brief, brief.clarification_reason
        if brief.has_explicit_subject() or appearance:
            return "ready", brief, appearance
        return "no_appearance", brief, ""
    if appearance:
        return "ready", None, appearance
    return "no_appearance", None, ""


def _brief_clauses(parsed: PortraitBrief, style_text: str) -> list[str]:
    direct = (
        (parsed.subject, "{}"),
        (parsed.visible_features, "{}"),
        (parsed.attire, "Wearing or adorned with {}"),
        (parsed.expression_pose, "{}"),
        (parsed.surroundings, "Setting: {}"),
    )
    clauses = [fmt.format(val.rstrip(" .,;:")) for val, fmt in direct if val]
    clauses.append(f"Style: {style_text.rstrip(' .,;:')}")
    if parsed.avoid:
        clauses.append(f"Avoid: {', '.join(item.rstrip(' .,;:') for item in parsed.avoid)}")
    clauses.append("No text or watermarks")
    return clauses


def build_portrait_prompt_from_brief(
    brief: PortraitBrief | Mapping[str, Any],
    *,
    style: str | None = None,
) -> tuple[str, str]:
    """Build a direct subject-first prompt honoring non-human/abstract descriptions."""
    parsed = brief if isinstance(brief, PortraitBrief) else PortraitBrief.from_dict(dict(brief))
    if parsed is None:
        raise ValueError("No structured portrait brief was supplied.")
    if parsed.declined:
        raise ValueError("Specialist explicitly declined a portrait.")
    if parsed.is_ambiguous():
        raise ValueError("Portrait description is ambiguous; ask for clarification or allow decline.")
    if not parsed.has_explicit_subject():
        raise ValueError("Portrait brief lacks subject or visible features.")

    from deepr.experts.portraits import portrait_style

    prompt = ". ".join(_brief_clauses(parsed, parsed.visual_style or portrait_style(style))) + "."
    return prompt, hashlib.sha256(prompt.encode("utf-8")).hexdigest()


def inspect_portrait_readiness(
    expert_name: str,
    *,
    directory: Path | None = None,
    portraits_dir: Path | None = None,
    include_private_paths: bool = False,
) -> dict[str, Any]:
    """Inspect portrait card, local backend attestation/proof, and existing image read-only."""
    root = directory if directory is not None else canonical_expert_dir(expert_name)
    card_data, file_state = _read_self_card(root)
    card_status, brief, appearance = _evaluate_card_description(card_data, file_state)
    current_card_hash = compute_card_revision_hash(card_data) if card_data is not None else ""
    backend_info = _detect_local_backend_status()
    receipt = _read_receipt(root)
    portrait_file = _resolve_portrait_file(expert_name, portraits_dir=portraits_dir)

    image_status = "absent"
    image_meta: dict[str, Any] = {"sha256": "", "bytes": 0, "width": 0, "height": 0}
    if portrait_file is not None:
        png_check = validate_png_bytes(portrait_file.read_bytes())
        if png_check.get("valid"):
            image_status = "present"
            image_meta = {
                "sha256": png_check["sha256"],
                "bytes": png_check["byte_length"],
                "width": png_check["width"],
                "height": png_check["height"],
            }
        else:
            image_status = "invalid"

    bound_hash = str((receipt or {}).get("card_revision_hash") or "")
    card_updated_since_render = bool(bound_hash and current_card_hash and bound_hash != current_card_hash)
    if image_status == "present" and card_updated_since_render:
        image_status = "stale_card_update"

    next_commands: list[str] = []
    if card_status in {"absent", "no_appearance"}:
        next_commands.append(f'deepr expert profile "{expert_name}" --local --milestone')
    elif card_status == "ambiguous_description":
        next_commands.append(f'deepr expert profile "{expert_name}" --local --milestone')
    elif card_status == "ready" and backend_info["cost_scope"] != "blocked":
        next_commands.append(f'deepr expert portrait "{expert_name}" --preview')

    payload: dict[str, Any] = {
        "schema_version": PORTRAIT_READINESS_SCHEMA_VERSION,
        "expert_name": expert_name,
        "read_only": True,
        "cost_usd": 0.0,
        "generation_executed": False,
        "card_status": card_status,
        "current_card_hash": current_card_hash,
        "appearance": appearance or (brief.subject if brief else ""),
        "portrait_brief": brief.to_dict() if brief is not None else None,
        "backend": backend_info["backend"],
        "backend_status": backend_info["backend_status"],
        "cost_scope": backend_info["cost_scope"],
        "model_id": backend_info["model_id"],
        "manifest_sha256": backend_info["manifest_sha256"],
        "blocked_reason": backend_info["blocked_reason"],
        "image_status": image_status,
        "image": image_meta,
        "bound_card_hash": bound_hash,
        "card_updated_since_render": card_updated_since_render,
        "receipt": receipt,
        "next_commands": next_commands,
    }
    return payload if include_private_paths else sanitize_host_facing_payload(payload)


def preview_portrait_render(
    expert_name: str,
    *,
    provider: str | None = None,
    style: str | None = None,
    directory: Path | None = None,
    portraits_dir: Path | None = None,
) -> dict[str, Any]:
    """Build a $0 render preview without allocating GPU work or writing files."""
    readiness = inspect_portrait_readiness(
        expert_name, directory=directory, portraits_dir=portraits_dir, include_private_paths=False
    )
    prompt = ""
    prompt_sha256 = ""
    eligible = readiness["card_status"] == "ready" and readiness["cost_scope"] != "blocked"
    reason = readiness["blocked_reason"]
    if provider is not None and provider != readiness["backend"]:
        eligible = False
        reason = (
            f"Requested local portrait provider '{provider}' is not active/verified (active: '{readiness['backend']}')."
        )
    if readiness["card_status"] == "ready":
        brief = PortraitBrief.from_dict(readiness.get("portrait_brief"))
        if brief is not None and brief.has_explicit_subject() and not brief.is_ambiguous():
            prompt, prompt_sha256 = build_portrait_prompt_from_brief(brief, style=style)
        else:
            from deepr.experts.portraits import _build_prompt

            prompt = _build_prompt(expert_name, None, None, style=style, appearance=readiness["appearance"])
            prompt_sha256 = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
    elif not reason:
        reason = f"Card status is '{readiness['card_status']}'."

    return {
        "schema_version": PORTRAIT_READINESS_SCHEMA_VERSION,
        "mode": "preview",
        "expert_name": expert_name,
        "eligible": bool(eligible),
        "reason": reason,
        "card_revision_hash": readiness["current_card_hash"],
        "prompt": prompt,
        "prompt_sha256": prompt_sha256,
        "backend": provider or readiness["backend"],
        "model_id": readiness["model_id"],
        "manifest_sha256": readiness["manifest_sha256"],
        "cost_scope": readiness["cost_scope"],
        "estimated_cost_usd": 0.0,
    }


def _archive_file_if_present(target: Path) -> str:
    if not target.exists():
        return ""
    archive_dir = target.parent / "archive"
    archive_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    archived = archive_dir / f"{target.stem}-{stamp}{target.suffix}"
    shutil.copy2(target, archived)
    return archived.name


def render_qualified_local_portrait(
    expert_name: str,
    *,
    store: Any | None = None,
    provider: str | None = None,
    style: str | None = None,
    force: bool = False,
    renderer: Callable[[str], bytes] | None = None,
    directory: Path | None = None,
    portraits_dir: Path | None = None,
) -> dict[str, Any]:
    """Render and verify one $0 self-described portrait with card-revision binding."""
    from deepr.experts.portraits import _dispatch, _resolve_output_dir
    from deepr.observability.cost_ledger import CostLedger
    from deepr.utils.atomic_io import atomic_write_bytes
    from deepr.utils.security import reserved_windows_device_stem

    root = directory if directory is not None else canonical_expert_dir(expert_name)
    readiness = inspect_portrait_readiness(
        expert_name, directory=root, portraits_dir=portraits_dir, include_private_paths=False
    )
    if readiness["card_status"] != "ready":
        raise RuntimeError(f"Portrait refused: card status is '{readiness['card_status']}'.")
    chosen_provider = provider or readiness["backend"]
    if (
        chosen_provider not in {"local_cli", "lemonade"}
        or chosen_provider != readiness["backend"]
        or readiness["cost_scope"] == "blocked"
    ):
        raise RuntimeError(
            readiness["blocked_reason"]
            or f"Local-only portrait provider '{chosen_provider}' is not verified (active: '{readiness['backend']}')."
        )

    out_dir = _resolve_output_dir(portraits_dir)
    safe = (
        "".join(c if c.isalnum() or c in "-_ " else "" for c in expert_name).strip().replace(" ", "-").lower()
        or "portrait"
    )
    if reserved_windows_device_stem(safe):
        safe = f"expert-{safe}"
    target_path = out_dir / f"{safe}.png"
    if target_path.exists() and not force:
        raise RuntimeError("Existing portrait present; pass force=True for intentional replacement.")

    preview = preview_portrait_render(
        expert_name, provider=chosen_provider, style=style, directory=root, portraits_dir=portraits_dir
    )
    initial_hash = str(readiness["current_card_hash"])
    raw_bytes = (
        renderer(preview["prompt"])
        if renderer is not None
        else _run_async_dispatch(_dispatch, chosen_provider, preview["prompt"])
    )
    png_info = validate_png_bytes(raw_bytes)
    if not png_info.get("valid"):
        raise RuntimeError(f"Generated image rejected before promotion: {png_info.get('error')}")

    with expert_names_lock(root.parent):
        latest_card, latest_state = _read_self_card(root)
        latest_hash = (
            compute_card_revision_hash(latest_card) if latest_card is not None and latest_state == "present" else ""
        )
        if latest_hash != initial_hash:
            raise RuntimeError("Specialist card changed during portrait rendering; existing portrait preserved.")
        out_dir.mkdir(parents=True, exist_ok=True)
        archived_name = _archive_file_if_present(target_path)
        atomic_write_bytes(target_path, raw_bytes, fsync=True, fsync_parent=True)

    CostLedger().record_event(
        operation="portrait_render",
        provider=f"local_{chosen_provider}",
        cost_usd=0.0,
        model=str(readiness["model_id"] or chosen_provider),
        request_id=initial_hash[:16],
        idempotency_key=f"portrait:{expert_name}:{initial_hash[:16]}:{png_info['sha256'][:12]}",
        source="experts.portrait_lifecycle",
        metadata={"backend": chosen_provider, "image_sha256": png_info["sha256"]},
        require_fsync=True,
    )

    portrait_url = f"/portraits/{target_path.name}"
    if store is not None:
        loaded = store.load(expert_name)
        if loaded is not None:
            loaded.portrait_url = portrait_url
            store.save(loaded)

    receipt = {
        "schema_version": PORTRAIT_RECEIPT_SCHEMA_VERSION,
        "expert_name": expert_name,
        "rendered_at": _utc_now_iso(),
        "card_revision_hash": initial_hash,
        "appearance_text": readiness["appearance"],
        "prompt": preview["prompt"],
        "prompt_sha256": preview["prompt_sha256"],
        "backend": chosen_provider,
        "model_id": readiness["model_id"],
        "manifest_sha256": readiness["manifest_sha256"],
        "cost_scope": readiness["cost_scope"],
        "cost_usd": 0.0,
        "image_sha256": png_info["sha256"],
        "image_bytes": png_info["byte_length"],
        "width": png_info["width"],
        "height": png_info["height"],
        "archived_prior_filename": archived_name,
        "portrait_url": portrait_url,
    }
    atomic_write_json(root / _RECEIPT_FILENAME, receipt, fsync=True, fsync_parent=True)
    return sanitize_host_facing_payload(receipt)


def _run_async_dispatch(dispatch_fn: Callable[[str, str], Any], provider: str, prompt: str) -> bytes:
    import asyncio

    return asyncio.run(dispatch_fn(provider, prompt))
