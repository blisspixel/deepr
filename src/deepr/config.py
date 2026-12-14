"""Configuration management for Deepr."""

import json
import logging
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from dotenv import dotenv_values, load_dotenv, set_key
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def default_data_dir() -> Path:
    """Stable, per-user data home used when DEEPR_DATA_DIR is unset.

    Resolved at runtime from the user's home (``~/.deepr``) so the CLI works
    from ANY directory - not the old CWD-relative ``data`` that only resolved
    inside a checkout. No username is hard-coded; point ``DEEPR_DATA_DIR`` at a
    synced folder (OneDrive/Dropbox/iCloud) to share experts across machines.

    If the home directory cannot be determined (no HOME/USERPROFILE - rare, but
    happens under stripped environments and some CI/container setups), fall back
    to a CWD-local ``.deepr`` so the CLI keeps running instead of hard-crashing
    on import.
    """
    try:
        return Path.home() / ".deepr"
    except (RuntimeError, OSError):
        return Path(".deepr")


def runtime_data_root() -> Path:
    """Root for runtime artifacts that historically live under repo-local data.

    ``DEEPR_DATA_DIR`` relocates queues, benchmarks, audit logs,
    observability artifacts, and several operational databases. Reports use
    the separate ``DEEPR_REPORTS_PATH`` contract. A synced runtime root
    requires sequential use because these files do not support concurrent
    cross-device merging. When the variable is unset, keep the long-standing
    CWD-local ``data`` default. This differs from ``default_data_dir()``,
    which is used for per-user global config and expert discovery.
    """
    configured = os.getenv("DEEPR_DATA_DIR")
    return Path(configured) if configured else Path("data")


def runtime_data_path(*parts: str) -> Path:
    """Build a path below ``runtime_data_root()``."""
    return runtime_data_root().joinpath(*parts)


def queue_db_path() -> str:
    """Resolve the local research queue without breaking legacy installs.

    An explicit queue path has highest priority. A configured runtime data root
    owns the queue beneath ``queue/research_queue.db``. When neither variable
    is set, preserve the long-standing checkout-relative queue location.
    """
    explicit = os.getenv("DEEPR_QUEUE_DB_PATH")
    if explicit:
        return explicit
    if os.getenv("DEEPR_DATA_DIR"):
        return str(runtime_data_path("queue", "research_queue.db"))
    return "queue/research_queue.db"


def configuration_env_path(*, local: bool = False) -> Path:
    """Return the startup write target, or an explicitly requested local file."""
    if local:
        return Path.cwd() / ".env"
    return Path(load_configuration_environment().selected_file)


@dataclass(frozen=True)
class ConfigurationEnvironment:
    """File observations and variable origins, never their credential values."""

    loaded_files: tuple[str, ...] = ()
    missing_files: tuple[str, ...] = ()
    variables: dict[str, str] = field(default_factory=dict)
    disabled: bool = False
    selected_file: str = ""
    user_file: str = ""


_configuration_environment: ConfigurationEnvironment | None = None


def load_configuration_environment() -> ConfigurationEnvironment:
    """Load explicit then user dotenv files once, before startup key quarantine.

    Repeated Settings/AppConfig access must never put removed keys back. A
    running process therefore requires a restart to read changed dotenv files.
    Process variables, including deliberately empty ones, keep precedence.
    """
    global _configuration_environment
    if _configuration_environment is not None:
        return _configuration_environment
    # Bind selection before dotenv can introduce a selector or cwd can change.
    user_file = (default_data_dir() / ".env").resolve()
    selector = os.getenv("DEEPR_ENV_FILE")
    selected_file = Path(selector).expanduser().resolve() if selector else user_file
    if os.getenv("PYTHON_DOTENV_DISABLED", "").casefold() in {"1", "true", "t", "yes", "y"}:
        _configuration_environment = ConfigurationEnvironment(
            disabled=True, selected_file=str(selected_file), user_file=str(user_file)
        )
        return _configuration_environment
    paths = dict.fromkeys((selected_file, user_file))
    loaded: list[str] = []
    missing: list[str] = []
    variables: dict[str, str] = {}
    for path in paths:
        if not path.is_file():
            missing.append(str(path))
            continue
        values = dotenv_values(path, interpolate=False)
        prior = set(os.environ)
        load_dotenv(path, override=False)
        loaded.append(str(path))
        for name, value in values.items():
            if value is not None and name in os.environ:
                variables.setdefault(name, "env" if name in prior else f"file:{path}")
    _configuration_environment = ConfigurationEnvironment(
        tuple(loaded), tuple(missing), variables, selected_file=str(selected_file), user_file=str(user_file)
    )
    return _configuration_environment


