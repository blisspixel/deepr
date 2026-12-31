"""Retained source corpus for an expert (pure, $0, no model, no network).

An expert that does not keep the material it learned from cannot be studied
again. It cannot be re-read through a second lens, cannot show the passage
behind a claim, and cannot be re-derived when understanding of the field
changes - the only recourse is to re-acquire everything from scratch.

Deepr v1 kept none of it: `absorb --file` extracted atomic claims, recorded the
token ``report:file:<basename>``, and discarded the text. Measured on the live
fleet, ``documents/`` and ``knowledge/`` were empty on every expert.

This module is the fix. Sources are stored content-addressed under the expert's
canonical directory, with a sidecar index carrying origin identity and trust.

Design notes:

- **Content-addressed.** Re-absorbing unchanged material is a no-op, so a
  refresh cadence does not duplicate storage or inflate origin counts.
- **Origin key is not the file.** Many files routinely come from one publisher.
  Origin identity collapses to the publisher so corroboration counts stay
  honest; see :func:`deepr.experts.beliefs.Belief._independent_source_count`.
- **Containment.** Every write resolves under the expert directory. Corpus text
  is untrusted input and a path in its metadata must never escape.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable
from contextlib import nullcontext
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from deepr.experts.paths import canonical_expert_dir
from deepr.utils.atomic_io import atomic_write_text

CORPUS_SCHEMA_VERSION = "deepr-expert-corpus-v1"

_TRUST_CLASSES = ("primary", "secondary", "tertiary")


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat()


def observation_text(publisher: str, fetched_at: str) -> str:
    """Recorded publisher and retained-copy fetch time, never inferred.

    A blank field renders as unrecorded. The time belongs to this stored copy
    only: when its bytes were retained, not when the subject was last true and
    not the time of any other observation of the same source.
    """
    fetched = (fetched_at or "").strip()
    return f"{(publisher or '').strip() or 'publisher unrecorded'}; " + (
        f"retained copy fetched {fetched}" if fetched else "retained copy fetch time unrecorded"
    )


@dataclass
class CorpusEntry:
    """One retained source. Metadata only; text lives beside it by hash."""

    sha256: str
    origin_key: str
    title: str = ""
    url: str = ""
    publisher: str = ""
    kind: str = ""
    trust_class: str = "secondary"
    byte_len: int = 0
    fetched_at: str = ""
    added_at: str = ""
    superseded_by: str = ""
    """sha256 of a later revision of the same source, when one arrives."""
    superseded_at: str = ""
    """When the replacement was recorded. The successor may have been retained earlier."""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CorpusEntry:
        known = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in data.items() if k in known})

    @property
    def is_active(self) -> bool:
        return not self.superseded_by


@dataclass
class CorpusStats:
    """Structural counts. Says nothing about whether the corpus is any good."""

    entry_count: int = 0
    active_count: int = 0
    distinct_origins: int = 0
    total_bytes: int = 0
    trust_mix: dict[str, int] = field(default_factory=dict)
    publishers: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def active_source_count(index_text: str) -> int:
    """How many currently active sources a corpus index describes.

    The index is jsonl: a schema header plus one line per retained source,
    including superseded revisions. Status and stage-contract readers used to
    count every non-empty line, so a header-only file or a fully superseded
    corpus looked like something to study.
    """
    entries: dict[str, CorpusEntry] = {}
    for line in index_text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(payload, dict) or payload.get("schema_version") == CORPUS_SCHEMA_VERSION:
            continue
        try:
            entry = CorpusEntry.from_dict(payload)
        except (KeyError, TypeError, ValueError):
            continue
        if entry.sha256:
            entries[entry.sha256] = entry
    return sum(1 for entry in entries.values() if entry.is_active)


def content_hash(text: str) -> str:
    """Stable identity for source text.

    Newlines are normalized first so the same document fetched on Windows and
    Linux is one entry rather than two, which would otherwise read as two
    independent origins.
    """
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _unique_index_fields(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("ambiguous corpus index field")
    return fields


def _strict_entries(lines: list[str], expert_name: str) -> dict[str, CorpusEntry]:
    """Reject partial or ambiguous history before sharing evidence outside one expert."""
    rows = iter(lines)
    header = json.loads(next(rows, "null"), object_pairs_hook=_unique_index_fields)
    if header != {"schema_version": CORPUS_SCHEMA_VERSION, "expert": expert_name}:
        raise ValueError("corpus index does not identify the requested expert")
    loaded: dict[str, CorpusEntry] = {}
    for line in rows:
        if not line.strip():
            continue
        # A torn row could conceal a supersession. Local recovery remains separate.
        row = json.loads(line, object_pairs_hook=_unique_index_fields)
        if not isinstance(row, dict) or "schema_version" in row:
            raise ValueError("invalid corpus index row")
        entry = CorpusEntry.from_dict(row)
        if not re.fullmatch("[0-9a-f]{64}", entry.sha256) or entry.sha256 in loaded:
            raise ValueError("invalid or duplicate corpus source identity")
        if not isinstance(entry.superseded_by, str) or not isinstance(entry.superseded_at, str):
            raise ValueError("invalid corpus supersession")
        if entry.superseded_at and not entry.superseded_by:
            raise ValueError("missing corpus successor")
        loaded[entry.sha256] = entry
    if any(e.superseded_by and (e.superseded_by not in loaded or e.superseded_by == e.sha256) for e in loaded.values()):
        raise ValueError("unresolved corpus successor")
    return loaded


class CorpusStore:
    """Content-addressed source retention for one expert."""

    def __init__(
        self,
        expert_name: str,
        *,
        storage_dir: Path | None = None,
        prepare_tempfile: Callable[[int, Path], None] | None = None,
        use_index_lock: bool | None = None,
        strict_index: bool = False,
    ) -> None:
        self.prepare_tempfile = prepare_tempfile
        self.expert_name = expert_name
        self._strict_index = strict_index
        base = Path(storage_dir) if storage_dir else canonical_expert_dir(expert_name) / "corpus"
        self.root = base
        self.sources_dir = self.root / "sources"
        self.index_path = self.root / "index.jsonl"
        self.lock_path = self.root / "index.jsonl.lock"
        self._use_index_lock = (prepare_tempfile is None) if use_index_lock is None else bool(use_index_lock)
        self.entries: dict[str, CorpusEntry] = {}
        self._load()

    def _index_lock(self) -> Any:
        if not self._use_index_lock:
            return nullcontext()
        from filelock import FileLock

        self.root.mkdir(parents=True, exist_ok=True)
        return FileLock(str(self.lock_path), timeout=30.0)

    # -- persistence ----------------------------------------------------- #

    def _load(self) -> None:
        if not self.index_path.exists():
            return
        loaded: dict[str, CorpusEntry] = {}
        lines = self.index_path.read_text(encoding="utf-8").splitlines()
        if self._strict_index:
            self.entries = _strict_entries(lines, self.expert_name)
            return
        for line in lines:
            line = line.strip()
            if not line:
                continue
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                # A torn line must not make the whole corpus unreadable.
                continue
            if not isinstance(payload, dict) or payload.get("schema_version") == CORPUS_SCHEMA_VERSION:
                continue
            try:
                entry = CorpusEntry.from_dict(payload)
            except (KeyError, TypeError, ValueError):
                continue
            if entry.sha256:
                loaded[entry.sha256] = entry
        self.entries = loaded

    def _save(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        header = json.dumps({"schema_version": CORPUS_SCHEMA_VERSION, "expert": self.expert_name})
        lines = [header]
        lines.extend(json.dumps(entry.to_dict(), sort_keys=True) for _, entry in sorted(self.entries.items()))
        if self.prepare_tempfile is None:
            atomic_write_text(self.index_path, "\n".join(lines) + "\n")
        else:
            atomic_write_text(self.index_path, "\n".join(lines) + "\n", prepare_tempfile=self.prepare_tempfile)

    def _source_path(self, sha: str) -> Path:
        # Two-level fan-out keeps directory listings usable at fleet scale.
        return self.sources_dir / sha[:2] / f"{sha}.md"

    # -- writes ---------------------------------------------------------- #

    def add(
        self,
        text: str,
        *,
        origin_key: str,
        title: str = "",
        url: str = "",
        publisher: str = "",
        kind: str = "",
        trust_class: str = "secondary",
        fetched_at: str = "",
    ) -> tuple[CorpusEntry, bool]:
        """Retain one source. Returns (entry, was_new).

        Idempotent by content: re-adding identical text returns the existing
        entry and writes nothing, so a refresh cadence is cheap and does not
        inflate origin counts.
        """
        if not text or not text.strip():
            raise ValueError("refusing to retain empty source text")
        resolved_trust = str(trust_class or "secondary").strip().lower()
        if resolved_trust not in _TRUST_CLASSES:
            raise ValueError(f"trust_class must be one of {_TRUST_CLASSES}, got {trust_class!r}")
        if not origin_key or not origin_key.strip():
            raise ValueError("origin_key is required: it is what keeps corroboration honest")

        sha = content_hash(text)
        with self._index_lock():
            self._load()
            existing = self.entries.get(sha)
            if existing is not None:
                return existing, False

            path = self._source_path(sha)
            path.parent.mkdir(parents=True, exist_ok=True)
            if self.prepare_tempfile is None:
                atomic_write_text(path, text)
            else:
                atomic_write_text(path, text, prepare_tempfile=self.prepare_tempfile)

            entry = CorpusEntry(
                sha256=sha,
                origin_key=origin_key.strip(),
                title=title.strip(),
                url=url.strip(),
                publisher=publisher.strip(),
                kind=kind.strip(),
                trust_class=resolved_trust,
                byte_len=len(text.encode("utf-8")),
                fetched_at=fetched_at or "",
                added_at=_utc_now_iso(),
            )
            self.entries[sha] = entry
            try:
                self._save()
            except BaseException:
                self.entries.pop(sha, None)
                raise
            return entry, True

    def supersede(self, old_sha: str, new_sha: str) -> bool:
        """Mark one entry as replaced by a later revision.

        The old text is never deleted. Knowing what a source used to say is how
        an expert can show that its understanding changed rather than silently
        presenting the new version as if it had always been so.
        """
        if not old_sha or not new_sha or old_sha == new_sha:
            return False
        with self._index_lock():
            self._load()
            old = self.entries.get(old_sha)
            if old is None or new_sha not in self.entries:
                return False
            return self._record_replacement(old, new_sha)

    def _record_replacement(self, old: CorpusEntry, new_sha: str) -> bool:
        """Write the replacement under the caller's index lock."""
        if old.superseded_by == new_sha:
            return True
        previous = (old.superseded_by, old.superseded_at)
        old.superseded_by, old.superseded_at = new_sha, _utc_now_iso()
        try:
            self._save()
        except BaseException:
            old.superseded_by, old.superseded_at = previous
            raise
        return True

    def replace_active(self, old_sha: str, new_sha: str) -> bool:
        """Mark a current entry replaced by another current one.

        Returns False when either entry is missing or was replaced by a
        different source since the caller looked, so two corrections of one
        source cannot both succeed.
        """
        if not old_sha or not new_sha or old_sha == new_sha:
            return False
        with self._index_lock():
            self._load()
            old, new = self.entries.get(old_sha), self.entries.get(new_sha)
            if old is None or new is None or not new.is_active:
                return False
            if not old.is_active and old.superseded_by != new_sha:
                return False
            return self._record_replacement(old, new_sha)

    # -- reads ----------------------------------------------------------- #

    def active_entry_for_reference(self, reference: str) -> CorpusEntry:
        """Resolve a full hash, or a unique prefix of 8 or more hex characters, to one active entry."""
        ref = reference.strip().lower()
        if len(ref) < 8 or any(ch not in "0123456789abcdef" for ch in ref):
            raise ValueError("name the source by its sha256, or at least the first 8 characters of it")
        matches = [entry for sha, entry in self.entries.items() if sha.startswith(ref)]
        if not matches:
            raise ValueError(f"no retained source starts with {ref}")
        if len(matches) > 1:
            raise ValueError(f"{ref} matches {len(matches)} retained sources; give more characters")
        entry = matches[0]
        if not entry.is_active:
            raise ValueError(
                f"source {entry.sha256[:12]} was already replaced by {entry.superseded_by[:12]}; "
                "replace that one instead"
            )
        return entry

    def read(self, sha: str) -> str | None:
        if not re.fullmatch("[0-9a-f]{64}", sha):
            return None
        try:
            path = self._source_path(sha)
            resolved = path.resolve(strict=True)
            # Allow a configured parent alias, but no redirection inside a corpus.
            root = self.root.absolute()
            expected = root.parent.resolve() / root.name / path.relative_to(self.root)
            if resolved != expected or not resolved.is_file() or resolved.stat().st_nlink != 1:
                return None
            return resolved.read_text(encoding="utf-8")
        except (OSError, RuntimeError, UnicodeDecodeError):
            return None

    def read_verified(self, sha: str) -> str | None:
        """Check the indexed identity before excerpting a retained document."""
        entry = self.entries.get(sha)
        if entry is None or entry.sha256 != sha:
            return None
        text = self.read(entry.sha256)
        return text if text is not None and content_hash(text) == entry.sha256 else None

    def active_entries(self) -> list[CorpusEntry]:
        return [e for e in self.entries.values() if e.is_active]

    def current_successor(self, sha: str) -> str:
        """The current source at the end of this source's replacement chain.

        Empty when the source is unknown, is itself current, or its chain ends
        at a missing entry or loops. A replacement can itself be replaced, so a
        reader that wants what is current now has to follow the whole chain.
        """
        entry = self.entries.get(sha)
        if entry is None or entry.is_active:
            return ""
        seen = {sha}
        while entry is not None and not entry.is_active:
            if entry.superseded_by in seen:
                return ""
            seen.add(entry.superseded_by)
            entry = self.entries.get(entry.superseded_by)
        return entry.sha256 if entry is not None else ""

    def replaced_sources(self) -> dict[str, str]:
        """Each replaced source mapped to its current successor, or to ``""``."""
        return {sha: self.current_successor(sha) for sha, entry in sorted(self.entries.items()) if not entry.is_active}

    def entries_for_origin(self, origin_key: str) -> list[CorpusEntry]:
        return [e for e in self.entries.values() if e.origin_key == origin_key]

    def distinct_origins(self) -> set[str]:
        return {e.origin_key for e in self.entries.values() if e.is_active}

    def stats(self) -> CorpusStats:
        active = self.active_entries()
        trust_mix: dict[str, int] = {}
        for entry in active:
            trust_mix[entry.trust_class] = trust_mix.get(entry.trust_class, 0) + 1
        publishers = sorted({e.publisher for e in active if e.publisher})
        return CorpusStats(
            entry_count=len(self.entries),
            active_count=len(active),
            distinct_origins=len(self.distinct_origins()),
            total_bytes=sum(e.byte_len for e in active),
            trust_mix=trust_mix,
            publishers=publishers,
        )

    def _append_stable_order_keys(self) -> dict[str, str]:
        """Pin active replacements to their predecessor's earliest added_at slot."""
        predecessor: dict[str, str] = {}
        for entry in sorted(self.entries.values(), key=lambda e: (e.added_at or "", e.sha256)):
            if entry.superseded_by:
                predecessor.setdefault(entry.superseded_by, entry.sha256)
        keys: dict[str, str] = {}
        for entry in self.active_entries():
            cursor = entry
            seen: set[str] = set()
            while cursor.sha256 in predecessor and cursor.sha256 not in seen:
                seen.add(cursor.sha256)
                prev = self.entries.get(predecessor[cursor.sha256])
                if prev is None:
                    break
                cursor = prev
            keys[entry.sha256] = cursor.added_at or entry.added_at or ""
        return keys

    def _ordered_active_entries(self, packing: str) -> list[CorpusEntry]:
        if packing not in {"sorted_greedy", "append_stable"}:
            raise ValueError(f"Unsupported study packing mode: {packing!r}")
        if packing == "append_stable":
            order_keys = self._append_stable_order_keys()
            return sorted(self.active_entries(), key=lambda e: (order_keys.get(e.sha256, ""), e.sha256))
        return sorted(self.active_entries(), key=lambda e: (e.origin_key, e.sha256))

    def load_study_material(
        self, *, max_chars: int = 0, packing: str = "sorted_greedy"
    ) -> list[tuple[CorpusEntry, str]]:
        """Active sources with their text, ordered deterministically.

        Ordering is by ``(origin_key, sha)`` under ``sorted_greedy`` (default) so
        unmodified runs compare identically, or by ``(added_at, sha)`` under
        ``append_stable`` so appending or replacing sources preserves earlier
        chunk slots.

        ``max_chars`` is a hard ceiling on the total returned, including within a
        single source. An earlier version refused to split a source, reasoning
        that a lens reading half a document reports absences caused by the cut.
        That reasoning was right about the risk and wrong about the remedy: one
        81k-char source silently returned four times a 45k budget, and the
        oversized prompt made models abandon their output contract and write
        prose instead. Splitting is handled by the caller, which chunks and
        merges; this method's job is to respect the number it was given.
        """
        ordered = self._ordered_active_entries(packing)
        out: list[tuple[CorpusEntry, str]] = []
        used = 0
        for entry in ordered:
            text = self.read_verified(entry.sha256)
            if text is None:
                continue
            if max_chars:
                remaining = max_chars - used
                if remaining <= 0:
                    break
                if len(text) > remaining:
                    text = text[:remaining]
            out.append((entry, text))
            used += len(text)
        return out

    def iter_study_chunks(
        self, *, chunk_chars: int, max_chars: int = 0, packing: str = "sorted_greedy"
    ) -> list[list[tuple[CorpusEntry, str]]]:
        """Group the corpus into slices small enough for one model call.

        A lens given more than its capacity can hold stops following its output
        contract, so the corpus is sliced. But a slice holding a single source
        is a lens that cannot compare sources: cross-source disagreement becomes
        impossible rather than rare, and a contention lens then reports
        documents contradicting themselves.

        So sources are packed together up to the budget, and a source is split
        only when it exceeds the budget on its own. On a capacity tier with room
        for the whole corpus this yields one chunk, which is what makes
        comparison possible at all.
        """
        chunks: list[list[tuple[CorpusEntry, str]]] = []
        current: list[tuple[CorpusEntry, str]] = []
        used = 0

        def flush() -> None:
            nonlocal current, used
            if current:
                chunks.append(current)
                current, used = [], 0

        for entry, text in self.load_study_material(max_chars=max_chars, packing=packing):
            if chunk_chars > 0 and len(text) > chunk_chars:
                # Too big to share a slice with anything; split it alone.
                flush()
                for start in range(0, len(text), chunk_chars):
                    piece = text[start : start + chunk_chars]
                    if piece.strip():
                        chunks.append([(entry, piece)])
                continue
            if chunk_chars > 0 and current and used + len(text) > chunk_chars:
                flush()
            current.append((entry, text))
            used += len(text)

        flush()
        return chunks
