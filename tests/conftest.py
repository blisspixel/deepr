"""Pytest configuration and fixtures.

This module provides shared test infrastructure for the Deepr test suite:
- Mock providers, storage, and queue fixtures
- Environment variable mocking
- Sample data fixtures
- Hypothesis profile for CI stability

The fixtures are designed to enable comprehensive testing without
making actual API calls or incurring costs.
"""

import os
import tempfile
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest
from hypothesis import HealthCheck
from hypothesis import settings as hypothesis_settings

_METERED_CREDENTIAL_ENV_VARS = (
    "OPENAI_API_KEY",
    "CODEX_API_KEY",
    "CODEX_ACCESS_TOKEN",
    "ANTHROPIC_API_KEY",
    "XAI_API_KEY",
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "AZURE_OPENAI_KEY",
    "AZURE_OPENAI_API_KEY",
    "AZURE_FOUNDRY_API_KEY",
    "AZURE_PROJECT_ENDPOINT",
    "ANTIGRAVITY_API_KEY",
    "KIRO_API_KEY",
    "OPENROUTER_API_KEY",
)
_QUARANTINE_PREFIX = "DEEPR_QUARANTINED_"

# Test modules import application surfaces during collection, before autouse
# fixtures can redirect cost state. Keep that phase away from a developer's
# canonical ledger and any previously registered checkout-local spend policy.
_COLLECTION_COST_ROOT = tempfile.TemporaryDirectory(prefix="deepr-pytest-costs-")
os.environ["DEEPR_COST_DATA_DIR"] = _COLLECTION_COST_ROOT.name

# Unit and property collection must be independent of developer credentials and
# both workspace and per-user dotenv files. The integration subtree restores
# dotenv loading only after the explicit live-test opt-in is present.
if os.getenv("DEEPR_RUN_LIVE_TESTS") != "1":
    os.environ["PYTHON_DOTENV_DISABLED"] = "1"
    for _credential_name in _METERED_CREDENTIAL_ENV_VARS:
        os.environ.pop(_credential_name, None)
        os.environ.pop(_QUARANTINE_PREFIX + _credential_name, None)
    os.environ.pop("DEEPR_MAX_SPEND_CEILING_USD", None)

# Suppress slow-generation health checks globally - property tests use complex
# strategies (nested dicts, filtered text) that can be slow on CI/Windows.
hypothesis_settings.register_profile(
    "ci",
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much],
    deadline=None,
)
hypothesis_settings.load_profile("ci")


# =============================================================================
# PYTEST CONFIGURATION
# =============================================================================


def pytest_configure(config):
    """Register custom markers for test categorization."""
    config.addinivalue_line("markers", "property: marks tests as property-based tests (Hypothesis)")
    config.addinivalue_line("markers", "security: marks tests as security-focused tests")


# =============================================================================
# DIRECTORY FIXTURES
# =============================================================================


@pytest.fixture(autouse=True)
def _isolate_cost_data(tmp_path, monkeypatch):
    """Keep every test's cost state away from the user's real ledger.

    The canonical cost ledger and cost dashboard default to CWD-relative
    paths (data/costs/...). Tests run from the repo root, so any test that
    exercised cost recording was appending fabricated cost events to the
    developer's real append-only ledger - inflating `costs show` with
    fake spend (caught during live validation). DEEPR_COST_DATA_DIR is
    honored by both components; point it at a per-test tmp dir.
    """
    cost_root = tmp_path.parent / f"{tmp_path.name}-costs"
    monkeypatch.setenv("DEEPR_COST_DATA_DIR", str(cost_root))
    monkeypatch.delenv("DEEPR_MAX_SPEND_CEILING_USD", raising=False)


@pytest.fixture(autouse=True)
def _reset_cost_safety_singleton():
    """Keep in-memory reservations and their ledger path test-local."""
    from deepr.experts.cost_safety import reset_cost_safety_manager

    reset_cost_safety_manager()
    yield
    reset_cost_safety_manager()


@pytest.fixture(autouse=True)
def _isolate_capacity_data(tmp_path, monkeypatch):
    """Keep local and plan admission state out of tests unless a test opts in."""
    monkeypatch.setenv("DEEPR_CAPACITY_DATA_DIR", str(tmp_path / "capacity"))


