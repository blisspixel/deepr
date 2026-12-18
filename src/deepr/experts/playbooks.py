"""Review-gated procedural playbooks for domain experts (S3 seam, $0).

Captures reusable domain investigation methods (applicability conditions,
required inputs, ordered steps, counterexamples, and linked corpus/episode
receipts) as canonical JSON under ``<expert_dir>/playbooks.json``.

Strict boundaries:
- Playbooks are non-executable investigation procedures (``executes_code=False``).
- Playbooks are never self-modifying or auto-promoted (``self_modifying=False``):
  proposals stage as ``draft``, explicit operator approval promotes to
  ``reviewed``, and retirement transitions to ``deprecated`` with a recorded
  reason while preserving append-only revision history.
- Makes zero model calls and incurs $0.00 spend.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from filelock import FileLock

from deepr.experts.paths import canonical_expert_dir, expert_slug
from deepr.utils.atomic_io import atomic_write_json

PLAYBOOK_SCHEMA_VERSION = "deepr-expert-playbooks-v1"
PLAYBOOK_KIND = "deepr.expert.playbooks"

STATUS_DRAFT = "draft"
STATUS_REVIEWED = "reviewed"
STATUS_DEPRECATED = "deprecated"
ALLOWED_PLAYBOOK_STATUSES = frozenset({STATUS_DRAFT, STATUS_REVIEWED, STATUS_DEPRECATED})

MIN_PLAYBOOK_STEPS = 2
MAX_PLAYBOOK_STEPS = 12


class PlaybookError(ValueError):
    """Raised on invalid playbook form or disallowed lifecycle transitions."""


class PlaybookUnreadableError(PlaybookError):
    """Raised when an existing playbooks.json store cannot be parsed safely."""


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _clean_text(value: object, field_name: str) -> str:
    text = value.strip() if isinstance(value, str) else ""
    if not text:
        raise PlaybookError(f"{field_name} must be non-empty text.")
    return text


def _clean_list(values: Sequence[object] | None, *, field_name: str, dedup: bool = False) -> tuple[str, ...]:
    if values is not None and (not isinstance(values, Sequence) or isinstance(values, (str, bytes))):
        raise PlaybookError(f"{field_name} must be a list of text entries.")
    items: list[str] = []
    for raw in values or ():
        if not isinstance(raw, str):
            raise PlaybookError(f"{field_name} must contain text entries.")
        text = raw.strip()
        if not text:
            continue
        if dedup and text in items:
            continue
        items.append(text)
    if field_name == "steps" and not (MIN_PLAYBOOK_STEPS <= len(items) <= MAX_PLAYBOOK_STEPS):
        raise PlaybookError(
            f"steps must contain between {MIN_PLAYBOOK_STEPS} and {MAX_PLAYBOOK_STEPS} non-empty items."
        )
    return tuple(items)


def _playbook_id(title: str, applicability: str) -> str:
    key = json.dumps(
        {"title": " ".join(title.lower().split()), "applicability": " ".join(applicability.lower().split())},
        sort_keys=True,
    )
    return "pb_" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:12]


@dataclass(frozen=True)
class PlaybookRevisionEvent:
    """Append-only transition record for a procedural playbook."""

    event_type: str
    at: str
    from_status: str | None
    to_status: str
    note: str = ""
    content_sha256: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "event_type": self.event_type,
            "at": self.at,
            "from_status": self.from_status,
            "to_status": self.to_status,
            "note": self.note,
            **({"content_sha256": self.content_sha256} if self.content_sha256 else {}),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PlaybookRevisionEvent:
        if not isinstance(data, dict):
            raise PlaybookUnreadableError("Playbook revision event must be a JSON object.")
        return cls(
            event_type=str(data.get("event_type") or ""),
            at=str(data.get("at") or ""),
            from_status=str(data["from_status"]) if data.get("from_status") is not None else None,
            to_status=str(data.get("to_status") or ""),
            note=str(data.get("note") or ""),
            content_sha256=_clean_text(data["content_sha256"], "content_sha256") if "content_sha256" in data else "",
        )


@dataclass(frozen=True)
class ProceduralPlaybook:
    """One review-gated reusable domain investigation procedure."""

    playbook_id: str
    title: str
    applicability: str
    steps: tuple[str, ...]
    required_inputs: tuple[str, ...] = ()
    counterexamples: tuple[str, ...] = ()
    source_refs: tuple[str, ...] = ()
    status: str = STATUS_DRAFT
    created_at: str = ""
    updated_at: str = ""
    review_note: str = ""
    deprecation_reason: str = ""
    revision_history: tuple[PlaybookRevisionEvent, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if self.status not in ALLOWED_PLAYBOOK_STATUSES:
            raise PlaybookError(f"status must be one of {sorted(ALLOWED_PLAYBOOK_STATUSES)}.")
        _clean_text(self.playbook_id, "playbook_id")
        _clean_text(self.title, "title")
        _clean_text(self.applicability, "applicability")
        if not (MIN_PLAYBOOK_STEPS <= len(self.steps) <= MAX_PLAYBOOK_STEPS):
            raise PlaybookError(
                f"steps must contain between {MIN_PLAYBOOK_STEPS} and {MAX_PLAYBOOK_STEPS} non-empty items."
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "playbook_id": self.playbook_id,
            "title": self.title,
            "applicability": self.applicability,
            "required_inputs": list(self.required_inputs),
            "steps": list(self.steps),
            "counterexamples": list(self.counterexamples),
            "source_refs": list(self.source_refs),
            "status": self.status,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "review_note": self.review_note,
            "deprecation_reason": self.deprecation_reason,
            "revision_history": [event.to_dict() for event in self.revision_history],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ProceduralPlaybook:
        if not isinstance(data, dict):
            raise PlaybookUnreadableError("Playbook entry must be a JSON object.")
        raw_history = data.get("revision_history") or []
        if not isinstance(raw_history, list):
            raise PlaybookUnreadableError("Playbook revision_history must be a list.")
        return cls(
            playbook_id=_clean_text(data.get("playbook_id"), "playbook_id"),
            title=_clean_text(data.get("title"), "title"),
            applicability=_clean_text(data.get("applicability"), "applicability"),
            required_inputs=_clean_list(data.get("required_inputs"), field_name="required_inputs", dedup=True),
            steps=_clean_list(data.get("steps"), field_name="steps"),
            counterexamples=_clean_list(data.get("counterexamples"), field_name="counterexamples", dedup=True),
            source_refs=_clean_list(data.get("source_refs"), field_name="source_refs", dedup=True),
            status=str(data.get("status") or STATUS_DRAFT),
            created_at=str(data.get("created_at") or ""),
            updated_at=str(data.get("updated_at") or ""),
            review_note=str(data.get("review_note") or ""),
            deprecation_reason=str(data.get("deprecation_reason") or ""),
            revision_history=tuple(PlaybookRevisionEvent.from_dict(item) for item in raw_history),
        )


def _procedure_digest(item: ProceduralPlaybook) -> str:
    """Bind the material reviewed, independently of lifecycle timestamps and notes."""
    data = [item.title, item.applicability, item.required_inputs, item.steps, item.counterexamples, item.source_refs]
    return hashlib.sha256(json.dumps(data, ensure_ascii=True, separators=(",", ":")).encode()).hexdigest()


def _validate_lifecycle(item: ProceduralPlaybook) -> None:
    if item.playbook_id != _playbook_id(item.title, item.applicability):
        raise PlaybookError("Playbook ID does not match title and applicability.")
    transitions = {
        (None, "proposed"): STATUS_DRAFT,
        (STATUS_DRAFT, "approved"): STATUS_REVIEWED,
        (STATUS_DRAFT, "deprecated"): STATUS_DEPRECATED,
        (STATUS_REVIEWED, "deprecated"): STATUS_DEPRECATED,
    }
    status: str | None = None
    bound = False
    previous_at = ""
    for event in item.revision_history:
        if event.from_status != status or transitions.get((status, event.event_type)) != event.to_status:
            raise PlaybookError("Invalid playbook revision sequence.")
        if event.content_sha256 and event.content_sha256 != _procedure_digest(item):
            raise PlaybookError("Procedure differs from the recorded revision.")
        # A record written before digests existed has none. Once one event binds
        # the procedure, a later event without one means the binding was removed.
        if bound and not event.content_sha256:
            raise PlaybookError("A later revision dropped the recorded procedure digest.")
        bound = bound or bool(event.content_sha256)
        if previous_at and event.at and event.at < previous_at:
            raise PlaybookError("Playbook revisions are not in the order they were recorded.")
        previous_at = event.at or previous_at
        if event.event_type == "approved" and event.note != item.review_note:
            raise PlaybookError("Review note differs from the approval.")
        if event.event_type == "deprecated" and (not event.note or event.note != item.deprecation_reason):
            raise PlaybookError("Retirement requires the recorded reason.")
        status = event.to_status
    if status != item.status:
        raise PlaybookError("Playbook status lacks a matching revision history.")


def playbooks_path(expert_name: str, *, directory: Path | None = None) -> Path:
    """Return canonical path to an expert's ``playbooks.json`` store."""
    root = Path(directory) if directory is not None else canonical_expert_dir(expert_name)
    return root / "playbooks.json"