def environment_variable_source(name: str) -> str:
    """Return a variable's startup origin without exposing its value."""
    return load_configuration_environment().variables.get(name, "env")


def configuration_source_summary() -> str:
    """Describe the dotenv files actually read, or why none were read."""
    observed = load_configuration_environment()
    if observed.disabled:
        return "Dotenv loading disabled (PYTHON_DOTENV_DISABLED)"
    summary = "Dotenv files: " + (", ".join(observed.loaded_files) or "none loaded")
    if observed.missing_files:
        summary += "; not found: " + ", ".join(observed.missing_files)
    return summary


def read_configuration_env_file(path: Path) -> dict[str, str]:
    """Parse existing dotenv syntax without changing the process environment."""
    return {name: value for name, value in dotenv_values(path, interpolate=False).items() if value is not None}


def ensure_configuration_env_file(path: Path, example: Path | None = None) -> bool:
    """Create a private configuration file; never replace an existing file."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return False
    with os.fdopen(descriptor, "w", encoding="utf-8") as target:
        text = (
            example.read_text(encoding="utf-8")
            if example is not None and example.is_file()
            else "# Deepr configuration\n"
        )
        target.write(text)
    return True


def _tighten_private_env_permissions(path: Path) -> None:
    if os.name == "nt":
        return
    try:
        if path.parent.resolve() == default_data_dir().resolve():
            os.chmod(path.parent, 0o700)
    except OSError:
        pass
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def upsert_configuration_env_file(path: Path, updates: dict[str, str]) -> None:
    """Preserve other dotenv entries/comments and round-trip literal quotes."""
    if path.is_symlink():
        raise ValueError("Refusing to write configuration into a symlinked .env path")
    ensure_configuration_env_file(path)
    _tighten_private_env_permissions(path)
    for name, value in updates.items():
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name) is None:
            raise ValueError("Configuration keys must be environment variable names")
        if any(ch in value for ch in ("\r", "\n", "\x00")):
            raise ValueError("Configuration values must not contain newlines or NUL bytes")
        literal = value
        if re.fullmatch(r"[A-Za-z0-9_./:@+\-]+", value) is None:
            escaped = value.replace("\\", "\\\\").replace("'", "\\'")
            literal = f"'{escaped}'"
        set_key(path, name, literal, quote_mode="never", encoding="utf-8")
    _tighten_private_env_permissions(path)


load_configuration_environment()


def accepted_benchmark_task_model(config_task: str, model_key: object) -> tuple[str, str] | None:
    """Return a saved best_value when it may replace a shipped task default.

    Deep research still requires a model name containing ``deep-research``.
    That name check is not a lifecycle check. The id must also be a
    registered capability that automatic routing may select, so a shut-down
    id such as ``o3-deep-research`` or an unregistered name such as bare
    ``grok-4`` cannot become the task default.
    """
    if not isinstance(model_key, str) or "/" not in model_key:
        return None
    provider, model = model_key.split("/", 1)
    if config_task == "deep_research" and "deep-research" not in model:
        return None
    # Local import: provider modules also load this configuration module.
    from deepr.providers.registry import get_model_capability, is_auto_selectable

    if get_model_capability(provider, model) is None or not is_auto_selectable(provider, model):
        return None
    return provider, model


class ProviderConfig(BaseModel):
    """Configuration for AI provider (OpenAI or Azure)."""

    model_config = ConfigDict(validate_default=True)

    type: Literal["openai", "azure", "azure-foundry"] = Field(
        default="openai", description="Provider type: openai, azure, or azure-foundry"
    )

    # OpenAI Configuration
    openai_api_key: str | None = Field(default=None, description="OpenAI API key")
    openai_base_url: str | None = Field(default=None, description="Custom OpenAI base URL")
    openai_organization: str | None = Field(default=None, description="OpenAI organization ID")

    # Azure Configuration
    azure_api_key: str | None = Field(default=None, description="Azure OpenAI API key")
    azure_endpoint: str | None = Field(default=None, description="Azure OpenAI endpoint URL")
    azure_api_version: str = Field(default="2024-10-01-preview", description="Azure OpenAI API version")
    azure_use_managed_identity: bool = Field(default=False, description="Use Azure Managed Identity for authentication")

    # Azure AI Foundry Configuration
    azure_foundry_endpoint: str | None = Field(default=None, description="Azure AI Foundry project endpoint URL")
    azure_foundry_deep_research_deployment: str = Field(
        default="gpt-6.2-sol", description="Azure Foundry deep research model deployment"
    )
    azure_foundry_gpt_deployment: str = Field(default="gpt-4.1", description="Azure Foundry GPT model deployment")
    azure_foundry_bing_resource: str | None = Field(
        default=None, description="Azure Foundry Bing grounding connection name"
    )

    # Model/Deployment Mappings
    default_model: str = Field(default="grok-4.3", description="Default model to use")
    model_mappings: dict[str, str] = Field(
        default_factory=dict, description="Model key to deployment name mappings (Azure)"
    )

    # Dual Provider Configuration
    default_provider: str = Field(default="xai", description="Default provider for general operations")
    deep_research_provider: str = Field(default="openai", description="Provider for deep research operations")
    deep_research_model: str = Field(default="gpt-6.2-sol", description="Model for deep research")

    # Task-specific model mappings
    # Maps task types to (provider, model) tuples
    TASK_MODEL_MAP: dict[str, tuple] = {
        "quick_lookup": ("xai", "grok-4.3"),  # Fast, cheap fact checks
        "fact_check": ("xai", "grok-4.3"),  # Fact verification
        "deep_research": ("openai", "gpt-6.2-sol"),  # Current research default
        "synthesis": ("openai", "gpt-6.2-sol"),  # Knowledge synthesis
        "chat": ("openai", "gpt-6.2-sol"),  # Expert chat
        "planning": ("openai", "gpt-6.2-sol"),  # Research planning
        "documentation": ("openai", "gpt-6.2-sol"),  # Doc generation
        "strategy": ("openai", "gpt-6.2-sol"),  # Strategic analysis
    }

    @model_validator(mode="after")
    def _apply_benchmark_preferences(self) -> "ProviderConfig":
        """Override TASK_MODEL_MAP from benchmark results if available.

        Reads routing_preferences.json and may override a task with its
        best_value model when that id is a registered capability that
        automatic routing may select and the provider key is set. A
        shut-down, preview-only, or unregistered id leaves the shipped
        default.
        Env var DEEPR_DEEP_RESEARCH_MODEL takes priority for deep_research.
        """
        use_benchmark_routing = os.getenv("DEEPR_USE_BENCHMARK_ROUTING", "true").lower() in {"1", "true", "yes", "on"}
        if not use_benchmark_routing:
            return self

        prefs_path = runtime_data_path("benchmarks", "routing_preferences.json")
        if not prefs_path.exists():
            return self
        try:
            data = json.loads(prefs_path.read_text(encoding="utf-8"))
            task_prefs = data.get("task_preferences", {})
        except Exception as exc:
            _logger = logging.getLogger(__name__)
            _logger.warning("Could not load benchmark preferences for config: %s", exc)
            return self

        # Map config task types to benchmark task types
        config_to_bench = {
            "deep_research": "comprehensive_research",
            "synthesis": "synthesis",
            "chat": "reasoning",
            "planning": "reasoning",
            "documentation": "technical_docs",
            "quick_lookup": "quick_lookup",
            "fact_check": "quick_lookup",
            "strategy": "multi_source_synthesis",
        }

        # Provider -> env var mapping (inlined to avoid circular import)
        provider_env = {
            "openai": "OPENAI_API_KEY",
            "xai": "XAI_API_KEY",
            "gemini": "GEMINI_API_KEY",
            "anthropic": "ANTHROPIC_API_KEY",
            "azure-foundry": "AZURE_PROJECT_ENDPOINT",
        }

        for config_task, bench_task in config_to_bench.items():
            # Env var override for deep_research takes priority
            if config_task == "deep_research" and os.getenv("DEEPR_DEEP_RESEARCH_MODEL"):
                continue
            preference = task_prefs.get(bench_task)
            if not isinstance(preference, dict):
                continue
            chosen = accepted_benchmark_task_model(config_task, preference.get("best_value", ""))
            if chosen is None:
                continue
            provider, model = chosen
            env_var = provider_env.get(provider)
            if env_var and os.environ.get(env_var):
                self.TASK_MODEL_MAP[config_task] = (provider, model)

        return self

    def get_model_for_task(self, task_type: str) -> tuple:
        """Get optimal (provider, model) for a task type.

        Args:
            task_type: One of quick_lookup, fact_check, deep_research,
                      synthesis, chat, planning, documentation, strategy

        Returns:
            Tuple of (provider, model) for the task
        """
        if task_type in self.TASK_MODEL_MAP:
            return self.TASK_MODEL_MAP[task_type]
        # Default fallback
        return (self.default_provider, self.default_model)

    @field_validator("default_provider", mode="before")
    @classmethod
    def validate_default_provider(cls, v: Any) -> str:
        """Load default provider from environment."""
        return os.getenv("DEEPR_DEFAULT_PROVIDER", v) if v else os.getenv("DEEPR_DEFAULT_PROVIDER", "xai")

    @field_validator("default_model", mode="before")
    @classmethod
    def validate_default_model(cls, v: Any) -> str:
        """Load default model from environment."""
        return os.getenv("DEEPR_DEFAULT_MODEL", v) if v else os.getenv("DEEPR_DEFAULT_MODEL", "grok-4.3")

    @field_validator("deep_research_provider", mode="before")
    @classmethod
    def validate_deep_research_provider(cls, v: Any) -> str:
        """Load deep research provider from environment."""
        return (
            os.getenv("DEEPR_DEEP_RESEARCH_PROVIDER", v) if v else os.getenv("DEEPR_DEEP_RESEARCH_PROVIDER", "openai")
        )

    @field_validator("deep_research_model", mode="before")
    @classmethod
    def validate_deep_research_model(cls, v: Any) -> str:
        """Load deep research model from environment."""
        return os.getenv("DEEPR_DEEP_RESEARCH_MODEL", v) if v else os.getenv("DEEPR_DEEP_RESEARCH_MODEL", "gpt-6.2-sol")

    @model_validator(mode="after")
    def validate_api_keys(self) -> "ProviderConfig":
        """Validate API keys based on provider type."""
        if self.type == "openai" and not self.openai_api_key:
            self.openai_api_key = os.getenv("OPENAI_API_KEY")
        if self.type == "azure":
            if not self.azure_use_managed_identity and not self.azure_api_key:
                self.azure_api_key = os.getenv("AZURE_OPENAI_KEY")
            if not self.azure_endpoint:
                self.azure_endpoint = os.getenv("AZURE_OPENAI_ENDPOINT") or None
        if self.type == "azure-foundry":
            if not self.azure_foundry_endpoint:
                self.azure_foundry_endpoint = os.getenv("AZURE_PROJECT_ENDPOINT")
            if not self.azure_foundry_bing_resource:
                self.azure_foundry_bing_resource = os.getenv("AZURE_BING_RESOURCE_NAME")
        return self


class StorageConfig(BaseModel):
    """Configuration for storage backend (local or Azure Blob)."""

    model_config = ConfigDict(validate_default=True)

    type: Literal["local", "blob"] = Field(default="local", description="Storage type: local or blob")

    # Local Storage Configuration
    local_path: str = Field(default="data/reports", description="Local storage directory path")

    # Azure Blob Storage Configuration
    azure_connection_string: str | None = Field(default=None, description="Azure Storage connection string")
    azure_account_url: str | None = Field(default=None, description="Azure Storage account URL (for managed identity)")
    azure_container: str = Field(default="reports", description="Azure Blob container name")
    azure_use_managed_identity: bool = Field(default=False, description="Use Azure Managed Identity for storage")

    @model_validator(mode="after")
    def validate_azure_storage(self) -> "StorageConfig":
        """Validate Azure storage configuration."""
        if self.type == "blob":
            if not self.azure_use_managed_identity and not self.azure_connection_string:
                self.azure_connection_string = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
            if self.azure_use_managed_identity and not self.azure_account_url:
                self.azure_account_url = os.getenv("AZURE_STORAGE_ACCOUNT_URL")
        return self


class WebhookConfig(BaseModel):
    """Configuration for webhook server."""

    enabled: bool = Field(default=True, description="Enable webhook server")
    port: int = Field(default=5000, description="Webhook server port")
    # Default to loopback. The webhook server requires DEEPR_WEBHOOK_SECRET
    # on any non-loopback bind (see deepr/webhooks/server.py:create_webhook_server);
    # previously this defaulted to ``0.0.0.0`` so a worker process that
    # imported WebhookConfig without overriding ``host`` would attempt
    # to bind every interface - and would only refuse if the secret was
    # also unset. Defaulting to loopback is the safer baseline.
    host: str = Field(default="127.0.0.1", description="Webhook server host (use 127.0.0.1 for local-only)")

    # Ngrok Configuration (for local development)
    use_ngrok: bool = Field(default=False, description="Use ngrok tunnel for local development")
    ngrok_path: str = Field(default="ngrok", description="Path to ngrok executable")

    # Cloud Configuration
    public_url: str | None = Field(default=None, description="Public webhook URL (for cloud deployment)")


class ResearchConfig(BaseModel):
    """Configuration for research behavior."""

    # System Message
    system_message_file: str = Field(default="system_message.json", description="Path to system message configuration")

    # Output Configuration
    output_formats: list = Field(
        default=["txt", "md", "json", "docx"],
        description="Output formats to generate (txt, md, json, docx, pdf)",
    )
    generate_pdf: bool = Field(default=False, description="Generate PDF output")
    append_references: bool = Field(default=False, description="Append extracted references to reports")
    strip_inline_citations: bool = Field(default=True, description="Remove inline citations from output")

    # Job Management
    max_wait_time: int = Field(default=1800, description="Maximum wait time for jobs (seconds)")
    poll_interval: int = Field(default=30, description="Job polling interval (seconds)")
    retry_attempts: int = Field(default=5, description="Number of retry attempts for downloads")
    retry_delay: int = Field(default=30, description="Delay between retries (seconds)")

    # Batch Processing
    batch_pause_every: int = Field(default=5, description="Pause after N batch jobs")
    batch_pause_duration: int = Field(default=180, description="Batch pause duration (seconds)")


def learn_focus_topic_cost() -> float:
    from deepr.experts.constants import LEARN_FOCUS_MODEL, learn_topic_cost

    return learn_topic_cost(LEARN_FOCUS_MODEL)


class ExpertConfig(BaseModel):
    """Configuration for expert system."""

    model_config = ConfigDict(validate_default=True)

    # Curriculum Generation
    default_topics: int = Field(default=15, description="Default number of learning topics")
    deep_research_topics: int = Field(default=5, description="Number of deep research (campaign) topics")
    quick_research_topics: int = Field(default=10, description="Number of quick research (focus) topics")

    # Cost Estimates (averages based on actual model costs)
    deep_research_cost: float = Field(
        default=2.50,
        description="Conservative cost per deep research topic (CAMPAIGN mode; at least the campaign model's registry cost)",
    )
    quick_research_cost: float = Field(
        default_factory=learn_focus_topic_cost,
        description="Cost per quick research topic (FOCUS mode: the focus model's registry cost)",
    )

    # Synthesis
    auto_synthesis: bool = Field(default=True, description="Automatically synthesize knowledge after learning")
    synthesis_model: str = Field(default="gpt-6.2-sol", description="Model for knowledge synthesis")

    # Domain Velocity Defaults
    default_domain_velocity: str = Field(default="medium", description="Default domain velocity (slow/medium/fast)")

    @field_validator("default_topics", mode="before")
    @classmethod
    def validate_default_topics(cls, v: Any) -> int:
        """Load default topics from environment."""
        env_val = os.getenv("DEEPR_EXPERT_DEFAULT_TOPICS")
        return int(env_val) if env_val else (int(v) if v else 15)

    @field_validator("deep_research_topics", mode="before")
    @classmethod
    def validate_deep_topics(cls, v: Any) -> int:
        """Load deep research topics from environment."""
        env_val = os.getenv("DEEPR_EXPERT_DEEP_TOPICS")
        return int(env_val) if env_val else (int(v) if v else 5)

    @field_validator("quick_research_topics", mode="before")
    @classmethod
    def validate_quick_topics(cls, v: Any) -> int:
        """Load quick research topics from environment."""
        env_val = os.getenv("DEEPR_EXPERT_QUICK_TOPICS")
        return int(env_val) if env_val else (int(v) if v else 10)

    @field_validator("auto_synthesis", mode="before")
    @classmethod
    def validate_auto_synthesis(cls, v: Any) -> bool:
        """Load auto synthesis from environment."""
        env_val = os.getenv("DEEPR_EXPERT_AUTO_SYNTHESIS")
        if env_val:
            return env_val.lower() in ("true", "1", "yes")
        return bool(v) if v is not None else True


class DatabaseConfig(BaseModel):
    """Configuration for job metadata database."""

    type: Literal["jsonl", "sqlite", "cosmosdb"] = Field(default="jsonl", description="Database type")

    # JSONL Configuration
    jsonl_path: str = Field(default="data/logs/job_log.jsonl", description="Path to JSONL log file")

    # SQLite Configuration
    sqlite_path: str = Field(default="data/logs/jobs.db", description="Path to SQLite database")

    # Cosmos DB Configuration
    cosmosdb_endpoint: str | None = Field(default=None, description="Cosmos DB endpoint")
    cosmosdb_key: str | None = Field(default=None, description="Cosmos DB key")
    cosmosdb_database: str = Field(default="deepr", description="Cosmos DB database name")
    cosmosdb_container: str = Field(default="jobs", description="Cosmos DB container name")


class AppConfig(BaseModel):
    """Main application configuration."""

    # Environment
    environment: Literal["local", "cloud"] = Field(default="local", description="Deployment environment")

    # Component Configurations
    provider: ProviderConfig = Field(default_factory=ProviderConfig)
    storage: StorageConfig = Field(default_factory=StorageConfig)
    webhook: WebhookConfig = Field(default_factory=WebhookConfig)
    research: ResearchConfig = Field(default_factory=ResearchConfig)
    database: DatabaseConfig = Field(default_factory=DatabaseConfig)
    expert: ExpertConfig = Field(default_factory=ExpertConfig)

    # Application Settings
    debug: bool = Field(default=False, description="Enable debug mode")
    log_level: str = Field(default="INFO", description="Logging level")

    @classmethod
    def from_env(cls) -> "AppConfig":
        """
        Load configuration from environment variables.

        Environment variable mapping:
        - DEEPR_PROVIDER: openai or azure
        - DEEPR_STORAGE: local or blob
        - DEEPR_ENVIRONMENT: local or cloud
        - DEEPR_DEBUG: true or false
        """
        load_configuration_environment()
        # Determine provider type
        provider_type = os.getenv("DEEPR_PROVIDER", "openai")

        provider = ProviderConfig(
            type=provider_type,
            openai_api_key=os.getenv("OPENAI_API_KEY"),
            openai_base_url=os.getenv("OPENAI_BASE_URL"),
            openai_organization=os.getenv("OPENAI_ORGANIZATION"),
            azure_api_key=os.getenv("AZURE_OPENAI_KEY"),
            azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT") or None,
            azure_api_version=os.getenv("AZURE_API_VERSION", "2024-10-01-preview"),
            azure_use_managed_identity=os.getenv("AZURE_USE_MANAGED_IDENTITY", "false").lower() == "true",
            default_model=os.getenv("DEEPR_DEFAULT_MODEL", "gpt-6.2-sol"),
            model_mappings={
                "gpt-6.3-astra": os.getenv("AZURE_DEPLOYMENT_GPT63_ASTRA", "gpt-6.3-astra"),
                "gpt-6.2-sol": os.getenv("AZURE_DEPLOYMENT_GPT62_SOL", "gpt-6.2-sol"),
                "gpt-6.2-astra": os.getenv("AZURE_DEPLOYMENT_GPT62_ASTRA", "gpt-6.2-astra"),
                "gpt-6.1-sol": os.getenv("AZURE_DEPLOYMENT_GPT61_SOL", "gpt-6.1-sol"),
                "gpt-6.1-terra": os.getenv("AZURE_DEPLOYMENT_GPT61_TERRA", "gpt-6.1-terra"),
                "gpt-6-luna": os.getenv("AZURE_DEPLOYMENT_GPT6_LUNA", "gpt-6-luna"),
                "gpt-6-astra": os.getenv("AZURE_DEPLOYMENT_GPT6_ASTRA", "gpt-6-astra"),
                "gpt-5.6-sol": os.getenv("AZURE_DEPLOYMENT_GPT56_SOL", "gpt-5.6-sol"),
                "gpt-5.6-terra": os.getenv("AZURE_DEPLOYMENT_GPT56_TERRA", "gpt-5.6-terra"),
                # Explicit retired ids keep their deployment names so the
                # outbound model still matches the reserved priced contract.
                "o3-deep-research": os.getenv("AZURE_DEPLOYMENT_O3", "o3-deep-research"),
                "o4-mini-deep-research": os.getenv("AZURE_DEPLOYMENT_O4_MINI", "o4-mini-deep-research"),
            },
        )

        # Determine storage type
        storage_type = os.getenv("DEEPR_STORAGE", "local")

        storage = StorageConfig(
            type=storage_type,
            local_path=os.getenv("DEEPR_REPORTS_PATH", "data/reports"),
            azure_connection_string=os.getenv("AZURE_STORAGE_CONNECTION_STRING"),
            azure_account_url=os.getenv("AZURE_STORAGE_ACCOUNT_URL"),
            azure_container=os.getenv("AZURE_STORAGE_CONTAINER", "reports"),
            azure_use_managed_identity=os.getenv("AZURE_STORAGE_USE_MANAGED_IDENTITY", "false").lower() == "true",
        )

        # Determine environment
        environment = os.getenv("DEEPR_ENVIRONMENT", "local")

        webhook = WebhookConfig(
            enabled=os.getenv("DEEPR_WEBHOOK_ENABLED", "true").lower() == "true",
            port=int(os.getenv("DEEPR_WEBHOOK_PORT", "5000") or "5000"),
            use_ngrok=os.getenv("DEEPR_USE_NGROK", "false").lower() == "true",
            ngrok_path=os.getenv("NGROK_PATH", "ngrok"),
            public_url=os.getenv("DEEPR_WEBHOOK_URL"),
        )

        research = ResearchConfig(
            generate_pdf=os.getenv("DEEPR_GENERATE_PDF", "false").lower() == "true",
            append_references=os.getenv("DEEPR_APPEND_REFERENCES", "false").lower() == "true",
        )

        database = DatabaseConfig(
            type=os.getenv("DEEPR_DATABASE_TYPE", "jsonl"),
            jsonl_path=os.getenv("DEEPR_JSONL_PATH", "data/logs/job_log.jsonl"),
        )

        return cls(
            environment=environment,
            provider=provider,
            storage=storage,
            webhook=webhook,
            research=research,
            database=database,
            debug=os.getenv("DEEPR_DEBUG", "false").lower() == "true",
            log_level=os.getenv("DEEPR_LOG_LEVEL", "INFO"),
        )

    def to_env_file(self, path: str = ".env.example"):
        """
        Generate example .env file with current configuration.

        Args:
            path: Path to write .env file
        """
        lines = [
            "# Deepr Configuration",
            "",
            "# Environment",
            f"DEEPR_ENVIRONMENT={self.environment}",
            f"DEEPR_DEBUG={str(self.debug).lower()}",
            f"DEEPR_LOG_LEVEL={self.log_level}",
            "",
            "# Provider Configuration",
            f"DEEPR_PROVIDER={self.provider.type}",
            "",
        ]

        if self.provider.type == "openai":
            lines.extend(
                [
                    "# OpenAI Configuration",
                    f"OPENAI_API_KEY={'***' if self.provider.openai_api_key else 'your-openai-api-key'}",
                    "# OPENAI_BASE_URL=https://api.openai.com/v1",
                    "# OPENAI_ORGANIZATION=your-org-id",
                    "",
                ]
            )
        else:
            lines.extend(
                [
                    "# Azure OpenAI Configuration",
                    f"AZURE_OPENAI_KEY={'***' if self.provider.azure_api_key else 'your-azure-api-key'}",
                    f"AZURE_OPENAI_ENDPOINT={self.provider.azure_endpoint or 'https://your-resource.openai.azure.com/'}",
                    f"AZURE_API_VERSION={self.provider.azure_api_version}",
                    f"AZURE_USE_MANAGED_IDENTITY={str(self.provider.azure_use_managed_identity).lower()}",
                    "AZURE_DEPLOYMENT_GPT62_SOL=your-gpt-6.2-sol-deployment",
                    "AZURE_DEPLOYMENT_GPT61_TERRA=your-gpt-6.1-terra-deployment",
                    "AZURE_DEPLOYMENT_GPT6_LUNA=your-gpt-6-luna-deployment",
                    "AZURE_DEPLOYMENT_GPT63_ASTRA=your-gpt-6.3-astra-deployment",
                    "AZURE_DEPLOYMENT_GPT62_ASTRA=your-gpt-6.2-astra-deployment",
                    "AZURE_DEPLOYMENT_GPT56_SOL=your-gpt-5.6-sol-deployment",
                    "AZURE_DEPLOYMENT_GPT56_TERRA=your-gpt-5.6-terra-deployment",
                    "AZURE_DEPLOYMENT_O3=your-o3-deployment",
                    "AZURE_DEPLOYMENT_O4_MINI=your-o4-mini-deployment",
                    "",
                ]
            )

        lines.extend(
            [
                "# Storage Configuration",
                f"DEEPR_STORAGE={self.storage.type}",
                "",
            ]
        )

        if self.storage.type == "local":
            lines.extend([f"DEEPR_REPORTS_PATH={self.storage.local_path}", ""])
        else:
            lines.extend(
                [
                    "# Azure Blob Storage Configuration",
                    f"AZURE_STORAGE_CONNECTION_STRING={'***' if self.storage.azure_connection_string else 'your-connection-string'}",
                    f"AZURE_STORAGE_CONTAINER={self.storage.azure_container}",
                    f"AZURE_STORAGE_USE_MANAGED_IDENTITY={str(self.storage.azure_use_managed_identity).lower()}",
                    "",
                ]
            )

        Path(path).write_text("\n".join(lines))

    model_config = ConfigDict(
        env_prefix="DEEPR_",
        case_sensitive=False,
    )


def experts_root() -> Path:
    """The one root for per-expert data (profiles, beliefs, knowledge, memory...).

    Single source of truth so every expert component agrees on one location -
    the prerequisite for portable experts (point ``DEEPR_DATA_DIR`` at a synced
    folder and your experts follow you across machines). Resolution:

    1. ``DEEPR_EXPERTS_PATH`` if set (explicit override), else
    2. ``<DEEPR_DATA_DIR>/experts`` if ``DEEPR_DATA_DIR`` is set, else
    3. ``<default_data_dir()>/experts`` - a stable per-user home (``~/.deepr``)
       so the CLI finds the same experts from ANY directory. Point
       ``DEEPR_DATA_DIR`` at a synced folder to share them across machines.

    Never derive an experts path any other way; a second root splits the store
    (the failure mode ADR 0001 fixed for reports). See ADR 0004.
    """
    explicit = os.getenv("DEEPR_EXPERTS_PATH")
    if explicit:
        return Path(explicit)
    data_dir = os.getenv("DEEPR_DATA_DIR")
    base = Path(data_dir) if data_dir else default_data_dir()
    return base / "experts"


def load_config() -> dict:
    """
    Load configuration as a simple dictionary.

    Returns:
        Dictionary with configuration values
    """
    from deepr.core.cost_caps import resolve_spend_caps

    config = AppConfig.from_env()
    spend_caps = resolve_spend_caps()

    return {
        "provider": config.provider.type,
        "api_key": "***",  # Redacted: callers needing real keys should use env / provider factory
        "azure_endpoint": config.provider.azure_endpoint,
        "queue": "local",  # Default to local queue
        "queue_db_path": queue_db_path(),
        "storage": config.storage.type,
        "results_dir": config.storage.local_path,
        "experts_dir": str(experts_root()),
        "max_cost_per_job": spend_caps["per_job"],
        "max_daily_cost": spend_caps["daily"],
        "max_monthly_cost": spend_caps["monthly"],
    }
