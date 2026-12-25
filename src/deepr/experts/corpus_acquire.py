"""Acquire sources into an expert's corpus (Deepr fetches; nobody hands it files).

`expert retain` takes a path, which means a person has to go and get the source
first. That leaves acquisition outside the system: the expert cannot extend its
own corpus, cannot re-fetch when a source moves, and cannot act on a gap it
found. This module closes that.

Uses the existing fetch stack rather than a second one, so the same address
pinning, redirect handling, and content extraction apply as everywhere else in
Deepr.

Refresh is idempotent by content, not by HTTP: an unchanged page re-fetches and
re-hashes to the same sha, so nothing new is written. There are no
conditional-GET validators - a re-fetch is a full download that is then
discarded. That costs bandwidth and saves correctness, and the correctness is
what the corroboration counts depend on.

Costs network only. No model call, no metered surface.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any

from deepr.experts.corpus_content_quality import assess_acquired_content
from deepr.experts.corpus_store import CorpusStore

ACQUIRE_SCHEMA_VERSION = "deepr-expert-acquire-v1"

_MIN_USEFUL_CHARS = 200
"""Below this a fetch produced a nav shell or an error page, not a source."""

_MAX_SOURCE_CHARS = 400_000


@dataclass
class AcquiredSource:
    """One fetch attempt. Failure is recorded, not raised."""

    url: str
    status: str
    """retained | unchanged | too_short | too_large | unusable_content | fetch_failed | blocked"""
    sha256: str = ""
    origin_key: str = ""
    title: str = ""
    byte_len: int = 0
    detail: str = ""
    observed_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    final_url: str = ""
    http_status: int | None = None
    content_type: str = ""
    extraction_representation: str = "plain_text"
    read_depth: str = "full_text"
    coverage_gaps: list[str] = field(default_factory=list)
    quality_reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AcquireResult:
    """What one acquire run fetched and retained."""

    expert_name: str
    schema_version: str = ACQUIRE_SCHEMA_VERSION
    sources: list[AcquiredSource] = field(default_factory=list)
    cost_usd: float = 0.0
    limitations: list[str] = field(default_factory=list)

    @property
    def retained(self) -> list[AcquiredSource]:
        return [s for s in self.sources if s.status == "retained"]

    @property
    def failed(self) -> list[AcquiredSource]:
        return [s for s in self.sources if s.status in {"fetch_failed", "blocked"}]

    @property
    def exit_code(self) -> int:
        """0 all fetched, 1 partial, 2 nothing usable."""
        if not self.sources:
            return 2
        usable = [s for s in self.sources if s.status in {"retained", "unchanged"}]
        if len(usable) == len(self.sources):
            return 0
        return 1 if usable else 2

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "expert": self.expert_name,
            "cost_usd": self.cost_usd,
            "totals": {
                "attempted": len(self.sources),
                "retained": len(self.retained),
                "failed": len(self.failed),
                "unusable_content": sum(s.status == "unusable_content" for s in self.sources),
            },
            "sources": [s.to_dict() for s in self.sources],
            "limitations": self.limitations,
        }


def _origin_key_for(url: str) -> str:
    """Publisher identity, so a site's many pages stay one origin."""
    from deepr.experts.belief_support import canonical_url_source_key

    return canonical_url_source_key(url) or "url:unknown"


def _as_source_text(page: Any, url: str) -> str:
    """Render fetched content as the markdown the corpus retains.

    Only the body is hashed. Anything that varies between two fetches of the
    same document must stay out, because this text is what decides identity.

    A ``fetched_at`` date in the body made every refresh a new sha, so one page
    refreshed daily read as seven independent sources by the end of a week. The
    URL was the same bug half-fixed: the identical document mirrored at two
    addresses hashed differently, counted as two entries, and therefore as two
    independent origins - which is exactly the inflation the independence
    measurement exists to catch, defeated before it ever runs.

    URL and title are per-entry metadata on ``CorpusEntry``, where they are
    kept and do not change identity.
    """
    return (getattr(page, "text", "") or "").strip()


