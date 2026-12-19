"""Regression tests for the web background poller startup hook."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

pytest.importorskip("flask")

import deepr.web.app as web_app
from deepr.web.research_cost_api import WebResearchCostCoordinator


def _paid_request(**values):
    return {
        "allow_metered_api": True,
        "confirm_metered_cost": True,
        **values,
    }


@pytest.fixture
def client(monkeypatch):
    web_app.app.config.update(TESTING=True, RATELIMIT_ENABLED=False)
    if web_app.limiter is not None:
        monkeypatch.setattr(web_app.limiter, "enabled", False)
    return web_app.app.test_client()


def test_web_import_does_not_construct_metered_provider(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(web_app, "provider", None)

    with pytest.raises(RuntimeError, match="OpenAI is not configured"):
        web_app._default_openai_provider()


def test_socketio_accepts_same_origin_on_custom_local_port(client):
    response = client.get(
        "/socket.io/?EIO=4&transport=polling",
        headers={"Host": "127.0.0.1:5071", "Origin": "http://127.0.0.1:5071"},
    )

    assert response.status_code == 200


def test_socketio_rejects_cross_origin_without_explicit_allowlist(client):
    response = client.get(
        "/socket.io/?EIO=4&transport=polling",
        headers={"Host": "127.0.0.1:5071", "Origin": "https://attacker.example"},
    )

    assert response.status_code == 400


def test_socketio_ignores_forwarded_host_for_foreign_origin(client):
    response = client.get(
        "/socket.io/?EIO=4&transport=polling",
        headers={
            "Host": "127.0.0.1:5071",
            "Origin": "https://attacker.example",
            "X-Forwarded-Host": "attacker.example",
            "X-Forwarded-Proto": "https",
        },
    )

    assert response.status_code == 400


def test_testing_mode_does_not_start_background_poller(monkeypatch):
    monkeypatch.setitem(web_app.app.config, "TESTING", True)
    monkeypatch.setattr(web_app, "_poller_started", False)

    started = []

    class DummyThread:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

        def start(self):
            started.append(self.kwargs)

    monkeypatch.setattr(web_app.threading, "Thread", DummyThread)

    web_app._start_poller()

    assert web_app._poller_started is False
    assert started == []


def test_paid_submit_requires_explicit_metered_consent_before_reservation(client, monkeypatch):
    coordinator = MagicMock()
    provider_factory = MagicMock(side_effect=AssertionError("provider must not be constructed"))
    monkeypatch.setattr(web_app, "research_costs", coordinator)
    monkeypatch.setattr(web_app, "_default_openai_provider", provider_factory)

    response = client.post("/api/jobs", json={"prompt": "Research power-grid constraints."})

    assert response.status_code == 403
    assert "budget is only a ceiling" in response.get_json()["error"]
    coordinator.reserve.assert_not_called()
    provider_factory.assert_not_called()


def test_batch_submit_requires_explicit_metered_consent_before_enqueue(client, monkeypatch):
    queue = MagicMock(enqueue=AsyncMock(return_value=True))
    monkeypatch.setattr(web_app, "queue", queue)

    response = client.post(
        "/api/jobs/batch",
        json={"jobs": [{"prompt": "Research power-grid constraints."}]},
    )

    assert response.status_code == 403
    assert "budget is only a ceiling" in response.get_json()["error"]
    queue.enqueue.assert_not_awaited()


def test_paid_submit_fails_closed_when_cost_controls_are_unavailable(client, monkeypatch):
    provider_factory = MagicMock()
    monkeypatch.setattr(web_app, "research_costs", WebResearchCostCoordinator(None, None))
    monkeypatch.setattr(web_app, "_default_openai_provider", provider_factory)

    response = client.post("/api/jobs", json=_paid_request(prompt="Research power-grid constraints."))

    assert response.status_code == 503
    assert response.get_json()["error"] == "Cost controls unavailable; submission denied"
    provider_factory.assert_not_called()


def test_paid_submit_fails_closed_when_cost_estimation_raises(client, monkeypatch):
    provider_factory = MagicMock()
    monkeypatch.setattr(
        "deepr.web.research_cost_api.bounded_research_cost_estimate",
        MagicMock(side_effect=RuntimeError("estimator unavailable")),
    )
    monkeypatch.setattr(web_app, "research_costs", WebResearchCostCoordinator(MagicMock(), MagicMock()))
    monkeypatch.setattr(web_app, "_default_openai_provider", provider_factory)

    response = client.post("/api/jobs", json=_paid_request(prompt="Research power-grid constraints."))

    assert response.status_code == 503
    assert response.get_json()["error"] == "Cost estimation unavailable; submission denied"
    provider_factory.assert_not_called()


def test_paid_submit_fails_closed_when_cost_limit_check_raises(client, monkeypatch):
    provider_factory = MagicMock()
    estimate = MagicMock(min_cost=0.1, max_cost=0.3, expected_cost=0.2)
    estimator = MagicMock()
    estimator.estimate_cost.return_value = estimate
    controller = MagicMock()
    controller.check_cost_limit.side_effect = RuntimeError("ledger unavailable")
    monkeypatch.setattr(web_app, "research_costs", WebResearchCostCoordinator(controller, estimator))
    monkeypatch.setattr(web_app, "_default_openai_provider", provider_factory)

    response = client.post("/api/jobs", json=_paid_request(prompt="Research power-grid constraints."))

    assert response.status_code == 503
    assert response.get_json()["error"] == "Cost limit check unavailable; submission denied"
    provider_factory.assert_not_called()


def test_paid_submit_does_not_expose_cost_reservation_exception(client, monkeypatch):
    from deepr.experts.research_cost_gate import ResearchCostBlocked

    provider_factory = MagicMock()
    estimate = MagicMock(min_cost=0.1, max_cost=0.3, expected_cost=0.2)
    estimator = MagicMock()
    estimator.estimate_cost.return_value = estimate
    controller = MagicMock(max_cost_per_job=1.0, max_daily_cost=5.0, max_monthly_cost=20.0)
    controller.check_cost_limit.return_value = (True, None)
    coordinator = WebResearchCostCoordinator(controller, estimator)
    monkeypatch.setattr(web_app, "research_costs", coordinator)
    monkeypatch.setattr(web_app, "_default_openai_provider", provider_factory)
    monkeypatch.setattr(
        "deepr.web.research_cost_api.reserve_research_cost",
        MagicMock(side_effect=ResearchCostBlocked("secret ledger traceback")),
    )

    response = client.post("/api/jobs", json=_paid_request(prompt="Research power-grid constraints."))

    assert response.status_code == 429
    assert response.get_json()["error"] == "Research cost limit exceeded"
    assert b"secret ledger traceback" not in response.data
    provider_factory.assert_not_called()


def test_paid_submit_does_not_expose_provider_configuration_exception(client, monkeypatch):
    reservation = MagicMock()
    coordinator = MagicMock()
    coordinator.reserve.return_value = (
        {"min_cost": 0.1, "max_cost": 0.3, "expected_cost": 0.2},
        reservation,
        None,
    )
    provider_factory = MagicMock(side_effect=RuntimeError("secret provider traceback"))
    monkeypatch.setattr(web_app, "research_costs", coordinator)
    monkeypatch.setattr(web_app, "_default_openai_provider", provider_factory)

    response = client.post("/api/jobs", json=_paid_request(prompt="Research power-grid constraints."))

    assert response.status_code == 503
    assert response.get_json() == {"error": "Research provider is unavailable"}
    assert b"secret provider traceback" not in response.data
    coordinator.refund.assert_called_once_with(reservation)


def test_paid_submit_preserves_explicit_no_key_error(client, monkeypatch):
    reservation = MagicMock()
    coordinator = MagicMock()
    coordinator.reserve.return_value = (
        {"min_cost": 0.1, "max_cost": 0.3, "expected_cost": 0.2},
        reservation,
        None,
    )
    monkeypatch.setattr(web_app, "research_costs", coordinator)
    monkeypatch.setattr(web_app, "provider", None)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    response = client.post("/api/jobs", json=_paid_request(prompt="Research power-grid constraints."))

    assert response.status_code == 503
    assert response.get_json() == {"error": web_app.research_cost_api.OPENAI_NOT_CONFIGURED}
    coordinator.refund.assert_called_once_with(reservation)


def test_paid_submit_keeps_job_queued_when_reservation_store_is_unavailable(client, monkeypatch):
    from deepr.services.research_submission import ResearchDispatchReservationError

    reservation = MagicMock()
    reservation.metadata.return_value = {
        "cost_reservation_id": "reservation-1",
        "cost_reservation_estimated_usd": 0.3,
        "cost_reservation_provider": "openai",
        "cost_reservation_model": "o4-mini-deep-research",
    }
    coordinator = MagicMock()
    coordinator.reserve.return_value = (
        {"min_cost": 0.1, "max_cost": 0.3, "expected_cost": 0.2},
        reservation,
        None,
    )
    blocked = ResearchDispatchReservationError(
        "reservation state is temporarily unavailable",
        code="reservation_store_unavailable",
        retryable=True,
    )
    monkeypatch.setattr(web_app, "research_costs", coordinator)
    monkeypatch.setattr(web_app, "_default_openai_provider", MagicMock(return_value=MagicMock()))
    monkeypatch.setattr(web_app, "dispatch_reserved_research", AsyncMock(side_effect=blocked))

    response = client.post("/api/jobs", json=_paid_request(prompt="Research power-grid constraints."))

    assert response.status_code == 503
    payload = response.get_json()
    assert payload["error"] == "Research dispatch is waiting for durable cost authority"
    assert payload["error_code"] == "cost_authority_temporarily_unavailable"
    assert payload["status"] == "queued"
    assert payload["retryable"] is True
    assert str(blocked) not in str(payload)
    coordinator.refund_job.assert_not_called()


def test_paid_submit_rejects_non_openai_model_before_reservation_or_provider(client, monkeypatch):
    coordinator = MagicMock()
    provider_factory = MagicMock(side_effect=AssertionError("provider must not be constructed"))
    monkeypatch.setattr(web_app, "research_costs", coordinator)
    monkeypatch.setattr(web_app, "_default_openai_provider", provider_factory)

    response = client.post(
        "/api/jobs",
        json={"prompt": "Research agent reliability.", "model": "claude-sonnet-5"},
    )

    assert response.status_code == 400
    assert response.get_json() == {"error": "Invalid model"}
    coordinator.reserve.assert_not_called()
    provider_factory.assert_not_called()


@pytest.mark.parametrize(
    "reserved_key",
    [
        "cleanup_vector_store",
        "cost_reservation_estimated_usd",
        "cost_reservation_id",
        "cost_reservation_model",
        "cost_reservation_provider",
        "provider_file_ids",
        "uploaded_files",
        "vector_store_id",
    ],
)
def test_paid_submit_rejects_provider_lifecycle_metadata_before_reservation(client, monkeypatch, reserved_key):
    coordinator = MagicMock()
    monkeypatch.setattr(web_app, "research_costs", coordinator)

    response = client.post(
        "/api/jobs",
        json={"prompt": "Research power-grid constraints.", "metadata": {reserved_key: "client-selected"}},
    )

    assert response.status_code == 400
    assert response.get_json() == {"error": "Invalid metadata"}
    coordinator.reserve.assert_not_called()


def test_paid_submit_does_not_expose_metadata_validation_exception(client, monkeypatch):
    def reject_metadata(_metadata):
        raise ValueError("secret metadata validation detail")

    monkeypatch.setattr(web_app.research_cost_api, "client_job_metadata", reject_metadata)

    response = client.post(
        "/api/jobs",
        json={"prompt": "Research power-grid constraints.", "metadata": {}},
    )

    assert response.status_code == 400
    assert response.get_json() == {"error": "Invalid metadata"}
    assert b"secret metadata validation detail" not in response.data


@pytest.mark.parametrize(
    "reserved_key",
    [
        "cleanup_vector_store",
        "cost_reservation_estimated_usd",
        "cost_reservation_id",
        "cost_reservation_model",
        "cost_reservation_provider",
        "provider_file_ids",
        "uploaded_files",
        "vector_store_id",
    ],
)
def test_batch_submit_rejects_reserved_metadata_before_enqueue(client, monkeypatch, reserved_key):
    queue = MagicMock()
    queue.enqueue = AsyncMock(return_value=True)
    monkeypatch.setattr(web_app, "queue", queue)

    response = client.post(
        "/api/jobs/batch",
        json={
            "jobs": [
                {"prompt": "Safe item", "metadata": {"campaign": "launch"}},
                {"prompt": "Unsafe item", "metadata": {reserved_key: "client-selected"}},
            ]
        },
    )

    assert response.status_code == 400
    assert response.get_json() == {"error": "Invalid metadata"}
    queue.enqueue.assert_not_awaited()


def test_batch_submit_does_not_expose_validation_exception(client, monkeypatch):
    def reject_metadata(_metadata):
        raise ValueError("secret batch validation detail")

    monkeypatch.setattr(web_app.research_cost_api, "client_job_metadata", reject_metadata)

    response = client.post(
        "/api/jobs/batch",
        json={"jobs": [{"prompt": "Safe item"}]},
    )

    assert response.status_code == 400
    assert response.get_json() == {"error": "Invalid metadata"}
    assert b"secret batch validation detail" not in response.data


def test_batch_submit_rejects_non_openai_model_family(client, monkeypatch):
    queue = MagicMock(enqueue=AsyncMock(return_value=True))
    monkeypatch.setattr(web_app, "queue", queue)

    response = client.post(
        "/api/jobs/batch",
        json={"jobs": [{"prompt": "Wrong provider family", "model": "gemini/deep-research"}]},
    )

    assert response.status_code == 400
    assert response.get_json() == {"error": "Invalid model"}
    queue.enqueue.assert_not_awaited()


def test_valid_consented_batch_is_refused_instead_of_left_queued(client, monkeypatch):
    """Nothing consumes queued jobs, so a batch must not be reported as queued."""
    queue = MagicMock(enqueue=AsyncMock(return_value=True))
    coordinator = MagicMock()
    provider_factory = MagicMock(side_effect=AssertionError("provider must not be constructed"))
    monkeypatch.setattr(web_app, "queue", queue)
    monkeypatch.setattr(web_app, "research_costs", coordinator)
    monkeypatch.setattr(web_app, "_default_openai_provider", provider_factory)

    response = client.post(
        "/api/jobs/batch",
        json=_paid_request(jobs=[{"prompt": "First item"}, {"prompt": "Second item"}]),
    )

    assert response.status_code == 501
    body = response.get_json()
    assert body["error_code"] == "BATCH_DISPATCH_UNAVAILABLE"
    assert "not available" in body["error"]
    assert "jobs" not in body
    queue.enqueue.assert_not_awaited()
    coordinator.reserve.assert_not_called()
    provider_factory.assert_not_called()


def test_web_job_responses_redact_provider_lifecycle_metadata(client, monkeypatch):
    from deepr.queue.base import JobStatus, ResearchJob

    job = ResearchJob(
        id="job-1",
        prompt="Research power-grid constraints.",
        status=JobStatus.PROCESSING,
        metadata={
            "campaign": "launch",
            "provider_file_ids": ["file-private"],
            "vector_store_id": "vs-private",
        },
    )
    queue = MagicMock()
    queue.list_jobs = AsyncMock(return_value=[job])
    queue.get_job = AsyncMock(return_value=job)
    monkeypatch.setattr(web_app, "queue", queue)

    listing = client.get("/api/jobs")
    detail = client.get("/api/jobs/job-1")

    assert listing.status_code == 200
    assert listing.get_json()["jobs"][0]["provider"] == "openai"
    assert listing.get_json()["jobs"][0]["metadata"] == {"campaign": "launch"}
    assert detail.status_code == 200
    assert detail.get_json()["job"]["provider"] == "openai"
    assert detail.get_json()["job"]["metadata"] == {"campaign": "launch"}


def test_web_cancel_returns_not_found_for_missing_job(client, monkeypatch):
    queue = MagicMock()
    queue.get_job = AsyncMock(return_value=None)
    monkeypatch.setattr(web_app, "queue", queue)

    response = client.post("/api/jobs/missing/cancel")

    assert response.status_code == 404
    assert response.get_json() == {"error": "Job not found"}


def test_web_cancel_returns_retryable_failure_when_unconfirmed(client, monkeypatch):
    from deepr.queue.base import ResearchJob

    queue = MagicMock()
    queue.get_job = AsyncMock(return_value=ResearchJob(id="job-1", prompt="Research cancellation"))
    monkeypatch.setattr(web_app, "queue", queue)
    monkeypatch.setattr(web_app, "_cancel_job_with_cost_safety", MagicMock(return_value=False))

    response = client.post("/api/jobs/job-1/cancel")

    assert response.status_code == 503
    assert response.get_json() == {"error": "Job cancellation could not be confirmed"}


def test_web_cancel_returns_success_only_after_confirmation(client, monkeypatch):
    from deepr.queue.base import ResearchJob

    queue = MagicMock()
    queue.get_job = AsyncMock(return_value=ResearchJob(id="job-1", prompt="Research cancellation"))
    monkeypatch.setattr(web_app, "queue", queue)
    monkeypatch.setattr(web_app, "_cancel_job_with_cost_safety", MagicMock(return_value=True))

    response = client.post("/api/jobs/job-1/cancel")

    assert response.status_code == 200
    assert response.get_json() == {"success": True}


def test_web_cancel_preserves_completed_terminal_history(client, monkeypatch):
    from deepr.queue.base import JobStatus, ResearchJob

    queue = MagicMock()
    queue.get_job = AsyncMock(return_value=ResearchJob(id="job-1", prompt="done", status=JobStatus.COMPLETED))
    monkeypatch.setattr(web_app, "queue", queue)

    response = client.post("/api/jobs/job-1/cancel")

    assert response.status_code == 409
    assert response.get_json() == {"error": "Terminal job state cannot be cancelled"}


def test_web_cancel_uses_provider_recorded_on_job(monkeypatch):
    from deepr.queue.base import JobStatus, ResearchJob

    job = ResearchJob(
        id="job-1",
        prompt="owned",
        provider="gemini",
        provider_job_id="gemini-job",
        status=JobStatus.PROCESSING,
    )
    owned_provider = MagicMock()
    create = MagicMock(return_value=owned_provider)
    monkeypatch.setattr(web_app, "create_job_provider", create)

    async def cancel_job(*, queue, job, provider_factory):
        assert provider_factory() is owned_provider
        return True

    monkeypatch.setattr(web_app, "research_costs", MagicMock(cancel_job=cancel_job))

    assert web_app._cancel_job_with_cost_safety(job) is True
    create.assert_called_once_with(job, web_app._cfg)


def test_web_poller_uses_provider_recorded_on_non_openai_job(monkeypatch):
    from deepr.queue.base import JobStatus, ResearchJob

    job = ResearchJob(
        id="job-gemini",
        prompt="owned by Gemini",
        provider="gemini",
        provider_job_id="gemini-job",
        status=JobStatus.PROCESSING,
    )
    response = SimpleNamespace(status="completed")
    gemini = MagicMock(get_status=AsyncMock(return_value=response))
    create = MagicMock(return_value=gemini)
    completion = MagicMock()
    openai = MagicMock(side_effect=AssertionError("OpenAI must not own this job"))
    monkeypatch.setattr(web_app, "create_job_provider", create)
    monkeypatch.setattr(web_app, "_default_openai_provider", openai)
    monkeypatch.setattr(web_app, "_handle_completion", completion)

    loop = asyncio.new_event_loop()
    try:
        web_app._check_job(loop, job)
    finally:
        loop.close()

    create.assert_called_once_with(job, web_app._cfg)
    gemini.get_status.assert_awaited_once_with("gemini-job")
    openai.assert_not_called()
    completion.assert_called_once_with(loop, job, response)


def test_web_poller_keeps_unknown_recorded_provider_active_without_fallback(monkeypatch, caplog):
    from deepr.queue.base import JobStatus, ResearchJob

    job = ResearchJob(
        id="job-unknown",
        prompt="provider ownership must remain visible",
        provider="unknown\nforged",
        provider_job_id="unknown-job",
        status=JobStatus.PROCESSING,
    )
    create = MagicMock(side_effect=ValueError("unsupported provider secret"))
    openai = MagicMock(side_effect=AssertionError("must not fall back to OpenAI"))
    stuck = MagicMock()
    failure = MagicMock()
    monkeypatch.setattr(web_app, "create_job_provider", create)
    monkeypatch.setattr(web_app, "_default_openai_provider", openai)
    monkeypatch.setattr(web_app, "_check_stuck", stuck)
    monkeypatch.setattr(web_app, "_handle_failure", failure)

    loop = asyncio.new_event_loop()
    try:
        web_app._check_job(loop, job)
    finally:
        loop.close()

    create.assert_called_once_with(job, web_app._cfg)
    openai.assert_not_called()
    failure.assert_not_called()
    # Status unknown is not status dead: only the 24h hard cap may cancel a
    # job that could still be running (and billing) at the provider.
    stuck.assert_called_once_with(loop, job, threshold=web_app._LIVE_JOB_HARD_CAP)
    assert "recorded provider unavailable" in caplog.text
    assert "forged" not in caplog.text
    assert "secret" not in caplog.text


def test_web_unreserved_terminal_settlement_uses_recorded_provider(monkeypatch):
    coordinator = WebResearchCostCoordinator(None, None)
    record = MagicMock()
    restore = MagicMock(return_value=None)
    monkeypatch.setattr("deepr.web.research_cost_api.restore_research_cost_reservation", restore)
    monkeypatch.setattr("deepr.web.research_cost_api.record_unreserved_research_cost", record)
    job = SimpleNamespace(
        id="job-gemini",
        provider="gemini",
        provider_job_id="gemini-job",
        model="gemini/deep-research",
        metadata={},
    )

    coordinator.settle_job(job, actual_cost=0.25, tokens=123)

    assert restore.call_args.kwargs["provider"] == "gemini"
    assert record.call_args.kwargs["provider"] == "gemini"


def test_web_unreserved_unknown_cost_preserves_none_for_conservative_settlement(monkeypatch):
    coordinator = WebResearchCostCoordinator(None, None)
    record = MagicMock()
    monkeypatch.setattr("deepr.web.research_cost_api.restore_research_cost_reservation", MagicMock(return_value=None))
    monkeypatch.setattr("deepr.web.research_cost_api.record_unreserved_research_cost", record)
    job = SimpleNamespace(
        id="job-unknown-cost",
        provider="openai",
        provider_job_id="provider-job",
        model="o3-deep-research",
        metadata={},
    )

    coordinator.settle_job(job, actual_cost=None, tokens=123)

    assert record.call_args.kwargs["actual_cost"] is None


def test_web_fail_job_records_unreserved_when_reservation_is_missing(monkeypatch):
    coordinator = WebResearchCostCoordinator(None, None)
    record = MagicMock()
    reconcile = MagicMock(return_value=True)
    monkeypatch.setattr("deepr.web.research_cost_api.restore_research_cost_reservation", MagicMock(return_value=None))
    monkeypatch.setattr("deepr.web.research_cost_api.record_unreserved_research_cost", record)
    monkeypatch.setattr("deepr.web.research_cost_api.reconcile_research_cost_from_ledger", reconcile)
    job = SimpleNamespace(
        id="job-fail-unreserved",
        provider="openai",
        provider_job_id="provider-job",
        model="o3-deep-research",
        metadata={},
    )

    coordinator.fail_job(job)

    record.assert_called_once()
    assert record.call_args.kwargs["job_id"] == "job-fail-unreserved"
    reconcile.assert_called_once()


def test_web_completion_uses_canonical_usage_before_settlement(monkeypatch):
    from deepr.queue.base import JobStatus, ResearchJob

    job = ResearchJob(
        id="job-canonical-cost",
        prompt="canonical settlement",
        provider="openai",
        provider_job_id="provider-job",
        status=JobStatus.PROCESSING,
    )
    response = SimpleNamespace(
        output=[{"type": "message", "content": [{"type": "output_text", "text": "done"}]}],
        usage=SimpleNamespace(cost=0.01, total_tokens=123),
    )
    canonical = MagicMock(return_value=(None, 123))
    storage = MagicMock(save_report=AsyncMock())
    coordinator = MagicMock()
    queue = MagicMock(get_job=AsyncMock(return_value=job))
    emitted = MagicMock()
    monkeypatch.setattr(web_app, "authoritative_completion_usage", canonical)
    monkeypatch.setattr(web_app, "storage", storage)
    monkeypatch.setattr(web_app, "research_costs", coordinator)
    monkeypatch.setattr(web_app, "queue", queue)
    monkeypatch.setattr(web_app, "emit_job_completed", emitted)

    loop = asyncio.new_event_loop()
    try:
        web_app._handle_completion(loop, job, response)
    finally:
        loop.close()

    canonical.assert_called_once_with(job, response)
    assert coordinator.finalize_completed_job.call_args.kwargs["actual_cost"] is None
    assert coordinator.finalize_completed_job.call_args.kwargs["tokens"] == 123
    emitted.assert_called_once()


def test_finalize_completed_job_settles_before_queue_result_write():
    coordinator = WebResearchCostCoordinator(None, None)
    order: list[str] = []

    def settle_job(job, *, actual_cost, tokens):
        order.append("settle")

    def reconcile_completed_job(job):
        order.append("reconcile")
        return True

    loop = MagicMock()

    def run_until_complete(awaitable):
        # The loop is mocked for ordering, so explicitly close the coroutine
        # that a real event loop would consume.
        awaitable.close()
        order.append("queue")
        return True

    loop.run_until_complete.side_effect = run_until_complete
    queue = MagicMock()
    queue.update_results = AsyncMock()
    queue.update_status = AsyncMock()
    coordinator.settle_job = settle_job  # type: ignore[method-assign]
    coordinator.reconcile_completed_job = reconcile_completed_job  # type: ignore[method-assign]

    coordinator.finalize_completed_job(
        loop=loop,
        queue=queue,
        job=SimpleNamespace(id="job-settle-first"),
        actual_cost=0.4,
        tokens=10,
        report_saved=True,
    )

    assert order[:2] == ["settle", "reconcile"]
    assert "queue" in order


def test_spa_nested_route_is_http_200(client, monkeypatch):
    monkeypatch.setattr(web_app, "render_template", lambda *_args, **_kwargs: "spa")
    response = client.get("/experts/fixture-expert")
    assert response.status_code == 200
    assert response.get_data(as_text=True) == "spa"


def test_missing_frontend_asset_is_http_404(client, monkeypatch):
    monkeypatch.setattr(web_app, "render_template", lambda *_args, **_kwargs: "spa")
    response = client.get("/assets/index-missing.js")
    assert response.status_code == 404
    assert response.get_data(as_text=True) != "spa"


def test_portrait_route_rejects_windows_device_name(client, monkeypatch):
    monkeypatch.setattr(web_app, "_check_auth", lambda: None)
    response = client.get("/portraits/CON.png")
    assert response.status_code == 400


def test_poll_once_pages_every_processing_job(monkeypatch):
    from deepr.queue.base import JobStatus

    first_page = [SimpleNamespace(id=f"job-{index}") for index in range(100)]
    second_page = [SimpleNamespace(id="job-oldest")]
    offsets: list[int] = []

    async def list_jobs(*, status, limit, offset=0):
        offsets.append(offset)
        assert status is JobStatus.PROCESSING
        assert limit == 100
        if offset == 0:
            return first_page
        if offset == 100:
            return second_page
        return []

    checked: list[str] = []
    monkeypatch.setattr(web_app, "queue", SimpleNamespace(list_jobs=list_jobs))
    monkeypatch.setattr(web_app, "_check_job", lambda _loop, job: checked.append(job.id))

    web_app._poll_once()

    assert offsets == [0, 100]
    assert len(checked) == 101
    assert checked[-1] == "job-oldest"


def test_web_terminal_cleanup_factory_uses_recorded_provider(monkeypatch):
    from deepr.queue.base import JobStatus, ResearchJob

    job = ResearchJob(
        id="job-gemini",
        prompt="owned cleanup",
        provider="gemini",
        provider_job_id="gemini-job",
        status=JobStatus.PROCESSING,
    )
    gemini = MagicMock()
    create = MagicMock(return_value=gemini)
    coordinator = MagicMock()
    queue = MagicMock(
        update_status=AsyncMock(return_value=True),
        get_job=AsyncMock(return_value=None),
    )
    monkeypatch.setattr(web_app, "create_job_provider", create)
    monkeypatch.setattr(web_app, "research_costs", coordinator)
    monkeypatch.setattr(web_app, "queue", queue)

    loop = asyncio.new_event_loop()
    try:
        web_app._handle_failure(loop, job, "Provider failed")
    finally:
        loop.close()

    provider_factory = coordinator.cleanup_uploads.call_args.kwargs["provider_factory"]
    assert provider_factory() is gemini
    create.assert_called_once_with(job, web_app._cfg)


def test_web_poller_treats_incomplete_as_content_free_terminal_failure(monkeypatch):
    job = MagicMock(id="job-1", provider_job_id="provider-job-1")
    provider = MagicMock()
    provider.get_status = AsyncMock(return_value=SimpleNamespace(status="incomplete", error="secret\nforged"))
    failure = MagicMock()
    monkeypatch.setattr(web_app, "create_job_provider", MagicMock(return_value=provider))
    monkeypatch.setattr(web_app, "_handle_failure", failure)
    loop = asyncio.new_event_loop()
    try:
        web_app._check_job(loop, job)
    finally:
        loop.close()

    failure.assert_called_once_with(loop, job, "Provider returned an incomplete research result")


def test_web_poller_persists_provider_cancellation_as_cancelled(monkeypatch):
    from deepr.queue.base import JobStatus

    job = MagicMock(id="job-1", provider_job_id="provider-job-1")
    provider = MagicMock(get_status=AsyncMock(return_value=SimpleNamespace(status="cancelled")))
    failure = MagicMock()
    monkeypatch.setattr(web_app, "create_job_provider", MagicMock(return_value=provider))
    monkeypatch.setattr(web_app, "_handle_failure", failure)
    loop = asyncio.new_event_loop()
    try:
        web_app._check_job(loop, job)
    finally:
        loop.close()

    failure.assert_called_once_with(
        loop,
        job,
        "Provider reported research cancellation",
        status=JobStatus.CANCELLED,
    )


def test_web_poller_keeps_unknown_provider_status_active(monkeypatch, caplog):
    job = MagicMock(id="job-1", provider_job_id="provider-job-1", started_at=None)
    provider = MagicMock(get_status=AsyncMock(return_value=SimpleNamespace(status="new\nforged")))
    failure = MagicMock()
    monkeypatch.setattr(web_app, "create_job_provider", MagicMock(return_value=provider))
    monkeypatch.setattr(web_app, "_handle_failure", failure)
    loop = asyncio.new_event_loop()
    try:
        web_app._check_job(loop, job)
    finally:
        loop.close()

    failure.assert_not_called()
    assert "unsupported provider status" in caplog.text
    assert "forged" not in caplog.text


def test_web_failure_handler_retains_active_state_when_cost_closure_fails(monkeypatch):
    from deepr.queue.base import JobStatus

    job = MagicMock(id="job-1")
    coordinator = MagicMock()
    coordinator.fail_job.side_effect = RuntimeError("ledger unavailable")
    queue = MagicMock(update_status=AsyncMock())
    monkeypatch.setattr(web_app, "research_costs", coordinator)
    monkeypatch.setattr(web_app, "queue", queue)
    loop = asyncio.new_event_loop()
    try:
        web_app._handle_failure(
            loop,
            job,
            "Provider reported research cancellation",
            status=JobStatus.CANCELLED,
        )
    finally:
        loop.close()

    queue.update_status.assert_not_awaited()


def test_web_poller_logs_exception_type_without_content(monkeypatch, caplog):
    job = MagicMock(id="job-1", provider_job_id="provider-job-1", started_at=None)
    provider = MagicMock()
    provider.get_status = AsyncMock(side_effect=RuntimeError("secret\nforged"))
    monkeypatch.setattr(web_app, "create_job_provider", MagicMock(return_value=provider))
    loop = asyncio.new_event_loop()
    try:
        web_app._check_job(loop, job)
    finally:
        loop.close()

    assert "RuntimeError" in caplog.text
    assert "secret" not in caplog.text


def test_direct_module_server_allows_werkzeug_only_after_loopback_check(monkeypatch):
    run = MagicMock()
    monkeypatch.setattr(web_app.socketio, "run", run)

    web_app._run_loopback_development_server(host="127.0.0.1", port=5071, debug=False)

    run.assert_called_once_with(
        web_app.app,
        debug=False,
        use_debugger=False,
        host="127.0.0.1",
        port=5071,
        allow_unsafe_werkzeug=True,
    )


def test_direct_module_server_refuses_non_loopback_before_werkzeug(monkeypatch):
    run = MagicMock()
    monkeypatch.setattr(web_app.socketio, "run", run)

    with pytest.raises(RuntimeError, match="requires a loopback host"):
        web_app._run_loopback_development_server(host="0.0.0.0", port=5071, debug=False)

    run.assert_not_called()
