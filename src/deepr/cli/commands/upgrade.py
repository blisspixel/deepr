"""Self-update command backed by versioned GitHub release wheels."""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass
from importlib import metadata as importlib_metadata
from pathlib import Path

import click

from deepr import __version__
from deepr.cli.colors import print_error, print_success

PACKAGE = "deepr-research"
_RELEASE_API_URL = "https://api.github.com/repos/blisspixel/deepr/releases/latest"
_RELEASE_ASSET_PREFIX = "https://github.com/blisspixel/deepr/releases/download/"
_RELEASE_TIMEOUT = 8
_CHECKSUM_ASSET = "SHA256SUMS"
_CHECKSUM_READ_LIMIT = 65536
_RELEASE_READ_LIMIT = 4 * 1024 * 1024
_WHEEL_READ_LIMIT = 64 * 1024 * 1024
_READ_FAILURES = (urllib.error.URLError, http.client.HTTPException, TimeoutError, ValueError, OSError)
_SHA256_HEX = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True, slots=True)
class ReleaseInfo:
    """Install-relevant fields from the latest public GitHub release."""

    version: str
    tag: str
    wheel_url: str | None
    checksums_url: str | None = None

    @property
    def wheel_name(self) -> str:
        return f"deepr_research-{self.version}-py3-none-any.whl"


def _detect_origin() -> str:
    """Best-effort detection of how deepr was installed.

    Returns editable, uv, pipx, or pip, preserving the installed owner.
    """
    try:
        dist = importlib_metadata.distribution(PACKAGE)
        direct_url = dist.read_text("direct_url.json")
        if direct_url:
            direct_metadata = json.loads(direct_url)
            if isinstance(direct_metadata, dict):
                directory_info = direct_metadata.get("dir_info")
                if isinstance(directory_info, dict) and directory_info.get("editable") is True:
                    return "editable"
    except (importlib_metadata.PackageNotFoundError, OSError, ValueError):
        pass

    if (Path(sys.prefix) / "uv-receipt.toml").is_file():
        return "uv"
    if (Path(sys.prefix) / "pipx_metadata.json").is_file():
        return "pipx"
    prefix = sys.prefix.replace("\\", "/").lower()
    if "/pipx/" in prefix or prefix.endswith("/pipx"):
        return "pipx"
    return "pip"


def _version_tuple(v: str) -> tuple[int, ...]:
    """Parse a dotted version into an int tuple for comparison.

    Tolerant of pre-release suffixes (e.g. "2.15.0rc1") by keeping only the
    leading numeric run of each dotted segment; returns (0,) on garbage so
    comparison never raises.
    """
    parts: list[int] = []
    for segment in v.split("."):
        digits = ""
        for ch in segment:
            if ch.isdigit():
                digits += ch
            else:
                break
        parts.append(int(digits) if digits else 0)
    return tuple(parts) or (0,)


def _release_from_payload(payload: object) -> ReleaseInfo | None:
    """Validate and reduce a GitHub release response."""
    if not isinstance(payload, dict):
        return None

    tag_value = payload.get("tag_name")
    if not isinstance(tag_value, str) or not tag_value.strip():
        return None
    tag = tag_value.strip()
    version = tag.removeprefix("v")
    if not version:
        return None
    expected_wheel_name = f"deepr_research-{version}-py3-none-any.whl"

    found: dict[str, str] = {}
    assets = payload.get("assets")
    if isinstance(assets, list):
        for asset in assets:
            if not isinstance(asset, dict):
                continue
            name = asset.get("name")
            url = asset.get("browser_download_url")
            if (
                isinstance(name, str)
                and name in {expected_wheel_name, _CHECKSUM_ASSET}
                and isinstance(url, str)
                and url.startswith(_RELEASE_ASSET_PREFIX)
            ):
                found.setdefault(name, url)

    return ReleaseInfo(
        version=version,
        tag=tag,
        wheel_url=found.get(expected_wheel_name),
        checksums_url=found.get(_CHECKSUM_ASSET),
    )


