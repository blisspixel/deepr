"""Positions that survive a re-brief, and a record of what changed them.

The defect this removes is the largest destruction of judgement in the system.
`build_brief` takes a study and a corpus and no prior brief, then overwrites
`brief.json` wholesale. Every run discards the previous positions - their
likelihood bands, their falsifiers, and the dissent they carried - and derives
new ones from scratch. An expert that has existed six months has read more than
a new one and has concluded nothing that outlived its last run.

Three things become possible once a position has an identity and a history, and
none of them is possible without both:

- **A falsifier becomes a prediction.** "What would change my mind" is only a
  registered expectation if the thing it is attached to still exists when the
  evidence arrives. Against a positional id it is worthless: a re-brief makes
  `position-3` a different question.
- **Survival becomes evidence.** A position that has been re-derived across
  four corpus states is a different claim from one written once, and the
  difference is exactly what elapsed time is supposed to buy.
- **A revision becomes distinguishable from a replacement.** Which is the
  reversibility property that keeps `brief` out of unattended operation.

**The ledger is the record; `brief.json` stays the current view.** Every reader
in the system - consult, health, the graph, the profile, the stage contract -
loads `brief.json`, and changing its shape to a version log would break all of
them to serve one new reader. So versions append here, and the brief is derived
from the live ones. That is also the shape the belief store already uses, which
is the one part of Deepr that has always kept its history.

**Only the record axis is stored.** `recorded_at` and `superseded_at`, closed-
open, sentinel-terminated, never rewritten. Valid time and belief time are
sparse and cannot back a snapshot; a position carries an optional `held` block
for the case where a viva names the moment a view was abandoned, and it is an
annotation rather than a queryable axis. The reasoning is in
``expert-v2-identity-and-time.md``.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from deepr.experts.record_identity import normalize_text, position_thread_id, version_id
from deepr.experts.record_time import END_OF_TIME, contains, is_open, parse_iso, utc_now
from deepr.experts.study_contracts import StudyFinding

POSITION_LEDGER_SCHEMA_VERSION = "deepr-position-ledger-v1"

REASON_REVISED = "revised"
"""The expert restated this position differently. The common case."""

REASON_NOT_RESTATED = "not_restated"
"""A re-brief over the same subject did not produce this position at all.

