"""Tests for the `deepr upgrade` self-update command."""

from __future__ import annotations

import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
from click.testing import CliRunner

from deepr.cli.commands import upgrade as upgrade_mod
from deepr.cli.commands.upgrade import upgrade

WHEEL_URL = "https://github.com/blisspixel/deepr/releases/download/v9.9.9/deepr_research-9.9.9-py3-none-any.whl"
CHECKSUMS_URL = "https://github.com/blisspixel/deepr/releases/download/v9.9.9/SHA256SUMS"
WHEEL_DIGEST = "ab" * 32
CHECKED_WHEEL_URL = f"{WHEEL_URL}#sha256={WHEEL_DIGEST}"


@pytest.fixture(autouse=True)
def _published_digest(monkeypatch):
    """Runs never reach the network: the release publishes one known digest."""
    monkeypatch.setattr(upgrade_mod, "_published_wheel_digest", lambda _release: WHEEL_DIGEST)
    monkeypatch.setattr(
        upgrade_mod, "_checked_wheel_file", lambda release, _digest, directory: directory / release.wheel_name
    )


def _release(version: str = "9.9.9", wheel_url: str | None = WHEEL_URL) -> upgrade_mod.ReleaseInfo:
    return upgrade_mod.ReleaseInfo(version=version, tag=f"v{version}", wheel_url=wheel_url)


class TestVersionTuple:
    def test_basic(self):
        assert upgrade_mod._version_tuple("2.14.0") == (2, 14, 0)

    def test_prerelease_suffix_is_tolerated(self):
        assert upgrade_mod._version_tuple("2.15.0rc1") == (2, 15, 0)

    def test_ordering(self):
        assert upgrade_mod._version_tuple("2.14.0") < upgrade_mod._version_tuple("2.15.0")
        assert upgrade_mod._version_tuple("2.14.0") < upgrade_mod._version_tuple("2.14.1")

    def test_garbage_is_zero_not_an_error(self):
        assert upgrade_mod._version_tuple("garbage") == (0,)


def test_detect_origin_recognizes_editable_direct_url(monkeypatch):
    distribution = SimpleNamespace(read_text=lambda _name: '{"dir_info": {"editable": true}}')
    monkeypatch.setattr(upgrade_mod.importlib_metadata, "distribution", lambda _name: distribution)

    assert upgrade_mod._detect_origin() == "editable"


class TestUpgradeCheck:
    def test_check_reports_newer_available(self, monkeypatch):
        monkeypatch.setattr(upgrade_mod, "__version__", "2.14.0")
        monkeypatch.setattr(upgrade_mod, "_fetch_latest_release", lambda: _release("2.15.0"))

        result = CliRunner().invoke(upgrade, ["--check"])

        assert result.exit_code == 0
        assert "2.15.0" in result.output
        assert "newer version is available" in result.output

    def test_check_reports_up_to_date(self, monkeypatch):
        monkeypatch.setattr(upgrade_mod, "__version__", "2.15.0")
        monkeypatch.setattr(upgrade_mod, "_fetch_latest_release", lambda: _release("2.15.0"))

        result = CliRunner().invoke(upgrade, ["--check"])

        assert result.exit_code == 0
        assert "up to date" in result.output.lower()

    def test_check_handles_offline(self, monkeypatch):
        monkeypatch.setattr(upgrade_mod, "_fetch_latest_release", lambda: None)

        result = CliRunner().invoke(upgrade, ["--check"])

        assert result.exit_code == 0
        assert "could not read the latest github release" in result.output.lower()

    def test_check_never_invokes_subprocess(self, monkeypatch):
        monkeypatch.setattr(upgrade_mod, "_fetch_latest_release", lambda: _release())

        def _boom(*a, **k):  # pragma: no cover - must not be called
            raise AssertionError("subprocess.run must not run under --check")

        monkeypatch.setattr(subprocess, "run", _boom)
        result = CliRunner().invoke(upgrade, ["--check"])
        assert result.exit_code == 0

    def test_check_reports_missing_wheel(self, monkeypatch):
        monkeypatch.setattr(upgrade_mod, "_fetch_latest_release", lambda: _release(wheel_url=None))

        result = CliRunner().invoke(upgrade, ["--check"])

        assert result.exit_code == 0
        assert "does not include a supported deepr wheel" in result.output.lower()


