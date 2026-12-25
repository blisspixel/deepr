"""Real shell entrypoints with all manager/network mutations replaced by shims."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.unit.test_release_installers import _installer_shell

ROOT = Path(os.getenv("DEEPR_INSTALLER_TEST_SOURCE_ROOT", Path(__file__).parents[2]))
RELEASE = {
    "tag_name": "v9.9.9",
    "assets": [
        {
            "name": "deepr_research-9.9.9-py3-none-any.whl",
            "browser_download_url": "https://github.com/blisspixel/deepr/releases/download/v9.9.9/deepr_research-9.9.9-py3-none-any.whl",
        },
        {
            "name": "SHA256SUMS",
            "browser_download_url": "https://github.com/blisspixel/deepr/releases/download/v9.9.9/SHA256SUMS",
        },
    ],
}
WHEEL_BYTES = "synthetic wheel bytes for the ownership doubles"
WHEEL_DIGEST = hashlib.sha256(WHEEL_BYTES.encode("ascii")).hexdigest()
CHECKSUMS = f"{WHEEL_DIGEST}  deepr_research-9.9.9-py3-none-any.whl\n"

BASH = r"""
install_count=0
command() {
    if [ "$1" = -v ]; then
        case "$2" in
            uv|pipx) [ "$DEEPR_SHIM_OWNER" != missing ] || return 1; [ "$2:$DEEPR_SHIM_OWNER" != uv:fresh-pipx ] || return 1; [ "$2:$DEEPR_SHIM_OWNER" != pipx:pipx-module ] || return 1; printf '%s\n' "$2"; return ;;
            deepr) [ "${DEEPR_SHIM_HIDDEN:-0}" = 0 ] || return 1; case "$DEEPR_SHIM_OWNER" in fresh-uv|fresh-pipx|missing) [ "$install_count" -gt 0 ] || return 1 ;; esac; if [ "$DEEPR_SHIM_OWNER" = shadow ]; then printf '/other/deepr\n'; else printf '%s/deepr\n' "${DEEPR_SHIM_VISIBLE_BIN:-$DEEPR_SHIM_BIN}"; fi; return ;;
            python*) [ "$DEEPR_SHIM_OWNER" != uv-no-python ] || return 1; [ "$2" = python3 ] || return 1; printf 'python3\n'; return ;;
        esac
    fi
    builtin command "$@"
}
python3() {
    if [ "$1" = -m ]; then
        if [ "$2" = pipx ] && [ "$DEEPR_SHIM_OWNER" != missing ]; then shift 2; pipx "$@"; return; fi
        if [ "$2" = pip ]; then printf 'forbidden pip bootstrap\n' >> "$DEEPR_SHIM_LOG"; fi
        return 1
    fi
    case "$2" in
        *sys.version_info*) "$DEEPR_SHIM_PYTHON" -c '
