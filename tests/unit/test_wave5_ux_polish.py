"""Regression tests for Wave 5C CLI and dashboard UX polish."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from click.testing import CliRunner

from deepr.cli.commands.budget import budget
from deepr.cli.commands.doctor import doctor
from deepr.cli.commands.keys import _print_check_follow_up
from deepr.cli.commands.providers import providers
from deepr.cli.commands.semantic.research import research


def test_research_batch_allows_omitting_query(tmp_path: Path) -> None:
    batch_file = tmp_path / "queries.txt"
    batch_file.write_text("What is SQLite WAL?\n", encoding="utf-8")
    runner = CliRunner()
    # --batch without --auto reaches the --batch requires --auto check instead of failing missing query.
    result = runner.invoke(research, ["--batch", str(batch_file), "--preview"])
    assert result.exit_code != 0
    assert "--batch requires --auto" in result.output

    # Neither query nor --batch fails clearly.
    missing = runner.invoke(research, ["--preview"])
    assert missing.exit_code != 0
    assert "Provide a query or --batch" in missing.output


def test_providers_reset_validates_flags_before_confirming() -> None:
    runner = CliRunner()
    result = runner.invoke(providers, ["reset"])
    assert result.exit_code == 2
    assert "Specify --provider and --model, or use --all" in result.output
    assert "Are you sure" not in result.output


def test_providers_models_honors_json_on_error() -> None:
    runner = CliRunner()
    result = runner.invoke(providers, ["models", "--json"])
    assert result.exit_code == 1
    payload = json.loads(result.output)
    assert payload["ok"] is False
    assert payload["error_code"] == "LIVE_MODEL_DISCOVERY_BLOCKED"


def test_keys_check_follow_up_uses_actual_env_var(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    from deepr.cli.commands import keys as keys_cmd

    captured: list[str] = []
    monkeypatch.setattr(keys_cmd.console, "print", lambda *args, **_kw: captured.append(" ".join(str(a) for a in args)))
    monkeypatch.setattr(sys, "platform", "linux")
    _print_check_follow_up(
        {"provider": "gemini", "env_var": "GEMINI_API_KEY", "shadowed": True, "status": "blocked"}, ceiling=5.0
    )
    joined = "\n".join(captured)
    assert "GEMINI_API_KEY" in joined
    assert "OPENROUTER_API_KEY" not in joined
    assert "Windows User" not in joined


def test_doctor_json_mode_omits_progressbar_noise(monkeypatch: pytest.MonkeyPatch) -> None:
    runner = CliRunner()
    result = runner.invoke(doctor, ["--skip-connectivity", "--json"])
    # Output must parse cleanly as JSON with no progressbar contamination.
    payload = json.loads(result.output)
    assert "counts" in payload


def test_budget_set_help_stays_within_five_dollar_example() -> None:
    runner = CliRunner()
    result = runner.invoke(budget, ["set", "--help"])
    assert result.exit_code == 0
    assert "deepr budget set 20" not in result.output
    assert "deepr budget set 5" in result.output


def test_web_config_exposes_demo_mode_enabled_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    from deepr.web import app as web_app

    monkeypatch.delenv("DEEPR_DEMO", raising=False)
    monkeypatch.setattr(web_app, "_API_KEY", "test-secret-key-for-config")
    monkeypatch.setattr(web_app, "_ALLOW_UNAUTHENTICATED_LOOPBACK", False)
    client = web_app.app.test_client()
    resp = client.get("/api/config", headers={"Authorization": "Bearer test-secret-key-for-config"})
    assert resp.status_code == 200
    assert resp.get_json()["config"]["demo_mode_enabled"] is False