class TestReleasePayload:
    def test_selects_supported_wheel(self):
        payload = {
            "tag_name": "v9.9.9",
            "assets": [
                {"name": "notes.txt", "browser_download_url": f"{WHEEL_URL}.txt"},
                {
                    "name": "deepr_research-9.9.9-py3-none-any.whl",
                    "browser_download_url": WHEEL_URL,
                },
            ],
        }

        assert upgrade_mod._release_from_payload(payload) == _release()

    def test_rejects_wheel_url_outside_repository(self):
        payload = {
            "tag_name": "v9.9.9",
            "assets": [
                {
                    "name": "deepr_research-9.9.9-py3-none-any.whl",
                    "browser_download_url": "https://example.com/deepr_research-9.9.9-py3-none-any.whl",
                },
            ],
        }

        assert upgrade_mod._release_from_payload(payload) == _release(wheel_url=None)

    def test_rejects_wheel_from_a_different_version(self):
        payload = {
            "tag_name": "v9.9.8",
            "assets": [
                {
                    "name": "deepr_research-9.9.9-py3-none-any.whl",
                    "browser_download_url": WHEEL_URL,
                },
            ],
        }

        assert upgrade_mod._release_from_payload(payload) == _release("9.9.8", wheel_url=None)

    def test_rejects_payload_without_tag(self):
        assert upgrade_mod._release_from_payload({"assets": []}) is None


class TestUpgradeRun:
    def test_editable_prints_git_guidance_no_subprocess(self, monkeypatch):
        monkeypatch.setattr(upgrade_mod, "_fetch_latest_release", lambda: _release())
        monkeypatch.setattr(upgrade_mod, "_detect_origin", lambda: "editable")

        def _boom(*a, **k):  # pragma: no cover
            raise AssertionError("editable installs must not auto-run an upgrade")

        monkeypatch.setattr(subprocess, "run", _boom)
        result = CliRunner().invoke(upgrade, [])

        assert result.exit_code == 0
        assert "git" in result.output.lower()
        assert "pip install -e ." in result.output

    def test_pipx_installs_release_wheel(self, monkeypatch):
        monkeypatch.setattr(upgrade_mod, "_fetch_latest_release", lambda: _release())
        monkeypatch.setattr(upgrade_mod, "_detect_origin", lambda: "pipx")
        calls: list[list[str]] = []

        def _fake_run(cmd, check=False, **_kwargs):
            calls.append(cmd)
            return subprocess.CompletedProcess(cmd, 0)

        monkeypatch.setattr(subprocess, "run", _fake_run)
        result = CliRunner().invoke(upgrade, [])

        assert result.exit_code == 0
        assert calls == [
            [
                "pipx",
                "install",
                "--force",
                "--python",
                getattr(upgrade_mod.sys, "_base_executable", upgrade_mod.sys.executable),
                CHECKED_WHEEL_URL,
            ]
        ]
        assert "complete" in result.output.lower()

    def test_pip_failure_propagates_nonzero_exit(self, monkeypatch):
        monkeypatch.setattr(upgrade_mod, "_fetch_latest_release", lambda: _release())
        monkeypatch.setattr(upgrade_mod, "_detect_origin", lambda: "pip")

        def _fake_run(cmd, check=False, **_kwargs):
            return subprocess.CompletedProcess(cmd, 1)

        monkeypatch.setattr(subprocess, "run", _fake_run)
        result = CliRunner().invoke(upgrade, [])

        assert result.exit_code == 1

    def test_offline_upgrade_exits_without_subprocess(self, monkeypatch):
        monkeypatch.setattr(upgrade_mod, "_fetch_latest_release", lambda: None)

        def _boom(*a, **k):  # pragma: no cover
            raise AssertionError("offline upgrade must not invoke a subprocess")

        monkeypatch.setattr(subprocess, "run", _boom)
        result = CliRunner().invoke(upgrade, [])

        assert result.exit_code == 1
        assert "no changes were made" in result.output.lower()

    def test_missing_wheel_exits_without_subprocess(self, monkeypatch):
        monkeypatch.setattr(upgrade_mod, "_fetch_latest_release", lambda: _release(wheel_url=None))
        monkeypatch.setattr(upgrade_mod, "_detect_origin", lambda: "pipx")

        def _boom(*a, **k):  # pragma: no cover
            raise AssertionError("missing wheel must not invoke a subprocess")

        monkeypatch.setattr(subprocess, "run", _boom)
        result = CliRunner().invoke(upgrade, [])

        assert result.exit_code == 1
        assert "no supported deepr wheel asset" in result.output.lower()

    @pytest.mark.parametrize("origin", ["uv", "pipx", "pip"])
    def test_unreadable_checksum_exits_without_subprocess(self, monkeypatch, origin):
        monkeypatch.setattr(upgrade_mod, "_fetch_latest_release", lambda: _release())
        monkeypatch.setattr(upgrade_mod, "_published_wheel_digest", lambda _release: None)
        monkeypatch.setattr(upgrade_mod, "_detect_origin", lambda: origin)

        def _boom(*a, **k):  # pragma: no cover
            raise AssertionError("an unchecked wheel must not reach a tool manager")

        monkeypatch.setattr(subprocess, "run", _boom)
        result = CliRunner().invoke(upgrade, [])

        assert result.exit_code == 1
        assert "no readable sha-256 checksum" in result.output.lower()
        assert "no changes were made" in result.output.lower()


