"""Scoped API-key contracts for remote MCP access."""

from __future__ import annotations

import hashlib
import hmac
import json
import math
import os
import secrets
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from filelock import FileLock

from deepr.mcp.security.tool_allowlist import (
    REMOTE_METERED_SPEND_METADATA_KEY,
    ResearchMode,
    ToolAllowlist,
)
from deepr.utils.atomic_io import atomic_write_json

KEY_SCHEMA_VERSION = "deepr-mcp-key-v1"
AUDIT_SCHEMA_VERSION = "deepr-mcp-remote-audit-v1"
AUDIT_KIND = "deepr.mcp.remote_audit"
MAX_STORED_KEYS = 500
_LAST_USED_COALESCE_SECONDS = 60
_HASH_ALGORITHM = "pbkdf2_sha256"
_HASH_ITERATIONS = 210_000
_EXPERT_ARG_NAMES = ("expert_name", "name", "experts", "allowed_experts")
_TOOL_EXPERT_ARG_KEYS: dict[str, tuple[str, ...]] = {
    "deepr_route_explain": ("allowed_experts", "experts"),
    "deepr_list_skills": ("expert_name",),
    "deepr_install_skill": ("expert_name",),
    "deepr_consult_experts": ("experts",),
    "deepr_start_expert_conversation": ("experts", "expert_name"),
    "deepr_query_expert": ("expert_name",),
    "deepr_get_expert_info": ("expert_name",),
    "deepr_expert_manifest": ("expert_name",),
    "deepr_expert_validate": ("expert_name",),
    "deepr_rank_gaps": ("expert_name",),
    "deepr_expert_health_check": ("expert_name",),
    "deepr_expert_loop_status": ("expert_name",),
    "deepr_semantic_recall": ("expert_name",),
    "deepr_expert_handoff": ("expert_name",),
    "deepr_route_gaps": ("expert_name",),
    "deepr_what_changed": ("expert_name",),
    "deepr_contested": ("expert_name",),
    "deepr_explain_belief": ("expert_name",),
    "deepr_temporal_edges": ("expert_name",),
    "deepr_lint_expert": ("expert_name",),
    "deepr_search_expert_conversations": ("expert_name",),
    "deepr_expert_history_pack": ("expert_name",),
    "deepr_expert_history_diff": ("expert_name",),
    "deepr_list_expert_playbooks": ("expert_name",),
    "deepr_propose_expert_playbook": ("expert_name",),
    "deepr_export_expert_positions": ("expert_name",),
    "deepr_check_expert_independence": ("experts",),
    "deepr_check_retraction_impact": ("expert_name",),
    "deepr_expert_memory_status": ("expert_name",),
    "deepr_expert_absorb": ("expert_name",),
    "deepr_agentic_research": ("expert_name",),
}
_ALLOWLIST_INJECTED_EXPERT_TOOLS = frozenset(
    {"deepr_consult_experts", "deepr_start_expert_conversation", "deepr_route_explain"}
)
_UNSCOPED_SPEND_TOOLS = frozenset({"deepr_research"})
_BUDGET_ARGUMENT_TOOLS = frozenset(
    {
        "deepr_agentic_research",
        "deepr_consult_experts",
        "deepr_expert_absorb",
        "deepr_expert_validate",
        "deepr_query_expert",
        "deepr_research",
    }
)
_EXPLICIT_METERED_BUDGET_TOOLS = frozenset(
    {
        "deepr_consult_experts",
        "deepr_expert_validate",
        "deepr_research",
    }
)
_FIXED_TOOL_COST_ESTIMATES_USD = {
    "deepr_close_expert_conversation": 0.0,
    "deepr_compact_expert_conversation": 0.0,
    "deepr_continue_expert_conversation": 0.0,
    "deepr_decline_expert_take": 0.0,
    "deepr_expert_absorb": 0.10,
    "deepr_expert_history_diff": 0.0,
    "deepr_expert_history_pack": 0.0,
    "deepr_export_expert_positions": 0.0,
    "deepr_check_expert_independence": 0.0,
    "deepr_check_retraction_impact": 0.0,
    "deepr_expert_discover": 0.0,
    "deepr_expert_memory_status": 0.0,
    "deepr_fork_expert_conversation": 0.0,
    "deepr_expert_conversation_tree": 0.0,
    "deepr_queue_conversation_message": 0.0,
    "deepr_list_conversation_queue": 0.0,
    "deepr_get_expert_conversation": 0.0,
    "deepr_lint_expert": 0.0,
    "deepr_list_expert_playbooks": 0.0,
    "deepr_list_expert_takes": 0.0,
    "deepr_propose_expert_playbook": 0.0,
    "deepr_propose_expert_take": 0.0,
    "deepr_reflect": 0.02,
    "deepr_search_expert_conversations": 0.0,
    "deepr_start_expert_conversation": 0.0,
}


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _default_security_dir() -> Path:
    return Path(os.getenv("DEEPR_DATA_DIR", "data")) / "security"