def load_playbooks(expert_name: str, *, directory: Path | None = None) -> list[ProceduralPlaybook]:
    """Load canonical playbooks read-only; missing is empty, corrupt raises."""
    path = playbooks_path(expert_name, directory=directory)
    if path.is_symlink():
        raise PlaybookUnreadableError("Playbook store cannot be a symbolic link.")
    if not path.exists():
        return []
    try:
        parsed = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PlaybookUnreadableError(f"Playbook store at {path} is unreadable: {exc}") from exc
    if not isinstance(parsed, dict) or not isinstance(parsed.get("playbooks"), list):
        raise PlaybookUnreadableError(f"Playbook store at {path} must be a JSON object with a 'playbooks' list.")
    try:
        if parsed.get("schema_version") != PLAYBOOK_SCHEMA_VERSION or parsed.get("kind") != PLAYBOOK_KIND:
            raise PlaybookError("Unknown playbook format.")
        if expert_slug(_clean_text(parsed.get("expert_name"), "expert_name")) != expert_slug(expert_name):
            raise PlaybookError("Playbook store belongs to another specialist.")
        items = [ProceduralPlaybook.from_dict(item) for item in parsed["playbooks"]]
        if len({item.playbook_id for item in items}) != len(items):
            raise PlaybookError("Duplicate playbook ID.")
        for item in items:
            _validate_lifecycle(item)
        return items
    except ValueError as exc:
        raise PlaybookUnreadableError(f"Playbook store at {path} has invalid records: {exc}") from exc