def test_detect_origin_uses_uv_receipt_even_with_custom_tool_directory(monkeypatch, tmp_path):
    prefix = tmp_path / "custom-tools" / "deepr-research"
    prefix.mkdir(parents=True)
    (prefix / "uv-receipt.toml").write_text("[tool]\n")
    monkeypatch.setattr(upgrade_mod.sys, "prefix", str(prefix))
    monkeypatch.setattr(
        upgrade_mod.importlib_metadata, "distribution", lambda _: SimpleNamespace(read_text=lambda _: None)
    )
    assert upgrade_mod._detect_origin() == "uv"


def test_uv_upgrade_keeps_manager_and_requires_managed_stable_python(monkeypatch):
    monkeypatch.setattr(upgrade_mod, "_fetch_latest_release", lambda: _release())
    monkeypatch.setattr(upgrade_mod, "_detect_origin", lambda: "uv")
    monkeypatch.setattr(upgrade_mod.shutil, "which", lambda _: "uv")
    calls = []
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda cmd, **_: calls.append(cmd) or subprocess.CompletedProcess(cmd, 0, stdout="uv 0.13.8\n"),
    )
    result = CliRunner().invoke(upgrade, [])
    assert result.exit_code == 0
    assert calls[0] == ["uv", "--version"]
    assert calls[1][:-1] == ["uv", "tool", "install", "--force", "--python", "3.15.3", "--managed-python"]
    # uv tool install does not check a hash in a URL, so uv is handed the file this command hashed.
    source = Path(calls[1][-1])
    assert source.name == "deepr_research-9.9.9-py3-none-any.whl"
    assert source.is_absolute() and "://" not in calls[1][-1]
    assert not source.parent.exists(), "the download folder is removed after the install"


@pytest.mark.parametrize("origin", ["pipx", "pip"])
def test_pipx_and_pip_receive_the_pinned_url_without_a_second_download(monkeypatch, origin):
    monkeypatch.setattr(upgrade_mod, "_fetch_latest_release", lambda: _release())
    monkeypatch.setattr(upgrade_mod, "_detect_origin", lambda: origin)

    def _boom(*a, **k):  # pragma: no cover
        raise AssertionError("pipx and pip check the URL hash themselves")

    monkeypatch.setattr(upgrade_mod, "_checked_wheel_file", _boom)
    calls: list[list[str]] = []
    monkeypatch.setattr(subprocess, "run", lambda cmd, **_: calls.append(cmd) or subprocess.CompletedProcess(cmd, 0))

    result = CliRunner().invoke(upgrade, [])

    assert result.exit_code == 0, result.output
    assert calls[-1][-1] == CHECKED_WHEEL_URL


def test_uv_upgrade_refuses_a_wheel_that_fails_its_check(monkeypatch):
    monkeypatch.setattr(upgrade_mod, "_fetch_latest_release", lambda: _release())
    monkeypatch.setattr(upgrade_mod, "_detect_origin", lambda: "uv")
    monkeypatch.setattr(upgrade_mod, "_checked_wheel_file", lambda *_args: None)

    def _boom(*a, **k):  # pragma: no cover
        raise AssertionError("a wheel that failed its check must not reach uv")

    monkeypatch.setattr(subprocess, "run", _boom)
    result = CliRunner().invoke(upgrade, [])

    assert result.exit_code == 1
    assert "does not match its published" in " ".join(result.output.lower().split())
    assert "no changes were made" in result.output.lower()


