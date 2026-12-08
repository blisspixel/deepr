"""Regression tests for Wave 5 security hardening fixes."""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from aiohttp.test_utils import make_mocked_request

from deepr.config import upsert_configuration_env_file
from deepr.mcp.request_context import (
    MCPRequestIdentity,
    bind_mcp_request_identity,
    reset_mcp_request_identity,
)
from deepr.mcp.security.scoped_keys import (
    ScopedMCPKeyContext,
    authorize_scoped_mcp_tool_call,
    constrain_scoped_mcp_expert_arguments,
)
from deepr.mcp.security.tool_allowlist import ResearchMode
from deepr.mcp.server import DeeprMCPServer, _list_skills
from deepr.mcp.transport.http import StreamingHttpTransport
from deepr.security.http_auth import browser_request_csrf_error, dashboard_origin_allowed
from deepr.security.key_quarantine import METERED_KEY_NAMES, live_metered_names, quarantine_metered_keys
from deepr.utils.atomic_io import append_jsonl_durable


class TestScopedKeyDecoyParameterAndTenantIsolation:
    def test_route_explain_ignores_decoy_name_and_expert_name_parameters(self) -> None:
        context = ScopedMCPKeyContext(
            key_id="k1",
            mode=ResearchMode.STANDARD,
            expert_allowlist=("allowed_expert",),
        )
        # Attacker passes decoy "name" or "expert_name" omitting allowed_experts/experts.
        decoy_args = {"query": "sensitive", "name": "allowed_expert", "expert_name": "allowed_expert"}
        constrained = constrain_scoped_mcp_expert_arguments(context, "deepr_route_explain", decoy_args)
        assert constrained["allowed_experts"] == ["allowed_expert"]

        # Without constrain_scoped_mcp_expert_arguments, authorization rejects missing real key.
        decision = authorize_scoped_mcp_tool_call(context, "deepr_route_explain", decoy_args)
        assert decision.allowed is False
        assert decision.error_code == "EXPERT_SCOPE_REQUIRED"

    def test_list_skills_rejects_decoy_name_parameter(self) -> None:
        context = ScopedMCPKeyContext(
            key_id="k1",
            mode=ResearchMode.STANDARD,
            expert_allowlist=("allowed_expert",),
        )
        decision = authorize_scoped_mcp_tool_call(context, "deepr_list_skills", {"name": "allowed_expert"})
        assert decision.allowed is False
        assert decision.error_code == "EXPERT_SCOPE_REQUIRED"

    @pytest.mark.asyncio
    async def test_list_skills_enforces_identity_allowlist_defense_in_depth(self) -> None:
        identity = MCPRequestIdentity.http_scoped_key(
            key_id="k1",
            expert_allowlist=("allowed_expert",),
            peer_is_loopback=True,
        )
        tok = bind_mcp_request_identity(identity)
        try:
            res = await _list_skills("")
            assert res["error_code"] == "EXPERT_SCOPE_DENIED"
            res_other = await _list_skills("other_expert")
            assert res_other["error_code"] == "EXPERT_SCOPE_DENIED"
        finally:
            reset_mcp_request_identity(tok)

    @pytest.mark.asyncio
    async def test_durable_task_tools_enforce_scoped_key_owner_isolation(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path / "data"))
        server = DeeprMCPServer()
        owner_a = MCPRequestIdentity.http_scoped_key(key_id="ka", expert_allowlist=(), peer_is_loopback=True)
        owner_b = MCPRequestIdentity.http_scoped_key(key_id="kb", expert_allowlist=(), peer_is_loopback=True)

        await server.resource_handler.jobs.create_job(
            job_id="job-tenant-a",
            goal="tenant a job",
            model="local",
            owner_id=owner_a.owner_id,
        )
        task = await server.durability_manager.create_task(job_id="job-tenant-a", description="secret")

        # Tenant B cannot read, list, pause, or resume Tenant A's durable task.
        tok_b = bind_mcp_request_identity(owner_b)
        try:
            assert (await server.deepr_get_task_progress(task.id))["error_code"] == "TASK_NOT_FOUND"
            listed = await server.deepr_list_recoverable_tasks("job-tenant-a")
            assert listed["count"] == 0 and listed["recoverable_tasks"] == []
            assert (await server.deepr_pause_task(task.id))["error_code"] == "TASK_NOT_FOUND"
            assert (await server.deepr_resume_task(task.id))["error_code"] == "TASK_NOT_FOUND"
        finally:
            reset_mcp_request_identity(tok_b)

        # Tenant A can still inspect its own durable task.
        tok_a = bind_mcp_request_identity(owner_a)
        try:
            progress = await server.deepr_get_task_progress(task.id)
            assert progress["id"] == task.id
        finally:
            reset_mcp_request_identity(tok_a)


