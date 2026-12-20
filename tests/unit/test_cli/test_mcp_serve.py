"""Tests for `deepr mcp serve` transport selection."""

from __future__ import annotations

import json
from unittest.mock import patch

from click.testing import CliRunner

from deepr.cli.commands.mcp import mcp
from deepr.mcp.smoke import MCPHttpSmokeReport, MCPHttpSmokeStep


def test_mcp_serve_help_is_local_first_without_provider_keys() -> None:
    result = CliRunner().invoke(mcp, ["serve", "--help"])
    help_text = " ".join(result.output.split())

    assert result.exit_code == 0, result.output
    assert "No provider API key is required" in help_text
    assert "Paid API capacity remains fail-closed" in help_text
    assert "OPENAI_API_KEY" not in help_text


def test_mcp_serve_help_keeps_stdio_stdout_for_json_rpc() -> None:
    result = CliRunner().invoke(mcp, ["serve", "--help"])
    help_text = " ".join(result.output.split())

    assert result.exit_code == 0, result.output
    assert "stdout carries only JSON-RPC messages" in help_text
    assert "startup banner is written to stderr" in help_text


def test_mcp_serve_defaults_to_stdio_server():
    with patch("deepr.mcp.server.main") as main:
        result = CliRunner().invoke(mcp, ["serve"])

    assert result.exit_code == 0, result.stdout + result.stderr
    main.assert_called_once_with()
    assert result.stdout == ""
    for line in (
        "Starting Deepr MCP Server...",
        "AI agents can now access your experts via MCP protocol",
        "Press Ctrl+C to stop",
    ):
        assert line in result.stderr
        assert line not in result.stdout


def test_mcp_serve_stdio_interrupt_stays_off_stdout():
    with patch("deepr.mcp.server.main", side_effect=KeyboardInterrupt):
        result = CliRunner().invoke(mcp, ["serve"])

    assert result.exit_code == 0, result.stdout + result.stderr
    assert result.stdout == ""
    assert "MCP server stopped" in result.stderr
    assert "Starting Deepr MCP Server..." in result.stderr


def test_mcp_serve_stdio_startup_error_stays_off_stdout():
    with patch("deepr.mcp.server.main", side_effect=RuntimeError("boom")):
        result = CliRunner().invoke(mcp, ["serve"])

    assert result.exit_code == 1
    assert result.stdout == ""
    assert "Error starting MCP server: boom" in result.stderr


def test_mcp_serve_http_uses_http_runner(tmp_path):
    keys_path = tmp_path / "keys.json"
    calls: list[dict] = []

    def fake_run_http_server(**kwargs):
        calls.append(kwargs)
        return "http-coro"

    with (
        patch("deepr.mcp.http_server.run_http_server", new=fake_run_http_server),
        patch("deepr.cli.commands.mcp.run_async_command") as run_async,
    ):
        result = CliRunner().invoke(
            mcp,
            [
                "serve",
                "--http",
                "--host",
                "127.0.0.1",
                "--port",
                "18888",
                "--path",
                "/x",
                "--auth-token",
                "token",
                "--keys-path",
                str(keys_path),
                "--max-concurrency",
                "9",
            ],
        )

    assert result.exit_code == 0, result.output
    assert calls == [
        {
            "host": "127.0.0.1",
            "port": 18888,
            "path": "/x",
            "auth_token": "token",
            "keys_path": str(keys_path),
            "max_concurrent_requests": 9,
            "allow_unauthenticated_public_bind": False,
        }
    ]
    run_async.assert_called_once_with("http-coro")
    assert "http://127.0.0.1:18888/x" in result.stdout
    assert "Starting Deepr MCP HTTP Server" in result.stdout
    assert "Press Ctrl+C to stop" in result.stdout
    assert "--auth-token is visible to other processes" in result.stderr
    assert "visible to other processes" not in result.stdout


def test_mcp_serve_http_without_a_command_line_token_does_not_warn():
    with (
        patch("deepr.mcp.http_server.run_http_server", new=lambda **kwargs: "http-coro"),
        patch("deepr.cli.commands.mcp.run_async_command"),
    ):
        result = CliRunner().invoke(mcp, ["serve", "--http"], env={"DEEPR_MCP_AUTH_TOKEN": "from-env"})

    assert result.exit_code == 0, result.output
    assert "visible to other processes" not in result.stderr


