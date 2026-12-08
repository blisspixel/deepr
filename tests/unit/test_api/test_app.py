"""Unit tests for API app module.

Tests the REST API endpoints including:
- POST /api/jobs creates job with valid prompt
- POST /api/jobs returns 400 without prompt
- Rate limiting returns 429 with Retry-After
- GET /api/jobs/<id> returns 404 for non-existent job
- All CRUD operations on jobs endpoint
- Cost summary endpoint
- Results endpoint

All tests use mocks to avoid external API calls.
"""

import json
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import hypothesis.strategies as st
import pytest
from hypothesis import given, settings


def _paid_request(**values):
    return {
        "allow_metered_api": True,
        "confirm_metered_cost": True,
        **values,
    }


# =============================================================================
# Test Fixtures
# =============================================================================


@pytest.fixture
def mock_queue():
    """Create a mock queue with common async methods."""
    mock = MagicMock()
    mock.enqueue = AsyncMock(return_value=None)
    mock.claim_submission = AsyncMock(return_value=True)
    mock.cancel_queued_submission = AsyncMock(return_value=True)
    mock.update_status = AsyncMock(return_value=None)
    mock.get_job = AsyncMock(return_value=None)
    mock.list_jobs = AsyncMock(return_value=[])
    mock.cancel_job = AsyncMock(return_value=True)
    return mock


@pytest.fixture
def mock_provider():
    """Create a mock provider with common async methods."""
    mock = MagicMock()
    mock.submit_research = AsyncMock(return_value="provider-job-123")
    mock.cancel_job = AsyncMock(return_value=True)
    return mock


@pytest.fixture
def mock_storage():
    """Create a mock storage with common async methods."""
    mock = MagicMock()
    mock.get_report = AsyncMock(return_value=b"# Research Report\n\nContent here...")
    return mock


@pytest.fixture
def client(mock_queue, mock_provider, mock_storage):
    """Create Flask test client with mocked dependencies.

    Uses sys.modules to get the actual module object because
    deepr/api/__init__.py exports the Flask app directly, which
    causes normal import to return the app instead of the module.
    We need the module to patch its globals (queue, provider, storage).
    """
    import sys

    # Import the module first to ensure it's loaded
    import deepr.api.app  # noqa: F401 (side-effect import to populate sys.modules)

    # Get the actual module from sys.modules (not the Flask app)
    app_module = sys.modules["deepr.api.app"]

    # Preserve the exact queued snapshot so the shared dispatch contract can
    # revalidate the request bounds before the mocked provider boundary.
    queued_jobs = {}

    async def enqueue(job):
        queued_jobs[job.id] = job
        return job.id

    mock_queue.enqueue = AsyncMock(side_effect=enqueue)

    # Patch the module-level globals
    estimate = MagicMock(min_cost=0.1, max_cost=0.3, expected_cost=0.2)
    reservation = MagicMock()
    reservation.reservation_id = "test-reservation"
    reservation.dispatch_binding_id = "test-dispatch-binding"
    reservation.request_envelope_sha256 = None
    reservation.manager = MagicMock()
    reservation.metadata.return_value = {}

    def reserve_expected(**kwargs):
        reservation.job_id = kwargs["job_id"]
        reservation.model = kwargs["model"]
        reservation.provider = kwargs["provider"]
        reservation.estimated_cost = 100.0
        return estimate, reservation

    async def restore_expected(**kwargs):
        return queued_jobs[kwargs["job_id"]], kwargs["expected"]

    async def submit_expected(**kwargs):
        return await mock_provider.submit_research(kwargs["request"])

    # The submit path resolves the active provider lazily, and that resolver
    # reads real credentials. Unit tests must not depend on an ambient
    # OPENAI_API_KEY (tests/conftest.py strips metered credentials), so pin the
    # resolver here rather than letting the result vary with the environment.
    resolved_provider = MagicMock()
    resolved_provider.resolve.return_value = "openai"

    with (
        patch.object(app_module, "queue", mock_queue),
        patch.object(app_module, "provider", mock_provider),
        patch.object(app_module, "storage", mock_storage),
        patch.object(app_module, "_provider_resolver", resolved_provider),
        patch.object(app_module.limiter, "enabled", False),
        patch.object(app_module, "_allow_unauthenticated_loopback", True),
        patch.object(
            app_module,
            "reconcile_research_cost_reservations",
            new_callable=AsyncMock,
        ),
        patch.object(app_module, "reserve_api_research_cost", side_effect=reserve_expected) as reserve_cost,
        patch(
            "deepr.services.research_submission.restore_active_queued_reservation",
            new_callable=AsyncMock,
            side_effect=restore_expected,
        ),
        patch(
            "deepr.services.research_submission.submit_reserved_provider_research",
            new_callable=AsyncMock,
            side_effect=submit_expected,
        ),
    ):
        app_module.app.config["TESTING"] = True

        with app_module.app.test_client() as test_client:
            # Attach mocks to client for test access
            test_client.mock_queue = mock_queue
            test_client.mock_provider = mock_provider
            test_client.mock_storage = mock_storage
            test_client.mock_reserve_cost = reserve_cost
            test_client.mock_reservation = reservation
            yield test_client


