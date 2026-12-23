"""Focused tests for long local MCP consults, Tasks, progress, cancel, and request keys (#455)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest

from deepr.experts.consult import CONSULT_KIND, CONSULT_SCHEMA_VERSION
from deepr.experts.consult_transaction import execute_consult_transaction
from deepr.mcp import consult_tasks
from deepr.mcp import protocol_modern as pm
from deepr.mcp.consult_tool import CONSULT_EXPERTS_INPUT_SCHEMA
from deepr.mcp.protocol_dispatch import bind_stdio_method, dispatch_protocol_method, registered_method_names
from deepr.mcp.request_context import trusted_stdio_request
from deepr.mcp.server import DeeprMCPServer
from deepr.mcp.tasks_store import DEFAULT_TASK_TTL_MS, MCPTaskStore
from deepr.mcp.transport.stdio import StdioServer


def _modern_meta(
    *, with_tasks: bool = True, progress_token: str | int | None = None, request_key: str | None = None
) -> dict[str, Any]:
    extensions: dict[str, Any] = {pm.TASKS_EXTENSION: {}} if with_tasks else {}
    meta: dict[str, Any] = {
        pm.META_PROTOCOL_VERSION: pm.MODERN_PROTOCOL_VERSION,
        pm.META_CLIENT_CAPABILITIES: {"extensions": extensions},
    }
    if progress_token is not None:
        meta["progressToken"] = progress_token
    if request_key is not None:
        meta["io.modelcontextprotocol/requestKey"] = request_key
    return meta


def _make_server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> DeeprMCPServer:
    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("DEEPR_CONSULT_TRACES_DIR", str(tmp_path / "traces"))
    monkeypatch.setenv("DEEPR_MCP_AUTO_APPROVE", "1")
    consult_tasks.clear_sync_consult_cache_for_tests()
    server = DeeprMCPServer()
    server.task_store = MCPTaskStore(tmp_path / "mcp_tasks.db")
    return server


def _sample_consult_payload(question: str, answer: str = "Local synthesized answer.") -> dict[str, Any]:
    return {
        "schema_version": CONSULT_SCHEMA_VERSION,
        "kind": CONSULT_KIND,
        "contract": {"version": CONSULT_SCHEMA_VERSION},
        "question": question,
        "answer": answer,
        "experts_consulted": ["Alpha"],
        "perspectives": [{"expert": "Alpha", "perspective": "Measured view", "confidence": 0.8}],
        "agreements": [],
        "disagreements": [],
        "cost_usd": 0.0,
        "synthesis_status": "ok",
        "capacity": {
            "synthesis_backend": "local",
            "provider": "local",
            "model": "qwen3.8:27b",
            "live_metered_fallback": False,
        },
        "trace": {"trace_id": "trace-local-1"},
        "collaboration": {"mode": "council"},
    }


@pytest.mark.asyncio
async def test_tasks_capable_local_consult_returns_handle_polls_to_completion_with_one_generation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    server = _make_server(tmp_path, monkeypatch)
    generations = 0
    release = asyncio.Event()

    async def slow_consult(**kwargs: Any) -> dict[str, Any]:
        nonlocal generations
        generations += 1
        await release.wait()
        return _sample_consult_payload(str(kwargs["question"]), "Completed detached local consult.")

    monkeypatch.setattr(server, "consult_experts", slow_consult)
    try:
        with trusted_stdio_request():
            created = await dispatch_protocol_method(
                server,
                "tools/call",
                {
                    "name": "deepr_consult_experts",
                    "arguments": {"question": "Slow local council?", "max_elapsed_seconds": 7200},
                    "_meta": _modern_meta(with_tasks=True),
                },
            )
            assert created["resultType"] == "task"
            assert created["status"] == "working"
            assert created["ttlMs"] > DEFAULT_TASK_TTL_MS
            task_id = created["taskId"]

            working = await dispatch_protocol_method(
                server,
                "tasks/get",
                {"taskId": task_id, "_meta": _modern_meta(with_tasks=True)},
            )
            assert working["status"] == "working"
            await asyncio.sleep(0)
            assert generations == 1

            release.set()
            for _ in range(40):
                detail = await dispatch_protocol_method(
                    server,
                    "tasks/get",
                    {"taskId": task_id, "_meta": _modern_meta(with_tasks=True)},
                )
                if detail["status"] == "completed":
                    break
                await asyncio.sleep(0.01)

            assert detail["status"] == "completed"
            assert detail["result"]["isError"] is False
            assert detail["result"]["structuredContent"]["answer"] == "Completed detached local consult."
            assert generations == 1
    finally:
        server.task_store.close()


@pytest.mark.asyncio
async def test_tasks_cancel_stops_running_local_consult_task(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    server = _make_server(tmp_path, monkeypatch)
    cancelled_inside = asyncio.Event()

    async def waiting_consult(**kwargs: Any) -> dict[str, Any]:
        del kwargs
        try:
            await asyncio.Future()
        except asyncio.CancelledError:
            cancelled_inside.set()
            raise

    monkeypatch.setattr(server, "consult_experts", waiting_consult)
    try:
        with trusted_stdio_request():
            created = await dispatch_protocol_method(
                server,
                "tools/call",
                {
                    "name": "deepr_consult_experts",
                    "arguments": {"question": "Cancel me"},
                    "_meta": _modern_meta(with_tasks=True),
                },
            )
            await asyncio.sleep(0.01)
            task_id = created["taskId"]
            await dispatch_protocol_method(
                server,
                "tasks/cancel",
                {"taskId": task_id, "_meta": _modern_meta(with_tasks=True)},
            )
            assert cancelled_inside.is_set()
            detail = await dispatch_protocol_method(
                server,
                "tasks/get",
                {"taskId": task_id, "_meta": _modern_meta(with_tasks=True)},
            )
            assert detail["status"] == "cancelled"
    finally:
        server.task_store.close()


@pytest.mark.asyncio
async def test_metered_api_and_non_local_consult_stay_excluded_from_tasks_and_concurrency_cap_enforced(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    server = _make_server(tmp_path, monkeypatch)
    try:
        with trusted_stdio_request():
            api_res = await dispatch_protocol_method(
                server,
                "tools/call",
                {
                    "name": "deepr_consult_experts",
                    "arguments": {"question": "Need API", "synthesis_backend": "api", "budget": 1.0},
                    "_meta": _modern_meta(with_tasks=True),
                },
            )
            assert api_res["resultType"] == "complete"
            assert api_res["isError"] is True
            assert api_res["structuredContent"]["error_code"] == "METERED_API_DISABLED"

            blocker = asyncio.Event()

            async def hanging_consult(**_kwargs: Any) -> dict[str, Any]:
                await blocker.wait()
                return _sample_consult_payload("q")

            monkeypatch.setattr(server, "consult_experts", hanging_consult)
            for idx in range(consult_tasks.MAX_CONCURRENT_LOCAL_CONSULT_TASKS):
                res = await dispatch_protocol_method(
                    server,
                    "tools/call",
                    {
                        "name": "deepr_consult_experts",
                        "arguments": {"question": f"Slot {idx}"},
                        "_meta": _modern_meta(with_tasks=True),
                    },
                )
                assert res["resultType"] == "task"

            with pytest.raises(pm.JsonRpcProtocolError) as cap_err:
                await dispatch_protocol_method(
                    server,
                    "tools/call",
                    {
                        "name": "deepr_consult_experts",
                        "arguments": {"question": "Overflow slot"},
                        "_meta": _modern_meta(with_tasks=True),
                    },
                )
            assert cap_err.value.code == -32006
            blocker.set()
            await asyncio.sleep(0.02)
    finally:
        server.task_store.close()


@pytest.mark.asyncio
async def test_legacy_and_tasks_unaware_clients_receive_complete_sync_result(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    server = _make_server(tmp_path, monkeypatch)
    monkeypatch.setattr(
        server,
        "consult_experts",
        lambda **kwargs: asyncio.sleep(0, result=_sample_consult_payload(str(kwargs["question"]))),
    )
    try:
        with trusted_stdio_request():
            modern_sync = await dispatch_protocol_method(
                server,
                "tools/call",
                {
                    "name": "deepr_consult_experts",
                    "arguments": {"question": "Sync only"},
                    "_meta": _modern_meta(with_tasks=False),
                },
            )
            assert modern_sync["resultType"] == "complete"
            assert modern_sync["structuredContent"]["answer"] == "Local synthesized answer."

            legacy = await dispatch_protocol_method(
                server,
                "tools/call",
                {
                    "name": "deepr_consult_experts",
                    "arguments": {"question": "Legacy client"},
                },
            )
            assert "resultType" not in legacy
            assert legacy["structuredContent"]["answer"] == "Local synthesized answer."
    finally:
        server.task_store.close()


@pytest.mark.asyncio
async def test_sync_request_key_deduplicates_inflight_and_completed_failures_without_retry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert "idempotency_key" in CONSULT_EXPERTS_INPUT_SCHEMA["properties"]
    consult_tasks.clear_sync_consult_cache_for_tests()
    server = _make_server(tmp_path, monkeypatch)
    calls = 0
    release = asyncio.Event()

    async def fake_tx(**kwargs: Any) -> dict[str, Any]:
        nonlocal calls
        calls += 1
        await release.wait()
        return _sample_consult_payload(str(kwargs["question"]), answer=f"Answer-{calls}")

    monkeypatch.setattr("deepr.mcp.consult_tool.execute_consult_transaction", fake_tx)
    monkeypatch.setattr(
        "deepr.experts.consult.resolve_consult_local_model", lambda *_a: asyncio.sleep(0, result=("qwen", "m"))
    )
    monkeypatch.setattr("deepr.experts.consult.build_synthesis_backend", lambda **_kw: object())

    try:
        with trusted_stdio_request():
            t1 = asyncio.create_task(
                dispatch_protocol_method(
                    server,
                    "tools/call",
                    {
                        "name": "deepr_consult_experts",
                        "arguments": {"question": "Dedup Q", "idempotency_key": "req-1"},
                        "_meta": _modern_meta(with_tasks=False),
                    },
                )
            )
            await asyncio.sleep(0.01)
            t2 = asyncio.create_task(
                dispatch_protocol_method(
                    server,
                    "tools/call",
                    {
                        "name": "deepr_consult_experts",
                        "arguments": {"question": "Dedup Q"},
                        "_meta": _modern_meta(with_tasks=False, request_key="req-1"),
                    },
                )
            )
            await asyncio.sleep(0.01)
            assert calls == 1
            release.set()
            r1, r2 = await asyncio.gather(t1, t2)
            assert calls == 1
            assert r1["structuredContent"]["answer"] == "Answer-1"
            assert r2["structuredContent"]["answer"] == "Answer-1"

            conflict = await dispatch_protocol_method(
                server,
                "tools/call",
                {
                    "name": "deepr_consult_experts",
                    "arguments": {"question": "Changed Q", "idempotency_key": "req-1"},
                    "_meta": _modern_meta(with_tasks=False),
                },
            )
            assert conflict["isError"] is True
            assert conflict["structuredContent"]["error_code"] == "IDEMPOTENCY_CONFLICT"
            assert calls == 1

            # Failed consult is cached verbatim and never re-run automatically
            async def fail_once(**_kwargs: Any) -> dict[str, Any]:
                nonlocal calls
                calls += 1
                raise RuntimeError("boom-no-retry")

            monkeypatch.setattr("deepr.mcp.consult_tool.execute_consult_transaction", fail_once)
            f1 = await dispatch_protocol_method(
                server,
                "tools/call",
                {
                    "name": "deepr_consult_experts",
                    "arguments": {"question": "Fail Q", "idempotency_key": "fail-key"},
                },
            )
            f2 = await dispatch_protocol_method(
                server,
                "tools/call",
                {
                    "name": "deepr_consult_experts",
                    "arguments": {"question": "Fail Q", "idempotency_key": "fail-key"},
                },
            )
            assert calls == 2
            assert f1["structuredContent"]["error_code"] == "CONSULT_FAILED"
            assert f2["structuredContent"]["error_code"] == "CONSULT_FAILED"
    finally:
        server.task_store.close()


@pytest.mark.asyncio
async def test_stdio_progress_notifications_and_cancelled_request_routing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    server = _make_server(tmp_path, monkeypatch)
    stdio = StdioServer()
    for method_name in registered_method_names():
        stdio.register_method(method_name, bind_stdio_method(server, method_name))

    sent_lines: list[dict[str, Any]] = []

    class DummyWriter:
        def write(self, data: bytes) -> None:
            for line in data.decode("utf-8").splitlines():
                if line.strip():
                    sent_lines.append(json.loads(line))

        async def drain(self) -> None:
            return None

    stdio._transport._output = DummyWriter()

    async def fake_run_consult(question: str, *_args: Any, **_kwargs: Any) -> dict[str, Any]:
        del question
        for _ in range(100):
            if sum(1 for m in sent_lines if m.get("method") == "notifications/progress") >= 2:
                break
            await asyncio.sleep(0.02)
        return {
            "question": "Progress Q",
            "synthesis": "Done with progress",
            "perspectives": [],
            "synthesis_status": "completed",
            "total_cost": 0.0,
        }

    async def tx_fast_heartbeat(**kwargs: Any) -> dict[str, Any]:
        kwargs["heartbeat_interval_seconds"] = 0.015
        kwargs["run_consult_fn"] = fake_run_consult
        kwargs["lifecycle_path"] = tmp_path / "lifecycle.jsonl"
        kwargs["trace_path"] = tmp_path / "trace.jsonl"
        return await execute_consult_transaction(**kwargs)

    from deepr.experts.consult import ConsultSynthesisBackend

    def _build_fake_backend(**_kw: Any) -> ConsultSynthesisBackend:
        return ConsultSynthesisBackend(
            client=object(),
            model="qwen3.8:27b",
            provider="local",
            model_selection="explicit",
            allow_live_fallback=False,
        )

    monkeypatch.setattr("deepr.mcp.consult_tool.execute_consult_transaction", tx_fast_heartbeat)
    monkeypatch.setattr(
        "deepr.experts.consult.resolve_consult_local_model",
        lambda *_a: asyncio.sleep(0, result=("qwen3.8:27b", "explicit")),
    )
    monkeypatch.setattr("deepr.experts.consult.build_synthesis_backend", _build_fake_backend)

    reader = asyncio.StreamReader()
    stdio._transport._input = reader
    stdio._transport._running = True
    read_task = asyncio.create_task(stdio._transport._read_loop())

    req1 = {
        "jsonrpc": "2.0",
        "id": 101,
        "method": "tools/call",
        "params": {
            "name": "deepr_consult_experts",
            "arguments": {"question": "Progress Q"},
            "_meta": _modern_meta(with_tasks=False, progress_token="tok-progress"),
        },
    }
    reader.feed_data((json.dumps(req1) + "\n").encode("utf-8"))
    for _ in range(150):
        if any(msg.get("id") == 101 for msg in sent_lines):
            break
        await asyncio.sleep(0.02)

    progress_msgs = [m for m in sent_lines if m.get("method") == "notifications/progress"]
    assert len(progress_msgs) >= 2
    assert [m["params"]["progress"] for m in progress_msgs[:2]] == [1.0, 2.0]
    assert progress_msgs[0]["params"]["progressToken"] == "tok-progress"
    assert progress_msgs[0]["params"]["message"].startswith("Consult phase: ")
    assert any(
        m.get("id") == 101 and m["result"]["structuredContent"]["answer"] == "Done with progress" for m in sent_lines
    )

    # Now test notifications/cancelled against an active slow request
    started = asyncio.Event()
    cancelled = asyncio.Event()

    async def slow_hang(**_kwargs: Any) -> dict[str, Any]:
        started.set()
        try:
            await asyncio.Future()
        except asyncio.CancelledError:
            cancelled.set()
            raise

    monkeypatch.setattr(server, "consult_experts", slow_hang)
    req2 = {
        "jsonrpc": "2.0",
        "id": "cancel-req-1",
        "method": "tools/call",
        "params": {
            "name": "deepr_consult_experts",
            "arguments": {"question": "Hanging Q"},
            "_meta": _modern_meta(with_tasks=False),
        },
    }
    cancel_notif = {
        "jsonrpc": "2.0",
        "method": "notifications/cancelled",
        "params": {"requestId": "cancel-req-1", "reason": "host_timeout"},
    }
    reader.feed_data((json.dumps(req2) + "\n").encode("utf-8"))
    await asyncio.wait_for(started.wait(), timeout=2.0)
    reader.feed_data((json.dumps(cancel_notif) + "\n").encode("utf-8"))
    await asyncio.wait_for(cancelled.wait(), timeout=2.0)
    await asyncio.sleep(0.02)
    reader.feed_eof()
    await read_task
    assert not any(m.get("id") == "cancel-req-1" for m in sent_lines)
    server.task_store.close()
