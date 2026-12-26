"""Tests for scoped remote MCP API-key contracts."""

from __future__ import annotations

import json
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest

import deepr.mcp.security.scoped_keys as scoped_keys_module
from deepr.mcp.search.registry import create_default_registry
from deepr.mcp.security.scoped_keys import (
    RemoteMCPAuditEvent,
    RemoteMCPAuditLog,
    ScopedMCPKeyContext,
    ScopedMCPKeyStore,
    authorize_scoped_mcp_budget,
    authorize_scoped_mcp_rate_limit,
    authorize_scoped_mcp_tool_call,
    constrain_scoped_mcp_budget_arguments,
    constrain_scoped_mcp_expert_arguments,
    estimate_scoped_mcp_tool_cost,
    requires_scoped_mcp_cost_estimate,
)
from deepr.mcp.security.tool_allowlist import (
    REMOTE_METERED_SPEND_METADATA_KEY,
    ResearchMode,
    ToolAllowlist,
    ToolCategory,
)


class TestScopedMCPKeyStore:
    def test_create_authenticate_and_revoke_key(self, tmp_path):
        store = ScopedMCPKeyStore(tmp_path / "keys.json")
        secret, record = store.create_key(
            "agent-alpha",
            mode=ResearchMode.READ_ONLY,
            expert_allowlist=["alpha"],
            budget_limit_usd=2.5,
            rate_limit_per_minute=12,
            secret="plain-secret",
        )

        assert secret == "plain-secret"
        assert record.key_id == "agent-alpha"
        assert "plain-secret" not in (tmp_path / "keys.json").read_text(encoding="utf-8")

        context = store.authenticate("plain-secret")
        assert context is not None
        assert context.key_id == "agent-alpha"
        assert context.mode is ResearchMode.READ_ONLY
        assert context.expert_allowlist == ("alpha",)
        assert context.rate_limit_per_minute == 12
        assert store.list_keys()[0].last_used_at is not None

        assert store.authenticate("wrong-secret") is None
        assert store.revoke("agent-alpha") is True
        assert store.authenticate("plain-secret") is None

    def test_duplicate_key_id_is_rejected(self, tmp_path):
        store = ScopedMCPKeyStore(tmp_path / "keys.json")
        store.create_key("agent", secret="one")
        try:
            store.create_key("agent", secret="two")
        except ValueError as exc:
            assert "already exists" in str(exc)
        else:
            raise AssertionError("duplicate key id was accepted")

    def test_concurrent_store_mutation_reloads_after_interprocess_lock(self, tmp_path, monkeypatch):
        path = tmp_path / "keys.json"
        entered_lock = threading.Event()
        release_lock = threading.Event()

        class PausingFileLock:
            def __init__(self, _path, *, timeout):
                assert timeout == 10

            def __enter__(self):
                entered_lock.set()
                assert release_lock.wait(timeout=5)
                return self

            def __exit__(self, exc_type, exc, traceback):
                return False

        monkeypatch.setattr(scoped_keys_module, "FileLock", PausingFileLock)
        monkeypatch.setattr(scoped_keys_module, "_hash_secret", lambda _secret: "test-hash")
        store = ScopedMCPKeyStore(path)

        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(store.create_key, "second", secret="second-secret")
            assert entered_lock.wait(timeout=5)
            first = scoped_keys_module.ScopedMCPKeyRecord(key_id="first", secret_hash="test-hash")
            path.write_text(json.dumps([first.to_dict()]), encoding="utf-8")
            release_lock.set()
            future.result(timeout=5)

        assert [record.key_id for record in store.list_keys()] == ["first", "second"]


