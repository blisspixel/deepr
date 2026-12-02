"""
Tests for MCP Server JSON-RPC protocol handlers.

Validates the full JSON-RPC method dispatch including:
- initialize handshake
- tools/list and tools/call
- resources/list, resources/read, resources/subscribe, resources/unsubscribe
- prompts/list and prompts/get
- Structured error responses
- Legacy method name compatibility
"""

import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from deepr.mcp.server import (
    _LEGACY_METHOD_MAP,
    DeeprMCPServer,
    ToolError,
    _build_tools_list,
    _handle_initialize,
    _handle_prompts_get,
    _handle_prompts_list,
    _handle_resources_list,
    _handle_resources_read,
    _handle_resources_subscribe,
    _handle_resources_unsubscribe,
    _handle_tools_call,
    _handle_tools_list,
    _make_error,
)

# ------------------------------------------------------------------ #
# Fixtures
# ------------------------------------------------------------------ #


@pytest.fixture
def mock_server():
    """Create a DeeprMCPServer with mocked external dependencies."""
    with (
        patch("deepr.mcp.server.ExpertStore"),
        patch("deepr.mcp.server.load_config", return_value={}),
        patch("deepr.mcp.server.get_resource_handler") as mock_rh,
    ):
        # Set up a real-ish resource handler mock
        handler = MagicMock()
        handler.jobs = MagicMock()
        handler.jobs.list_jobs.return_value = []
        handler.jobs.get_state.return_value = None
        handler.list_resources.return_value = []
        handler.read_resource.return_value = MagicMock(
            success=True,
            data={"test": "data"},
            error=None,
        )
        handler.get_resource_uri_for_job.return_value = {
            "status": "deepr://campaigns/test/status",
            "plan": "deepr://campaigns/test/plan",
            "beliefs": "deepr://campaigns/test/beliefs",
        }
        mock_rh.return_value = handler

        server = DeeprMCPServer()
        yield server


# ------------------------------------------------------------------ #
# ToolError and _make_error
# ------------------------------------------------------------------ #


class TestToolError:
    """Test structured error dataclass."""

    def test_to_dict_minimal(self):
        err = ToolError(error_code="TEST", message="fail")
        d = err.to_dict()
        # The agent-classification envelope is always present (reliable
        # contract); retry_after/retry_hint/fallback stay optional.
        assert d == {
            "error_code": "TEST",
            "category": "internal",
            "retryable": False,
            "message": "fail",
        }

    def test_to_dict_full(self):
        err = ToolError(
            error_code="BUDGET_EXCEEDED",
            message="Over limit",
            retry_hint="Wait 1h",
            fallback_suggestion="Use cheaper model",
        )
        d = err.to_dict()
        assert d["error_code"] == "BUDGET_EXCEEDED"
        assert d["retry_hint"] == "Wait 1h"
        assert d["fallback_suggestion"] == "Use cheaper model"

    def test_envelope_always_present(self):
        d = ToolError(error_code="X", message="m").to_dict()
        assert d["category"] == "internal"
        assert d["retryable"] is False
        assert "retry_after" not in d  # only when known


