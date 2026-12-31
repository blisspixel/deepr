"""Deterministic $0 freshness guards for synthesized expert briefs (#398).

Records a structural dependency receipt when a brief is synthesized (study
fingerprint, generation timestamp, resolved scope, cited source SHAs, active
in-scope source SHAs, and cited belief revision counts) and evaluates whether
the brief can safely be reused as current evidence or as a historical as-of
view, or must drop down to retained source evidence.

Determinism boundary:
- Code checks exact provenance, recorded timestamps, declared scope
  (origin/kind), source supersession/withdrawal, and belief revision counts.
- Code never infers semantic relevance from prose keywords and never performs
  model calls, network calls, or canonical writes.
- A stale brief may still be viewed as historical record for an earlier
  ``as_of`` cutoff, but must never shortcut current retrieval.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field, replace
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlsplit

from deepr.experts.beliefs import BeliefStore
from deepr.experts.brief_contracts import ExpertBrief
from deepr.experts.consult_support import bind_study
from deepr.experts.corpus_store import CorpusEntry
from deepr.experts.record_identity import position_thread_id
from deepr.experts.record_time import parse_iso, utc_now
from deepr.experts.study_contracts import StudyResult

BRIEF_FRESHNESS_SCHEMA_VERSION = "deepr-brief-freshness-v1"
BRIEF_FRESHNESS_KIND = "deepr.expert.brief_freshness"


def _normalize_origin_token(value: str) -> str:
    raw = (value or "").strip().lower()
    if not raw:
        return ""
    if "://" in raw:
        try:
            host = urlsplit(raw).hostname
        except ValueError:
            host = None
        if host:
            return host.lower()
    return raw


@dataclass(frozen=True)
class BriefScope:
    """Explicitly declared structural scope for brief freshness detection."""

    mode: str = "whole_corpus"
    origins: tuple[str, ...] = ()
    kinds: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "origins": list(self.origins),
            "kinds": list(self.kinds),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> BriefScope:
        if not isinstance(data, dict):
            return cls()
        mode = str(data.get("mode") or "whole_corpus")
        origins = tuple(_normalize_origin_token(str(x)) for x in (data.get("origins") or ()) if str(x).strip())
        kinds = tuple(str(x).strip().lower() for x in (data.get("kinds") or ()) if str(x).strip())
        return cls(mode=mode, origins=origins, kinds=kinds)


def entry_in_scope(entry: CorpusEntry, scope: BriefScope) -> bool:
    """Return whether a retained corpus entry falls within declared scope."""
    if scope.mode == "whole_corpus":
        return True
    entry_origin = _normalize_origin_token(entry.origin_key)
    entry_url_host = _normalize_origin_token(entry.url)
    entry_kind = (entry.kind or "").strip().lower()
    origin_ok = not scope.origins or entry_origin in scope.origins or entry_url_host in scope.origins
    kind_ok = not scope.kinds or entry_kind in scope.kinds
    if not scope.origins and not scope.kinds:
        return True
    return origin_ok and kind_ok


def position_source_shas(position: Any, findings_by_id: dict[str, Any]) -> tuple[str, ...]:
    """Resolve sorted unique corpus SHA-256 hashes cited by a position's findings."""
    shas: set[str] = set()
    for fid in getattr(position, "supported_by", ()) or ():
        finding = findings_by_id.get(fid)
        if finding is not None:
            shas.update(str(sha) for sha in (finding.corpus_shas or ()) if str(sha))
    return tuple(sorted(shas))


def position_source_refs(position: Any, findings_by_id: dict[str, Any]) -> list[str]:
    """Resolve all canonical source refs and sha256 tokens behind a brief position."""
    refs = [str(ref) for ref in (getattr(position, "evidence_refs", ()) or ())]
    refs.extend(f"sha256:{sha}" for sha in position_source_shas(position, findings_by_id))
    return refs


