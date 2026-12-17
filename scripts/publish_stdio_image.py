"""Publish one already verified image to the release-only Deepr registry path."""

from __future__ import annotations

import base64
import http.client
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPOSITORY = "blisspixel/deepr"
PACKAGE = f"ghcr.io/{REPOSITORY}"
MINIMUM = "v2.51.25"
DIGEST = r"sha256:[a-f0-9]{64}"
ACCEPT = ", ".join(
    [
        "application/vnd.oci.image.manifest.v1+json",
        "application/vnd.oci.image.index.v1+json",
        "application/vnd.docker.distribution.manifest.v2+json",
        "application/vnd.docker.distribution.manifest.list.v2+json",
    ]
)


def version(tag: str) -> tuple[int, ...]:
    if not re.fullmatch(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", tag):
        raise ValueError("Expected a stable vMAJOR.MINOR.PATCH tag")
    return tuple(map(int, tag[1:].split(".")))


def check_opt_in(tag: str) -> str:
    """Require a deliberate first release even on a manual dispatch."""
    first = os.environ.get("DEEPR_STDIO_FIRST_TAG", "")
    if not first or not version(MINIMUM) <= version(first) <= version(tag):
        raise ValueError("Release is outside the enabled stdio image range")
    return first


def previous_tag(tag: str, tags: list[str]) -> str | None:
    first = check_opt_in(tag)
    if tag == first:
        return None
    if first not in tags:
        raise ValueError("First stdio release is missing from the tag history")
    stable = (item for item in tags if re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", item))
    return max((item for item in stable if version(first) <= version(item) < version(tag)), key=version)


def registry_get(path: str, authorization: str) -> tuple[int, str, dict]:
    # Never forward credentials across redirects or to a host supplied by an event.
    connection = http.client.HTTPSConnection("ghcr.io", timeout=30)
    try:
        connection.request("GET", path, headers={"Authorization": authorization, "Accept": ACCEPT})
        response = connection.getresponse()
        if response.status not in (200, 404):
            raise RuntimeError(f"GHCR returned HTTP {response.status}")
        return response.status, response.getheader("Docker-Content-Digest", ""), json.loads(response.read())
    finally:
        connection.close()


def manifest(tag: str, authorization: str) -> str | None:
    version(tag)
    status, digest, body = registry_get(f"/v2/{REPOSITORY}/manifests/{tag}", authorization)
    if status == 404 and [item["code"] for item in body.get("errors", [])] in (["NAME_UNKNOWN"], ["MANIFEST_UNKNOWN"]):
        return None
    if status != 200 or not re.fullmatch(DIGEST, digest):
        raise RuntimeError("Could not establish registry tag state")
    return digest


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], text=True).strip()


def publish(tag: str, image_id: str) -> None:
    check_opt_in(tag)
    previous = previous_tag(tag, git("tag", "--merged", f"refs/tags/{tag}").splitlines())
    token = os.environ.pop("GH_TOKEN")
    actor = os.environ["GITHUB_ACTOR"]
    basic = base64.b64encode(f"{actor}:{token}".encode()).decode("ascii")
    _, _, body = registry_get(f"/token?service=ghcr.io&scope=repository:{REPOSITORY}:pull,push", f"Basic {basic}")
    authorization = "Bearer " + body["token"]
    outputs = {}
    if previous:
        prior = manifest(previous, authorization)
        if not prior:
            raise RuntimeError(f"Missing rollback image for {previous}")
        outputs["previous"] = prior
        outputs["previous_version"] = previous[1:]
        outputs["previous_revision"] = git("rev-list", "-1", f"refs/tags/{previous}")
    if manifest(tag, authorization):
        raise RuntimeError(f"Refusing to overwrite {tag}. Inspect the recorded digest or publish a patch.")

    ref = f"{PACKAGE}:{tag}"
    with tempfile.TemporaryDirectory() as config:
        docker = ["docker", "--config", config]
        subprocess.run(
            [*docker, "login", "ghcr.io", "-u", actor, "--password-stdin"], input=token, text=True, check=True
        )
        current = subprocess.check_output([*docker, "image", "inspect", "--format={{.Id}}", ref], text=True).strip()
        if current != image_id or not re.fullmatch(DIGEST, current):
            raise ValueError("Local candidate changed after testing")
        log = subprocess.check_output([*docker, "push", ref], text=True)
    match = re.search(rf"digest: ({DIGEST})\b", log)
    if not match:
        raise RuntimeError("Push returned no digest. Inspect the registry before retrying.")
    digest = match[1]
    print(f"Pushed {ref} at {digest}")
    if manifest(tag, authorization) != digest or outputs.get("previous") == digest:
        raise RuntimeError("Published digest does not match the new release")
    outputs["digest"] = digest
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as output:
        for key, value in outputs.items():
            print(f"{key}={value}", file=output)
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as summary:
        print(f"Published `{ref}` from `{git('rev-list', '-1', f'refs/tags/{tag}')}`.", file=summary)
        print(f"\nPin `{PACKAGE}@{digest}`. Check the independent pull job before use.", file=summary)
        if previous:
            print(f"\nRollback candidate `{previous}` at `{outputs['previous']}`.", file=summary)


if __name__ == "__main__":
    publish(*sys.argv[1:])
