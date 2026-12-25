#!/usr/bin/env bash
# Deepr installer / updater for macOS / Linux
#
# Install or update (recommended one-liner):
#   curl -fsSL https://raw.githubusercontent.com/blisspixel/deepr/main/scripts/install.sh | bash
#
# Re-running this script updates an existing install to the latest version.
# Uninstall:
#   curl -fsSL https://raw.githubusercontent.com/blisspixel/deepr/main/scripts/install.sh | bash -s -- --uninstall

set -euo pipefail

PACKAGE="deepr-research"
CLI="deepr"
RELEASE_API="https://api.github.com/repos/blisspixel/deepr/releases/latest"
RELEASE_ASSET_PREFIX="https://github.com/blisspixel/deepr/releases/download/"

step() { printf '==> %s\n' "$1"; }

# Resolve ownership before any install, repair or uninstall. Never bootstrap pip
# into a user site, venv or externally managed Python.
UV_AVAILABLE=false
PIPX_AVAILABLE=false
UV_OWNS=false
PIPX_OWNS=false
PIPX=(pipx)
UV_PYTHON_READY=false
if command -v uv >/dev/null 2>&1; then
    UV_AVAILABLE=true
    if ! UV_TOOLS=$(uv tool list 2>/dev/null); then
        echo "Error: uv ownership could not be read. No changes were made." >&2
        exit 1
    fi
    if printf '%s\n' "$UV_TOOLS" | grep -Eq '(^|[[:space:]])deepr-research([[:space:]]|$)'; then UV_OWNS=true; fi
fi
if command -v pipx >/dev/null 2>&1; then
    PIPX_AVAILABLE=true
elif command -v python3 >/dev/null 2>&1 && python3 -m pipx --version >/dev/null 2>&1; then
    PIPX_AVAILABLE=true
    PIPX=(python3 -m pipx)
fi
if [ "$PIPX_AVAILABLE" = true ]; then
    if ! PIPX_TOOLS=$("${PIPX[@]}" list 2>/dev/null); then
        echo "Error: pipx ownership could not be read. No changes were made." >&2
        exit 1
    fi
    if printf '%s\n' "$PIPX_TOOLS" | grep -Eq '(^|[[:space:]])deepr-research([[:space:]]|$)'; then PIPX_OWNS=true; fi
fi
if [ "$UV_OWNS" = true ] && [ "$PIPX_OWNS" = true ]; then
    echo "Error: both uv and pipx own Deepr. Remove the unwanted copy explicitly before retrying." >&2
    exit 1
fi
MANAGER=""
if [ "$UV_OWNS" = true ]; then MANAGER=uv
elif [ "$PIPX_OWNS" = true ]; then MANAGER=pipx
elif command -v "$CLI" >/dev/null 2>&1; then
    echo "Error: Deepr exists outside the detected tool managers. Update or remove that copy explicitly." >&2
    exit 1
fi
# A managed copy must also be the visible command; do not update a shadowed copy.
if [ -n "$MANAGER" ] && command -v "$CLI" >/dev/null 2>&1; then
    if [ "$MANAGER" = uv ]; then MANAGED_BIN=$(uv tool dir --bin)
    else MANAGED_BIN=$("${PIPX[@]}" environment --value PIPX_BIN_DIR); fi
    VISIBLE_CLI=$(command -v "$CLI")
    # Compare directories so an equivalent PATH spelling works, while a shadow
    # elsewhere (even a link to today's executable) stays outside manager ownership.
    if [[ -z "$MANAGED_BIN" || "$VISIBLE_CLI" != */"$CLI" ]] ||
       [[ "$VISIBLE_CLI" != "$MANAGED_BIN/$CLI" && ! "${VISIBLE_CLI%/*}" -ef "$MANAGED_BIN" ]]; then
        echo "Error: the visible Deepr command shadows the $MANAGER installation. Resolve PATH or remove that copy explicitly." >&2
        exit 1
    fi
fi
if [ "${1:-}" = "--uninstall" ]; then
    if [ "$MANAGER" = uv ]; then uv tool uninstall "$PACKAGE"
    elif [ "$MANAGER" = pipx ]; then "${PIPX[@]}" uninstall "$PACKAGE"
    else echo "No managed Deepr installation found."; exit 0; fi
    echo "Uninstalled. Your reports, experts and configuration are untouched."
    exit 0
fi
if [ -z "$MANAGER" ]; then
    if [ "$UV_AVAILABLE" = true ]; then MANAGER=uv
    elif [ "$PIPX_AVAILABLE" = true ]; then MANAGER=pipx
    else
        echo "Error: install uv (recommended) or pipx through its official instructions, then retry." >&2
        echo "https://docs.astral.sh/uv/getting-started/installation/" >&2
        echo "https://pipx.pypa.io/stable/installation/" >&2
        exit 1
    fi
