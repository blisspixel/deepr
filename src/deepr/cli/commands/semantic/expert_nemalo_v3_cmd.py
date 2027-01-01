"""Opt-in private compact V3 retention operator CLI; separate from legacy corpus."""

from __future__ import annotations

import hmac
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import click

from deepr.cli.commands.semantic.experts import expert
from deepr.experts import nemalo_compact_v3_retention as r
from deepr.experts.nemalo_compact_v3 import (
    MAX_ENVELOPE,
    _json,
    _stable,
    parse_compact_v3_specimen,
    plan_compact_v3_replay,
)
from deepr.experts.paths import expert_slug
from deepr.experts.profile import ExpertProfile, ExpertStore
from deepr.experts.profile_store import migrate_profile_data, same_expert_name

SCHEMA = "deepr-nemalo-private-v3-operator/1"
PRIVATE_ROOT = "private-source-evidence"
PROFILE_MAX = 4 << 20


def _selected(path: Path) -> Path:
    # Absolute spelling, without resolving a symlink before the fd checks.
    return r._path(str(path.absolute()))


def _read_selected(
    path: Path,
    uid: int,
    end: float,
    *,
    maximum: int,
    collect: bool = False,
    owner: bool = False,
    private: bool = False,
    executable: bool = False,
) -> tuple[str, bytes, os.stat_result]:
    fd, st = r._open_file(path, uid, maximum=maximum, owner=owner, private=private, executable=executable)
    try:
        digest, raw = r._read(fd, st.st_size, end, collect=collect)
        r._check_file(path, fd, st, uid, maximum=maximum, owner=owner, private=private, executable=executable)
        return digest, raw, st
    finally:
        os.close(fd)


def _private_child(parent: Path, parentfd: int, name: str, uid: int) -> list[int] | None:
    try:
        fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=parentfd)
    except FileNotFoundError:
        return None
    try:
        r._check_dirfd(parent / name, fd, uid, private=True)
        st = os.fstat(fd)
        return [st.st_dev, st.st_ino]
    finally:
        os.close(fd)


def _destination_state(expert_dir: Path, expertfd: int, uid: int) -> dict[str, list[int] | None]:
    private = _private_child(expert_dir, expertfd, PRIVATE_ROOT, uid)
    if private is None:
        return {"private_root": None, "evidence_directory": None}
    fd = r._dirfd(expert_dir / PRIVATE_ROOT, uid, private=True)
    try:
        st = os.fstat(fd)
        r._need([st.st_dev, st.st_ino] == private, "private_root_changed")
        return {
            "private_root": private,
            "evidence_directory": _private_child(expert_dir / PRIVATE_ROOT, fd, r.DIRECTORY, uid),
        }
    finally:
        os.close(fd)


def _ensure_destination(
    expert_dir: Path, expertfd: int, uid: int, expected: dict[str, list[int] | None]
) -> tuple[int, int]:
    # Return actual held root and output FDs, retaining their inodes through
    # the writer call. No parent creation, chmod or path-based writes.
    r._check_dirfd(expert_dir, expertfd, uid)
    r._need(_destination_state(expert_dir, expertfd, uid) == expected, "destination_changed")
    if expected["private_root"] is None:
        os.mkdir(PRIVATE_ROOT, mode=0o700, dir_fd=expertfd)
        os.fsync(expertfd)
    root = expert_dir / PRIVATE_ROOT
    fd = os.open(PRIVATE_ROOT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=expertfd)
    outfd = -1
    try:
        r._check_dirfd(root, fd, uid, private=True)
        if expected["private_root"] is not None:
            r._need(list(r._directory_id(fd)) == expected["private_root"], "private_root_changed")
        if expected["evidence_directory"] is None:
            os.mkdir(r.DIRECTORY, mode=0o700, dir_fd=fd)
            os.fsync(fd)
        outfd = os.open(r.DIRECTORY, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd)
        if expected["evidence_directory"] is not None:
            r._need(list(r._directory_id(outfd)) == expected["evidence_directory"], "evidence_directory_changed")
        r._check_destination(root, fd, root / r.DIRECTORY, outfd, uid)
        r._check_dirfd(expert_dir, expertfd, uid)
        return fd, outfd
    except BaseException:
        if outfd >= 0:
            os.close(outfd)
        os.close(fd)
        raise