def test_externally_managed_pip_upgrade_refuses_without_subprocess(monkeypatch, tmp_path):
    (tmp_path / "EXTERNALLY-MANAGED").write_text("[externally-managed]\n")
    monkeypatch.setattr(upgrade_mod.sys, "prefix", upgrade_mod.sys.base_prefix)
    monkeypatch.setattr(upgrade_mod.sysconfig, "get_path", lambda _: str(tmp_path))
    monkeypatch.setattr(upgrade_mod, "_fetch_latest_release", lambda: _release())
    monkeypatch.setattr(upgrade_mod, "_detect_origin", lambda: "pip")
    monkeypatch.setattr(subprocess, "run", lambda *_args, **_kwargs: pytest.fail("system environment must not mutate"))
    result = CliRunner().invoke(upgrade, [])
    assert result.exit_code != 0
    assert "supported isolated tool environment" in " ".join(result.output.split())


@pytest.mark.parametrize("explicit", [None, "0", "1"])
def test_upgrade_defaults_optional_yaml_build_without_changing_caller_environment(monkeypatch, explicit):
    import os

    if explicit is None:
        monkeypatch.delenv("PYYAML_FORCE_LIBYAML", raising=False)
    else:
        monkeypatch.setenv("PYYAML_FORCE_LIBYAML", explicit)
    monkeypatch.setattr(upgrade_mod, "_fetch_latest_release", lambda: _release())
    monkeypatch.setattr(upgrade_mod, "_detect_origin", lambda: "uv")
    monkeypatch.setattr(upgrade_mod.shutil, "which", lambda _: "uv")
    observed = []

    def run(cmd, **kwargs):
        if cmd == ["uv", "--version"]:
            return subprocess.CompletedProcess(cmd, 0, stdout="uv 0.13.8\n")
        observed.append(dict(kwargs.get("env", os.environ)))
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(subprocess, "run", run)
    result = CliRunner().invoke(upgrade, [])
    assert result.exit_code == 0, result.output
    assert observed[0]["PYYAML_FORCE_LIBYAML"] == ("0" if explicit is None else explicit)
    assert os.environ.get("PYYAML_FORCE_LIBYAML") == explicit


@pytest.mark.parametrize("output", ["uv 0.13.0", "uv 0.13.4", "uv 0.13.5", "uv 0.13.5rc1", "uv 0.13.7", "unknown"])
def test_uv_upgrade_refuses_unsafe_tool_before_install(monkeypatch, output):
    monkeypatch.setattr(upgrade_mod, "_fetch_latest_release", lambda: _release())
    monkeypatch.setattr(upgrade_mod, "_detect_origin", lambda: "uv")
    monkeypatch.setattr(upgrade_mod.shutil, "which", lambda _: "uv")
    calls = []

    def run(cmd, **kwargs):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, stdout=output)

    monkeypatch.setattr(subprocess, "run", run)
    result = CliRunner().invoke(upgrade, [])
    assert result.exit_code == 1
    assert "uv 0.13.8 or newer" in result.output
    assert calls == [["uv", "--version"]]


@pytest.mark.parametrize("failure", [FileNotFoundError("uv"), subprocess.TimeoutExpired(["uv", "--version"], 10)])
def test_uv_probe_failure_refuses_without_install(monkeypatch, failure):
    monkeypatch.setattr(upgrade_mod, "_fetch_latest_release", lambda: _release())
    monkeypatch.setattr(upgrade_mod, "_detect_origin", lambda: "uv")
    monkeypatch.setattr(upgrade_mod.shutil, "which", lambda _: "uv")
    calls = []

    def run(cmd, **kwargs):
        calls.append(cmd)
        raise failure

    monkeypatch.setattr(subprocess, "run", run)
    result = CliRunner().invoke(upgrade, [])
    assert result.exit_code == 1
    assert "uv 0.13.8 or newer" in result.output
    assert calls == [["uv", "--version"]]