def test_mcp_smoke_http_outputs_json_success():
    calls: list[dict] = []
    report = MCPHttpSmokeReport(
        url="http://127.0.0.1:8765/mcp",
        steps=(MCPHttpSmokeStep("health", True, "healthy", status_code=200),),
    )

    def fake_run_http_smoke(url, **kwargs):
        calls.append({"url": url, **kwargs})
        return "smoke-coro"

    with (
        patch("deepr.mcp.smoke.run_http_smoke", new=fake_run_http_smoke),
        patch("deepr.cli.commands.mcp.run_async_command", return_value=report) as run_async,
    ):
        result = CliRunner().invoke(
            mcp,
            [
                "smoke-http",
                "http://127.0.0.1:8765/mcp",
                "--auth-token",
                "secret",
                "--timeout",
                "2",
                "--json",
            ],
        )

    assert result.exit_code == 0, result.output
    assert calls == [
        {
            "url": "http://127.0.0.1:8765/mcp",
            "auth_token": "secret",
            "timeout_seconds": 2.0,
        }
    ]
    run_async.assert_called_once_with("smoke-coro")
    assert '"ok": true' in result.output
    assert '"status_code": 200' in result.output


def test_mcp_smoke_http_exits_nonzero_on_failure():
    report = MCPHttpSmokeReport(
        url="http://127.0.0.1:8765/mcp",
        steps=(MCPHttpSmokeStep("tools/call", False, "Denied"),),
    )

    def fake_run_http_smoke(url, **kwargs):
        return "smoke-coro"

    with (
        patch("deepr.mcp.smoke.run_http_smoke", new=fake_run_http_smoke),
        patch("deepr.cli.commands.mcp.run_async_command", return_value=report),
    ):
        result = CliRunner().invoke(mcp, ["smoke-http", "http://127.0.0.1:8765/mcp"])

    assert result.exit_code == 1
    assert "[fail] tools/call: Denied" in result.output
    assert "Result: failed" in result.output


def test_mcp_smoke_http_is_blocked_before_network() -> None:
    with patch("aiohttp.ClientSession", side_effect=AssertionError("network must not open")):
        result = CliRunner().invoke(
            mcp,
            ["smoke-http", "https://mcp.example.com/mcp", "--json"],
        )

    assert result.exit_code == 1, result.output
    payload = json.loads(result.output)
    assert payload["contract"]["network_opened"] is False
    assert payload["contract"]["remote_tool_call_attempted"] is False


def test_mcp_validate_consult_offline_outputs_json():
    result = CliRunner().invoke(mcp, ["validate-consult", "--expert", "AI Agent Harnesses", "--json"])

    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["schema_version"] == "deepr-mcp-consult-validation-v1"
    assert payload["mode"] == "offline"
    assert payload["summary"]["ok"] is True
    assert payload["consult_summary"]["capacity"]["live_metered_fallback"] is False


def test_mcp_validate_consult_remote_uses_http_runner():
    from deepr.mcp.consult_validation import MCPConsultValidationCheck, MCPConsultValidationReport

    report = MCPConsultValidationReport(
        mode="http",
        backend="local",
        endpoint="http://127.0.0.1:8765/mcp",
        question="q",
        requested_experts=("A",),
        checks=(MCPConsultValidationCheck("x", "passed", "ok"),),
    )

    def fake_validate(url, **kwargs):
        assert url == "http://127.0.0.1:8765/mcp"
        assert kwargs["auth_token"] == "secret"
        assert kwargs["experts"] == ("A",)
        assert kwargs["backend"] == "local"
        return "validate-coro"

    with (
        patch("deepr.mcp.consult_validation.run_http_consult_validation", new=fake_validate),
        patch("deepr.cli.commands.mcp.run_async_command", return_value=report),
    ):
        result = CliRunner().invoke(
            mcp,
            [
                "validate-consult",
                "http://127.0.0.1:8765/mcp",
                "--auth-token",
                "secret",
                "--expert",
                "A",
            ],
        )

    assert result.exit_code == 0, result.output
    assert "MCP consult validation: http://127.0.0.1:8765/mcp" in result.output
    assert "[ok] x: ok" in result.output


def test_mcp_validate_consult_requires_explicit_plan():
    result = CliRunner().invoke(mcp, ["validate-consult", "--synthesis-backend", "plan"])

    assert result.exit_code != 0
    assert "--plan is required" in result.output


def test_mcp_validate_consult_remote_is_blocked_before_network() -> None:
    with patch("aiohttp.ClientSession", side_effect=AssertionError("network must not open")):
        result = CliRunner().invoke(
            mcp,
            ["validate-consult", "https://mcp.example.com/mcp", "--json"],
        )

    assert result.exit_code == 1, result.output
    payload = json.loads(result.output)
    assert payload["error"]["error_code"] == "MCP_HTTP_CONSULT_VALIDATION_BLOCKED"
    assert payload["contract"]["remote_tool_call_attempted"] is False


