"""Atomic file write helpers.

Crash-safe replacements for ``open(path, "w") + json.dump(...)``. Writes go to
a tempfile in the same directory and are then renamed onto the target path so
readers never observe a half-written file. Callers can also request atomic
no-replace creation, which links the complete tempfile only when the target is
still absent. On Windows replacement is retried because antivirus, indexer, or
open-handle races can produce transient ``PermissionError`` on ``os.replace``.

This module is the single source of truth for atomic writes across the
codebase. The pattern lives here so it stays consistent everywhere; see
``provider_router._save`` history for the original reference implementation.
"""

from __future__ import annotations

import json
import logging
import os
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# Windows file-locking can race with indexer/AV; retry os.replace briefly.
_WINDOWS_RETRY_ATTEMPTS = 5
_WINDOWS_RETRY_BASE_SLEEP = 0.05


def _retry_attempts() -> int:
    return _WINDOWS_RETRY_ATTEMPTS if sys.platform == "win32" else 1


def _replace_tempfile(tmp_path: Path, target: Path) -> None:
    attempts = _retry_attempts()
    for attempt in range(attempts):
        try:
            os.replace(tmp_path, target)
            return
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(_WINDOWS_RETRY_BASE_SLEEP * (attempt + 1))


def _link_tempfile_without_replacement(tmp_path: Path, target: Path) -> None:
    # Linking a complete same-directory tempfile creates the target only if it
    # is still absent. Readers never observe a partially written destination.
    os.link(tmp_path, target)
    try:
        tmp_path.unlink()
    except OSError:
        logger.warning("Unable to remove temporary link after an atomic no-replace write")


def _fsync_parent_chain(directory: Path) -> None:
    """Persist entries in every ancestor, including directories just created.

    Python does not expose a portable directory flush on Windows. There the
    supported guarantee remains file fsync plus atomic replacement.
    """
    if os.name == "nt":
        return
    current = directory.absolute()
    for _ in range(64):
        descriptor = os.open(current, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        if current.parent == current:
            return
        current = current.parent
    raise OSError("Directory ancestry exceeds the durable-write depth limit")


def atomic_write_bytes(
    path: str | os.PathLike[str],
    data: bytes,
    *,
    fsync: bool = False,
    fsync_parent: bool = False,
    overwrite: bool = True,
    prepare_tempfile: Callable[[int, Path], None] | None = None,
) -> None:
    """Atomically write ``data`` to ``path``.

    Writes to a tempfile in the same directory, then renames onto the target.
    If ``fsync`` is true the file is fsync'd before rename. ``fsync_parent``
    additionally persists every ancestor directory after replacement on POSIX,
    covering newly created directory entries. It requires file fsync and
    propagates flush failures. Windows supports file fsync and atomic replacement
    here, without a portable directory-durability guarantee. Both are off by
    default; callers choose the guarantee their records need. If
    ``overwrite`` is false, atomically create the complete target or raise
    ``FileExistsError`` without changing the existing target.
    A trusted ``prepare_tempfile`` callback may protect/verify the empty open
    file before its first payload byte. Failure closes and removes that file.
    """
    if fsync_parent and not fsync:
        raise ValueError("fsync_parent requires file fsync")
    target = Path(path)
    parent = target.parent
    if not parent.exists():
        parent.mkdir(parents=True, exist_ok=True)

    fd, tmp_name = tempfile.mkstemp(dir=parent, prefix=f".{target.name}.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as f:
            if prepare_tempfile is not None:
                prepare_tempfile(f.fileno(), tmp_path)
            f.write(data)
            if fsync:
                f.flush()
                os.fsync(f.fileno())

        if overwrite:
            _replace_tempfile(tmp_path, target)
        else:
            _link_tempfile_without_replacement(tmp_path, target)
        if fsync_parent:
            _fsync_parent_chain(parent)
    except BaseException:
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except OSError:
            pass
        raise


def atomic_write_text(
    path: str | os.PathLike[str],
    text: str,
    *,
    encoding: str = "utf-8",
    fsync: bool = False,
    fsync_parent: bool = False,
    overwrite: bool = True,
    prepare_tempfile: Callable[[int, Path], None] | None = None,
) -> None:
    """Atomically write a text string to ``path``."""
    if prepare_tempfile is None:
        atomic_write_bytes(path, text.encode(encoding), fsync=fsync, fsync_parent=fsync_parent, overwrite=overwrite)
    else:
        atomic_write_bytes(
            path,
            text.encode(encoding),
            fsync=fsync,
            fsync_parent=fsync_parent,
            overwrite=overwrite,
            prepare_tempfile=prepare_tempfile,
        )


def atomic_write_json(
    path: str | os.PathLike[str],
    data: Any,
    *,
    indent: int | None = 2,
    sort_keys: bool = False,
    default: Any = None,
    fsync: bool = False,
    fsync_parent: bool = False,
    overwrite: bool = True,
    prepare_tempfile: Callable[[int, Path], None] | None = None,
) -> None:
    """Atomically write ``data`` as JSON to ``path``.

    Serializes with ``json.dumps`` before the tempfile write so a serialization
    error (e.g. non-JSON-able value) raises before the tempfile is created and
    the target is left untouched.
    """
    payload = json.dumps(data, indent=indent, sort_keys=sort_keys, default=default)
    if prepare_tempfile is None:
        atomic_write_text(path, payload, fsync=fsync, fsync_parent=fsync_parent, overwrite=overwrite)
    else:
        atomic_write_text(
            path,
            payload,
            fsync=fsync,
            fsync_parent=fsync_parent,
            overwrite=overwrite,
            prepare_tempfile=prepare_tempfile,
        )


def append_jsonl_durable(
    path: str | os.PathLike[str],
    record: Any,
    *,
    encoding: str = "utf-8",
    fsync: bool = True,
    default: Any = None,
    lock_mode: int | None = None,
    file_mode: int | None = None,
    prepare_lock: Callable[[Path], None] | None = None,
) -> None:
    """Append one JSON record to a JSONL file, flushed and fsync'd.

    Plain ``open(path, "a") + write(line)`` leaves the last record in the
    libc / kernel write buffer; a ``kill -9`` or power loss between ``write``
    and process exit truncates it. The cost ledger and routing log are
    declared canonical sources of truth - they need to survive crashes.

    Concurrent callers are serialized with a sibling ``*.append.lock`` so
    two processes cannot interleave JSON lines.
    Trusted private stores may select lock and file creation modes and
    verify/protect the acquired lock before the append file is opened.
    """
    from filelock import FileLock

    target = Path(path)
    parent = target.parent
    if parent and not parent.exists():
        parent.mkdir(parents=True, exist_ok=True)

    line = json.dumps(record, default=default) + "\n"
    lock_path = target.with_name(f"{target.name}.append.lock")
    lock = (
        FileLock(str(lock_path), timeout=30)
        if lock_mode is None
        else FileLock(str(lock_path), timeout=30, mode=lock_mode)
    )
    with lock:
        if prepare_lock is not None:
            prepare_lock(lock_path)
        if file_mode is not None:
            flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
            fd = os.open(target, flags, file_mode)
            with os.fdopen(fd, "a", encoding=encoding) as f:
                f.write(line)
                if fsync:
                    f.flush()
                    os.fsync(f.fileno())
        else:
            with open(target, "a", encoding=encoding) as f:
                f.write(line)
                if fsync:
                    f.flush()
                    os.fsync(f.fileno())


__all__ = [
    "append_jsonl_durable",
    "atomic_write_bytes",
    "atomic_write_json",
    "atomic_write_text",
]