def default_key_store_path() -> Path:
    return _default_security_dir() / "mcp_keys.json"


def default_remote_audit_path() -> Path:
    return _default_security_dir() / "mcp_remote_audit.jsonl"


def _parse_dt(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        return datetime.fromisoformat(value)
    raise ValueError("timestamp must be an ISO datetime string")


def _as_aware_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _hash_secret(secret: str, *, salt: str | None = None, iterations: int = _HASH_ITERATIONS) -> str:
    if not secret:
        raise ValueError("secret must not be empty")
    resolved_salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        secret.encode("utf-8"),
        bytes.fromhex(resolved_salt),
        iterations,
    ).hex()
    return f"{_HASH_ALGORITHM}${iterations}${resolved_salt}${digest}"


def _verify_secret(secret: str, encoded_hash: str) -> bool:
    try:
        algorithm, iterations_raw, salt, expected = encoded_hash.split("$", 3)
        if algorithm != _HASH_ALGORITHM:
            return False
        candidate = _hash_secret(secret, salt=salt, iterations=int(iterations_raw)).split("$", 3)[3]
    except (TypeError, ValueError, UnicodeEncodeError):
        return False
    return hmac.compare_digest(candidate, expected)


def hash_arguments(arguments: dict[str, Any]) -> str:
    encoded = json.dumps(arguments, sort_keys=True, default=str, ensure_ascii=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _coerce_nonnegative_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        resolved = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(resolved) or resolved < 0:
        return None
    return resolved


def _estimate_expert_consult_cost(arguments: dict[str, Any]) -> float | None:
    backend = str(arguments.get("synthesis_backend") or "local").strip().lower()
    if backend in {"local", "plan"}:
        return 0.0
    requested_budget = _coerce_nonnegative_float(arguments.get("budget"))
    if requested_budget is not None and requested_budget > 0:
        return requested_budget
    return None


def _estimate_expert_query_cost(arguments: dict[str, Any]) -> float:
    raw_backend = arguments.get("backend")
    if raw_backend is None or not str(raw_backend).strip():
        requested_budget = _coerce_nonnegative_float(arguments.get("budget"))
        if requested_budget is not None and requested_budget > 0:
            return requested_budget
        if arguments.get("agentic") or arguments.get("provider") or arguments.get("model"):
            return 10.0
        return 0.0
    backend = str(raw_backend).strip().lower()
    if backend in {"local", "plan"}:
        return 0.0
    requested_budget = _coerce_nonnegative_float(arguments.get("budget"))
    if requested_budget is not None and requested_budget > 0:
        return requested_budget
    return 10.0


def estimate_scoped_mcp_tool_cost(tool_name: str, arguments: dict[str, Any]) -> float | None:
    """Return deterministic estimated spend for a scoped remote MCP call."""
    if tool_name == "deepr_consult_experts":
        return _estimate_expert_consult_cost(arguments)
    if tool_name == "deepr_query_expert":
        return _estimate_expert_query_cost(arguments)
    requested_budget = _coerce_nonnegative_float(arguments.get("budget"))
    if tool_name in {"deepr_expert_validate", "deepr_research"}:
        return requested_budget if requested_budget is not None and requested_budget > 0 else None
    if requested_budget is not None and tool_name in _BUDGET_ARGUMENT_TOOLS:
        return requested_budget
    if tool_name == "deepr_agentic_research":
        return 5.0
    if tool_name == "deepr_reflect":
        try:
            depth = int(arguments.get("depth", 1) or 1)
        except (TypeError, ValueError):
            depth = 1
        if depth <= 0:
            return 0.0
    return _FIXED_TOOL_COST_ESTIMATES_USD.get(tool_name)


def requires_scoped_mcp_cost_estimate(tool_name: str, allowlist: ToolAllowlist | None = None) -> bool:
    """Return whether a remote MCP tool must have a deterministic spend estimate."""
    policy = allowlist or ToolAllowlist()
    config = policy.get_tool_config(tool_name)
    if not config:
        return False
    return bool(config.metadata.get(REMOTE_METERED_SPEND_METADATA_KEY))


@dataclass(frozen=True)
class ScopedMCPKeyRecord:
    """Persisted scoped MCP key metadata. Secret values are never stored."""

    key_id: str
    secret_hash: str
    mode: ResearchMode = ResearchMode.STANDARD
    expert_allowlist: tuple[str, ...] = ()
    budget_limit_usd: float | None = None
    rate_limit_per_minute: int | None = None
    revoked: bool = False
    prefixed: bool = False
    schema_version: str = KEY_SCHEMA_VERSION
    created_at: datetime = field(default_factory=_utc_now)
    last_used_at: datetime | None = None

    def __post_init__(self) -> None:
        key_id = self.key_id.strip()
        if not key_id:
            raise ValueError("key_id must not be empty")
        if self.budget_limit_usd is not None and self.budget_limit_usd < 0:
            raise ValueError("budget_limit_usd must be non-negative")
        rate_limit = None
        if self.rate_limit_per_minute is not None:
            try:
                rate_limit = int(self.rate_limit_per_minute)
            except (TypeError, ValueError) as exc:
                raise ValueError("rate_limit_per_minute must be an integer when set") from exc
            if rate_limit < 1:
                raise ValueError("rate_limit_per_minute must be positive when set")
        experts = tuple(str(item).strip() for item in self.expert_allowlist if str(item).strip())
        object.__setattr__(self, "key_id", key_id)
        object.__setattr__(self, "rate_limit_per_minute", rate_limit)
        object.__setattr__(self, "expert_allowlist", experts)

    def to_dict(self, *, include_secret_hash: bool = True) -> dict[str, Any]:
        data: dict[str, Any] = {
            "schema_version": self.schema_version,
            "key_id": self.key_id,
            "mode": self.mode.value,
            "expert_allowlist": list(self.expert_allowlist),
            "budget_limit_usd": self.budget_limit_usd,
            "rate_limit_per_minute": self.rate_limit_per_minute,
            "revoked": self.revoked,
            "prefixed": self.prefixed,
            "created_at": self.created_at.isoformat(),
            "last_used_at": self.last_used_at.isoformat() if self.last_used_at else None,
        }
        if include_secret_hash:
            data["secret_hash"] = self.secret_hash
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ScopedMCPKeyRecord:
        mode = ResearchMode(str(data.get("mode", ResearchMode.STANDARD.value)))
        return cls(
            schema_version=str(data.get("schema_version", KEY_SCHEMA_VERSION)),
            key_id=str(data["key_id"]),
            secret_hash=str(data["secret_hash"]),
            mode=mode,
            expert_allowlist=tuple(str(item) for item in data.get("expert_allowlist", [])),
            budget_limit_usd=data.get("budget_limit_usd"),
            rate_limit_per_minute=data.get("rate_limit_per_minute"),
            revoked=bool(data.get("revoked", False)),
            prefixed=bool(data.get("prefixed", False)),
            created_at=_parse_dt(data.get("created_at")) or _utc_now(),
            last_used_at=_parse_dt(data.get("last_used_at")),
        )

    def to_context(self) -> ScopedMCPKeyContext:
        return ScopedMCPKeyContext(
            key_id=self.key_id,
            mode=self.mode,
            expert_allowlist=self.expert_allowlist,
            budget_limit_usd=self.budget_limit_usd,
            rate_limit_per_minute=self.rate_limit_per_minute,
        )


@dataclass(frozen=True)
class ScopedMCPKeyContext:
    """Authenticated remote MCP caller context passed across transport boundaries."""

    key_id: str
    mode: ResearchMode
    expert_allowlist: tuple[str, ...] = ()
    budget_limit_usd: float | None = None
    rate_limit_per_minute: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "key_id": self.key_id,
            "mode": self.mode.value,
            "expert_allowlist": list(self.expert_allowlist),
            "budget_limit_usd": self.budget_limit_usd,
            "rate_limit_per_minute": self.rate_limit_per_minute,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ScopedMCPKeyContext:
        return cls(
            key_id=str(data["key_id"]),
            mode=ResearchMode(str(data["mode"])),
            expert_allowlist=tuple(str(item) for item in data.get("expert_allowlist", [])),
            budget_limit_usd=data.get("budget_limit_usd"),
            rate_limit_per_minute=data.get("rate_limit_per_minute"),
        )


@dataclass(frozen=True)
class ScopedMCPAuthzDecision:
    allowed: bool
    reason: str
    error_code: str = ""
    requires_confirmation: bool = False
    requested_experts: tuple[str, ...] = ()


@dataclass(frozen=True)
class ScopedMCPBudgetDecision:
    allowed: bool
    reason: str
    error_code: str = ""
    budget_limit_usd: float | None = None
    spent_usd: float = 0.0
    remaining_usd: float | None = None
    estimated_cost_usd: float | None = None


@dataclass(frozen=True)
class ScopedMCPRateLimitDecision:
    allowed: bool
    reason: str
    error_code: str = ""
    limit_per_minute: int | None = None
    calls_in_window: int = 0
    window_seconds: int = 60
    retry_after_seconds: int | None = None


class ScopedMCPKeyStore:
    """Local JSON key store for remote MCP API keys."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or default_key_store_path()
        self._lock = threading.Lock()

    def create_key(
        self,
        key_id: str | None = None,
        *,
        mode: ResearchMode = ResearchMode.STANDARD,
        expert_allowlist: list[str] | tuple[str, ...] | None = None,
        budget_limit_usd: float | None = None,
        rate_limit_per_minute: int | None = None,
        secret: str | None = None,
    ) -> tuple[str, ScopedMCPKeyRecord]:
        resolved_id = key_id or f"mcp_{secrets.token_hex(6)}"
        resolved_secret = secret or f"deepr_mcp_{resolved_id}_{secrets.token_urlsafe(32)}"
        record = ScopedMCPKeyRecord(
            key_id=resolved_id,
            secret_hash=_hash_secret(resolved_secret),
            mode=mode,
            expert_allowlist=tuple(expert_allowlist or ()),
            budget_limit_usd=budget_limit_usd,
            rate_limit_per_minute=rate_limit_per_minute,
            prefixed=resolved_secret.startswith(f"deepr_mcp_{resolved_id}_"),
        )
        with self._mutation_guard():
            records = {item.key_id: item for item in self._read_records()}
            if len(records) >= MAX_STORED_KEYS and resolved_id not in records:
                raise ValueError(f"Maximum stored MCP keys limit reached ({MAX_STORED_KEYS})")
            if resolved_id in records:
                raise ValueError(f"MCP key already exists: {resolved_id}")
            records[record.key_id] = record
            self._write_records(list(records.values()))
        return resolved_secret, record

    def list_keys(self) -> list[ScopedMCPKeyRecord]:
        return self._read_records()

    def _read_records(self) -> list[ScopedMCPKeyRecord]:
        if not self.path.exists():
            return []
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            raise ValueError("MCP key store must contain a JSON list")
        return [ScopedMCPKeyRecord.from_dict(item) for item in raw if isinstance(item, dict)]

    def has_active_keys(self) -> bool:
        return any(not item.revoked for item in self.list_keys())

    def _find_candidate_records(self, secret: str, records: list[ScopedMCPKeyRecord]) -> list[ScopedMCPKeyRecord]:
        if secret.startswith("deepr_mcp_"):
            return [r for r in records if not r.revoked and secret.startswith(f"deepr_mcp_{r.key_id}_")]
        return [r for r in records if not r.revoked and not r.prefixed]

    def _touch_last_used(self, key_id: str, timestamp: datetime) -> ScopedMCPKeyContext | None:
        with self._mutation_guard():
            records = self._read_records()
            for index, record in enumerate(records):
                if record.key_id == key_id and not record.revoked:
                    records[index] = ScopedMCPKeyRecord(
                        key_id=record.key_id,
                        secret_hash=record.secret_hash,
                        mode=record.mode,
                        expert_allowlist=record.expert_allowlist,
                        budget_limit_usd=record.budget_limit_usd,
                        rate_limit_per_minute=record.rate_limit_per_minute,
                        revoked=record.revoked,
                        prefixed=record.prefixed,
                        schema_version=record.schema_version,
                        created_at=record.created_at,
                        last_used_at=timestamp,
                    )
                    self._write_records(records)
                    return records[index].to_context()
        return None

    def authenticate(self, secret: str | None) -> ScopedMCPKeyContext | None:
        if not secret:
            return None
        records = self._read_records()
        if not records:
            return None

        candidates = self._find_candidate_records(secret, records)
        matched = next((r for r in candidates if _verify_secret(secret, r.secret_hash)), None)
        if matched is None:
            return None

        now = _utc_now()
        if (
            matched.last_used_at is not None
            and (now - matched.last_used_at).total_seconds() < _LAST_USED_COALESCE_SECONDS
        ):
            return matched.to_context()

        updated = self._touch_last_used(matched.key_id, now)
        return updated or matched.to_context()

    def revoke(self, key_id: str) -> bool:
        with self._mutation_guard():
            records = self._read_records()
            changed = False
            updated: list[ScopedMCPKeyRecord] = []
            for record in records:
                if record.key_id == key_id and not record.revoked:
                    record = ScopedMCPKeyRecord(
                        key_id=record.key_id,
                        secret_hash=record.secret_hash,
                        mode=record.mode,
                        expert_allowlist=record.expert_allowlist,
                        budget_limit_usd=record.budget_limit_usd,
                        rate_limit_per_minute=record.rate_limit_per_minute,
                        revoked=True,
                        schema_version=record.schema_version,
                        created_at=record.created_at,
                        last_used_at=record.last_used_at,
                    )
                    changed = True
                updated.append(record)
            if changed:
                self._write_records(updated)
            return changed

    @contextmanager
    def _mutation_guard(self) -> Iterator[None]:
        """Serialize complete key-store mutations across threads and processes."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        lock_path = self.path.with_suffix(self.path.suffix + ".lock")
        with self._lock, FileLock(str(lock_path), timeout=10):
            yield

    def _write_records(self, records: list[ScopedMCPKeyRecord]) -> None:
        payload = [record.to_dict() for record in sorted(records, key=lambda item: item.key_id)]
        atomic_write_json(self.path, payload, fsync=True)


def _inspect_requested_experts(
    arguments: dict[str, Any], *, tool_name: str | None = None
) -> tuple[tuple[str, ...], bool]:
    keys = _TOOL_EXPERT_ARG_KEYS.get(tool_name, _EXPERT_ARG_NAMES) if tool_name else _EXPERT_ARG_NAMES
    experts: list[str] = []
    has_invalid = False
    for key in keys:
        if key not in arguments or arguments.get(key) is None:
            continue
        value = arguments.get(key)
        if isinstance(value, str):
            if value.strip():
                experts.append(value.strip())
            else:
                has_invalid = True
        elif isinstance(value, list | tuple | set):
            for item in value:
                if not isinstance(item, str) or not item.strip():
                    has_invalid = True
                else:
                    experts.append(item.strip())
        else:
            has_invalid = True
    return tuple(dict.fromkeys(experts)), has_invalid


def _extract_requested_experts(arguments: dict[str, Any], *, tool_name: str | None = None) -> tuple[str, ...]:
    experts, _ = _inspect_requested_experts(arguments, tool_name=tool_name)
    return experts


def constrain_scoped_mcp_expert_arguments(
    context: ScopedMCPKeyContext,
    tool_name: str,
    arguments: dict[str, Any],
) -> dict[str, Any]:
    """Constrain auto-selecting expert tools to a scoped key's expert allowlist."""
    if not context.expert_allowlist or tool_name not in _ALLOWLIST_INJECTED_EXPERT_TOOLS:
        return arguments
    if _extract_requested_experts(arguments, tool_name=tool_name):
        return arguments
    if tool_name == "deepr_route_explain":
        return {**arguments, "allowed_experts": list(context.expert_allowlist)}
    return {**arguments, "experts": list(context.expert_allowlist)}


def _authorize_allowlist_scope(
    context: ScopedMCPKeyContext,
    tool_name: str,
    requested_experts: tuple[str, ...],
    has_invalid_expert_arg: bool,
) -> ScopedMCPAuthzDecision | None:
    if not context.expert_allowlist:
        return None
    if has_invalid_expert_arg:
        return ScopedMCPAuthzDecision(
            allowed=False,
            reason="Expert-scoped calls require valid string expert identifier(s)",
            error_code="EXPERT_SCOPE_REQUIRED",
            requested_experts=requested_experts,
        )
    if tool_name in {"deepr_list_experts", "deepr_expert_discover"}:
        return ScopedMCPAuthzDecision(
            allowed=False,
            reason="Expert-scoped keys cannot list or discover across every expert",
            error_code="EXPERT_SCOPE_REQUIRED",
            requested_experts=requested_experts,
        )
    if tool_name in _UNSCOPED_SPEND_TOOLS:
        return ScopedMCPAuthzDecision(
            allowed=False,
            reason="Expert-scoped keys cannot run unscoped research",
            error_code="EXPERT_SCOPE_REQUIRED",
            requested_experts=requested_experts,
        )
    if tool_name == "deepr_list_skills" and not requested_experts:
        return ScopedMCPAuthzDecision(
            allowed=False,
            reason="Expert-scoped skill listing must name an allowlisted expert",
            error_code="EXPERT_SCOPE_REQUIRED",
            requested_experts=requested_experts,
        )
    if (tool_name in _ALLOWLIST_INJECTED_EXPERT_TOOLS or tool_name in _TOOL_EXPERT_ARG_KEYS) and not requested_experts:
        return ScopedMCPAuthzDecision(
            allowed=False,
            reason="Expert-scoped calls must target the key's expert allowlist",
            error_code="EXPERT_SCOPE_REQUIRED",
            requested_experts=requested_experts,
        )
    allowed_experts = set(context.expert_allowlist)
    if requested_experts and any(expert not in allowed_experts for expert in requested_experts):
        return ScopedMCPAuthzDecision(
            allowed=False,
            reason="Tool call targets an expert outside this key's allowlist",
            error_code="EXPERT_SCOPE_DENIED",
            requested_experts=requested_experts,
        )
    return None


def authorize_scoped_mcp_tool_call(
    context: ScopedMCPKeyContext,
    tool_name: str,
    arguments: dict[str, Any],
    allowlist: ToolAllowlist | None = None,
    *,
    accept_client_approval: bool = True,
) -> ScopedMCPAuthzDecision:
    """Validate a tool call against a scoped remote MCP key."""
    policy = allowlist or ToolAllowlist()
    validation = policy.validate_tool_call(tool_name, mode=context.mode)
    requested_experts, has_invalid_expert_arg = _inspect_requested_experts(arguments, tool_name=tool_name)
    if not validation["allowed"]:
        return ScopedMCPAuthzDecision(
            allowed=False,
            reason=str(validation["reason"]),
            error_code="TOOL_BLOCKED_BY_KEY_MODE",
            requested_experts=requested_experts,
        )
    if validation["requires_confirmation"]:
        if not accept_client_approval:
            return ScopedMCPAuthzDecision(
                allowed=False,
                reason="Remote HTTP MCP cannot treat client _approved as operator confirmation",
                error_code="CONFIRMATION_REQUIRED",
                requires_confirmation=True,
                requested_experts=requested_experts,
            )
        if not bool(arguments.get("_approved")):
            return ScopedMCPAuthzDecision(
                allowed=False,
                reason=str(validation["reason"]),
                error_code="CONFIRMATION_REQUIRED",
                requires_confirmation=True,
                requested_experts=requested_experts,
            )
    if denied := _authorize_allowlist_scope(context, tool_name, requested_experts, has_invalid_expert_arg):
        return denied
    return ScopedMCPAuthzDecision(
        allowed=True,
        reason="Tool call is allowed by scoped key",
        requires_confirmation=bool(validation["requires_confirmation"]),
        requested_experts=requested_experts,
    )


def constrain_scoped_mcp_budget_arguments(
    context: ScopedMCPKeyContext,
    tool_name: str,
    arguments: dict[str, Any],
    spent_usd: float,
) -> dict[str, Any]:
    """Inject remaining key budget only where caller-supplied ceilings are not mandatory."""
    if (
        context.budget_limit_usd is None
        or tool_name not in _BUDGET_ARGUMENT_TOOLS
        or tool_name in _EXPLICIT_METERED_BUDGET_TOOLS
        or "budget" in arguments
    ):
        return arguments
    remaining = max(context.budget_limit_usd - spent_usd, 0.0)
    if remaining <= 0:
        return arguments
    return {**arguments, "budget": round(remaining, 4)}


def authorize_scoped_mcp_budget(
    context: ScopedMCPKeyContext,
    tool_name: str,
    arguments: dict[str, Any],
    spent_usd: float,
    allowlist: ToolAllowlist | None = None,
) -> ScopedMCPBudgetDecision:
    """Validate a scoped key's per-key budget before dispatch."""
    if context.budget_limit_usd is None:
        return ScopedMCPBudgetDecision(
            allowed=True,
            reason="No per-key budget ceiling configured",
            spent_usd=spent_usd,
        )
    remaining = max(context.budget_limit_usd - spent_usd, 0.0)
    estimated_cost = estimate_scoped_mcp_tool_cost(tool_name, arguments)
    if estimated_cost is None:
        if requires_scoped_mcp_cost_estimate(tool_name, allowlist=allowlist):
            return ScopedMCPBudgetDecision(
                allowed=False,
                reason=f"Scoped key budget cannot authorize {tool_name}: no deterministic spend estimate is available",
                error_code="KEY_BUDGET_ESTIMATE_UNAVAILABLE",
                budget_limit_usd=context.budget_limit_usd,
                spent_usd=spent_usd,
                remaining_usd=remaining,
                estimated_cost_usd=None,
            )
        return ScopedMCPBudgetDecision(
            allowed=True,
            reason="Tool has no configured remote spend path",
            budget_limit_usd=context.budget_limit_usd,
            spent_usd=spent_usd,
            remaining_usd=remaining,
            estimated_cost_usd=None,
        )
    if estimated_cost <= 0:
        return ScopedMCPBudgetDecision(
            allowed=True,
            reason="Tool has a deterministic zero remote spend estimate",
            budget_limit_usd=context.budget_limit_usd,
            spent_usd=spent_usd,
            remaining_usd=remaining,
            estimated_cost_usd=estimated_cost,
        )
    if estimated_cost > remaining:
        return ScopedMCPBudgetDecision(
            allowed=False,
            reason=(
                f"Scoped key budget would be exceeded: estimated ${estimated_cost:.2f}, remaining ${remaining:.2f}"
            ),
            error_code="KEY_BUDGET_EXCEEDED",
            budget_limit_usd=context.budget_limit_usd,
            spent_usd=spent_usd,
            remaining_usd=remaining,
            estimated_cost_usd=estimated_cost,
        )
    return ScopedMCPBudgetDecision(
        allowed=True,
        reason="Scoped key budget allows this tool call",
        budget_limit_usd=context.budget_limit_usd,
        spent_usd=spent_usd,
        remaining_usd=remaining,
        estimated_cost_usd=estimated_cost,
    )


def authorize_scoped_mcp_rate_limit(
    context: ScopedMCPKeyContext,
    calls_in_window: int,
    *,
    window_seconds: int = 60,
    retry_after_seconds: int | None = None,
) -> ScopedMCPRateLimitDecision:
    """Validate a scoped key's per-minute call rate before dispatch."""
    limit = context.rate_limit_per_minute
    observed = max(int(calls_in_window), 0)
    if limit is None:
        return ScopedMCPRateLimitDecision(
            allowed=True,
            reason="No per-key rate limit configured",
            calls_in_window=observed,
            window_seconds=window_seconds,
        )
    if observed >= limit:
        return ScopedMCPRateLimitDecision(
            allowed=False,
            reason=f"Scoped key rate limit exceeded: {observed}/{limit} calls in the last {window_seconds} seconds",
            error_code="KEY_RATE_LIMIT_EXCEEDED",
            limit_per_minute=limit,
            calls_in_window=observed,
            window_seconds=window_seconds,
            retry_after_seconds=retry_after_seconds if retry_after_seconds is not None else window_seconds,
        )
    return ScopedMCPRateLimitDecision(
        allowed=True,
        reason="Scoped key rate limit allows this tool call",
        limit_per_minute=limit,
        calls_in_window=observed,
        window_seconds=window_seconds,
        retry_after_seconds=retry_after_seconds,
    )


@dataclass(frozen=True)
class RemoteMCPAuditEvent:
    key_id: str
    tool: str
    args_hash: str
    outcome: str
    timestamp: datetime = field(default_factory=_utc_now)
    schema_version: str = AUDIT_SCHEMA_VERSION
    kind: str = AUDIT_KIND
    mode: ResearchMode = ResearchMode.STANDARD
    trace_id: str = ""
    error_code: str = ""
    expert_names: tuple[str, ...] = ()
    cost_usd: float | None = None

    def __post_init__(self) -> None:
        if self.cost_usd is not None:
            object.__setattr__(self, "cost_usd", max(float(self.cost_usd), 0.0))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "kind": self.kind,
            "timestamp": self.timestamp.isoformat(),
            "key_id": self.key_id,
            "mode": self.mode.value,
            "tool": self.tool,
            "args_hash": self.args_hash,
            "trace_id": self.trace_id,
            "outcome": self.outcome,
            "error_code": self.error_code,
            "expert_names": list(self.expert_names),
            "cost_usd": self.cost_usd,
        }


