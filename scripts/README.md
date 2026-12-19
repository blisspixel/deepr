# Deepr Scripts

Utility scripts for installation, environment management, and development workflows.

## Installation Scripts

### Linux/macOS Installation

```bash
chmod +x scripts/install.sh
./scripts/install.sh
```

Resolves the latest supported Deepr wheel from GitHub Releases and installs it
with the existing uv/pipx owner, or preferably uv for a fresh installation.
Fresh uv environments explicitly require managed CPython 3.15.2; pipx receives a
verified stable CPython 3.11, 3.12, 3.13, 3.14 or 3.15 interpreter. A manager must already be
installed; the scripts never bootstrap `pip --user`. Re-running updates or
repairs through the same owner. Ambiguous/unmanaged copies require explicit
cleanup. A network failure or release without a wheel stops before the existing
Deepr installation is changed. The wheel is downloaded and hashed against the
release's `SHA256SUMS` before any install or uninstall. Different bytes, or
a release with no readable digest for its wheel, stop the run. uv installs
the checked file; pipx receives the URL with the digest attached. Uninstall uses that same owner and preserves
reports, experts and configuration.

Installation and repair default `PYYAML_FORCE_LIBYAML=0` only for the manager
process. This builds canonical PyYAML without its optional C accelerator when
a new interpreter has no wheel, including Windows 3.15 without a compiler.
An explicit operator value is preserved; the default does not leak into runtime
checks or the calling shell. `deepr upgrade` uses the same scoped default.

### Windows Installation

```batch
scripts\install.bat
```

The batch wrapper delegates to `install.ps1`, which uses the same GitHub
Releases, ownership and supported-interpreter flow as the Linux/macOS installer.

### Build Script (Windows)
```batch
scripts\build.bat
```

Creates a Windows distribution build.

### Makefile (Development)

Run these commands from the repository root:

```bash
# Install in development mode
make -f scripts/Makefile install-dev

# Run the CI unit-test scope
make -f scripts/Makefile test

# Clean build artifacts
make -f scripts/Makefile clean

# Build and validate release packages
make -f scripts/Makefile build

# Future/manual PyPI publication only, after project registration
make -f scripts/Makefile publish-pypi-manual
```

The normal release channel is GitHub Releases. Pushing a version tag builds
the wheel, sdist, plugin archive, and SHA256SUMS, then creates the release in
one step with those assets attached. Notes come from that version's section in
`docs/CHANGELOG.md`. A published immutable release cannot take new assets; ship
them on a new patch tag. The PyPI target is retained only for a future,
explicitly authorized manual publication workflow.

## Local Environment

### Setup
```bash
python scripts/setup_local.py
```

Creates local directories, initializes SQLite database, and generates .env template.

### Cleanup
```bash
# Clean queue, results, and logs (with prompts)
python scripts/cleanup_local.py

# Clean specific items
python scripts/cleanup_local.py --queue
python scripts/cleanup_local.py --results
python scripts/cleanup_local.py --logs
python scripts/cleanup_local.py --uploads

# Clean everything without prompts
python scripts/cleanup_local.py --all -f

# Force cleanup without confirmation
python scripts/cleanup_local.py -f
```

## Azure Environment Reference Only

`scripts/setup_azure.py` is a fail-closed reference entry point. It exits before
authentication, file writes, Azure CLI calls, or resource creation because
Azure Storage and Service Bus costs cannot be capped or settled by Deepr's
application ledger. Review deployment templates and establish provider-side
billing controls before provisioning outside Deepr. Do not use this script as
an active setup command.

`scripts/destroy_azure.py` is also a fail-closed compatibility entry point.
Cloud teardown must be reviewed and performed through the provider console so
the exact subscription, resources, and billing state are visible to a human.

## Job Management

The old `Utility_Cancell_Active_Jobs.ps1` and `monitor_research_jobs.py`
entry points are fail-closed compatibility stubs. They targeted an obsolete
manager and an unbounded polling loop. Use `deepr status JOB_ID` for a bounded
read of one job. Cancel provider work through the provider console when manual
reconciliation is required.

### Submit Documentation Research
```bash
python scripts/submit_doc_research_jobs.py
```

Compatibility stub only. It exits before provider construction with
`research_parent_budget_unavailable`. Use `deepr research ... --dry-run` and
submit separately approved bounded jobs one at a time. Metered batch execution
remains gated until one durable parent reservation covers exact child
settlement.

### Analyze Documentation Gaps
```bash
python scripts/analyze_doc_gaps.py
```

The legacy metered analysis path is a fail-closed compatibility stub. It exits
before `.env` loading, document reads, or provider construction. Use a `$0`
local consult instead:

```bash
deepr expert consult "Which documentation gaps matter most?" --local
```

### Discover Provider Models

```bash
# Offline registry display
python scripts/discover_models.py --show-registry

# Read-only live provider model-list discovery
python scripts/discover_models.py
```

Provider model-list discovery remains available and does not generate model
output. `python scripts/discover_models.py --llm` is gated in v2.36 before any
model call until it uses the shared durable call transaction.

### Convert Legacy Reports
```bash
python scripts/convert_legacy_report.py input.txt output.md
```

Converts old report formats to current markdown format.

### Check Costs
```bash
python scripts/check_costs.py
```

Analyzes cost usage and spending patterns.

## Testing

### Run All Tests
```bash
# Linux/macOS
./scripts/test_all.sh

# Windows PowerShell
.\scripts\test_all.ps1

# Python
python scripts/test_all.py
```

Runs the complete test suite across all modules.

## Environment Setup

### Setup Environment Paths (Windows)
```powershell
.\scripts\setup_env.ps1
```

Configures environment variables for local development on Windows.

## Cross-platform installed-wheel check

After a frozen development install and `python -m build`, run:

```bash
python scripts/check_platform_install.py --dist-dir dist --runtime-root ".agent/platform install"
```

The runtime root must be new. This installs the core wheel in an isolated
environment, checks YAML/NumPy and no-follow export boundaries, exercises
no-spend CLI inspection and preview, and reuses the two-era stdio and host-profile
checks. Native entry points and paths with spaces are exercised on Windows and
macOS at the Python floor and default in CI. Logs and a version receipt stay in
the supplied root. No provider is dispatched.