@dataclass(frozen=True)
class BriefFreshnessReceipt:
    """Immutable dependency snapshot captured when an expert brief is formed."""

    study_fingerprint: str
    generated_at: str
    resolved_scope: BriefScope
    cited_source_shas: tuple[str, ...]
    in_scope_source_shas: tuple[str, ...]
    cited_belief_revisions: dict[str, int] = field(default_factory=dict)
    position_sources: dict[str, tuple[str, ...]] = field(default_factory=dict)
    cited_belief_ids: tuple[str, ...] = ()
    schema_version: str = BRIEF_FRESHNESS_SCHEMA_VERSION
    synthesis_sha256: str = ""

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "schema_version": self.schema_version,
            "study_fingerprint": self.study_fingerprint,
            "generated_at": self.generated_at,
            "resolved_scope": self.resolved_scope.to_dict(),
            "cited_source_shas": list(self.cited_source_shas),
            "in_scope_source_shas": list(self.in_scope_source_shas),
            "cited_belief_revisions": dict(sorted(self.cited_belief_revisions.items())),
        }
        if self.synthesis_sha256:
            payload["synthesis_sha256"] = self.synthesis_sha256
        if self.position_sources:
            payload["position_sources"] = {str(tid): list(shas) for tid, shas in sorted(self.position_sources.items())}
        if self.cited_belief_ids:
            payload["cited_belief_ids"] = list(self.cited_belief_ids)
        return payload

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> BriefFreshnessReceipt | None:
        if not isinstance(data, dict) or data.get("schema_version") != BRIEF_FRESHNESS_SCHEMA_VERSION:
            return None
        generated_at = str(data.get("generated_at") or "").strip()
        if not generated_at:
            return None
        raw_beliefs = data.get("cited_belief_revisions")
        belief_revs: dict[str, int] = {}
        if isinstance(raw_beliefs, dict):
            for bid, count in raw_beliefs.items():
                if isinstance(count, int) and not isinstance(count, bool):
                    belief_revs[str(bid)] = count
        raw_pos = data.get("position_sources")
        pos_sources: dict[str, tuple[str, ...]] = {}
        if isinstance(raw_pos, dict):
            for tid, shas in raw_pos.items():
                if isinstance(shas, (list, tuple)):
                    pos_sources[str(tid)] = tuple(sorted({str(s) for s in shas if str(s)}))
        raw_cited_beliefs = data.get("cited_belief_ids") or ()
        cited_belief_ids = tuple(sorted({str(b) for b in raw_cited_beliefs if str(b)}))
        return cls(
            study_fingerprint=str(data.get("study_fingerprint") or ""),
            generated_at=generated_at,
            synthesis_sha256=str(data.get("synthesis_sha256") or ""),
            resolved_scope=BriefScope.from_dict(data.get("resolved_scope")),
            cited_source_shas=tuple(sorted({str(s) for s in (data.get("cited_source_shas") or ()) if str(s)})),
            in_scope_source_shas=tuple(sorted({str(s) for s in (data.get("in_scope_source_shas") or ()) if str(s)})),
            cited_belief_revisions=belief_revs,
            position_sources=pos_sources,
            cited_belief_ids=cited_belief_ids,
        )


