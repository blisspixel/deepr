"""Build a council perspective from what the expert studied.

A briefed expert leads with its brief. The belief store is a ledger of atomic
claims and remains the fallback for experts that were never studied, but where
a brief exists it is the better answer: it carries where the expert landed,
what would overturn that, what it could not resolve, and behind each position
the findings and the retained passage the claim can be checked against.

Kept out of ``council`` so the consult path can grow without that module
becoming the place everything lands.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from deepr.experts.preparation_context import PreparedConsultation

logger = logging.getLogger(__name__)
_PER_POSITION_FRESHNESS: ContextVar[bool] = ContextVar("deepr_per_position_freshness", default=False)


@contextmanager
def per_position_freshness_scope(enabled: bool = True) -> Iterator[None]:
    """Enable per-position freshness scoping within the active consult execution."""
    token = _PER_POSITION_FRESHNESS.set(bool(enabled))
    try:
        yield
    finally:
        _PER_POSITION_FRESHNESS.reset(token)


COVERAGE_CONFIDENCE = {"grounded": 0.75, "partial": 0.4, "uncovered": 0.0}
"""Confidence in the packet, not in the answer.

``grounded`` means a position exists and its support resolves to a retained
passage. ``uncovered`` is zero deliberately: a perspective assembled from
nothing must not be weighted as though it were evidence, which is what the
old confidence-fallback path did by returning top-confidence beliefs
regardless of whether they bore on the question.
"""


def confidence_for_coverage(coverage: str) -> float:
    return COVERAGE_CONFIDENCE.get(coverage, 0.0)


def _freshness_fallback_blocks(
    brief: Any,
    study: Any,
    corpus: Any,
    question: str,
    *,
    per_position_freshness: bool = False,
) -> tuple[dict[str, Any] | None, list[Any]]:
    """Evaluate brief freshness and build source fallback blocks unless the brief is current.

    A brief with no receipt cannot show that its evidence is unchanged, so it
    gets the guard notice and current sources from the whole corpus. When
    ``per_position_freshness`` is enabled on a mixed brief, only affected
    positions are demoted to historical-only while unaffected positions stay
    current.
    """
    if brief is None or corpus is None:
        return None, []
    from deepr.experts.brief_freshness import BriefFreshnessReceipt, entry_in_scope, evaluate_brief_freshness
    from deepr.experts.consult_context import reference_window
    from deepr.experts.consult_prompt import PacketBlock
    from deepr.experts.record_identity import position_thread_id
    from deepr.experts.source_directives import directive_kinds, directive_notice

    verdict = evaluate_brief_freshness(brief, study=study, entries=list(corpus.entries.values()))
    verdict_dict = verdict.to_dict()
    if verdict.usable_for_current:
        return verdict_dict, []
    receipt = BriefFreshnessReceipt.from_dict(brief.freshness_receipt)
    if per_position_freshness and verdict.position_statuses:
        stale_threads = sorted(
            tid for tid, info in verdict.position_statuses.items() if not info.get("usable_for_current", True)
        )
        current_threads = sorted(
            tid for tid, info in verdict.position_statuses.items() if info.get("usable_for_current", True)
        )
        verdict_dict["scoped_per_position"] = True
        verdict_dict["stale_position_threads"] = stale_threads
        verdict_dict["current_position_threads"] = current_threads
        stale_questions = [
            pos.question
            for pos in getattr(brief, "positions", ()) or ()
            if position_thread_id(pos.question) in set(stale_threads)
        ]
        stale_desc = "; ".join(f'"{q[:80]}"' for q in stale_questions[:4]) or "none"
        notice_text = (
            f"FRESHNESS GUARD NOTICE ({verdict.status}): {'; '.join(verdict.reasons)} "
            f"Scoped by position: {len(stale_threads)} affected position(s) [{stale_desc}] must be treated as "
            f"HISTORICAL-ONLY; {len(current_threads)} unaffected position(s) remain CURRENT."
        )
    else:
        notice_text = (
            f"FRESHNESS GUARD NOTICE ({verdict.status}): {'; '.join(verdict.reasons)} "
            "Treat the cached brief below as historical only. Check the scope and dates of the retained passages. "
            "The excerpts are incomplete. Disclose conflicts and gaps."
        )
    blocks: list[Any] = [PacketBlock(notice_text, key="freshness:notice")]
    if receipt is not None or corpus.active_entries():
        successors = {corpus.current_successor(sha) for sha in verdict.superseded_sources}
        additions = set(verdict.added_in_scope_sources)
        active_in_scope = sorted(
            (e for e in corpus.active_entries() if receipt is None or entry_in_scope(e, receipt.resolved_scope)),
            key=lambda e: (e.sha256 in successors, e.sha256 in additions, e.fetched_at or e.added_at, e.sha256),
            reverse=True,
        )
        for entry in active_in_scope[:4]:
            text = corpus.read_verified(entry.sha256)
            if not text:
                blocks.append(
                    PacketBlock(
                        f"Retained source [{entry.sha256[:12]}] unavailable or mismatched. Its claims are unchecked.",
                        key=f"freshness_missing:{entry.sha256[:12]}",
                    )
                )
                continue
            _, start, passage = reference_window(question, text[:240_000], size=2000)
            directives = directive_kinds(passage)
            notice = f"\n{directive_notice(directives)}." if directives else ""
            blocks.append(
                PacketBlock(
                    f"Active retained source fallback [{entry.sha256[:12]}] ({entry.origin_key}, "
                    f"trust={entry.trust_class}, fetched={entry.fetched_at or 'unrecorded'}, "
                    f"chars=[{start},{start + len(passage)})):{notice}\n{passage}",
                    key=f"freshness_fallback:{entry.sha256[:12]}",
                    passages=(entry.sha256,),
                )
            )
    return verdict_dict, blocks


def load_consult_context(
    query: str,
    name: str,
    semantic_ranking: list[str] | None = None,
    routing_note: str = "",
    *,
    per_position_freshness: bool | None = None,
) -> Any:
    """Assemble the studied layers for this question, or None if unbriefed."""
    from deepr.experts.consult_context import build_consult_context, gather_source_observations, load_brief, load_study
    from deepr.experts.corpus_store import CorpusStore
    from deepr.experts.expert_layout import part_in
    from deepr.experts.paths import canonical_expert_dir

    expert_dir = canonical_expert_dir(name)
    brief = load_brief(part_in(expert_dir, "hold_current"))
    if brief is None:
        return None
    try:
        corpus: Any = CorpusStore(name)
    except Exception:  # pragma: no cover - a missing corpus is not a consult failure
        corpus = None
    study = load_study(part_in(expert_dir, "noticed"))
    context = build_consult_context(
        expert_name=name,
        question=query,
        brief=brief,
        result=study,
        corpus=corpus,
        semantic_ranking=semantic_ranking,
        routing_note=routing_note,
        expert_dir=expert_dir,
    )
    scoped = _PER_POSITION_FRESHNESS.get() if per_position_freshness is None else bool(per_position_freshness)
    verdict_dict, fallback_blocks = _freshness_fallback_blocks(
        brief, study, corpus, query, per_position_freshness=scoped
    )
    if verdict_dict is not None:
        context.freshness_verdict = verdict_dict
        context.freshness_fallback_blocks = fallback_blocks
        if fallback_blocks:
            shas = tuple(sha for block in fallback_blocks for sha in block.passages)
            context.source_observed = gather_source_observations(context, corpus, extra_shas=shas)
    return context


def build_briefed_perspective(
    query: str,
    name: str,
    domain: str,
    perspective_cls: Any,
    semantic_ranking: list[str] | None = None,
    routing_note: str = "",
    *,
    prepared: PreparedConsultation | None = None,
    per_position_freshness: bool | None = None,
) -> Any:
    """A perspective built from the study, or None to fall back to beliefs.

    Never raises. A malformed artifact on disk must degrade to the belief
    path rather than take the consult down with it.
    """
    if prepared is not None:
        from deepr.experts.consult_context import build_consult_context

        context = build_consult_context(
            expert_name=name, question=query, brief=None, result=None, corpus=None, prepared=prepared
        )
    else:
        return _build_loaded_perspective(
            query,
            name,
            domain,
            perspective_cls,
            semantic_ranking,
            routing_note,
            per_position_freshness=per_position_freshness,
        )
    return _perspective_from_context(context, name, domain, perspective_cls)


def _build_loaded_perspective(
    query: str,
    name: str,
    domain: str,
    perspective_cls: Any,
    semantic_ranking: list[str] | None,
    routing_note: str,
    *,
    per_position_freshness: bool | None = None,
) -> Any:
    try:
        context = load_consult_context(
            query, name, semantic_ranking, routing_note, per_position_freshness=per_position_freshness
        )
    except Exception:  # pragma: no cover - defensive around on-disk artifacts
        logger.debug("consult context unavailable for %s", name, exc_info=True)
        return None
    if context is None:
        return None

    return _perspective_from_context(context, name, domain, perspective_cls, semantic_ranking)


def _perspective_from_context(
    context: Any, name: str, domain: str, perspective_cls: Any, semantic_ranking: list[str] | None = None
) -> Any:
    from deepr.experts.consult_context import render_consult_packet
    from deepr.experts.consult_prompt import brief_synthesis_blocks
    from deepr.experts.consult_support import recorded_statement

    blocks = brief_synthesis_blocks(context)
    fallback_blocks = list(getattr(context, "freshness_fallback_blocks", ()) or ())
    if fallback_blocks:
        blocks = [*fallback_blocks, *blocks]
    verdict = getattr(context, "freshness_verdict", None)
    payload_context: dict[str, Any] = {
        "source": "brief",
        "finding_routing": "lexical+local-embedding" if semantic_ranking is not None else "lexical",
        "coverage": context.coverage,
        "study_fingerprint": context.study_fingerprint,
        "study_binding": context.study_binding,
        "studied_at": context.studied_at,
        "orientation": context.orientation,
        "positions": [position.to_dict() for position in context.positions],
        "passages": [
            {"sha256": sha, "origin": origin, "text": text, **context.source_observed.get(sha, {})}
            for sha, origin, text in context.sources
        ],
        "findings_anchored": sum(finding.is_grounded for finding in context.findings),
        "positions_included": len(context.positions),
        "findings_included": len(context.findings),
        "source_passages": len(context.sources),
        "evidence_chars": context.evidence_chars(),
        "support": list(context.support),
        "live": list(context.live),
        "unknown": list(context.unknown),
        "recorded_dissent": [
            text for text in (recorded_statement(position.unresolved_dissent) for position in context.positions) if text
        ],
    }
    if verdict is not None:
        payload_context["freshness"] = verdict
    return perspective_cls(
        expert_name=name,
        domain=domain,
        response=render_consult_packet(context),
        confidence=confidence_for_coverage(context.coverage),
        synthesis_blocks=blocks,
        context=payload_context,
    )


def briefed_perspective_without_beliefs(
    query: str,
    name: str,
    domain: str,
    perspective_cls: Any,
    semantic_ranking: list[str] | None = None,
    routing_note: str = "",
) -> Any:
    """A perspective for an expert that has a brief and no belief ledger.

    acquire -> study -> brief never writes the claim ledger, because admission
    is a separate decision from reading. Consult gated its whole path on
    ``beliefs.json`` existing, so exactly that expert - corpus, findings and
    positions all on disk - answered "no stored belief context is available".
    """
    from deepr.experts.expert_layout import hold_current_path

    if not hold_current_path(name).exists():
        return None
    return build_briefed_perspective(query, name, domain, perspective_cls, semantic_ranking, routing_note)
