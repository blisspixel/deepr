"""Contract and offline negative controls for the optional stdio release."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import Mock

import pytest
import yaml

from scripts import check_stdio_image as check
from scripts import publish_stdio_image as publish

ROOT = Path(__file__).resolve().parents[3]
VERSION = "2.51.25"
REVISION = "a" * 40
IMAGE = "sha256:" + "a" * 64
DIGEST = "sha256:" + "b" * 64
OLD = "sha256:" + "c" * 64
VOLUME = "d" * 64


def test_stdio_server_has_a_writable_private_home_for_canonical_cost_state() -> None:
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "-d /app/data deepr" in dockerfile
    assert "install -d -m 0700 -o deepr -g deepr /app/data /app/data/reports" in dockerfile
    assert "ENV HOME=/app/data DEEPR_DATA_DIR=/app/data PYTHON_DOTENV_DISABLED=1" in dockerfile
    assert "DEEPR_COST_DATA_DIR" not in dockerfile
    assert "USER deepr" in dockerfile


def test_image_publication_is_separate_and_scoped() -> None:
    workflow = yaml.safe_load((ROOT / ".github/workflows/stdio-image.yml").read_text(encoding="utf-8"))
    triggers = workflow.get("on", workflow.get(True))
    assert set(triggers) == {"workflow_run", "workflow_dispatch"}
    assert triggers["workflow_run"] == {"workflows": ["Release"], "types": ["completed"]}
    assert workflow["permissions"] == {}
    assert workflow["concurrency"] == {"group": "ghcr-deepr-stdio", "cancel-in-progress": False, "queue": "max"}
    build, pull = workflow["jobs"]["publish"], workflow["jobs"]["pull"]
    assert build["if"].startswith("vars.DEEPR_STDIO_FIRST_TAG != '' && github.event.repository.private == false &&")
    assert build["env"]["DEEPR_STDIO_FIRST_TAG"] == "${{ vars.DEEPR_STDIO_FIRST_TAG }}"
    assert "refs/heads/main" in build["if"] and "conclusion == 'success'" in build["if"]
    assert build["permissions"] == {"contents": "read", "packages": "write"}
    assert pull["permissions"] == {"contents": "read", "packages": "read"}
    assert pull["needs"] == "publish"
    assert "checkout" not in str(pull["steps"])
    assert all(job["runs-on"] == "ubuntu-latest" and job["timeout-minutes"] <= 30 for job in (build, pull))
    assert not build["steps"][0]["with"]["persist-credentials"]
    steps = "\n".join(step.get("run", "") for step in build["steps"])
    assert "isImmutable" in steps and "merge-base --is-ancestor" in steps
    assert steps.index("git archive") < steps.index("docker build") < steps.index("check_stdio_image.py")
    assert steps.index("check_stdio_image.py") < steps.index("publish_stdio_image.py")
    assert "--platform linux/amd64" in steps and ":latest" not in steps


def image_info() -> dict:
    return {
        "Id": IMAGE,
        "Os": "linux",
        "Architecture": "amd64",
        "Config": {
            "User": "deepr",
            "Entrypoint": ["python", "-m", "deepr.mcp.server"],
            "Labels": {
                "org.opencontainers.image.source": check.SOURCE,
                "org.opencontainers.image.version": VERSION,
                "org.opencontainers.image.revision": REVISION,
            },
        },
    }


def replies() -> str:
    info = {"name": "deepr-research", "version": VERSION}
    init = {"serverInfo": info, "protocolVersion": check.PROTOCOL}
    listed = {"tools": [{"name": "discover"}]}
    return "\n".join(
        json.dumps({"jsonrpc": "2.0", "id": i, "result": result}) for i, result in enumerate([init, listed], 1)
    )


def test_offline_entrypoint_and_label_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    run = Mock(side_effect=[json.dumps([image_info()]), "", '{"summary":{"ok":true}}', replies()])
    monkeypatch.setattr(check, "docker", run)
    check.smoke("candidate", VERSION, REVISION)
    for call in run.call_args_list[1:]:
        assert call.args[:4] == ("run", "--rm", "--network", "none")
        assert IMAGE in call.args
    assert "--entrypoint" not in run.call_args.args
    assert run.call_args.args[-2:] == ("-i", IMAGE)
    assert [json.loads(line)["method"] for line in run.call_args.kwargs["stdin"].splitlines()] == [
        "initialize",
        "notifications/initialized",
        "tools/list",
    ]
    assert check.PROTOCOL == "2025-06-18"

    vol_run = Mock(side_effect=[json.dumps([image_info()]), "", '{"summary":{"ok":true}}', replies(), ""])
    monkeypatch.setattr(check, "docker", vol_run)
    check.smoke("candidate", VERSION, REVISION, VOLUME, rollback=False)
    assert "StdioRollbackCheck" in vol_run.call_args_list[1].args[-1]
    assert "ExpertStore(create=False).load('StdioRollbackCheck')" in vol_run.call_args_list[4].args[-1]

    rb_run = Mock(side_effect=[json.dumps([image_info()]), "", '{"summary":{"ok":true}}', replies(), ""])
    monkeypatch.setattr(check, "docker", rb_run)
    check.smoke("previous", VERSION, REVISION, VOLUME, rollback=True)
    assert "StdioRollbackCheck" not in rb_run.call_args_list[1].args[-1]
    assert "ExpertStore(create=False).load('StdioRollbackCheck')" in rb_run.call_args_list[4].args[-1]


@pytest.mark.parametrize("field", ["Architecture", "User", "Entrypoint", "revision", "version", "source"])
def test_drift_fails_before_starting_the_container(field: str) -> None:
    info = image_info()
    if field == "Architecture":
        info[field] = "arm64"
    elif field in ("User", "Entrypoint"):
        info["Config"][field] = "root"
    else:
        info["Config"]["Labels"][f"org.opencontainers.image.{field}"] = "wrong"
    with pytest.raises(ValueError):
        check.verify_image(info, VERSION, REVISION)


@pytest.mark.parametrize(
    "stream", [replies().replace(VERSION, "0.0.1"), replies().replace("discover", ""), replies() + "\n{}"]
)
def test_wrong_app_empty_tools_or_extra_output_are_not_success(stream: str) -> None:
    with pytest.raises(ValueError):
        check.verify_handshake(stream, VERSION)


def test_rollback_uses_two_digests_and_one_disposable_mount(monkeypatch: pytest.MonkeyPatch) -> None:
    docker = Mock(side_effect=[VOLUME, "", "", ""])
    smoke = Mock()
    monkeypatch.setattr(check, "docker", docker)
    monkeypatch.setattr(check, "smoke", smoke)
    check.pull_and_check([(DIGEST, "2.51.26", "new"), (OLD, VERSION, REVISION)])
    assert [call.args[-1] for call in docker.call_args_list[1:3]] == [f"{check.PACKAGE}@{d}" for d in (DIGEST, OLD)]
    assert [call.args[-1] for call in smoke.call_args_list] == [VOLUME, VOLUME]
    assert [call.kwargs["rollback"] for call in smoke.call_args_list] == [False, True]
    docker.assert_called_with("volume", "rm", VOLUME)


@pytest.mark.parametrize("tag", ["latest", "v2.51.25-rc1", "v02.51.25", "v2.51.23", "v2.51.25\n", "--help"])
def test_unsupported_tags_are_rejected(tag: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEEPR_STDIO_FIRST_TAG", publish.MINIMUM)
    with pytest.raises(ValueError):
        publish.previous_tag(tag, [])


def test_previous_release_is_ordered_numerically(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEEPR_STDIO_FIRST_TAG", "v2.51.100")
    assert publish.previous_tag("v2.52.10", ["v2.52.9", "v2.52.11", "v2.52.10-rc", "v2.51.100"]) == "v2.52.9"


@pytest.mark.parametrize("response", [(404, "", {}), (404, "", {"errors": [{"code": "DENIED"}]}), (200, "bogus", {})])
def test_ambiguous_tag_state_never_allows_a_push(monkeypatch: pytest.MonkeyPatch, response: tuple) -> None:
    monkeypatch.setattr(publish, "registry_get", Mock(return_value=response))
    with pytest.raises(RuntimeError):
        publish.manifest(publish.MINIMUM, "unused")


@pytest.fixture
def registry(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Mock:
    monkeypatch.setenv("DEEPR_STDIO_FIRST_TAG", publish.MINIMUM)
    monkeypatch.setenv("GH_TOKEN", "test-only")
    monkeypatch.setenv("GITHUB_ACTOR", "publisher")
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "output"))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "summary"))
    monkeypatch.setattr(publish, "git", lambda *args: publish.MINIMUM if args[0] == "tag" else REVISION)
    monkeypatch.setattr(publish, "subprocess", Mock())
    get = Mock()
    monkeypatch.setattr(publish, "registry_get", get)
    return get


AUTH = (200, "", {"token": "opaque"})
ABSENT = (404, "", {"errors": [{"code": "MANIFEST_UNKNOWN"}]})


@pytest.mark.parametrize("first", [None, "", "true", "v2.51.24", "v2.52.0"])
def test_no_registry_access_without_an_approved_range(
    registry: Mock, monkeypatch: pytest.MonkeyPatch, first: str | None
) -> None:
    if first is None:
        monkeypatch.delenv("DEEPR_STDIO_FIRST_TAG")
    else:
        monkeypatch.setenv("DEEPR_STDIO_FIRST_TAG", first)
    with pytest.raises(ValueError):
        publish.publish(publish.MINIMUM, IMAGE)
    registry.assert_not_called()
    assert not publish.subprocess.mock_calls


def test_first_publication_can_wait_for_a_later_patch(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEEPR_STDIO_FIRST_TAG", "v2.52.3")
    assert publish.previous_tag("v2.52.3", [publish.MINIMUM]) is None
    with pytest.raises(ValueError, match="missing"):
        publish.previous_tag("v2.52.4", [publish.MINIMUM])


def test_existing_version_never_logs_in_or_pushes(registry: Mock) -> None:
    registry.side_effect = [AUTH, (200, DIGEST, {})]
    with pytest.raises(RuntimeError, match="overwrite"):
        publish.publish(publish.MINIMUM, IMAGE)
    assert not publish.subprocess.mock_calls


def test_changed_candidate_cannot_be_pushed(registry: Mock) -> None:
    registry.side_effect = [AUTH, ABSENT]
    publish.subprocess.check_output.return_value = OLD
    with pytest.raises(ValueError, match="candidate changed"):
        publish.publish(publish.MINIMUM, IMAGE)
    assert publish.subprocess.check_output.call_count == 1


def test_publish_records_registry_digest_and_prior_release(registry: Mock, tmp_path: Path) -> None:
    registry.side_effect = [AUTH, (200, OLD, {}), ABSENT, (200, DIGEST, {})]
    publish.subprocess.check_output.side_effect = [IMAGE, f"v2.51.26: digest: {DIGEST} size: 123"]
    publish.publish("v2.51.26", IMAGE)
    assert publish.subprocess.check_output.call_args.args[0][-2:] == ["push", f"{check.PACKAGE}:v2.51.26"]
    assert "--password-stdin" in publish.subprocess.run.call_args.args[0]
    assert "test-only" not in str(publish.subprocess.run.call_args.args[0])
    output = (tmp_path / "output").read_text()
    assert f"digest={DIGEST}" in output and f"previous={OLD}" in output
    assert f"{check.PACKAGE}@{DIGEST}" in (tmp_path / "summary").read_text()
