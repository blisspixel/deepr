"""Find past turns in an expert's saved conversations.

Saved chats are the raw record of what was asked and answered. This returns
the matching turns themselves, with their session and dates, so a caller can
read what was said rather than a summary of it. Matching is lexical: every
query word must appear in the turn. It locates text; it does not decide what
a turn means or whether its answer still holds.

Read-only and $0. Files that cannot be read or parsed are counted, never
repaired or rewritten.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "deepr-conversation-search-v1"
MAX_FILES = 2000
MAX_FILE_BYTES = 8 * 1024 * 1024
SNIPPET_CHARS = 320

_WORD_RE = re.compile(r"[\w']+", re.UNICODE)


@dataclass(frozen=True)
class TurnHit:
    session_id: str
    started_at: str
    turn: int
    role: str
    timestamp: str
    snippet: str
    matches: int


@dataclass
class ConversationSearch:
    query: str
    terms: list[str]
    files_scanned: int = 0
    files_skipped: int = 0
    files_over_cap: int = 0
    hits: list[TurnHit] = field(default_factory=list)
    total_hits: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": SCHEMA_VERSION,
            "query": self.query,
            "terms": list(self.terms),
            "matching": "every term appears in the turn, case-insensitive; lexical, not a relevance verdict",
            "files_scanned": self.files_scanned,
            "files_skipped": self.files_skipped,
            "files_over_cap": self.files_over_cap,
            "total_hits": self.total_hits,
            "hits": [asdict(hit) for hit in self.hits],
            "cost_usd": 0.0,
        }


def query_terms(query: str) -> list[str]:
    """Distinct lowercase words of the query, in first-seen order."""
    seen: dict[str, None] = {}
    for word in _WORD_RE.findall(query.lower()):
        seen.setdefault(word, None)
    return list(seen)


def _turn_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [part.get("text", "") if isinstance(part, dict) else part for part in content]
        return "\n".join(part for part in parts if isinstance(part, str))
    return ""


def _snippet(text: str, terms: list[str]) -> str:
    lowered = text.lower()
    first = min((index for term in terms if (index := lowered.find(term)) >= 0), default=0)
    start = max(0, first - SNIPPET_CHARS // 3)
    end = min(len(text), start + SNIPPET_CHARS)
    body = " ".join(text[start:end].split())
    return f"{'...' if start else ''}{body}{'...' if end < len(text) else ''}"


def _load(path: Path) -> dict[str, Any] | None:
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) and isinstance(data.get("messages"), list) else None


def search_conversations(conversations_dir: Path, query: str, *, limit: int = 20) -> ConversationSearch:
    """Turns whose text holds every query word, newest session first.

    Within a session, turns keep their order. ``limit`` bounds the hits
    returned; ``total_hits`` still counts every match in the scanned files.
    """
    terms = query_terms(query)
    result = ConversationSearch(query=query, terms=terms)
    if not terms or not conversations_dir.is_dir():
        return result
    files = sorted(conversations_dir.glob("*.json"), key=lambda p: p.name, reverse=True)
    result.files_over_cap = max(0, len(files) - MAX_FILES)
    sessions: list[tuple[str, str, list[TurnHit]]] = []
    for path in files[:MAX_FILES]:
        data = _load(path)
        if data is None:
            result.files_skipped += 1
            continue
        result.files_scanned += 1
        session_id = str(data.get("session_id") or path.stem)
        started_at = str(data.get("started_at") or "")
        found: list[TurnHit] = []
        for index, message in enumerate(data["messages"]):
            if not isinstance(message, dict):
                continue
            text = _turn_text(message.get("content"))
            lowered = text.lower()
            if not text or not all(term in lowered for term in terms):
                continue
            found.append(
                TurnHit(
                    session_id=session_id,
                    started_at=started_at,
                    turn=index,
                    role=str(message.get("role") or ""),
                    timestamp=str(message.get("timestamp") or ""),
                    snippet=_snippet(text, terms),
                    matches=sum(lowered.count(term) for term in terms),
                )
            )
        if found:
            sessions.append((started_at, session_id, found))
    sessions.sort(key=lambda item: (item[0], item[1]), reverse=True)
    every = [hit for _, _, found in sessions for hit in found]
    result.total_hits = len(every)
    result.hits = every[: max(0, limit)]
    return result
