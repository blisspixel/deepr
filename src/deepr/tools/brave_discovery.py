"""Offline design contract and fail-closed mock executor for Brave URL discovery (#470).

Live Brave Search network execution remains strictly disabled
(``LIVE_BRAVE_DISCOVERY_ENABLED = False``). This module validates the
deterministic local preview, durable ledger reservation/freeze semantics,
credential redaction, zero-retry attempt accounting, and transient URL-only
boundaries solely against explicit mock transports.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import secrets
import uuid
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from hmac import compare_digest
from math import isfinite
from pathlib import Path
from typing import Any, Literal, Protocol
from urllib.parse import urlsplit

from filelock import FileLock

from deepr.observability.cost_ledger import CostLedger
from deepr.providers.dispatch_authority import PaidDispatchAuthorityError, require_unproxied_paid_transport
from deepr.utils.atomic_io import atomic_write_text

LIVE_BRAVE_DISCOVERY_ENABLED = False
BRAVE_FIXED_ENDPOINT = "https://api.search.brave.com/res/v1/web/search"
MAX_ALLOWED_REQUESTS_PER_PREVIEW = 5
MAX_HARD_SPEND_CEILING_USD = 5.0
MAX_RESPONSE_BYTES = 262_144
MAX_TRANSIENT_URLS = 20
MAX_TIMEOUT_SECONDS = 15.0
DEFAULT_PREVIEW_TTL_SECONDS = 900

_EXTRA_PROXY_ENV_NAMES = frozenset({"ddgs_proxy", "brave_proxy"})
_REDIRECT_STATUS_CODES = frozenset({301, 302, 303, 307, 308})
_BSA_TOKEN_RE = re.compile(r"\bBSA[A-Za-z0-9_-]{8,}\b")
_HEADER_SECRET_RE = re.compile(r"(?i)(x-subscription-token|authorization)\s*[:=]\s*[^\s,;]+")
_CREDENTIAL_KDF_SALT = secrets.token_bytes(16)
_CREDENTIAL_KDF_ITERATIONS = 210_000


def redact_credential(text: str, api_key: str | None = None) -> str:
    """Scrub explicit and pattern-matched Brave credentials from diagnostics."""
    scrubbed = str(text or "")
    for candidate in (api_key, os.environ.get("BRAVE_API_KEY")):
        if candidate and candidate.strip():
            scrubbed = scrubbed.replace(candidate.strip(), "[REDACTED]")
    scrubbed = _HEADER_SECRET_RE.sub(r"\1=[REDACTED]", scrubbed)
    return _BSA_TOKEN_RE.sub("[REDACTED]", scrubbed)


class BraveDiscoveryError(RuntimeError):
    """Fail-closed error carrying a structured code and credential-scrubbed message."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        api_key: str | None = None,
        receipt: BraveDiscoveryReceipt | None = None,
    ) -> None:
        self.code = code
        self.receipt = receipt
        super().__init__(redact_credential(message, api_key=api_key))


@dataclass(frozen=True)
class BravePlanAttestation:
    """Verified prepaid account posture required before preview or dispatch."""

    plan_name: str
    unit_price_usd_per_request: float
    verified_prepaid_remaining_usd: float
    hard_spend_ceiling_usd: float
    auto_reload_enabled: bool
    terms_attested: bool
    attested_at: str

    def summary_dict(self) -> dict[str, Any]:
        return {
            "plan_name": self.plan_name,
            "unit_price_usd_per_request": self.unit_price_usd_per_request,
            "verified_prepaid_remaining_usd": self.verified_prepaid_remaining_usd,
            "hard_spend_ceiling_usd": self.hard_spend_ceiling_usd,
            "auto_reload_enabled": self.auto_reload_enabled,
            "terms_attested": self.terms_attested,
            "attested_at": self.attested_at,
        }


