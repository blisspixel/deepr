"""Immutable contracts and credential-redaction primitives for Brave URL discovery (#470)."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from typing import Any, Literal, Protocol

_BSA_TOKEN_RE = re.compile(r"\bBSA[A-Za-z0-9_-]{8,}\b")
_HEADER_SECRET_RE = re.compile(r"(?i)(x-subscription-token|authorization)\s*[:=]\s*(?:(?:bearer|basic)\s+)?[^\s,;]+")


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
        return asdict(self)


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


__all__ = [
    "BraveDiscoveryError",
    "BraveDiscoveryPreview",
    "BraveDiscoveryReceipt",
    "BravePlanAttestation",
    "BraveTransientDiscoveryResult",
    "BraveTransport",
    "BraveTransportRequest",
    "BraveTransportResponse",
    "redact_credential",
]
