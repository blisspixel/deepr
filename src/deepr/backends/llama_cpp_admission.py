"""Fail-closed admission and pinned launch verification for native llama.cpp (#474).

Validates a physically local single-model ``llama-server`` process before any
completion runs:

1. Loopback-only HTTP endpoint via ``validate_owned_local_http_url`` (no DNS,
   no credentials, no queries/fragments, no redirects, ``trust_env=False``).
2. Regular executable binary and all GGUF model files (including split GGUF
   shards such as ``*-00001-of-00002.gguf``) match pinned SHA-256 digests.
3. Live local PID verification confirms the expected binary/process owns execution
   where inspectable on the host OS, without touching unrelated processes.
4. Server introspection (``/health``, ``/props``, ``/v1/models``) proves direct
   single-model execution and refuses router mode, multi-model serving, or
   remote/tool/MCP modes.

A manually started unknown loopback server without a valid pinned receipt stays
unverified and refused rather than fabricating local-only proof.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from deepr.backends.capacity import OwnedLocalCapacityRefused, validate_owned_local_http_url
from deepr.utils.atomic_io import atomic_write_json

LLAMA_CPP_LAUNCH_RECEIPT_SCHEMA_VERSION = "deepr-llama-cpp-launch-v1"
DEFAULT_LLAMA_CPP_TIMEOUT_S = 120.0
_HASH_CHUNK_BYTES = 8 * 1024 * 1024
_SPLIT_GGUF_RE = re.compile(r"^(?P<stem>.+)-(?P<idx>\d{5})-of-(?P<total>\d{5})\.gguf$", re.IGNORECASE)
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class LlamaCppAdmissionError(OwnedLocalCapacityRefused):
    """Raised when a native llama.cpp runtime fails fail-closed local admission."""


@dataclass(frozen=True)
class ModelShardPin:
    """Pinned identity for one regular GGUF file or split shard."""

    path: str
    sha256: str
    size_bytes: int


@dataclass(frozen=True)
class LlamaCppLaunchReceipt:
    """Pinned launch receipt authorizing one local single-model llama.cpp server."""

    schema_version: str
    base_url: str
    pid: int
    executable_path: str
    executable_sha256: str
    model_id: str
    quantization: str
    context_tokens: int
    shards: tuple[ModelShardPin, ...]
    created_at: str
    expires_at: str = ""
    template: str = ""
    host_process_verified: bool = True

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["shards"] = [asdict(shard) for shard in self.shards]
        return payload


ProcessVerifier = Callable[[int, Path], bool]


def sha256_file(path: Path) -> str:
    """Stream SHA-256 hex digest of a regular file without loading whole weights in RAM."""
    if path.is_symlink() or not path.is_file():
        raise LlamaCppAdmissionError(f"Expected regular non-symlink file: {path.name}", reason="invalid_file")
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(_HASH_CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest()


def _parse_expiry(value: str) -> datetime:
    try:
        expiry = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise LlamaCppAdmissionError(
            "Launch receipt has invalid expires_at timestamp", reason="malformed_receipt"
        ) from exc
    if expiry.tzinfo is None:
        raise LlamaCppAdmissionError(
            "Launch receipt expires_at must include a timezone offset", reason="malformed_receipt"
        )
    return expiry


def discover_gguf_shards(model_path: Path) -> tuple[Path, ...]:
    """Return every GGUF shard required for ``model_path`` in canonical order."""
    if model_path.is_symlink() or not model_path.is_file():
        raise LlamaCppAdmissionError(
            f"GGUF file does not exist as a regular file: {model_path.name}", reason="missing_model"
        )
    match = _SPLIT_GGUF_RE.match(model_path.name)
    if match is None:
        return (model_path,)
    stem = match.group("stem")
    idx = int(match.group("idx"))
    total_str = match.group("total")
    total = int(total_str)
    if total < 2 or total > 512 or idx < 1 or idx > total:
        raise LlamaCppAdmissionError("Split GGUF shard indices are out of bounds", reason="invalid_model_shards")
    suffix = model_path.suffix or ".gguf"
    shards: list[Path] = []
    missing: list[str] = []
    for index in range(1, total + 1):
        shard = model_path.with_name(f"{stem}-{index:05d}-of-{total_str}{suffix}")
        if shard.is_symlink() or not shard.is_file():
            missing.append(shard.name)
        else:
            shards.append(shard)
    if missing:
        raise LlamaCppAdmissionError(
            f"Missing split GGUF shard(s): {', '.join(missing)}",
            reason="missing_model_shard",
        )
    return tuple(shards)


def build_pinned_launch_receipt(
    *,
    base_url: str,
    pid: int,
    executable_path: Path,
    model_path: Path,
    model_id: str,
    context_tokens: int,
    quantization: str = "unknown",
    expires_at: str = "",
    template: str = "",
    hash_files: bool = True,
) -> LlamaCppLaunchReceipt:
    """Create a pinned launch receipt from verified regular binary and GGUF shards."""
    owned_url = validate_llama_cpp_url(base_url)
    if isinstance(pid, bool) or pid <= 0:
        raise LlamaCppAdmissionError("Launch receipt requires a positive local PID", reason="invalid_pid")
    if isinstance(context_tokens, bool) or context_tokens < 256:
        raise LlamaCppAdmissionError("Context tokens must be at least 256", reason="invalid_context")
    if not model_id.strip():
        raise LlamaCppAdmissionError("Pinned model_id must be non-empty", reason="invalid_model_id")
    if expires_at:
        _parse_expiry(expires_at)

    if executable_path.is_symlink() or not executable_path.is_file():
        raise LlamaCppAdmissionError(
            "llama-server executable must be a regular non-symlink file", reason="invalid_binary"
        )
    try:
        exec_resolved = executable_path.resolve(strict=True)
    except OSError as exc:
        raise LlamaCppAdmissionError("llama-server executable could not be resolved", reason="invalid_binary") from exc
    if exec_resolved.is_symlink() or not exec_resolved.is_file():
        raise LlamaCppAdmissionError(
            "llama-server executable must be a regular non-symlink file", reason="invalid_binary"
        )
    exec_sha = sha256_file(exec_resolved) if hash_files else ("0" * 64)

    if model_path.is_symlink() or not model_path.is_file():
        raise LlamaCppAdmissionError(
            f"GGUF file does not exist as a regular file: {model_path.name}", reason="missing_model"
        )
    try:
        model_resolved = model_path.resolve(strict=True)
    except OSError as exc:
        raise LlamaCppAdmissionError(
            f"GGUF file path could not be resolved: {model_path.name}", reason="missing_model"
        ) from exc
    shard_paths = discover_gguf_shards(model_resolved)
    shard_pins = tuple(
        ModelShardPin(
            path=str(shard),
            sha256=sha256_file(shard) if hash_files else ("0" * 64),
            size_bytes=shard.stat().st_size,
        )
        for shard in shard_paths
    )
    return LlamaCppLaunchReceipt(
        schema_version=LLAMA_CPP_LAUNCH_RECEIPT_SCHEMA_VERSION,
        base_url=owned_url,
        pid=pid,
        executable_path=str(exec_resolved),
        executable_sha256=exec_sha,
        model_id=model_id.strip(),
        quantization=quantization.strip() or "unknown",
        context_tokens=int(context_tokens),
        shards=shard_pins,
        created_at=datetime.now(UTC).isoformat(),
        expires_at=expires_at,
        template=template,
    )


def save_launch_receipt(receipt: LlamaCppLaunchReceipt, path: Path) -> None:
    """Atomically persist a pinned launch receipt."""
    atomic_write_json(path, receipt.to_dict(), fsync=True, fsync_parent=True)


def _parse_shard_pin(raw: Mapping[str, Any]) -> ModelShardPin:
    shard_path = str(raw.get("path") or "").strip()
    shard_sha = str(raw.get("sha256") or "").strip().lower()
    size_bytes = raw.get("size_bytes")
    if (
        not shard_path
        or not _SHA256_RE.match(shard_sha)
        or isinstance(size_bytes, bool)
        or not isinstance(size_bytes, int)
        or size_bytes <= 0
    ):
        raise LlamaCppAdmissionError("Malformed shard pin inside launch receipt", reason="malformed_receipt")
    return ModelShardPin(path=shard_path, sha256=shard_sha, size_bytes=size_bytes)


def load_launch_receipt(path: Path) -> LlamaCppLaunchReceipt:
    """Load and structurally validate a pinned llama.cpp launch receipt."""
    if path.is_symlink() or not path.is_file():
        raise LlamaCppAdmissionError("Launch receipt file does not exist", reason="missing_receipt")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        raise LlamaCppAdmissionError(f"Unreadable launch receipt: {exc}", reason="malformed_receipt") from exc
    if not isinstance(payload, dict) or payload.get("schema_version") != LLAMA_CPP_LAUNCH_RECEIPT_SCHEMA_VERSION:
        raise LlamaCppAdmissionError("Unsupported launch receipt schema_version", reason="malformed_receipt")

    raw_shards = payload.get("shards")
    if not isinstance(raw_shards, list) or not raw_shards:
        raise LlamaCppAdmissionError("Launch receipt must declare at least one model shard", reason="malformed_receipt")
    shards = tuple(_parse_shard_pin(item) for item in raw_shards if isinstance(item, dict))
    if len(shards) != len(raw_shards):
        raise LlamaCppAdmissionError("Launch receipt contains non-object shard entries", reason="malformed_receipt")

    exec_sha = str(payload.get("executable_sha256") or "").strip().lower()
    exec_path_str = str(payload.get("executable_path") or "").strip()
    model_id_str = str(payload.get("model_id") or "").strip()
    expires_at_str = str(payload.get("expires_at") or "").strip()
    pid = payload.get("pid")
    ctx = payload.get("context_tokens")
    if (
        not exec_path_str
        or not model_id_str
        or not _SHA256_RE.match(exec_sha)
        or isinstance(pid, bool)
        or not isinstance(pid, int)
        or pid <= 0
        or isinstance(ctx, bool)
        or not isinstance(ctx, int)
        or ctx < 256
    ):
        raise LlamaCppAdmissionError(
            "Launch receipt missing valid executable path/hash, model_id, PID, or context",
            reason="malformed_receipt",
        )
    if expires_at_str:
        _parse_expiry(expires_at_str)

    return LlamaCppLaunchReceipt(
        schema_version=LLAMA_CPP_LAUNCH_RECEIPT_SCHEMA_VERSION,
        base_url=validate_llama_cpp_url(str(payload.get("base_url") or "")),
        pid=pid,
        executable_path=exec_path_str,
        executable_sha256=exec_sha,
        model_id=model_id_str,
        quantization=str(payload.get("quantization") or "unknown").strip(),
        context_tokens=ctx,
        shards=shards,
        created_at=str(payload.get("created_at") or ""),
        expires_at=expires_at_str,
        template=str(payload.get("template") or ""),
        host_process_verified=bool(payload.get("host_process_verified", True)),
    )


def validate_llama_cpp_url(value: str) -> str:
    """Require a literal loopback HTTP(S) root without credentials, query, or /v1 suffix ambiguity."""
    try:
        checked = validate_owned_local_http_url(
            value,
            service_name="llama.cpp",
            allowed_paths=frozenset({"", "/v1"}),
        )
    except ValueError as exc:
        raise LlamaCppAdmissionError(str(exc), reason="endpoint_not_owned") from exc
    return checked[:-3] if checked.endswith("/v1") else checked


def default_process_verifier(pid: int, executable_path: Path) -> bool:
    """Check whether local ``pid`` is alive and running ``executable_path`` without shelling out."""
    if pid <= 0:
        return False
    expected_name = executable_path.name.casefold()
    if os.name == "nt":
        return _verify_windows_pid(pid, executable_path, expected_name)
    proc_exe = Path(f"/proc/{pid}/exe")
    try:
        if proc_exe.exists():
            return proc_exe.resolve(strict=True) == executable_path.resolve(strict=True)
    except OSError:
        return False
    return False


def _verify_windows_pid(pid: int, executable_path: Path, expected_name: str) -> bool:
    import ctypes
    from ctypes import wintypes

    kernel32 = getattr(ctypes, "windll", None)
    if kernel32 is None:
        return False
    k32 = kernel32.kernel32
    try:
        k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        k32.OpenProcess.restype = wintypes.HANDLE
        k32.QueryFullProcessImageNameW.argtypes = [
            wintypes.HANDLE,
            wintypes.DWORD,
            wintypes.LPWSTR,
            ctypes.POINTER(wintypes.DWORD),
        ]
        k32.QueryFullProcessImageNameW.restype = wintypes.BOOL
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        k32.CloseHandle.restype = wintypes.BOOL
    except AttributeError:
        pass
    process_query_limited_information = 0x1000
    handle = k32.OpenProcess(process_query_limited_information, False, int(pid))
    if not handle:
        return False
    try:
        buf_len = wintypes.DWORD(4096)
        buf = ctypes.create_unicode_buffer(buf_len.value)
        ok = k32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(buf_len))
        if not ok:
            return False
        observed = buf.value.strip()
        if not observed:
            return False
        try:
            return Path(observed).resolve(strict=True) == executable_path.resolve(strict=True)
        except OSError:
            return False
    finally:
        k32.CloseHandle(handle)


def _verify_single_shard(pin: ModelShardPin, *, verify_hashes: bool) -> None:
    shard_path = Path(pin.path)
    if shard_path.is_symlink() or not shard_path.is_file():
        raise LlamaCppAdmissionError(f"Pinned shard missing: {shard_path.name}", reason="missing_model_shard")
    if shard_path.stat().st_size != pin.size_bytes:
        raise LlamaCppAdmissionError(f"Pinned shard size changed: {shard_path.name}", reason="shard_mismatch")
    if verify_hashes and sha256_file(shard_path) != pin.sha256:
        raise LlamaCppAdmissionError(f"Pinned shard hash mismatch: {shard_path.name}", reason="shard_hash_mismatch")


def check_receipt_expiry(receipt: LlamaCppLaunchReceipt, now: datetime | None = None) -> None:
    """Reject a launch at or beyond its optional UTC deadline."""
    current = now or datetime.now(UTC)
    if receipt.expires_at:
        expiry = _parse_expiry(receipt.expires_at)
        if current >= expiry:
            raise LlamaCppAdmissionError("Launch receipt has expired", reason="expired_receipt")


def verify_pinned_artifacts(
    receipt: LlamaCppLaunchReceipt,
    *,
    now: datetime | None = None,
    verify_hashes: bool = True,
    process_verifier: ProcessVerifier | None = None,
) -> None:
    """Revalidate receipt expiry, executable digest, all GGUF shard digests, and live PID."""
    if not receipt.shards:
        raise LlamaCppAdmissionError("Launch receipt must declare at least one model shard", reason="malformed_receipt")
    check_receipt_expiry(receipt, now)

    exec_path = Path(receipt.executable_path)
    if not receipt.executable_path.strip() or exec_path.is_symlink() or not exec_path.is_file():
        raise LlamaCppAdmissionError("llama-server executable missing or symlinked", reason="invalid_binary")
    if verify_hashes and sha256_file(exec_path) != receipt.executable_sha256:
        raise LlamaCppAdmissionError(
            "llama-server binary SHA-256 mismatch against launch receipt", reason="binary_hash_mismatch"
        )

    expected_shard_paths = discover_gguf_shards(Path(receipt.shards[0].path))
    pinned_resolved = [Path(pin.path).resolve(strict=False) for pin in receipt.shards]
    if len(set(pinned_resolved)) != len(receipt.shards):
        raise LlamaCppAdmissionError("Duplicate shard paths in launch receipt", reason="shard_mismatch")
    expected_set = {path.resolve(strict=False) for path in expected_shard_paths}
    if len(expected_shard_paths) != len(receipt.shards) or set(pinned_resolved) != expected_set:
        raise LlamaCppAdmissionError("Split GGUF shard set changed from launch receipt", reason="shard_mismatch")
    for pin in receipt.shards:
        _verify_single_shard(pin, verify_hashes=verify_hashes)

    verifier = process_verifier or default_process_verifier
    if not verifier(receipt.pid, exec_path):
        raise LlamaCppAdmissionError(
            f"Local llama-server PID {receipt.pid} could not be verified as {exec_path.name}",
            reason="process_unverified",
        )
    check_receipt_expiry(receipt, now)


def _check_server_props_and_models(
    receipt: LlamaCppLaunchReceipt,
    props: Mapping[str, Any],
    models_payload: Mapping[str, Any],
) -> None:
    role = str(props.get("role") or "model").strip().lower()
    if role == "router" or props.get("router") is True:
        raise LlamaCppAdmissionError(
            "llama-server router mode is refused; single-model direct serving is required", reason="router_mode_refused"
        )
    if props.get("tools_enabled") is True or props.get("mcp_enabled") is True or props.get("remote_enabled") is True:
        raise LlamaCppAdmissionError(
            "llama-server with external tool/MCP/remote features enabled is refused", reason="unsafe_server_mode"
        )

    data = models_payload.get("data")
    if not isinstance(data, list) or len(data) != 1 or not isinstance(data[0], dict):
        raise LlamaCppAdmissionError(
            "llama-server must expose exactly one loaded model in /v1/models",
            reason="multi_model_refused",
        )
    loaded_id = str(data[0].get("id") or "")
    if loaded_id != receipt.model_id and Path(loaded_id).name != Path(receipt.model_id).name:
        raise LlamaCppAdmissionError(
            f"Server loaded model {loaded_id!r} does not match pinned {receipt.model_id!r}",
            reason="model_mismatch",
        )

    gen = props.get("default_generation_settings")
    n_ctx = gen.get("n_ctx") if isinstance(gen, Mapping) else props.get("n_ctx")
    if isinstance(n_ctx, int) and n_ctx > 0 and receipt.context_tokens > n_ctx:
        raise LlamaCppAdmissionError(
            f"Requested context {receipt.context_tokens} exceeds server n_ctx {n_ctx}",
            reason="insufficient_context",
        )


def _get_json_no_redirect(client: Any, url: str) -> dict[str, Any]:
    response = client.get(url)
    if 300 <= response.status_code < 400:
        raise LlamaCppAdmissionError("llama.cpp server attempted HTTP redirect (blocked)", reason="redirect_blocked")
    if response.status_code != 200:
        raise LlamaCppAdmissionError(
            f"llama.cpp probe returned HTTP {response.status_code} on {url}", reason="server_unhealthy"
        )
    try:
        payload = response.json()
    except ValueError as exc:
        raise LlamaCppAdmissionError(f"Non-JSON response from {url}", reason="malformed_server_response") from exc
    if not isinstance(payload, dict):
        raise LlamaCppAdmissionError(f"Expected JSON object from {url}", reason="malformed_server_response")
    return payload


async def _aget_json_no_redirect(client: Any, url: str) -> dict[str, Any]:
    response = await client.get(url)
    if 300 <= response.status_code < 400:
        raise LlamaCppAdmissionError("llama.cpp server attempted HTTP redirect (blocked)", reason="redirect_blocked")
    if response.status_code != 200:
        raise LlamaCppAdmissionError(
            f"llama.cpp probe returned HTTP {response.status_code} on {url}", reason="server_unhealthy"
        )
    try:
        payload = response.json()
    except ValueError as exc:
        raise LlamaCppAdmissionError(f"Non-JSON response from {url}", reason="malformed_server_response") from exc
    if not isinstance(payload, dict):
        raise LlamaCppAdmissionError(f"Expected JSON object from {url}", reason="malformed_server_response")
    return payload


def verify_llama_cpp_admission_sync(
    receipt: LlamaCppLaunchReceipt,
    *,
    timeout: float = 5.0,
    verify_hashes: bool = True,
    process_verifier: ProcessVerifier | None = None,
    transport: Any | None = None,
) -> dict[str, Any]:
    """Synchronously verify local process/shards and live single-model loopback server state."""
    verify_pinned_artifacts(receipt, verify_hashes=verify_hashes, process_verifier=process_verifier)
    import httpx

    client_kwargs: dict[str, Any] = {"timeout": timeout, "trust_env": False, "follow_redirects": False}
    if transport is not None:
        client_kwargs["transport"] = transport
    try:
        with httpx.Client(
            timeout=timeout, trust_env=False, follow_redirects=False, **({"transport": transport} if transport else {})
        ) as client:
            health = _get_json_no_redirect(client, f"{receipt.base_url}/health")
            if str(health.get("status") or "").lower() not in {"ok", "healthy"}:
                raise LlamaCppAdmissionError(
                    f"llama-server /health status is not ok: {health.get('status')!r}", reason="server_unhealthy"
                )
            props = _get_json_no_redirect(client, f"{receipt.base_url}/props")
            models = _get_json_no_redirect(client, f"{receipt.base_url}/v1/models")
    except httpx.HTTPError as exc:
        raise LlamaCppAdmissionError(
            f"llama-server probe failure: {type(exc).__name__}", reason="transport_failed"
        ) from exc
    _check_server_props_and_models(receipt, props, models)
    check_receipt_expiry(receipt)
    return {"health": health, "props": props, "models": models}


async def verify_llama_cpp_admission_async(
    receipt: LlamaCppLaunchReceipt,
    *,
    timeout: float = 5.0,
    verify_hashes: bool = True,
    process_verifier: ProcessVerifier | None = None,
    transport: Any | None = None,
) -> dict[str, Any]:
    """Asynchronously verify local process/shards and live single-model loopback server state."""
    # Keep cancellation responsive during large reads. A worker finishing after
    # cancellation has no authority to probe the server or submit a request.
    await asyncio.to_thread(
        verify_pinned_artifacts, receipt, verify_hashes=verify_hashes, process_verifier=process_verifier
    )
    import httpx

    with_transport: dict[str, Any] = {"transport": transport} if transport is not None else {}
    try:
        async with httpx.AsyncClient(
            timeout=timeout, trust_env=False, follow_redirects=False, **with_transport
        ) as client:
            health = await _aget_json_no_redirect(client, f"{receipt.base_url}/health")
            if str(health.get("status") or "").lower() not in {"ok", "healthy"}:
                raise LlamaCppAdmissionError(
                    f"llama-server /health status is not ok: {health.get('status')!r}", reason="server_unhealthy"
                )
            props = await _aget_json_no_redirect(client, f"{receipt.base_url}/props")
            models = await _aget_json_no_redirect(client, f"{receipt.base_url}/v1/models")
    except httpx.HTTPError as exc:
        raise LlamaCppAdmissionError(
            f"llama-server probe failure: {type(exc).__name__}", reason="transport_failed"
        ) from exc
    _check_server_props_and_models(receipt, props, models)
    check_receipt_expiry(receipt)
    return {"health": health, "props": props, "models": models}


def _validate_shards_only_unused() -> Sequence[str]:
    return ()


__all__ = [
    "LLAMA_CPP_LAUNCH_RECEIPT_SCHEMA_VERSION",
    "LlamaCppAdmissionError",
    "LlamaCppLaunchReceipt",
    "ModelShardPin",
    "ProcessVerifier",
    "build_pinned_launch_receipt",
    "check_receipt_expiry",
    "default_process_verifier",
    "discover_gguf_shards",
    "load_launch_receipt",
    "save_launch_receipt",
    "sha256_file",
    "validate_llama_cpp_url",
    "verify_llama_cpp_admission_async",
    "verify_llama_cpp_admission_sync",
    "verify_pinned_artifacts",
]