@pytest.mark.parametrize("output", ["uv 0.13.8 (build)", "uv 0.14.0", "uv 1.0.0"])
def test_newer_stable_uv_is_eligible_without_changing_install_owner(monkeypatch, output):
    monkeypatch.setattr(upgrade_mod, "_fetch_latest_release", lambda: _release())
    monkeypatch.setattr(upgrade_mod, "_detect_origin", lambda: "uv")
    monkeypatch.setattr(upgrade_mod.shutil, "which", lambda _: "uv")
    calls = []

    def run(cmd, **kwargs):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, stdout=output)

    monkeypatch.setattr(subprocess, "run", run)
    result = CliRunner().invoke(upgrade, [])
    assert result.exit_code == 0
    assert calls[0] == ["uv", "--version"]
    assert calls[1][0:3] == ["uv", "tool", "install"]


class TestPublishedChecksum:
    WHEEL = "deepr_research-9.9.9-py3-none-any.whl"

    def test_payload_keeps_the_repository_checksum_asset(self):
        payload = {
            "tag_name": "v9.9.9",
            "assets": [
                {"name": self.WHEEL, "browser_download_url": WHEEL_URL},
                {"name": "SHA256SUMS", "browser_download_url": CHECKSUMS_URL},
            ],
        }

        release = upgrade_mod._release_from_payload(payload)

        assert release is not None
        assert release.wheel_url == WHEEL_URL
        assert release.checksums_url == CHECKSUMS_URL

    def test_payload_ignores_a_checksum_asset_hosted_elsewhere(self):
        payload = {
            "tag_name": "v9.9.9",
            "assets": [{"name": "SHA256SUMS", "browser_download_url": "https://example.com/SHA256SUMS"}],
        }

        release = upgrade_mod._release_from_payload(payload)

        assert release is not None
        assert release.checksums_url is None

    def test_reads_the_digest_for_the_named_file_only(self):
        text = f"{'cd' * 32}  deepr-agent-plugin-9.9.9.tar.gz\n{WHEEL_DIGEST}  {self.WHEEL}\n"

        assert upgrade_mod.digest_from_checksums(text, self.WHEEL) == WHEEL_DIGEST

    def test_accepts_the_binary_mode_marker(self):
        assert upgrade_mod.digest_from_checksums(f"{WHEEL_DIGEST} *{self.WHEEL}\n", self.WHEEL) == WHEEL_DIGEST

    def test_accepts_the_same_line_twice(self):
        line = f"{WHEEL_DIGEST}  {self.WHEEL}\n"

        assert upgrade_mod.digest_from_checksums(line + line, self.WHEEL) == WHEEL_DIGEST

    @pytest.mark.parametrize(
        "text",
        [
            "",
            f"{WHEEL_DIGEST}  some-other-file.whl\n",
            f"{WHEEL_DIGEST} deepr_research-9.9.9-py3-none-any.whl\n",
            f"{'AB' * 32}  deepr_research-9.9.9-py3-none-any.whl\n",
            f"{'ab' * 31}  deepr_research-9.9.9-py3-none-any.whl\n",
            f"{'ab' * 32}  deepr_research-9.9.9-py3-none-any.whl\n{'cd' * 32}  deepr_research-9.9.9-py3-none-any.whl\n",
            f"{'ab' * 32}&x=1  deepr_research-9.9.9-py3-none-any.whl\n",
            f"{'ab' * 32}  *deepr_research-9.9.9-py3-none-any.whl\n",
            f"{'ab' * 32}\tdeepr_research-9.9.9-py3-none-any.whl\n",
        ],
    )
    def test_refuses_missing_malformed_or_conflicting_entries(self, text):
        assert upgrade_mod.digest_from_checksums(text, self.WHEEL) is None