def _read_release_bytes(url: str, *, accept: str, limit: int) -> bytes:
    """Read a bounded GitHub release response over HTTPS and nothing else."""
    if not url.startswith("https://"):
        raise ValueError("release URLs must use https")
    request = urllib.request.Request(
        f"https://{url.removeprefix('https://')}",
        headers={
            "Accept": accept,
            "User-Agent": "deepr-upgrade",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(request, timeout=_RELEASE_TIMEOUT) as response:
        if not str(response.geturl()).startswith("https://"):
            raise ValueError("release download left https")
        body: bytes = response.read(limit + 1)
    if len(body) > limit:
        raise ValueError("release response exceeds the expected size")
    return body


def digest_from_checksums(text: str, file_name: str) -> str | None:
    """Return the one SHA-256 digest that a checksum file gives for a file.

    One line form only, the same in the install scripts: 64 lowercase hex
    characters, two spaces (or a space and ``*``), then the file name.
    """
    digests = {
        line[:64]
        for line in text.splitlines()
        if line[64:] in {f"  {file_name}", f" *{file_name}"} and _SHA256_HEX.fullmatch(line[:64])
    }
    return digests.pop() if len(digests) == 1 else None


def _published_wheel_digest(release: ReleaseInfo) -> str | None:
    """Fetch the digest the release publishes for its wheel, or None when it cannot be read."""
    if release.checksums_url is None:
        return None
    try:
        body = _read_release_bytes(release.checksums_url, accept="application/octet-stream", limit=_CHECKSUM_READ_LIMIT)
        return digest_from_checksums(body.decode("ascii"), release.wheel_name)
    except _READ_FAILURES:
        return None


def _checked_wheel_file(release: ReleaseInfo, digest: str, directory: Path) -> Path | None:
    """Download the wheel into ``directory`` and return it only if its bytes match ``digest``."""
    if release.wheel_url is None:
        return None
    try:
        body = _read_release_bytes(release.wheel_url, accept="application/octet-stream", limit=_WHEEL_READ_LIMIT)
    except _READ_FAILURES:
        return None
    if hashlib.sha256(body).hexdigest() != digest:
        return None
    target = directory / release.wheel_name
    target.write_bytes(body)
    return target


def _fetch_latest_release() -> ReleaseInfo | None:
    """Return the latest GitHub release, or None when unavailable or invalid."""
    try:
        body = _read_release_bytes(_RELEASE_API_URL, accept="application/vnd.github+json", limit=_RELEASE_READ_LIMIT)
        return _release_from_payload(json.loads(body.decode("utf-8")))
    except _READ_FAILURES:
        return None


def _upgrade_command(origin: str, wheel_url: str) -> list[str] | None:
    """The argv to upgrade for a given install origin (None = manual steps).

    ``wheel_url`` is a checked local wheel for uv, whose tool installer does
    not check a hash in a URL, and a URL carrying ``#sha256=`` for pipx and
    pip, which refuse different bytes themselves.
    """
    if origin == "uv":
        if not _patched_uv_available():
            raise click.ClickException(
                "uv 0.13.8 or newer is required. Update uv through its official instructions, then retry. No changes were made."
            )
        return ["uv", "tool", "install", "--force", "--python", "3.15.3", "--managed-python", wheel_url]
    if origin == "pipx":
        if (
            sys.implementation.name != "cpython"
            or sys.version_info[:2] not in {(3, 11), (3, 12), (3, 13), (3, 14), (3, 15)}
            or sys.version_info.releaselevel != "final"
        ):
            return None
        return ["pipx", "install", "--force", "--python", getattr(sys, "_base_executable", sys.executable), wheel_url]
    if origin == "pip":
        if sys.prefix == sys.base_prefix and (Path(sysconfig.get_path("stdlib")) / "EXTERNALLY-MANAGED").is_file():
            return None
        return [sys.executable, "-m", "pip", "install", "--upgrade", wheel_url]
    return None  # editable: handled with guidance, never auto-run


def _invoke_upgrade_tool(
    command: list[str], *, probe: bool = False, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    """Keep read-only probes bounded and installation output attached to the terminal."""
    return subprocess.run(  # noqa: S603 - only fixed manager argv from this module
        command, check=False, env=env, capture_output=probe, text=True, timeout=10 if probe else None
    )


def _patched_uv_available() -> bool:
    """Refuse unsafe or unknown acquisition tools without running an install."""
    executable = shutil.which("uv")
    if executable is None:
        return False
    try:
        result = _invoke_upgrade_tool([executable, "--version"], probe=True)
    except (OSError, subprocess.TimeoutExpired):
        return False
    match = re.fullmatch(r"uv ([0-9]+)\.([0-9]+)\.([0-9]+)(?: .*)?", result.stdout.strip())
    return result.returncode == 0 and match is not None and tuple(map(int, match.groups())) >= (0, 13, 8)


def _release_for_command(ctx: click.Context, *, check: bool) -> ReleaseInfo | None:
    """Load release metadata and handle a safe network failure."""
    release = _fetch_latest_release()
    if release is not None:
        return release

    click.echo(
        "Could not read the latest GitHub release (offline, rate limited, or invalid response).",
    )
    if check:
        return None
    print_error("No changes were made. Try again when GitHub Releases is reachable.")
    ctx.exit(1)


def _checked_install_command(ctx: click.Context, origin: str, release: ReleaseInfo, download_dir: Path) -> list[str]:
    """Build the install argv for a wheel checked against its published digest, or exit without changes."""
    if release.wheel_url is None:
        print_error(
            f"GitHub release {release.tag} has no supported Deepr wheel asset. No changes were made.",
        )
        ctx.exit(1)

    digest = _published_wheel_digest(release)
    if digest is None:
        print_error(
            f"GitHub release {release.tag} publishes no readable SHA-256 checksum for its wheel. No changes were made.",
        )
        ctx.exit(1)

    source = f"{release.wheel_url}#sha256={digest}"
    if origin == "uv":
        checked = _checked_wheel_file(release, digest, download_dir)
        if checked is None:
            print_error(
                f"The {release.tag} wheel could not be downloaded or does not match its published SHA-256. "
                "No changes were made.",
            )
            ctx.exit(1)
        source = str(checked)

    cmd = _upgrade_command(origin, source)
    if cmd is None:  # pragma: no cover - defensive; origin is pipx/pip here
        print_error(
            "Automatic upgrade is unavailable for this interpreter or managed system environment. Rerun the installer to select a supported isolated tool environment."
        )
        ctx.exit(1)
    return cmd


@click.command()
@click.option("--check", is_flag=True, help="Only check whether a newer version is available; do not install.")
@click.pass_context
def upgrade(ctx: click.Context, check: bool) -> None:
    """Update deepr to the latest released version.

    Detects how deepr was installed (uv, pipx, pip, or an editable source
    checkout) and runs the right update. Use --check to see whether a newer
    version exists without installing anything.
    """
    current = __version__
    click.echo(f"deepr {current}")

    release = _release_for_command(ctx, check=check)
    if release is None:
        return

    latest = release.version
    if _version_tuple(latest) <= _version_tuple(current):
        print_success(f"Already up to date (latest GitHub release is {release.tag}).")
        return

    click.echo(f"A newer version is available: {release.tag}")

    if check:
        if release.wheel_url is None:
            click.echo("That release does not include a supported Deepr wheel asset.")
        return

    origin = _detect_origin()

    if origin == "editable":
        click.echo("")
        click.echo("deepr is installed from a source checkout (editable). To update:")
        click.echo("  git -C <your deepr checkout> pull")
        click.echo("  pipx install -e .   # or: pip install -e .")
        return

    with tempfile.TemporaryDirectory(prefix="deepr-upgrade-") as download_dir:
        _run_checked_upgrade(ctx, origin, release, Path(download_dir))


def _run_checked_upgrade(ctx: click.Context, origin: str, release: ReleaseInfo, download_dir: Path) -> None:
    """Install the checked wheel through the owning tool manager."""
    cmd = _checked_install_command(ctx, origin, release, download_dir)

    click.echo(f"==> Upgrading via: {' '.join(cmd)}")
    try:
        install_env = os.environ.copy()
        install_env.setdefault("PYYAML_FORCE_LIBYAML", "0")
        result = _invoke_upgrade_tool(cmd, env=install_env)
    except FileNotFoundError:
        print_error(f"Upgrade tool not found: {cmd[0]}. Install it or upgrade manually.")
        ctx.exit(1)

    if result.returncode != 0:
        print_error(f"Upgrade command exited with status {result.returncode}.")
        ctx.exit(result.returncode)

    print_success("Upgrade complete. Run 'deepr --version' in a new shell to confirm.")