class RemoteMCPAuditLog:
    """Append-only JSONL audit log for authenticated remote MCP calls."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or default_remote_audit_path()
        self._lock = threading.Lock()

    def record(self, event: RemoteMCPAuditEvent) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        from deepr.utils.atomic_io import append_jsonl_durable

        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with self._lock:
            append_jsonl_durable(
                self.path,
                event.to_dict(),
                fsync=True,
                lock_mode=0o600,
                file_mode=0o600,
            )

    def record_tool_call(
        self,
        context: ScopedMCPKeyContext,
        *,
        tool: str,
        arguments: dict[str, Any],
        outcome: str,
        error_code: str = "",
        cost_usd: float | None = None,
        prepared_service_trace_id: str | None = None,
    ) -> None:
        trace_id = str(arguments.get("trace_id") or arguments.get("job_id") or "")
        private_preparation = tool == "deepr_consult_experts" and "preparation" in arguments
        if private_preparation:
            from deepr.experts.preparation_privacy import prepared_audit_trace_id

            trace_id = prepared_audit_trace_id(prepared_service_trace_id)
            outcome = "success" if outcome == "success" else "error"
            error_code = "PREPARATION_FAILED" if error_code else ""
        self.record(
            RemoteMCPAuditEvent(
                key_id=context.key_id,
                mode=context.mode,
                tool=tool,
                args_hash=hash_arguments(arguments),
                trace_id=trace_id,
                outcome=outcome,
                error_code=error_code,
                expert_names=() if private_preparation else _extract_requested_experts(arguments, tool_name=tool),
                cost_usd=cost_usd,
            )
        )

    def read_recent(self, limit: int = 100) -> list[RemoteMCPAuditEvent]:
        if not self.path.exists():
            return []
        events: list[RemoteMCPAuditEvent] = []
        with self.path.open(encoding="utf-8") as handle:
            for line in handle:
                if not line.strip():
                    continue
                data = json.loads(line)
                events.append(
                    RemoteMCPAuditEvent(
                        key_id=str(data["key_id"]),
                        mode=ResearchMode(str(data.get("mode", ResearchMode.STANDARD.value))),
                        tool=str(data["tool"]),
                        args_hash=str(data["args_hash"]),
                        trace_id=str(data.get("trace_id", "")),
                        outcome=str(data["outcome"]),
                        error_code=str(data.get("error_code", "")),
                        expert_names=tuple(str(item) for item in data.get("expert_names", [])),
                        cost_usd=data.get("cost_usd"),
                        timestamp=_parse_dt(data.get("timestamp")) or _utc_now(),
                        schema_version=str(data.get("schema_version", AUDIT_SCHEMA_VERSION)),
                        kind=str(data.get("kind", AUDIT_KIND)),
                    )
                )
        return events[-limit:]

    def count_for_key_since(self, key_id: str, since: datetime) -> int:
        """Return audited remote-call count for a key since the given timestamp."""
        threshold = _as_aware_utc(since)
        total = 0
        for event in self.read_recent(limit=1_000_000):
            if event.key_id == key_id and _as_aware_utc(event.timestamp) >= threshold:
                total += 1
        return total

    def retry_after_seconds_for_key(
        self,
        key_id: str,
        *,
        now: datetime | None = None,
        window_seconds: int = 60,
    ) -> int:
        """Return seconds until the oldest in-window key call leaves the window."""
        resolved_now = _as_aware_utc(now or _utc_now())
        threshold = resolved_now - timedelta(seconds=window_seconds)
        oldest: datetime | None = None
        for event in self.read_recent(limit=1_000_000):
            if event.key_id != key_id:
                continue
            timestamp = _as_aware_utc(event.timestamp)
            if timestamp < threshold:
                continue
            if oldest is None or timestamp < oldest:
                oldest = timestamp
        if oldest is None:
            return 0
        seconds = (oldest + timedelta(seconds=window_seconds) - resolved_now).total_seconds()
        return max(int(seconds) + (1 if seconds % 1 else 0), 1)

    def total_cost_for_key(self, key_id: str) -> float:
        """Return audited actual spend for a scoped key."""
        total = 0.0
        for event in self.read_recent(limit=1_000_000):
            if event.key_id == key_id and event.cost_usd is not None:
                total += event.cost_usd
        return round(total, 10)
