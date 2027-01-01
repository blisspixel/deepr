"""Explicit Linux-only compact V3 native replay and private single-record retention.

The trusted operator entrypoint must select the owner, library, executable,
asset, reference, selection and exact authorized retention scope. This module
does not establish that user authorization itself, nor accept a caller claim
of live verification. No model, generic corpus index, auto-ingestion or network
adapter. The native tool is executed only here, under exact pinned local argv.
"""

from __future__ import annotations

import base64
import errno
import hashlib
import os
import re
import secrets
import selectors
import stat
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from deepr.experts.nemalo_compact_v3 import (
    MAX_ENVELOPE,
    CompactSelection,
    CompactV3Error,
    _json,
    _stable,
    compare_compact_v3_replay,
    parse_compact_v3_specimen,
    plan_compact_v3_replay,
)

MAX_BINARY = 128 << 20
MAX_ASSET = 256 << 20
MAX_RECEIPT = 2 << 20
MAX_STDERR = 64 << 10
TOTAL_SECONDS = 90
REPLAY_SECONDS = 30
SCHEMA = "deepr-nemalo-verified-compact-v3/1"
DIRECTORY = "nemalo-v3-evidence"
HASH = re.compile(r"[0-9a-f]{64}\Z")
EXPERT = re.compile(r"[A-Za-z0-9_-]{1,80}\Z")
SCOPE = re.compile(r"[A-Za-z0-9:_-]{1,200}\Z")
ASSET = re.compile(r"sha256:[0-9a-f]{64}\Z")
CONFIG = {"schema_version": 1, "network": False}


class NativeRetentionError(ValueError):
    """Refused or held; no verified return on ambiguous native evidence."""


def _need(ok: bool, why: str) -> None:
    if not ok:
        raise NativeRetentionError(why)


@dataclass(frozen=True)
class RetentionRequest:
    """Explicit selections made through a trusted owner-controlled entrypoint."""

    expert_name: str
    expert_root: str
    authorization_id: str  # audit identifier, not a cryptographic permission grant
    executable: str
    executable_sha256: str
    managed_library: str
    config_file: str
    config_sha256: str
    asset_id: str
    asset_bytes: int
    asset_relative_path: str
    library_id: str
    holding_sha256: str
    reference: str
    selection: CompactSelection


@dataclass(frozen=True)
class PreviewIdentity:
    """Exact operator-preview identities; no authorization is inferred."""

    expert_parent: tuple[int, int]
    profile: tuple[int, int, int, int, int]
    capture_path: str
    capture: tuple[int, int, int, int, int]
    private_root: tuple[int, int]
    evidence_directory: tuple[int, int]
    library: tuple[int, int]
    executable: tuple[int, int, int, int, int]
    asset: tuple[int, int, int, int, int]
    config: tuple[int, int, int, int, int]


def _directory_id(fd: int) -> tuple[int, int]:
    st = os.fstat(fd)
    return st.st_dev, st.st_ino


@dataclass(frozen=True)
class RetentionResult:
    record_id: str
    record_sha256: str
    record_name: str
    created: bool
    # A private record is not a retrieved or learned source.
    corpus_indexed: bool = False


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _identity(s: os.stat_result) -> tuple[int, int, int, int, int]:
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def _timeleft(end: float) -> float:
    left = end - time.monotonic()
    _need(left > 0, "retention_deadline")
    return left


def _path(value: str) -> Path:
    _need(
        type(value) is str and 0 < len(value) <= 4096 and not any(ord(c) < 32 or ord(c) == 127 for c in value),
        "invalid_path",
    )
    p = Path(value)
    _need(p.is_absolute() and str(p) == value and ".." not in p.parts and value != "/", "invalid_canonical_path")
    return p


def _trusted_directory(s: os.stat_result, uid: int) -> None:
    # Root-owned sticky temporary ancestors can contain an owner-only child;
    # the target itself must subsequently pass the private directory check.
    _need(stat.S_ISDIR(s.st_mode) and s.st_uid in (0, uid), "untrusted_directory_owner")
    if s.st_mode & 0o022:
        _need(s.st_uid == 0 and bool(s.st_mode & stat.S_ISVTX), "untrusted_writable_ancestor")


