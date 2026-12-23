"""Shared source identities and support ceilings for live and replayed claims."""

import re
from typing import Any
from urllib.parse import urlsplit

# Source identifiers are compact tokens, such as URLs, ``report:<id>``, or ``doc_001``.
# Free-text evidence excerpts ground one source but are not independent origins.
_URL_SCHEME_RE = re.compile(r"^[a-z][a-z0-9+.\-]*://", re.IGNORECASE)


def canonical_url_source_key(token: str) -> str | None:
    """Return one conservative source identity for an absolute URL.

    Source independence is host based. User information, spelling variants,
    trailing dots, and ports must not let one publisher masquerade as several
    independent sources. Malformed URLs fail closed and contribute no source.
    """
    try:
        parsed = urlsplit(token)
        if parsed.username is not None or parsed.password is not None:
            return None
        _ = parsed.port  # Invalid ports cannot establish an independent publisher.
        hostname = parsed.hostname
    except (UnicodeError, ValueError):
        return None
    if not hostname:
        return None
    try:
        canonical = hostname.lower().encode("idna").decode("ascii").rstrip(".")
    except UnicodeError:
        return None
    canonical = canonical.removeprefix("www.")
    return f"url:{canonical}" if canonical else None


def _okf_bundle_origin_key(lower_token: str) -> str | None:
    """Collapse replayable OKF pointers and report markers to one origin per bundle."""
    if lower_token.startswith("okf:"):
        parts = lower_token.split(":")
        if len(parts) >= 3 and parts[1] and "#" in ":".join(parts[2:]):
            return f"okf_bundle:{parts[1]}"
        return None
    if lower_token.startswith("report:okf:"):
        parts = lower_token.split(":")
        if len(parts) >= 4 and parts[3]:
            return f"okf_bundle:{parts[3]}"
    return None


def independent_source_count(refs: list[str]) -> int:
    """Count compact identifiers once, excluding quotes and attribution metadata."""
    keys: set[str] = set()
    for ref in refs:
        if not isinstance(ref, str):
            continue
        token = ref.strip()
        if not token or any(ch.isspace() for ch in token):
            continue
        lower = token.lower()
        if lower.startswith(("conflicting:", "attribution:")):
            continue
        if bundle_key := _okf_bundle_origin_key(lower):
            keys.add(bundle_key)
        elif _URL_SCHEME_RE.match(token):
            if source := canonical_url_source_key(token):
                keys.add(source)
        else:
            keys.add(lower)
    return len(keys)


def trust_ceiling(tier: str, count: int) -> float:
    if tier in ("primary", "secondary"):
        return 1.0
    return 0.80 if count >= 2 else 0.60


def recorded_support(snapshot: dict[str, Any] | None) -> tuple[list[str], str | None]:
    """Read a complete version boundary. Old archival snapshots contain the whole belief."""
    if not isinstance(snapshot, dict):
        return [], None
    refs = snapshot.get("evidence_refs")
    inactive = snapshot.get("superseded_refs", [])
    if not isinstance(refs, list) or not isinstance(inactive, list):
        return [], None
    if not all(isinstance(ref, str) for ref in (*refs, *inactive)):
        return [], None
    omitted = set(inactive)
    current = list(dict.fromkeys(ref.strip() for ref in refs if ref.strip() and ref not in omitted))
    tier = snapshot.get("trust_class")
    return current, tier if tier in ("primary", "secondary", "tertiary") else None


def recorded_ceiling(snapshot: dict[str, Any] | None) -> float | None:
    refs, tier = recorded_support(snapshot)
    return trust_ceiling(tier, independent_source_count(refs)) if tier else None


def event_support(after: dict[str, Any], before: dict[str, Any] | None) -> dict[str, Any]:
    """Avoid copying unbounded belief history into every change event."""
    refs, tier = recorded_support(after)
    result: dict[str, Any] = {"evidence_refs": refs, "trust_class": tier}
    if before is not None:
        result["prior_trust_ceiling"] = recorded_ceiling(before)
    return result


_ARTICLES = frozenset({"a", "an", "the"})
_FORM_TOKEN_RE = re.compile(r"[^\W_]+(?:[.'\-/][^\W_]+)*", re.UNICODE)


def same_claim_form(first: str, second: str) -> bool:
    """Whether two claims are the same words, apart from case, punctuation and articles.

    This compares form only. It makes no judgment about meaning: "uploads" and
    "downloads" differ by one word and are different claims, so a source for one
    is never counted as a second source for the other. Deciding that two
    differently worded claims agree belongs to a semantic check, not this one.
    """

    def form(text: str) -> list[str]:
        return [word for word in _FORM_TOKEN_RE.findall(text.casefold()) if word not in _ARTICLES]

    left = form(first)
    return bool(left) and left == form(second)