class TestToolErrorCategory:
    """Playtest table: category names the cause instead of always saying internal."""

    @pytest.mark.parametrize(
        ("code", "category"),
        [
            ("EXPERT_NOT_FOUND", "not_found"),
            ("JOB_NOT_FOUND", "not_found"),
            ("TOOL_NOT_FOUND", "not_found"),
            ("BUDGET_EXCEEDED", "budget"),
            ("BUDGET_EXCEEDS_MAX", "budget"),
            ("KEY_BUDGET_EXCEEDED", "budget"),
            ("INVALID_BUDGET", "validation"),
            ("INVALID_PARAMS", "validation"),
            ("INVALID_TIMEOUT", "validation"),
            ("CONFIRMATION_REQUIRED", "confirmation"),
            ("TIMEOUT", "timeout"),
            ("TOOL_EXECUTION_FAILED", "internal"),
        ],
    )
    def test_make_tool_error_groups_the_playtest_codes(self, code: str, category: str) -> None:
        from deepr.mcp.tool_errors import make_tool_error

        assert make_tool_error(code, "detail")["category"] == category

    def test_explicit_category_is_kept(self) -> None:
        from deepr.mcp.tool_errors import make_tool_error

        assert make_tool_error("EXPERT_NOT_FOUND", "missing", category="internal")["category"] == "internal"
        assert make_tool_error("ABSORB_OVERLAP_LOCKED", "busy", category="conflict")["category"] == "conflict"

    def test_from_exception_reads_classification(self):
        from deepr.core.errors import ProviderRateLimitError

        err = ToolError.from_exception("RATE_LIMIT", ProviderRateLimitError("openai", retry_after=42))
        d = err.to_dict()
        assert d["category"] == "provider"
        assert d["retryable"] is True
        assert d["retry_after"] == 42

    def test_make_error_convenience(self):
        d = _make_error("CODE", "msg", retry_hint="try again")
        assert d["error_code"] == "CODE"
        assert d["message"] == "msg"
        assert d["retry_hint"] == "try again"
        assert d["category"] == "internal"
        assert d["retryable"] is False
        assert "fallback_suggestion" not in d

    def test_make_error_redacts_provider_keys(self):
        d = _make_error(
            "INTERNAL_ERROR",
            "Incorrect API key provided: sk-proj-abcdefghijklmnopqrstuvwxyz",
        )
        assert "sk-proj-" not in d["message"]
        assert "[REDACTED]" in d["message"]

    def test_make_error_with_classification(self):
        d = _make_error("RATE_LIMIT", "slow down", category="provider", retryable=True, retry_after=30)
        assert d["category"] == "provider"
        assert d["retryable"] is True
        assert d["retry_after"] == 30


# ------------------------------------------------------------------ #
# initialize
# ------------------------------------------------------------------ #


class TestInitialize:
    @pytest.mark.asyncio
    async def test_initialize_returns_capabilities(self, mock_server):
        result = await _handle_initialize(mock_server, {})

        # No requested version: answer with the latest legacy revision.
        assert result["protocolVersion"] == "2025-06-18"
        assert "tools" in result["capabilities"]
        assert "resources" in result["capabilities"]
        assert "prompts" in result["capabilities"]
        # logging was an over-claim (no logging/setLevel handler) and the
        # feature is deprecated in the 2026-07-28 revision.
        assert "logging" not in result["capabilities"]
        assert result["serverInfo"]["name"] == "deepr-research"

    @pytest.mark.asyncio
    async def test_initialize_echoes_supported_legacy_version(self, mock_server):
        result = await _handle_initialize(mock_server, {"protocolVersion": "2024-11-05"})
        assert result["protocolVersion"] == "2024-11-05"

    @pytest.mark.asyncio
    async def test_initialize_downgrades_unknown_version(self, mock_server):
        # initialize never negotiates the modern stateless revision.
        result = await _handle_initialize(mock_server, {"protocolVersion": "2026-07-28"})
        assert result["protocolVersion"] == "2025-06-18"

    @pytest.mark.asyncio
    async def test_initialize_resources_support_subscribe(self, mock_server):
        result = await _handle_initialize(mock_server, {})
        assert result["capabilities"]["resources"]["subscribe"] is True


# ------------------------------------------------------------------ #
# tools/list
# ------------------------------------------------------------------ #


class TestToolsList:
    @pytest.mark.asyncio
    async def test_tools_list_gateway_mode(self, mock_server):
        """Default: only return gateway tool for context efficiency."""
        result = await _handle_tools_list(mock_server, {})
        assert "tools" in result
        # Gateway mode returns a small set
        assert len(result["tools"]) >= 1

    @pytest.mark.asyncio
    async def test_tools_list_full_mode(self, mock_server):
        """When _fullList is set, return all tools."""
        result = await _handle_tools_list(mock_server, {"_fullList": True})
        assert "tools" in result
        # Full mode should return more tools than gateway mode
        gateway_result = await _handle_tools_list(mock_server, {})
        assert len(result["tools"]) >= len(gateway_result["tools"])


# ------------------------------------------------------------------ #
# tools/call
# ------------------------------------------------------------------ #