@dataclass(frozen=True)
class BraveDiscoveryPreview:
    """Deterministic, credential-free preview bound to one endpoint, query digest, and cap."""

    preview_id: str
    backend: Literal["brave"]
    endpoint: str
    query_sha256: str
    max_requests: int
    unit_price_usd_per_request: float
    estimated_upper_bound_usd: float
    prepaid_remaining_usd: float
    hard_spend_ceiling_usd: float
    credential_fingerprint: str
    plan_name: str
    created_at: str
    expires_at: str
    operator_reviewed_public_query: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def format_preview_text(preview: BraveDiscoveryPreview) -> str:
    """Format a preview for human operator review without exposing credentials."""
    return "\n".join(
        [
            f"Brave Discovery Preview ({preview.preview_id})",
            f"  Backend: {preview.backend} (live execution disabled: {not LIVE_BRAVE_DISCOVERY_ENABLED})",
            f"  Endpoint: {preview.endpoint}",
            f"  Query SHA-256: {preview.query_sha256}",
            f"  Max Requests: {preview.max_requests}",
            f"  Estimated Upper Bound: ${preview.estimated_upper_bound_usd:.6f}",
            f"  Hard Spend Ceiling: ${preview.hard_spend_ceiling_usd:.2f}",
            f"  Verified Prepaid Remaining: ${preview.prepaid_remaining_usd:.2f}",
            f"  Credential Fingerprint: sha256:{preview.credential_fingerprint}",
            f"  Expires At: {preview.expires_at}",
        ]
    )


@dataclass(frozen=True)
class BraveTransportRequest:
    """Immutable mock HTTP request contract with redirects and env proxies disabled."""

    method: Literal["GET"]
    url: str
    query: str
    headers: Mapping[str, str] = field(repr=False)
    timeout_seconds: float
    max_bytes: int
    max_results: int
    follow_redirects: bool = False
    trust_env: bool = False


@dataclass(frozen=True)
class BraveTransportResponse:
    """Immutable mock HTTP response shape."""

    status_code: int
    final_url: str
    body: bytes
    headers: Mapping[str, str] = field(default_factory=dict)


class BraveTransport(Protocol):
    """Injectable transport protocol for offline mock verification only."""

    async def send(self, request: BraveTransportRequest) -> BraveTransportResponse: ...


@dataclass(frozen=True)
class BraveDiscoveryReceipt:
    """Non-sensitive ledger/execution receipt (never retains raw query or search results)."""

    receipt_id: str
    preview_id: str
    reservation_id: str
    status: Literal["completed", "refused", "failed_settled", "frozen_unsettled", "canceled"]
    attempts_dispatched: int
    max_requests: int
    result_count: int
    reserved_usd: float
    settled_usd: float | None
    charge_source: str
    query_sha256: str
    created_at: str
    completed_at: str
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class BraveTransientDiscoveryResult:
    """Ephemeral discovery result returning validated destination URLs only."""

    urls: tuple[str, ...]
    receipt: BraveDiscoveryReceipt
    persisted: bool = False


def _utc_now(now: datetime | None = None) -> datetime:
    current = now or datetime.now(UTC)
    return current.astimezone(UTC) if current.tzinfo else current.replace(tzinfo=UTC)


def _credential_fingerprint(api_key: str) -> str:
    return hashlib.pbkdf2_hmac(
        "sha256",
        api_key.encode("utf-8"),
        _CREDENTIAL_KDF_SALT,
        _CREDENTIAL_KDF_ITERATIONS,
    ).hex()[:16]


def _query_digest(query: str) -> str:
    return hashlib.sha256(query.encode("utf-8")).hexdigest()


def _normalize_endpoint(url: str) -> str:
    parsed = urlsplit(url.strip())
    if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password:
        return ""
    return f"https://{parsed.netloc.lower()}{parsed.path}"


def _require_no_proxy_env() -> None:
    extra = sorted(
        name for name, val in os.environ.items() if name.casefold() in _EXTRA_PROXY_ENV_NAMES and val.strip()
    )
    if extra:
        raise BraveDiscoveryError(
            "proxy_or_transport_blocked",
            f"Brave discovery refuses configured proxy environment variables: {', '.join(extra)}",
        )
    try:
        require_unproxied_paid_transport()
    except PaidDispatchAuthorityError as exc:
        raise BraveDiscoveryError("proxy_or_transport_blocked", str(exc)) from exc


def _require_finite_money(
    value: Any,
    *,
    code: str,
    label: str,
    allow_zero: bool,
    api_key: str | None = None,
) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise BraveDiscoveryError(code, f"{label} must be a finite number", api_key=api_key)
    numeric = float(value)
    if not isfinite(numeric) or numeric < 0 or (not allow_zero and numeric == 0):
        raise BraveDiscoveryError(
            code, f"{label} must be positive" if not allow_zero else f"{label} invalid", api_key=api_key
        )
    return numeric