class TestScopedMCPAuthorization:
    def test_read_only_key_blocks_sensitive_and_write_tools(self):
        context = ScopedMCPKeyContext("reader", ResearchMode.READ_ONLY)

        sensitive = authorize_scoped_mcp_tool_call(context, "deepr_expert_handoff", {})
        write = authorize_scoped_mcp_tool_call(context, "deepr_research", {})

        assert not sensitive.allowed
        assert sensitive.error_code == "TOOL_BLOCKED_BY_KEY_MODE"
        assert not write.allowed
        assert write.error_code == "TOOL_BLOCKED_BY_KEY_MODE"

    def test_standard_key_requires_confirmation_for_sensitive_tool(self):
        context = ScopedMCPKeyContext("agent", ResearchMode.STANDARD, ("alpha",))

        denied = authorize_scoped_mcp_tool_call(
            context,
            "deepr_expert_handoff",
            {"expert_name": "alpha"},
        )
        allowed = authorize_scoped_mcp_tool_call(
            context,
            "deepr_expert_handoff",
            {"expert_name": "alpha", "_approved": True},
        )

        assert not denied.allowed
        assert denied.error_code == "CONFIRMATION_REQUIRED"
        assert denied.requires_confirmation
        assert allowed.allowed

    def test_remote_http_rejects_client_approved_flag(self):
        context = ScopedMCPKeyContext("agent", ResearchMode.STANDARD, ("alpha",))

        denied = authorize_scoped_mcp_tool_call(
            context,
            "deepr_expert_handoff",
            {"expert_name": "alpha", "_approved": True},
            accept_client_approval=False,
        )

        assert not denied.allowed
        assert denied.error_code == "CONFIRMATION_REQUIRED"
        assert "client _approved" in denied.reason

    def test_expert_allowlist_blocks_other_experts_and_global_listing(self):
        context = ScopedMCPKeyContext("agent", ResearchMode.UNRESTRICTED, ("alpha",))

        outside = authorize_scoped_mcp_tool_call(
            context,
            "deepr_query_expert",
            {"expert_name": "beta"},
        )
        list_all = authorize_scoped_mcp_tool_call(context, "deepr_list_experts", {})

        assert not outside.allowed
        assert outside.error_code == "EXPERT_SCOPE_DENIED"
        assert not list_all.allowed
        assert list_all.error_code == "EXPERT_SCOPE_REQUIRED"

    def test_expert_allowlist_blocks_unscoped_research_and_skill_listing(self):
        context = ScopedMCPKeyContext("agent", ResearchMode.UNRESTRICTED, ("alpha",))

        research = authorize_scoped_mcp_tool_call(context, "deepr_research", {"prompt": "q", "_approved": True})
        skills = authorize_scoped_mcp_tool_call(context, "deepr_list_skills", {})
        owned_skills = authorize_scoped_mcp_tool_call(context, "deepr_list_skills", {"expert_name": "alpha"})

        assert not research.allowed
        assert research.error_code == "EXPERT_SCOPE_REQUIRED"
        assert not skills.allowed
        assert skills.error_code == "EXPERT_SCOPE_REQUIRED"
        assert owned_skills.allowed

    def test_expert_allowlist_constrains_agentic_research_by_required_expert(self):
        context = ScopedMCPKeyContext("agent", ResearchMode.UNRESTRICTED, ("alpha",))

        owned = authorize_scoped_mcp_tool_call(
            context,
            "deepr_agentic_research",
            {"goal": "q", "expert_name": "alpha", "_approved": True},
        )
        other = authorize_scoped_mcp_tool_call(
            context,
            "deepr_agentic_research",
            {"goal": "q", "expert_name": "beta", "_approved": True},
        )

        assert owned.allowed
        assert not other.allowed
        assert other.error_code == "EXPERT_SCOPE_DENIED"

    def test_expert_allowlist_constrains_consult_auto_selection(self):
        context = ScopedMCPKeyContext("agent", ResearchMode.UNRESTRICTED, ("alpha",))

        missing_scope = authorize_scoped_mcp_tool_call(context, "deepr_consult_experts", {"question": "q"})
        outside_scope = authorize_scoped_mcp_tool_call(
            context,
            "deepr_consult_experts",
            {"question": "q", "experts": ["beta"]},
        )
        constrained = constrain_scoped_mcp_expert_arguments(
            context,
            "deepr_consult_experts",
            {"question": "q"},
        )
        allowed = authorize_scoped_mcp_tool_call(context, "deepr_consult_experts", constrained)

        assert not missing_scope.allowed
        assert missing_scope.error_code == "EXPERT_SCOPE_REQUIRED"
        assert not outside_scope.allowed
        assert outside_scope.error_code == "EXPERT_SCOPE_DENIED"
        assert constrained["experts"] == ["alpha"]
        assert allowed.allowed

    def test_key_budget_blocks_when_estimate_exceeds_remaining(self):
        context = ScopedMCPKeyContext("agent", ResearchMode.UNRESTRICTED, budget_limit_usd=1.0)

        decision = authorize_scoped_mcp_budget(
            context,
            "deepr_agentic_research",
            {"budget": 0.75},
            spent_usd=0.50,
        )

        assert not decision.allowed
        assert decision.error_code == "KEY_BUDGET_EXCEEDED"
        assert decision.remaining_usd == 0.5
        assert decision.estimated_cost_usd == 0.75

    def test_key_budget_injects_remaining_for_budget_aware_tool(self):
        context = ScopedMCPKeyContext("agent", ResearchMode.UNRESTRICTED, budget_limit_usd=1.0)

        arguments = constrain_scoped_mcp_budget_arguments(
            context,
            "deepr_agentic_research",
            {"goal": "research"},
            spent_usd=0.25,
        )
        decision = authorize_scoped_mcp_budget(context, "deepr_agentic_research", arguments, spent_usd=0.25)

        assert arguments["budget"] == 0.75
        assert decision.allowed
        assert decision.estimated_cost_usd == 0.75

    def test_absorb_uses_requested_run_ceiling_for_key_budget(self):
        context = ScopedMCPKeyContext("agent", ResearchMode.UNRESTRICTED, budget_limit_usd=0.04)

        allowed = authorize_scoped_mcp_budget(
            context,
            "deepr_expert_absorb",
            {"budget": 0.03},
            spent_usd=0.0,
        )
        denied = authorize_scoped_mcp_budget(context, "deepr_expert_absorb", {}, spent_usd=0.0)

        assert allowed.allowed
        assert not denied.allowed
        assert denied.error_code == "KEY_BUDGET_EXCEEDED"

    def test_plain_expert_query_defaults_to_local_zero_cost(self):
        context = ScopedMCPKeyContext("agent", ResearchMode.UNRESTRICTED, budget_limit_usd=0.0)

        decision = authorize_scoped_mcp_budget(context, "deepr_query_expert", {}, spent_usd=0.0)

        assert decision.allowed
        assert decision.estimated_cost_usd == 0.0

    def test_explicit_api_expert_query_requires_cost_capacity(self):
        context = ScopedMCPKeyContext("agent", ResearchMode.UNRESTRICTED, budget_limit_usd=1.0)

        decision = authorize_scoped_mcp_budget(context, "deepr_query_expert", {"backend": "api"}, spent_usd=0.0)

        assert not decision.allowed
        assert decision.estimated_cost_usd == 10.0

    def test_expert_query_cost_estimate_respects_owned_capacity_backend(self):
        context = ScopedMCPKeyContext("agent", ResearchMode.UNRESTRICTED, budget_limit_usd=0.0)

        local = authorize_scoped_mcp_budget(
            context,
            "deepr_query_expert",
            {"backend": "local", "budget": 0.0},
            spent_usd=0.0,
        )
        plan = authorize_scoped_mcp_budget(
            context,
            "deepr_query_expert",
            {"backend": "plan", "plan": "codex", "budget": 10.0},
            spent_usd=0.0,
        )

        assert local.allowed
        assert local.estimated_cost_usd == 0.0
        assert plan.allowed
        assert plan.estimated_cost_usd == 0.0
        assert estimate_scoped_mcp_tool_cost("deepr_query_expert", {"budget": 0.75}) == 0.75

    def test_consult_experts_cost_estimate_respects_owned_capacity_backend(self):
        assert estimate_scoped_mcp_tool_cost("deepr_consult_experts", {}) == 0.0
        assert (
            estimate_scoped_mcp_tool_cost(
                "deepr_consult_experts",
                {"synthesis_backend": "api"},
            )
            is None
        )
        assert (
            estimate_scoped_mcp_tool_cost(
                "deepr_consult_experts",
                {"synthesis_backend": "api", "budget": 0.75},
            )
            == 0.75
        )
        assert (
            estimate_scoped_mcp_tool_cost(
                "deepr_consult_experts",
                {"synthesis_backend": "local", "budget": 2.0},
            )
            == 0.0
        )
        assert (
            estimate_scoped_mcp_tool_cost(
                "deepr_consult_experts",
                {"synthesis_backend": "plan", "budget": 2.0},
            )
            == 0.0
        )

    def test_explicit_metered_mcp_budgets_are_never_injected_from_key_limit(self):
        context = ScopedMCPKeyContext("agent", ResearchMode.UNRESTRICTED, budget_limit_usd=0.8)

        for tool_name, original in (
            ("deepr_consult_experts", {"question": "q", "synthesis_backend": "api"}),
            ("deepr_expert_validate", {"expert_name": "x", "claim": "c"}),
            ("deepr_research", {"prompt": "q"}),
        ):
            arguments = constrain_scoped_mcp_budget_arguments(
                context,
                tool_name,
                original,
                spent_usd=0.3,
            )

            assert arguments == original
            assert "budget" not in arguments
            assert estimate_scoped_mcp_tool_cost(tool_name, arguments) is None

    @pytest.mark.parametrize("tool_name", ["deepr_expert_validate", "deepr_research"])
    def test_paid_mcp_ceiling_is_the_remote_key_cost_estimate(self, tool_name):
        assert estimate_scoped_mcp_tool_cost(tool_name, {}) is None
        assert estimate_scoped_mcp_tool_cost(tool_name, {"budget": 0.5}) == 0.5
        assert estimate_scoped_mcp_tool_cost(tool_name, {"budget": float("nan")}) is None

    def test_metered_tool_without_estimate_fails_closed(self):
        context = ScopedMCPKeyContext("agent", ResearchMode.UNRESTRICTED, budget_limit_usd=1.0)
        allowlist = ToolAllowlist()
        allowlist.register_tool(
            "custom_metered_tool",
            ToolCategory.WRITE,
            metadata={REMOTE_METERED_SPEND_METADATA_KEY: True},
        )

        decision = authorize_scoped_mcp_budget(
            context,
            "custom_metered_tool",
            {},
            spent_usd=0.0,
            allowlist=allowlist,
        )

        assert not decision.allowed
        assert decision.error_code == "KEY_BUDGET_ESTIMATE_UNAVAILABLE"

    def test_non_free_default_mcp_tools_have_scoped_key_budget_estimates(self):
        registry = create_default_registry()
        metered_tools = sorted(tool.name for tool in registry.all_tools() if tool.cost_tier != "free")

        assert metered_tools
        for tool_name in metered_tools:
            assert requires_scoped_mcp_cost_estimate(tool_name), tool_name
            estimate = estimate_scoped_mcp_tool_cost(tool_name, {})
            if tool_name in {"deepr_expert_validate", "deepr_research"}:
                assert estimate is None, tool_name
            else:
                assert estimate is not None, tool_name

    def test_key_rate_limit_blocks_at_limit(self):
        context = ScopedMCPKeyContext("agent", ResearchMode.UNRESTRICTED, rate_limit_per_minute=2)

        allowed = authorize_scoped_mcp_rate_limit(context, 1)
        denied = authorize_scoped_mcp_rate_limit(context, 2, retry_after_seconds=17)

        assert allowed.allowed
        assert not denied.allowed
        assert denied.error_code == "KEY_RATE_LIMIT_EXCEEDED"
        assert denied.limit_per_minute == 2
        assert denied.calls_in_window == 2
        assert denied.retry_after_seconds == 17


