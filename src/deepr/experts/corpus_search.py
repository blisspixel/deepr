"""Find candidate sources for a query. The channel Deepr did not have.

Acquisition could fetch a URL but not discover one, so every corpus began with
a person naming addresses. That is the weakest of the three channels
researchers use, and it caps an expert at whatever someone already knew to
look for.

This is deliberately thin. It returns candidate URLs and nothing else: no
ranking beyond what the engine gave, no relevance judgment, no filtering on
content. Selection pressure belongs upstream in the acquisition plan, which
decides *what to ask*, and downstream in the independence measurement, which
decides whether what came back is worth anything. A search module that also
judged quality would be three decisions in one place with no way to inspect
any of them.

Costs network only. No model call, no metered surface, no API key.
"""

from __future__ import annotations

import asyncio
import re
import time
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

_ENDPOINT = "https://lite.duckduckgo.com/lite/"
_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) DeeprResearch/1.0"
_HREF_RE = re.compile(r'href="(https?://[^"]+)"', re.IGNORECASE)

_ENGINE_HOSTS = ("duckduckgo.com", "duck.com")

_JUNK_SUFFIXES = (".jpg", ".jpeg", ".png", ".gif", ".svg", ".ico", ".css", ".js", ".zip")

_MIN_INTERVAL_S = 2.5
"""Minimum gap between searches, process-wide.

Learned the expensive way: five expert builds running concurrently put roughly
120 queries at one endpoint in a burst, and three of the five came back with
zero URLs and no error. A rate limit that answers 200-with-nothing is
indistinguishable from a topic nobody has written about, which is the worst
shape a failure can take - it looks like a finding."""

_throttle_lock: asyncio.Lock | None = None
_last_request_at = 0.0


async def _throttle(min_interval_s: float | None = None) -> None:
    """Serialize searches across every concurrent caller in this process.

    The interval is a parameter so tests can set it to zero. A throttle that
    also slows the suite by two and a half minutes buys one problem with
    another, and a slow suite is the kind of debt that gets paid by running it
    less often.
    """
    interval = _MIN_INTERVAL_S if min_interval_s is None else min_interval_s
    if interval <= 0:
        return
    global _throttle_lock, _last_request_at
    if _throttle_lock is None:
        _throttle_lock = asyncio.Lock()
    async with _throttle_lock:
        wait = interval - (time.monotonic() - _last_request_at)
        if wait > 0:
            await asyncio.sleep(wait)
        _last_request_at = time.monotonic()


@dataclass
class SearchHit:
    """One candidate source, with the query that surfaced it."""

    url: str
    query: str
    arm: str = ""

    @property
    def host(self) -> str:
        return urlparse(self.url).netloc.lower().removeprefix("www.")

    def to_dict(self) -> dict[str, Any]:
        return {"url": self.url, "query": self.query, "arm": self.arm, "host": self.host}


