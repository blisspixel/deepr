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
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from deepr.experts.paths import canonical_expert_dir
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
    text = str(value or "").strip()
    if not text:
        raise PlaybookError(f"{field_name} must be non-empty text.")
    return text


def _clean_list(values: Sequence[object] | None, *, field_name: str, dedup: bool = False) -> tuple[str, ...]:
    items: list[str] = []
    for raw in values or ():
        text = str(raw or "").strip()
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

    def to_dict(self) -> dict[str, Any]:
        return {
            "event_type": self.event_type,
            "at": self.at,
            "from_status": self.from_status,
            "to_status": self.to_status,
            "note": self.note,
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


def playbooks_path(expert_name: str, *, directory: Path | None = None) -> Path:
    """Return canonical path to an expert's ``playbooks.json`` store."""
    root = Path(directory) if directory is not None else canonical_expert_dir(expert_name)
    return root / "playbooks.json"


def load_playbooks(expert_name: str, *, directory: Path | None = None) -> list[ProceduralPlaybook]:
    """Load canonical playbooks read-only; missing is empty, corrupt raises."""
    path = playbooks_path(expert_name, directory=directory)
    if not path.exists():
        return []
    try:
        parsed = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PlaybookUnreadableError(f"Playbook store at {path} is unreadable: {exc}") from exc
    if not isinstance(parsed, dict) or not isinstance(parsed.get("playbooks"), list):
        raise PlaybookUnreadableError(f"Playbook store at {path} must be a JSON object with a 'playbooks' list.")
    try:
        return [ProceduralPlaybook.from_dict(item) for item in parsed["playbooks"]]
    except PlaybookError as exc:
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

    def _write(self, items: Sequence[ProceduralPlaybook]) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        atomic_write_json(self.path, serialize_playbooks(self.expert_name, items))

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
        items = self.list_all()
        if any(item.playbook_id == pid for item in items):
            raise PlaybookError(f"Playbook '{pid}' already exists for this title and applicability.")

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
        items.append(record)
        self._write(items)
        return record

    def approve(self, playbook_id: str, *, review_note: str = "") -> ProceduralPlaybook:
        """Explicit operator review gate promoting a ``draft`` playbook to ``reviewed``."""
        items = self.list_all()
        updated: list[ProceduralPlaybook] = []
        promoted: ProceduralPlaybook | None = None
        now = _utc_now_iso()
        clean_note = str(review_note or "").strip()

        for item in items:
            if item.playbook_id != playbook_id:
                updated.append(item)
                continue
            if item.status != STATUS_DRAFT:
                raise PlaybookError(f"Only draft playbooks may be approved (current status: {item.status}).")
            promoted = ProceduralPlaybook(
                playbook_id=item.playbook_id,
                title=item.title,
                applicability=item.applicability,
                required_inputs=item.required_inputs,
                steps=item.steps,
                counterexamples=item.counterexamples,
                source_refs=item.source_refs,
                status=STATUS_REVIEWED,
                created_at=item.created_at,
                updated_at=now,
                review_note=clean_note,
                deprecation_reason="",
                revision_history=(
                    *item.revision_history,
                    PlaybookRevisionEvent(
                        event_type="approved",
                        at=now,
                        from_status=item.status,
                        to_status=STATUS_REVIEWED,
                        note=clean_note,
                    ),
                ),
            )
            updated.append(promoted)

        if promoted is None:
            raise PlaybookError(f"Playbook '{playbook_id}' not found.")
        self._write(updated)
        return promoted

    def deprecate(self, playbook_id: str, *, reason: str) -> ProceduralPlaybook:
        """Explicitly retire a playbook while retaining its immutable history."""
        clean_reason = _clean_text(reason, "reason")
        items = self.list_all()
        updated: list[ProceduralPlaybook] = []
        retired: ProceduralPlaybook | None = None
        now = _utc_now_iso()

        for item in items:
            if item.playbook_id != playbook_id:
                updated.append(item)
                continue
            if item.status == STATUS_DEPRECATED:
                raise PlaybookError(f"Playbook '{playbook_id}' is already deprecated.")
            retired = ProceduralPlaybook(
                playbook_id=item.playbook_id,
                title=item.title,
                applicability=item.applicability,
                required_inputs=item.required_inputs,
                steps=item.steps,
                counterexamples=item.counterexamples,
                source_refs=item.source_refs,
                status=STATUS_DEPRECATED,
                created_at=item.created_at,
                updated_at=now,
                review_note=item.review_note,
                deprecation_reason=clean_reason,
                revision_history=(
                    *item.revision_history,
                    PlaybookRevisionEvent(
                        event_type="deprecated",
                        at=now,
                        from_status=item.status,
                        to_status=STATUS_DEPRECATED,
                        note=clean_reason,
                    ),
                ),
            )
            updated.append(retired)

        if retired is None:
            raise PlaybookError(f"Playbook '{playbook_id}' not found.")
        self._write(updated)
        return retired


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