def test_mcp_validate_conversation_managed_outputs_json():
    from deepr.mcp.conversation_validation import (
        MCPConversationValidationCheck,
        MCPConversationValidationReport,
    )

    report = MCPConversationValidationReport(
        mode="managed_loopback",
        endpoint="http://127.0.0.1:18888/mcp",
        checks=(MCPConversationValidationCheck("restart_recovery", "passed", "recovered"),),
    )

    def fake_validate(**kwargs):
        assert kwargs["expert"] == "AI Agent Harnesses"
        assert kwargs["local_model"] == "qwen-test"
        return "conversation-coro"

    with (
        patch(
            "deepr.mcp.conversation_validation_managed.run_managed_loopback_conversation_validation",
            new=fake_validate,
        ),
        patch(
            "deepr.cli.commands.mcp_conversation_validation.run_async_command",
            return_value=report,
        ) as run_async,
    ):
        result = CliRunner().invoke(
            mcp,
            [
                "validate-conversation",
                "--expert",
                "AI Agent Harnesses",
                "--local-model",
                "qwen-test",
                "--json",
            ],
        )

    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["schema_version"] == "deepr-mcp-conversation-validation-v1"
    assert payload["mode"] == "managed_loopback"
    assert payload["ok"] is True
    run_async.assert_called_once_with("conversation-coro")


def test_mcp_validate_conversation_remote_is_blocked_before_network():
    with patch("aiohttp.ClientSession", side_effect=AssertionError("network must not open")):
        result = CliRunner().invoke(
            mcp,
            ["validate-conversation", "https://mcp.example.com/mcp", "--json"],
        )

    assert result.exit_code == 1, result.output
    payload = json.loads(result.output)
    assert payload["error"]["error_code"] == "MCP_HTTP_CONVERSATION_VALIDATION_BLOCKED"
    assert payload["remote_tool_call_attempted"] is False
    assert payload["capacity_source"] == "unverified"


def test_mcp_validate_conversation_remote_uses_http_runner():
    from deepr.mcp.conversation_validation import (
        MCPConversationValidationCheck,
        MCPConversationValidationReport,
    )

    report = MCPConversationValidationReport(
        mode="http",
        endpoint="http://192.0.2.10:8765/mcp",
        checks=(MCPConversationValidationCheck("x", "passed", "ok"),),
    )

    def fake_validate(url, **kwargs):
        assert url == "http://192.0.2.10:8765/mcp"
        assert kwargs["auth_token"] == "secret"
        assert kwargs["expert"] == "Model Context Protocol"
        return "conversation-coro"

    with (
        patch("deepr.mcp.conversation_validation.run_http_conversation_validation", new=fake_validate),
        patch(
            "deepr.cli.commands.mcp_conversation_validation.run_async_command",
            return_value=report,
        ),
    ):
        result = CliRunner().invoke(
            mcp,
            [
                "validate-conversation",
                "http://192.0.2.10:8765/mcp",
                "--auth-token",
                "secret",
                "--expert",
                "Model Context Protocol",
            ],
        )

    assert result.exit_code == 0, result.output
    assert "MCP conversation validation: http://192.0.2.10:8765/mcp" in result.output
    assert "Capacity: unverified; no tool call submitted" in result.output


def test_mcp_validate_consult_fleet_outputs_json(monkeypatch):
    from deepr.mcp.consult_validation import MCPConsultValidationCheck, MCPConsultValidationReport

    calls: list[str | None] = []

    async def fake_validation(**kwargs):
        calls.append(kwargs["plan"])
        return MCPConsultValidationReport(
            mode="in_process",
            backend="plan",
            plan=kwargs["plan"],
            question=kwargs["question"],
            requested_experts=kwargs["experts"],
            checks=(MCPConsultValidationCheck("x", "passed", "ok"),),
        )

    monkeypatch.setattr("shutil.which", lambda exe: f"C:/bin/{exe}.exe")
    monkeypatch.setattr("deepr.mcp.consult_validation.run_in_process_consult_validation", fake_validation)

    result = CliRunner().invoke(
        mcp,
        [
            "validate-consult-fleet",
            "--plan",
            "codex",
            "--plan",
            "claude",
            "--expert",
            "AI Agent Harnesses",
            "--json",
        ],
    )

    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["schema_version"] == "deepr-mcp-consult-fleet-validation-v1"
    assert payload["ok_count"] == 2
    assert payload["failed_count"] == 0
    assert [result["plan"] for result in payload["results"]] == ["codex", "claude"]
    assert calls == ["codex", "claude"]