@dataclass(frozen=True)
class BriefFreshnessVerdict:
    """Deterministic freshness guard outcome for one brief evaluation."""

    expert_name: str
    status: str
    usable_for_current: bool
    usable_for_as_of: bool
    historical_only: bool
    fallback_to_sources: bool
    as_of: str | None = None
    generated_at: str = ""
    reasons: tuple[str, ...] = ()
    withdrawn_sources: tuple[str, ...] = ()
    superseded_sources: tuple[str, ...] = ()
    added_in_scope_sources: tuple[str, ...] = ()
    ignored_out_of_scope_sources: tuple[str, ...] = ()
    revised_beliefs: tuple[str, ...] = ()
    post_cutoff_changes_isolated: int = 0
    position_statuses: dict[str, dict[str, Any]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "schema_version": BRIEF_FRESHNESS_SCHEMA_VERSION,
            "kind": BRIEF_FRESHNESS_KIND,
            "expert_name": self.expert_name,
            "status": self.status,
            "usable_for_current": self.usable_for_current,
            "usable_for_as_of": self.usable_for_as_of,
            "historical_only": self.historical_only,
            "fallback_to_sources": self.fallback_to_sources,
            "as_of": self.as_of,
            "generated_at": self.generated_at,
            "reasons": list(self.reasons),
            "withdrawn_sources": list(self.withdrawn_sources),
            "superseded_sources": list(self.superseded_sources),
            "added_in_scope_sources": list(self.added_in_scope_sources),
            "ignored_out_of_scope_sources": list(self.ignored_out_of_scope_sources),
            "revised_beliefs": list(self.revised_beliefs),
            "post_cutoff_changes_isolated": self.post_cutoff_changes_isolated,
            "cost_usd": 0.0,
            "writes_canonical_state": False,
        }
        if self.position_statuses:
            payload["position_statuses"] = dict(self.position_statuses)
        return payload


def _store_events(belief_store: BeliefStore) -> list[Any]:
    events = belief_store.iter_events()
    return events if events else list(belief_store.changes)


def _event_utc(ts: Any) -> datetime | None:
    if isinstance(ts, datetime):
        return ts if ts.tzinfo is not None else ts.replace(tzinfo=UTC)
    if isinstance(ts, str) and ts.strip():
        return parse_iso(ts)
    return None


def _belief_event_count_by_id(belief_store: BeliefStore, cutoff: datetime | None = None) -> tuple[dict[str, int], int]:
    counts: dict[str, int] = {}
    isolated = 0
    for ev in _store_events(belief_store):
        bid = str(getattr(ev, "belief_id", "") or "")
        if not bid:
            continue
        ts = _event_utc(getattr(ev, "timestamp", None))
        if cutoff is not None and ts is not None and ts > cutoff:
            isolated += 1
            continue
        counts[bid] = counts.get(bid, 0) + 1
    return counts, isolated


