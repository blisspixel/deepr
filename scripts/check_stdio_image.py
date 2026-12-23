"""Exercise the real MCP entry point without a checkout, network or provider keys."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from typing import Any

PACKAGE = "ghcr.io/blisspixel/deepr"
SOURCE = "https://github.com/blisspixel/deepr"
PROTOCOL = "2025-06-18"  # Legacy initialize version; 2026-07-28 is verified via mcp conformance.
REQUESTS = [
    {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": PROTOCOL,
            "clientInfo": {"name": "stdio-image-check", "version": "1"},
            "capabilities": {},
        },
    },
    {"jsonrpc": "2.0", "method": "notifications/initialized"},
    {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
]


def docker(*args: str, stdin: str = "") -> str:
    return subprocess.run(
        ["docker", *args], input=stdin, capture_output=False, stdout=subprocess.PIPE, text=True, check=True, timeout=150
    ).stdout


def verify_image(image: dict[str, Any], version: str, revision: str) -> None:
    config = image["Config"]
    if (image["Os"], image["Architecture"]) != ("linux", "amd64"):
        raise ValueError("Only linux/amd64 is qualified")
    if config["User"] != "deepr" or config["Entrypoint"] != ["python", "-m", "deepr.mcp.server"]:
        raise ValueError("Expected the non-root stdio entry point")
    for key, expected in (("source", SOURCE), ("version", version), ("revision", revision)):
        if config["Labels"].get(f"org.opencontainers.image.{key}") != expected:
            raise ValueError(f"Wrong image {key}")


def verify_handshake(stdout: str, version: str) -> int:
    responses = [json.loads(line) for line in stdout.splitlines()]
    if len(responses) != 2 or any(row.get("jsonrpc") != "2.0" or "error" in row for row in responses):
        raise ValueError("Unexpected JSON-RPC stream")
    results = {row["id"]: row["result"] for row in responses}
    if results[1]["protocolVersion"] != PROTOCOL or results[1]["serverInfo"] != {
        "name": "deepr-research",
        "version": version,
    }:
        raise ValueError("Wrong protocol or application version")
    tools = results[2]["tools"]
    if not isinstance(tools, list) or not tools or not all(tool.get("name") for tool in tools):
        raise ValueError("No usable tools advertised")
    return len(tools)


def smoke(ref: str, version: str, revision: str, volume: str | None = None, *, rollback: bool = False) -> None:
    (image,) = json.loads(docker("image", "inspect", ref))
    verify_image(image, version, revision)
    # Use the inspected ID for every invocation, even if a local tag changes.
    image_id = image["Id"]
    run = ["run", "--rm", "--network", "none", "--env", "PYTHON_DOTENV_DISABLED=1"]
    if volume:
        run.extend(["--volume", f"{volume}:/app/data"])
    probe = (
        "import os, pathlib, deepr; "
        "home = pathlib.Path.home(); "
        "assert os.getuid() != 0 and home == pathlib.Path('/app/data'); "
        "assert home.stat().st_uid == os.getuid() and home.stat().st_mode & 0o077 == 0; "
        "assert os.environ['DEEPR_DATA_DIR'] == str(home); "
        "assert (pathlib.Path(deepr.__file__).parent / 'web/frontend/dist/index.html').is_file(); "
        "assert not pathlib.Path('/app/src/deepr/web/frontend/node_modules').exists()"
    )
    if volume and not rollback:
        probe += (
            "; pathlib.Path('/app/data/marker').write_text('retained')"
            "; from deepr.experts.profile import ExpertProfile, ExpertStore"
            "; ExpertStore(create=True).save(ExpertProfile(name='StdioRollbackCheck', domain='verification', vector_store_id='vs_stdio'))"
        )
    docker(*run, "--entrypoint", "python", image_id, "-c", probe)
    report = docker(*run, "--entrypoint", "deepr", image_id, "mcp", "conformance", "--json")
    if json.loads(report)["summary"]["ok"] is not True:
        raise ValueError("Offline conformance failed")
    messages = "".join(json.dumps(row) + "\n" for row in REQUESTS)
    count = verify_handshake(docker(*run, "-i", image_id, stdin=messages), version)
    if volume:
        volume_check = (
            "from pathlib import Path; assert Path('/app/data/marker').read_text() == 'retained'; "
            "from deepr.experts.profile import ExpertStore; "
            "loaded = ExpertStore(create=False).load('StdioRollbackCheck'); "
            "assert loaded is not None and loaded.domain == 'verification'"
        )
        docker(*run, "--entrypoint", "python", image_id, "-c", volume_check)
    print(f"Verified {ref} at {revision}, version {version}, {count} tools, offline and non-root", flush=True)


def pull_and_check(releases: list[tuple[str, str, str]]) -> None:
    """Exercise a new digest then the previous digest using one ephemeral mount."""
    volume = docker("volume", "create").strip()
    if not re.fullmatch("[a-f0-9]{64}", volume):
        raise ValueError("Expected a fresh anonymous Docker volume")
    try:
        for index, (digest, version, revision) in enumerate(releases):
            if not re.fullmatch(r"sha256:[a-f0-9]{64}", digest) or (index and digest == releases[0][0]):
                raise ValueError("Expected a distinct registry digest")
            ref = f"{PACKAGE}@{digest}"
            docker("pull", "--platform", "linux/amd64", ref)
            smoke(ref, version, revision, volume, rollback=bool(index))
    finally:
        docker("volume", "rm", volume)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", help="Local image to test, or a registry digest with --pull")
    parser.add_argument("version")
    parser.add_argument("revision")
    parser.add_argument("--pull", action="store_true")
    parser.add_argument("--previous", nargs=3, metavar=("DIGEST", "VERSION", "REVISION"))
    args = parser.parse_args()
    if args.pull:
        candidates = [(args.image, args.version, args.revision)]
        if args.previous:
            candidates.append(tuple(args.previous))
        pull_and_check(candidates)
    else:
        smoke(args.image, args.version, args.revision)