def _dirfd(path: Path, uid: int, *, private: bool = False) -> int:
    fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        _trusted_directory(os.fstat(fd), uid)
        for part in path.parts[1:]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd)
            os.close(fd)
            fd = child
            _trusted_directory(os.fstat(fd), uid)
        s = os.fstat(fd)
        _need(os.path.samestat(s, path.lstat()), "directory_identity_changed")
        if private:
            _need(s.st_uid == uid and stat.S_IMODE(s.st_mode) == 0o700, "private_directory_required")
        return fd
    except BaseException:
        os.close(fd)
        raise


def _check_dirfd(path: Path, fd: int, uid: int, *, private: bool = False) -> None:
    another = _dirfd(path, uid, private=private)
    try:
        _need(os.path.samestat(os.fstat(fd), os.fstat(another)), "directory_replaced")
    finally:
        os.close(another)


def _no_file_caps(fd: int) -> None:
    # Exact ELF bytes and ordinary mode bits do not attest Linux file caps.
    # Unsupported xattrs or ambiguous failures are not evidence of absence.
    try:
        os.getxattr(fd, "security.capability")
    except OSError as exc:
        _need(exc.errno == errno.ENODATA, "native_capability_check_unavailable")
    else:
        raise NativeRetentionError("native_file_capabilities_present")


def _open_file(
    path: Path, uid: int, *, maximum: int, owner: bool = False, private: bool = False, executable: bool = False
) -> tuple[int, os.stat_result]:
    parent = _dirfd(path.parent, uid)
    try:
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=parent)
    finally:
        os.close(parent)
    try:
        s = os.fstat(fd)
        _need(
            stat.S_ISREG(s.st_mode)
            and s.st_nlink == 1
            and s.st_uid in ((uid,) if owner else (0, uid))
            and not s.st_mode & 0o6022
            and 0 < s.st_size <= maximum,
            "file_identity_or_mode",
        )
        if private:
            _need(s.st_uid == uid and stat.S_IMODE(s.st_mode) == 0o600, "private_file_required")
        if executable:
            _need(bool(s.st_mode & 0o111), "native_binary_not_executable")
            _no_file_caps(fd)
        _need(_identity(s) == _identity(path.lstat()), "file_path_changed")
        return fd, s
    except BaseException:
        os.close(fd)
        raise


def _check_file(
    path: Path,
    fd: int,
    s: os.stat_result,
    uid: int,
    *,
    maximum: int,
    owner: bool = False,
    private: bool = False,
    executable: bool = False,
) -> None:
    second, observed = _open_file(path, uid, maximum=maximum, owner=owner, private=private, executable=executable)
    try:
        _need(_identity(s) == _identity(os.fstat(fd)) == _identity(observed), "file_changed_during_replay")
    finally:
        os.close(second)


def _read(fd: int, size: int, end: float, *, collect: bool = False) -> tuple[str, bytes]:
    h = hashlib.sha256()
    chunks: list[bytes] = []
    offset = 0
    while offset < size:
        _timeleft(end)
        b = os.pread(fd, min(1 << 20, size - offset), offset)
        _need(bool(b), "short_local_file")
        h.update(b)
        if collect:
            chunks.append(b)
        offset += len(b)
    _need(not os.pread(fd, 1, size), "local_file_grew")
    return h.hexdigest(), b"".join(chunks)