class TestPublishedWheelDigestFetch:
    @pytest.fixture(autouse=True)
    def _real_lookup(self, monkeypatch):
        monkeypatch.undo()

    def _checked(self) -> upgrade_mod.ReleaseInfo:
        return upgrade_mod.ReleaseInfo(version="9.9.9", tag="v9.9.9", wheel_url=WHEEL_URL, checksums_url=CHECKSUMS_URL)

    def test_reads_the_release_checksum_file(self, monkeypatch):
        seen: list[str] = []

        def _read(url, *, accept, limit):
            seen.append(url)
            return f"{WHEEL_DIGEST}  deepr_research-9.9.9-py3-none-any.whl\n".encode("ascii")

        monkeypatch.setattr(upgrade_mod, "_read_release_bytes", _read)

        assert upgrade_mod._published_wheel_digest(self._checked()) == WHEEL_DIGEST
        assert seen == [CHECKSUMS_URL]

    def test_release_without_a_checksum_asset_reads_nothing(self, monkeypatch):
        def _boom(*a, **k):  # pragma: no cover
            raise AssertionError("no checksum asset means no request")

        monkeypatch.setattr(upgrade_mod, "_read_release_bytes", _boom)

        assert upgrade_mod._published_wheel_digest(_release()) is None

    @pytest.mark.parametrize("failure", [OSError("offline"), TimeoutError(), ValueError("too large")])
    def test_a_failed_read_yields_no_digest(self, monkeypatch, failure):
        def _fail(url, *, accept, limit):
            raise failure

        monkeypatch.setattr(upgrade_mod, "_read_release_bytes", _fail)

        assert upgrade_mod._published_wheel_digest(self._checked()) is None

    def test_non_ascii_checksum_bytes_yield_no_digest(self, monkeypatch):
        monkeypatch.setattr(upgrade_mod, "_read_release_bytes", lambda url, *, accept, limit: b"\xff\xfe")

        assert upgrade_mod._published_wheel_digest(self._checked()) is None

    def test_an_oversized_response_is_refused(self, monkeypatch):
        class _Response:
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def geturl(self):
                return CHECKSUMS_URL

            def read(self, size):
                return b"x" * size

        monkeypatch.setattr(upgrade_mod.urllib.request, "urlopen", lambda request, timeout: _Response())

        with pytest.raises(ValueError, match="expected size"):
            upgrade_mod._read_release_bytes(CHECKSUMS_URL, accept="application/octet-stream", limit=16)

    def test_a_redirect_that_leaves_https_is_refused(self, monkeypatch):
        class _Response:
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def geturl(self):
                return "http://objects.example.test/SHA256SUMS"

            def read(self, size):  # pragma: no cover
                raise AssertionError("nothing is read after leaving https")

        monkeypatch.setattr(upgrade_mod.urllib.request, "urlopen", lambda request, timeout: _Response())

        with pytest.raises(ValueError, match="left https"):
            upgrade_mod._read_release_bytes(CHECKSUMS_URL, accept="application/octet-stream", limit=16)

    def test_a_plain_http_url_is_never_opened(self, monkeypatch):
        def _boom(*a, **k):  # pragma: no cover
            raise AssertionError("http must not be opened")

        monkeypatch.setattr(upgrade_mod.urllib.request, "urlopen", _boom)

        with pytest.raises(ValueError, match="https"):
            upgrade_mod._read_release_bytes("http://github.com/x", accept="*/*", limit=16)

    def test_a_truncated_response_yields_no_digest(self, monkeypatch):
        import http.client

        def _fail(url, *, accept, limit):
            raise http.client.IncompleteRead(b"partial")

        monkeypatch.setattr(upgrade_mod, "_read_release_bytes", _fail)

        assert upgrade_mod._published_wheel_digest(self._checked()) is None

    def test_wheel_bytes_matching_the_digest_are_written(self, monkeypatch, tmp_path):
        import hashlib

        body = b"wheel bytes"
        monkeypatch.setattr(upgrade_mod, "_read_release_bytes", lambda url, *, accept, limit: body)

        written = upgrade_mod._checked_wheel_file(self._checked(), hashlib.sha256(body).hexdigest(), tmp_path)

        assert written == tmp_path / "deepr_research-9.9.9-py3-none-any.whl"
        assert written.read_bytes() == body

    def test_wheel_bytes_that_differ_are_not_written(self, monkeypatch, tmp_path):
        monkeypatch.setattr(upgrade_mod, "_read_release_bytes", lambda url, *, accept, limit: b"substituted")

        assert upgrade_mod._checked_wheel_file(self._checked(), WHEEL_DIGEST, tmp_path) is None
        assert list(tmp_path.iterdir()) == []

    def test_a_failed_wheel_download_writes_nothing(self, monkeypatch, tmp_path):
        def _fail(url, *, accept, limit):
            raise OSError("offline")

        monkeypatch.setattr(upgrade_mod, "_read_release_bytes", _fail)

        assert upgrade_mod._checked_wheel_file(self._checked(), WHEEL_DIGEST, tmp_path) is None
        assert list(tmp_path.iterdir()) == []