import sys
from collections import namedtuple
from types import SimpleNamespace
version = namedtuple("Version", "major minor micro releaselevel serial")
host = sys.argv[2]
fake_sys = SimpleNamespace(executable="python", _base_executable="python", implementation=SimpleNamespace(name="cpython"), version_info=version(3, int(host) if host.isdigit() else 13, 0, "candidate" if host == "prerelease" else "final", 0))
exec(sys.argv[1].replace("import sys;", "", 1).replace("import sys", "", 1).strip(), {"sys": fake_sys})
' "$2" "$DEEPR_SHIM_HOST_PYTHON" ;;
        *_base_executable*) printf 'python3\n' ;;
        *) "$DEEPR_SHIM_PYTHON" "$@" ;;
    esac
}
uv() {
    if [ "$1" = --version ]; then printf 'uv %s\n' "$DEEPR_SHIM_UV_VERSION"; return; fi
    if [ "$1 $2" = 'tool list' ]; then
        case "$DEEPR_SHIM_OWNER" in uv|uv-no-python|both) printf 'deepr-research v9.9.8\n';; esac
        return 0
    fi
    if [ "$1 $2" = 'tool dir' ]; then printf '%s\n' "$DEEPR_SHIM_BIN"; return; fi
    printf 'uv %s\n' "$*" >> "$DEEPR_SHIM_LOG"
    if [ "$1 $2" = 'python find' ]; then printf 'python3\n'; fi
    if [ "$1 $2" = 'tool install' ]; then printf '%s\n' "${PYYAML_FORCE_LIBYAML-unset}" >> "$DEEPR_SHIM_BUILD_LOG"; install_count=$((install_count+1)); fi
}
pipx() {
    if [ "$1" = --version ]; then printf '1.17.2\n'; return 0; fi
    if [ "$1" = list ]; then
        case "$DEEPR_SHIM_OWNER" in pipx|pipx-module|py-only|shadow|both|unsupported|prerelease) printf 'package deepr-research 9.9.8\n';; esac
        return 0
    fi
    if [ "$1" = environment ]; then
        if [ "$3" = PIPX_LOCAL_VENVS ]; then
            [ "$DEEPR_SHIM_OWNED_PYTHON" != unreadable-root ] || return 2
            printf '/owned\n'
        else printf '%s\n' "$DEEPR_SHIM_BIN"; fi
        return
    fi
    printf 'pipx %s\n' "$*" >> "$DEEPR_SHIM_LOG"
    if [ "$1" = install ]; then printf '%s\n' "${PYYAML_FORCE_LIBYAML-unset}" >> "$DEEPR_SHIM_BUILD_LOG"; install_count=$((install_count+1)); fi
}
/owned/deepr-research/bin/python() {
    [ "$DEEPR_SHIM_OWNED_PYTHON" != missing ] || return 127
    case "$2" in *sys.version_info*) ;; *) "$DEEPR_SHIM_PYTHON" "$@"; return ;; esac
    "$DEEPR_SHIM_PYTHON" -c '
