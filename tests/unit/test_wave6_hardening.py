"""Regression tests for Wave 6A Round 2 security and core correctness fixes."""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from deepr.experts.consult_prompt import PacketBlock, _Packer
from deepr.experts.cost_safety import CostSafetyManager
from deepr.experts.profile import ExpertProfile
from deepr.experts.profile_store import ExpertStore
from deepr.mcp.request_context import MCPRequestIdentity
from deepr.mcp.security.scoped_keys import ScopedMCPKeyStore
from deepr.mcp.security.tool_allowlist import ResearchMode
from deepr.mcp.server import DeeprMCPServer, _handle_tools_call
from deepr.mcp.tasks_store import MCPTaskStore, TaskAccessDeniedError
from deepr.observability.provider_router import AutonomousProviderRouter, ProviderMetrics


def test_task_store_replay_reauthorizes_and_narrowed_key_cannot_read_unscoped_task(tmp_path: Path) -> None:
    store = MCPTaskStore(tmp_path / "tasks.db")
    try:
        wide = MCPRequestIdentity.http_scoped_key(key_id="k1", expert_allowlist=(), peer_is_loopback=True)
        narrow = MCPRequestIdentity.http_scoped_key(key_id="k1", expert_allowlist=("alpha",), peer_is_loopback=True)

        rec, created = store.create_or_reconcile_task(
            job_id="job-1",
            tool_name="deepr_research",
            arguments={"prompt": "test"},
            identity=wide,
            bounds={"budget": 0.0},
            expert_scope=(),
            request_key="req-1",
        )
        assert created is True

        # Narrowed scoped key must NOT access an unscoped task via get or idempotent replay.
        with pytest.raises(TaskAccessDeniedError):
            store.get_task_authorized(rec.task_id, narrow)
        with pytest.raises(TaskAccessDeniedError):
            store.create_or_reconcile_task(
                job_id="job-1",
                tool_name="deepr_research",
                arguments={"prompt": "test"},
                identity=narrow,
                bounds={"budget": 0.0},
                expert_scope=(),
                request_key="req-1",
            )
    finally:
        store.close()


@pytest.mark.asyncio
async def test_task_store_notify_skips_expired_and_unauthorized_subscribers(tmp_path: Path) -> None:
    store = MCPTaskStore(tmp_path / "tasks.db")
    try:
        owner = MCPRequestIdentity.http_scoped_key(key_id="k1", expert_allowlist=("alpha",), peer_is_loopback=True)
        narrow = MCPRequestIdentity.http_scoped_key(key_id="k1", expert_allowlist=("beta",), peer_is_loopback=True)
        now = datetime.now(UTC)
        rec, _ = store.create_or_reconcile_task(
            job_id="job-exp",
            tool_name="deepr_research",
            arguments={"prompt": "ttl"},
            identity=owner,
            bounds={"budget": 0.0},
            expert_scope=("alpha",),
            ttl_ms=100,
            now=now - timedelta(seconds=10),
        )
        received: list[dict[str, Any]] = []

        async def _cb(payload: dict[str, Any]) -> None:
            received.append(payload)

        store.subscribe_task(rec.task_id, _cb, identity=owner)
        store.subscribe_task(rec.task_id, _cb, identity=narrow)
        await store.notify_task(rec.task_id)
        assert received == []
    finally:
        store.close()


@pytest.mark.asyncio
async def test_mcp_tools_call_handles_null_and_non_dict_arguments(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path / "data"))
    server = DeeprMCPServer()
    try:
        null_res = await _handle_tools_call(server, {"name": "deepr_status", "arguments": None})
        assert isinstance(null_res, dict)
        assert null_res.get("isError") is not True

        bad_res = await _handle_tools_call(server, {"name": "deepr_status", "arguments": ["not", "an", "object"]})
        assert bad_res["isError"] is True
        assert "INVALID_ARGUMENTS" in bad_res["content"][0]["text"]
    finally:
        server.task_store.close()


def test_scoped_keys_prefixed_tokens_avoid_full_store_scan(tmp_path: Path) -> None:
    store = ScopedMCPKeyStore(tmp_path / "keys.json")
    secret, record = store.create_key("alpha", mode=ResearchMode.READ_ONLY)
    assert record.prefixed is True
    assert store.authenticate(secret) is not None
    # Non-matching bearer token skips prefixed keys completely (0 candidates).
    records = store._read_records()
    assert store._find_candidate_records("Bearer random-garbage", records) == []
    assert store._find_candidate_records("deepr_mcp_missing_xyz", records) == []