Deliberately not called "retired". The expert did not decide to drop it; a
later pass simply did not arrive at it, which is weaker evidence and should
read as weaker. A position that vanishes quietly across several rebuilds is
worth looking at, and calling it retired would hide that."""

REASON_RETIRED = "retired"
"""The expert reviewed its prior position against updated evidence and decided to retire it."""

REASON_OPERATOR_RETIRED = "operator_retired"
REASON_SOURCE_RETRACTED = "retracted_by_source"

_REASONS = (REASON_REVISED, REASON_NOT_RESTATED, REASON_RETIRED, REASON_OPERATOR_RETIRED, REASON_SOURCE_RETRACTED)


class LedgerUnreadableError(ValueError):
    """The ledger file exists but cannot be used as a ledger.

    Missing is empty. Present-and-broken is not: treating a torn history as a
    new expert is how a re-brief used to wipe thread identity.
    """


@dataclass
class PositionVersion:
    """One statement of one position, and when the store held it."""

    thread_id: str
    """Which question this is about. Stable across every revision."""
    version_id: str
    """Which statement of it this is. Changes whenever the content does."""
    question: str
    stance: str = ""
    likelihood: str = ""
    confidence: str = ""
    would_change_my_mind: str = ""
    unresolved_dissent: str = ""
    supported_by: list[str] = field(default_factory=list)

    recorded_at: str = ""
    superseded_at: str = END_OF_TIME
    superseded_by: str = ""
    supersession_reason: str = ""
    change_reason: str = ""
    corpus_fingerprint: str = ""
    """The corpus this statement was first formed over."""
    corroborated_over: list[str] = field(default_factory=list)
    """Later corpus states this same statement was reached again from.

    Separate from ``corpus_fingerprint`` because they answer different
    questions: where the view came from, and how many times it has been
    re-derived from material it had not already seen. Overwriting the first
    with the second loses both."""
    corroboration_events: list[dict[str, str]] = field(default_factory=list)
    """Timestamped corroboration records (``corpus_fingerprint`` + ``recorded_at``)
    so ``as_of`` cutoffs exclude corroborations added after the cutoff."""
    unattributed_legacy_corroborations: list[str] = field(default_factory=list)
    """Legacy corroboration fingerprints lacking ``recorded_at`` timestamps when
    excluded from an ``as_of`` point-in-time projection."""
    seq: int = 0
    """Tie-break within one instant.

    Two versions can share a timestamp at this resolution, and ordering has to
    be total or `as_of` at that instant is ambiguous. Keeping a real timestamp
    plus a counter beats the alternative already in this codebase, which nudges
    the timestamp forward a microsecond and makes it a lie."""
    falsifier_resolution_criterion: str = ""
    falsifier_resolution_date: str = ""
    source_shas: list[str] = field(default_factory=list)
    """Original source identities. Never infer these from a subsequent study."""

    @property
    def is_live(self) -> bool:
        return is_open(self.superseded_at)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["is_live"] = self.is_live
        if not self.corroboration_events:
            data.pop("corroboration_events", None)
        if not self.unattributed_legacy_corroborations:
            data.pop("unattributed_legacy_corroborations", None)
        if not self.change_reason:
            data.pop("change_reason", None)
        if not self.source_shas:
            data.pop("source_shas", None)
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PositionVersion:
        raw_events = data.get("corroboration_events") or []
        events: list[dict[str, str]] = []
        if isinstance(raw_events, list):
            for entry in raw_events:
                if not isinstance(entry, dict):
                    continue
                fp = str(entry.get("corpus_fingerprint") or "").strip()
                recorded = str(entry.get("recorded_at") or "").strip()
                mode = str(entry.get("mode") or "").strip()
                if fp and recorded:
                    ev: dict[str, str] = {"corpus_fingerprint": fp, "recorded_at": recorded}
                    if mode:
                        ev["mode"] = mode
                    if ev not in events:
                        events.append(ev)
        return cls(
            thread_id=str(data.get("thread_id") or ""),
            version_id=str(data.get("version_id") or ""),
            question=str(data.get("question") or ""),
            stance=str(data.get("stance") or ""),
            likelihood=str(data.get("likelihood") or ""),
            confidence=str(data.get("confidence") or ""),
            would_change_my_mind=str(data.get("would_change_my_mind") or ""),
            falsifier_resolution_criterion=str(data.get("falsifier_resolution_criterion") or ""),
            falsifier_resolution_date=str(data.get("falsifier_resolution_date") or ""),
            unresolved_dissent=str(data.get("unresolved_dissent") or ""),
            supported_by=list(data.get("supported_by") or []),
            recorded_at=str(data.get("recorded_at") or ""),
            superseded_at=str(data.get("superseded_at") or END_OF_TIME),
            superseded_by=str(data.get("superseded_by") or ""),
            supersession_reason=str(data.get("supersession_reason") or ""),
            change_reason=str(data.get("change_reason") or ""),
            corpus_fingerprint=str(data.get("corpus_fingerprint") or ""),
            corroborated_over=[str(f) for f in (data.get("corroborated_over") or [])],
            corroboration_events=events,
            unattributed_legacy_corroborations=[str(f) for f in (data.get("unattributed_legacy_corroborations") or [])],
            seq=int(data.get("seq", 0) or 0),
            source_shas=list(data["source_shas"]) if isinstance(data.get("source_shas"), list) else [],
        )


def _prospective_resolution_date(position: Any, *, recorded_at: str) -> str:
    value = str(getattr(position, "falsifier_resolution_date", "") or "").strip()
    if not value:
        return ""
    try:
        resolution_date = datetime.fromisoformat(value).date()
        formation_date = datetime.fromisoformat(recorded_at).date()
    except ValueError:
        return ""
    return resolution_date.isoformat() if resolution_date >= formation_date else ""


def _content_of(position: Any, *, falsifier_resolution_date: str | None = None) -> str:
    """What makes one statement different from another.

    The question is excluded on purpose - it is the thread identity, and
    including it would make every version differ from every other only because
    they share a subject.
    """
    criterion = str(getattr(position, "falsifier_resolution_criterion", "") or "")
    resolution_date = (
        falsifier_resolution_date
        if falsifier_resolution_date is not None
        else str(getattr(position, "falsifier_resolution_date", "") or "")
    )
    parts = [
        str(getattr(position, "stance", "") or ""),
        str(getattr(position, "likelihood", "") or ""),
        str(getattr(position, "confidence", "") or ""),
        str(getattr(position, "would_change_my_mind", "") or ""),
    ]
    # Preserve legacy version identity when the additive prediction fields are
    # empty. Otherwise every old position would look revised on its first brief
    # after upgrade even though its judgment had not changed.
    if criterion or resolution_date:
        parts.extend((criterion, resolution_date))
    parts.extend(
        (
            str(getattr(position, "unresolved_dissent", "") or ""),
            ",".join(sorted(str(f) for f in (getattr(position, "supported_by", None) or []))),
        )
    )
    return "\n\x00".join(parts)


def _project_version_as_of(
    version: PositionVersion,
    *,
    at: str,
    at_dt: datetime | None,
) -> PositionVersion:
    """Return a point-in-time view of ``version`` without future annotations."""
    tracked_fps: set[str] = set()
    kept_events: list[dict[str, str]] = []
    kept_fps: list[str] = []
    for event in version.corroboration_events:
        fp = str(event.get("corpus_fingerprint") or "").strip()
        rec_at = str(event.get("recorded_at") or "").strip()
        mode = str(event.get("mode") or "").strip()
        rec_dt = parse_iso(rec_at)
        if not fp or rec_dt is None:
            continue
        tracked_fps.add(fp)
        if at_dt is not None and rec_dt <= at_dt:
            ev: dict[str, str] = {"corpus_fingerprint": fp, "recorded_at": rec_at}
            if mode:
                ev["mode"] = mode
            kept_events.append(ev)
            if fp not in kept_fps:
                kept_fps.append(fp)

    legacy_unattributed = [fp for fp in version.corroborated_over if fp and fp not in tracked_fps]
    return PositionVersion(
        thread_id=version.thread_id,
        version_id=version.version_id,
        question=version.question,
        stance=version.stance,
        likelihood=version.likelihood,
        confidence=version.confidence,
        would_change_my_mind=version.would_change_my_mind,
        falsifier_resolution_criterion=version.falsifier_resolution_criterion,
        falsifier_resolution_date=version.falsifier_resolution_date,
        unresolved_dissent=version.unresolved_dissent,
        supported_by=list(version.supported_by),
        source_shas=list(version.source_shas),
        recorded_at=version.recorded_at,
        superseded_at=END_OF_TIME,
        superseded_by="",
        supersession_reason="",
        corpus_fingerprint=version.corpus_fingerprint,
        corroborated_over=kept_fps,
        corroboration_events=kept_events,
        unattributed_legacy_corroborations=legacy_unattributed,
        seq=version.seq,
    )


def version_from_position(position: Any, *, at: str, corpus_fingerprint: str = "", seq: int = 0) -> PositionVersion:
    """Turn a freshly briefed position into a recordable version."""
    question = str(getattr(position, "question", "") or "")
    resolution_date = _prospective_resolution_date(position, recorded_at=at)
    return PositionVersion(
        thread_id=position_thread_id(question),
        version_id=version_id(_content_of(position, falsifier_resolution_date=resolution_date)),
        question=question,
        stance=str(getattr(position, "stance", "") or ""),
        likelihood=str(getattr(position, "likelihood", "") or ""),
        confidence=str(getattr(position, "confidence", "") or ""),
        would_change_my_mind=str(getattr(position, "would_change_my_mind", "") or ""),
        falsifier_resolution_criterion=str(getattr(position, "falsifier_resolution_criterion", "") or ""),
        falsifier_resolution_date=resolution_date,
        unresolved_dissent=str(getattr(position, "unresolved_dissent", "") or ""),
        supported_by=[str(f) for f in (getattr(position, "supported_by", None) or [])],
        recorded_at=at,
        corpus_fingerprint=corpus_fingerprint,
        seq=seq,
    )


@dataclass
class PositionLedger:
    """Every version of every position this expert has held."""

    expert_name: str
    schema_version: str = POSITION_LEDGER_SCHEMA_VERSION
    versions: list[PositionVersion] = field(default_factory=list)

    @property
    def live(self) -> list[PositionVersion]:
        """What the expert holds now. The default read."""
        return [v for v in self.versions if v.is_live]

    def history_of(self, thread_id: str) -> list[PositionVersion]:
        """Every statement of one position, oldest first."""
        epoch_min = datetime.min.replace(tzinfo=UTC)
        return sorted(
            (v for v in self.versions if v.thread_id == thread_id),
            key=lambda v: (parse_iso(v.recorded_at) or epoch_min, v.recorded_at, v.seq),
        )

    def as_of(self, at: str) -> list[PositionVersion]:
        """What the expert held at a moment, by record time, projected as known then.

        One axis, because it is the only total one. A version with no
        ``recorded_at`` - written before this ledger existed - is treated as
        having always applied rather than never, so a migrated store reads as
        live instead of silently empty.

        Returns point-in-time projections so later supersessions and later
        corroborations do not leak into an earlier cutoff while ``versions``
        and ``history_of`` keep the full retrospective record intact.
        """
        at_dt = parse_iso(at)
        projected: list[PositionVersion] = []
        for version in self.versions:
            if not contains(version.recorded_at, version.superseded_at, at):
                continue
            projected.append(_project_version_as_of(version, at=at, at_dt=at_dt))
        return projected

    def survived(self, thread_id: str) -> int:
        """How many distinct corpus states this position has been re-derived over.

        The number that makes elapsed time into evidence. A position restated
        across four corpus fingerprints has been reached again from material it
        had not seen, which is different from one written once and copied.
        """
        seen: set[str] = set()
        for version in self.history_of(thread_id):
            if version.corpus_fingerprint:
                seen.add(version.corpus_fingerprint)
            seen.update(f for f in version.corroborated_over if f)
        return len(seen)

    def stats(self) -> dict[str, Any]:
        live = self.live
        return {
            "threads": len({v.thread_id for v in self.versions}),
            "versions": len(self.versions),
            "live": len(live),
            "revised": sum(1 for v in self.versions if v.supersession_reason == REASON_REVISED),
            "not_restated": sum(1 for v in self.versions if v.supersession_reason == REASON_NOT_RESTATED),
            "retired": sum(1 for v in self.versions if v.supersession_reason == REASON_RETIRED),
            "max_survived": max((self.survived(v.thread_id) for v in live), default=0),
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "expert": self.expert_name,
            "stats": self.stats(),
            "versions": [v.to_dict() for v in self.versions],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PositionLedger:
        ledger = cls(expert_name=str(data.get("expert") or ""))
        for raw in data.get("versions") or []:
            if isinstance(raw, dict) and raw.get("thread_id"):
                ledger.versions.append(PositionVersion.from_dict(raw))
        return ledger


def position_sources(ids: list[str], findings: Mapping[str, StudyFinding]) -> list[str]:
    """Return every linked source in citation order, or none if any link is missing."""
    if not ids or any(not isinstance(fid, str) or fid not in findings for fid in ids):
        return []
    return list(dict.fromkeys(sha for fid in ids for sha in findings[fid].corpus_shas))


def record_brief(
    ledger: PositionLedger,
    positions: list[Any],
    *,
    at: str = "",
    corpus_fingerprint: str = "",
    findings: Mapping[str, StudyFinding] | None = None,
    retired_reasons: Mapping[str, str] | None = None,
    revision_reasons: Mapping[str, str] | None = None,
    corroboration_mode: str = "independent",
) -> dict[str, int]:
    """Fold a fresh brief into the ledger. Returns what changed.

    Outcomes per thread:

    - **unchanged**: identical content. Records survival with optional
      ``corroboration_mode`` (``"independent"`` vs ``"delta_kept"``).
    - **revised**: same question, updated judgment. Closes the prior version
      and opens the fresh one, recording any explicit revision reason.
    - **retired**: explicit model/operator retirement from delta reconciliation.
    - **not restated**: silently omitted in full re-brief without an explicit
      retire decision (weaker evidence).
    """
    stamp = at or utc_now()
    changed = {"new": 0, "revised": 0, "unchanged": 0, "not_restated": 0, "retired": 0}

    live_by_thread = {v.thread_id: v for v in ledger.live}
    seen_threads: set[str] = set()
    seq = max((v.seq for v in ledger.versions), default=0)

    for position in positions:
        if not str(getattr(position, "question", "") or "").strip():
            continue
        seq += 1
        fresh = version_from_position(position, at=stamp, corpus_fingerprint=corpus_fingerprint, seq=seq)
        fresh.source_shas = position_sources(fresh.supported_by, findings or {})
        seen_threads.add(fresh.thread_id)
        prior = live_by_thread.get(fresh.thread_id)

        if prior is None:
            ledger.versions.append(fresh)
            live_by_thread[fresh.thread_id] = fresh
            changed["new"] += 1
            continue

        if prior.version_id == fresh.version_id:
            if (
                corpus_fingerprint
                and corpus_fingerprint != prior.corpus_fingerprint
                and corpus_fingerprint not in prior.corroborated_over
            ):
                prior.corroborated_over.append(corpus_fingerprint)
                event: dict[str, str] = {"corpus_fingerprint": corpus_fingerprint, "recorded_at": stamp}
                if corroboration_mode != "independent":
                    event["mode"] = corroboration_mode
                prior.corroboration_events.append(event)
            changed["unchanged"] += 1
            continue

        fresh.change_reason = str((revision_reasons or {}).get(fresh.thread_id, "") or "")
        prior.superseded_at = stamp
        prior.superseded_by = fresh.version_id
        prior.supersession_reason = REASON_REVISED
        ledger.versions.append(fresh)
        live_by_thread[fresh.thread_id] = fresh
        changed["revised"] += 1

    retired_map = dict(retired_reasons or {})
    for thread_id, prior in live_by_thread.items():
        if thread_id in seen_threads:
            continue
        prior.superseded_at = stamp
        if thread_id in retired_map:
            prior.supersession_reason = REASON_RETIRED
            prior.change_reason = str(retired_map[thread_id] or "")
            changed["retired"] += 1
        else:
            prior.supersession_reason = REASON_NOT_RESTATED
            changed["not_restated"] += 1

    return changed


def load_ledger(path: Path, *, expert_name: str = "") -> PositionLedger:
    """Read the ledger, or an empty one when there is none yet.

    An existing file that will not parse is not an empty ledger. Returning a
    blank one used to let the next brief atomically replace months of
    versions.
    """
    if not path.exists():
        return PositionLedger(expert_name=expert_name)
    try:
        parsed = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(parsed, dict):
            raise LedgerUnreadableError(f"position ledger at {path} must be a JSON object")
        return PositionLedger.from_dict(parsed)
    except LedgerUnreadableError:
        raise
    except (json.JSONDecodeError, OSError, TypeError, ValueError) as exc:
        raise LedgerUnreadableError(f"position ledger at {path} is unreadable: {exc}") from exc


def find_thread(ledger: PositionLedger, question: str) -> str:
    """The thread id for a question, whether or not it is already held."""
    return position_thread_id(normalize_text(question))