def _operator(
    name: str,
    capture: Path,
    library: Path,
    asset: str,
    executable: Path,
    executable_sha256: str,
    config: Path,
    apply_digest: str | None,
) -> dict[str, Any]:
    uid = os.geteuid() if hasattr(os, "geteuid") else -1
    r._need(sys.platform == "linux" and uid > 0, "unsupported_operator_platform")
    r._need(r.HASH.fullmatch(executable_sha256) is not None, "invalid_native_sha256")
    r._need(r.ASSET.fullmatch(asset) is not None, "invalid_asset")
    r._need(apply_digest is None or r.HASH.fullmatch(apply_digest) is not None, "invalid_apply_digest")
    end = time.monotonic() + r.TOTAL_SECONDS
    capture, library, executable, config = map(_selected, (capture, library, executable, config))
    # Same configured owner store as legacy command, read-only. Do not use
    # store.load(), which opens profile via a pathname after resolution.
    store = ExpertStore(create=False)
    slug = expert_slug(name)
    r._need(r.EXPERT.fullmatch(slug) is not None, "unsupported_expert_slug")
    expert_dir = _selected(store.base_path / slug)
    efd = r._dirfd(expert_dir, uid)
    try:
        est = os.fstat(efd)
        r._need(est.st_uid == uid, "expert_not_owner")
        profile_path = expert_dir / "profile.json"
        p_sha, p_raw, p_st = _read_selected(profile_path, uid, end, maximum=PROFILE_MAX, owner=True, collect=True)
        data = _json(p_raw)
        stored_name = data.get("name") if type(data) is dict else None
        r._need(isinstance(stored_name, str) and same_expert_name(name, stored_name), "expert_not_found")
        profile = ExpertProfile.from_dict(migrate_profile_data(data))
        r._need(expert_slug(profile.name) == slug and same_expert_name(name, profile.name), "expert_identity_changed")
        destination = expert_dir / PRIVATE_ROOT
        r._need(
            expert_dir != library
            and expert_dir not in library.parents
            and library not in expert_dir.parents
            and destination != capture
            and destination not in capture.parents
            and destination != config
            and destination not in config.parents
            and destination != executable
            and destination not in executable.parents,
            "overlapping_scope",
        )
        cap_sha, raw, cap_st = _read_selected(capture, uid, end, maximum=MAX_ENVELOPE, owner=True, collect=True)
        specimen = parse_compact_v3_specimen(raw)
        r._need(specimen.asset_id == asset, "capture_asset_mismatch")
        libfd = r._dirfd(library, uid, private=True)
        try:
            lst = os.fstat(libfd)
            rel = f"assets/sha256/{asset[7:9]}/{asset[7:]}.pdf"
            actual_asset = library / rel
            a_sha, _, a_st = _read_selected(actual_asset, uid, end, maximum=r.MAX_ASSET, owner=True)
            r._need(a_sha == asset[7:], "owned_asset_hash_mismatch")
            cap_data = _json(raw)["data"]
            r._need(
                cap_data.get("library") == str(library)
                and cap_data.get("source_path") == rel
                and cap_data["evidence"]["metadata"]["recorded_bytes"] == a_st.st_size,
                "capture_library_or_size_mismatch",
            )
            binary_sha, _, b_st = _read_selected(executable, uid, end, maximum=r.MAX_BINARY, executable=True)
            r._need(binary_sha == executable_sha256, "native_binary_hash_mismatch")
            bfd, bst = r._open_file(executable, uid, maximum=r.MAX_BINARY, executable=True)
            try:
                r._need(
                    r._identity(bst) == r._identity(b_st) and os.pread(bfd, 4, 0) == b"\x7fELF",
                    "native_binary_not_exact_elf",
                )
            finally:
                os.close(bfd)
            c_sha, cfg, c_st = _read_selected(config, uid, end, maximum=65536, owner=True, private=True, collect=True)
            r._need(_stable(_json(cfg)) == _stable(r.CONFIG), "native_config_not_exact_offline")
            argv = (
                *plan_compact_v3_replay(
                    specimen,
                    executable=str(executable),
                    managed_library=str(library),
                    expected_asset_id=asset,
                    expected_library_id=specimen.library_id,
                    expected_holding_sha256=specimen.holding_sha256,
                    expected_reference=specimen.reference,
                    expected_selection=specimen.selection,
                ),
                "--config",
                str(config),
            )
            state = _destination_state(expert_dir, efd, uid)
            plan: dict[str, Any] = {
                "schema": SCHEMA,
                "expert": profile.name,
                "expert_slug": slug,
                "owner_uid": uid,
                "expert_directory": str(expert_dir),
                "expert_identity": [est.st_dev, est.st_ino],
                "profile_sha256": p_sha,
                "profile_identity": list(r._identity(p_st)),
                "capture_path": str(capture),
                "capture_sha256": cap_sha,
                "capture_identity": list(r._identity(cap_st)),
                "library": str(library),
                "library_identity": [lst.st_dev, lst.st_ino],
                "asset_id": asset,
                "asset_bytes": a_st.st_size,
                "asset_identity": list(r._identity(a_st)),
                "asset_relative_path": rel,
                "native_sha256": binary_sha,
                "native_identity": list(r._identity(b_st)),
                "offline_config_sha256": c_sha,
                "config_identity": list(r._identity(c_st)),
                "library_id": specimen.library_id,
                "holding_sha256": specimen.holding_sha256,
                "reference": specimen.reference,
                "selection": specimen.selection.original(),
                "unit": specimen.selection.effective_unit,
                "start": specimen.start,
                "end": specimen.end,
                "delivered_sha256": specimen.delivered_sha256,
                "native_argv": list(argv),
                "destination": str(destination / r.DIRECTORY),
                "destination_state": state,
                "corpus_indexed": False,
                "model_calls": 0,
                "cost_usd": 0,
                "native_replay_on_apply": True,
                "metadata_byte_status": "not_revalidated",
            }
            # Preserve idempotence after approved directory initialization;
            # this scope marker is not the full preview hash or a grant.
            scope = {
                k: plan[k]
                for k in (
                    "owner_uid",
                    "expert_slug",
                    "expert_identity",
                    "capture_sha256",
                    "library_identity",
                    "asset_id",
                    "asset_identity",
                    "native_sha256",
                    "offline_config_sha256",
                    "reference",
                    "selection",
                )
            }
            plan["retention_scope_id"] = "cli-selection:" + r._sha(_stable(scope))
            digest = r._sha(_stable(plan))
            r._check_dirfd(library, libfd, uid, private=True)
            r._check_dirfd(expert_dir, efd, uid)
            if apply_digest is None:
                return {
                    "schema": SCHEMA,
                    "status": "preview",
                    "plan_sha256": digest,
                    "plan": plan,
                    "native_replayed": False,
                    "record_written": False,
                }
            r._need(hmac.compare_digest(apply_digest, digest), "preview_plan_mismatch")
            # The digest binds this invocation to the locally previewed exact
            # selections. It is not external user authorization.
            privatefd, outfd = _ensure_destination(expert_dir, efd, uid, state)
            try:
                p_now, _, st_now = _read_selected(profile_path, uid, end, maximum=PROFILE_MAX, owner=True)
                r._need(p_now == p_sha and r._identity(st_now) == r._identity(p_st), "profile_changed")
                r._check_dirfd(expert_dir, efd, uid)
                req = r.RetentionRequest(
                    expert_name=slug,
                    expert_root=str(destination),
                    authorization_id=plan["retention_scope_id"],
                    executable=str(executable),
                    executable_sha256=binary_sha,
                    managed_library=str(library),
                    config_file=str(config),
                    config_sha256=c_sha,
                    asset_id=asset,
                    asset_bytes=a_st.st_size,
                    asset_relative_path=rel,
                    library_id=specimen.library_id,
                    holding_sha256=specimen.holding_sha256,
                    reference=specimen.reference,
                    selection=specimen.selection,
                )
                identity = r.PreviewIdentity(
                    expert_parent=(est.st_dev, est.st_ino),
                    profile=r._identity(p_st),
                    capture_path=str(capture),
                    capture=r._identity(cap_st),
                    private_root=r._directory_id(privatefd),
                    evidence_directory=r._directory_id(outfd),
                    library=(lst.st_dev, lst.st_ino),
                    executable=r._identity(b_st),
                    asset=r._identity(a_st),
                    config=r._identity(c_st),
                )
                result = r.retain_verified_compact_v3(req, raw, expected=identity)
                r._check_destination(destination, privatefd, destination / r.DIRECTORY, outfd, uid)
                r._check_dirfd(expert_dir, efd, uid)
                p_now, _, st_now = _read_selected(
                    profile_path, uid, time.monotonic() + 5, maximum=PROFILE_MAX, owner=True
                )
                r._need(p_now == p_sha and r._identity(st_now) == r._identity(p_st), "profile_changed_after_retention")
                return {
                    "schema": SCHEMA,
                    "status": "retained",
                    "plan_sha256": digest,
                    "record_id": result.record_id,
                    "record_sha256": result.record_sha256,
                    "record_name": result.record_name,
                    "created": result.created,
                    "native_replayed": True,
                    "record_written": True,
                    "corpus_indexed": False,
                    "model_calls": 0,
                    "cost_usd": 0,
                }
            finally:
                os.close(outfd)
                os.close(privatefd)
        finally:
            os.close(libfd)
    finally:
        os.close(efd)


