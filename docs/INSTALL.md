# Installation Guide

Complete installation guide for Deepr on Linux, macOS, and Windows.

## Installer trust repair (2026-10-22)

Use uv 0.14.0 or newer, pip 26.2.2 or newer, and certifi 2026.10.19 or newer.
These repair independent certificate bundles after the
[emSign incident](https://discuss.python.org/t/information-for-python-users-regarding-emudhra-emsign-ca-certificate-security-incident/109576).
Updating application certifi does not update pip, uv, existing environments,
base interpreters or previously built images. Managed installation now requests
CPython 3.15.3. The 2026-10-22 repair used 3.15.1 and uv 0.13.5; uv 0.13.5
cannot download CPython 3.15.2 or 3.15.3. Old or unparseable uv is
refused before managed installation; uninstall remains available.

Update uv using its official installation instructions and verify `uv --version`.
For an existing pip, follow the incident notice's hash-pinned pip wheel upgrade;
then verify `python -m pip --version`. Update pip inside each environment that
still performs installation, including pipx shared/owned environments. Do not
use an affected installer to fetch arbitrary unpinned replacements or disable
TLS verification. Upgrading uv does not switch a venv pinned to Python 3.15.0.
Recreate that venv with a repaired interpreter, then use the frozen project lock.

For source builds, use `docker build --pull --no-cache` with the updated
Dockerfile. Replace any deployed image deliberately. Repository changes cannot
update an existing deployment. The CI matrix builds all three images and checks
base pip, ensurepip and vendored certifi without network access. The application
venv remains unseeded and pip is not an application runtime dependency.

## Quick Install (5 minutes)

**Deepr works on Windows, macOS, and Linux** (Python 3.11+). The distribution
package is named `deepr-research`; the CLI command is `deepr`. Public packages
currently ship as GitHub release assets with a published `SHA256SUMS`. PyPI publication is not yet
enabled. Pushing a version tag builds the wheel, sdist, agent plugin archive,
and `SHA256SUMS`, then creates that GitHub Release in one step with those
assets attached. Notes come from that version's changelog section. A published
release cannot take new assets, so a missing wheel needs a new patch tag. The
installers refuse the release, without changing an existing install, when the
wheel asset is missing.

The installers read the wheel's SHA-256 from that release's `SHA256SUMS`,
download the wheel, and hash it before anything is installed or removed. A
wheel whose bytes differ, or a release with no readable digest for its
wheel, is refused with the existing installation untouched. uv then
installs the checked file, because `uv tool install` does not check a hash
in a URL. pipx and pip receive the release URL with the digest attached and
check it again themselves. `deepr upgrade` does the same. This catches a
damaged or substituted download.
It does not prove who published the release, because the wheel and the
checksum file come from the same release.

### Recommended release install

**Windows PowerShell:**

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://raw.githubusercontent.com/blisspixel/deepr/main/scripts/install.ps1 | iex"
```

**Linux / macOS:**

```bash
curl -fsSL https://raw.githubusercontent.com/blisspixel/deepr/main/scripts/install.sh | bash
```

The installers resolve the latest supported wheel from GitHub Releases and
preserve an existing uv or pipx owner. A fresh install prefers uv and explicitly
requires managed stable CPython 3.15.3. A Python version request alone does not
require a managed interpreter. If uv is unavailable, an existing pipx uses an
explicit stable CPython 3.11, 3.12, 3.13, 3.14 or 3.15 interpreter.
Install a manager first:
[uv installation](https://docs.astral.sh/uv/getting-started/installation/) or
[pipx installation](https://pipx.pypa.io/stable/installation/). The scripts never
bootstrap pipx with `pip --user` into a venv or externally managed interpreter.

Managed installation requests final CPython 3.15.3 exactly. CI uses uv 0.14.0;
if an older manager cannot find that release, update uv through its owning
installation method. A beta is not a supported substitute. The core runtime has
current native wheels apart from PyYAML; optional dependencies without a wheel
for your platform require a C toolchain. Installers and
`deepr upgrade` default source builds to `PYYAML_FORCE_LIBYAML=0`, disabling
its optional accelerator without changing canonical `safe_load`. An explicit
operator setting is preserved and the default is scoped to installation.
For a manual pip/pipx install on an interpreter without a PyYAML wheel, set
`PYYAML_FORCE_LIBYAML=0` in that command's environment (PowerShell:
`$env:PYYAML_FORCE_LIBYAML = "0"`). Frozen uv source installs carry the same
package-specific build setting.

Install, repair, `deepr upgrade`, and uninstall preserve the selected manager.
For an existing release installation, run `deepr upgrade --check` to see the
latest GitHub release, then `deepr upgrade` to install it. A wheel URL pinned
to a particular GitHub release is not a package index requirement: `pipx upgrade
deepr-research` can report that the recorded wheel is current even when a newer
GitHub release exists. Deepr's own upgrade command resolves the newer release,
checks its published checksum, and preserves the owning manager. Confirm with
`deepr --version` in a new shell after upgrading.
Conflicting uv/pipx installations or an unmanaged CLI require explicit cleanup
before retrying. The installers exit without changing an existing Deepr
installation when GitHub is unreachable or the latest release
does not contain a supported wheel. If the CLI still fails after the automatic
repair attempt, the installer exits with a failure status and recovery guidance.

On macOS and Linux, a working executable outside PATH counts as a successful
install. Use the printed export command to run Deepr by name. If the GitHub
release lookup hits its API rate limit, retry after the reported reset or
install the downloaded release wheel with your existing tool manager.

An existing pipx environment must itself run stable CPython 3.11, 3.12, 3.13, 3.14 or 3.15;
a supported Python elsewhere on PATH does not repair its interpreter. An
unsupported or unreadable environment stops before any package changes and
prints an explicit `pipx reinstall deepr-research --python <supported-python>`
command. Run that command, then rerun the installer for the latest release:
pipx reinstall restores the recorded package source, which may be older.
Supported environments retain their base interpreter through updates and repair.
They remain updatable even when PATH has no separate supported Python. A fresh
pipx installation still requires one. If neither the owned environment nor PATH
has a supported interpreter, the guidance explains how to supply one explicitly.
Uninstall remains available even when the environment's interpreter is unusable.

### Document output

The base installation can look up experts and load the report and learning
modules without document packages. DOCX export needs the optional
`deepr-research[docs]` dependencies. For a source checkout, run
`uv sync --frozen --extra docs` in the project environment. For a separate
Python environment, download the matching release wheel, check its digest
against the release assets, then run
`python -m pip install "./deepr_research-VERSION-py3-none-any.whl[docs]"`
with the downloaded filename. For a pipx installation, use
`pipx inject deepr-research python-docx docx2pdf`. PDF conversion also
requires a supported local Word installation.

### Optional External Local Runtimes ($0)

Deepr also integrates cleanly with external local binaries when installed on
your machine at `$0` marginal cost:

- **Native `llama.cpp` (`llama-server`):** set
  `DEEPR_LLAMA_CPP_LAUNCH_RECEIPT` to a pinned `deepr-llama-cpp-launch-v1`
  JSON receipt binding the binary SHA-256, GGUF shards, PID, and loopback
  endpoint (see [Capacity and Cost](CAPACITY.md#local-text-image-and-native-llamacpp-readiness-482-474)).
- **Nemalo local library (`nemalo`):** pass exported `nemalo content read
  --evidence --json` receipts via `deepr expert retain-nemalo`.

### Development or source install

**Linux / macOS:**
```bash
git clone https://github.com/blisspixel/deepr.git
cd deepr

python -m venv .venv
source .venv/bin/activate

pip install -e .          # core
# pip install -e ".[full]"  # web + everything

cp .env.example .env
deepr doctor --skip-connectivity
deepr budget set 5
deepr --version
```

**Windows (PowerShell):**
```powershell
git clone https://github.com/blisspixel/deepr.git
cd deepr

python -m venv .venv
.\.venv\Scripts\Activate.ps1

pip install -e .          # core
# pip install -e ".[full]"  # web + everything

cp .env.example .env
deepr doctor --skip-connectivity
deepr budget set 5
deepr --version
```

**Alternative with pipx** (simplest for CLI tools - handles isolation + PATH automatically):

```bash
pipx install --python python3.15 -e .
```

### Bare / fast path

```powershell
pip install -e .
```

**Windows note:** A bare install with a global Python often puts the CLI in
`%APPDATA%\Python\Python312\Scripts`, which may not be on `PATH`. The virtual
environment or pipx paths above are preferred.

On Windows, private storage for opt-in expert preparation requires native
token and ACL checks. From source, use `uv sync --frozen --extra preparation`
or `--extra full`. In a separate environment use the matching verified wheel
with `[preparation]` in place of `[docs]` above. This installs the Windows
bindings without requiring document conversion. Ordinary expert lookups
work with the base wheel. If identity or permissions cannot be verified,
private preparation stops.

**Note on optional recon-tool:** `deepr doctor` may suggest `pip install -U recon-tool` for enhanced native domain intelligence in experts. This is **optional** - not a hard dependency. It adds passive DNS recon when available.

### Step 2: Configure Capacity

```bash
# Copy example configuration
cp .env.example .env

# Edit configuration file
# Linux/macOS: nano .env
# Windows: notepad .env
# Or use any text editor
```

Deepr can start with local Ollama, explicit plan-quota CLIs, provider API
metadata, or any mix of those. Add API keys only for intentional readiness
checks and write-free previews. They do not enable production metered dispatch:

```bash
# Metered cloud capacity. Pick any one to start, or use none for local/plan
# workflows. Additional keys enable explicit bounded provider choices;
# automatic cross-provider metered fallback remains gated.

OPENAI_API_KEY=sk-...       # OpenAI contracts; inspect deepr help providers
GEMINI_API_KEY=...          # Gemini text/multimodal; managed Deep Research is gated
XAI_API_KEY=xai-...         # xAI contracts; registration does not authorize dispatch
ANTHROPIC_API_KEY=...       # Anthropic contracts; inspect lifecycle notes before selecting

# Enterprise options (optional):
# AZURE_OPENAI_KEY=...
# AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com
# AZURE_PROJECT_ENDPOINT=...  # Azure AI Foundry (deep research + Bing)

# Binding monthly ceiling. Keep active examples at $5 or less.
DEEPR_MAX_COST_PER_MONTH=5.0
```

**Optional enhancement:** `deepr doctor` may suggest `pip install -U recon-tool` for native passive DNS recon in experts. This is **not a hard dependency** - it only unlocks extra signals when present.

**Getting API Keys:**
- OpenAI: https://platform.openai.com/api-keys
- Google Gemini: https://aistudio.google.com/app/apikey
- xAI Grok: https://console.x.ai/
- Anthropic: https://console.anthropic.com/settings/keys
- Azure: https://portal.azure.com/

### Step 3: Set Your Budget

```bash
# Set monthly budget (one-time setup)
deepr budget set 5

# This blocks work whose estimate exceeds the ceiling
# A budget ceiling never authorizes spend; preview and confirmation still apply
```

### Step 4: Preview Research Readiness

```bash
# Free preflight
deepr research "What is 2+2?" --provider openai --model gpt-6.1-sol --preview

# A positive budget still produces no live request while metered dispatch is quarantined
deepr research "What are the latest developments in quantum computing?" --provider openai --model gpt-6.1-sol --budget 1 --preview

# Bounded xAI text without unpriced server-side tools
deepr research "Explain transformer architecture" --provider xai -m grok-4.3 --no-web --no-code --preview
```

That's it! You're ready to use Deepr.

## Advanced Installation

### Agent Plugins hosts

Deepr publishes an [Agent Plugins 1.1.0](https://agent-plugins.org/specification)
package with an Agent Skill and a local stdio MCP server declaration. Use a
client that supports both skills and stdio MCP. Installation and enablement
commands belong to the host; the standard does not define one universal
installer. See the [client directory](https://agent-plugins.org/compatible-clients)
for component support, then follow that host's instructions.

1. Install Deepr using the release installer above. Check `deepr --version`.
   The plugin declares the external `deepr-mcp` executable, so it must be
   visible on the host process's executable search path. Verify with
   `Get-Command deepr-mcp` in PowerShell or `command -v deepr-mcp` on macOS or
   Linux. A desktop host may need restarting after PATH changes.
2. Download `deepr-agent-plugin-2.50.38.tar.gz` from the
   [matching release](https://github.com/blisspixel/deepr/releases/tag/v2.50.38).
   Match the plugin version to the installed Deepr version and verify the
   asset checksum shown by GitHub. Extract it with
   `tar -xzf deepr-agent-plugin-2.50.38.tar.gz` or your archive utility.
3. In the host's local plugin flow, select the extracted `deepr-research`
   directory containing `plugin.json`, `mcp.json`, `LICENSE`, `SHA256SUMS`,
   and `skills/`. When using a source checkout, the plugin root is
   `packages/deepr-agent-plugin`. Enable both its skill and MCP server if the
   host requires separate enablement.
4. Ask the host to call `deepr_capabilities`, `deepr_status`, and
   `deepr_list_experts`. Host-visible names may have a server prefix. Status
   must report `read_only`; ordinary tool discovery exposes ten inspection,
   status, and existing-result tools. Generative consultation, research
   dispatch, and expert writes are outside this package's profile.

The host creates a persistent `PLUGIN_DATA` directory and supplies its absolute
path to the server. This package stores Deepr state under `PLUGIN_DATA/deepr`.
A fresh installation therefore has an empty expert inventory, even if the
ordinary CLI already has experts elsewhere. To populate a selected workspace,
run the [local expert workflow](../README.md#quick-start) in a separate CLI
process with the explicit storage variables from `mcp.json` pointed at that
host data directory. This is a deliberate CLI operation; the plugin itself
only inspects the resulting state. Keep the data directory when updating the
package. Runtime audit databases belong there, while package files remain
unchanged.

Blocking checks validate the current published schemas offline, reproducible
archives, clean-wheel command resolution, both supported MCP protocol eras,
paths with spaces, and data preservation across package replacement. They do
not certify every client listed upstream. The OpenClaw profile remains an
explicitly versioned reference; see [Supported Surface](SUPPORTED_SURFACE.md).

### From a GitHub release

```bash
# Download the wheel for the selected release, then install it locally.
python -m pip install ./deepr_research-2.50.38-py3-none-any.whl
deepr --version
```

Release assets are published at
<https://github.com/blisspixel/deepr/releases>. Verify the release tag and the
asset checksum shown by GitHub before installation. PyPI publication is a
separate future release channel and is not currently available.

### Development Installation (recommended)

```bash
git clone https://github.com/blisspixel/deepr.git
cd deepr

# Create + activate venv (strongly recommended)
python -m venv .venv
# Windows: .\.venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate

pip install -e ".[dev,full]"   # [full] is needed for the unit suite imports
python -m pytest tests/unit/ --ignore=tests/data -q --timeout=120
```

### Docker Installation (Optional)

Use the verified GitHub Release installer above for the CLI and plugin.
The root image runs an MCP **stdio** server as user `deepr` on Linux amd64.
It reads JSON-RPC from stdin. Have an MCP host launch it with `-i` and
without a TTY. It needs no API key for initialization or tool discovery.
It does not launch a web server or accept trailing CLI research commands.

Registry publishing in `.github/workflows/stdio-image.yml` is opt-in (gated
behind repository variable `DEEPR_STDIO_FIRST_TAG`) and currently disabled;
no public GHCR package is live yet. Build from a clean checkout of the release
tag without local secrets or data, using the inspected image ID to keep the
host pinned:

```bash
docker build --pull --no-cache --platform linux/amd64 -t deepr:local .
image=$(docker image inspect --format '{{.Id}}' deepr:local)
docker run --rm --network none -i "$image"
```

Keep the previous image locally and back up mounted `/app/data` before any
update. Build or pull the candidate image explicitly and verify the non-root
MCP stdio entry point offline with `python scripts/check_stdio_image.py`
(which exercises both volume marker retention and reopening a disposable
`ExpertStore` record). For rollback, stop the new process, restore a
compatible data backup if newer schema changes were written, then launch the
previous image ID with the same mount. Do not assume arbitrary data
downgrades are schema-compatible across versions without a backup. To persist
data, add `--mount type=volume,src=deepr-data,dst=/app/data` before the image
argument. No running host updates itself.

## Configuration Details

### Environment Variables

Edit `.env` file:

```bash
# Provider API Keys (optional individually; local and plan-quota workflows can
# run without them)
OPENAI_API_KEY=sk-...               # OpenAI GPT and deep research models
GEMINI_API_KEY=...                  # Google Gemini; managed Deep Research is gated
XAI_API_KEY=xai-...                 # xAI Grok text models and explicit image calls
ANTHROPIC_API_KEY=...               # Anthropic Claude models
# AZURE_OPENAI_KEY=...              # Azure OpenAI (enterprise)
# AZURE_OPENAI_ENDPOINT=...         # Azure endpoint
# AZURE_PROJECT_ENDPOINT=...        # Azure AI Foundry (enterprise deep research)

# Cost Controls
DEEPR_MAX_COST_PER_JOB=1.0          # Max cost per research job
DEEPR_MAX_COST_PER_DAY=2.0          # Daily spending limit
DEEPR_MAX_COST_PER_MONTH=5.0        # Binding monthly spending limit

# Features
DEEPR_AUTO_REFINE=false             # Auto-optimize prompts before submission
DEEPR_AUTO_EVAL=false               # Explicit opt-in to cost-capped model evals
SCRAPE_MAX_RESPONSE_BYTES=8388608   # Decompressed HTTP body ceiling per page

# Optional scheduled fleet liveness configuration. Delivery is blocked because
# Deepr cannot prove the external service's marginal cost before dispatch.
# DEEPR_HEARTBEAT_URL=https://hc-ping.com/CHECK_ID

# Storage
DEEPR_DATA_DIR=data                 # Runtime root, including data/queue/research_queue.db
DEEPR_REPORTS_PATH=data/reports     # Separate report root
# DEEPR_QUEUE_DB_PATH=queue/research_queue.db  # Optional explicit queue override
```

`DEEPR_HEARTBEAT_URL` is configuration-visible for compatibility. If retained,
put it in the scheduled account's private Deepr `.env`, not in a generated
command or recipe. Validate endpoint form without a request or expert-state
write:

```bash
deepr expert sync-all --scheduled --dry-run --json
```

`configuration_valid: true` means only that the secret URL has safe local form.
It does not prove DNS, TLS, reachability, remote acceptance, or zero marginal
cost. Real delivery is blocked as `unmetered_external_service`; no HTTP request
is attempted and Deepr cannot report `delivered`.

### Recommended Provider Setup

**Minimum:** run `deepr init`, `deepr doctor --skip-connectivity`, and
`deepr capacity`. Base capacity directs local sources to `capacity next` and
registered installed plan adapters to `capacity fleet`; unadapted CLIs remain
inventory-only. A local Ollama model or an
explicit admitted plan-quota CLI can support `$0` marginal-cost expert
maintenance without provider keys. Provider keys expose metered request
metadata and offline previews, but production paid dispatch remains blocked in
the current release until authenticated account controls and current credential identity can
be proven before each call.

Pick based on your priority:
- **OpenAI** - Deep research and GPT synthesis/planning
- **Gemini** - Large-context and multimodal workflows
- **Grok** - Freshness-oriented Grok text models and explicit premium images
- **Anthropic** - Claude Sonnet 5 balance, Opus/Fable premium reasoning

**Recommended:** start with no provider key for local and plan-quota expert
workflows. Add a provider key only when you need request previews or are
developing an authenticated account-control adapter. Deepr previews each
bounded choice, but v2.40 blocks production metered dispatch and never falls
through automatically from one metered provider to another.

**All keys:** model and provider metadata becomes visible for explicit selection.
This does not enable managed Deep Research agents, multi-agent research, hosted
file/vector context, or automatic metered fallback while their complete cost
transactions remain gated.

**For enterprise:**
- Use a fully priced bounded Azure OpenAI request where its deployment and tool
  envelope is supported. Azure AI Foundry Agent/Thread/Run execution is gated
  in v2.36; its metadata and deployment guidance do not imply dispatch.
- Set strict budget limits in .env

## Troubleshooting

### Command Not Found: deepr

If `deepr --version` doesn't work after installation:

```bash
# Make sure pip installed to the right place
pip show deepr-research

# If installed but command not found, try:
python -m deepr.cli.main --version

# Or reinstall with:
pip uninstall deepr-research
pip install -e .
```

### Import Errors

```bash
# Missing dependencies
pip install -r requirements.txt

# Or reinstall
pip install -e .
```

### API Key Not Found

```bash
# Verify .env file exists
ls -la .env  # Linux/macOS
dir .env     # Windows

# Check if .env is in the correct directory (deepr project root)
# Not in ~/.env or elsewhere

# Verify key format (no quotes needed)
# Correct:   OPENAI_API_KEY=sk-abc123
# Incorrect: OPENAI_API_KEY="sk-abc123"
```

### Permission Errors (Linux/macOS)

```bash
# If pip install fails with permissions
pip install --user -e .

# Or use virtual environment (recommended)
python -m venv venv
source venv/bin/activate
pip install -e .
```

## Verify Installation

```bash
# Check version
deepr --version

# Test help system
deepr -h
deepr --help
deepr research --help

# Test bounded planning without a provider call
deepr research "What is 2+2?" --provider openai --model gpt-6.1-sol --preview

# Check budget status
deepr budget status

# List jobs
deepr list
```

## Platform-Specific Notes

### Linux
- Works on all major distributions (Ubuntu, Debian, Fedora, Arch)
- Python 3.11+ required
- May need `python3-dev` for some dependencies

### macOS
- Works on Intel and Apple Silicon
- Python 3.11+ required
- Install via Homebrew: `brew install python3`

### Windows
- Works on Windows 10/11
- Python 3.11+ required from python.org
- PowerShell or Command Prompt both supported
- Git Bash works but use native Python (not MinGW)

## Next Steps

After installation:

1. Read [Quick Start](QUICK_START.md) for basic usage
2. Explore [Feature Reference](FEATURES.md) for all features
3. Review [Examples](EXAMPLES.md) for effective prompts
4. Check [ROADMAP.md](../ROADMAP.md) for upcoming features

## Uninstall

```bash
pip uninstall deepr-research
```

## Getting Help

- Documentation: All markdown files in `docs/`
- Issues: https://github.com/blisspixel/deepr/issues
- Questions: Create a GitHub discussion