import sys
from collections import namedtuple
from types import SimpleNamespace
version = namedtuple("Version", "major minor micro releaselevel serial")
owned = sys.argv[2]
fake_sys = SimpleNamespace(executable="/owned/python", _base_executable="owned-base-python", implementation=SimpleNamespace(name="pypy" if owned == "pypy" else "cpython"), version_info=version(3, int(owned) if owned.isdigit() else 13, 0, "candidate" if owned == "prerelease" else "final", 0))
exec(sys.argv[1].replace("import sys;", "", 1).replace("import sys", "", 1).strip(), {"sys": fake_sys})
' "$2" "$DEEPR_SHIM_OWNED_PYTHON"
}
curl() {
    if [[ "${@: -1}" == *.whl ]]; then
        printf 'wheel\n' >> "$DEEPR_SHIM_REQUEST_LOG"
        while [ "$1" != -o ]; do shift || return 22; done
        printf '%s' "$DEEPR_SHIM_WHEEL" > "$2"
        return 0
    fi
    if [[ "${@: -1}" == */SHA256SUMS ]]; then
        printf 'checksums\n' >> "$DEEPR_SHIM_REQUEST_LOG"
        printf '%s' "$DEEPR_SHIM_CHECKSUMS"
        return 0
    fi
    printf 'release\n' >> "$DEEPR_SHIM_REQUEST_LOG"
    if [ -n "${DEEPR_SHIM_CURL_STATUS:-}" ]; then
        while [ "$1" != "--dump-header" ]; do shift || return 22; done
        printf '%s' "$DEEPR_SHIM_HEADERS" > "$2"
        return "$DEEPR_SHIM_CURL_STATUS"
    fi
    printf '%s' "$DEEPR_SHIM_RELEASE"
}
deepr() {
    printf '%s\n' "${PYYAML_FORCE_LIBYAML-unset}" >> "$DEEPR_SHIM_RUNTIME_LOG"
    if [ "$DEEPR_SHIM_REPAIR" = true ] && [ "$install_count" -lt 2 ]; then return 7; fi
    printf 'deepr, version 9.9.9\n'
}
if [ "$DEEPR_SHIM_UNINSTALL" = true ]; then set -- --uninstall; else set --; fi
source "$DEEPR_SHIM_SCRIPT"
"""

POWERSHELL = r"""
$global:installCount = 0
function Get-Command {
    param($Name, $ErrorAction)
    if ($Name -in @('uv', 'pipx') -and $env:DEEPR_SHIM_OWNER -eq 'missing') { return $null }
    if ($Name -eq 'pipx' -and $env:DEEPR_SHIM_OWNER -eq 'pipx-module') { return $null }
    if ($Name -eq 'uv' -and $env:DEEPR_SHIM_OWNER -eq 'fresh-pipx') { return $null }
    if ($Name -eq 'deepr' -and $env:DEEPR_SHIM_OWNER -in @('fresh-uv', 'fresh-pipx', 'missing') -and $global:installCount -eq 0) { return $null }
    if ($Name -like 'python*' -and ($Name -ne 'python' -or $env:DEEPR_SHIM_OWNER -in @('uv-no-python', 'py-only'))) { return $null }
    if ($Name -eq 'py' -and $env:DEEPR_SHIM_OWNER -ne 'py-only') { return $null }
    if ($Name -eq 'deepr') {
        $source = if ($env:DEEPR_SHIM_OWNER -eq 'shadow') { '/other/deepr.exe' } else { Join-Path $env:DEEPR_SHIM_BIN 'deepr.exe' }
        return [pscustomobject]@{ Source = $source }
    }
    Microsoft.PowerShell.Core\Get-Command -Name $Name -ErrorAction SilentlyContinue
}
function python {
    $global:LASTEXITCODE = 0
    if ($args[0] -eq '-m') {
        if ($args[1] -eq 'pipx' -and $env:DEEPR_SHIM_OWNER -ne 'missing') { $pipxArgs = @($args | Select-Object -Skip 2); pipx @pipxArgs; return }
        if ($args[1] -eq 'pip') { Add-Content -LiteralPath $env:DEEPR_SHIM_LOG -Value 'forbidden pip bootstrap' }
        $global:LASTEXITCODE = 1; return
    }
    if ($args[1] -like '*sys.version_info*') {
        $probe = @'
import sys
from collections import namedtuple
from types import SimpleNamespace
version = namedtuple('Version', 'major minor micro releaselevel serial')
host = sys.argv[2]
fake_sys = SimpleNamespace(executable='python', _base_executable='python', implementation=SimpleNamespace(name='cpython'), version_info=version(3, int(host) if host.isdigit() else 13, 0, 'candidate' if host == 'prerelease' else 'final', 0))
exec(sys.argv[1].replace('import sys;', '', 1).replace('import sys', '', 1).strip(), {'sys': fake_sys})
'@
        & $env:DEEPR_SHIM_PYTHON -c $probe $args[1] $env:DEEPR_SHIM_HOST_PYTHON
        return
    }
    if ($args[1] -like '*_base_executable*') { 'python'; return }
    & $env:DEEPR_SHIM_PYTHON @args
}
function py {
    if ($args[0] -ne '-3.15') { $global:LASTEXITCODE = 1; return }
    $probeArgs = @($args | Select-Object -Skip 1)
    python @probeArgs
}
function uv {
    $global:LASTEXITCODE = 0
    if ($args[0] -eq '--version') { "uv $env:DEEPR_SHIM_UV_VERSION"; return }
    if ($args[0] -eq 'tool' -and $args[1] -eq 'list') {
        if ($env:DEEPR_SHIM_OWNER -in @('uv', 'uv-no-python', 'both')) { 'deepr-research v9.9.8' }
        return
    }
    if ($args[0] -eq 'tool' -and $args[1] -eq 'dir') { $env:DEEPR_SHIM_BIN; return }
    Add-Content -LiteralPath $env:DEEPR_SHIM_LOG -Value ('uv ' + ($args -join ' '))
    if ($args[0] -eq 'tool' -and $args[1] -eq 'install') { Add-Content -LiteralPath $env:DEEPR_SHIM_BUILD_LOG -Value $(if (Test-Path Env:PYYAML_FORCE_LIBYAML) { $env:PYYAML_FORCE_LIBYAML } else { 'unset' }); $global:installCount += 1 }
}
function pipx {
    $global:LASTEXITCODE = 0
    if ($args[0] -eq '--version') { '1.17.2'; return }
    if ($args[0] -eq 'list') {
        if ($env:DEEPR_SHIM_OWNER -in @('pipx', 'pipx-module', 'py-only', 'shadow', 'both', 'unsupported', 'prerelease')) { 'package deepr-research 9.9.8' }
        return
    }
    if ($args[0] -eq 'environment') {
        if ($args[2] -eq 'PIPX_LOCAL_VENVS') {
            if ($env:DEEPR_SHIM_OWNED_PYTHON -eq 'unreadable-root') { $global:LASTEXITCODE = 2; return }
            '/owned'
        } else { $env:DEEPR_SHIM_BIN }
        return
    }
    Add-Content -LiteralPath $env:DEEPR_SHIM_LOG -Value ('pipx ' + ($args -join ' '))
    if ($args[0] -eq 'install') { Add-Content -LiteralPath $env:DEEPR_SHIM_BUILD_LOG -Value $(if (Test-Path Env:PYYAML_FORCE_LIBYAML) { $env:PYYAML_FORCE_LIBYAML } else { 'unset' }); $global:installCount += 1 }
}
function OwnedPython {
    if ($env:DEEPR_SHIM_OWNED_PYTHON -eq 'missing') { $global:LASTEXITCODE = 127; return }
    $probe = @'
import sys
from collections import namedtuple
from types import SimpleNamespace
version = namedtuple('Version', 'major minor micro releaselevel serial')
owned = sys.argv[2]
fake_sys = SimpleNamespace(executable='/owned/python', _base_executable='owned-base-python', implementation=SimpleNamespace(name='pypy' if owned == 'pypy' else 'cpython'), version_info=version(3, int(owned) if owned.isdigit() else 13, 0, 'candidate' if owned == 'prerelease' else 'final', 0))
exec(sys.argv[1].replace('import sys;', '', 1).replace('import sys', '', 1).strip(), {'sys': fake_sys})
'@
    & $env:DEEPR_SHIM_PYTHON -c $probe $args[1] $env:DEEPR_SHIM_OWNED_PYTHON
}
Set-Alias -Name (Join-Path '/owned' 'deepr-research/Scripts/python.exe') -Value OwnedPython
function deepr {
    Add-Content -LiteralPath $env:DEEPR_SHIM_RUNTIME_LOG -Value $(if (Test-Path Env:PYYAML_FORCE_LIBYAML) { $env:PYYAML_FORCE_LIBYAML } else { 'unset' })
    $global:LASTEXITCODE = 0
    if ($env:DEEPR_SHIM_REPAIR -eq 'true' -and $global:installCount -lt 2) { $global:LASTEXITCODE = 7; return }
    'deepr, version 9.9.9'
}
function Invoke-RestMethod { Add-Content -LiteralPath $env:DEEPR_SHIM_REQUEST_LOG -Value 'release'; $env:DEEPR_SHIM_RELEASE | ConvertFrom-Json }
function Invoke-WebRequest {
    param($Uri, $Headers, [switch]$UseBasicParsing, $TimeoutSec, $OutFile)
    if ($OutFile) {
        Add-Content -LiteralPath $env:DEEPR_SHIM_REQUEST_LOG -Value 'wheel'
        [System.IO.File]::WriteAllBytes($OutFile, [System.Text.Encoding]::ASCII.GetBytes($env:DEEPR_SHIM_WHEEL))
        return
    }
    if ($Uri -notlike '*/SHA256SUMS') { throw "unexpected download $Uri" }
    Add-Content -LiteralPath $env:DEEPR_SHIM_REQUEST_LOG -Value 'checksums'
    [pscustomobject]@{ Content = [System.Text.Encoding]::ASCII.GetBytes($env:DEEPR_SHIM_CHECKSUMS) }
}
$scriptText = Get-Content -LiteralPath $env:DEEPR_SHIM_SCRIPT -Raw
if ($env:DEEPR_SHIM_UNINSTALL -eq 'true') { & ([scriptblock]::Create($scriptText)) -Uninstall }
else { Invoke-Expression $scriptText }
"""


def run_installer(
    tmp_path,
    family,
    owner,
    *,
    repair=False,
    uninstall=False,
    release=RELEASE,
    script_root=ROOT,
    owned_python="13",
    host_python="13",
    libyaml=None,
    uv_version="0.13.8",
):
    suffix = "ps1" if family == "powershell" else "sh"
    wrapper = tmp_path / f"run.{suffix}"
    wrapper.write_text(POWERSHELL if family == "powershell" else BASH)
    log = tmp_path / "operations.txt"
    env = {
        **os.environ,
        "DEEPR_SHIM_OWNER": owner,
        "DEEPR_SHIM_UV_VERSION": uv_version,
        "DEEPR_SHIM_OWNED_PYTHON": owned_python,
        "DEEPR_SHIM_HOST_PYTHON": host_python,
        "DEEPR_SHIM_BIN": str(tmp_path / "bin"),
        "DEEPR_SHIM_REPAIR": str(repair).lower(),
        "DEEPR_SHIM_UNINSTALL": str(uninstall).lower(),
        "DEEPR_SHIM_RELEASE": json.dumps(release),
        "DEEPR_SHIM_CHECKSUMS": CHECKSUMS,
        "DEEPR_SHIM_WHEEL": WHEEL_BYTES,
        "DEEPR_SHIM_SCRIPT": str(script_root / "scripts" / f"install.{suffix}"),
        "DEEPR_SHIM_LOG": str(log),
        "DEEPR_SHIM_REQUEST_LOG": str(tmp_path / "release-requests.txt"),
        "DEEPR_SHIM_BUILD_LOG": str(tmp_path / "build-settings.txt"),
        "DEEPR_SHIM_RUNTIME_LOG": str(tmp_path / "runtime-settings.txt"),
        "DEEPR_SHIM_PYTHON": sys.executable,
    }
    if libyaml is None:
        env.pop("PYYAML_FORCE_LIBYAML", None)
    else:
        env["PYYAML_FORCE_LIBYAML"] = libyaml
    shell = _installer_shell(family)
    args = (
        [shell, "-NoProfile", "-NonInteractive", "-File", str(wrapper)]
        if family == "powershell"
        else [shell, str(wrapper)]
    )
    result = subprocess.run(args, cwd=tmp_path, env=env, capture_output=True, text=True, timeout=30, check=False)
    return result, log.read_text(encoding="utf-8-sig").splitlines() if log.exists() else []


@pytest.mark.parametrize("family", ["bash", "powershell"])
@pytest.mark.parametrize(
    "owner,expected",
    [
        ("uv", "uv"),
        ("uv-no-python", "uv"),
        ("pipx", "pipx"),
        ("pipx-module", "pipx"),
        ("py-only", "pipx"),
        ("fresh-uv", "uv"),
        ("fresh-pipx", "pipx"),
    ],
)
@pytest.mark.parametrize("repair", [False, True])
def test_installer_preserves_owner_and_pins_interpreter(tmp_path, family, owner, expected, repair):
    result, operations = run_installer(tmp_path, family, owner, repair=repair)
    assert result.returncode == 0, result.stdout + result.stderr
    installs = [
        op for op in operations if " install " in op and ("tool install" in op or op.startswith("pipx install"))
    ]
    assert len(installs) == (2 if repair else 1), operations
    assert "--force" in installs[0].split(), installs
    if repair:
        assert "--force" not in installs[1].split(), installs
    assert all(op.startswith(expected) and "--python " in op for op in installs)
    if expected == "uv":
        # uv tool install does not check a URL hash, so uv is handed the file the installer hashed.
        assert all(op.endswith("deepr_research-9.9.9-py3-none-any.whl") and "https://" not in op for op in installs)
    else:
        assert all(op.endswith(f"py3-none-any.whl#sha256={WHEEL_DIGEST}") for op in installs), installs
    if expected == "uv":
        assert all("--python 3.15.3 --managed-python" in op for op in installs)
    assert all(not op.startswith("pip ") for op in operations)
    assert all(op.startswith(expected) for op in operations)


@pytest.mark.parametrize("family", ["bash", "powershell"])
@pytest.mark.parametrize("owner", ["both", "unknown", "shadow", "missing"])
def test_ambiguous_unmanaged_missing_manager_or_unsupported_python_refuses_without_mutation(tmp_path, family, owner):
    result, operations = run_installer(tmp_path, family, owner)
    assert result.returncode != 0, result.stdout + result.stderr
    assert operations == []
    assert "Done." not in result.stdout


@pytest.mark.parametrize("family", ["bash", "powershell"])
@pytest.mark.parametrize("owner", ["uv", "pipx"])
def test_uninstall_uses_existing_owner_without_release_request_or_install(tmp_path, family, owner):
    result, operations = run_installer(tmp_path, family, owner, uninstall=True, release={})
    assert result.returncode == 0, result.stdout + result.stderr
    assert operations == [f"{owner} " + ("tool " if owner == "uv" else "") + "uninstall deepr-research"]


@pytest.mark.parametrize("family", ["bash", "powershell"])
def test_untrusted_wheel_refuses_before_tool_mutation(tmp_path, family):
    release = {
        "tag_name": "v9.9.9",
        "assets": [
            {
                "name": "deepr_research-9.9.9-py3-none-any.whl",
                "browser_download_url": "https://untrusted.example/wheel.whl",
            }
        ],
    }
    result, operations = run_installer(tmp_path, family, "uv", release=release)
    assert result.returncode != 0
    assert operations == []


@pytest.mark.parametrize("family", ["bash", "powershell"])
@pytest.mark.parametrize("owned_python", ["10", "16", "prerelease", "pypy", "missing", "unreadable-root"])
def test_owned_pipx_runtime_refuses_before_mutation_despite_supported_path_python(tmp_path, family, owned_python):
    result, operations = run_installer(tmp_path, family, "pipx", owned_python=owned_python)
    assert result.returncode != 0, result.stdout + result.stderr
    assert operations == []
    assert "reinstall deepr-research --python" in result.stdout + result.stderr
    assert "rerun" in (result.stdout + result.stderr).lower()
    assert "Done." not in result.stdout
    assert not (tmp_path / "release-requests.txt").exists()


@pytest.mark.parametrize("family", ["bash", "powershell"])
@pytest.mark.parametrize("owner", ["pipx", "pipx-module"])
def test_owned_pipx_refusal_guidance_uses_the_detected_manager_entrypoint(tmp_path, family, owner):
    result, operations = run_installer(tmp_path, family, owner, owned_python="16")
    assert result.returncode != 0
    assert operations == []
    output = result.stdout + result.stderr
    if family == "powershell":
        prefix = "& 'python' -m pipx" if owner == "pipx-module" else "pipx"
        expected = f"{prefix} reinstall deepr-research --python 'python'"
    else:
        prefix = "python3 -m pipx" if owner == "pipx-module" else "pipx"
        expected = f"{prefix} reinstall deepr-research --python python"
    assert expected in [line.strip() for line in output.splitlines()]


@pytest.mark.parametrize("family", ["bash", "powershell"])
@pytest.mark.parametrize("owned_python", ["11", "12", "13", "14", "15"])
@pytest.mark.parametrize("repair", [False, True])
def test_supported_owned_pipx_runtime_keeps_its_base_interpreter(tmp_path, family, owned_python, repair):
    result, operations = run_installer(tmp_path, family, "pipx", owned_python=owned_python, repair=repair)
    assert result.returncode == 0, result.stdout + result.stderr
    installs = [op for op in operations if op.startswith("pipx install ")]
    assert len(installs) == (2 if repair else 1)
    assert all("--python owned-base-python" in op for op in installs)


@pytest.mark.parametrize("family", ["bash", "powershell"])
def test_owned_pipx_uninstall_does_not_require_supported_runtime(tmp_path, family):
    result, operations = run_installer(tmp_path, family, "pipx", owned_python="missing", uninstall=True, release={})
    assert result.returncode == 0, result.stdout + result.stderr
    assert operations == ["pipx uninstall deepr-research"]


@pytest.mark.parametrize("family", ["bash", "powershell"])
@pytest.mark.parametrize("owner", ["pipx", "pipx-module"])
@pytest.mark.parametrize("owned_python", ["11", "12", "13", "14", "15"])
@pytest.mark.parametrize("host_python", ["10", "16", "prerelease"])
@pytest.mark.parametrize("repair", [False, True])
def test_supported_owned_pipx_runtime_works_without_a_supported_path_python(
    tmp_path, family, owner, owned_python, host_python, repair
):
    result, operations = run_installer(
        tmp_path, family, owner, owned_python=owned_python, host_python=host_python, repair=repair
    )
    assert result.returncode == 0, result.stdout + result.stderr
    installs = [op for op in operations if op.startswith("pipx install ")]
    assert len(installs) == (2 if repair else 1)
    assert all("--python owned-base-python" in op for op in installs)


@pytest.mark.parametrize("family", ["bash", "powershell"])
@pytest.mark.parametrize("owner", ["pipx", "pipx-module"])
@pytest.mark.parametrize("owned_python", ["10", "16", "missing", "unreadable-root"])
@pytest.mark.parametrize("host_python", ["10", "16", "prerelease"])
def test_unsupported_owned_and_path_python_refuses_with_explicit_repair_guidance(
    tmp_path, family, owner, owned_python, host_python
):
    result, operations = run_installer(tmp_path, family, owner, owned_python=owned_python, host_python=host_python)
    assert result.returncode != 0, result.stdout + result.stderr
    assert operations == []
    assert not (tmp_path / "release-requests.txt").exists()
    output = result.stdout + result.stderr
    assert "reinstall deepr-research --python" in output
    assert "3.11, 3.12, 3.13, 3.14 or 3.15" in output
    assert "rerun" in output.lower()
    assert "Done." not in output


@pytest.mark.parametrize("family", ["bash", "powershell"])
@pytest.mark.parametrize("host_python", ["10", "16", "prerelease"])
def test_fresh_pipx_requires_a_supported_path_python(tmp_path, family, host_python):
    result, operations = run_installer(tmp_path, family, "fresh-pipx", host_python=host_python)
    assert result.returncode != 0, result.stdout + result.stderr
    assert operations == []
    assert not (tmp_path / "release-requests.txt").exists()


@pytest.mark.parametrize("family", ["bash", "powershell"])
@pytest.mark.parametrize("owner", ["uv", "pipx", "pipx-module"])
@pytest.mark.parametrize("libyaml", [None, "0", "1"])
def test_optional_yaml_build_setting_is_scoped_and_preserves_operator_choice(tmp_path, family, owner, libyaml):
    result, operations = run_installer(tmp_path, family, owner, libyaml=libyaml, repair=True)
    assert result.returncode == 0, result.stdout + result.stderr
    builds = (tmp_path / "build-settings.txt").read_text(encoding="utf-8-sig").splitlines()
    runtime = (tmp_path / "runtime-settings.txt").read_text(encoding="utf-8-sig").splitlines()
    assert len(builds) == 2
    assert set(builds) == {"0" if libyaml is None else libyaml}
    assert runtime and set(runtime) == {"unset" if libyaml is None else libyaml}
    assert all(not operation.startswith("pip ") for operation in operations)


@pytest.mark.parametrize("family", ["bash", "powershell"])
@pytest.mark.parametrize("uv_version", ["0.13.0", "0.13.4", "0.13.5", "0.13.5rc1", "0.13.7", "unknown"])
def test_unsafe_or_unknown_uv_refuses_before_download_or_mutation(tmp_path, family, uv_version):
    result, operations = run_installer(tmp_path, family, "uv", uv_version=uv_version)
    assert result.returncode == 1
    assert "uv 0.13.8 or newer" in result.stdout + result.stderr
    assert operations == []
    assert not (tmp_path / "release-requests.txt").exists()


@pytest.mark.parametrize("family", ["bash", "powershell"])
def test_outdated_uv_can_still_uninstall_without_download(tmp_path, family):
    result, operations = run_installer(tmp_path, family, "uv", uv_version="0.13.0", uninstall=True)
    assert result.returncode == 0
    assert operations == ["uv tool uninstall deepr-research"]
    assert not (tmp_path / "release-requests.txt").exists()


@pytest.mark.parametrize("owner", ["fresh-uv", "fresh-pipx"])
def test_bash_installer_verifies_healthy_cli_outside_path(tmp_path, monkeypatch, owner):
    executable = tmp_path / "bin" / "deepr"
    executable.parent.mkdir()
    executable.write_text("#!/usr/bin/env bash\necho 'deepr, version 9.9.9'\n", newline="\n")
    executable.chmod(0o755)
    monkeypatch.setenv("DEEPR_SHIM_HIDDEN", "1")
    result, operations = run_installer(tmp_path, "bash", owner)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "export PATH=" in result.stdout
    assert "deepr, version 9.9.9" in result.stdout
    assert sum(" install " in op and not op.startswith("uv python") for op in operations) == 1
    assert not any("uninstall" in op for op in operations)


@pytest.mark.parametrize(
    ("status", "headers", "expected"),
    [
        (22, "HTTP/2 403\r\nX-RateLimit-Remaining: 0\r\nX-RateLimit-Reset: 1800000000\r\n", "1800000000"),
        (22, "HTTP/2 429\r\n", "API rate limit reached"),
        (22, "HTTP/2 403\r\n", "denied access (HTTP 403)"),
        (22, "HTTP/2 503\r\n", "HTTP 503"),
        (6, "", "could not reach GitHub Releases"),
    ],
)
def test_bash_release_lookup_diagnoses_failure_before_install(tmp_path, monkeypatch, status, headers, expected):
    monkeypatch.setenv("DEEPR_SHIM_CURL_STATUS", str(status))
    monkeypatch.setenv("DEEPR_SHIM_HEADERS", headers)
    result, operations = run_installer(tmp_path, "bash", "fresh-uv")
    assert result.returncode != 0
    assert expected in result.stderr
    assert not operations


@pytest.mark.parametrize("manager", ["uv", "pipx"])
def test_bash_installer_recognizes_another_spelling_of_managed_bin(tmp_path, monkeypatch, manager):
    bin_dir = tmp_path / "bin"
    (bin_dir / "nested").mkdir(parents=True)
    monkeypatch.setenv("DEEPR_SHIM_VISIBLE_BIN", f"{bin_dir}/nested/..")
    result, operations = run_installer(tmp_path, "bash", manager)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "shadows" not in result.stderr
    assert sum(" install " in op and not op.startswith("uv python") for op in operations) == 1