def _validate_request_cap(max_requests: Any, *, api_key: str | None = None) -> int:
    if isinstance(max_requests, bool) or type(max_requests) is not int:
        raise BraveDiscoveryError("invalid_request_cap", "max_requests must be an integer", api_key=api_key)
    if max_requests < 1 or max_requests > MAX_ALLOWED_REQUESTS_PER_PREVIEW:
        raise BraveDiscoveryError(
            "invalid_request_cap",
            f"max_requests must be between 1 and {MAX_ALLOWED_REQUESTS_PER_PREVIEW}",
            api_key=api_key,
        )
    return max_requests


def _validate_attestation_and_bound(
    attestation: BravePlanAttestation | None,
    *,
    max_requests: int,
    api_key: str | None = None,
) -> tuple[float, BravePlanAttestation]:
    if attestation is None:
        raise BraveDiscoveryError("missing_attestation", "Plan attestation is required", api_key=api_key)
    if not attestation.terms_attested:
        raise BraveDiscoveryError(
            "terms_not_attested",
            "Brave plan terms attestation (section 3.2 compliance) is required",
            api_key=api_key,
        )
    if attestation.auto_reload_enabled:
        raise BraveDiscoveryError(
            "auto_reload_enabled",
            "Brave discovery refuses accounts with auto-reload enabled",
            api_key=api_key,
        )
    unit_price = _require_finite_money(
        attestation.unit_price_usd_per_request,
        code="unknown_unit_price",
        label="unit_price_usd_per_request",
        allow_zero=False,
        api_key=api_key,
    )
    ceiling = _require_finite_money(
        attestation.hard_spend_ceiling_usd,
        code="zero_spend_authority",
        label="hard_spend_ceiling_usd",
        allow_zero=False,
        api_key=api_key,
    )
    if ceiling > MAX_HARD_SPEND_CEILING_USD:
        raise BraveDiscoveryError(
            "ceiling_exceeds_hard_stop",
            f"hard_spend_ceiling_usd cannot exceed ${MAX_HARD_SPEND_CEILING_USD:.2f}",
            api_key=api_key,
        )
    prepaid = _require_finite_money(
        attestation.verified_prepaid_remaining_usd,
        code="unknown_prepaid_balance",
        label="verified_prepaid_remaining_usd",
        allow_zero=True,
        api_key=api_key,
    )
    upper_bound = round(unit_price * max_requests, 6)
    if upper_bound > ceiling:
        raise BraveDiscoveryError(
            "exceeds_hard_spend_ceiling",
            f"Estimated upper bound ${upper_bound:.6f} exceeds ceiling ${ceiling:.2f}",
            api_key=api_key,
        )
    if upper_bound > prepaid:
        raise BraveDiscoveryError(
            "insufficient_prepaid_credit",
            f"Estimated upper bound ${upper_bound:.6f} exceeds prepaid balance ${prepaid:.2f}",
            api_key=api_key,
        )
    return upper_bound, attestation