# =============================================================================
# Job Submission Tests
# =============================================================================


class TestAuthentication:
    """Sensitive API routes require caller authentication by default."""

    def test_missing_auth_configuration_fails_closed(self, client):
        import sys

        app_module = sys.modules["deepr.api.app"]
        with (
            patch.object(app_module, "_api_token", ""),
            patch.object(app_module, "_allow_unauthenticated_loopback", False),
        ):
            response = client.get("/api/jobs")

        assert response.status_code == 503
        assert response.get_json()["error_code"] == "AUTH_NOT_CONFIGURED"
        client.mock_queue.list_jobs.assert_not_awaited()

    def test_configured_token_is_required_on_loopback(self, client):
        import sys

        app_module = sys.modules["deepr.api.app"]
        with patch.object(app_module, "_api_token", "secret-token"):
            missing = client.get("/api/jobs")
            wrong = client.get(
                "/api/jobs",
                headers={"Authorization": "Bearer wrong"},
            )
            allowed = client.get(
                "/api/jobs",
                headers={"Authorization": "Bearer secret-token"},
            )

        assert missing.status_code == 401
        assert wrong.status_code == 401
        assert allowed.status_code == 200

    def test_openapi_docs_require_token_when_configured(self, client):
        import sys

        app_module = sys.modules["deepr.api.app"]
        with patch.object(app_module, "_api_token", "secret-token"):
            docs = client.get("/api/docs")
            spec = client.get("/apispec_1.json")
            static = client.get("/flasgger_static/swagger-ui.css")
            health = client.get("/api/health")
            allowed = client.get(
                "/api/docs",
                headers={"Authorization": "Bearer secret-token"},
            )

        assert docs.status_code == 401
        assert spec.status_code == 401
        assert static.status_code == 401
        assert health.status_code == 404
        assert allowed.status_code != 401

    def test_unsafe_loopback_opt_in_does_not_allow_remote_peer(self, client):
        import sys

        app_module = sys.modules["deepr.api.app"]
        with (
            patch.object(app_module, "_api_token", ""),
            patch.object(app_module, "_allow_unauthenticated_loopback", True),
        ):
            response = client.get(
                "/api/jobs",
                environ_base={"REMOTE_ADDR": "203.0.113.5"},
            )

        assert response.status_code == 503
        client.mock_queue.list_jobs.assert_not_awaited()