def _drain_native_pipes(proc: subprocess.Popen[bytes], cap_end: float) -> bytes:
    """Drain exactly the registered child pipes with existing byte/time bounds."""
    if proc.stdout is None or proc.stderr is None:
        raise NativeRetentionError("native_pipe_setup_failed")
    out, err = bytearray(), bytearray()
    with selectors.DefaultSelector() as sel:
        for stream, data in ((proc.stdout, out), (proc.stderr, err)):
            os.set_blocking(stream.fileno(), False)
            sel.register(stream, selectors.EVENT_READ, data)
        while sel.get_map():
            for key, _ in sel.select(min(_timeleft(cap_end), 0.25)):
                try:
                    b = os.read(key.fd, 65536)
                except BlockingIOError:
                    continue
                if not b:
                    sel.unregister(key.fileobj)
                    continue
                buf = key.data
                _need(len(buf) + len(b) <= (MAX_ENVELOPE if buf is out else MAX_STDERR), "native_output_limit")
                buf.extend(b)
    _need(proc.wait(timeout=_timeleft(cap_end)) == 0, "native_replay_failed")
    _need(not err and bool(out), "native_stderr_or_empty_output")
    return bytes(out)


def _cleanup_native_proc(proc: subprocess.Popen[bytes]) -> None:
    """Reap only our own process group and close whatever pipes were created."""
    try:
        # Own fresh process group only. No unrelated resident processes.
        if proc.returncode is None:
            # No poll()/wait() has reaped this leader yet. Its PID cannot be
            # reused while we terminate the known fresh session/process group,
            # including if a child leaked a pipe after the leader exited.
            try:
                os.killpg(proc.pid, 15)
            except ProcessLookupError:
                pass
            time.sleep(0.1)
            try:
                os.killpg(proc.pid, 9)
            except ProcessLookupError:
                pass
            proc.wait(timeout=1)
    except subprocess.TimeoutExpired as exc:
        raise NativeRetentionError("native_cleanup_timeout") from exc
    finally:
        # A failed pipe setup or cleanup must not leave the other pipe
        # open. Missing pipes are never dereferenced.
        try:
            if proc.stdout is not None:
                proc.stdout.close()
        finally:
            if proc.stderr is not None:
                proc.stderr.close()


def _native_replay(argv: tuple[str, ...], fd: int, end: float) -> bytes:
    """Actual native child; no caller-provided runner or mocked-live flag.

    Linux /proc/self/fd pins the reviewed ELF inode as exec target. The
    explicit native config disables network if the known binary were to invoke
    configured provider tools; not a kernel network sandbox.
    """
    cap_end = min(end, time.monotonic() + REPLAY_SECONDS)
    env = {
        "PATH": "/usr/bin:/bin",
        "LC_ALL": "C",
        "LANG": "C",
        "HOME": "/nonexistent",
        "XDG_CONFIG_HOME": "/nonexistent",
        "XDG_STATE_HOME": "/nonexistent",
        "XDG_CACHE_HOME": "/nonexistent",
    }
    _timeleft(cap_end)
    _no_file_caps(fd)
    proc = subprocess.Popen(
        argv,
        executable=f"/proc/self/fd/{fd}",
        pass_fds=(fd,),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
        cwd="/",
        shell=False,
        start_new_session=True,
    )
    try:
        return _drain_native_pipes(proc, cap_end)
    except subprocess.TimeoutExpired as exc:
        raise NativeRetentionError("native_replay_timeout") from exc
    finally:
        _cleanup_native_proc(proc)


def _record_identity(stable: dict[str, Any]) -> str:
    return _sha(_stable(stable))


def _encode_record(record_id: str, stable: dict[str, Any], observed_at: str) -> bytes:
    row = {"schema": SCHEMA, "record_id": record_id, "observed_at": observed_at, "evidence": stable}
    # Detect accidental modification of the observation fields too; this is
    # not a signature against an attacker who controls the owner directory.
    row["observation_sha256"] = _sha(_stable(row))
    return _stable(row) + b"\n"


def _verify_existing(raw: bytes, record_id: str, stable: dict[str, Any]) -> None:
    try:
        row = _json(raw)
        _need(
            type(row) is dict
            and set(row) == {"schema", "record_id", "observed_at", "evidence", "observation_sha256"}
            and row["schema"] == SCHEMA
            and row["record_id"] == record_id
            and type(row["observed_at"]) is str
            and row["observed_at"].endswith("+00:00")
            and _record_identity(row["evidence"]) == record_id
            and _stable(row["evidence"]) == _stable(stable)
            and raw == _encode_record(record_id, stable, row["observed_at"]),
            "record_conflict",
        )
        date = datetime.fromisoformat(row["observed_at"])
        _need(date.tzinfo is not None and date.utcoffset() is not None, "invalid_record_time")
    except (CompactV3Error, ValueError, TypeError, KeyError) as exc:
        if isinstance(exc, NativeRetentionError):
            raise
        raise NativeRetentionError("invalid_existing_record") from exc


