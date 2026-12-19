"""Shared-secret authentication policy for Deepr HTTP and Socket.IO surfaces.

The API, dashboard, and browser socket use the same fail-closed decision:
configured secrets require a constant-time exact match; missing secrets deny
access unless an operator explicitly enabled loopback-only compatibility.
"""

from __future__ import annotations

import hashlib
import hmac
import os
from collections.abc import Iterable
from enum import Enum
from urllib.parse import urlsplit

_DASHBOARD_COOKIE_SALT = b"deepr-dashboard-cookie-v1"
_MUTATING_HTTP_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

from deepr.utils.security import is_loopback_bind_host


class SharedSecretDecision(str, Enum):
    """Deterministic outcomes understood by each interface adapter."""

    ALLOW = "allow"
    NOT_CONFIGURED = "not_configured"
    UNAUTHORIZED = "unauthorized"


def env_flag(name: str) -> bool:
    """Read a conventional explicit opt-in environment flag."""
    return os.getenv(name, "").strip().lower() in {"1", "true", "yes"}


def presented_http_secret(authorization: str, api_key: str = "") -> str:
    """Select a bearer token first, then an interface-specific key header."""
    if authorization.startswith("Bearer "):
        return authorization[7:]
    return api_key


def dashboard_cookie_token(configured_secret: str) -> str:
    """Derive an HttpOnly cookie value from the dashboard shared secret."""
    if not configured_secret:
        return ""
    return hmac.new(configured_secret.encode("utf-8"), _DASHBOARD_COOKIE_SALT, hashlib.sha256).hexdigest()


def presented_secret_from_dashboard_cookie(*, cookie_value: str, configured_secret: str) -> str:
    """Return the configured secret when the dashboard cookie matches."""
    expected = dashboard_cookie_token(configured_secret)
    if not expected or not cookie_value:
        return ""
    try:
        valid = hmac.compare_digest(cookie_value, expected)
    except (TypeError, ValueError):
        return ""
    return configured_secret if valid else ""


def check_shared_secret(
    *,
    configured_secret: str,
    presented_secret: str,
    allow_unauthenticated_loopback: bool,
    remote_addr: str | None,
) -> SharedSecretDecision:
    """Authorize one caller without treating loopback locality as identity."""
    if not configured_secret:
        if allow_unauthenticated_loopback and is_loopback_bind_host(remote_addr):
            return SharedSecretDecision.ALLOW
        return SharedSecretDecision.NOT_CONFIGURED
    if not presented_secret:
        return SharedSecretDecision.UNAUTHORIZED
    try:
        valid = hmac.compare_digest(presented_secret, configured_secret)
    except (TypeError, ValueError):
        valid = False
    return SharedSecretDecision.ALLOW if valid else SharedSecretDecision.UNAUTHORIZED


def extract_host_hostname(host_header: str | None) -> str:
    """Parse the bare hostname from an HTTP ``Host`` header without trusting port/path."""
    raw = (host_header or "").strip()
    if not raw:
        return ""
    try:
        parsed = urlsplit(f"http://{raw}")
    except ValueError:
        return ""
    return (parsed.hostname or "").strip().lower()


def host_header_stays_local(host_header: str | None) -> bool:
    """True when a ``Host`` header is absent or names this machine's loopback interface.

    Browsers always send ``Host``, so a present non-loopback value on a
    loopback listener is a name that was rebound to this machine.
    """
    if host_header is None:
        return True
    return is_loopback_bind_host(extract_host_hostname(host_header))


def local_agent_source_error(*, host_header: str | None, origin: str | None, open_loopback: bool) -> str | None:
    """Return why a request to a local agent server looks browser-borne, or None.

    Agent clients send no ``Origin``. A present one that is not loopback is a
    web page from elsewhere. ``open_loopback`` marks a loopback listener that
    admits callers without a secret, where a rebound ``Host`` is refused too.
    """
    if origin is not None and ("\\" in origin or "@" in origin or not is_loopback_origin(origin)):
        return "Origin not allowed"
    if open_loopback and not host_header_stays_local(host_header):
        return "Host not allowed"
    return None


def is_loopback_origin(origin: str) -> bool:
    """True when ``origin`` is an explicit http(s) loopback origin."""
    try:
        parsed = urlsplit(origin)
    except ValueError:
        return False
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return False
    return is_loopback_bind_host(parsed.hostname)


def dashboard_origin_allowed(
    origin: str | None,
    *,
    allowed_origins: Iterable[str],
    host_header: str | None = None,
    scheme: str | None = None,
) -> bool:
    """Authorize a browser ``Origin`` for dashboard HTTP/Socket.IO without DNS-rebinding bypass."""
    if not origin:
        return False
    allowed_set = {item.strip() for item in allowed_origins if item and item.strip()}
    if origin in allowed_set:
        return True
    if not host_header or not scheme:
        return False
    expected = f"{scheme}://{host_header}"
    if origin != expected:
        return False
    hostname = extract_host_hostname(host_header)
    return is_loopback_bind_host(hostname)


def browser_request_csrf_error(
    *,
    method: str,
    host_header: str | None,
    origin: str | None,
    sec_fetch_site: str | None,
    allowed_origins: Iterable[str],
    scheme: str | None,
    require_loopback_host: bool,
) -> str | None:
    """Return a refusal reason if a browser request violates Host/Origin/CSRF rules."""
    if require_loopback_host:
        hostname = extract_host_hostname(host_header)
        if not hostname or not is_loopback_bind_host(hostname):
            return "Host header must be a loopback address in loopback mode"
    if origin and not dashboard_origin_allowed(
        origin,
        allowed_origins=allowed_origins,
        host_header=host_header,
        scheme=scheme,
    ):
        return "Cross-origin dashboard request rejected"
    if method.upper() in _MUTATING_HTTP_METHODS and (sec_fetch_site or "").strip().lower() == "cross-site":
        return "Cross-site state-changing request rejected"
    return None
