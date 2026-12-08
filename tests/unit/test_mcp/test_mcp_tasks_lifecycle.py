"""End-to-end and two-process durability tests for MCP Tasks (2026-07-28, #367)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from deepr.mcp import protocol_modern as pm
from deepr.mcp.protocol_compat import HttpMessage
from deepr.mcp.protocol_dispatch import dispatch_protocol_method
from deepr.mcp.request_context import (
    MCPRequestIdentity,
    bind_mcp_request_identity,
    reset_mcp_request_identity,
    trusted_stdio_request,
)
from deepr.mcp.research_result_view import build_research_result_view
from deepr.mcp.server import DeeprMCPServer
from deepr.mcp.subscriptions_listen import open_listen_session
from deepr.mcp.tasks_protocol import AdmittedTaskSubmission, build_call_tool_result
from deepr.mcp.tasks_store import (
    MCPTaskRecord,
    MCPTaskStore,
    TaskConflictError,
    TaskExpiredError,
)
from deepr.mcp.transport.http_validation import validate_streamable_http_request


def _modern_meta(*, with_tasks: bool = True, request_key: str | None = None) -> dict[str, Any]:
    extensions: dict[str, Any] = {pm.TASKS_EXTENSION: {}} if with_tasks else {}
    meta: dict[str, Any] = {
        pm.META_PROTOCOL_VERSION: pm.MODERN_PROTOCOL_VERSION,
        pm.META_CLIENT_CAPABILITIES: {"extensions": extensions},
    }
    if request_key is not None:
        meta["io.modelcontextprotocol/requestKey"] = request_key
    return meta


def _make_server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> DeeprMCPServer:
    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path / "data"))
    server = DeeprMCPServer()
    server.task_store = MCPTaskStore(tmp_path / "mcp_tasks.db")
    return server


class TestCapabilityNegotiationAndIsolation:
    @pytest.mark.asyncio
    async def test_discover_advertises_tasks_extension_only_on_modern(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        server = _make_server(tmp_path, monkeypatch)
        try:
            modern = await dispatch_protocol_method(server, "server/discover", {"_meta": _modern_meta(with_tasks=True)})
            assert pm.TASKS_EXTENSION in modern["capabilities"]["extensions"]
            assert pm.SKILLS_EXTENSION in modern["capabilities"]["extensions"]

            legacy = await dispatch_protocol_method(server, "server/discover", {})
            assert "extensions" not in legacy["capabilities"]
        finally:
            server.task_store.close()

    @pytest.mark.asyncio
    @pytest.mark.parametrize("method", ["tasks/get", "tasks/update", "tasks/cancel"])
    async def test_non_declaring_modern_client_gets_missing_capability_error(
        self, method: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        server = _make_server(tmp_path, monkeypatch)
        try:
            params: dict[str, Any] = {"taskId": "task_any", "_meta": _modern_meta(with_tasks=False)}
            if method == "tasks/update":
                params["inputResponses"] = {}
            with pytest.raises(pm.JsonRpcProtocolError) as exc_info:
                await dispatch_protocol_method(server, method, params)
            assert exc_info.value.code == pm.MISSING_CLIENT_CAPABILITY_CODE
            assert exc_info.value.data == {"requiredCapabilities": {"extensions": {pm.TASKS_EXTENSION: {}}}}
        finally:
            server.task_store.close()

    @pytest.mark.asyncio
    async def test_legacy_client_gets_method_not_found_on_tasks_methods(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        server = _make_server(tmp_path, monkeypatch)
        try:
            with pytest.raises(pm.JsonRpcProtocolError) as exc_info:
                await dispatch_protocol_method(server, "tasks/get", {"taskId": "task_any"})
            assert exc_info.value.code == pm.METHOD_NOT_FOUND_CODE
        finally:
            server.task_store.close()

    @pytest.mark.asyncio
    async def test_production_metered_research_stays_blocked_even_with_tasks_capability(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        server = _make_server(tmp_path, monkeypatch)
        try:
            with trusted_stdio_request():
                res = await dispatch_protocol_method(
                    server,
                    "tools/call",
                    {
                        "name": "deepr_research",
                        "arguments": {
                            "prompt": "test blocked metered research",
                            "budget": 1.0,
                            "allow_metered_api": True,
                            "confirm_metered_cost": True,
                        },
                        "_meta": _modern_meta(with_tasks=True),
                    },
                )
            assert res["resultType"] == "complete"
            assert res["isError"] is True
        finally:
            server.task_store.close()

    @pytest.mark.asyncio
    async def test_non_declaring_client_never_receives_create_task_result(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        server = _make_server(tmp_path, monkeypatch)
        called = False

        async def _runner(srv: Any, tool: str, args: dict[str, Any], identity: Any) -> AdmittedTaskSubmission:
            nonlocal called
            called = True
            return AdmittedTaskSubmission(job_id="job-never", bounds={"budget": 0.0})

        server._task_runners["deepr_research"] = _runner
        try:
            with trusted_stdio_request():
                res = await dispatch_protocol_method(
                    server,
                    "tools/call",
                    {
                        "name": "deepr_research",
                        "arguments": {"prompt": "legacy shape"},
                        "_meta": _modern_meta(with_tasks=False),
                    },
                )
            assert called is False
            assert res["resultType"] == "complete"
        finally:
            server.task_store.close()


class TestSyntheticWorkerLifecycleAndAuth:
    @pytest.mark.asyncio
    async def test_submit_reconcile_input_resume_complete_and_result_parity(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        server = _make_server(tmp_path, monkeypatch)
        started: list[str] = []
        resumed: list[str] = []

        async def _on_start(record: MCPTaskRecord, store: MCPTaskStore) -> None:
            started.append(record.task_id)
            store.request_input(
                record.task_id,
                input_key="budget_confirm_1",
                request_payload={
                    "method": "elicitation/create",
                    "params": {
                        "mode": "form",
                        "message": "Proceed with bounded $0 local synthesis?",
                        "requestedSchema": {
                            "type": "object",
                            "properties": {"decision": {"type": "string", "enum": ["approve", "abort"]}},
                            "required": ["decision"],
                        },
                    },
                },
                status_message="Awaiting caller confirmation.",
                consumed={"cost_usd": 0.0, "steps": 1},
            )

        async def _on_resume(record: MCPTaskRecord, outcome: Any, store: MCPTaskStore) -> None:
            resumed.append(record.task_id)
            view = build_research_result_view(
                job_id=record.job_id,
                report="# Synthetic Report\n\nVerified offline result.",
                cost_final=0.0,
                metadata={"sources": ["https://example.invalid/doc"], "trace_id": record.trace_id},
            )
            store.complete_task(
                record.task_id,
                result=build_call_tool_result(view, is_error=False),
                status_message="Synthetic research completed.",
                consumed={"cost_usd": 0.0, "steps": 2},
                artifact_refs={"report_uri": view["resource_uri"]},
            )

        async def _runner(srv: Any, tool: str, args: dict[str, Any], identity: Any) -> AdmittedTaskSubmission:
            return AdmittedTaskSubmission(
                job_id="job-synth-001",
                bounds={"budget": 0.0, "backend": "synthetic"},
                expert_scope=("expert-alpha",),
                goal=str(args.get("prompt", "")),
                model="synthetic-local",
                estimated_cost=0.0,
                on_start=_on_start,
                on_resume=_on_resume,
            )

        server._task_runners["deepr_research"] = _runner
        principal_a = MCPRequestIdentity.http_scoped_key(
            key_id="key-alpha",
            expert_allowlist=("expert-alpha",),
            peer_is_loopback=True,
        )
        principal_b = MCPRequestIdentity.http_scoped_key(
            key_id="key-beta",
            expert_allowlist=("expert-alpha",),
            peer_is_loopback=True,
        )
        narrowed_a = MCPRequestIdentity.http_scoped_key(
            key_id="key-alpha",
            expert_allowlist=("expert-other",),
            peer_is_loopback=True,
        )

        from deepr.mcp.security.tool_allowlist import ResearchMode, ToolAllowlist

        token_a = bind_mcp_request_identity(principal_a)
        try:
            # In default STANDARD mode, unconfirmed HTTP task dispatch must fail closed.
            with pytest.raises(pm.JsonRpcProtocolError, match="confirmation"):
                await dispatch_protocol_method(
                    server,
                    "tools/call",
                    {
                        "name": "deepr_research",
                        "arguments": {
                            "prompt": "compare local synthesis",
                            "budget": 1.0,
                            "allow_metered_api": True,
                            "confirm_metered_cost": True,
                        },
                        "_meta": _modern_meta(with_tasks=True, request_key="idem-blocked"),
                    },
                )

            # Switch to UNRESTRICTED mode to verify the synthetic scoped-key lifecycle.
            server.tool_allowlist = ToolAllowlist(ResearchMode.UNRESTRICTED)
            create_res = await dispatch_protocol_method(
                server,
                "tools/call",
                {
                    "name": "deepr_research",
                    "arguments": {
                        "prompt": "compare local synthesis",
                        "budget": 1.0,
                        "allow_metered_api": True,
                        "confirm_metered_cost": True,
                    },
                    "_meta": _modern_meta(with_tasks=True, request_key="idem-001"),
                },
            )
            assert create_res["resultType"] == "task"
            task_id = create_res["taskId"]
            assert task_id.startswith("task_") and len(task_id) >= 32
            assert len(started) == 1

            # Idempotent replay returns the exact same task without double-dispatch.
            replay_res = await dispatch_protocol_method(
                server,
                "tools/call",
                {
                    "name": "deepr_research",
                    "arguments": {
                        "prompt": "compare local synthesis",
                        "budget": 1.0,
                        "allow_metered_api": True,
                        "confirm_metered_cost": True,
                    },
                    "_meta": _modern_meta(with_tasks=True, request_key="idem-001"),
                },
            )
            assert replay_res["taskId"] == task_id
            assert len(started) == 1

            # Conflicting replay with same request_key fails closed.
            with pytest.raises(pm.JsonRpcProtocolError) as conflict_err:
                await dispatch_protocol_method(
                    server,
                    "tools/call",
                    {
                        "name": "deepr_research",
                        "arguments": {
                            "prompt": "different prompt",
                            "budget": 1.0,
                            "allow_metered_api": True,
                            "confirm_metered_cost": True,
                        },
                        "_meta": _modern_meta(with_tasks=True, request_key="idem-001"),
                    },
                )
            assert conflict_err.value.code == pm.INVALID_PARAMS_CODE

            # Repeated polls return the exact same input_required snapshot.
            poll1 = await dispatch_protocol_method(
                server, "tasks/get", {"taskId": task_id, "_meta": _modern_meta(with_tasks=True)}
            )
            poll2 = await dispatch_protocol_method(
                server, "tasks/get", {"taskId": task_id, "_meta": _modern_meta(with_tasks=True)}
            )
            assert poll1["resultType"] == "complete"
            assert poll1["status"] == "input_required"
            assert poll1["inputRequests"] == poll2["inputRequests"]
            assert "budget_confirm_1" in poll1["inputRequests"]

            # Cross-principal and narrowed-scope access fail closed with -32602.
            for denied_identity in (principal_b, narrowed_a):
                tok = bind_mcp_request_identity(denied_identity)
                try:
                    with pytest.raises(pm.JsonRpcProtocolError) as denied:
                        await dispatch_protocol_method(
                            server, "tasks/get", {"taskId": task_id, "_meta": _modern_meta(with_tasks=True)}
                        )
                    assert denied.value.code == pm.INVALID_PARAMS_CODE
                finally:
                    reset_mcp_request_identity(tok)

            # Fulfill input via tasks/update -> resumes and completes.
            upd = await dispatch_protocol_method(
                server,
                "tasks/update",
                {
                    "taskId": task_id,
                    "inputResponses": {
                        "budget_confirm_1": {"action": "accept", "content": {"decision": "approve"}},
                        "unknown_key": {"action": "accept"},
                    },
                    "_meta": _modern_meta(with_tasks=True),
                },
            )
            assert upd["resultType"] == "complete"
            assert resumed == [task_id]

            # Terminal completed result matches deepr_get_result CallToolResult shape.
            done = await dispatch_protocol_method(
                server, "tasks/get", {"taskId": task_id, "_meta": _modern_meta(with_tasks=True)}
            )
            assert done["status"] == "completed"
            assert done["result"]["isError"] is False
            structured = done["result"]["structuredContent"]
            assert structured["job_id"] == "job-synth-001"
            assert structured["cost_final"] == 0.0
            assert structured["resource_uri"] == "deepr://reports/job-synth-001/final.md"
            assert "Synthetic Report" in structured["markdown_report"]

            # Late cancel does not overwrite winning terminal completion.
            cancel_ack = await dispatch_protocol_method(
                server, "tasks/cancel", {"taskId": task_id, "_meta": _modern_meta(with_tasks=True)}
            )
            assert cancel_ack["resultType"] == "complete"
            after_cancel = await dispatch_protocol_method(
                server, "tasks/get", {"taskId": task_id, "_meta": _modern_meta(with_tasks=True)}
            )
            assert after_cancel["status"] == "completed"
        finally:
            reset_mcp_request_identity(token_a)
            server.task_store.close()

    @pytest.mark.asyncio
    async def test_cancel_wins_race_over_late_completion_and_tool_error_vs_protocol_failure(
        self, tmp_path: Path
    ) -> None:
        store = MCPTaskStore(tmp_path / "race.db")
        try:
            identity = MCPRequestIdentity.local_stdio()
            rec, _ = store.create_or_reconcile_task(
                job_id="job-race-1",
                tool_name="deepr_research",
                arguments={"prompt": "race"},
                identity=identity,
                bounds={"budget": 0.0},
            )
            with_intent, should_stop = store.request_cancel(rec.task_id, identity)
            assert should_stop is True
            assert with_intent.cancel_requested_at is not None
            assert with_intent.status == "working"  # intent distinct from worker stop

            cancelled = store.finalize_cancelled(rec.task_id, status_message="Worker stopped.")
            assert cancelled.status == "cancelled"
            late_done = store.complete_task(
                rec.task_id,
                result=build_call_tool_result({"status": "completed"}, is_error=False),
            )
            assert late_done.status == "cancelled"

            # Tool error (isError: true) -> completed (NOT failed).
            tool_err_rec, _ = store.create_or_reconcile_task(
                job_id="job-tool-err",
                tool_name="deepr_research",
                arguments={"prompt": "tool error"},
                identity=identity,
                bounds={"budget": 0.0},
            )
            done_err = store.complete_task(
                tool_err_rec.task_id,
                result=build_call_tool_result({"error": "invalid input", "error_code": "BAD_INPUT"}, is_error=True),
            )
            assert done_err.status == "completed"
            assert done_err.to_detailed_task()["result"]["isError"] is True

            # JSON-RPC protocol error -> failed with error object.
            fail_rec, _ = store.create_or_reconcile_task(
                job_id="job-proto-err",
                tool_name="deepr_research",
                arguments={"prompt": "proto error"},
                identity=identity,
                bounds={"budget": 0.0},
            )
            failed = store.fail_task(
                fail_rec.task_id,
                error={"code": -32603, "message": "Internal worker failure"},
                status_message="Worker raised protocol fault.",
            )
            assert failed.status == "failed"
            assert failed.to_detailed_task()["error"] == {"code": -32603, "message": "Internal worker failure"}
        finally:
            store.close()

    def test_expired_ttl_revokes_all_task_authority(self, tmp_path: Path) -> None:
        store = MCPTaskStore(tmp_path / "ttl.db")
        try:
            identity = MCPRequestIdentity.local_stdio()
            t0 = datetime(2026, 12, 7, 12, 0, 0, tzinfo=UTC)
            rec, _ = store.create_or_reconcile_task(
                job_id="job-ttl",
                tool_name="deepr_research",
                arguments={"prompt": "ttl"},
                identity=identity,
                bounds={"budget": 0.0},
                ttl_ms=10_000,
                now=t0,
            )
            expired_at = t0 + timedelta(milliseconds=10_001)
            with pytest.raises(TaskExpiredError):
                store.get_task_authorized(rec.task_id, identity, now=expired_at)
            with pytest.raises(TaskExpiredError):
                store.apply_input_responses(rec.task_id, identity, {}, now=expired_at)
            with pytest.raises(TaskExpiredError):
                store.request_cancel(rec.task_id, identity, now=expired_at)
        finally:
            store.close()


class TestTwoProcessRestartDurability:
    def test_pending_elicitation_and_decline_survive_real_process_restart(self, tmp_path: Path) -> None:
        db_path = tmp_path / "two_process_tasks.db"
        env = dict(os.environ)
        env["PYTHONPATH"] = str(Path(__file__).resolve().parents[3] / "src")

        # Process 1: create two tasks and persist pending input requests on both.
        proc1_code = textwrap.dedent(
            f"""
            import json
            from pathlib import Path
            from deepr.mcp.request_context import MCPRequestIdentity
            from deepr.mcp.tasks_store import MCPTaskStore

            store = MCPTaskStore(Path({str(db_path)!r}))
            owner = MCPRequestIdentity.http_scoped_key(
                key_id="k1", expert_allowlist=("e1",), peer_is_loopback=True
            )
            t_accept, _ = store.create_or_reconcile_task(
                job_id="job-accept",
                tool_name="deepr_research",
                arguments={{"prompt": "accept-flow"}},
                identity=owner,
                bounds={{"budget": 0.0}},
                expert_scope=("e1",),
            )
            store.request_input(
                t_accept.task_id,
                input_key="confirm_accept",
                request_payload={{"method": "elicitation/create", "params": {{"mode": "form", "message": "Accept?"}}}},
                consumed={{"cost_usd": 0.0}},
            )
            t_decline, _ = store.create_or_reconcile_task(
                job_id="job-decline",
                tool_name="deepr_research",
                arguments={{"prompt": "decline-flow"}},
                identity=owner,
                bounds={{"budget": 0.0}},
                expert_scope=("e1",),
            )
            store.request_input(
                t_decline.task_id,
                input_key="confirm_decline",
                request_payload={{"method": "elicitation/create", "params": {{"mode": "form", "message": "Override?"}}}},
                consumed={{"cost_usd": 0.0}},
            )
            store.close()
            print(json.dumps({{"accept_id": t_accept.task_id, "decline_id": t_decline.task_id}}))
            """
        )
        p1 = subprocess.run([sys.executable, "-c", proc1_code], env=env, capture_output=True, text=True, timeout=60)
        assert p1.returncode == 0, p1.stdout + p1.stderr
        ids = json.loads(p1.stdout.strip())

        # Process 2 (after restart): recover both pending inputs, accept one, decline the other.
        proc2_code = textwrap.dedent(
            f"""
            from pathlib import Path
            from deepr.mcp.request_context import MCPRequestIdentity
            from deepr.mcp.tasks_store import MCPTaskStore, TaskAccessDeniedError, TaskConflictError

            store = MCPTaskStore(Path({str(db_path)!r}))
            owner = MCPRequestIdentity.http_scoped_key(
                key_id="k1", expert_allowlist=("e1",), peer_is_loopback=True
            )
            other = MCPRequestIdentity.http_scoped_key(
                key_id="k2", expert_allowlist=("e1",), peer_is_loopback=True
            )
            rec_a, pending_a = store.get_task_authorized({ids["accept_id"]!r}, owner)
            assert rec_a.status == "input_required" and "confirm_accept" in pending_a

            try:
                store.get_task_authorized({ids["accept_id"]!r}, other)
                raise AssertionError("other principal must fail closed")
            except TaskAccessDeniedError:
                pass

            out_a = store.apply_input_responses(
                {ids["accept_id"]!r}, owner, {{"confirm_accept": {{"action": "accept", "content": {{"ok": True}}}}}}
            )
            assert out_a.resumed_working and out_a.task.status == "working"

            out_d = store.apply_input_responses(
                {ids["decline_id"]!r}, owner, {{"confirm_decline": {{"action": "decline"}}}}
            )
            assert not out_d.resumed_working and out_d.task.status == "cancelled"
            store.close()
            """
        )
        p2 = subprocess.run([sys.executable, "-c", proc2_code], env=env, capture_output=True, text=True, timeout=60)
        assert p2.returncode == 0, p2.stdout + p2.stderr

        # Process 3 (second restart): verify decline persists and conflicting accept is rejected.
        store3 = MCPTaskStore(db_path)
        try:
            owner = MCPRequestIdentity.http_scoped_key(key_id="k1", expert_allowlist=("e1",), peer_is_loopback=True)
            declined_rec, _ = store3.get_task_authorized(ids["decline_id"], owner)
            assert declined_rec.status == "cancelled"
            with pytest.raises(TaskConflictError):
                store3.apply_input_responses(
                    ids["decline_id"], owner, {"confirm_decline": {"action": "accept", "content": {"ok": True}}}
                )
        finally:
            store3.close()


class TestHttpRoutingHeadersAndSubscriptions:
    @pytest.mark.parametrize("method", ["tasks/get", "tasks/update", "tasks/cancel"])
    def test_streamable_http_requires_matching_mcp_name_header(self, method: str) -> None:
        task_id = "task_routing_check_123"
        msg = HttpMessage(
            id=1,
            method=method,
            params={"taskId": task_id, "_meta": _modern_meta(with_tasks=True)},
        )
        validated = validate_streamable_http_request(
            {
                "MCP-Protocol-Version": pm.MODERN_PROTOCOL_VERSION,
                "Mcp-Method": method,
                "Mcp-Name": task_id,
            },
            msg,
        )
        assert validated.modern is True

        with pytest.raises(pm.JsonRpcProtocolError) as missing_header:
            validate_streamable_http_request(
                {"MCP-Protocol-Version": pm.MODERN_PROTOCOL_VERSION, "Mcp-Method": method},
                msg,
            )
        assert missing_header.value.code == pm.HEADER_MISMATCH_CODE

        with pytest.raises(pm.JsonRpcProtocolError) as wrong_header:
            validate_streamable_http_request(
                {
                    "MCP-Protocol-Version": pm.MODERN_PROTOCOL_VERSION,
                    "Mcp-Method": method,
                    "Mcp-Name": "task_other",
                },
                msg,
            )
        assert wrong_header.value.code == pm.HEADER_MISMATCH_CODE

    @pytest.mark.asyncio
    async def test_subscriptions_listen_task_ids_enforces_capability_and_auth(self, tmp_path: Path) -> None:
        store = MCPTaskStore(tmp_path / "listen.db")
        try:
            owner_a = MCPRequestIdentity.http_scoped_key(key_id="a", expert_allowlist=(), peer_is_loopback=True)
            owner_b = MCPRequestIdentity.http_scoped_key(key_id="b", expert_allowlist=(), peer_is_loopback=True)
            task_a, _ = store.create_or_reconcile_task(
                job_id="j-a", tool_name="deepr_research", arguments={"prompt": "a"}, identity=owner_a, bounds={}
            )
            task_b, _ = store.create_or_reconcile_task(
                job_id="j-b", tool_name="deepr_research", arguments={"prompt": "b"}, identity=owner_b, bounds={}
            )

            sent: list[dict[str, Any]] = []

            async def _send(payload: dict[str, Any]) -> None:
                sent.append(payload)

            # Without Tasks capability -> -32021
            with pytest.raises(pm.JsonRpcProtocolError) as cap_err:
                await open_listen_session(
                    resource_handler=object(),
                    request_id="sub-1",
                    params={
                        "notifications": {"taskIds": [task_a.task_id]},
                        "_meta": _modern_meta(with_tasks=False),
                    },
                    send=_send,
                    identity=owner_a,
                    task_store=store,
                )
            assert cap_err.value.code == pm.MISSING_CLIENT_CAPABILITY_CODE

            # With Tasks capability -> honors ONLY owner_a's task, omits owner_b's task.
            session = await open_listen_session(
                resource_handler=object(),
                request_id="sub-2",
                params={
                    "notifications": {"taskIds": [task_a.task_id, task_b.task_id]},
                    "_meta": _modern_meta(with_tasks=True),
                },
                send=_send,
                identity=owner_a,
                task_store=store,
            )
            try:
                assert sent[0]["method"] == "notifications/subscriptions/acknowledged"
                assert sent[0]["params"]["notifications"] == {"taskIds": [task_a.task_id]}

                store.complete_task(
                    task_a.task_id,
                    result=build_call_tool_result({"status": "completed"}, is_error=False),
                )
                await store.notify_task(task_a.task_id)
                assert len(sent) == 2
                assert sent[1]["method"] == "notifications/tasks"
                assert sent[1]["params"]["taskId"] == task_a.task_id
                assert sent[1]["params"]["status"] == "completed"
                assert sent[1]["params"]["_meta"][pm.META_SUBSCRIPTION_ID] == "sub-2"
            finally:
                await session.close()
        finally:
            store.close()