def test_profile_store_backup_validation_rename_collision_and_slug_export(tmp_path: Path) -> None:
    store = ExpertStore(base_path=tmp_path / "experts")
    profile = ExpertProfile(name="Alpha: Beta/Gamma", vector_store_id="vs_1", domain="tech")
    store.save(profile)

    # Empty or traversal backup_suffix must fail closed without deleting live directory.
    with pytest.raises(ValueError):
        store.backup("Alpha: Beta/Gamma", backup_suffix="")
    with pytest.raises(ValueError):
        store.backup("Alpha: Beta/Gamma", backup_suffix="/../escape")
    assert store.exists("Alpha: Beta/Gamma")

    # Valid backup must not appear as a duplicate live expert in list_all().
    bdir = store.backup("Alpha: Beta/Gamma")
    assert bdir is not None and bdir.exists()
    assert len(store.list_all()) == 1

    # rename() must refuse when target directory already exists (even without profile.json).
    other = ExpertProfile(name="Target Expert", vector_store_id="vs_2", domain="tech")
    store.save(other)
    store.delete("Target Expert", remove_directory=False)
    with pytest.raises(ValueError, match="already exists"):
        store.rename("Alpha: Beta/Gamma", "Target Expert")

    # export_all() uses safe slug filename (Windows-safe for ':' and '/').
    export_dir = tmp_path / "exported"
    exported = store.export_all(export_dir)
    assert exported == 1
    files = list(export_dir.glob("*.json"))
    assert len(files) == 1
    assert ":" not in files[0].name and "/" not in files[0].name


def test_provider_router_zero_cost_scoring_cooldown_math_and_non_finite_guard(tmp_path: Path) -> None:
    metrics = ProviderMetrics(provider="local", model="qwen")
    metrics.record_success(latency_ms=0.0, cost=math.nan)
    assert metrics.total_cost == 0.0
    assert math.isfinite(metrics.rolling_avg_cost)

    router = AutonomousProviderRouter(storage_path=tmp_path / "metrics.json", min_samples=1)
    free_m = ProviderMetrics(provider="local", model="free-model")
    paid_m = ProviderMetrics(provider="openai", model="paid-model")
    for _ in range(3):
        free_m.record_success(latency_ms=500.0, cost=0.0)
        paid_m.record_success(latency_ms=500.0, cost=0.50)
    router.metrics[("local", "free-model")] = free_m
    router.metrics[("openai", "paid-model")] = paid_m
    assert router._score_provider("local", "free-model", prefer_cost=True) > router._score_provider(
        "openai", "paid-model", prefer_cost=True
    )

    # Cooldown message must report remaining time (~120min right after failure), not elapsed 0min.
    failing = ProviderMetrics(provider="openai", model="flaky")
    for _ in range(5):
        failing.record_failure("boom")
    router.metrics[("openai", "flaky")] = failing
    disabled, reason = router.is_auto_disabled("openai", "flaky")
    assert disabled is True
    assert reason is not None and "(0min" not in reason and "60min" in reason


def test_consult_prompt_skips_orphaned_windows_for_omitted_findings() -> None:
    blocks = [
        PacketBlock(
            "X" * 300,
            key="finding:f1",
            label="Long finding",
            bundle_windows=("sha1",),
        ),
        PacketBlock(
            "tiny window",
            key="window:f1:sha1",
            label="Small window",
            passages=("sha1",),
        ),
    ]
    packer = _Packer(blocks, 100)
    packer.pack()
    assert "window:f1:sha1" not in packer.delivered
    manifest = packer.manifest()
    assert manifest["findings_omitted"] == ["f1"]
    assert manifest["source_bundles"][0]["status"] == "omitted"
    assert manifest["source_bundles"][0]["windows_delivered"] == []


def test_cost_safety_reset_clears_durable_identities() -> None:
    mgr = CostSafetyManager()
    mgr._durable_reservation_identities["res-1"] = "id-1"
    mgr.reset()
    assert mgr._durable_reservation_identities == {}


def test_web_portrait_route_rejects_traversal_and_non_loopback_host(monkeypatch: pytest.MonkeyPatch) -> None:
    from deepr.web import app as web_app

    monkeypatch.setattr(web_app, "_API_KEY", "")
    monkeypatch.setattr(web_app, "_ALLOW_UNAUTHENTICATED_LOOPBACK", False)
    client = web_app.app.test_client()

    # Non-loopback Host header on /portraits/ in unconfigured mode must be rejected (403 DNS rebinding guard).
    rebound = client.get(
        "/portraits/test.png",
        headers={"Host": "evil.example:5000"},
        environ_base={"REMOTE_ADDR": "127.0.0.1"},
    )
    assert rebound.status_code == 403

    # Backslash traversal must be rejected as 400.
    traversal = client.get(
        "/portraits/..\\foo.png",
        headers={"Host": "127.0.0.1:5000"},
        environ_base={"REMOTE_ADDR": "127.0.0.1"},
    )
    assert traversal.status_code == 400