class TestJobSubmission:
    """Test POST /api/jobs endpoint."""

    def test_submit_job_requires_explicit_metered_consent(self, client):
        response = client.post(
            "/api/jobs",
            json={"prompt": "Research quantum computing"},
            content_type="application/json",
        )

        assert response.status_code == 403
        assert "budget is only a ceiling" in response.get_json()["error"]
        client.mock_reserve_cost.assert_not_called()
        client.mock_provider.submit_research.assert_not_awaited()

    def test_submit_job_with_valid_prompt(self, client):
        """Test that POST /api/jobs creates job with valid prompt."""
        response = client.post(
            "/api/jobs",
            json=_paid_request(prompt="Research quantum computing"),
            content_type="application/json",
        )

        assert response.status_code == 200
        data = json.loads(response.data)

        assert "job" in data
        assert "id" in data["job"]
        assert data["job"]["prompt"] == "Research quantum computing"
        assert data["job"]["status"] == "processing"
        assert "estimated_cost" in data

    def test_submit_job_without_prompt_returns_400(self, client):
        """Test that POST /api/jobs returns 400 without prompt."""
        response = client.post("/api/jobs", json={}, content_type="application/json")

        assert response.status_code == 400
        data = json.loads(response.data)
        assert "error" in data
        assert "Prompt required" in data["error"]

    def test_submit_job_with_empty_prompt_returns_400(self, client):
        """Test that POST /api/jobs returns 400 with empty prompt."""
        response = client.post("/api/jobs", json={"prompt": ""}, content_type="application/json")

        assert response.status_code == 400
        data = json.loads(response.data)
        assert "error" in data

    def test_submit_job_with_custom_model(self, client):
        """Test that POST /api/jobs accepts custom model."""
        response = client.post(
            "/api/jobs",
            json=_paid_request(prompt="Research AI", model="gpt-6.1-terra"),
            content_type="application/json",
        )

        assert response.status_code == 200
        data = json.loads(response.data)
        assert data["job"]["model"] == "gpt-6.1-terra"

    @pytest.mark.parametrize("model", ["o3-deep-research", "o4-mini-deep-research"])
    def test_submit_job_refuses_shut_down_allowlisted_models(self, client, model):
        """The historical allowlist keeps its ids, but dated shutdowns are refused (#292)."""
        response = client.post(
            "/api/jobs",
            json=_paid_request(prompt="Research AI", model=model),
            content_type="application/json",
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "model_shut_down"
        client.mock_provider.submit_research.assert_not_awaited()

    def test_azure_shutdown_check_uses_the_azure_schedule(self, client, monkeypatch):
        """Azure retires o3-deep-research on 2026-11-19, not OpenAI's 2026-07-23."""
        from datetime import UTC, datetime

        from deepr.routing import deprecation

        class _Clock:
            current = datetime(2026, 11, 18, tzinfo=UTC)

            @classmethod
            def now(cls, tz=None):
                return cls.current

        monkeypatch.setattr(deprecation, "datetime", _Clock)
        payload = _paid_request(prompt="Research AI", model="o3-deep-research", provider="azure")

        before = client.post("/api/jobs", json=payload, content_type="application/json")
        assert (before.get_json() or {}).get("error_code") != "model_shut_down"

        _Clock.current = datetime(2026, 11, 19, tzinfo=UTC)
        after = client.post("/api/jobs", json=payload, content_type="application/json")
        assert after.status_code == 400
        assert after.get_json()["error_code"] == "model_shut_down"

    def test_sonnet_4_5_snapshot_shuts_down_on_the_recorded_date(self, client, monkeypatch):
        """claude-sonnet-4-5-20250929 is allowlisted and refused from 2026-11-30."""
        from datetime import UTC, datetime

        from deepr.routing import deprecation

        class _Clock:
            current = datetime(2026, 11, 29, tzinfo=UTC)

            @classmethod
            def now(cls, tz=None):
                return cls.current

        monkeypatch.setattr(deprecation, "datetime", _Clock)
        payload = _paid_request(prompt="Research AI", model="claude-sonnet-4-5-20250929")

        before = client.post("/api/jobs", json=payload, content_type="application/json")
        # The snapshot is already deprecated, so research dispatch refuses it
        # before the sunset. This assertion pins only the shutdown error code.
        assert (before.get_json() or {}).get("error_code") != "model_shut_down"

        _Clock.current = datetime(2026, 11, 30, tzinfo=UTC)
        after = client.post("/api/jobs", json=payload, content_type="application/json")
        assert after.status_code == 400
        assert after.get_json()["error_code"] == "model_shut_down"

    @pytest.mark.parametrize(
        "model",
        ["gemini-4-carbon", "gemini-3.8-flash", "gemini-3.5-flash-lite"],
    )
    def test_submit_job_accepts_current_gemini_models_and_aliases(self, client, model):
        response = client.post(
            "/api/jobs",
            json=_paid_request(prompt="Research AI", model=model, provider="gemini", enable_web_search=False),
            content_type="application/json",
        )

        assert response.status_code == 200
        assert response.get_json()["job"]["model"] == model

    @pytest.mark.parametrize(
        ("provider", "model"),
        [
            ("openai", "gpt-6.2-sol"),
            ("openai", "gpt-6.1-terra"),
            ("openai", "gpt-6-luna"),
            ("openai", "gpt-6.2-astra"),
            ("xai", "grok-4.7"),
            ("anthropic", "claude-opus-5-5"),
            ("anthropic", "claude-sonnet-5-5"),
            ("anthropic", "claude-haiku-5-5"),
            ("anthropic", "claude-fable-5-2"),
        ],
    )
    def test_submit_job_accepts_current_provider_models(self, client, provider, model):
        response = client.post(
            "/api/jobs",
            json=_paid_request(prompt="Research AI", model=model, provider=provider, enable_web_search=False),
            content_type="application/json",
        )

        assert response.status_code == 200
        assert response.get_json()["job"]["model"] == model

    def test_submit_job_with_priority(self, client):
        """Test that POST /api/jobs accepts priority."""
        response = client.post(
            "/api/jobs",
            json=_paid_request(prompt="Research AI", priority=1),
            content_type="application/json",
        )
        assert response.status_code == 200

    def test_submit_job_with_web_search_disabled(self, client):
        """Test that POST /api/jobs accepts enable_web_search flag."""
        response = client.post(
            "/api/jobs",
            json=_paid_request(prompt="Research AI", enable_web_search=False),
            content_type="application/json",
        )
        assert response.status_code == 200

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
    def test_submit_job_rejects_provider_lifecycle_metadata(self, client, reserved_key):
        response = client.post(
            "/api/jobs",
            json={"prompt": "Research AI", "metadata": {reserved_key: "client-selected"}},
        )

        assert response.status_code == 400
        assert response.get_json() == {"error": "Invalid metadata"}
        client.mock_provider.submit_research.assert_not_awaited()

    def test_submit_job_does_not_expose_metadata_validation_exception(self, client):
        with patch(
            "deepr.api.app.client_job_metadata",
            side_effect=ValueError("secret metadata validation detail"),
        ):
            response = client.post("/api/jobs", json={"prompt": "Research AI", "metadata": {}})

        assert response.status_code == 400
        assert response.get_json() == {"error": "Invalid metadata"}
        assert b"secret metadata validation detail" not in response.data
        client.mock_provider.submit_research.assert_not_awaited()

    def test_submit_job_returns_estimated_cost(self, client):
        """Test that POST /api/jobs returns estimated cost."""
        response = client.post(
            "/api/jobs",
            json=_paid_request(prompt="Research quantum computing"),
            content_type="application/json",
        )

        assert response.status_code == 200
        data = json.loads(response.data)

        assert "estimated_cost" in data
        assert "min_cost" in data["estimated_cost"]
        assert "max_cost" in data["estimated_cost"]
        assert "estimated_cost" in data["estimated_cost"]
        assert data["estimated_cost"]["currency"] == "USD"

    def test_submit_job_fails_closed_when_cost_reservation_is_unavailable(self, client):
        client.mock_reserve_cost.side_effect = RuntimeError("ledger unavailable")

        response = client.post("/api/jobs", json=_paid_request(prompt="Research quantum computing"))

        assert response.status_code == 503
        client.mock_provider.submit_research.assert_not_awaited()

    def test_submit_job_does_not_expose_cost_reservation_exception(self, client):
        from deepr.experts.research_cost_gate import ResearchCostBlocked

        client.mock_reserve_cost.side_effect = ResearchCostBlocked("secret ledger traceback")

        response = client.post("/api/jobs", json=_paid_request(prompt="Research quantum computing"))

        assert response.status_code == 429
        assert response.get_json() == {"error": "Research cost limit exceeded"}
        assert b"secret ledger traceback" not in response.data
        client.mock_provider.submit_research.assert_not_awaited()

    def test_submit_job_does_not_refund_after_provider_boundary_failure(self, client):
        client.mock_provider.submit_research.side_effect = RuntimeError("provider unavailable")

        response = client.post("/api/jobs", json=_paid_request(prompt="Research quantum computing"))

        assert response.status_code == 500
        client.mock_reservation.manager.refund_reservation.assert_not_called()


# =============================================================================
# Job Retrieval Tests
# =============================================================================


class TestJobRetrieval:
    """Test GET /api/jobs/<id> endpoint."""

    def test_get_job_returns_404_for_nonexistent(self, client):
        """Test that GET /api/jobs/<id> returns 404 for non-existent job."""
        client.mock_queue.get_job = AsyncMock(return_value=None)

        response = client.get("/api/jobs/nonexistent-job-id")

        assert response.status_code == 404
        data = json.loads(response.data)
        assert "error" in data
        assert "not found" in data["error"].lower()

    def test_get_job_returns_job_details(self, client):
        """Test that GET /api/jobs/<id> returns job details."""
        from deepr.queue.base import JobStatus, ResearchJob

        mock_job = ResearchJob(
            id="test-job-123",
            prompt="Test prompt",
            model="o4-mini-deep-research",
            status=JobStatus.COMPLETED,
            priority=3,
            cost=0.50,
            tokens_used=15000,
            submitted_at=datetime.now(),
            enable_web_search=True,
        )
        client.mock_queue.get_job = AsyncMock(return_value=mock_job)

        response = client.get("/api/jobs/test-job-123")

        assert response.status_code == 200
        data = json.loads(response.data)

        assert "job" in data
        assert data["job"]["id"] == "test-job-123"
        assert data["job"]["prompt"] == "Test prompt"
        assert data["job"]["status"] == "completed"
        assert data["job"]["cost"] == 0.50

    def test_get_job_redacts_provider_lifecycle_metadata(self, client):
        from deepr.queue.base import JobStatus, ResearchJob

        client.mock_queue.get_job.return_value = ResearchJob(
            id="test-job-123",
            prompt="Test prompt",
            status=JobStatus.PROCESSING,
            metadata={
                "campaign": "launch",
                "provider_file_ids": ["file-private"],
                "vector_store_id": "vs-private",
            },
        )

        response = client.get("/api/jobs/test-job-123")

        assert response.status_code == 200
        assert response.get_json()["job"]["metadata"] == {"campaign": "launch"}


# =============================================================================
# Job Listing Tests
# =============================================================================


class TestJobListing:
    """Test GET /api/jobs endpoint."""

    def test_list_jobs_returns_empty_list(self, client):
        """Test that GET /api/jobs returns empty list when no jobs."""
        client.mock_queue.list_jobs = AsyncMock(return_value=[])

        response = client.get("/api/jobs")

        assert response.status_code == 200
        data = json.loads(response.data)

        assert "jobs" in data
        assert data["jobs"] == []
        assert data["total"] == 0

    def test_list_jobs_returns_jobs(self, client):
        """Test that GET /api/jobs returns list of jobs."""
        from deepr.queue.base import JobStatus, ResearchJob

        mock_jobs = [
            ResearchJob(
                id="job-1", prompt="Prompt 1", model="o4-mini-deep-research", status=JobStatus.COMPLETED, priority=3
            ),
            ResearchJob(
                id="job-2", prompt="Prompt 2", model="o4-mini-deep-research", status=JobStatus.QUEUED, priority=2
            ),
        ]
        client.mock_queue.list_jobs = AsyncMock(return_value=mock_jobs)

        response = client.get("/api/jobs")

        assert response.status_code == 200
        data = json.loads(response.data)

        assert len(data["jobs"]) == 2
        assert data["total"] == 2

    def test_list_jobs_redacts_provider_lifecycle_metadata(self, client):
        from deepr.queue.base import ResearchJob

        client.mock_queue.list_jobs.return_value = [
            ResearchJob(
                id="job-1",
                prompt="Prompt 1",
                metadata={"campaign": "launch", "provider_file_ids": ["file-private"]},
            )
        ]

        response = client.get("/api/jobs")

        assert response.status_code == 200
        assert response.get_json()["jobs"][0]["metadata"] == {"campaign": "launch"}

    def test_list_jobs_with_status_filter(self, client):
        """Test that GET /api/jobs accepts status filter."""
        from deepr.queue.base import JobStatus, ResearchJob

        mock_jobs = [
            ResearchJob(
                id="job-1", prompt="Prompt 1", model="o4-mini-deep-research", status=JobStatus.COMPLETED, priority=3
            )
        ]
        client.mock_queue.list_jobs = AsyncMock(return_value=mock_jobs)

        response = client.get("/api/jobs?status=completed")
        assert response.status_code == 200

    def test_list_jobs_with_pagination(self, client):
        """Test that GET /api/jobs accepts pagination params."""
        client.mock_queue.list_jobs = AsyncMock(return_value=[])
        response = client.get("/api/jobs?limit=10&offset=5")
        assert response.status_code == 200

    @pytest.mark.parametrize(
        "query",
        [
            "limit=0",
            "limit=-1",
            "limit=1001",
            "offset=-1",
            "offset=1000001",
        ],
    )
    def test_list_jobs_rejects_unbounded_pagination(self, client, query):
        response = client.get(f"/api/jobs?{query}")

        assert response.status_code == 400
        client.mock_queue.list_jobs.assert_not_awaited()


# =============================================================================
# Job Cancellation Tests
# =============================================================================


class TestJobCancellation:
    """Test POST /api/jobs/<id>/cancel endpoint."""

    def test_cancel_job_success(self, client):
        """Test that POST /api/jobs/<id>/cancel returns success."""
        from deepr.queue.base import ResearchJob

        client.mock_queue.get_job.return_value = ResearchJob(id="test-job-123", prompt="Test")

        with patch("deepr.api.app._cancel_job_with_cost_safety", return_value=True):
            response = client.post("/api/jobs/test-job-123/cancel")

        assert response.status_code == 200
        data = json.loads(response.data)
        assert data["success"] is True

    def test_cancel_job_failure(self, client):
        """Test that a missing job returns a not-found error."""

        response = client.post("/api/jobs/nonexistent-job/cancel")

        assert response.status_code == 404
        assert response.get_json() == {"error": "Job not found"}

    def test_cancel_job_unconfirmed_returns_retryable_failure(self, client):
        from deepr.queue.base import ResearchJob

        client.mock_queue.get_job.return_value = ResearchJob(id="test-job-123", prompt="Test")

        with patch("deepr.api.app._cancel_job_with_cost_safety", return_value=False):
            response = client.post("/api/jobs/test-job-123/cancel")

        assert response.status_code == 503
        assert response.get_json() == {"error": "Job cancellation could not be confirmed"}

    def test_cancel_job_preserves_completed_terminal_history(self, client):
        from deepr.queue.base import JobStatus, ResearchJob

        client.mock_queue.get_job.return_value = ResearchJob(
            id="test-job-123",
            prompt="Test",
            status=JobStatus.COMPLETED,
        )

        response = client.post("/api/jobs/test-job-123/cancel")

        assert response.status_code == 409
        assert response.get_json() == {"error": "Terminal job state cannot be cancelled"}

    def test_cancel_job_is_idempotent_after_confirmed_cancellation(self, client):
        from deepr.queue.base import JobStatus, ResearchJob

        client.mock_queue.get_job.return_value = ResearchJob(
            id="test-job-123",
            prompt="Test",
            status=JobStatus.CANCELLED,
        )

        response = client.post("/api/jobs/test-job-123/cancel")

        assert response.status_code == 200
        assert response.get_json() == {"success": True}

    def test_cancel_uses_provider_recorded_on_job(self, client):
        import sys

        from deepr.queue.base import JobStatus, ResearchJob
        from deepr.services.research_cancellation import ResearchCancellationOutcome

        app_module = sys.modules["deepr.api.app"]

        job = ResearchJob(
            id="test-job-123",
            prompt="Test",
            provider="gemini",
            provider_job_id="gemini-job",
            status=JobStatus.PROCESSING,
        )
        owned_provider = MagicMock()

        with (
            patch("deepr.api.app.create_job_provider", return_value=owned_provider) as create,
            patch(
                "deepr.api.app.cancel_reserved_research",
                new=AsyncMock(return_value=ResearchCancellationOutcome(True, True)),
            ) as cancel,
        ):
            assert app_module._cancel_job_with_cost_safety(job) is True

        create.assert_called_once_with(job, app_module.config)
        assert cancel.await_args.kwargs["provider"] is owned_provider
        assert cancel.await_args.kwargs["default_provider"] == "gemini"


# =============================================================================
# Job Deletion Tests
# =============================================================================


class TestJobDeletion:
    """Test DELETE /api/jobs/<id> endpoint."""

    def test_delete_job_success(self, client):
        """Test that DELETE /api/jobs/<id> returns success."""
        from deepr.queue.base import ResearchJob

        client.mock_queue.get_job.return_value = ResearchJob(id="test-job-123", prompt="Test")

        with patch("deepr.api.app._cancel_job_with_cost_safety", return_value=True):
            response = client.delete("/api/jobs/test-job-123")

        assert response.status_code == 200
        data = json.loads(response.data)
        assert data["success"] is True

    def test_delete_job_preserves_failed_terminal_history(self, client):
        from deepr.queue.base import JobStatus, ResearchJob

        client.mock_queue.get_job.return_value = ResearchJob(
            id="test-job-123",
            prompt="Test",
            status=JobStatus.FAILED,
        )

        response = client.delete("/api/jobs/test-job-123")

        assert response.status_code == 409
        assert response.get_json() == {"error": "Terminal job state cannot be cancelled"}


# =============================================================================
# Queue Stats Tests
# =============================================================================


class TestQueueStats:
    """Test GET /api/jobs/stats endpoint."""

    def test_get_stats_returns_statistics(self, client):
        """Test that GET /api/jobs/stats returns queue statistics."""
        from deepr.queue.base import JobStatus, ResearchJob

        mock_jobs = [
            ResearchJob(
                id="job-1",
                prompt="Prompt 1",
                model="o4-mini-deep-research",
                status=JobStatus.COMPLETED,
                priority=3,
                cost=0.50,
                tokens_used=10000,
            ),
            ResearchJob(
                id="job-2",
                prompt="Prompt 2",
                model="o4-mini-deep-research",
                status=JobStatus.QUEUED,
                priority=2,
                cost=0,
                tokens_used=0,
            ),
        ]
        client.mock_queue.list_jobs = AsyncMock(return_value=mock_jobs)

        response = client.get("/api/jobs/stats")

        assert response.status_code == 200
        data = json.loads(response.data)

        assert "total" in data
        assert "queued" in data
        assert "processing" in data
        assert "completed" in data
        assert "failed" in data
        assert "total_cost" in data
        assert "total_tokens" in data

        assert data["total"] == 2
        assert data["completed"] == 1
        assert data["queued"] == 1


# =============================================================================
# Results Tests
# =============================================================================


class TestResults:
    """Test GET /api/results/<id> endpoint."""

    def test_get_result_returns_404_for_nonexistent(self, client):
        """Test that GET /api/results/<id> returns 404 for non-existent job."""
        client.mock_queue.get_job = AsyncMock(return_value=None)

        response = client.get("/api/results/nonexistent-job-id")
        assert response.status_code == 404

    def test_get_result_returns_400_for_incomplete_job(self, client):
        """Test that GET /api/results/<id> returns 400 for incomplete job."""
        from deepr.queue.base import JobStatus, ResearchJob

        mock_job = ResearchJob(
            id="test-job-123",
            prompt="Test prompt",
            model="o4-mini-deep-research",
            status=JobStatus.PROCESSING,
            priority=3,
        )
        client.mock_queue.get_job = AsyncMock(return_value=mock_job)

        response = client.get("/api/results/test-job-123")

        assert response.status_code == 400
        data = json.loads(response.data)
        assert "not completed" in data["error"].lower()

    def test_get_result_returns_content_for_completed_job(self, client):
        """Test that GET /api/results/<id> returns content for completed job."""
        from deepr.queue.base import JobStatus, ResearchJob

        mock_job = ResearchJob(
            id="test-job-123",
            prompt="Test prompt",
            model="o4-mini-deep-research",
            status=JobStatus.COMPLETED,
            priority=3,
        )
        client.mock_queue.get_job = AsyncMock(return_value=mock_job)
        client.mock_storage.get_report = AsyncMock(return_value=b"# Research Report\n\nContent here...")

        response = client.get("/api/results/test-job-123")

        assert response.status_code == 200
        data = json.loads(response.data)

        assert data["job_id"] == "test-job-123"
        assert "Research Report" in data["content"]
        assert data["format"] == "markdown"


# =============================================================================
# Cost Summary Tests
# =============================================================================


class TestCostSummary:
    """Test GET /api/cost/summary endpoint."""

    def test_get_cost_summary(self, client):
        """Test that GET /api/cost/summary returns cost summary."""
        from deepr.observability.cost_ledger import CostLedger
        from deepr.queue.base import JobStatus, ResearchJob

        ledger = CostLedger()
        ledger.record_event(operation="research", provider="openai", cost_usd=0.50, source="test")
        ledger.record_event(operation="research", provider="openai", cost_usd=0.75, source="test")

        mock_jobs = [
            ResearchJob(
                id="job-1",
                prompt="Prompt 1",
                model="o4-mini-deep-research",
                status=JobStatus.COMPLETED,
                priority=3,
                cost=0.50,
            ),
            ResearchJob(
                id="job-2",
                prompt="Prompt 2",
                model="o4-mini-deep-research",
                status=JobStatus.COMPLETED,
                priority=2,
                cost=0.75,
            ),
        ]
        client.mock_queue.list_jobs = AsyncMock(return_value=mock_jobs)

        response = client.get("/api/cost/summary")

        assert response.status_code == 200
        data = json.loads(response.data)

        assert "daily" in data
        assert "monthly" in data
        assert "total" in data
        assert "daily_limit" in data
        assert "monthly_limit" in data
        assert "total_jobs" in data
        assert "completed_jobs" in data
        assert "avg_cost_per_job" in data
        assert data["currency"] == "USD"

        assert data["total"] == 1.25
        assert data["completed_jobs"] == 2


# =============================================================================
# Property-Based Tests
# =============================================================================


class TestAPIResponseStructure:
    """Property-based tests for API response structure consistency.

    These tests verify that API responses maintain consistent structure
    regardless of input variations, ensuring frontend compatibility.
    """

    @given(st.text(min_size=1, max_size=500).filter(lambda x: x.strip()))
    @settings(max_examples=50, deadline=5000)
    def test_job_submission_response_structure(self, prompt):
        """Property: POST /api/jobs always returns consistent structure.

        For any valid prompt, the response must contain:
        - 'job' object with 'id', 'prompt', 'model', 'status'
        - 'estimated_cost' object with 'min_cost', 'max_cost', 'estimated_cost', 'currency'

        This ensures frontend can reliably parse responses.
        """
        import importlib

        # Create fresh mocks for each test iteration
        mock_queue = MagicMock()
        queued_jobs = {}

        async def enqueue(job):
            queued_jobs[job.id] = job
            return job.id

        mock_queue.enqueue = AsyncMock(side_effect=enqueue)
        mock_queue.claim_submission = AsyncMock(return_value=True)
        mock_queue.update_status = AsyncMock(return_value=None)
        mock_queue.get_job = AsyncMock(return_value=None)

        mock_provider = MagicMock()
        mock_provider.submit_research = AsyncMock(return_value="provider-job-123")

        mock_storage = MagicMock()

        # Import and patch
        app_module = importlib.import_module("deepr.api.app")
        estimate = MagicMock(min_cost=0.1, max_cost=0.3, expected_cost=0.2)
        reservation = MagicMock(reservation_id="property-reservation")
        reservation.dispatch_binding_id = "property-dispatch-binding"
        reservation.request_envelope_sha256 = None
        reservation.manager = MagicMock()
        reservation.metadata.return_value = {}

        def reserve_expected(**kwargs):
            reservation.job_id = kwargs["job_id"]
            reservation.model = kwargs["model"]
            reservation.provider = kwargs["provider"]
            reservation.estimated_cost = 100.0
            return estimate, reservation

        async def restore_expected(**kwargs):
            return queued_jobs[kwargs["job_id"]], kwargs["expected"]

        async def submit_expected(**kwargs):
            return await mock_provider.submit_research(kwargs["request"])

        # Pin the lazy provider resolver so the property holds without an
        # ambient OPENAI_API_KEY (see the `client` fixture for the rationale).
        resolved_provider = MagicMock()
        resolved_provider.resolve.return_value = "openai"

        with (
            patch.object(app_module, "queue", mock_queue),
            patch.object(app_module, "provider", mock_provider),
            patch.object(app_module, "storage", mock_storage),
            patch.object(app_module, "_provider_resolver", resolved_provider),
            patch.object(app_module, "_allow_unauthenticated_loopback", True),
            patch.object(
                app_module,
                "reconcile_research_cost_reservations",
                new_callable=AsyncMock,
            ),
            patch.object(app_module, "reserve_api_research_cost", side_effect=reserve_expected),
            patch(
                "deepr.services.research_submission.restore_active_queued_reservation",
                new_callable=AsyncMock,
                side_effect=restore_expected,
            ),
            patch(
                "deepr.services.research_submission.submit_reserved_provider_research",
                new_callable=AsyncMock,
                side_effect=submit_expected,
            ),
        ):
            app_module.app.config["TESTING"] = True

            # Disable rate limiting by setting limiter.enabled = False
            app_module.limiter.enabled = False

            try:
                with app_module.app.test_client() as client:
                    response = client.post(
                        "/api/jobs",
                        json=_paid_request(prompt=prompt.strip()),
                        content_type="application/json",
                    )

                    # Should succeed for any non-empty prompt
                    assert response.status_code == 200
                    data = json.loads(response.data)

                    # Verify job structure
                    assert "job" in data
                    job = data["job"]
                    assert "id" in job
                    assert "prompt" in job
                    assert "model" in job
                    assert "status" in job
                    assert job["prompt"] == prompt.strip()

                    # Verify estimated_cost structure
                    assert "estimated_cost" in data
                    cost = data["estimated_cost"]
                    assert "min_cost" in cost
                    assert "max_cost" in cost
                    assert "estimated_cost" in cost
                    assert "currency" in cost
                    assert cost["currency"] == "USD"

                    # Verify cost bounds are sensible
                    assert cost["min_cost"] >= 0
                    assert cost["max_cost"] >= cost["min_cost"]
                    assert cost["min_cost"] <= cost["estimated_cost"] <= cost["max_cost"]
            finally:
                # Re-enable rate limiting for other tests
                app_module.limiter.enabled = True

    @given(st.text(min_size=0, max_size=100))
    @settings(max_examples=30, deadline=5000)
    def test_job_list_response_structure(self, status_filter):
        """Property: GET /api/jobs always returns consistent list structure.

        For any status filter (valid or invalid), the response must contain:
        - 'jobs' array (may be empty)
        - 'total' integer count

        Invalid status filters should return 500 error with 'error' field.
        """
        import importlib

        from deepr.queue.base import JobStatus, ResearchJob

        mock_queue = MagicMock()
        mock_jobs = [
            ResearchJob(
                id="job-1", prompt="Test", model="o4-mini-deep-research", status=JobStatus.COMPLETED, priority=3
            )
        ]
        mock_queue.list_jobs = AsyncMock(return_value=mock_jobs)

        mock_provider = MagicMock()
        mock_storage = MagicMock()

        app_module = importlib.import_module("deepr.api.app")

        # Pin the lazy provider resolver so the property holds without an
        # ambient OPENAI_API_KEY (see the `client` fixture for the rationale).
        resolved_provider = MagicMock()
        resolved_provider.resolve.return_value = "openai"

        with (
            patch.object(app_module, "queue", mock_queue),
            patch.object(app_module, "provider", mock_provider),
            patch.object(app_module, "storage", mock_storage),
            patch.object(app_module, "_provider_resolver", resolved_provider),
            patch.object(app_module, "_allow_unauthenticated_loopback", True),
        ):
            app_module.app.config["TESTING"] = True

            with app_module.app.test_client() as client:
                # Build URL with optional status filter
                url = "/api/jobs"
                if status_filter.strip():
                    url = f"/api/jobs?status={status_filter}"

                response = client.get(url)
                data = json.loads(response.data)

                # Valid statuses should return 200 with jobs array
                valid_statuses = {"queued", "processing", "completed", "failed", "cancelled", ""}
                if status_filter.strip().lower() in valid_statuses or not status_filter.strip():
                    if response.status_code == 200:
                        assert "jobs" in data
                        assert isinstance(data["jobs"], list)
                        assert "total" in data
                        assert isinstance(data["total"], int)
                        assert data["total"] >= 0

                # Invalid statuses should return error
                if response.status_code == 500:
                    assert "error" in data

    @given(st.uuids())
    @settings(max_examples=30, deadline=5000)
    def test_job_not_found_response_structure(self, job_id):
        """Property: GET /api/jobs/<id> returns consistent 404 structure.

        For any job ID that doesn't exist, the response must contain:
        - HTTP 404 status
        - 'error' field with descriptive message
        """
        import importlib

        mock_queue = MagicMock()
        mock_queue.get_job = AsyncMock(return_value=None)

        mock_provider = MagicMock()
        mock_storage = MagicMock()

        app_module = importlib.import_module("deepr.api.app")

        # Pin the lazy provider resolver so the property holds without an
        # ambient OPENAI_API_KEY (see the `client` fixture for the rationale).
        resolved_provider = MagicMock()
        resolved_provider.resolve.return_value = "openai"

        with (
            patch.object(app_module, "queue", mock_queue),
            patch.object(app_module, "provider", mock_provider),
            patch.object(app_module, "storage", mock_storage),
            patch.object(app_module, "_provider_resolver", resolved_provider),
            patch.object(app_module, "_allow_unauthenticated_loopback", True),
        ):
            app_module.app.config["TESTING"] = True

            with app_module.app.test_client() as client:
                response = client.get(f"/api/jobs/{job_id}")

                assert response.status_code == 404
                data = json.loads(response.data)
                assert "error" in data
                assert isinstance(data["error"], str)
                assert len(data["error"]) > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