async def acquire_sources(
    *,
    expert_name: str,
    urls: list[str],
    corpus: CorpusStore,
    fetch_page: Any,
    trust_class: str = "tertiary",
) -> AcquireResult:
    """Fetch each URL and retain what came back.

    ``fetch_page`` is injected (an awaitable url -> page) so this is unit
    testable with no network. One failed URL never aborts the run: a partial
    corpus is more useful than none, and the failures are reported.
    Web acquisition is not source review; only a deliberate caller-supplied
    classification can override the conservative default.
    """
    result = AcquireResult(expert_name=expert_name)
    seen: set[str] = set()

    for raw_url in urls:
        url = str(raw_url).strip()
        if not url or url in seen:
            continue
        seen.add(url)

        try:
            page = await fetch_page(url)
        except Exception as exc:
            result.sources.append(
                AcquiredSource(
                    url=url, status="fetch_failed", detail=str(exc)[:300], observed_at=datetime.now(UTC).isoformat()
                )
            )
            continue

        observed_at = datetime.now(UTC).isoformat()
        status_code = getattr(page, "status_code", 0)
        if isinstance(status_code, bool) or not isinstance(status_code, int):
            status_code = 0
        if not 200 <= status_code < 300:
            result.sources.append(
                AcquiredSource(
                    url=url,
                    status="fetch_failed",
                    http_status=status_code,
                    observed_at=observed_at,
                    detail=(f"HTTP {status_code}" if status_code else "Fetch did not produce an HTTP response"),
                )
            )
            continue

        text = _as_source_text(page, url)
        content_type = str(getattr(page, "content_type", "") or "")
        quality = assess_acquired_content(
            text,
            content_type=content_type,
            url=url,
            min_chars=_MIN_USEFUL_CHARS,
            max_chars=_MAX_SOURCE_CHARS,
        )
        if not quality.usable:
            result.sources.append(
                AcquiredSource(
                    url=url,
                    status=quality.status,
                    observed_at=observed_at,
                    http_status=status_code,
                    content_type=quality.content_type,
                    extraction_representation=quality.extraction_representation,
                    read_depth=quality.read_depth,
                    coverage_gaps=list(quality.coverage_gaps),
                    quality_reason=quality.reason,
                    detail=quality.detail,
                )
            )
            continue

        final_url = str(getattr(page, "url", "") or url)
        entry, was_new = corpus.add(
            text,
            origin_key=_origin_key_for(final_url),
            title=(getattr(page, "title", "") or url)[:200],
            url=final_url,
            publisher=_origin_key_for(final_url).removeprefix("url:"),
            kind="web_page",
            trust_class=trust_class,
            fetched_at=observed_at,
        )
        result.sources.append(
            AcquiredSource(
                url=url,
                status="retained" if was_new else "unchanged",
                sha256=entry.sha256,
                origin_key=entry.origin_key,
                title=entry.title,
                byte_len=entry.byte_len,
                final_url=final_url,
                observed_at=observed_at,
                http_status=status_code,
                content_type=quality.content_type,
                extraction_representation=quality.extraction_representation,
                read_depth=quality.read_depth,
                coverage_gaps=list(quality.coverage_gaps),
                quality_reason=quality.reason,
            )
        )

    origins = {s.origin_key for s in result.sources if s.origin_key}
    if len(origins) == 1 and len(result.retained) > 1:
        result.limitations.append(
            f"All sources came from one origin ({next(iter(origins))}). Agreement "
            "within one publisher is not corroboration."
        )
    unusable = [s for s in result.sources if s.status == "unusable_content"]
    if unusable:
        result.limitations.append(
            f"{len(unusable)} URL(s) returned unreadable/non-prose content and were excluded from the retained corpus."
        )
    if result.failed:
        result.limitations.append(
            f"{len(result.failed)} URL(s) could not be fetched; the corpus reflects only what arrived."
        )
    return result


def default_fetch_page() -> Any:
    """The standard Deepr fetch path, so acquisition inherits its safeguards."""
    from deepr.tools.browser_backend import BuiltinBrowserBackend

    backend = BuiltinBrowserBackend()

    async def _fetch(url: str) -> Any:
        return await backend.fetch_page(url)

    return _fetch