class TestToolsCall:
    @pytest.mark.asyncio
    async def test_call_unknown_tool(self, mock_server):
        result = await _handle_tools_call(
            mock_server,
            {"name": "nonexistent_tool", "arguments": {"_approved": True}},
        )
        assert result["isError"] is True
        data = json.loads(result["content"][0]["text"])
        assert data["error_code"] == "TOOL_NOT_FOUND"

    @pytest.mark.asyncio
    async def test_call_unknown_tool_is_not_found_before_confirmation(self, mock_server):
        result = await _handle_tools_call(mock_server, {"name": "nonexistent_tool", "arguments": {}})
        assert result["isError"] is True
        data = json.loads(result["content"][0]["text"])
        assert data["error_code"] == "TOOL_NOT_FOUND"

    @pytest.mark.asyncio
    async def test_call_deepr_status(self, mock_server):
        result = await _handle_tools_call(mock_server, {"name": "deepr_status", "arguments": {}})
        assert result["isError"] is False
        data = json.loads(result["content"][0]["text"])
        assert data["status"] == "healthy"
        assert data["cost_summary"]["accounting_status"] == "known"
        assert "version" in data

    @pytest.mark.asyncio
    async def test_mcp_tool_call_cannot_use_local_spend_wallet(self, mock_server):
        from deepr.core.cost_caps import resolve_spend_caps
        from deepr.core.spend_wallet import create_wallet, save_wallet
        from deepr.observability.cost_ledger import current_cost_state_id

        save_wallet(
            create_wallet(
                amount_usd=0.5,
                cost_state_id=current_cost_state_id(),
                settled_cost_baseline_usd=0.0,
            )
        )
        assert resolve_spend_caps()["monthly"] == 0.5

        async def status_during_mcp_call():
            return {"monthly_cap": resolve_spend_caps()["monthly"]}

        mock_server.deepr_status = status_during_mcp_call
        result = await _handle_tools_call(mock_server, {"name": "deepr_status", "arguments": {}})

        assert result["isError"] is False
        assert json.loads(result["content"][0]["text"])["monthly_cap"] == 5.0

    @pytest.mark.asyncio
    async def test_deepr_status_marks_unknown_money_state_degraded(self, mock_server):
        with patch(
            "deepr.experts.research_reservation_store.ResearchReservationStore.exposure_snapshot",
            side_effect=RuntimeError("unreadable"),
        ):
            data = await mock_server.deepr_status()

        assert data["status"] == "degraded"
        assert data["cost_summary"]["accounting_status"] == "unknown"
        assert data["cost_summary"]["daily_settled"] == "UNKNOWN"
        assert data["cost_summary"]["monthly_settled"] == "UNKNOWN"
        assert data["cost_summary"]["paid_api_blocked"] is True
        assert data["cost_summary"]["monthly_remaining"] == 0.0

    @pytest.mark.asyncio
    async def test_call_deepr_tool_search(self, mock_server):
        result = await _handle_tools_call(
            mock_server,
            {"name": "deepr_tool_search", "arguments": {"query": "research"}},
        )
        assert result["isError"] is False

    @pytest.mark.asyncio
    async def test_empty_tool_search_is_an_error_envelope(self, mock_server):
        for arguments in ({"query": ""}, {}, {"query": "   "}):
            result = await _handle_tools_call(
                mock_server,
                {"name": "deepr_tool_search", "arguments": arguments},
            )
            assert result["isError"] is True
            data = json.loads(result["content"][0]["text"])
            assert data["error_code"] == "INVALID_PARAMS"
            assert data["category"] == "validation"
            assert data["message"] == "Query cannot be empty"
            assert "tools" not in data
            assert result["structuredContent"]["error_code"] == "INVALID_PARAMS"

    @pytest.mark.parametrize("limit", [0, -5, 11, True, "lots", 3.5, None])
    @pytest.mark.asyncio
    async def test_tool_search_rejects_invalid_limit(self, mock_server, limit):
        result = await _handle_tools_call(
            mock_server, {"name": "deepr_tool_search", "arguments": {"query": "research", "limit": limit}}
        )
        assert result["isError"]
        error = result["structuredContent"]
        assert error["error_code"] == "INVALID_PARAMS"
        assert "limit" in error["message"] and "1" in error["message"] and "10" in error["message"]

    @pytest.mark.asyncio
    async def test_install_skill_missing_expert_is_an_error_envelope(self, mock_server):
        from deepr.mcp.request_context import trusted_stdio_request

        with (
            trusted_stdio_request(),
            patch.dict("os.environ", {"DEEPR_MCP_AUTO_APPROVE": "1"}),
            patch("deepr.mcp.server.ExpertStore") as store_cls,
        ):
            store_cls.return_value.load.return_value = None
            result = await _handle_tools_call(
                mock_server,
                {
                    "name": "deepr_install_skill",
                    "arguments": {"expert_name": "Nobody", "skill_name": "x", "_approved": True},
                },
            )
        assert result["isError"] is True
        data = json.loads(result["content"][0]["text"])
        assert data["error_code"] == "EXPERT_NOT_FOUND"
        assert data["category"] == "not_found"
        assert data["message"] == "Expert not found: Nobody"
        assert "error" not in data

    @pytest.mark.asyncio
    async def test_call_deepr_cancel_nonexistent(self, mock_server):
        from deepr.mcp.request_context import trusted_stdio_request

        with trusted_stdio_request(), patch.dict("os.environ", {"DEEPR_MCP_AUTO_APPROVE": "1"}):
            result = await _handle_tools_call(
                mock_server,
                {"name": "deepr_cancel_job", "arguments": {"job_id": "fake"}},
            )
        data = json.loads(result["content"][0]["text"])
        assert data["error_code"] == "JOB_NOT_FOUND"
        assert result["isError"] is True

    @pytest.mark.asyncio
    async def test_call_deepr_check_status_not_found(self, mock_server):
        result = await _handle_tools_call(
            mock_server,
            {"name": "deepr_check_status", "arguments": {"job_id": "missing"}},
        )
        data = json.loads(result["content"][0]["text"])
        assert data["error_code"] == "JOB_NOT_FOUND"

    @pytest.mark.asyncio
    async def test_call_deepr_list_experts(self, mock_server):
        mock_server.store.list_all.return_value = [
            SimpleNamespace(
                name="test",
                domain="test",
                description="test",
                total_documents=0,
                activity_tracker=SimpleNamespace(conversations=0),
            )
        ]
        result = await _handle_tools_call(mock_server, {"name": "deepr_list_experts", "arguments": {}})
        assert result["isError"] is False
        data = json.loads(result["content"][0]["text"])
        assert isinstance(data, list)
        assert data[0]["name"] == "test"
        assert result["structuredContent"] == {"items": data}

    @pytest.mark.asyncio
    async def test_list_experts_failure_is_an_error_envelope(self, mock_server):
        mock_server.store.list_all.side_effect = OSError("disk gone")
        result = await _handle_tools_call(mock_server, {"name": "deepr_list_experts", "arguments": {}})
        assert result["isError"] is True
        assert result["structuredContent"]["error_code"] == "EXPERT_LIST_FAILED"

    @pytest.mark.asyncio
    async def test_call_tool_result_format(self, mock_server):
        """All tool results should follow the MCP content format."""
        result = await _handle_tools_call(mock_server, {"name": "deepr_status", "arguments": {}})
        assert "content" in result
        assert isinstance(result["content"], list)
        assert result["content"][0]["type"] == "text"
        # Text should be valid JSON
        parsed = json.loads(result["content"][0]["text"])
        assert result["structuredContent"] == parsed


