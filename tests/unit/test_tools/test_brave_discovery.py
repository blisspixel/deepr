"""Offline verification tests for #470 Brave URL discovery design & mock contract."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import pytest

from deepr.backends.fresh_context import FreshContextConfig
from deepr.mcp.security.tool_allowlist import ToolAllowlist
from deepr.tools.base import ToolResult
from deepr.tools.brave_discovery import (
    BRAVE_FIXED_ENDPOINT,
    LIVE_BRAVE_DISCOVERY_ENABLED,
    MAX_RESPONSE_BYTES,
    BraveDiscoveryError,
    BraveDiscoveryExecutor,
    BravePlanAttestation,
    BraveTransportRequest,
    BraveTransportResponse,
    create_brave_discovery_preview,
    format_preview_text,
)
from deepr.tools.web_search import WebSearchTool

_TEST_CREDENTIAL = "BSA" + "00000000aaaa"


def _valid_attestation(**overrides: object) -> BravePlanAttestation:
    base = BravePlanAttestation(
        plan_name="prepaid-web-search-v1",
        unit_price_usd_per_request=0.005,
        verified_prepaid_remaining_usd=2.50,
        hard_spend_ceiling_usd=5.0,
        auto_reload_enabled=False,
        terms_attested=True,
        attested_at="2026-12-25T12:00:00+00:00",
    )
    return replace(base, **overrides)  # type: ignore[arg-type]


class _MockTransport:
    def __init__(self, handler) -> None:
        self._handler = handler
        self.calls: list[BraveTransportRequest] = []

    async def send(self, request: BraveTransportRequest) -> BraveTransportResponse:
        self.calls.append(request)
        return await self._handler(request, len(self.calls))


def _ok_body(urls: list[str], *, charged_usd: float = 0.005) -> bytes:
    payload = {
        "billing": {"charged_usd": charged_usd, "charge_source": "brave_prepaid_credit"},
        "web": {
            "results": [
                {
                    "url": url,
                    "title": f"PRIVATE_TITLE_{idx}",
                    "description": f"PRIVATE_SNIPPET_NEVER_PERSIST_{idx}",
                }
                for idx, url in enumerate(urls)
            ]
        },
    }
    return json.dumps(payload).encode("utf-8")


@pytest.mark.asyncio
async def test_default_duckduckgo_untouched_and_env_key_inert(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BRAVE_API_KEY", _TEST_CREDENTIAL)
    assert LIVE_BRAVE_DISCOVERY_ENABLED is False

    auto_tool = WebSearchTool(backend="auto")
    with patch.object(
        auto_tool,
        "_search_duckduckgo",
        return_value=ToolResult(
            success=True, data=[{"url": "https://docs.python.org"}], metadata={"backend": "duckduckgo"}
        ),
    ) as ddg:
        res = await auto_tool.execute(query="python spec", num_results=1)
    assert res.success is True
    assert res.metadata["backend"] == "duckduckgo"
    ddg.assert_awaited_once_with("python spec", 1)

    brave_tool = WebSearchTool(backend="brave", brave_api_key=_TEST_CREDENTIAL)
    blocked = await brave_tool.execute(query="python spec", num_results=1)
    assert blocked.success is False
    assert _TEST_CREDENTIAL not in (blocked.error or "")

    assert all("brave" not in name.lower() for name in ToolAllowlist.DEFAULT_TOOLS)
    cfg = FreshContextConfig()
    assert cfg.max_search_queries >= 1


@pytest.mark.asyncio
async def test_live_dispatch_refused_even_when_env_key_and_confirmation_present(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("BRAVE_API_KEY", _TEST_CREDENTIAL)
    att = _valid_attestation()
    preview = create_brave_discovery_preview(
        query="public spec",
        api_key=_TEST_CREDENTIAL,
        attestation=att,
        max_requests=1,
        operator_reviewed_public_query=True,
    )
    assert _TEST_CREDENTIAL not in json.dumps(preview.to_dict())
    text = format_preview_text(preview)
    assert _TEST_CREDENTIAL not in text
    assert preview.credential_fingerprint in text

    executor = BraveDiscoveryExecutor(tmp_path)
    with pytest.raises(BraveDiscoveryError) as exc_info:
        await executor.execute(
            preview=preview,
            query="public spec",
            api_key=_TEST_CREDENTIAL,
            attestation=att,
            operator_confirmed=True,
            transport=None,
            allow_mock_transport=False,
        )
    assert exc_info.value.code == "live_execution_disabled"
    assert _TEST_CREDENTIAL not in str(exc_info.value)


@pytest.mark.parametrize(
    ("bad_kwargs", "expected_code"),
    [
        ({"api_key": None}, "missing_credential"),
        ({"api_key": "   "}, "missing_credential"),
        ({"max_requests": 0}, "invalid_request_cap"),
        ({"max_requests": -1}, "invalid_request_cap"),
        ({"max_requests": 1.5}, "invalid_request_cap"),
        ({"max_requests": True}, "invalid_request_cap"),
        ({"max_requests": 6}, "invalid_request_cap"),
        ({"operator_reviewed_public_query": False}, "unreviewed_query"),
        ({"endpoint": "https://evil.example/brave"}, "endpoint_mismatch"),
        ({"attestation": _valid_attestation(hard_spend_ceiling_usd=0.0)}, "zero_spend_authority"),
        ({"attestation": _valid_attestation(hard_spend_ceiling_usd=5.01)}, "ceiling_exceeds_hard_stop"),
        ({"attestation": _valid_attestation(verified_prepaid_remaining_usd=0.001)}, "insufficient_prepaid_credit"),
        ({"attestation": _valid_attestation(unit_price_usd_per_request=0.0)}, "unknown_unit_price"),
        ({"attestation": _valid_attestation(unit_price_usd_per_request=-0.01)}, "unknown_unit_price"),
        ({"attestation": _valid_attestation(auto_reload_enabled=True)}, "auto_reload_enabled"),
        ({"attestation": _valid_attestation(terms_attested=False)}, "terms_not_attested"),
    ],
)
def test_pre_dispatch_refusals_on_preview(bad_kwargs: dict[str, object], expected_code: str) -> None:
    params: dict[str, object] = {
        "query": "public spec",
        "api_key": _TEST_CREDENTIAL,
        "attestation": _valid_attestation(),
        "max_requests": 1,
        "operator_reviewed_public_query": True,
    }
    params.update(bad_kwargs)
    with pytest.raises(BraveDiscoveryError) as exc_info:
        create_brave_discovery_preview(**params)  # type: ignore[arg-type]
    assert exc_info.value.code == expected_code
    assert _TEST_CREDENTIAL not in str(exc_info.value)


@pytest.mark.asyncio
async def test_execute_refuses_proxy_expiry_replay_mismatch_and_confirmation_without_sending(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)
    att = _valid_attestation()
    preview = create_brave_discovery_preview(
        query="public spec",
        api_key=_TEST_CREDENTIAL,
        attestation=att,
        max_requests=1,
        operator_reviewed_public_query=True,
        now=now,
    )
    executor = BraveDiscoveryExecutor(tmp_path)

    async def _ok(_req: BraveTransportRequest, _idx: int) -> BraveTransportResponse:
        return BraveTransportResponse(200, BRAVE_FIXED_ENDPOINT, _ok_body(["https://spec.example/1"]))

    transport = _MockTransport(_ok)

    # Proxy configured refuses before send
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:8888")
    with pytest.raises(BraveDiscoveryError) as proxy_err:
        await executor.execute(
            preview=preview,
            query="public spec",
            api_key=_TEST_CREDENTIAL,
            attestation=att,
            operator_confirmed=True,
            transport=transport,
            allow_mock_transport=True,
            now=now,
        )
    assert proxy_err.value.code == "proxy_or_transport_blocked"
    monkeypatch.delenv("HTTPS_PROXY")

    # Missing confirmation refuses
    with pytest.raises(BraveDiscoveryError) as conf_err:
        await executor.execute(
            preview=preview,
            query="public spec",
            api_key=_TEST_CREDENTIAL,
            attestation=att,
            operator_confirmed=False,
            transport=transport,
            allow_mock_transport=True,
            now=now,
        )
    assert conf_err.value.code == "confirmation_required"

    # Expired preview refuses
    with pytest.raises(BraveDiscoveryError) as exp_err:
        await executor.execute(
            preview=preview,
            query="public spec",
            api_key=_TEST_CREDENTIAL,
            attestation=att,
            operator_confirmed=True,
            transport=transport,
            allow_mock_transport=True,
            now=now + timedelta(seconds=901),
        )
    assert exp_err.value.code == "preview_expired"

    # Mismatched key / query refuse
    with pytest.raises(BraveDiscoveryError) as key_err:
        await executor.execute(
            preview=preview,
            query="public spec",
            api_key="BSA" + "00000000bbbb",
            attestation=att,
            operator_confirmed=True,
            transport=transport,
            allow_mock_transport=True,
            now=now,
        )
    assert key_err.value.code == "credential_mismatch"

    with pytest.raises(BraveDiscoveryError) as q_err:
        await executor.execute(
            preview=preview,
            query="different query",
            api_key=_TEST_CREDENTIAL,
            attestation=att,
            operator_confirmed=True,
            transport=transport,
            allow_mock_transport=True,
            now=now,
        )
    assert q_err.value.code == "query_mismatch"
    assert len(transport.calls) == 0

    # Consume once cleanly
    result = await executor.execute(
        preview=preview,
        query="public spec",
        api_key=_TEST_CREDENTIAL,
        attestation=att,
        operator_confirmed=True,
        transport=transport,
        allow_mock_transport=True,
        now=now,
    )
    assert result.persisted is False
    assert result.urls == ("https://spec.example/1",)
    assert len(transport.calls) == 1

    # Replay / repeated grant with same preview fails before send
    with pytest.raises(BraveDiscoveryError) as replay_err:
        await executor.execute(
            preview=preview,
            query="public spec",
            api_key=_TEST_CREDENTIAL,
            attestation=att,
            operator_confirmed=True,
            transport=transport,
            allow_mock_transport=True,
            now=now,
        )
    assert replay_err.value.code == "preview_already_consumed"
    assert len(transport.calls) == 1


@pytest.mark.asyncio
async def test_transient_urls_only_zero_disk_persistence_and_attempt_cap(tmp_path: Path) -> None:
    att = _valid_attestation()
    preview = create_brave_discovery_preview(
        query="ephemeral lookup",
        api_key=_TEST_CREDENTIAL,
        attestation=att,
        max_requests=2,
        operator_reviewed_public_query=True,
    )
    executor = BraveDiscoveryExecutor(tmp_path)

    async def _two_pages(_req: BraveTransportRequest, call_no: int) -> BraveTransportResponse:
        if call_no == 1:
            return BraveTransportResponse(200, BRAVE_FIXED_ENDPOINT, _ok_body([], charged_usd=0.005))
        return BraveTransportResponse(
            200,
            BRAVE_FIXED_ENDPOINT,
            _ok_body(["https://publisher.example/article", "javascript:alert(1)"], charged_usd=0.005),
        )

    transport = _MockTransport(_two_pages)
    res = await executor.execute(
        preview=preview,
        query="ephemeral lookup",
        api_key=_TEST_CREDENTIAL,
        attestation=att,
        operator_confirmed=True,
        transport=transport,
        allow_mock_transport=True,
        pages=2,
    )
    assert res.urls == ("https://publisher.example/article",)
    assert res.receipt.attempts_dispatched == 2
    assert res.receipt.settled_usd == pytest.approx(0.01)
    assert res.persisted is False

    # Zero search snippets, titles, queries, URLs, or credentials stored on disk
    disk_text = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in tmp_path.rglob("*") if p.is_file())
    assert "PRIVATE_SNIPPET_NEVER_PERSIST" not in disk_text
    assert "PRIVATE_TITLE" not in disk_text
    assert "ephemeral lookup" not in disk_text
    assert "https://publisher.example/article" not in disk_text
    assert _TEST_CREDENTIAL not in disk_text


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status_code", "headers", "body", "expected_status", "expected_code"),
    [
        (401, {}, json.dumps({"billing": {"charged_usd": 0.0}}).encode(), "failed_settled", "http_error_401"),
        (403, {}, json.dumps({"billing": {"charged_usd": 0.0}}).encode(), "failed_settled", "http_error_403"),
        (
            429,
            {"Retry-After": "1"},
            json.dumps({"billing": {"charged_usd": 0.005}}).encode(),
            "failed_settled",
            "http_error_429",
        ),
        (503, {}, b'{"error":"down"}', "frozen_unsettled", "http_error_503"),
        (
            200,
            {},
            json.dumps({"web": {"results": [{"url": "https://a.example"}]}}).encode(),
            "frozen_unsettled",
            "missing_billing_fields",
        ),
        (200, {}, b"{not-json", "frozen_unsettled", "malformed_response_body"),
        (200, {}, b"x" * (MAX_RESPONSE_BYTES + 1), "frozen_unsettled", "oversized_response"),
    ],
)
async def test_mock_http_error_malformed_oversize_and_no_retry(
    tmp_path: Path,
    status_code: int,
    headers: dict[str, str],
    body: bytes,
    expected_status: str,
    expected_code: str,
) -> None:
    att = _valid_attestation()
    preview = create_brave_discovery_preview(
        query="status probe",
        api_key=_TEST_CREDENTIAL,
        attestation=att,
        max_requests=3,
        operator_reviewed_public_query=True,
    )
    executor = BraveDiscoveryExecutor(tmp_path)

    async def _respond(_req: BraveTransportRequest, _idx: int) -> BraveTransportResponse:
        return BraveTransportResponse(
            status_code=status_code, final_url=BRAVE_FIXED_ENDPOINT, body=body, headers=headers
        )

    transport = _MockTransport(_respond)
    with pytest.raises(BraveDiscoveryError) as exc_info:
        await executor.execute(
            preview=preview,
            query="status probe",
            api_key=_TEST_CREDENTIAL,
            attestation=att,
            operator_confirmed=True,
            transport=transport,
            allow_mock_transport=True,
            pages=3,
        )
    assert exc_info.value.code == expected_code
    assert len(transport.calls) == 1  # Zero automatic retries even on 429 Retry-After
    assert exc_info.value.receipt is not None
    assert exc_info.value.receipt.status == expected_status
    assert exc_info.value.receipt.attempts_dispatched == 1


@pytest.mark.asyncio
async def test_redirect_timeout_exception_cancel_freeze_and_reconciliation(tmp_path: Path) -> None:
    att = _valid_attestation()
    executor = BraveDiscoveryExecutor(tmp_path)

    # 1. Redirect to alternate endpoint freezes reservation
    p1 = create_brave_discovery_preview(
        query="q1", api_key=_TEST_CREDENTIAL, attestation=att, max_requests=1, operator_reviewed_public_query=True
    )

    async def _redir(_req: BraveTransportRequest, _idx: int) -> BraveTransportResponse:
        return BraveTransportResponse(302, "https://other.example/steal", b"{}")

    with pytest.raises(BraveDiscoveryError) as redir_err:
        await executor.execute(
            preview=p1,
            query="q1",
            api_key=_TEST_CREDENTIAL,
            attestation=att,
            operator_confirmed=True,
            transport=_MockTransport(_redir),
            allow_mock_transport=True,
        )
    assert redir_err.value.code == "redirect_blocked"
    assert redir_err.value.receipt is not None and redir_err.value.receipt.status == "frozen_unsettled"

    # Subsequent execution is blocked while frozen
    p2 = create_brave_discovery_preview(
        query="q2", api_key=_TEST_CREDENTIAL, attestation=att, max_requests=1, operator_reviewed_public_query=True
    )
    with pytest.raises(BraveDiscoveryError) as frozen_err:
        await executor.execute(
            preview=p2,
            query="q2",
            api_key=_TEST_CREDENTIAL,
            attestation=att,
            operator_confirmed=True,
            transport=_MockTransport(_redir),
            allow_mock_transport=True,
        )
    assert frozen_err.value.code == "frozen_unsettled_reservation"

    # Explicit reconciliation unblocks
    executor.reconcile_frozen_reservation(
        redir_err.value.receipt.reservation_id, settled_usd=0.0, operator_note="Confirmed 0 charge on redirect"
    )

    # 2. Timeout after dispatch freezes and reconciles
    async def _timeout(_req: BraveTransportRequest, _idx: int) -> BraveTransportResponse:
        raise TimeoutError("socket timed out")

    with pytest.raises(BraveDiscoveryError) as to_err:
        await executor.execute(
            preview=p2,
            query="q2",
            api_key=_TEST_CREDENTIAL,
            attestation=att,
            operator_confirmed=True,
            transport=_MockTransport(_timeout),
            allow_mock_transport=True,
        )
    assert to_err.value.code == "timeout_after_dispatch"
    assert to_err.value.receipt is not None
    executor.reconcile_frozen_reservation(to_err.value.receipt.reservation_id, settled_usd=0.005)

    # 3. Exception containing credential wraps and redacts credential everywhere
    p3 = create_brave_discovery_preview(
        query="q3", api_key=_TEST_CREDENTIAL, attestation=att, max_requests=1, operator_reviewed_public_query=True
    )

    async def _leaky_error(_req: BraveTransportRequest, _idx: int) -> BraveTransportResponse:
        raise RuntimeError(f"upstream failed with X-Subscription-Token={_TEST_CREDENTIAL}")

    with pytest.raises(BraveDiscoveryError) as wrap_err:
        await executor.execute(
            preview=p3,
            query="q3",
            api_key=_TEST_CREDENTIAL,
            attestation=att,
            operator_confirmed=True,
            transport=_MockTransport(_leaky_error),
            allow_mock_transport=True,
        )
    assert wrap_err.value.code == "transport_error"
    assert _TEST_CREDENTIAL not in str(wrap_err.value)
    assert wrap_err.value.receipt is not None
    assert _TEST_CREDENTIAL not in wrap_err.value.receipt.reason
    executor.reconcile_frozen_reservation(wrap_err.value.receipt.reservation_id, settled_usd=0.0)

    # 4. Canceled async task freezes reservation cleanly
    p4 = create_brave_discovery_preview(
        query="q4", api_key=_TEST_CREDENTIAL, attestation=att, max_requests=1, operator_reviewed_public_query=True
    )

    async def _cancel(_req: BraveTransportRequest, _idx: int) -> BraveTransportResponse:
        raise asyncio.CancelledError

    with pytest.raises(asyncio.CancelledError):
        await executor.execute(
            preview=p4,
            query="q4",
            api_key=_TEST_CREDENTIAL,
            attestation=att,
            operator_confirmed=True,
            transport=_MockTransport(_cancel),
            allow_mock_transport=True,
        )

    # Confirm next dispatch refuses because cancellation froze state
    p5 = create_brave_discovery_preview(
        query="q5", api_key=_TEST_CREDENTIAL, attestation=att, max_requests=1, operator_reviewed_public_query=True
    )
    with pytest.raises(BraveDiscoveryError) as after_cancel_err:
        await executor.execute(
            preview=p5,
            query="q5",
            api_key=_TEST_CREDENTIAL,
            attestation=att,
            operator_confirmed=True,
            transport=_MockTransport(_redir),
            allow_mock_transport=True,
        )
    assert after_cancel_err.value.code == "frozen_unsettled_reservation"


@pytest.mark.asyncio
async def test_concurrent_execution_limit_blocks_parallel_attempt(tmp_path: Path) -> None:
    att = _valid_attestation()
    executor = BraveDiscoveryExecutor(tmp_path)
    entered = asyncio.Event()
    release = asyncio.Event()

    async def _slow(_req: BraveTransportRequest, _idx: int) -> BraveTransportResponse:
        entered.set()
        await release.wait()
        return BraveTransportResponse(200, BRAVE_FIXED_ENDPOINT, _ok_body(["https://spec.example/slow"]))

    p1 = create_brave_discovery_preview(
        query="c1", api_key=_TEST_CREDENTIAL, attestation=att, max_requests=1, operator_reviewed_public_query=True
    )
    p2 = create_brave_discovery_preview(
        query="c2", api_key=_TEST_CREDENTIAL, attestation=att, max_requests=1, operator_reviewed_public_query=True
    )
    t1 = _MockTransport(_slow)
    t2 = _MockTransport(_slow)

    task1 = asyncio.create_task(
        executor.execute(
            preview=p1,
            query="c1",
            api_key=_TEST_CREDENTIAL,
            attestation=att,
            operator_confirmed=True,
            transport=t1,
            allow_mock_transport=True,
        )
    )
    await entered.wait()
    with pytest.raises(BraveDiscoveryError) as conc_err:
        await executor.execute(
            preview=p2,
            query="c2",
            api_key=_TEST_CREDENTIAL,
            attestation=att,
            operator_confirmed=True,
            transport=t2,
            allow_mock_transport=True,
        )
    assert conc_err.value.code == "concurrent_limit_exceeded"
    assert len(t2.calls) == 0

    release.set()
    res1 = await task1
    assert res1.urls == ("https://spec.example/slow",)


@pytest.mark.asyncio
async def test_brave_crash_recovery_cumulative_ceiling_preview_integrity_and_bearer_redaction(tmp_path: Path) -> None:
    from deepr.tools.brave_discovery import redact_credential

    # 1. Authorization: Bearer <token> scrubs both scheme and secret
    scrubbed = redact_credential(f"Header Authorization: Bearer {_TEST_CREDENTIAL} failed")
    assert _TEST_CREDENTIAL not in scrubbed

    att = _valid_attestation(hard_spend_ceiling_usd=0.01, unit_price_usd_per_request=0.005)
    executor = BraveDiscoveryExecutor(tmp_path)

    # 2. Tampered preview_id / unreviewed_query / naive expires_at are refused in execute()
    valid_preview = create_brave_discovery_preview(
        query="q1", api_key=_TEST_CREDENTIAL, attestation=att, max_requests=1, operator_reviewed_public_query=True
    )

    async def _ok(_req: BraveTransportRequest, _idx: int) -> BraveTransportResponse:
        return BraveTransportResponse(200, BRAVE_FIXED_ENDPOINT, _ok_body(["https://spec.example/1"]))

    for field_override, expected_code in (
        ({"preview_id": "0" * 24}, "preview_tampered"),
        ({"operator_reviewed_public_query": False}, "unreviewed_query"),
        ({"expires_at": "2099-01-01T00:00:00"}, "preview_expired"),
    ):
        with pytest.raises(BraveDiscoveryError) as bad_prev:
            await executor.execute(
                preview=replace(valid_preview, **field_override),
                query="q1",
                api_key=_TEST_CREDENTIAL,
                attestation=att,
                operator_confirmed=True,
                transport=_MockTransport(_ok),
                allow_mock_transport=True,
            )
        assert bad_prev.value.code == expected_code

    # 3. Cumulative spend ceiling stops after $0.01 across sequential previews
    p1 = create_brave_discovery_preview(
        query="q1", api_key=_TEST_CREDENTIAL, attestation=att, max_requests=2, operator_reviewed_public_query=True
    )
    await executor.execute(
        preview=p1,
        query="q1",
        api_key=_TEST_CREDENTIAL,
        attestation=att,
        operator_confirmed=True,
        transport=_MockTransport(_ok),
        allow_mock_transport=True,
        pages=2,
    )
    p2 = create_brave_discovery_preview(
        query="q2", api_key=_TEST_CREDENTIAL, attestation=att, max_requests=1, operator_reviewed_public_query=True
    )
    with pytest.raises(BraveDiscoveryError) as ceil_err:
        await executor.execute(
            preview=p2,
            query="q2",
            api_key=_TEST_CREDENTIAL,
            attestation=att,
            operator_confirmed=True,
            transport=_MockTransport(_ok),
            allow_mock_transport=True,
        )
    assert ceil_err.value.code == "exceeds_hard_spend_ceiling"

    # 4. Simulated crash leaving "active" reservation freezes on next start and allows explicit reconciliation
    state_file = tmp_path / "brave_discovery_state.json"
    state = json.loads(state_file.read_text(encoding="utf-8"))
    state["reservations"]["abandoned_crash_1"] = {
        "preview_id": "deadbeef",
        "reserved_usd": 0.005,
        "settled_usd": None,
        "status": "active",
        "attempts_dispatched": 1,
        "max_requests": 1,
    }
    state_file.write_text(json.dumps(state), encoding="utf-8")

    with pytest.raises(BraveDiscoveryError) as crash_err:
        await executor.execute(
            preview=p2,
            query="q2",
            api_key=_TEST_CREDENTIAL,
            attestation=att,
            operator_confirmed=True,
            transport=_MockTransport(_ok),
            allow_mock_transport=True,
        )
    assert crash_err.value.code == "frozen_unsettled_reservation"
    reconciled = executor.reconcile_frozen_reservation("abandoned_crash_1", settled_usd=0.005)
    assert reconciled["status"] == "reconciled"