def _stat_name(dirfd: int, name: str) -> os.stat_result:
    return os.stat(name, dir_fd=dirfd, follow_symlinks=False)


def _record_mode(s: os.stat_result, uid: int, links: int) -> None:
    _need(
        stat.S_ISREG(s.st_mode) and s.st_uid == uid and stat.S_IMODE(s.st_mode) == 0o600 and s.st_nlink == links,
        "protected_record_required",
    )


def _check_destination(root: Path, rootfd: int, directory: Path, dirfd: int, uid: int) -> None:
    _check_dirfd(root, rootfd, uid, private=True)
    _check_dirfd(directory, dirfd, uid, private=True)
    # Bind the already-open output to the already-open root, independently
    # of path traversal. Every write below uses the original output fd.
    child = os.open(DIRECTORY, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=rootfd)
    try:
        _need(os.path.samestat(os.fstat(child), os.fstat(dirfd)), "destination_not_owned_child")
    finally:
        os.close(child)


def _publish_new(
    root: Path,
    rootfd: int,
    directory: Path,
    dirfd: int,
    uid: int,
    name: str,
    new: bytes,
    end: float,
    guard: Callable[[], None] | None = None,
) -> bool:
    temp = ".pending-" + secrets.token_hex(24)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC
    _check_destination(root, rootfd, directory, dirfd, uid)
    if guard is not None:
        guard()
    fd = os.open(temp, flags, 0o600, dir_fd=dirfd)
    try:
        before = os.fstat(fd)
        _record_mode(before, uid, 1)
        _need(before.st_size == 0 and os.path.samestat(before, _stat_name(dirfd, temp)), "unprotected_atomic_temp")
        view = memoryview(new)
        while view:
            _timeleft(end)
            count = os.write(fd, view)
            _need(count > 0, "short_record_write")
            view = view[count:]
        os.fsync(fd)
        after = os.fstat(fd)
        _record_mode(after, uid, 1)
        _need(
            after.st_size == len(new) and _identity(after) == _identity(_stat_name(dirfd, temp)), "atomic_temp_changed"
        )
        _check_destination(root, rootfd, directory, dirfd, uid)
        if guard is not None:
            guard()
        _timeleft(end)
        try:
            os.link(temp, name, src_dir_fd=dirfd, dst_dir_fd=dirfd, follow_symlinks=False)
        except FileExistsError:
            return False
        _need(os.path.samestat(os.fstat(fd), _stat_name(dirfd, name)), "published_record_replaced")
        return True
    finally:
        try:
            # Never unlink a name other than this exact still-open inode.
            # The protected same-owner directory is not a sandbox against an
            # active same-UID process, nor against root/kernel adversaries.
            _need(os.path.samestat(os.fstat(fd), _stat_name(dirfd, temp)), "atomic_temp_replaced")
            os.unlink(temp, dir_fd=dirfd)
            os.fsync(dirfd)
        finally:
            os.close(fd)


def _open_record(dirfd: int, name: str, uid: int, end: float) -> tuple[int, os.stat_result]:
    # A concurrent successful link may briefly have two names. Never accept
    # until the complete file has exactly one link. No automatic cleanup.
    wait_end = min(end, time.monotonic() + 0.5)
    while True:
        current = _stat_name(dirfd, name)
        if (
            stat.S_ISREG(current.st_mode)
            and current.st_uid == uid
            and stat.S_IMODE(current.st_mode) == 0o600
            and current.st_nlink == 2
            and time.monotonic() < wait_end
        ):
            time.sleep(0.01)
            continue
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=dirfd)
        try:
            st = os.fstat(fd)
            _record_mode(st, uid, 1)
            _need(
                0 < st.st_size <= MAX_RECEIPT and _identity(st) == _identity(_stat_name(dirfd, name)),
                "record_identity_or_size",
            )
            return fd, st
        except BaseException:
            os.close(fd)
            raise