# ------------------------------------------------------------------ #
# resources/list and resources/read
# ------------------------------------------------------------------ #


class TestResources:
    @pytest.mark.asyncio
    async def test_resources_list(self, mock_server):
        mock_server.resource_handler.list_resources.return_value = [
            "deepr://campaigns/j1/status",
            "deepr://experts/e1/profile",
        ]
        result = await _handle_resources_list(mock_server, {})
        assert "resources" in result
        assert len(result["resources"]) == 2
        assert result["resources"][0]["uri"] == "deepr://campaigns/j1/status"

    @pytest.mark.asyncio
    async def test_resources_read_success(self, mock_server):
        result = await _handle_resources_read(mock_server, {"uri": "deepr://campaigns/test/status"})
        assert "contents" in result
        assert result["contents"][0]["uri"] == "deepr://campaigns/test/status"
        # Data should be JSON string
        json.loads(result["contents"][0]["text"])

    @pytest.mark.asyncio
    async def test_resources_read_failure(self, mock_server):
        mock_server.resource_handler.read_resource.return_value = MagicMock(success=False, data=None, error="Not found")
        result = await _handle_resources_read(mock_server, {"uri": "deepr://campaigns/fake/status"})
        text = json.loads(result["contents"][0]["text"])
        assert "error" in text


