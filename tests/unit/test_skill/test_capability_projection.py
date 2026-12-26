"""Offline $0 capability-accuracy tests for manual and packaged research skills (#497)."""

from __future__ import annotations

import asyncio
import json
import shutil
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from click.testing import CliRunner

from deepr import __version__ as DEEPR_VERSION
from deepr.cli.main import cli
from deepr.experts.consult import ConsultBackendError, build_synthesis_backend
from deepr.mcp import protocol_modern as pm
from deepr.mcp.host_profile import V1_READ_ONLY_TOOLS
from deepr.mcp.protocol_dispatch import dispatch_protocol_method
from deepr.mcp.security.tool_allowlist import ResearchMode, ToolAllowlist
from deepr.skills.agent_plugin import build_agent_plugin, validate_agent_plugin
from deepr.skills.bundled_research import research_skill_bytes
from deepr.skills.capability_projection import (
    PROJECTION_SCHEMA_VERSION,
    build_capability_projection,
    validate_skill_capability_accuracy,
)

ROOT = Path(__file__).resolve().parents[3]
MANUAL_SKILL_DIR = ROOT / "skills" / "deepr-research"
PLUGIN_PACKAGE_DIR = ROOT / "packages" / "deepr-agent-plugin"
PLUGIN_SKILL_DIR = PLUGIN_PACKAGE_DIR / "skills" / "deepr-research"
BUNDLED_SKILL_DIR = ROOT / "src" / "deepr" / "skills" / "_bundled" / "deepr-research"


def test_live_capability_projection_matches_owning_registries() -> None:
    proj = build_capability_projection()
    assert proj.schema_version == PROJECTION_SCHEMA_VERSION
    assert proj.version == DEEPR_VERSION
    assert proj.read_only_tools == tuple(sorted(V1_READ_ONLY_TOOLS))
    assert proj.eligible_plan_adapters == ()
    assert proj.mcp_metered_research_blocked is True
    assert proj.metered_council_blocked is True
    assert proj.attended_openrouter_cli_only is True
    assert proj.authority_tiers == ("install_use", "workspace_reads", "local_mutation", "budget_authorization")


def test_manual_and_read_only_skills_pass_capability_audit_against_same_projection() -> None:
    proj = build_capability_projection()

    manual_audit = validate_skill_capability_accuracy(MANUAL_SKILL_DIR, profile="manual", projection=proj)
    assert manual_audit.valid, manual_audit.violations

    plugin_audit = validate_skill_capability_accuracy(PLUGIN_SKILL_DIR, profile="read_only", projection=proj)
    assert plugin_audit.valid, plugin_audit.violations

    bundled_audit = validate_skill_capability_accuracy(BUNDLED_SKILL_DIR, profile="read_only", projection=proj)
    assert bundled_audit.valid, bundled_audit.violations

    # Bundled wheel bytes and packaged Agent Plugin copy stay byte-identical
    bundled_map = research_skill_bytes()
    assert set(bundled_map.keys()) == {"SKILL.md", "references/capability_boundary.md"}
    for rel, raw in bundled_map.items():
        assert (PLUGIN_SKILL_DIR / rel).read_bytes() == raw