class TestMcpHttpAuthRateLimitAndBackpressure:
    @pytest.mark.asyncio
    async def test_health_endpoint_uses_async_auth_rate_limiter(self) -> None:
        transport = StreamingHttpTransport(host="127.0.0.1", auth_token="secret-token")
        spy = AsyncMock(return_value=(None, transport._unauthorized_response()))
        transport._authenticate_request_async = spy  # type: ignore[method-assign]
        req = make_mocked_request("GET", "/mcp/health", headers={"Authorization": "Bearer wrong"})
        resp = await transport._handle_health(req)
        assert resp.status == 401
        assert spy.await_count == 1

    @pytest.mark.asyncio
    async def test_stream_endpoint_uses_async_auth_once(self) -> None:
        transport = StreamingHttpTransport(host="127.0.0.1", auth_token="secret-token")
        spy = AsyncMock(return_value=(None, transport._unauthorized_response()))
        transport._authenticate_request_async = spy  # type: ignore[method-assign]
        req = make_mocked_request("GET", "/mcp/stream", headers={"Authorization": "Bearer wrong"})
        resp = await transport._handle_stream(req)
        assert resp.status == 401
        assert spy.await_count == 1

    @pytest.mark.asyncio
    async def test_stop_does_not_hang_on_full_stalled_listen_queue(self) -> None:
        transport = StreamingHttpTransport(host="127.0.0.1")
        stalled: asyncio.Queue[dict[str, object] | None] = asyncio.Queue(maxsize=1)
        stalled.put_nowait({"msg": "full"})
        transport._listen_queues.add(stalled)
        await asyncio.wait_for(transport.stop(), timeout=1.0)
        assert stalled.get_nowait() is None


class TestKeyQuarantineCoverage:
    @pytest.mark.parametrize(
        "var_name",
        [
            "AZURE_OPENAI_KEY",
            "OPENAI_ADMIN_KEY",
            "ANTHROPIC_AUTH_TOKEN",
            "ANTHROPIC_IDENTITY_TOKEN",
            "ANTHROPIC_IDENTITY_TOKEN_FILE",
            "ANTHROPIC_PROFILE",
        ],
    )
    def test_metered_key_quarantine_covers_sdk_fallback_credentials(self, var_name: str) -> None:
        assert var_name in METERED_KEY_NAMES
        env = {var_name: "secret-val"}
        assert live_metered_names(env) == [var_name]
        moved = quarantine_metered_keys(env)
        assert moved == [var_name]
        assert var_name not in env
        assert live_metered_names(env) == []


class TestDashboardOriginAndCsrfPolicy:
    def test_dns_rebinding_host_rejected_in_loopback_mode(self) -> None:
        err = browser_request_csrf_error(
            method="GET",
            host_header="evil.example:5000",
            origin="http://evil.example:5000",
            sec_fetch_site="same-origin",
            allowed_origins=["http://localhost:5000"],
            scheme="http",
            require_loopback_host=True,
        )
        assert err is not None

    def test_socketio_rejects_dns_rebound_non_loopback_host_origin(self) -> None:
        assert (
            dashboard_origin_allowed(
                "http://evil.example:5000",
                allowed_origins=["http://localhost:5000"],
                host_header="evil.example:5000",
                scheme="http",
            )
            is False
        )
        assert (
            dashboard_origin_allowed(
                "http://127.0.0.1:5000",
                allowed_origins=["http://localhost:5000"],
                host_header="127.0.0.1:5000",
                scheme="http",
            )
            is True
        )

    def test_cross_site_post_rejected_even_without_origin_header(self) -> None:
        err = browser_request_csrf_error(
            method="POST",
            host_header="127.0.0.1:5000",
            origin=None,
            sec_fetch_site="cross-site",
            allowed_origins=["http://localhost:5000"],
            scheme="http",
            require_loopback_host=True,
        )
        assert err is not None

    def test_portraits_fails_closed_for_remote_peers_when_auth_not_configured(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from deepr.web import app as web_app

        monkeypatch.setattr(web_app, "_API_KEY", "")
        monkeypatch.setattr(web_app, "_ALLOW_UNAUTHENTICATED_LOOPBACK", False)
        client = web_app.app.test_client()
        resp = client.get("/portraits/test.png", environ_base={"REMOTE_ADDR": "203.0.113.10"})
        assert resp.status_code == 503
        assert resp.get_json()["error_code"] == "AUTH_NOT_CONFIGURED"


class TestEnvAndAuditFileHardening:
    def test_upsert_configuration_env_file_rejects_newlines_and_nul(self, tmp_path: Path) -> None:
        env_path = tmp_path / ".env"
        with pytest.raises(ValueError, match="newlines or NUL"):
            upsert_configuration_env_file(env_path, {"OPENAI_API_KEY": "sk-1\nINJECTED=1"})
        with pytest.raises(ValueError, match="newlines or NUL"):
            upsert_configuration_env_file(env_path, {"OPENAI_API_KEY": "sk-1\x00bad"})

    def test_append_jsonl_durable_accepts_explicit_file_mode(self, tmp_path: Path) -> None:
        target = tmp_path / "audit.jsonl"
        append_jsonl_durable(target, {"event": "ok"}, lock_mode=0o600, file_mode=0o600)
        assert '"event": "ok"' in target.read_text(encoding="utf-8")