# ------------------------------------------------------------------ #
# resources/subscribe and resources/unsubscribe
# ------------------------------------------------------------------ #


class TestSubscriptions:
    @pytest.mark.asyncio
    async def test_resources_subscribe(self, mock_server):
        mock_server.resource_handler.handle_subscribe = AsyncMock(
            return_value={"subscription_id": "sub_1", "uri": "deepr://campaigns/t/status"}
        )
        result = await _handle_resources_subscribe(mock_server, {"uri": "deepr://campaigns/t/status"})
        assert result["subscription_id"] == "sub_1"

    @pytest.mark.asyncio
    async def test_resources_unsubscribe(self, mock_server):
        mock_server.resource_handler.handle_unsubscribe = AsyncMock(
            return_value={"success": True, "subscription_id": "sub_1"}
        )
        result = await _handle_resources_unsubscribe(mock_server, {"subscription_id": "sub_1"})
        assert result["success"] is True


# ------------------------------------------------------------------ #
# prompts/list and prompts/get
# ------------------------------------------------------------------ #


class TestPrompts:
    @pytest.mark.asyncio
    async def test_prompts_list(self, mock_server):
        result = await _handle_prompts_list(mock_server, {})
        assert "prompts" in result
        assert isinstance(result["prompts"], list)

    @pytest.mark.asyncio
    async def test_prompts_get_valid(self, mock_server):
        # Get available prompts first
        list_result = await _handle_prompts_list(mock_server, {})
        if list_result["prompts"]:
            name = list_result["prompts"][0]["name"]
            # Build args from required arguments
            args = {}
            for arg in list_result["prompts"][0].get("arguments", []):
                if arg.get("required"):
                    args[arg["name"]] = "test_value"

            result = await _handle_prompts_get(mock_server, {"name": name, "arguments": args})
            assert "description" in result or "error" in result

    @pytest.mark.asyncio
    async def test_prompts_get_nonexistent(self, mock_server):
        result = await _handle_prompts_get(mock_server, {"name": "nonexistent_prompt", "arguments": {}})
        assert "error" in result


# ------------------------------------------------------------------ #
# Legacy method mapping
# ------------------------------------------------------------------ #


class TestLegacyMethods:
    def test_legacy_map_exists(self):
        assert "list_experts" in _LEGACY_METHOD_MAP
        assert "get_expert_info" in _LEGACY_METHOD_MAP
        assert "query_expert" in _LEGACY_METHOD_MAP

    def test_legacy_map_targets_valid_tools(self):
        valid_tools = {
            "deepr_list_experts",
            "deepr_get_expert_info",
            "deepr_query_expert",
            "deepr_expert_manifest",
            "deepr_expert_validate",
            "deepr_rank_gaps",
            "deepr_expert_health_check",
            "deepr_expert_loop_status",
            "deepr_expert_absorb",
            "deepr_route_gaps",
            "deepr_reflect",
            "deepr_what_changed",
            "deepr_contested",
            "deepr_explain_belief",
            "deepr_temporal_edges",
        }
        for legacy, new in _LEGACY_METHOD_MAP.items():
            assert new in valid_tools, f"Legacy '{legacy}' maps to unknown tool '{new}'"


# ------------------------------------------------------------------ #
# _build_tools_list
# ------------------------------------------------------------------ #


class TestBuildToolsList:
    def test_gateway_mode_returns_gateway(self, mock_server):
        tools = _build_tools_list(mock_server, use_gateway=True)
        assert len(tools) >= 1

    def test_full_mode_returns_all(self, mock_server):
        tools = _build_tools_list(mock_server, use_gateway=False)
        names = [t.get("name", "") for t in tools]
        assert "deepr_status" in names or len(tools) >= 3

    def test_consult_tool_advertises_output_schema(self, mock_server):
        tools = _build_tools_list(mock_server, use_gateway=False)
        consult = next(tool for tool in tools if tool.get("name") == "deepr_consult_experts")
        assert consult["outputSchema"]["properties"]["schema_version"]["const"] == "deepr-consult-v1"