@dataclass
class SearchResult:
    """What a plan turned up, and what it failed to turn up."""

    hits: list[SearchHit] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)
    stopped_early: str = ""
    """Why the plan stopped short, named rather than left as a silent truncation."""
    unrun_queries: int = 0
    answered: int = 0
    """Queries that returned anything. Zero across a whole plan means throttled,
    not that the subject is unwritten."""
    attempted_arms: set[str] = field(default_factory=set)
    """Every arm the plan ran, so an arm can be reported as contributing nothing.

    Derived from failures alone, an arm whose every result was already seen
    showed as neither found nor failed - invisible rather than reported. That
    is a check passing because its subject is missing rather than sound."""
    planned_arms: set[str] = field(default_factory=set)
    """The arms this plan actually contains, which is not always every arm.

    ``plan_queries`` emits a terminology arm only for some subjects, so a plan
    can legitimately hold five of the six declared arms. Coverage has to be
    judged against what was planned rather than against the constant."""
    per_arm_budget: dict[str, int] = field(default_factory=dict)
    arm_planned_queries: dict[str, int] = field(default_factory=dict)
    arm_attempted_queries: dict[str, int] = field(default_factory=dict)
    arm_urls_found: dict[str, int] = field(default_factory=dict)
    arm_urls_selected: dict[str, int] = field(default_factory=dict)
    arm_failed_queries: dict[str, int] = field(default_factory=dict)

    @property
    def distinct_hosts(self) -> set[str]:
        return {hit.host for hit in self.hits}

    def per_arm_summary(self) -> dict[str, dict[str, Any]]:
        """Per-arm planned, attempted, found, selected, failed, and completion status."""
        arms = sorted(
            self.planned_arms | self.attempted_arms | set(self.arm_planned_queries) | set(self.arm_attempted_queries)
        )
        selected_counts: dict[str, int] = {}
        for hit in self.hits:
            if hit.arm:
                selected_counts[hit.arm] = selected_counts.get(hit.arm, 0) + 1
        summary: dict[str, dict[str, Any]] = {}
        for arm in arms:
            planned_q = int(self.arm_planned_queries.get(arm, 0))
            attempted_q = int(self.arm_attempted_queries.get(arm, 1 if arm in self.attempted_arms else 0))
            selected = int(self.arm_urls_selected.get(arm, selected_counts.get(arm, 0)))
            found = int(self.arm_urls_found.get(arm, selected))
            failed = int(self.arm_failed_queries.get(arm, 0))
            summary[arm] = {
                "initial_url_budget": self.per_arm_budget.get(arm),
                "queries_planned": planned_q,
                "queries_attempted": attempted_q,
                "urls_found": found,
                "urls_selected": selected,
                "queries_failed": failed,
                "unsupported": selected == 0,
                # An arm is complete only when all planned queries actually ran, not merely because URLs arrived.
                "complete": planned_q > 0 and attempted_q >= planned_q,
            }
        return summary

    def arms_that_found_nothing(self) -> list[str]:
        """Arms that returned nothing, named rather than quietly absent.

        An adversarial arm that finds nothing is a real signal: either the
        subject genuinely has no published critics, or the phrasing did not
        reach them. Both are worth knowing before the corpus is called
        balanced.
        """
        found = {hit.arm for hit in self.hits if hit.arm}
        attempted = set(self.attempted_arms) | {q.split("::", 1)[0] for q in self.failures if "::" in q}
        return sorted(attempted - found)

    @property
    def every_arm_tried(self) -> bool:
        """True once each arm has run at least one query.

        The gate on early stopping. Coverage reached during the descriptive
        arm is not coverage; it is the popular half of the subject.

        Judged against the arms this plan holds, not the ``ARMS`` constant.
        The check was hardcoded to 5 while ``ARMS`` held 6, so a plan
        containing all six could stop with one arm never run. Comparing to
        ``len(ARMS)`` instead would be worse: ``plan_queries`` emits no
        terminology queries for many subjects, so the gate would never open,
        early stopping would never fire, and the run would issue every query -
        the ~120-request burst that got three builds rate-limited and is the
        reason any of this exists.

        An empty ``planned_arms`` means the caller built a result by hand
        rather than through ``run_search_plan``; falling back to the attempted
        set keeps that from reading as permanently incomplete.
        """
        if not self.planned_arms:
            return bool(self.attempted_arms)
        return self.planned_arms <= self.attempted_arms

    @property
    def looks_throttled(self) -> bool:
        """Every query silent is a rate limit wearing the costume of a result."""
        return self.answered == 0 and len(self.failures) >= 5

    def to_dict(self) -> dict[str, Any]:
        from deepr.experts.scholarly_identifiers import summarize_work_editions

        work_summary = summarize_work_editions([hit.to_dict() for hit in self.hits])
        return {
            "looks_throttled": self.looks_throttled,
            "stopped_early": self.stopped_early,
            "partial": bool(self.stopped_early or self.unrun_queries > 0 or self.failures),
            "unrun_queries": self.unrun_queries,
            "answered": self.answered,
            "hit_count": len(self.hits),
            "distinct_hosts": len(self.distinct_hosts),
            "distinct_work_roots": work_summary["distinct_work_roots"],
            "same_work_edition_groups": work_summary["same_work_edition_groups"],
            "planned_arms": sorted(self.planned_arms),
            "attempted_arms": sorted(self.attempted_arms),
            "per_arm_budget": dict(self.per_arm_budget),
            "per_arm_summary": self.per_arm_summary(),
            "hits": [hit.to_dict() for hit in self.hits],
            "failures": self.failures,
            "arms_that_found_nothing": self.arms_that_found_nothing(),
            "unsupported_arms": self.arms_that_found_nothing(),
        }


def _is_candidate(url: str) -> bool:
    host = urlparse(url).netloc.lower()
    if not host or any(engine in host for engine in _ENGINE_HOSTS):
        return False
    return not url.lower().endswith(_JUNK_SUFFIXES)


def parse_result_urls(html: str, limit: int) -> list[str]:
    """Pull candidate URLs out of a results page, in the order given.

    Order is the engine's, kept rather than re-scored. Deepr has no basis for
    a better ranking here and inventing one would be a judgment nobody could
    inspect.
    """
    seen: list[str] = []
    for url in _HREF_RE.findall(html or ""):
        cleaned = url.split("&amp;")[0].strip()
        if _is_candidate(cleaned) and cleaned not in seen:
            seen.append(cleaned)
            if len(seen) >= limit:
                break
    return seen


async def search_once(
    query: str, *, limit: int = 6, client: Any = None, min_interval_s: float | None = None
) -> list[str]:
    """Run one query. Returns candidate URLs, or empty on any failure.

    Never raises: one dead query must not abort a plan of thirty.
    """
    import httpx

    await _throttle(min_interval_s)
    owns_client = client is None
    # trust_env=False so proxy environment variables cannot silently reroute a
    # search, and no redirect chasing so a result page cannot walk this
    # somewhere unintended. The endpoint answers the POST directly.
    client = client or httpx.AsyncClient(timeout=25.0, trust_env=False, follow_redirects=False)
    try:
        response = await client.post(_ENDPOINT, data={"q": query}, headers={"User-Agent": _USER_AGENT})
        if response.status_code >= 400:
            return []
        return parse_result_urls(response.text, limit)
    except Exception:
        return []
    finally:
        if owns_client:
            await client.aclose()