def test_mcp_validate_consult_fleet_skips_metered_plan(monkeypatch):
    monkeypatch.setattr("shutil.which", lambda exe: f"C:/bin/{exe}.exe")

    result = CliRunner().invoke(mcp, ["validate-consult-fleet", "--plan", "copilot", "--json"])

    assert result.exit_code == 1
    payload = json.loads(result.output)
    assert payload["validated_count"] == 0
    assert payload["skipped_count"] == 1
    assert payload["results"][0]["status"] == "skipped"
    assert "metered" in payload["results"][0]["error"]["message"]


def test_mcp_test_uses_only_read_only_no_cost_calls():
    class FakeServer:
        async def list_experts(self):
            return [{"name": "Temporal Knowledge Graphs", "domain": "temporal memory"}]

        async def get_expert_info(self, expert_name):
            return {"stats": {"documents": 0, "conversations": 0}}

        async def deepr_capabilities(self):
            return {"schema_version": "deepr-capabilities-v1", "tools": [{}, {}]}

        async def query_expert(self, *args, **kwargs):
            raise AssertionError("mcp test must not call query_expert")

    with patch("deepr.mcp.server.DeeprMCPServer", new=FakeServer):
        result = CliRunner().invoke(mcp, ["test"])

    assert result.exit_code == 0, result.output
    assert "Testing deepr_capabilities" in result.output
    assert "No model calls were run." in result.output
    assert "Testing query_expert" not in result.output
    assert "Cost:" not in result.output


def test_mcp_registration_manifest_outputs_token_redacted_json():
    calls: list[dict] = []
    report = MCPHttpSmokeReport(
        url="https://mcp.example.com/mcp",
        steps=(MCPHttpSmokeStep("health", True, "healthy", status_code=200),),
    )

    def fake_run_http_smoke(url, **kwargs):
        calls.append({"url": url, **kwargs})
        return "registration-smoke-coro"

    with (
        patch("deepr.mcp.smoke.run_http_smoke", new=fake_run_http_smoke),
        patch("deepr.cli.commands.mcp.run_async_command", return_value=report),
    ):
        result = CliRunner().invoke(
            mcp,
            [
                "registration-manifest",
                "https://mcp.example.com/mcp",
                "--agent-name",
                "planner",
                "--auth-token",
                "test-token-value",
                "--smoke",
            ],
        )

    assert result.exit_code == 0, result.output
    assert calls == [
        {
            "url": "https://mcp.example.com/mcp",
            "auth_token": "test-token-value",
            "timeout_seconds": 10.0,
        }
    ]
    assert '"schema_version": "deepr-mcp-registration-manifest-v1"' in result.output
    assert '"agent_name": "planner"' in result.output
    assert '"secret_included": false' in result.output
    assert "test-token-value" not in result.output


def test_mcp_registration_manifest_writes_output_file(tmp_path):
    output_path = tmp_path / "manifest.json"

    with patch("deepr.cli.commands.mcp.run_async_command") as run_async:
        result = CliRunner().invoke(
            mcp,
            [
                "registration-manifest",
                "https://mcp.example.com/mcp",
                "--skip-smoke",
                "--output",
                str(output_path),
            ],
        )

    assert result.exit_code == 0, result.output
    run_async.assert_not_called()
    assert "Wrote MCP registration manifest" in result.output
    assert '"url": "https://mcp.example.com/mcp"' in output_path.read_text(encoding="utf-8")


def test_mcp_registration_manifest_skips_remote_smoke_by_default() -> None:
    with (
        patch("deepr.cli.commands.mcp.run_async_command") as run_async,
        patch("aiohttp.ClientSession", side_effect=AssertionError("network must not open")),
    ):
        result = CliRunner().invoke(
            mcp,
            ["registration-manifest", "https://mcp.example.com/mcp"],
        )

    assert result.exit_code == 0, result.output
    run_async.assert_not_called()
    payload = json.loads(result.output)
    assert payload["registration"]["remote_smoke_status"] == "blocked_pending_cost_authority"
    assert payload["registration"]["smoke_command"] is None
    assert payload["registration"]["free_smoke_tool"] is None


def test_mcp_registration_manifest_exits_nonzero_on_failed_smoke():
    report = MCPHttpSmokeReport(
        url="https://mcp.example.com/mcp",
        steps=(MCPHttpSmokeStep("tools/call", False, "Denied"),),
    )

    def fake_run_http_smoke(url, **kwargs):
        return "registration-smoke-coro"

    with (
        patch("deepr.mcp.smoke.run_http_smoke", new=fake_run_http_smoke),
        patch("deepr.cli.commands.mcp.run_async_command", return_value=report),
    ):
        result = CliRunner().invoke(mcp, ["registration-manifest", "https://mcp.example.com/mcp", "--smoke"])

    assert result.exit_code == 1
    assert '"ok": false' in result.output