fi

# Check the acquisition tool before any release or interpreter download.
if [ "$MANAGER" = uv ]; then
    UV_VERSION=$(uv --version 2>/dev/null) || UV_VERSION=""
    UV_PATTERN='^uv ([0-9]+)\.([0-9]+)\.([0-9]+)( .*)?$'
    if [[ ! "$UV_VERSION" =~ $UV_PATTERN ]] || ! ((
        10#${BASH_REMATCH[1]} > 0 ||
        (10#${BASH_REMATCH[1]} == 0 && 10#${BASH_REMATCH[2]} > 13) ||
        (10#${BASH_REMATCH[1]} == 0 && 10#${BASH_REMATCH[2]} == 13 && 10#${BASH_REMATCH[3]} >= 8)
    )); then
        echo "Error: uv 0.13.8 or newer is required. Update uv through its official instructions, then retry. No changes were made." >&2
        exit 1
    fi
fi

# Stable CI-supported CPython only; pipx must receive an explicit interpreter.
PYTHON_PROBE='
import sys
ok = sys.implementation.name == "cpython" and sys.version_info[:2] in {(3,11),(3,12),(3,13),(3,14),(3,15)} and sys.version_info.releaselevel == "final"
print(getattr(sys, "_base_executable", sys.executable)) if ok else None
raise SystemExit(not ok)
'
PYTHON=""
for candidate in python3.15 python3.14 python3.13 python3.12 python3.11 python3; do
    if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c "$PYTHON_PROBE" >/dev/null 2>&1; then
        PYTHON=$candidate
        break
    fi
done
# --force does not migrate an existing pipx environment to --python.
PIPX_PYTHON=""
if [ "$MANAGER" = pipx ]; then
    if [ -n "$PYTHON" ]; then
        PIPX_PYTHON=$("$PYTHON" -c "$PYTHON_PROBE" 2>/dev/null) || PIPX_PYTHON=""
    fi
    if [ "$PIPX_OWNS" = true ]; then
        OWNED_BASE=""
        if PIPX_VENVS=$("${PIPX[@]}" environment --value PIPX_LOCAL_VENVS 2>/dev/null) && [[ "$PIPX_VENVS" = /* ]]; then
            OWNED_PYTHON="$PIPX_VENVS/$PACKAGE/bin/python"
            OWNED_BASE=$("$OWNED_PYTHON" -c "$PYTHON_PROBE" 2>/dev/null) || OWNED_BASE=""
        fi
        if [ -z "$OWNED_BASE" ]; then
            echo "Error: the existing pipx environment does not have a verifiable stable CPython 3.11, 3.12, 3.13, 3.14 or 3.15. No changes were made." >&2
            if [ -z "$PIPX_PYTHON" ]; then
                PIPX_PYTHON=/path/to/supported/python3.15
                echo "Install a supported stable interpreter and replace /path/to/supported/python3.15 with its executable." >&2
            fi
            echo "Rebuild it explicitly with a supported interpreter:" >&2
            printf ' ' >&2
            printf ' %q' "${PIPX[@]}" reinstall "$PACKAGE" --python "$PIPX_PYTHON" >&2
            printf '\n' >&2
            echo "Then rerun this installer to update the recorded package source to the latest release." >&2
            exit 1
        fi
        PIPX_PYTHON=$OWNED_BASE
        PYTHON=$OWNED_PYTHON
    elif [ -z "$PIPX_PYTHON" ]; then
        echo "Error: pipx requires stable CPython 3.11, 3.12, 3.13, 3.14 or 3.15. Install a supported interpreter and retry." >&2
        exit 1
    fi
fi

# --- Resolve the latest versioned wheel from GitHub Releases ---------------
RELEASE_HEADERS=$(mktemp)
trap 'rm -f "$RELEASE_HEADERS"' EXIT
if RELEASE_JSON=$(curl -fsSL --dump-header "$RELEASE_HEADERS" --connect-timeout 10 --max-time 30 \
    -H "Accept: application/vnd.github+json" \
    -H "User-Agent: deepr-installer" \
    -H "X-GitHub-Api-Version: 2022-11-28" \
    "$RELEASE_API"); then
    rm -f "$RELEASE_HEADERS"
    trap - EXIT
else
    curl_status=$?
    if [ "$curl_status" -eq 22 ]; then
        # Keep only the last response after redirects or a proxy handshake.
        read -r status remaining reset < <(awk '
            { sub(/\r$/, "") }
            /^HTTP\// { code=$2; remaining="-"; reset="-" }
            tolower($1) == "x-ratelimit-remaining:" { remaining=$2 }
            tolower($1) == "x-ratelimit-reset:" { reset=$2 }
            END { print code, remaining, reset }
        ' "$RELEASE_HEADERS")
        if [ "$status" = 429 ] || { [ "$status" = 403 ] && [ "$remaining" = 0 ]; }; then
            echo "Error: GitHub API rate limit reached (HTTP $status)." >&2
            if [[ "$reset" =~ ^[0-9]+$ ]]; then echo "Rate limit reset (Unix time): $reset" >&2; fi
            echo "Retry after the limit resets, or install the downloaded release wheel with $MANAGER." >&2
        elif [ "$status" = 403 ]; then
            echo "Error: GitHub Releases denied access (HTTP 403). Check access or retry after any API rate limit resets." >&2
        else
            echo "Error: GitHub Releases returned HTTP $status. Check the release and retry." >&2
        fi
        exit 1
    fi
    echo "Error: could not reach GitHub Releases. No Deepr installation changes were made." >&2
    echo "Check your connection or try again after GitHub is reachable." >&2
    exit 1
fi

if [ -z "$PYTHON" ]; then
    uv python install 3.15.3
    UV_PYTHON_READY=true
    PYTHON=$(uv python find --managed-python 3.15.3)
fi

if ! RELEASE_INFO=$(printf '%s' "$RELEASE_JSON" | "$PYTHON" -c '
import json
import sys

payload = json.load(sys.stdin)
tag = payload.get("tag_name")
assets = payload.get("assets", [])
url_prefix = "https://github.com/blisspixel/deepr/releases/download/"
if not isinstance(tag, str) or not tag:
    raise SystemExit(1)
version = tag.removeprefix("v")
expected_name = f"deepr_research-{version}-py3-none-any.whl"
wheel = next(
    (
        asset
        for asset in assets
        if isinstance(asset, dict)
        and isinstance(asset.get("name"), str)
        and asset["name"] == expected_name
        and isinstance(asset.get("browser_download_url"), str)
        and asset["browser_download_url"].startswith(url_prefix)
    ),
    None,
)
if not version or wheel is None:
    raise SystemExit(1)
sums = next(
    (
        asset["browser_download_url"]
        for asset in assets
        if isinstance(asset, dict)
        and asset.get("name") == "SHA256SUMS"
        and isinstance(asset.get("browser_download_url"), str)
        and asset["browser_download_url"].startswith(url_prefix)
    ),
    "-",
)
print(tag, wheel.get("browser_download_url", ""), sums, sep="\t")
'); then
    echo "Error: the latest GitHub release has no supported Deepr wheel asset." >&2
    echo "No Deepr installation changes were made. Try a source install from the release tag." >&2
    exit 1
fi

IFS=$'\t' read -r RELEASE_TAG WHEEL_URL CHECKSUMS_URL <<< "$RELEASE_INFO"
if [ -z "$RELEASE_TAG" ] || [ -z "$WHEEL_URL" ] || [[ "$WHEEL_URL" != "$RELEASE_ASSET_PREFIX"* ]]; then
    echo "Error: GitHub returned invalid release metadata. No Deepr installation changes were made." >&2
    exit 1
fi
step "Resolved $RELEASE_TAG from GitHub Releases."

# --- Check the wheel against the digest the release publishes --------------
# The wheel is downloaded and hashed here, before anything is installed or
# removed. This catches a damaged or substituted download. It does not prove
# who published the release: both files come from the same release.
WHEEL_NAME=${WHEEL_URL##*/}
WHEEL_SHA256=""
if [[ "$CHECKSUMS_URL" == "$RELEASE_ASSET_PREFIX"* ]] &&
   CHECKSUMS=$(curl -fsSL --connect-timeout 10 --max-time 30 -H "User-Agent: deepr-installer" "$CHECKSUMS_URL"); then
    # One line form only: 64 hex characters, two spaces (or a space and "*"), the file name.
    WHEEL_SHA256=$(printf '%s\n' "$CHECKSUMS" | awk -v name="$WHEEL_NAME" '
        { sub(/\r$/, "") }
        $0 == (substr($0, 1, 64) "  " name) || $0 == (substr($0, 1, 64) " *" name) { print substr($0, 1, 64) }
    ' | sort -u)
fi
if [[ ! "$WHEEL_SHA256" =~ ^[0-9a-f]{64}$ ]]; then
    echo "Error: release $RELEASE_TAG publishes no readable SHA-256 checksum for its wheel." >&2
    echo "No Deepr installation changes were made. Retry later, or report the release." >&2
    exit 1
fi
WHEEL_DIR=$(mktemp -d)
trap 'rm -rf "$WHEEL_DIR"' EXIT
WHEEL_FILE="$WHEEL_DIR/$WHEEL_NAME"
if ! curl -fsSL --connect-timeout 10 --max-time 900 -H "User-Agent: deepr-installer" -o "$WHEEL_FILE" "$WHEEL_URL"; then
    echo "Error: could not download the $RELEASE_TAG wheel. No Deepr installation changes were made." >&2
    exit 1
fi
ACTUAL_SHA256=$("$PYTHON" -c '
import hashlib
import sys

digest = hashlib.sha256()
with open(sys.argv[1], "rb") as handle:
    for block in iter(lambda: handle.read(1 << 20), b""):
        digest.update(block)
print(digest.hexdigest())
' "$WHEEL_FILE" 2>/dev/null) || ACTUAL_SHA256=""
if [ "$ACTUAL_SHA256" != "$WHEEL_SHA256" ]; then
    echo "Error: the downloaded $RELEASE_TAG wheel does not match its published SHA-256." >&2
    echo "  published: $WHEEL_SHA256" >&2
    echo "  download:  ${ACTUAL_SHA256:-unreadable}" >&2
    echo "No Deepr installation changes were made. Retry later, or report the release." >&2
    exit 1
fi
step "Wheel matches its published SHA-256 ${WHEEL_SHA256:0:12}..."
# uv tool install does not check a hash in a URL, so uv installs the checked
# file. pipx checks the hash itself, and keeps a source it can reinstall from.
if [ "$MANAGER" = uv ]; then WHEEL_SOURCE=$WHEEL_FILE
else WHEEL_SOURCE="$WHEEL_URL#sha256=$WHEEL_SHA256"; fi

# Keep manager and interpreter choice identical through install and repair.
if [ "$MANAGER" = uv ]; then
    if [ "$UV_PYTHON_READY" = false ]; then uv python install 3.15.3; fi
    INSTALL=(uv tool install --python 3.15.3 --managed-python)
    REMOVE=(uv tool uninstall)
else
    INSTALL=("${PIPX[@]}" install --python "$PIPX_PYTHON")
    REMOVE=("${PIPX[@]}" uninstall)
fi
step "Installing or updating $PACKAGE via $MANAGER from $RELEASE_TAG ..."
if ! PYYAML_FORCE_LIBYAML="${PYYAML_FORCE_LIBYAML-0}" "${INSTALL[@]}" --force "$WHEEL_SOURCE"; then
    step "Install failed; repairing with the same manager and interpreter ..."
    "${REMOVE[@]}" "$PACKAGE" || true
    PYYAML_FORCE_LIBYAML="${PYYAML_FORCE_LIBYAML-0}" "${INSTALL[@]}" "$WHEEL_SOURCE"
fi

CLI_PATH="$CLI"
if ! command -v "$CLI" >/dev/null 2>&1; then
    if [ "$MANAGER" = uv ]; then MANAGED_BIN=$(uv tool dir --bin)
    else MANAGED_BIN=$("${PIPX[@]}" environment --value PIPX_BIN_DIR); fi
    if [ -z "$MANAGED_BIN" ]; then echo "Error: could not locate the $MANAGER executable directory." >&2; exit 1; fi
    CLI_PATH="$MANAGED_BIN/$CLI"
fi
deepr_works() { "$CLI_PATH" --version >/dev/null 2>&1; }
if ! deepr_works; then
    step "$CLI did not run cleanly; attempting one clean reinstall via $MANAGER ..."
    "${REMOVE[@]}" "$PACKAGE" || true
    PYYAML_FORCE_LIBYAML="${PYYAML_FORCE_LIBYAML-0}" "${INSTALL[@]}" "$WHEEL_SOURCE"
fi
if ! deepr_works; then
    echo "Install completed but '$CLI' still does not run. Check PATH or rerun this installer to repair via $MANAGER." >&2
    exit 1
fi
"$CLI_PATH" --version
if [ "$CLI_PATH" != "$CLI" ]; then
    printf 'Installed successfully. Add the executable directory to PATH:\n  export PATH=%q:"$PATH"\n' "$MANAGED_BIN"
fi

echo ""
echo "==> Done."
echo ""
echo "Next steps:"
echo "  1. $CLI init"
echo "  2. $CLI doctor --skip-connectivity"
echo "  3. Configure owned-local Ollama with cloud forwarding disabled. Plan quota is read-only."
echo "  4. Keep the repository-wide ceiling at or below: $CLI budget set 5"
echo ""
echo "Quick start:"
echo "  $CLI capacity"
echo ""
echo "Update later:  re-run this one-liner, or '$CLI upgrade'"
echo "Uninstall:     re-run this one-liner with -- --uninstall"
echo ""
echo "Dev / editable from source:"
echo "  git clone https://github.com/blisspixel/deepr.git && cd deepr && uv tool install --python 3.15.3 --managed-python -e ."
echo ""
