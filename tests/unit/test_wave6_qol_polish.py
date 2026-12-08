"""Wave 6B regression tests for CLI QoL fixes."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import click
import pytest
from click.testing import CliRunner

import deepr.cli.commands.costs as costs_module
import deepr.cli.commands.jobs as jobs_module
from deepr.cli.commands.mcp import mcp
from deepr.cli.commands.semantic.experts import expert
from deepr.cli.commands.web import web
from deepr.queue.base import JobStatus, ResearchJob


@pytest.mark.asyncio
async def test_jobs_list_filters_status_in_query_and_renders_cancelled(monkeypatch, capsys):
    now = datetime.now(UTC)
    cancelled_standalone = ResearchJob(
        id="solo-cancel-1",
        prompt="Cancelled standalone run",
        status=JobStatus.CANCELLED,
        submitted_at=now,
    )
    cancelled_c1 = ResearchJob(
        id="team-1",
        prompt="Cancelled campaign run 1",
        status=JobStatus.CANCELLED,
        submitted_at=now,
    )
    cancelled_c2 = ResearchJob(
        id="team-2",
        prompt="Cancelled campaign run 2",
        status=JobStatus.CANCELLED,
        submitted_at=now,
    )
    queue = MagicMock()
    queue.list_jobs = AsyncMock(return_value=[cancelled_standalone, cancelled_c1, cancelled_c2])
    monkeypatch.setattr(jobs_module, "SQLiteQueue", MagicMock(return_value=queue))

    await jobs_module._list_jobs("cancelled", limit=5)

    queue.list_jobs.assert_awaited_once_with(status=JobStatus.CANCELLED, limit=5)
    output = capsys.readouterr().out
    assert "CANCELLED" in output
    assert "cancelled" in output
    assert "QUEUED" not in output


@pytest.mark.asyncio
async def test_jobs_status_and_get_missing_job_raise_click_exception(monkeypatch):
    queue = MagicMock(get_job=AsyncMock(return_value=None))
    monkeypatch.setattr(jobs_module, "SQLiteQueue", MagicMock(return_value=queue))

    with pytest.raises(click.ClickException, match="Job not found: missing-id"):
        await jobs_module._show_status("missing-id")

    with pytest.raises(click.ClickException, match="Job not found: missing-id"):
        await jobs_module._get_results("missing-id")


def test_costs_timeline_prints_day_and_week_units_and_ascii_bars(monkeypatch):
    class _FakeDashboard:
        def __init__(self, ledger=None):
            self.ledger = ledger

        def get_daily_history(self, days: int):
            return [{"date": "2026-12-01", "total": 1.0}, {"date": "2026-12-02", "total": 2.0}]

    monkeypatch.setattr(costs_module, "CostLedger", MagicMock())
    monkeypatch.setattr(costs_module, "CostDashboard", _FakeDashboard)
    monkeypatch.setenv("DEEPR_FORCE_ASCII", "1")

    runner = CliRunner()
    daily = runner.invoke(costs_module.costs, ["timeline", "--days", "7"])
    assert daily.exit_code == 0, daily.output
    assert "/day" in daily.output
    assert "/daiy" not in daily.output
    assert "#" in daily.output
    assert "█" not in daily.output

    weekly = runner.invoke(costs_module.costs, ["timeline", "--days", "14", "--weekly"])
    assert weekly.exit_code == 0, weekly.output
    assert "/week" in weekly.output
    assert "/weeky" not in weekly.output


def test_expert_validate_from_file_option_allows_dash():
    validate_cmd = expert.commands["validate"]
    from_file_param = next(p for p in validate_cmd.params if p.name == "from_file")
    assert isinstance(from_file_param.type, click.Path)
    assert from_file_param.type.allow_dash is True


def test_web_help_and_mcp_agent_guide_are_honest_and_portable():
    runner = CliRunner()
    web_help = runner.invoke(web, ["--help"])
    assert web_help.exit_code == 0, web_help.output
    assert "Non-loopback binds are refused" in web_help.output
    assert "Use 0.0.0.0 to expose" not in web_help.output

    guide = runner.invoke(
        mcp,
        ["agent-guide", "--auth-token", "tok", "--no-create-key", "--json"],
    )
    assert guide.exit_code == 0, guide.output
    assert "C:\\\\GitHub\\\\deepr" not in guide.output
    assert "deepr.exe" not in guide.output
    assert "deepr mcp serve --http" in guide.output