@pytest.fixture(autouse=True)
def _isolate_budget_env(monkeypatch):
    """Keep the developer's real .env spend caps out of the suite.

    deepr loads .env on import, so DEEPR_MAX_COST_* values set on the dev
    machine (e.g. the $1/day validation caps) silently override the
    defaults and config-file values tests assert. Same isolation class as
    the ledger fixture above. Tests that exercise the env caps set them
    explicitly via monkeypatch, which runs after this and wins.
    """
    monkeypatch.delenv("DEEPR_MCP_ADVERTISE_FULL_TOOL_LIST", raising=False)
    for var in (
        "DEEPR_MAX_COST_PER_JOB",
        "DEEPR_MAX_COST_PER_DAY",
        "DEEPR_MAX_COST_PER_WEEK",
        "DEEPR_MAX_COST_PER_MONTH",
        "DEEPR_PER_JOB_LIMIT",
        "DEEPR_DAILY_LIMIT",
        "DEEPR_WEEKLY_LIMIT",
        "DEEPR_MONTHLY_LIMIT",
    ):
        monkeypatch.delenv(var, raising=False)


@pytest.fixture(autouse=True)
def _isolate_operator_budget(tmp_path, monkeypatch, _isolate_cost_data):
    """Give tests explicit paid authority without reading the user's budget."""
    import hashlib
    import json

    from deepr.observability.cost_ledger import CostLedger, current_cost_state_id
    from deepr.observability.provider_account_controls import PaidApiAccountEvidence, ProviderAccountEvidenceStore
    from deepr.observability.provider_billing import (
        BillingEvidenceStore,
        LoadedBillingImport,
        ProviderBillingImport,
        locked_ledger_snapshot,
        reconcile_billing,
    )

    observed_at = datetime.now(UTC)
    freeze_id = "unit_test_bootstrap_freeze"
    evidence_ids = []
    store = ProviderAccountEvidenceStore()
    ledger_snapshot = locked_ledger_snapshot(CostLedger())
    for provider in (
        "openai",
        "anthropic",
        "xai",
        "gemini",
        "google",
        "azure",
        "azure_openai",
        "skill",
        "pending",
    ):
        document = ProviderBillingImport.model_validate(
            {
                "schema_version": "deepr-provider-billing-import-v1",
                "kind": "deepr.costs.provider_billing_import",
                "provider": provider,
                "billing_scope": {
                    "scope_ref": f"test-{provider}-scope",
                    "account_id": f"test-{provider}-account",
                },
                "statement": {
                    "statement_id": f"test-{provider}-statement",
                    "status": "final",
                    "complete": True,
                    "period_start": (observed_at - timedelta(days=365)).isoformat(),
                    "period_end": (observed_at + timedelta(hours=1)).isoformat(),
                    "currency": "USD",
                    "source_posture": "provider_api",
                    "net_total_usd": "0",
                },
                "lines": [
                    {
                        "line_id": f"test-{provider}-zero-line",
                        "category": "metered_api",
                        "capacity_class": "api_metered",
                        "usage_start": observed_at.isoformat(),
                        "usage_end": observed_at.isoformat(),
                        "charge_usd": "0",
                        "credit_usd": "0",
                        "adjustment_usd": "0",
                        "tax_usd": "0",
                        "net_usd": "0",
                    }
                ],
            }
        )
        normalized_payload = json.dumps(
            document.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        ).encode()
        source_sha256 = hashlib.sha256(normalized_payload).hexdigest()
        loaded = LoadedBillingImport(
            document=document,
            source_sha256=source_sha256,
            normalized_sha256=source_sha256,
            normalized_bytes=normalized_payload,
        )
        report = reconcile_billing(loaded, ledger_snapshot)
        BillingEvidenceStore(store.root).store(loaded, report)
        report_payload = json.dumps(
            report.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        ).encode()
        reconciliation_sha256 = hashlib.sha256(report_payload).hexdigest()
        evidence_id, _path = store.store(
            PaidApiAccountEvidence(
                schema_version="deepr-paid-api-account-evidence-v1",
                kind="deepr.costs.paid_api_account_evidence",
                provider=provider,
                account_id=f"test-{provider}-account",
                scope_ref=f"test-{provider}-scope",
                credential_fingerprint="sha256:" + "3" * 64,
                freeze_id=freeze_id,
                freeze_frozen_at=observed_at.isoformat(),
                observed_at=observed_at.isoformat(),
                valid_until=(observed_at + timedelta(hours=12)).isoformat(),
                source_posture="provider_api",
                source_evidence_sha256=source_sha256,
                billing_reconciliation_sha256=reconciliation_sha256,
                control_mode="hard_monthly_limit",
                currency="USD",
                overage_enabled=False,
                hard_monthly_limit_usd="5.00",
            )
        )
        evidence_ids.append(evidence_id)

    # Keep the injected control file outside a test's caller-supplied input
    # root. Folder-ingestion tests must see only the files they created.
    budget_path = tmp_path.parent / f"{tmp_path.name}-operator-budget.json"
    budget_path.write_text(
        json.dumps(
            {
                "monthly_limit": 5.0,
                "paid_api_frozen": False,
                "paid_api_authorization": {
                    "authority": "verified_by_deepr",
                    "evidence_ids": evidence_ids,
                    "valid_until": (observed_at + timedelta(hours=12)).isoformat(),
                    "recovered_freeze_id": freeze_id,
                    "recovered_frozen_at": observed_at.isoformat(),
                    "cost_state_id": current_cost_state_id(),
                },
                "current_month": "2026-07",
                "monthly_spending": 0.0,
                "history": [],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("DEEPR_BUDGET_FILE", str(budget_path))


@pytest.fixture(autouse=True)
def _bind_default_paid_test_provider(_isolate_operator_budget, monkeypatch):
    """Give generic cap tests an explicit provider context without production fallback."""
    from deepr.core.cost_caps import paid_api_provider_scope
    from deepr.observability import provider_account_controls
    from deepr.observability.provider_account_controls import ProviderAccountBinding

    def trust_test_evidence(evidence):
        del evidence

    def resolve_test_binding(provider):
        return ProviderAccountBinding(
            provider=provider,
            account_id=f"test-{provider}-account",
            scope_ref=f"test-{provider}-scope",
            credential_fingerprint="sha256:" + "3" * 64,
        )

    monkeypatch.setattr(
        provider_account_controls,
        "_verify_authenticated_account_evidence_source",
        trust_test_evidence,
    )
    monkeypatch.setattr(
        provider_account_controls,
        "_resolve_current_provider_account_binding",
        resolve_test_binding,
    )

    with paid_api_provider_scope("openai"):
        yield


@pytest.fixture(autouse=True)
def _isolate_runtime_data_root(tmp_path, monkeypatch):
    """Keep tests out of the user's real runtime and expert stores.

    ``DEEPR_DATA_DIR`` roots the local queue and expert store. Without this
    isolation, no-path CLI and library calls can write into the workspace queue
    or the user's experts. Point the entire runtime root at a per-test temp
    directory. Resolution tests may override the variables with ``monkeypatch``
    after this fixture and their values win.
    """
    runtime_root = tmp_path / "data"
    # The explicit experts path takes precedence over DEEPR_DATA_DIR. Never
    # inherit a shared expert store from a developer shell or test launcher.
    monkeypatch.delenv("DEEPR_EXPERTS_PATH", raising=False)
    monkeypatch.setenv("DEEPR_DATA_DIR", str(runtime_root))
    monkeypatch.setenv("DEEPR_QUEUE_DB_PATH", str(runtime_root / "queue" / "research_queue.db"))


@pytest.fixture(autouse=True)
def _reset_settings_singleton():
    """Reset the typed-settings singleton around every test.

    get_settings() caches a process-wide Settings instance. Without a reset, a
    value loaded by one test leaks into later ones - e.g. a test that sets
    DEEPR_REPORTS_PATH would not see it reflected if an earlier test had already
    loaded the singleton. Resetting before and after each test makes
    get_settings() reflect the test's own env (the lazy reload happens on the
    next access), matching the fresh-read semantics callers rely on and the
    reports-root unification guarantee depends on. This is the standard
    test-hygiene for a cached config singleton, and the enabler for migrating
    load_config() callers onto get_settings() (Phase Q1.1).
    """
    from deepr.core.settings import Settings

    Settings.reset()
    yield
    Settings.reset()


@pytest.fixture
def temp_dir(tmp_path):
    """Provide temporary directory for tests.

    Creates a fresh temporary directory for each test that needs
    isolated file system operations.
    """
    return tmp_path


# =============================================================================
# ENVIRONMENT FIXTURES
# =============================================================================


@pytest.fixture
def mock_env(monkeypatch):
    """Mock environment variables for OpenAI testing.

    Sets up a complete test environment with fake API keys
    to prevent accidental real API calls.
    """
    test_env = {
        "DEEPR_PROVIDER": "openai",
        "OPENAI_API_KEY": "sk-test-key-not-real",
        "DEEPR_STORAGE": "local",
        "DEEPR_REPORTS_PATH": "./test_reports",
        "DEEPR_ENVIRONMENT": "local",
        "DEEPR_DEBUG": "true",
    }

    for key, value in test_env.items():
        monkeypatch.setenv(key, value)

    return test_env


@pytest.fixture
def mock_azure_env(monkeypatch):
    """Mock Azure environment variables.

    Sets up Azure-specific configuration for testing
    Azure OpenAI provider integration.
    """
    test_env = {
        "DEEPR_PROVIDER": "azure",
        "AZURE_OPENAI_KEY": "test-azure-key-not-real",
        "AZURE_OPENAI_ENDPOINT": "https://test.openai.azure.com/",
        "AZURE_DEPLOYMENT_O3": "test-o3-deployment",
        "AZURE_DEPLOYMENT_O4_MINI": "test-o4-mini-deployment",
        "DEEPR_STORAGE": "local",
        "DEEPR_ENVIRONMENT": "local",
    }

    for key, value in test_env.items():
        monkeypatch.setenv(key, value)

    return test_env


# =============================================================================
# MOCK PROVIDER FIXTURES
# =============================================================================


@pytest.fixture
def mock_provider():
    """Create a mock DeepResearchProvider.

    Provides a fully mocked provider that simulates API responses
    without making real network calls. All async methods return
    sensible defaults.

    Returns:
        AsyncMock configured as a DeepResearchProvider
    """
    from deepr.providers.base import DeepResearchProvider

    provider = AsyncMock(spec=DeepResearchProvider)
    # Cost-bound research needs an explicit adapter pricing identity. Production
    # providers fall back to their concrete class name.
    provider.provider_name = "openai"
    provider.provider_key = "openai"

    # Configure submit_research to return a job ID
    provider.submit_research = AsyncMock(return_value="job-test-12345")

    # Configure get_status to return a completed response
    mock_response = MagicMock()
    mock_response.status = "completed"
    mock_response.text = "Test research results"
    mock_response.metadata = {"report_title": "Test Report"}
    provider.get_status = AsyncMock(return_value=mock_response)

    # Configure cancel_job
    provider.cancel_job = AsyncMock(return_value=True)

    # Configure vector store operations
    provider.delete_vector_store = AsyncMock(return_value=True)

    # Configure file operations
    mock_file = MagicMock()
    mock_file.id = "file-test-12345"
    provider.upload_file = AsyncMock(return_value=mock_file)

    return provider


@pytest.fixture
def mock_storage():
    """Create a mock StorageBackend.

    Provides a fully mocked storage backend for testing
    without actual file system or cloud storage operations.

    Returns:
        AsyncMock configured as a StorageBackend
    """
    storage = AsyncMock()

    # Configure save_report
    storage.save_report = AsyncMock(return_value=True)

    # Configure get_content_type
    storage.get_content_type = MagicMock(return_value="text/markdown")

    # Configure load operations
    storage.load_report = AsyncMock(return_value="# Test Report\n\nContent here.")

    return storage


@pytest.fixture
def mock_document_manager():
    """Create a mock DocumentManager.

    Provides a fully mocked document manager for testing
    document upload and vector store creation.

    Returns:
        MagicMock configured as a DocumentManager
    """
    doc_manager = MagicMock()

    # Configure upload_documents to return file IDs
    doc_manager.upload_documents = AsyncMock(return_value=["file-1", "file-2"])

    # Configure create_vector_store
    mock_vector_store = MagicMock()
    mock_vector_store.id = "vs-test-12345"
    doc_manager.create_vector_store = AsyncMock(return_value=mock_vector_store)

    return doc_manager


@pytest.fixture
def mock_report_generator():
    """Create a mock ReportGenerator.

    Provides a fully mocked report generator for testing
    report generation without actual document processing.

    Returns:
        MagicMock configured as a ReportGenerator
    """
    generator = MagicMock()

    # Configure extract_text_from_response
    generator.extract_text_from_response = MagicMock(return_value="# Research Results\n\nFindings here.")

    # Configure generate_reports
    generator.generate_reports = AsyncMock(
        return_value={
            "md": "# Report\n\nContent",
            "html": "<h1>Report</h1><p>Content</p>",
        }
    )

    return generator


@pytest.fixture
def mock_cost_safety_manager():
    """Create a mock CostSafetyManager.

    Provides a mocked cost safety manager that approves all
    operations by default. Can be configured per-test for
    budget limit testing.

    Returns:
        MagicMock configured as a CostSafetyManager
    """
    manager = MagicMock()

    # Default: allow all operations
    manager.check_operation = MagicMock(return_value=(True, "Approved", False))

    # Configure record_cost
    manager.record_cost = MagicMock()

    # Configure get_session_cost
    manager.get_session_cost = MagicMock(return_value=0.0)

    return manager


# =============================================================================
# RESEARCH ORCHESTRATOR FIXTURE
# =============================================================================


@pytest.fixture
def mock_orchestrator(mock_provider, mock_storage, mock_document_manager, mock_report_generator):
    """Create a ResearchOrchestrator with all dependencies mocked.

    This fixture assembles a complete orchestrator instance with
    mocked dependencies, ready for unit testing orchestration logic.

    Args:
        mock_provider: Mocked provider fixture
        mock_storage: Mocked storage fixture
        mock_document_manager: Mocked document manager fixture
        mock_report_generator: Mocked report generator fixture

    Returns:
        ResearchOrchestrator with mocked dependencies
    """
    from deepr.core.research import ResearchOrchestrator

    return ResearchOrchestrator(
        provider=mock_provider,
        storage=mock_storage,
        document_manager=mock_document_manager,
        report_generator=mock_report_generator,
        system_message="Test system message for unit tests.",
    )


# =============================================================================
# SAMPLE DATA FIXTURES
# =============================================================================


@pytest.fixture
def sample_research_job():
    """Provide sample research job for testing.

    Creates a ResearchJob instance with typical values
    for testing queue and job management functionality.
    """
    from deepr.queue import JobStatus, ResearchJob

    return ResearchJob(
        id="test-job-001",
        prompt="Test research prompt",
        model="o3-deep-research",
        status=JobStatus.QUEUED,
        priority=5,
    )


@pytest.fixture
def sample_expert_profile():
    """Provide sample expert profile for testing.

    Creates an ExpertProfile instance with typical values
    for testing expert management functionality.
    """
    from deepr.experts.profile import ExpertProfile

    return ExpertProfile(
        name="Test Expert",
        vector_store_id="vs-test-12345",
        description="A test expert for unit testing",
        domain="Software Testing",
        domain_velocity="medium",
        total_documents=5,
        conversations=10,
        research_triggered=3,
        total_research_cost=2.50,
    )


@pytest.fixture
def sample_research_request():
    """Provide sample research request data.

    Returns a dictionary with typical research request
    parameters for testing submission logic.
    """
    return {
        "prompt": "What are the best practices for Python testing?",
        "model": "o3-deep-research",
        "enable_web_search": True,
        "enable_code_interpreter": False,
        "budget_limit": 1.00,
    }


# =============================================================================
# CLI TESTING FIXTURES
# =============================================================================


@pytest.fixture
def cli_runner():
    """Provide Click CLI test runner.

    Creates a CliRunner instance for testing CLI commands
    in isolation without actual terminal interaction.
    """
    from click.testing import CliRunner

    return CliRunner()


@pytest.fixture
def mock_cli_context(mock_env, mock_provider, mock_storage):
    """Create a mock CLI context with all dependencies.

    Sets up the environment and mocks needed for CLI
    command testing.
    """
    return {
        "env": mock_env,
        "provider": mock_provider,
        "storage": mock_storage,
    }


# =============================================================================
# API TESTING FIXTURES
# =============================================================================


@pytest.fixture
def api_client():
    """Provide Flask test client for API testing.

    Creates a test client for the Flask API application
    with testing mode enabled.

    Note: The API module uses module-level globals (queue, provider, storage)
    that are initialized at import time. Tests should use patch.object()
    to mock these globals as needed.
    """
    from deepr.api.app import app

    app.config["TESTING"] = True

    with app.test_client() as client:
        yield client


@pytest.fixture
def api_headers():
    """Provide standard API request headers.

    Returns headers commonly used in API requests
    for consistent testing.
    """
    return {
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