def create_brave_discovery_preview(
    *,
    query: str,
    api_key: str | None,
    attestation: BravePlanAttestation | None,
    max_requests: int = 1,
    operator_reviewed_public_query: bool = False,
    endpoint: str = BRAVE_FIXED_ENDPOINT,
    ttl_seconds: int = DEFAULT_PREVIEW_TTL_SECONDS,
    now: datetime | None = None,
) -> BraveDiscoveryPreview:
    """Create a deterministic local preview bound to endpoint, query digest, cap, and balance."""
    _require_no_proxy_env()
    if not isinstance(api_key, str) or not api_key.strip():
        raise BraveDiscoveryError("missing_credential", "Explicit Brave API key is required for preview")
    if not isinstance(query, str) or not query.strip():
        raise BraveDiscoveryError("invalid_query", "A non-empty query string is required", api_key=api_key)
    if not operator_reviewed_public_query:
        raise BraveDiscoveryError(
            "unreviewed_query",
            "Operator review confirming no private corpus text leaves the machine is required",
            api_key=api_key,
        )
    if _normalize_endpoint(endpoint) != BRAVE_FIXED_ENDPOINT:
        raise BraveDiscoveryError(
            "endpoint_mismatch", "Endpoint must match the pinned Brave HTTPS URL", api_key=api_key
        )
    cap = _validate_request_cap(max_requests, api_key=api_key)
    upper_bound, validated_attestation = _validate_attestation_and_bound(attestation, max_requests=cap, api_key=api_key)
    if isinstance(ttl_seconds, bool) or type(ttl_seconds) is not int or ttl_seconds <= 0:
        raise BraveDiscoveryError("invalid_ttl", "ttl_seconds must be a positive integer", api_key=api_key)

    created = _utc_now(now)
    expires = created + timedelta(seconds=ttl_seconds)
    q_hash = _query_digest(query)
    key_fp = _credential_fingerprint(api_key)
    preview_material = (
        f"{endpoint}|{q_hash}|{cap}|{upper_bound:.6f}|{key_fp}|{validated_attestation.plan_name}|{created.isoformat()}"
    )
    preview_id = hashlib.sha256(preview_material.encode("utf-8")).hexdigest()[:24]
    return BraveDiscoveryPreview(
        preview_id=preview_id,
        backend="brave",
        endpoint=BRAVE_FIXED_ENDPOINT,
        query_sha256=q_hash,
        max_requests=cap,
        unit_price_usd_per_request=float(validated_attestation.unit_price_usd_per_request),
        estimated_upper_bound_usd=upper_bound,
        prepaid_remaining_usd=float(validated_attestation.verified_prepaid_remaining_usd),
        hard_spend_ceiling_usd=float(validated_attestation.hard_spend_ceiling_usd),
        credential_fingerprint=key_fp,
        plan_name=validated_attestation.plan_name,
        created_at=created.isoformat(),
        expires_at=expires.isoformat(),
        operator_reviewed_public_query=True,
    )


def _extract_billing_usd(
    parsed: dict[str, Any] | None,
    headers: Mapping[str, str],
    *,
    remaining_reserved: float,
) -> tuple[float | None, str]:
    raw_cost: Any = None
    source = ""
    if parsed is not None and isinstance(parsed.get("billing"), Mapping):
        billing = parsed["billing"]
        raw_cost = billing.get("charged_usd")
        source = str(billing.get("charge_source") or "brave_response_billing")
    elif headers:
        lowered = {k.lower(): v for k, v in headers.items()}
        if "x-brave-charged-usd" in lowered:
            try:
                raw_cost = float(lowered["x-brave-charged-usd"])
            except ValueError:
                return None, ""
            source = lowered.get("x-brave-charge-source", "brave_response_header")
    if isinstance(raw_cost, bool) or not isinstance(raw_cost, (int, float)):
        return None, ""
    numeric = float(raw_cost)
    if not isfinite(numeric) or numeric < 0 or numeric > round(remaining_reserved + 1e-9, 6):
        return None, ""
    return round(numeric, 6), (source or "brave_prepaid_credit")


def _extract_transient_urls(parsed: dict[str, Any]) -> tuple[str, ...]:
    web = parsed.get("web")
    if not isinstance(web, Mapping):
        return ()
    results = web.get("results")
    if not isinstance(results, list):
        return ()
    urls: list[str] = []
    for item in results:
        if len(urls) >= MAX_TRANSIENT_URLS:
            break
        if not isinstance(item, Mapping):
            continue
        raw_url = item.get("url")
        if not isinstance(raw_url, str):
            continue
        cleaned = raw_url.strip()
        split = urlsplit(cleaned)
        if split.scheme.lower() in {"http", "https"} and split.netloc and not split.username and not split.password:
            urls.append(cleaned)
    return tuple(urls)