def serialize_playbooks(expert_name: str, playbooks: Sequence[ProceduralPlaybook]) -> dict[str, Any]:
    """Serialize playbooks with explicit non-executable, review-gated contract metadata."""
    counts = {STATUS_DRAFT: 0, STATUS_REVIEWED: 0, STATUS_DEPRECATED: 0}
    for pb in playbooks:
        counts[pb.status] = counts.get(pb.status, 0) + 1
    return {
        "schema_version": PLAYBOOK_SCHEMA_VERSION,
        "kind": PLAYBOOK_KIND,
        "expert_name": expert_name,
        "contract": {
            "executes_code": False,
            "self_modifying": False,
            "review_gated": True,
            "cost_usd": 0.0,
        },
        "counts": counts,
        "playbooks": [pb.to_dict() for pb in playbooks],
    }


class PlaybookStore:
    """Review-gated canonical store for an expert's procedural playbooks."""

    def __init__(self, expert_name: str, *, directory: Path | None = None) -> None:
        self.expert_name = expert_name
        self.directory = Path(directory) if directory is not None else canonical_expert_dir(expert_name)
        self.path = self.directory / "playbooks.json"

    def list_all(self, *, status: str | None = None) -> list[ProceduralPlaybook]:
        items = load_playbooks(self.expert_name, directory=self.directory)
        if status is not None:
            if status not in ALLOWED_PLAYBOOK_STATUSES:
                raise PlaybookError(f"status filter must be one of {sorted(ALLOWED_PLAYBOOK_STATUSES)}.")
            return [item for item in items if item.status == status]
        return items

    def get(self, playbook_id: str) -> ProceduralPlaybook | None:
        for item in self.list_all():
            if item.playbook_id == playbook_id:
                return item
        return None

    def _lock(self) -> FileLock:
        self.directory.mkdir(parents=True, exist_ok=True)
        return FileLock(str(self.path.with_suffix(".json.lock")), timeout=10)

    def _write(self, items: Sequence[ProceduralPlaybook]) -> None:
        atomic_write_json(self.path, serialize_playbooks(self.expert_name, items), fsync=True)

    def propose(
        self,
        *,
        title: str,
        applicability: str,
        steps: Sequence[str],
        required_inputs: Sequence[str] = (),
        counterexamples: Sequence[str] = (),
        source_refs: Sequence[str] = (),
        note: str = "",
    ) -> ProceduralPlaybook:
        """Stage a new procedural playbook as ``draft`` (never auto-reviewed)."""
        clean_title = _clean_text(title, "title")
        clean_app = _clean_text(applicability, "applicability")
        clean_steps = _clean_list(steps, field_name="steps")
        clean_inputs = _clean_list(required_inputs, field_name="required_inputs", dedup=True)
        clean_counter = _clean_list(counterexamples, field_name="counterexamples", dedup=True)
        clean_sources = _clean_list(source_refs, field_name="source_refs", dedup=True)

        pid = _playbook_id(clean_title, clean_app)
        now = _utc_now_iso()
        record = ProceduralPlaybook(
            playbook_id=pid,
            title=clean_title,
            applicability=clean_app,
            required_inputs=clean_inputs,
            steps=clean_steps,
            counterexamples=clean_counter,
            source_refs=clean_sources,
            status=STATUS_DRAFT,
            created_at=now,
            updated_at=now,
            revision_history=(
                PlaybookRevisionEvent(
                    event_type="proposed",
                    at=now,
                    from_status=None,
                    to_status=STATUS_DRAFT,
                    note=str(note or "").strip(),
                ),
            ),
        )
        proposal = replace(record.revision_history[0], content_sha256=_procedure_digest(record))
        record = replace(record, revision_history=(proposal,))
        with self._lock():
            items = self.list_all()
            if any(item.playbook_id == pid for item in items):
                raise PlaybookError(f"Playbook '{pid}' already exists for this title and applicability.")
            self._write([*items, record])
        return record

    def approve(self, playbook_id: str, *, review_note: str = "") -> ProceduralPlaybook:
        """Explicitly approve one draft under the same lock as the read."""
        return self._transition(playbook_id, STATUS_REVIEWED, str(review_note or "").strip())

    def deprecate(self, playbook_id: str, *, reason: str) -> ProceduralPlaybook:
        """Retire a procedure without rewriting its review history."""
        return self._transition(playbook_id, STATUS_DEPRECATED, _clean_text(reason, "reason"))

    def _transition(self, playbook_id: str, target: str, note: str) -> ProceduralPlaybook:
        with self._lock():
            items = self.list_all()
            for index, item in enumerate(items):
                if item.playbook_id != playbook_id:
                    continue
                approve = target == STATUS_REVIEWED
                if approve and item.status != STATUS_DRAFT:
                    raise PlaybookError(f"Only draft playbooks may be approved (current status: {item.status}).")
                if item.status == STATUS_DEPRECATED:
                    raise PlaybookError(f"Playbook '{playbook_id}' is already deprecated.")
                now = _utc_now_iso()
                event = PlaybookRevisionEvent(
                    event_type="approved" if approve else "deprecated",
                    at=now,
                    from_status=item.status,
                    to_status=target,
                    note=note,
                    content_sha256=_procedure_digest(item),
                )
                updated = replace(
                    item,
                    status=target,
                    updated_at=now,
                    review_note=note if approve else item.review_note,
                    deprecation_reason="" if approve else note,
                    revision_history=(*item.revision_history, event),
                )
                items[index] = updated
                self._write(items)
                return updated
            raise PlaybookError(f"Playbook '{playbook_id}' not found.")


__all__ = [
    "ALLOWED_PLAYBOOK_STATUSES",
    "MAX_PLAYBOOK_STEPS",
    "MIN_PLAYBOOK_STEPS",
    "PLAYBOOK_KIND",
    "PLAYBOOK_SCHEMA_VERSION",
    "STATUS_DEPRECATED",
    "STATUS_DRAFT",
    "STATUS_REVIEWED",
    "PlaybookError",
    "PlaybookRevisionEvent",
    "PlaybookStore",
    "PlaybookUnreadableError",
    "ProceduralPlaybook",
    "load_playbooks",
    "playbooks_path",
    "serialize_playbooks",
]
