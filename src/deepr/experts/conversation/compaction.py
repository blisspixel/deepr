"""Deterministic 9-section structured episode compaction for expert conversations.

Projects completed turns and research takes into an episode-scoped state card
preserving exact source turn/take/snapshot hashes and bounded quotes. Strictly
derived and read-only: never writes to canonical beliefs, corpus, or positions.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from deepr.experts.conversation.models import (
    DEFAULT_MAX_CONTEXT_BYTES,
    canonical_json,
    sha256_json,
    sha256_text,
    utf8_size,
)

if TYPE_CHECKING:
    from deepr.experts.conversation.takes import ConversationTakeRecord, ReturnPostRecord

COMPACTION_SCHEMA_VERSION = "deepr-episode-compaction-v1"
COMPACTION_KIND = "deepr.expert.episode_compaction"
DEFAULT_MAX_QUOTE_CHARS = 240
DEFAULT_MAX_SECTION_ITEMS = 12


@dataclass(frozen=True)
class EpisodeCompactionCard:
    """Bounded, replay-verifiable 9-section conversation state card."""

    conversation_id: str
    sections: dict[str, Any]
    source_turn_ids: tuple[str, ...]
    source_take_ids: tuple[str, ...]
    card_bytes: int
    card_sha256: str
    truncated_sections: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": COMPACTION_SCHEMA_VERSION,
            "kind": COMPACTION_KIND,
            "writes_canonical_state": False,
            "conversation_id": self.conversation_id,
            "source_turn_ids": list(self.source_turn_ids),
            "source_take_ids": list(self.source_take_ids),
            "card_bytes": self.card_bytes,
            "card_sha256": self.card_sha256,
            "truncated_sections": list(self.truncated_sections),
            "sections": self.sections,
        }


def _bound_quote(text: str, max_chars: int) -> str:
    clean = " ".join(str(text).split()).strip()
    if len(clean) <= max_chars:
        return clean
    return clean[: max(1, max_chars - 3)].rstrip() + "..."


def _extract_turn_fields(
    turns: Sequence[dict[str, Any]],
    *,
    max_quote_chars: int,
    max_items: int,
) -> dict[str, list[dict[str, Any]]]:
    buckets: dict[str, list[dict[str, Any]]] = {
        "decision_proposals": [],
        "bounded_evidence_quotes": [],
        "assumptions": [],
        "dissent": [],
        "open_questions": [],
    }
    for turn in turns:
        turn_id = str(turn.get("turn_id") or "")
        artifact = turn.get("artifact")
        if not isinstance(artifact, dict):
            continue
        _collect_list_field(buckets["assumptions"], turn_id, artifact.get("assumptions"), max_quote_chars, max_items)
        _collect_list_field(buckets["dissent"], turn_id, artifact.get("dissent"), max_quote_chars, max_items)
        _collect_list_field(
            buckets["decision_proposals"], turn_id, artifact.get("decision_implications"), max_quote_chars, max_items
        )
        _collect_list_field(
            buckets["open_questions"], turn_id, artifact.get("unresolved_gaps"), max_quote_chars, max_items
        )
        next_q = artifact.get("recommended_next_question")
        if isinstance(next_q, str) and next_q.strip() and len(buckets["open_questions"]) < max_items:
            buckets["open_questions"].append({"source_turn_id": turn_id, "text": _bound_quote(next_q, max_quote_chars)})
        _collect_evidence_quotes(
            buckets["bounded_evidence_quotes"], turn_id, artifact.get("evidence"), max_quote_chars, max_items
        )
    return buckets


def _stringify_item(raw: Any) -> str:
    if isinstance(raw, dict):
        for key in ("text", "proposal", "position", "citation", "quote", "evidence_ref"):
            value = raw.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
        return canonical_json(raw)
    return str(raw).strip()


def _collect_list_field(
    target: list[dict[str, Any]],
    turn_id: str,
    values: Any,
    max_quote_chars: int,
    max_items: int,
) -> None:
    if not isinstance(values, list):
        return
    for raw in values:
        if len(target) >= max_items:
            return
        text = _bound_quote(_stringify_item(raw), max_quote_chars)
        if text:
            target.append({"source_turn_id": turn_id, "text": text})


def _collect_evidence_quotes(
    target: list[dict[str, Any]],
    turn_id: str,
    values: Any,
    max_quote_chars: int,
    max_items: int,
) -> None:
    if not isinstance(values, list):
        return
    for raw in values:
        if len(target) >= max_items:
            return
        raw_text = _stringify_item(raw)
        if not raw_text:
            continue
        entry: dict[str, Any] = {
            "source_turn_id": turn_id,
            "quote": _bound_quote(raw_text, max_quote_chars),
            "quote_sha256": sha256_text(canonical_json(raw) if isinstance(raw, dict) else raw_text),
        }
        if isinstance(raw, dict) and raw.get("evidence_ref"):
            entry["evidence_ref"] = str(raw["evidence_ref"])
        target.append(entry)


def _summarize_takes(
    takes: Sequence[ConversationTakeRecord],
    return_posts: Sequence[ReturnPostRecord],
) -> list[dict[str, Any]]:
    posts_by_take = {post.take_id: post for post in return_posts}
    rows: list[dict[str, Any]] = []
    for take in takes:
        post = posts_by_take.get(take.take_id)
        rows.append(
            {
                "take_id": take.take_id,
                "source_turn_id": take.source_turn_id,
                "state": take.state.value,
                "question": take.active_proposal.question,
                "route": take.active_proposal.route,
                "effective_ceiling_usd": take.effective_ceiling_usd,
                "actual_cost_usd": take.actual_cost_usd,
                "job_id": take.job_id,
                "return_post_id": post.return_post_id if post else take.return_post_id,
                "headline": post.summary.headline if post else None,
                "report_ref": post.summary.report_ref if post else None,
                "absorbed_snapshot_id": take.absorbed_snapshot_id,
            }
        )
    return rows


def _trim_sections_to_budget(
    sections: dict[str, Any],
    max_bytes: int,
) -> tuple[dict[str, Any], tuple[str, ...]]:
    """Trim lowest-priority list tails until the serialized card fits ``max_bytes``."""
    trim_order = (
        "bounded_evidence_quotes",
        "assumptions",
        "decision_proposals",
        "open_questions",
        "dissent",
        "takes",
    )
    truncated: list[str] = []
    working = dict(sections)
    for key in trim_order:
        if utf8_size(canonical_json(working)) <= max_bytes:
            break
        items = list(working.get(key) or [])
        while items and utf8_size(canonical_json(working)) > max_bytes:
            items.pop()
            working[key] = items
            if key not in truncated:
                truncated.append(key)
    return working, tuple(truncated)


def build_episode_compaction_card(
    *,
    conversation_id: str,
    snapshot: dict[str, Any],
    decision_brief: str | None,
    turns: Sequence[dict[str, Any]],
    host_confirmed_decisions: Sequence[dict[str, Any]] = (),
    takes: Sequence[ConversationTakeRecord] = (),
    return_posts: Sequence[ReturnPostRecord] = (),
    max_bytes: int = DEFAULT_MAX_CONTEXT_BYTES,
    max_quote_chars: int = DEFAULT_MAX_QUOTE_CHARS,
    max_items_per_section: int = DEFAULT_MAX_SECTION_ITEMS,
) -> EpisodeCompactionCard:
    """Build a bounded, deterministic 9-section structured episode compaction card."""
    extracted = _extract_turn_fields(turns, max_quote_chars=max_quote_chars, max_items=max_items_per_section)
    sections: dict[str, Any] = {
        "goal": _bound_quote(decision_brief, 1024) if decision_brief else "",
        "frozen_snapshot": {
            "snapshot_id": snapshot.get("snapshot_id", ""),
            "snapshot_sha256": snapshot.get("snapshot_sha256", ""),
            "roster_hash": snapshot.get("roster_hash", ""),
        },
        "host_confirmed_decisions": [dict(item) for item in host_confirmed_decisions[:max_items_per_section]],
        "decision_proposals": extracted["decision_proposals"],
        "bounded_evidence_quotes": extracted["bounded_evidence_quotes"],
        "assumptions": extracted["assumptions"],
        "dissent": extracted["dissent"],
        "open_questions": extracted["open_questions"],
        "takes": _summarize_takes(takes, return_posts)[:max_items_per_section],
    }
    trimmed, truncated = _trim_sections_to_budget(sections, max(512, int(max_bytes)))
    encoded = canonical_json(trimmed)
    return EpisodeCompactionCard(
        conversation_id=conversation_id,
        sections=trimmed,
        source_turn_ids=tuple(str(turn.get("turn_id") or "") for turn in turns if turn.get("turn_id")),
        source_take_ids=tuple(take.take_id for take in takes),
        card_bytes=utf8_size(encoded),
        card_sha256=sha256_json(trimmed),
        truncated_sections=truncated,
    )


__all__ = [
    "COMPACTION_KIND",
    "COMPACTION_SCHEMA_VERSION",
    "DEFAULT_MAX_QUOTE_CHARS",
    "DEFAULT_MAX_SECTION_ITEMS",
    "EpisodeCompactionCard",
    "build_episode_compaction_card",
]