def test_drift_detection_catches_plan_mcp_council_stale_count_and_scope_drift(tmp_path: Path) -> None:
    proj = build_capability_projection()

    # Plan drift in manual skill copy
    manual_copy = tmp_path / "deepr-research"
    shutil.copytree(MANUAL_SKILL_DIR, manual_copy)
    (manual_copy / "commands" / "expert.md").write_text(
        '# /expert command\nUse `deepr_query_expert` with backend="plan".\n',
        encoding="utf-8",
    )
    res_plan = validate_skill_capability_accuracy(manual_copy, profile="manual", projection=proj)
    assert any(v.code == "plan_drift" for v in res_plan.violations)

    # Stale tool count + MCP research drift + council drift
    (manual_copy / "references" / "mcp_patterns.md").write_text(
        "# MCP patterns\nDeepr exposes 37 tools.\nCall deepr_research once.\nAPI council synthesis is a separate bounded surface.\n",
        encoding="utf-8",
    )
    res_multi = validate_skill_capability_accuracy(manual_copy, profile="manual", projection=proj)
    codes = {v.code for v in res_multi.violations}
    assert {"plan_drift", "mcp_research_drift", "council_drift", "stale_tool_count"}.issubset(codes)

    # Read-only copy recommending local mutation or budget authorization fails read_only scope check
    ro_copy = tmp_path / "ro-copy" / "deepr-research"
    shutil.copytree(PLUGIN_SKILL_DIR, ro_copy)
    (ro_copy / "references" / "capability_boundary.md").write_text(
        "Run deepr budget authorize openrouter or deepr expert sync --local.\n",
        encoding="utf-8",
    )
    res_ro = validate_skill_capability_accuracy(ro_copy, profile="read_only", projection=proj)
    assert any(v.code == "read_only_scope_drift" for v in res_ro.violations)

    with pytest.raises(ValueError, match="Unsupported skill profile"):
        validate_skill_capability_accuracy(MANUAL_SKILL_DIR, profile="unknown")


def test_discovery_parity_offline_json_help_doctor_and_safe_refusals(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 1. Agent plugin validation & archive build
    plugin_res = validate_agent_plugin(PLUGIN_PACKAGE_DIR)
    assert plugin_res.valid, plugin_res.violations
    out_tgz = tmp_path / "deepr-agent-plugin.tar.gz"
    digest = build_agent_plugin(PLUGIN_PACKAGE_DIR, out_tgz)
    assert digest and out_tgz.is_file()

    # 2. Skills-over-MCP discovery matches packaged skill
    meta = {"_meta": {pm.META_PROTOCOL_VERSION: pm.MODERN_PROTOCOL_VERSION, pm.META_CLIENT_CAPABILITIES: {}}}
    listed = asyncio.run(dispatch_protocol_method(MagicMock(), "skills/list", dict(meta)))
    assert len(listed["skills"]) == 1
    assert listed["skills"][0]["uri"] == "skill://deepr-research/SKILL.md"
    assert listed["skills"][0]["frontmatter"]["name"] == "deepr-research"
    assert listed["skills"][0]["frontmatter"]["metadata"]["deepr-version"] == DEEPR_VERSION

    # 3. JSON CLI doctor + conformance offline at $0
    runner = CliRunner()
    doctor_res = runner.invoke(cli, ["doctor", "--skip-connectivity", "--json"])
    assert doctor_res.exit_code in {0, 1}
    doctor_json = json.loads(doctor_res.output)
    assert doctor_json["schema_version"] == "deepr-doctor-v1"

    conf_res = runner.invoke(cli, ["mcp", "conformance", "--json"])
    assert conf_res.exit_code == 0, conf_res.output
    conf_json = json.loads(conf_res.output)
    assert "checks" in conf_json or "passed" in conf_json

    # 4. Missing local capacity and blocked plan/metered paths fail closed with zero fallback;
    # frontmatter/scope declarations aid review only and never widen runtime allowlists
    allowlist = ToolAllowlist(mode=ResearchMode.READ_ONLY)
    decision = allowlist.validate_tool_call("deepr_research")
    assert decision["allowed"] is False
    assert allowlist.is_allowed("deepr_research", ResearchMode.SEAT) is False

    monkeypatch.delenv("DEEPR_LLAMA_CPP_LAUNCH_RECEIPT", raising=False)
    monkeypatch.setattr("deepr.backends.local.default_local_model", lambda: None)
    with pytest.raises(ConsultBackendError, match="No local model available"):
        build_synthesis_backend(use_local=True)

    with pytest.raises(ConsultBackendError):
        build_synthesis_backend(use_local=False, plan_backend="claude")