def _synthesis_digest(brief: ExpertBrief, generated_at: str) -> str:
    """Bind completion to one synthesis, excluding the receipt and transient accounting."""
    snapshot = asdict(replace(brief, freshness_receipt={}, cost_usd=0.0))
    encoded = json.dumps([generated_at, snapshot], sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _completed_at(value: str) -> datetime | None:
    """Require an explicit zone on a synthesis clock."""
    try:
        instant = datetime.fromisoformat(value)
    except ValueError:
        return None
    return instant if instant.tzinfo is not None else None


def build_freshness_receipt(
    brief: ExpertBrief,
    *,
    study: StudyResult | None,
    entries: Sequence[CorpusEntry],
    belief_store: BeliefStore | None = None,
    scope: BriefScope | None = None,
    generated_at: str | None = None,
) -> BriefFreshnessReceipt:
    """Stamp the completed synthesis. Explicit times are for replay of known completions."""
    resolved_scope = scope or BriefScope(mode="whole_corpus")
    findings_by_id = {f.finding_id: f for f in (study.findings if study is not None else ()) if f.finding_id}
    cited_shas: set[str] = set()
    position_sources: dict[str, tuple[str, ...]] = {}
    for pos in brief.positions:
        shas = position_source_shas(pos, findings_by_id)
        if getattr(pos, "question", ""):
            position_sources[position_thread_id(pos.question)] = shas
        cited_shas.update(shas)
    in_scope_shas = sorted(
        {e.sha256 for e in entries if e.sha256 and e.is_active and entry_in_scope(e, resolved_scope)}
    )
    if not cited_shas:
        cited_shas.update(in_scope_shas)
    belief_revs: dict[str, int] = {}
    cited_belief_ids: list[str] = []
    if belief_store is not None:
        event_counts, _ = _belief_event_count_by_id(belief_store)
        for bid in sorted(belief_store.beliefs):
            belief_revs[bid] = event_counts.get(bid, 0)
            belief = belief_store.beliefs[bid]
            refs = {str(r).removeprefix("sha256:") for r in (getattr(belief, "evidence_refs", ()) or ())}
            if refs & cited_shas:
                cited_belief_ids.append(bid)
    completed_at = utc_now() if generated_at is None else generated_at
    # A later study can reuse the same findings. Check chronology against this run only.
    completed = _completed_at(completed_at)
    started = parse_iso(study.started_at) if study is not None else None
    available = completed is not None and (study is None or (started is not None and completed >= started))
    return BriefFreshnessReceipt(
        study_fingerprint=brief.study_fingerprint,
        generated_at=completed_at,
        synthesis_sha256=_synthesis_digest(brief, completed_at) if available else "",
        resolved_scope=resolved_scope,
        cited_source_shas=tuple(sorted(cited_shas)),
        in_scope_source_shas=tuple(in_scope_shas),
        cited_belief_revisions=belief_revs,
        position_sources=position_sources,
        cited_belief_ids=tuple(sorted(cited_belief_ids)),
    )


def _entry_timestamp(entry: CorpusEntry) -> str:
    return (entry.fetched_at or entry.added_at or "").strip()


def _entries_visible_at(entries: Sequence[CorpusEntry], as_of: str) -> tuple[dict[str, CorpusEntry], int]:
    cutoff = parse_iso(as_of)
    visible: dict[str, CorpusEntry] = {}
    isolated = 0
    for entry in entries:
        if not entry.sha256:
            continue
        ts = _entry_timestamp(entry)
        if ts and parse_iso(ts) > cutoff:
            isolated += 1
            continue
        visible[entry.sha256] = entry
    return visible, isolated


def _is_superseded_by_visible(
    entry: CorpusEntry,
    by_sha: dict[str, CorpusEntry],
    as_of: str | None,
) -> tuple[bool, int]:
    if not entry.superseded_by:
        return False, 0
    if as_of is None:
        return True, 0
    successor = by_sha.get(entry.superseded_by)
    if successor is None:
        return False, 1
    ts = _entry_timestamp(successor)
    if ts and parse_iso(ts) > parse_iso(as_of):
        return False, 1
    # The successor may have been retained before it was named as the replacement.
    recorded, cutoff = parse_iso(entry.superseded_at), parse_iso(as_of)
    if recorded is not None and cutoff is not None and recorded > cutoff:
        return False, 1
    return True, 0


def _check_belief_revisions(
    receipt: BriefFreshnessReceipt,
    belief_store: BeliefStore | None,
    as_of: str | None,
) -> tuple[list[str], int]:
    if not receipt.cited_belief_revisions or belief_store is None:
        return [], 0
    cutoff = parse_iso(as_of) if as_of is not None else None
    counts, isolated = _belief_event_count_by_id(belief_store, cutoff=cutoff)
    revised: list[str] = []
    for bid, expected_count in sorted(receipt.cited_belief_revisions.items()):
        if as_of is None and bid not in belief_store.beliefs:
            revised.append(bid)
            continue
        if counts.get(bid, 0) != expected_count:
            revised.append(bid)
    return revised, isolated


def _classify_changes(
    receipt: BriefFreshnessReceipt,
    entries: Sequence[CorpusEntry],
    belief_store: BeliefStore | None,
    as_of: str | None,
) -> dict[str, Any]:
    if as_of is None:
        by_sha = {e.sha256: e for e in entries if e.sha256}
        isolated = 0
    else:
        by_sha, isolated = _entries_visible_at(entries, as_of)

    withdrawn: list[str] = []
    superseded: list[str] = []
    for sha in receipt.cited_source_shas:
        entry = by_sha.get(sha)
        if entry is None:
            withdrawn.append(sha)
            continue
        is_sup, iso_inc = _is_superseded_by_visible(entry, by_sha, as_of)
        isolated += iso_inc
        if is_sup:
            superseded.append(sha)

    known_in_scope = set(receipt.in_scope_source_shas)
    added_in_scope: list[str] = []
    ignored_out_of_scope: list[str] = []
    for sha, entry in sorted(by_sha.items()):
        if sha in known_in_scope:
            continue
        is_sup, _ = _is_superseded_by_visible(entry, by_sha, as_of)
        if is_sup:
            continue
        if entry_in_scope(entry, receipt.resolved_scope):
            added_in_scope.append(sha)
        else:
            ignored_out_of_scope.append(sha)

    revised_beliefs, belief_isolated = _check_belief_revisions(receipt, belief_store, as_of)
    isolated += belief_isolated
    return {
        "withdrawn": tuple(withdrawn),
        "superseded": tuple(superseded),
        "added_in_scope": tuple(added_in_scope),
        "ignored_out_of_scope": tuple(ignored_out_of_scope),
        "revised_beliefs": tuple(revised_beliefs),
        "isolated": isolated,
    }


def _stale_status_and_reasons(changes: dict[str, Any]) -> tuple[str, list[str]]:
    reasons: list[str] = []
    status = "fresh"
    if changes["withdrawn"]:
        status = "stale_source_withdrawn"
        reasons.append(f"{len(changes['withdrawn'])} cited source(s) withdrawn or absent")
    if changes["superseded"]:
        if status == "fresh":
            status = "stale_source_superseded"
        reasons.append(f"{len(changes['superseded'])} cited source(s) superseded by newer revisions")
    if changes["revised_beliefs"]:
        if status == "fresh":
            status = "stale_belief_revised"
        reasons.append(f"{len(changes['revised_beliefs'])} cited belief(s) revised or archived")
    if changes["added_in_scope"]:
        if status == "fresh":
            status = "stale_in_scope_addition"
        reasons.append(f"{len(changes['added_in_scope'])} new active in-scope source(s) added after brief synthesis")
    return status, reasons


def _classify_positions_freshness(
    receipt: BriefFreshnessReceipt,
    changes: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    withdrawn_set = set(changes["withdrawn"])
    superseded_set = set(changes["superseded"])
    statuses: dict[str, dict[str, Any]] = {}
    for thread_id, shas in sorted(receipt.position_sources.items()):
        sha_set = set(shas)
        pos_withdrawn = sorted(sha_set & withdrawn_set)
        pos_superseded = sorted(sha_set & superseded_set)
        if pos_withdrawn:
            status = "stale_source_withdrawn"
            usable = False
        elif pos_superseded:
            status = "stale_source_superseded"
            usable = False
        else:
            status = "current"
            usable = True
        statuses[thread_id] = {
            "status": status,
            "usable_for_current": usable,
            "cited_sources": list(shas),
            "withdrawn": pos_withdrawn,
            "superseded": pos_superseded,
        }
    return statuses


def _historical_hold(brief: ExpertBrief, receipt: BriefFreshnessReceipt, as_of: str) -> BriefFreshnessVerdict | None:
    """Old receipts may date synthesis to the study start. Never infer availability from that clock."""
    cutoff = parse_iso(as_of)
    if cutoff is None:
        raise ValueError("Invalid historical cutoff. Supply an ISO 8601 timestamp.")
    completed = _completed_at(receipt.generated_at)
    if (
        completed is None
        or not receipt.synthesis_sha256
        or receipt.synthesis_sha256 != _synthesis_digest(brief, receipt.generated_at)
    ):
        status = "unverified_brief_availability"
        reason = "No verified completion time for this version of the brief. Use cutoff-eligible sources."
    elif cutoff < completed:
        status = "brief_postdates_cutoff"
        reason = "Brief was generated after the requested as-of cutoff; refusing future leakage."
    else:
        return None
    return BriefFreshnessVerdict(
        expert_name=brief.expert_name,
        status=status,
        usable_for_current=False,
        usable_for_as_of=False,
        historical_only=False,
        fallback_to_sources=True,
        as_of=as_of,
        generated_at=receipt.generated_at,
        reasons=(reason,),
    )


def evaluate_brief_freshness(
    brief: ExpertBrief,
    *,
    study: StudyResult | None = None,
    entries: Sequence[CorpusEntry] = (),
    belief_store: BeliefStore | None = None,
    as_of: str | None = None,
) -> BriefFreshnessVerdict:
    """Evaluate whether a synthesized brief is fresh, historical-only, or must fall back to sources."""
    receipt = BriefFreshnessReceipt.from_dict(brief.freshness_receipt)
    if receipt is None:
        return BriefFreshnessVerdict(
            expert_name=brief.expert_name,
            status="unbound_missing_receipt",
            usable_for_current=False,
            usable_for_as_of=False,
            historical_only=False,
            fallback_to_sources=True,
            as_of=as_of,
            reasons=("Brief carries no freshness receipt; cannot verify whether evidence changed.",),
        )

    if as_of is not None:
        hold = _historical_hold(brief, receipt, as_of)
        if hold is not None:
            return hold

    if as_of is None and study is not None and bind_study(brief, study) != "matched":
        return BriefFreshnessVerdict(
            expert_name=brief.expert_name,
            status="stale_study_changed",
            usable_for_current=False,
            usable_for_as_of=False,
            historical_only=True,
            fallback_to_sources=True,
            as_of=None,
            generated_at=receipt.generated_at,
            reasons=("Loaded study fingerprint no longer matches brief study_fingerprint.",),
        )

    changes = _classify_changes(receipt, entries, belief_store, as_of)
    base_status, reasons = _stale_status_and_reasons(changes)
    is_clean = base_status == "fresh"
    position_statuses = _classify_positions_freshness(receipt, changes)

    if as_of is not None:
        return BriefFreshnessVerdict(
            expert_name=brief.expert_name,
            status="historical_valid" if is_clean else "historical_stale_before_cutoff",
            usable_for_current=False,
            usable_for_as_of=is_clean,
            historical_only=True,
            fallback_to_sources=not is_clean,
            as_of=as_of,
            generated_at=receipt.generated_at,
            reasons=tuple(reasons) if reasons else ("Brief matches retained evidence as of the requested cutoff.",),
            withdrawn_sources=changes["withdrawn"],
            superseded_sources=changes["superseded"],
            added_in_scope_sources=changes["added_in_scope"],
            ignored_out_of_scope_sources=changes["ignored_out_of_scope"],
            revised_beliefs=changes["revised_beliefs"],
            post_cutoff_changes_isolated=changes["isolated"],
            position_statuses=position_statuses,
        )

    return BriefFreshnessVerdict(
        expert_name=brief.expert_name,
        status=base_status,
        usable_for_current=is_clean,
        usable_for_as_of=False,
        historical_only=not is_clean,
        fallback_to_sources=not is_clean,
        as_of=None,
        generated_at=receipt.generated_at,
        reasons=tuple(reasons) if reasons else ("All cited and in-scope sources remain current.",),
        withdrawn_sources=changes["withdrawn"],
        superseded_sources=changes["superseded"],
        added_in_scope_sources=changes["added_in_scope"],
        ignored_out_of_scope_sources=changes["ignored_out_of_scope"],
        revised_beliefs=changes["revised_beliefs"],
        post_cutoff_changes_isolated=0,
        position_statuses=position_statuses,
    )


__all__ = [
    "BRIEF_FRESHNESS_KIND",
    "BRIEF_FRESHNESS_SCHEMA_VERSION",
    "BriefFreshnessReceipt",
    "BriefFreshnessVerdict",
    "BriefScope",
    "build_freshness_receipt",
    "entry_in_scope",
    "evaluate_brief_freshness",
    "position_source_refs",
    "position_source_shas",
]