def interleave_by_arm(queries: list[Any]) -> list[Any]:
    """Round-robin across arms rather than running each arm to exhaustion.

    Stopping early is only safe if the arms are interleaved. Run arm by arm and
    a coverage stop fires during the descriptive arm, so the adversarial and
    primary queries - the ones that exist because nobody runs them unprompted -
    never execute at all. That would be worse than not stopping.
    """
    buckets: dict[str, list[Any]] = {}
    for query in queries:
        buckets.setdefault(query.arm, []).append(query)
    ordered: list[Any] = []
    while any(buckets.values()):
        for arm in list(buckets):
            if buckets[arm]:
                ordered.append(buckets[arm].pop(0))
    return ordered


def _arm_query_counts(queries: list[Any]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for query in queries:
        if query.arm:
            counts[query.arm] = counts.get(query.arm, 0) + 1
    return counts


def _initial_arm_budgets(planned_arms: set[str], max_urls: int) -> dict[str, int]:
    if not planned_arms or max_urls <= 0:
        return {}
    share = max(1, max_urls // len(planned_arms))
    return {arm: share for arm in sorted(planned_arms)}


def _add_unique_hits(
    result: SearchResult,
    *,
    urls: list[str],
    query: Any,
    seen: set[str],
    arm_cap: int | None,
    max_urls: int,
) -> int:
    added = 0
    for url in urls:
        if len(result.hits) >= max_urls:
            break
        if arm_cap is not None and result.arm_urls_selected.get(query.arm, 0) >= arm_cap:
            break
        if url in seen:
            continue
        seen.add(url)
        result.hits.append(SearchHit(url=url, query=query.text, arm=query.arm))
        if query.arm:
            result.arm_urls_selected[query.arm] = result.arm_urls_selected.get(query.arm, 0) + 1
        added += 1
    return added


def _stop_reason(result: SearchResult, *, max_urls: int, target_hosts: int) -> str:
    if len(result.hits) >= max_urls:
        return f"reached the {max_urls}-URL ceiling"
    if target_hosts and len(result.distinct_hosts) >= target_hosts and result.every_arm_tried:
        return f"reached {len(result.distinct_hosts)} distinct hosts"
    return ""


async def run_search_plan(
    plan: Any,
    *,
    per_query: int = 4,
    max_urls: int = 60,
    max_queries: int | None = None,
    target_hosts: int = 0,
    client: Any = None,
    on_progress: Any = None,
    min_interval_s: float | None = None,
) -> SearchResult:
    """Execute an acquisition plan with bounded per-arm round-robin URL quotas.

    Each planned arm keeps a fair initial URL budget in the first round so
    early arms cannot consume ``max_urls`` before adversarial, primary, or
    terminology arms run. Remaining budget is reallocated across subsequent
    round-robin queries without ever exceeding ``max_urls`` or query limits.
    """
    seen: set[str] = set()
    all_queries = interleave_by_arm(list(plan.queries))
    queries = all_queries[:max_queries] if max_queries is not None and max_queries >= 0 else all_queries
    planned_arms = {q.arm for q in queries if q.arm}
    budgets = _initial_arm_budgets(planned_arms, max_urls)
    result = SearchResult(
        planned_arms=planned_arms,
        per_arm_budget=budgets,
        arm_planned_queries=_arm_query_counts(queries),
    )

    for index, query in enumerate(queries, 1):
        reason = _stop_reason(result, max_urls=max_urls, target_hosts=target_hosts)
        if reason:
            result.stopped_early = reason
            result.unrun_queries = len(all_queries) - index + 1
            break

        first_round = bool(query.arm) and query.arm not in result.attempted_arms
        if query.arm:
            result.attempted_arms.add(query.arm)
            result.arm_attempted_queries[query.arm] = result.arm_attempted_queries.get(query.arm, 0) + 1
        if on_progress:
            on_progress(f"query {index}/{len(queries)} [{query.arm}] {query.text[:60]}")

        urls = await search_once(query.text, limit=per_query, client=client, min_interval_s=min_interval_s)
        if query.arm:
            result.arm_urls_found[query.arm] = result.arm_urls_found.get(query.arm, 0) + len(urls)
        if not urls:
            result.failures.append(f"{query.arm}::{query.text}")
            if query.arm:
                result.arm_failed_queries[query.arm] = result.arm_failed_queries.get(query.arm, 0) + 1
            continue
        result.answered += 1
        arm_cap = budgets.get(query.arm) if first_round and max_urls >= len(planned_arms) else None
        _add_unique_hits(result, urls=urls, query=query, seen=seen, arm_cap=arm_cap, max_urls=max_urls)

    if not result.stopped_early and len(all_queries) > len(queries):
        result.unrun_queries = len(all_queries) - len(queries)
        result.stopped_early = f"reached the {max_queries}-query ceiling"

    return result