class TestRemoteMCPAuditLog:
    @pytest.mark.parametrize("preparation", [None, False, {}, {"enabled": False}])
    def test_prepared_attempt_audit_never_retains_private_names_or_caller_ids(self, tmp_path, preparation):
        path = tmp_path / "remote.jsonl"
        log = RemoteMCPAuditLog(path)
        context = ScopedMCPKeyContext("agent", ResearchMode.UNRESTRICTED, ("PRIVATE_EXPERT",))
        log.record_tool_call(
            context,
            tool="deepr_consult_experts",
            arguments={
                "preparation": preparation,
                "question": "PRIVATE_QUESTION",
                "experts": ["PRIVATE_EXPERT"],
                "trace_id": "PRIVATE_TRACE",
                "job_id": "PRIVATE_JOB",
            },
            outcome="error",
            error_code="PRIVATE_ERROR",
        )
        raw = path.read_text()
        assert "PRIVATE_" not in raw
        event = log.read_recent()[0]
        assert event.trace_id == "" and event.expert_names == ()
        assert event.error_code == "PREPARATION_FAILED"

    def test_prepared_audit_accepts_only_separately_supplied_service_trace_id(self, tmp_path):
        log = RemoteMCPAuditLog(tmp_path / "remote.jsonl")
        context = ScopedMCPKeyContext("agent", ResearchMode.UNRESTRICTED)
        log.record_tool_call(
            context,
            tool="deepr_consult_experts",
            arguments={"preparation": {}, "trace_id": "consult_aaaaaaaaaaaa"},
            outcome="success",
            prepared_service_trace_id="consult_bbbbbbbbbbbb",
        )
        assert log.read_recent()[0].trace_id == "consult_bbbbbbbbbbbb"
        with pytest.raises(ValueError):
            log.record_tool_call(
                context,
                tool="deepr_consult_experts",
                arguments={"preparation": {}},
                outcome="success",
                prepared_service_trace_id="private-trace-prose",
            )

    def test_records_tool_call_without_storing_arguments(self, tmp_path):
        log = RemoteMCPAuditLog(tmp_path / "remote.jsonl")
        context = ScopedMCPKeyContext("agent", ResearchMode.UNRESTRICTED, ("alpha",))

        log.record_tool_call(
            context,
            tool="deepr_expert_handoff",
            arguments={"expert_name": "alpha", "trace_id": "trace-1", "_approved": True},
            outcome="success",
        )

        raw = (tmp_path / "remote.jsonl").read_text(encoding="utf-8")
        assert '"args_hash"' in raw
        assert "_approved" not in raw
        event = log.read_recent()[0]
        assert event.key_id == "agent"
        assert event.tool == "deepr_expert_handoff"
        assert event.trace_id == "trace-1"
        assert event.expert_names == ("alpha",)

    def test_totals_actual_cost_by_key(self, tmp_path):
        log = RemoteMCPAuditLog(tmp_path / "remote.jsonl")
        first = ScopedMCPKeyContext("first", ResearchMode.UNRESTRICTED)
        second = ScopedMCPKeyContext("second", ResearchMode.UNRESTRICTED)

        log.record_tool_call(first, tool="deepr_query_expert", arguments={}, outcome="success", cost_usd=0.10)
        log.record_tool_call(first, tool="deepr_query_expert", arguments={}, outcome="success", cost_usd=0.25)
        log.record_tool_call(second, tool="deepr_query_expert", arguments={}, outcome="success", cost_usd=9.00)

        assert log.total_cost_for_key("first") == 0.35
        assert log.total_cost_for_key("second") == 9.0

    def test_counts_recent_calls_by_key(self, tmp_path):
        log = RemoteMCPAuditLog(tmp_path / "remote.jsonl")
        now = datetime(2026, 6, 19, 12, 0, tzinfo=UTC)
        log.record(
            RemoteMCPAuditEvent(
                key_id="agent",
                mode=ResearchMode.UNRESTRICTED,
                tool="deepr_status",
                args_hash="a",
                outcome="success",
                timestamp=now - timedelta(seconds=30),
            )
        )
        log.record(
            RemoteMCPAuditEvent(
                key_id="agent",
                mode=ResearchMode.UNRESTRICTED,
                tool="deepr_status",
                args_hash="b",
                outcome="success",
                timestamp=now - timedelta(seconds=90),
            )
        )
        log.record(
            RemoteMCPAuditEvent(
                key_id="other",
                mode=ResearchMode.UNRESTRICTED,
                tool="deepr_status",
                args_hash="c",
                outcome="success",
                timestamp=now - timedelta(seconds=10),
            )
        )

        assert log.count_for_key_since("agent", now - timedelta(seconds=60)) == 1
        assert log.retry_after_seconds_for_key("agent", now=now, window_seconds=60) == 30

    def test_route_explain_scoped_key_constraints(self):
        context = ScopedMCPKeyContext("agent", ResearchMode.UNRESTRICTED, ("alpha", "beta"))

        missing = authorize_scoped_mcp_tool_call(context, "deepr_route_explain", {"query": "q"})
        assert not missing.allowed
        assert missing.error_code == "EXPERT_SCOPE_REQUIRED"

        constrained = constrain_scoped_mcp_expert_arguments(context, "deepr_route_explain", {"query": "q"})
        assert constrained["allowed_experts"] == ["alpha", "beta"]

        allowed = authorize_scoped_mcp_tool_call(context, "deepr_route_explain", constrained)
        assert allowed.allowed

        outside = authorize_scoped_mcp_tool_call(
            context,
            "deepr_route_explain",
            {"query": "q", "allowed_experts": ["gamma"]},
        )
        assert not outside.allowed
        assert outside.error_code == "EXPERT_SCOPE_DENIED"

    def test_scoped_key_prefix_and_coalesce_last_used(self, tmp_path):
        store = ScopedMCPKeyStore(tmp_path / "keys.json")
        secret, record = store.create_key("agent_1")

        assert secret.startswith(f"deepr_mcp_{record.key_id}_")

        # Authenticate first time updates last_used_at
        auth1 = store.authenticate(secret)
        assert auth1 is not None
        assert auth1.key_id == "agent_1"

        records1 = store.list_keys()
        first_used = records1[0].last_used_at
        assert first_used is not None

        # Immediate re-auth coalesces write (does not re-write)
        auth2 = store.authenticate(secret)
        assert auth2 is not None
        records2 = store.list_keys()
        assert records2[0].last_used_at == first_used

    def test_scoped_key_store_limit_enforced(self, tmp_path, monkeypatch):
        from deepr.mcp.security import scoped_keys

        monkeypatch.setattr(scoped_keys, "MAX_STORED_KEYS", 2)
        store = ScopedMCPKeyStore(tmp_path / "keys.json")
        store.create_key("key_1")
        store.create_key("key_2")

        with pytest.raises(ValueError, match="Maximum stored MCP keys limit reached"):
            store.create_key("key_3")

    def test_expert_allowlist_rejects_non_string_scalar_and_omitted_expert_on_expert_tools(self, tmp_path):
        import asyncio

        from deepr.experts.paths import canonical_expert_dir
        from deepr.experts.profile import ExpertProfile
        from deepr.experts.profile_store import ExpertStore
        from deepr.mcp.expert_knowledge_tools import get_expert_memory_status

        context = ScopedMCPKeyContext("agent", ResearchMode.UNRESTRICTED, ("alpha",))
        scalar_bypass = authorize_scoped_mcp_tool_call(
            context, "deepr_expert_memory_status", {"expert_name": 2026}
        )
        assert not scalar_bypass.allowed
        assert scalar_bypass.error_code == "EXPERT_SCOPE_REQUIRED"

        omitted_expert = authorize_scoped_mcp_tool_call(context, "deepr_expert_memory_status", {})
        assert not omitted_expert.allowed
        assert omitted_expert.error_code == "EXPERT_SCOPE_REQUIRED"

        store = ExpertStore(base_path=str(tmp_path / "custom_experts"))
        store.save(ExpertProfile(name="Alpha", vector_store_id="", domain="Testing", provider="local"))
        exp_dir = canonical_expert_dir("Alpha", base_path=store.base_path)
        (exp_dir / "beliefs").mkdir(parents=True, exist_ok=True)

        bad_arg = asyncio.run(get_expert_memory_status(store, expert_name=2026))  # type: ignore[arg-type]
        assert bad_arg["error_code"] == "INVALID_REQUEST"
        ok_status = asyncio.run(get_expert_memory_status(store, expert_name="Alpha"))
        assert ok_status["expert_name"] == "Alpha"
        assert ok_status["read_only"] is True