def _commit(
    root: Path,
    rootfd: int,
    directory: Path,
    dirfd: int,
    uid: int,
    stable: dict[str, Any],
    end: float,
    guard: Callable[[], None] | None = None,
) -> RetentionResult:
    record_id = _record_identity(stable)
    name = record_id + ".json"
    new = _encode_record(record_id, stable, datetime.now(UTC).isoformat())
    _need(len(new) <= MAX_RECEIPT, "record_limit")
    _timeleft(end)
    _check_destination(root, rootfd, directory, dirfd, uid)
    created = _publish_new(root, rootfd, directory, dirfd, uid, name, new, end, guard)
    # If publication or fsync failed after link, no verified result is
    # returned. A future explicit native replay may verify the exact record.
    _check_destination(root, rootfd, directory, dirfd, uid)
    fd, st = _open_record(dirfd, name, uid, end)
    try:
        digest, raw = _read(fd, st.st_size, end, collect=True)
        _verify_existing(raw, record_id, stable)
        _need(not created or raw == new, "new_record_changed")
        os.fsync(fd)
        os.fsync(dirfd)
        os.fsync(rootfd)
        current = os.fstat(fd)
        _record_mode(current, uid, 1)
        _need(
            _identity(st) == _identity(current) == _identity(_stat_name(dirfd, name)),
            "record_changed_during_reconciliation",
        )
        _check_destination(root, rootfd, directory, dirfd, uid)
        if guard is not None:
            guard()
        _timeleft(end)
        return RetentionResult(record_id, digest, name, created)
    finally:
        os.close(fd)