@expert.command(name="retain-nemalo-v3")
@click.argument("name")
@click.option(
    "--from-json",
    "capture",
    required=True,
    type=click.Path(path_type=Path, dir_okay=False),
    help="Exact native compact V3 capture; untrusted until actual replay.",
)
@click.option(
    "--library",
    required=True,
    type=click.Path(path_type=Path, file_okay=False),
    help="Existing owner-private local Nemalo library.",
)
@click.option("--asset", required=True, help="Explicit selected checked PDF asset ID.")
@click.option(
    "--nemalo",
    "executable",
    required=True,
    type=click.Path(path_type=Path, dir_okay=False),
    help="Explicit trusted local Linux Nemalo ELF executable.",
)
@click.option("--nemalo-sha256", "executable_sha256", required=True, help="Independently trusted executable SHA-256.")
@click.option(
    "--config",
    required=True,
    type=click.Path(path_type=Path, dir_okay=False),
    help="Owner-private exact offline config: schema_version=1, network=false.",
)
@click.option("--apply", "apply_digest", help="Apply the exact SHA-256 from an independently reviewed preview.")
@click.option("--json", "as_json", is_flag=True)
def expert_retain_nemalo_v3(
    name: str,
    capture: Path,
    library: Path,
    asset: str,
    executable: Path,
    executable_sha256: str,
    config: Path,
    apply_digest: str | None,
    as_json: bool,
) -> None:
    """Preview or replay one compact PDF V3 selection into private evidence ($0).\n\n    No corpus or learning changes. Preview without --apply, inspect the exact\n    plan (prefer --json), then repeat with --apply PLAN_SHA256. Linux only.\n    The apply digest is a local selection binding, not an authorization token.\n"""
    try:
        result = _operator(name, capture, library, asset, executable, executable_sha256, config, apply_digest)
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
        # Never show native output or untrusted source metadata on failure.
        # Apply failure can occur after durable publication; do not imply rollback.
        known = {
            "preview_plan_mismatch",
            "invalid_apply_digest",
            "expert_not_found",
            "unsupported_operator_platform",
            "unsupported_expert_slug",
            "invalid_native_sha256",
            "invalid_asset",
            "capture_asset_mismatch",
            "native_binary_hash_mismatch",
            "capture_library_or_size_mismatch",
            "native_config_not_exact_offline",
            "destination_changed",
            "profile_changed",
            "profile_changed_after_retention",
            "native_file_capabilities_present",
            "native_capability_check_unavailable",
            "preview_opened_identity_changed",
            "preview_expert_parent_changed",
            "preview_profile_or_capture_changed",
            "untrusted_writable_ancestor",
            "untrusted_directory_owner",
            "private_directory_required",
        }
        reason = (
            str(exc)
            if isinstance(exc, r.NativeRetentionError) and str(exc) in known
            else (
                "io_error"
                if isinstance(exc, OSError)
                else "native_subprocess_failed"
                if isinstance(exc, subprocess.SubprocessError)
                else "verification_or_io_failed"
            )
        )
        error = {
            "schema": SCHEMA,
            "status": "held",
            "reason": reason,
            "apply_requested": apply_digest is not None,
            "corpus_indexed": False,
        }
        safe_root_reasons = {"untrusted_writable_ancestor", "untrusted_directory_owner", "private_directory_required"}
        if reason in safe_root_reasons:
            error["guidance"] = (
                "Select a protected owner-controlled path with no group/world-writable ancestors "
                "except a root-owned sticky temp directory. Do not weaken permissions or bypass checks."
            )
        if as_json:
            click.echo(_stable(error).decode("utf-8"))
            raise click.exceptions.Exit(1) from None
        if reason in safe_root_reasons:
            raise click.ClickException(str(error["guidance"])) from None
        raise click.ClickException(
            "Verification held. No verified result; inspect private state before retrying."
        ) from None
    # Preview includes exact selected native argv and identity pins, never quote bytes.
    if as_json:
        click.echo(_stable(result).decode("utf-8"))
    elif result["status"] == "preview":
        plan = result["plan"]
        click.echo("Preview only: no native replay, no record, no model.")
        click.echo(_stable(plan).decode("utf-8"))
        click.echo("Review selection and repeat these flags with --apply " + result["plan_sha256"])
    else:
        click.echo("Private evidence retained: " + result["record_id"] + " (not indexed or learned).")