class BraveDiscoveryExecutor:
    """Durable, fail-closed offline contract executor for ephemeral Brave URL discovery."""

    def __init__(self, state_dir: Path) -> None:
        self.state_dir = Path(state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self._state_path = self.state_dir / "brave_discovery_state.json"
        self._state_lock = FileLock(str(self.state_dir / "brave_discovery_state.json.lock"), timeout=5.0)
        self._in_flight_lock_path = self.state_dir / "brave_in_flight.lock"
        self._async_in_flight = asyncio.Lock()
        self.ledger = CostLedger(ledger_path=self.state_dir / "cost_ledger.jsonl")

    def _read_state_unlocked(self) -> dict[str, Any]:
        if not self._state_path.exists():
            return {"consumed_previews": [], "reservations": {}}
        data = json.loads(self._state_path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise BraveDiscoveryError("corrupt_state", "Brave discovery durable state is invalid")
        data.setdefault("consumed_previews", [])
        data.setdefault("reservations", {})
        return data

    def _write_state_unlocked(self, state: dict[str, Any]) -> None:
        atomic_write_text(self._state_path, json.dumps(state, indent=2, sort_keys=True) + "\n", fsync=True)

    def _reserve_before_dispatch(
        self,
        *,
        preview: BraveDiscoveryPreview,
        reservation_id: str,
        api_key: str,
        created_at: datetime,
    ) -> None:
        with self._state_lock:
            state = self._read_state_unlocked()
            frozen = [rid for rid, row in state["reservations"].items() if row.get("status") == "frozen_unsettled"]
            if frozen:
                raise BraveDiscoveryError(
                    "frozen_unsettled_reservation",
                    f"Reconciliation required before dispatch; frozen reservations: {', '.join(frozen)}",
                    api_key=api_key,
                )
            if preview.preview_id in state["consumed_previews"]:
                raise BraveDiscoveryError(
                    "preview_already_consumed",
                    f"Preview {preview.preview_id} was already consumed",
                    api_key=api_key,
                )
            state["consumed_previews"].append(preview.preview_id)
            state["reservations"][reservation_id] = {
                "preview_id": preview.preview_id,
                "reserved_usd": preview.estimated_upper_bound_usd,
                "settled_usd": None,
                "status": "active",
                "attempts_dispatched": 0,
                "max_requests": preview.max_requests,
                "created_at": created_at.isoformat(),
            }
            self._write_state_unlocked(state)

    def _increment_attempt(self, reservation_id: str) -> int:
        with self._state_lock:
            state = self._read_state_unlocked()
            row = state["reservations"][reservation_id]
            attempts = int(row.get("attempts_dispatched", 0))
            if attempts >= int(row["max_requests"]):
                raise BraveDiscoveryError("request_cap_exceeded", "Attempt cap exhausted before send")
            attempts += 1
            row["attempts_dispatched"] = attempts
            self._write_state_unlocked(state)
            return attempts

    def _finalize_reservation(
        self,
        *,
        preview: BraveDiscoveryPreview,
        reservation_id: str,
        receipt_id: str,
        status: Literal["completed", "failed_settled", "frozen_unsettled", "canceled"],
        attempts_dispatched: int,
        result_count: int,
        settled_usd: float | None,
        charge_source: str,
        created_at: datetime,
        completed_at: datetime,
        reason: str,
        api_key: str,
    ) -> BraveDiscoveryReceipt:
        clean_reason = redact_credential(reason, api_key=api_key)
        with self._state_lock:
            state = self._read_state_unlocked()
            row = state["reservations"][reservation_id]
            row["status"] = status
            row["attempts_dispatched"] = attempts_dispatched
            row["settled_usd"] = settled_usd
            row["completed_at"] = completed_at.isoformat()
            row["reason"] = clean_reason
            self._write_state_unlocked(state)

        receipt = BraveDiscoveryReceipt(
            receipt_id=receipt_id,
            preview_id=preview.preview_id,
            reservation_id=reservation_id,
            status=status,
            attempts_dispatched=attempts_dispatched,
            max_requests=preview.max_requests,
            result_count=result_count,
            reserved_usd=preview.estimated_upper_bound_usd,
            settled_usd=settled_usd,
            charge_source=charge_source,
            query_sha256=preview.query_sha256,
            created_at=created_at.isoformat(),
            completed_at=completed_at.isoformat(),
            reason=clean_reason,
        )
        if settled_usd is not None:
            self.ledger.record_event(
                operation="brave_url_discovery",
                provider="brave",
                cost_usd=settled_usd,
                model="brave-web-search",
                request_id=reservation_id,
                source="brave_discovery",
                metadata=receipt.to_dict(),
                idempotency_key=f"brave-discovery:{reservation_id}",
                require_fsync=True,
            )
        return receipt

    def reconcile_frozen_reservation(
        self,
        reservation_id: str,
        *,
        settled_usd: float,
        charge_source: str = "operator_reconciled_prepaid",
        operator_note: str = "",
        now: datetime | None = None,
    ) -> dict[str, Any]:
        """Explicitly settle a frozen reservation and unblock subsequent dispatches."""
        amount = _require_finite_money(settled_usd, code="invalid_settlement", label="settled_usd", allow_zero=True)
        ts = _utc_now(now).isoformat()
        with self._state_lock:
            state = self._read_state_unlocked()
            row = state["reservations"].get(reservation_id)
            if not isinstance(row, dict) or row.get("status") != "frozen_unsettled":
                raise BraveDiscoveryError("reconciliation_not_needed", f"Reservation {reservation_id} is not frozen")
            if amount > float(row["reserved_usd"]):
                raise BraveDiscoveryError(
                    "settlement_exceeds_reservation",
                    f"Settled ${amount:.6f} exceeds reserved ${float(row['reserved_usd']):.6f}",
                )
            row["status"] = "reconciled"
            row["settled_usd"] = round(amount, 6)
            row["reconciled_at"] = ts
            row["reconciliation_note"] = redact_credential(operator_note)
            self._write_state_unlocked(state)

        self.ledger.record_event(
            operation="brave_url_discovery_reconciled",
            provider="brave",
            cost_usd=round(amount, 6),
            model="brave-web-search",
            request_id=reservation_id,
            source="brave_discovery_reconcile",
            metadata={"reservation_id": reservation_id, "charge_source": charge_source, "reconciled_at": ts},
            idempotency_key=f"brave-reconcile:{reservation_id}",
            require_fsync=True,
        )
        return dict(row)

    def _validate_preview_binding(
        self,
        *,
        preview: BraveDiscoveryPreview,
        query: str,
        api_key: str,
        endpoint: str,
        now: datetime,
    ) -> None:
        if _normalize_endpoint(endpoint) != BRAVE_FIXED_ENDPOINT or preview.endpoint != BRAVE_FIXED_ENDPOINT:
            raise BraveDiscoveryError("endpoint_mismatch", "Endpoint mismatch against fixed Brave URL", api_key=api_key)
        if not compare_digest(_credential_fingerprint(api_key), preview.credential_fingerprint):
            raise BraveDiscoveryError(
                "credential_mismatch", "Credential does not match preview binding", api_key=api_key
            )
        if _query_digest(query) != preview.query_sha256:
            raise BraveDiscoveryError("query_mismatch", "Query does not match preview digest", api_key=api_key)
        if now > datetime.fromisoformat(preview.expires_at):
            raise BraveDiscoveryError("preview_expired", "Preview has expired before dispatch", api_key=api_key)

    def _validate_execute_inputs(
        self,
        *,
        preview: BraveDiscoveryPreview,
        query: str,
        api_key: str | None,
        attestation: BravePlanAttestation | None,
        operator_confirmed: bool,
        transport: BraveTransport | None,
        allow_mock_transport: bool,
        pages: int,
        timeout_seconds: float,
        endpoint: str,
        now: datetime,
    ) -> tuple[str, BraveTransport]:
        if not isinstance(api_key, str) or not api_key.strip():
            raise BraveDiscoveryError("missing_credential", "Explicit Brave API key is required")
        if (not allow_mock_transport or transport is None) and not LIVE_BRAVE_DISCOVERY_ENABLED:
            raise BraveDiscoveryError(
                "live_execution_disabled",
                "Live Brave discovery is disabled pending owner approval and plan terms confirmation",
                api_key=api_key,
            )
        if transport is None:
            raise BraveDiscoveryError("missing_transport", "Injected mock transport is required", api_key=api_key)
        if not operator_confirmed:
            raise BraveDiscoveryError(
                "confirmation_required", "Explicit operator confirmation is required", api_key=api_key
            )
        _require_no_proxy_env()
        self._validate_preview_binding(preview=preview, query=query, api_key=api_key, endpoint=endpoint, now=now)
        if isinstance(pages, bool) or type(pages) is not int or pages < 1 or pages > preview.max_requests:
            raise BraveDiscoveryError(
                "invalid_request_cap", "Requested pages exceed preview max_requests", api_key=api_key
            )
        bad_timeout = (
            isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, (int, float))
            or timeout_seconds <= 0
            or timeout_seconds > MAX_TIMEOUT_SECONDS
        )
        if bad_timeout:
            raise BraveDiscoveryError("invalid_timeout", "Timeout must be positive and bounded", api_key=api_key)
        upper_bound, validated_attestation = _validate_attestation_and_bound(
            attestation, max_requests=preview.max_requests, api_key=api_key
        )
        if (
            abs(upper_bound - preview.estimated_upper_bound_usd) > 1e-6
            or validated_attestation.plan_name != preview.plan_name
        ):
            raise BraveDiscoveryError("attestation_mismatch", "Plan attestation diverges from preview", api_key=api_key)
        return api_key, transport

    def _validate_response(
        self,
        response: BraveTransportResponse,
        *,
        remaining_reserved: float,
        api_key: str,
    ) -> tuple[tuple[str, ...], float | None, str, str]:
        if (
            response.status_code in _REDIRECT_STATUS_CODES
            or _normalize_endpoint(response.final_url) != BRAVE_FIXED_ENDPOINT
        ):
            return (), None, "unknown", f"redirect_blocked (status={response.status_code})"
        if len(response.body) > MAX_RESPONSE_BYTES:
            return (), None, "unknown", f"oversized_response ({len(response.body)} bytes)"
        try:
            parsed = json.loads(response.body.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            return (), None, "unknown", "malformed_response_body"
        if not isinstance(parsed, dict):
            return (), None, "unknown", "malformed_response_object"
        charged_usd, charge_source = _extract_billing_usd(
            parsed, response.headers, remaining_reserved=remaining_reserved
        )
        if response.status_code != 200:
            return (), charged_usd, charge_source, f"http_error_{response.status_code}"
        if charged_usd is None:
            return (), None, "unknown", "missing_billing_fields"
        return _extract_transient_urls(parsed), charged_usd, charge_source, ""

    async def execute(
        self,
        *,
        preview: BraveDiscoveryPreview,
        query: str,
        api_key: str | None,
        attestation: BravePlanAttestation | None,
        operator_confirmed: bool = False,
        transport: BraveTransport | None = None,
        allow_mock_transport: bool = False,
        max_results: int = 5,
        pages: int = 1,
        timeout_seconds: float = 10.0,
        endpoint: str = BRAVE_FIXED_ENDPOINT,
        now: datetime | None = None,
    ) -> BraveTransientDiscoveryResult:
        """Reserve worst-case budget, dispatch bounded mock requests, and return transient URLs only."""
        started = _utc_now(now)
        key, active_transport = self._validate_execute_inputs(
            preview=preview,
            query=query,
            api_key=api_key,
            attestation=attestation,
            operator_confirmed=operator_confirmed,
            transport=transport,
            allow_mock_transport=allow_mock_transport,
            pages=pages,
            timeout_seconds=timeout_seconds,
            endpoint=endpoint,
            now=started,
        )
        if self._async_in_flight.locked():
            raise BraveDiscoveryError("concurrent_limit_exceeded", "Another Brave discovery is active", api_key=key)
        file_in_flight = FileLock(str(self._in_flight_lock_path), timeout=0)
        try:
            file_in_flight.acquire()
        except Exception as exc:
            raise BraveDiscoveryError("concurrent_limit_exceeded", "Concurrent Brave lock held", api_key=key) from exc

        reservation_id = uuid.uuid4().hex[:16]
        receipt_id = uuid.uuid4().hex[:16]
        try:
            async with self._async_in_flight:
                self._reserve_before_dispatch(
                    preview=preview, reservation_id=reservation_id, api_key=key, created_at=started
                )
                return await self._run_reserved_attempts(
                    preview=preview,
                    reservation_id=reservation_id,
                    receipt_id=receipt_id,
                    query=query,
                    api_key=key,
                    transport=active_transport,
                    max_results=max(1, min(int(max_results), MAX_TRANSIENT_URLS)),
                    pages=pages,
                    timeout_seconds=float(timeout_seconds),
                    started=started,
                )
        finally:
            file_in_flight.release()

    async def _run_reserved_attempts(
        self,
        *,
        preview: BraveDiscoveryPreview,
        reservation_id: str,
        receipt_id: str,
        query: str,
        api_key: str,
        transport: BraveTransport,
        max_results: int,
        pages: int,
        timeout_seconds: float,
        started: datetime,
    ) -> BraveTransientDiscoveryResult:
        attempts = 0
        settled_total = 0.0
        collected_urls: list[str] = []
        headers = {"Accept": "application/json", "X-Subscription-Token": api_key}
        try:
            for _ in range(pages):
                attempts = self._increment_attempt(reservation_id)
                req = BraveTransportRequest(
                    method="GET",
                    url=BRAVE_FIXED_ENDPOINT,
                    query=query,
                    headers=headers,
                    timeout_seconds=timeout_seconds,
                    max_bytes=MAX_RESPONSE_BYTES,
                    max_results=max_results,
                )
                resp = await transport.send(req)
                remaining = round(preview.estimated_upper_bound_usd - settled_total, 6)
                urls, charged, source, error_reason = self._validate_response(
                    resp, remaining_reserved=remaining, api_key=api_key
                )
                if error_reason or charged is None:
                    final_cost = None if charged is None else round(settled_total + charged, 6)
                    reason_text = error_reason or "missing_billing_fields"
                    status: Literal["failed_settled", "frozen_unsettled"] = (
                        "frozen_unsettled" if final_cost is None else "failed_settled"
                    )
                    receipt = self._finalize_reservation(
                        preview=preview,
                        reservation_id=reservation_id,
                        receipt_id=receipt_id,
                        status=status,
                        attempts_dispatched=attempts,
                        result_count=0,
                        settled_usd=final_cost,
                        charge_source=source,
                        created_at=started,
                        completed_at=_utc_now(),
                        reason=reason_text,
                        api_key=api_key,
                    )
                    raise BraveDiscoveryError(
                        reason_text.split(" ", 1)[0], reason_text, api_key=api_key, receipt=receipt
                    )
                settled_total = round(settled_total + charged, 6)
                for url in urls:
                    if url not in collected_urls and len(collected_urls) < MAX_TRANSIENT_URLS:
                        collected_urls.append(url)
        except BraveDiscoveryError:
            raise
        except TimeoutError as exc:
            receipt = self._finalize_reservation(
                preview=preview,
                reservation_id=reservation_id,
                receipt_id=receipt_id,
                status="frozen_unsettled",
                attempts_dispatched=attempts,
                result_count=0,
                settled_usd=None,
                charge_source="unknown",
                created_at=started,
                completed_at=_utc_now(),
                reason="timeout_after_dispatch",
                api_key=api_key,
            )
            raise BraveDiscoveryError(
                "timeout_after_dispatch", "Timed out after dispatch", api_key=api_key, receipt=receipt
            ) from exc
        except (asyncio.CancelledError, KeyboardInterrupt):
            self._finalize_reservation(
                preview=preview,
                reservation_id=reservation_id,
                receipt_id=receipt_id,
                status="frozen_unsettled",
                attempts_dispatched=attempts,
                result_count=0,
                settled_usd=None,
                charge_source="unknown",
                created_at=started,
                completed_at=_utc_now(),
                reason="canceled_after_dispatch",
                api_key=api_key,
            )
            raise
        except Exception as exc:
            receipt = self._finalize_reservation(
                preview=preview,
                reservation_id=reservation_id,
                receipt_id=receipt_id,
                status="frozen_unsettled",
                attempts_dispatched=attempts,
                result_count=0,
                settled_usd=None,
                charge_source="unknown",
                created_at=started,
                completed_at=_utc_now(),
                reason=f"transport_exception: {exc}",
                api_key=api_key,
            )
            raise BraveDiscoveryError(
                "transport_error",
                f"Transport failed: {redact_credential(str(exc), api_key=api_key)}",
                api_key=api_key,
                receipt=receipt,
            ) from exc

        receipt = self._finalize_reservation(
            preview=preview,
            reservation_id=reservation_id,
            receipt_id=receipt_id,
            status="completed",
            attempts_dispatched=attempts,
            result_count=len(collected_urls),
            settled_usd=settled_total,
            charge_source="brave_prepaid_credit",
            created_at=started,
            completed_at=_utc_now(),
            reason="",
            api_key=api_key,
        )
        return BraveTransientDiscoveryResult(urls=tuple(collected_urls), receipt=receipt, persisted=False)


__all__ = [
    "BRAVE_FIXED_ENDPOINT",
    "DEFAULT_PREVIEW_TTL_SECONDS",
    "LIVE_BRAVE_DISCOVERY_ENABLED",
    "MAX_ALLOWED_REQUESTS_PER_PREVIEW",
    "MAX_HARD_SPEND_CEILING_USD",
    "MAX_RESPONSE_BYTES",
    "MAX_TIMEOUT_SECONDS",
    "MAX_TRANSIENT_URLS",
    "BraveDiscoveryError",
    "BraveDiscoveryExecutor",
    "BraveDiscoveryPreview",
    "BraveDiscoveryReceipt",
    "BravePlanAttestation",
    "BraveTransientDiscoveryResult",
    "BraveTransport",
    "BraveTransportRequest",
    "BraveTransportResponse",
    "create_brave_discovery_preview",
    "format_preview_text",
    "redact_credential",
]