def retain_verified_compact_v3(
    request: RetentionRequest, original_raw: bytes, *, expected: PreviewIdentity | None = None
) -> RetentionResult:
    """Trusted explicit operator-only call. All native verification happens here.

    Destination is a pre-existing owner-only fixed evidence directory, outside
    the generic corpus. Unsupported platforms or any ambiguity refuse. A
    committed raw excerpt is not an automatic learning event.
    """
    uid = os.geteuid() if hasattr(os, "geteuid") else -1
    _need(sys.platform == "linux" and uid > 0 and type(request) is RetentionRequest, "unsupported_operator_platform")
    _need(expected is None or type(expected) is PreviewIdentity, "invalid_preview_identity")
    _need(
        type(request.expert_name) is str
        and EXPERT.fullmatch(request.expert_name) is not None
        and type(request.authorization_id) is str
        and SCOPE.fullmatch(request.authorization_id) is not None,
        "invalid_operator_selection",
    )
    for digest in (request.executable_sha256, request.config_sha256):
        _need(type(digest) is str and HASH.fullmatch(digest) is not None, "invalid_operator_digest")
    _need(
        type(request.asset_id) is str
        and ASSET.fullmatch(request.asset_id) is not None
        and type(request.asset_bytes) is int
        and 0 < request.asset_bytes <= MAX_ASSET,
        "invalid_owned_asset",
    )
    asset_sha = request.asset_id.removeprefix("sha256:")
    rel = f"assets/sha256/{asset_sha[:2]}/{asset_sha}.pdf"
    _need(request.asset_relative_path == rel, "operator_asset_path_mismatch")
    root = _path(request.expert_root)
    evidence_dir = root / DIRECTORY
    library = _path(request.managed_library)
    exe = _path(request.executable)
    config = _path(request.config_file)
    asset = library / rel
    _need(
        root != library
        and root not in library.parents
        and library not in root.parents
        and evidence_dir not in exe.parents
        and evidence_dir not in config.parents,
        "overlapping_scope",
    )
    initial = parse_compact_v3_specimen(original_raw)
    argv = (
        *plan_compact_v3_replay(
            initial,
            executable=str(exe),
            managed_library=str(library),
            expected_asset_id=request.asset_id,
            expected_library_id=request.library_id,
            expected_holding_sha256=request.holding_sha256,
            expected_reference=request.reference,
            expected_selection=request.selection,
        ),
        "--config",
        str(config),
    )
    first = _json(original_raw)["data"]
    _need(
        first.get("library") == str(library)
        and first.get("source_path") == rel
        and first["evidence"]["metadata"]["recorded_bytes"] == request.asset_bytes,
        "original_owned_path_or_size_mismatch",
    )
    deadline = time.monotonic() + TOTAL_SECONDS
    fds: list[int] = []
    try:
        # An explicitly approved CLI plan binds every actual opened inode,
        # including the parent profile and original capture. Direct trusted
        # operator API callers may omit this extra preview contract.
        if expected is not None:
            parentfd = _dirfd(root.parent, uid)
            fds.append(parentfd)
            _need(
                _directory_id(parentfd) == expected.expert_parent and os.fstat(parentfd).st_uid == uid,
                "preview_expert_parent_changed",
            )
            profile_path = root.parent / "profile.json"
            pf, ps = _open_file(profile_path, uid, maximum=4 << 20, owner=True)
            fds.append(pf)
            capture_path = _path(expected.capture_path)
            xf, xs = _open_file(capture_path, uid, maximum=MAX_ENVELOPE, owner=True)
            fds.append(xf)
            _need(
                _identity(ps) == expected.profile
                and _identity(xs) == expected.capture
                and _read(xf, xs.st_size, deadline)[0] == _sha(original_raw),
                "preview_profile_or_capture_changed",
            )
        rootfd = _dirfd(root, uid, private=True)
        fds.append(rootfd)
        outfd = _dirfd(evidence_dir, uid, private=True)
        fds.append(outfd)
        libfd = _dirfd(library, uid, private=True)
        fds.append(libfd)
        ef, es = _open_file(exe, uid, maximum=MAX_BINARY, executable=True)
        fds.append(ef)
        af, a_s = _open_file(asset, uid, maximum=MAX_ASSET, owner=True)
        fds.append(af)
        cf, cs = _open_file(config, uid, maximum=65536, owner=True, private=True)
        fds.append(cf)

        def check_expected() -> None:
            if expected is None:
                return
            _need(
                (
                    _directory_id(rootfd),
                    _directory_id(outfd),
                    _directory_id(libfd),
                    _identity(os.fstat(ef)),
                    _identity(os.fstat(af)),
                    _identity(os.fstat(cf)),
                )
                == (
                    expected.private_root,
                    expected.evidence_directory,
                    expected.library,
                    expected.executable,
                    expected.asset,
                    expected.config,
                ),
                "preview_opened_identity_changed",
            )
            _check_dirfd(root.parent, parentfd, uid)
            _need(_directory_id(parentfd) == expected.expert_parent, "preview_expert_parent_changed")
            _check_file(profile_path, pf, ps, uid, maximum=4 << 20, owner=True)
            _check_file(capture_path, xf, xs, uid, maximum=MAX_ENVELOPE, owner=True)
            _check_destination(root, rootfd, evidence_dir, outfd, uid)
            _check_dirfd(library, libfd, uid, private=True)
            _check_file(exe, ef, es, uid, maximum=MAX_BINARY, executable=True)
            _check_file(asset, af, a_s, uid, maximum=MAX_ASSET, owner=True)
            _check_file(config, cf, cs, uid, maximum=65536, owner=True, private=True)

        check_expected()
        _need(a_s.st_size == request.asset_bytes, "actual_asset_size_mismatch")
        _need(os.pread(ef, 4, 0) == b"\x7fELF", "native_binary_not_elf")
        _need(_read(ef, es.st_size, deadline)[0] == request.executable_sha256, "native_binary_hash_mismatch")
        _need(_read(af, a_s.st_size, deadline)[0] == asset_sha, "owned_asset_hash_mismatch")
        config_sha, cfg = _read(cf, cs.st_size, deadline, collect=True)
        _need(
            config_sha == request.config_sha256 and _stable(_json(cfg)) == _stable(CONFIG),
            "native_config_not_exact_offline",
        )
        _check_dirfd(library, libfd, uid, private=True)
        _check_file(exe, ef, es, uid, maximum=MAX_BINARY, executable=True)
        _check_file(asset, af, a_s, uid, maximum=MAX_ASSET, owner=True)
        _check_file(config, cf, cs, uid, maximum=65536, owner=True, private=True)
        check_expected()
        replay = _native_replay(argv, ef, deadline)
        observed = compare_compact_v3_replay(initial, replay)
        second = _json(replay)["data"]
        _need(
            second.get("library") == str(library)
            and second.get("source_path") == rel
            and second["evidence"]["metadata"]["recorded_bytes"] == request.asset_bytes,
            "replayed_owned_path_or_size_mismatch",
        )
        # Independent exact bytes before AND after, plus descriptor/path
        # identity. Root/owner or malicious kernel changes are out of scope.
        _need(_read(ef, es.st_size, deadline)[0] == request.executable_sha256, "native_binary_changed")
        _need(_read(af, a_s.st_size, deadline)[0] == asset_sha, "owned_asset_changed")
        _need(_read(cf, cs.st_size, deadline)[0] == request.config_sha256, "native_config_changed")
        _check_file(exe, ef, es, uid, maximum=MAX_BINARY, executable=True)
        _no_file_caps(ef)
        _check_file(asset, af, a_s, uid, maximum=MAX_ASSET, owner=True)
        _check_file(config, cf, cs, uid, maximum=65536, owner=True, private=True)
        _check_dirfd(library, libfd, uid, private=True)
        _check_dirfd(root, rootfd, uid, private=True)
        _check_dirfd(evidence_dir, outfd, uid, private=True)
        quote_bytes = observed.quotation.encode("utf-8")
        normalized = observed.quotation.replace("\r\n", "\n").replace("\r", "\n").encode("utf-8")
        # Explicit native host library/source_path fields are omitted. Quoted
        # text and declared metadata may themselves contain path-like strings.
        # This is local retention, not external egress or a rights grant.
        stable = {
            "expert_name": request.expert_name,
            "owner_uid": uid,
            "authorization_id": request.authorization_id,
            "reference_version": 3,
            "reference": observed.reference,
            "asset_id": observed.asset_id,
            "asset_bytes": request.asset_bytes,
            "library_id": observed.library_id,
            "holding_sha256": observed.holding_sha256,
            "metadata_sha256": observed.metadata_sha256,
            "representation_id": observed.representation_id,
            "extractor": "nemalo.pdf.text/1",
            "retrieval_sha256": observed.retrieval_sha256,
            "selection": observed.selection.original(),
            "locator": _json(observed.exact_locator_json),
            "coverage": _json(observed.exact_coverage_json),
            "status": observed.status,
            "metadata": second["evidence"]["metadata"],
            "metadata_byte_status": "not_revalidated",
            "selected_bytes_replayed": True,
            "quotation_utf8_base64": base64.b64encode(quote_bytes).decode("ascii"),
            "quotation_bytes": len(quote_bytes),
            "delivered_sha256": observed.delivered_sha256,
            "normalized_corpus_sha256_unindexed": _sha(normalized),
            "original_envelope_sha256": _sha(original_raw),
            "native_replay_envelope_sha256": _sha(replay),
            "comparable_sha256": observed.comparable_sha256,
            "native_executable_sha256": request.executable_sha256,
            "offline_config_sha256": request.config_sha256,
            "native_exit_code": 0,
            "asset_identity": list(_identity(a_s)),
            "library_identity": [os.fstat(libfd).st_dev, os.fstat(libfd).st_ino],
            "expert_identity": [os.fstat(rootfd).st_dev, os.fstat(rootfd).st_ino],
            "read_depth": "excerpt",
            "corpus_indexed": False,
            "model_calls": 0,
            "rights_note": "Recorded declarations only. Private retention is not permission to redistribute.",
        }
        check_expected()
        return _commit(
            root, rootfd, evidence_dir, outfd, uid, stable, deadline, check_expected if expected is not None else None
        )
    finally:
        for fd in reversed(fds):
            os.close(fd)
