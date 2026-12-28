"""Hybrid BM25 and dense raw-span retrieval with hard bitemporal cutoff isolation ($0)."""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from deepr.experts.belief_replacement_guard import resolve_corpus_entry
from deepr.experts.beliefs import BeliefStore
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.edge_temporal import parse_iso_temporal
from deepr.experts.historical_evidence import reconstruct_beliefs_as_of
from deepr.experts.local_corpus_tools import _BM25_B, _BM25_K1, _TERM_RE, _query_terms
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.profile_store import ExpertStore

BITEMPORAL_RETRIEVAL_SCHEMA_VERSION = "deepr-bitemporal-span-retrieval-v1"
BITEMPORAL_RETRIEVAL_KIND = "deepr.expert.bitemporal_span_retrieval"
DEFAULT_RRF_K = 60
DEFAULT_MAX_SPAN_CHARS = 1200
DEFAULT_SPAN_OVERLAP_CHARS = 150


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _parse_cutoff(label: str, value: datetime | str | None) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return _as_utc(value)
    parsed = parse_iso_temporal(str(value))
    if parsed is None:
        raise ValueError(f"{label} must be ISO 8601 when specified; got {value!r}")
    return parsed


def _validate_finite_vector(name: str, vector: Sequence[float]) -> tuple[float, ...]:
    values = tuple(float(v) for v in vector)
    if not values:
        raise ValueError(f"{name} must not be empty")
    if not all(math.isfinite(v) for v in values):
        raise ValueError(f"{name} must contain only finite floating-point numbers")
    return values


def _cosine_similarity(left: Sequence[float], right: Sequence[float]) -> float | None:
    if len(left) != len(right) or not left:
        return None
    dot = 0.0
    norm_left = 0.0
    norm_right = 0.0
    for a, b in zip(left, right, strict=True):
        if not (math.isfinite(a) and math.isfinite(b)):
            raise ValueError("Embeddings must contain only finite numbers")
        dot += a * b
        norm_left += a * a
        norm_right += b * b
    if norm_left <= 0.0 or norm_right <= 0.0:
        return 0.0
    return dot / math.sqrt(norm_left * norm_right)


@dataclass(frozen=True)
class TemporalSpan:
    """One verifiable raw source passage stamped with bitemporal bounds."""

    span_id: str
    sha256: str
    origin_key: str
    title: str
    text: str
    span_start: int
    span_end: int
    observed_at: datetime | None
    valid_from: datetime | None = None
    valid_until: datetime | None = None
    belief_ids: tuple[str, ...] = ()
    embedding: tuple[float, ...] | None = None


def _snap_chunk_end(text: str, start: int, raw_end: int, max_chars: int) -> int:
    if raw_end >= len(text):
        return raw_end
    min_cut = start + max(1, max_chars // 2)
    for delim in ("\n\n", "\n", ". ", " "):
        idx = text.rfind(delim, min_cut, raw_end)
        if idx >= min_cut:
            return idx + len(delim)
    return raw_end


def chunk_verified_text(
    text: str,
    *,
    max_chars: int = DEFAULT_MAX_SPAN_CHARS,
    overlap_chars: int = DEFAULT_SPAN_OVERLAP_CHARS,
) -> list[tuple[int, int, str]]:
    """Deterministically slice retained source bytes into raw overlapping text spans."""
    if max_chars < 1:
        raise ValueError(f"max_chars must be >= 1; got {max_chars}")
    if overlap_chars < 0 or overlap_chars >= max_chars:
        raise ValueError(f"overlap_chars must be in [0, {max_chars}); got {overlap_chars}")
    if not text or not text.strip():
        return []

    total = len(text)
    if total <= max_chars:
        return [(0, total, text)]

    spans: list[tuple[int, int, str]] = []
    start = 0
    while start < total:
        end = _snap_chunk_end(text, start, min(total, start + max_chars), max_chars)
        chunk = text[start:end]
        if chunk.strip():
            spans.append((start, end, chunk))
        if end >= total:
            break
        start = max(start + 1, end - overlap_chars)
    return spans


def filter_bitemporal_spans(
    spans: Sequence[TemporalSpan],
    *,
    as_of: datetime | str | None = None,
    valid_at: datetime | str | None = None,
) -> tuple[list[TemporalSpan], int, int]:
    """Enforce hard observation-time and world-validity cutoffs prior to ranking.

    Under ``as_of``, spans without ``observed_at`` or observed after ``as_of`` fail
    closed. Under ``valid_at`` (defaulting to ``as_of`` when ``as_of`` is set),
    spans use half-open validity ``[valid_from, valid_until)``.
    """
    as_of_dt = _parse_cutoff("as_of", as_of)
    valid_at_dt = _parse_cutoff("valid_at", valid_at)
    if valid_at_dt is None and as_of_dt is not None:
        valid_at_dt = as_of_dt

    eligible: list[TemporalSpan] = []
    excluded_post_cutoff = 0
    excluded_invalid_interval = 0

    for span in spans:
        if as_of_dt is not None:
            if span.observed_at is None or _as_utc(span.observed_at) > as_of_dt:
                excluded_post_cutoff += 1
                continue
        if span.valid_from is not None and span.valid_until is not None:
            if _as_utc(span.valid_from) > _as_utc(span.valid_until):
                excluded_invalid_interval += 1
                continue
        if valid_at_dt is not None:
            if span.valid_from is not None and valid_at_dt < _as_utc(span.valid_from):
                excluded_invalid_interval += 1
                continue
            if span.valid_until is not None and valid_at_dt >= _as_utc(span.valid_until):
                excluded_invalid_interval += 1
                continue
        eligible.append(span)

    return eligible, excluded_post_cutoff, excluded_invalid_interval


def _compute_span_bm25(
    eligible: Sequence[TemporalSpan],
    terms: Sequence[str],
) -> dict[str, float]:
    if not eligible or not terms:
        return {}
    tokenized: list[tuple[TemporalSpan, list[str], set[str]]] = []
    total_len = 0
    for span in eligible:
        body_tokens = _TERM_RE.findall(span.text.lower())
        meta_tokens = set(_TERM_RE.findall(f"{span.title} {span.origin_key}".lower()))
        tokenized.append((span, body_tokens, meta_tokens))
        total_len += len(body_tokens)

    n_docs = len(tokenized)
    avgdl = max(1.0, total_len / n_docs)
    doc_term_sets = [set(body) | meta for _, body, meta in tokenized]
    idf = {
        term: math.log(
            1.0
            + (n_docs - sum(1 for s in doc_term_sets if term in s) + 0.5)
            / (sum(1 for s in doc_term_sets if term in s) + 0.5)
        )
        for term in terms
    }

    scores: dict[str, float] = {}
    for span, body_tokens, meta_tokens in tokenized:
        counts = Counter(body_tokens)
        dl = len(body_tokens)
        score = 0.0
        for term in terms:
            weight = idf.get(term, 0.0)
            if weight <= 0.0:
                continue
            tf = counts.get(term, 0)
            if tf > 0:
                denom = tf + _BM25_K1 * (1.0 - _BM25_B + _BM25_B * dl / avgdl)
                score += weight * ((tf * (_BM25_K1 + 1.0)) / denom)
            if term in meta_tokens:
                score += weight * 1.5
        if score > 0.0:
            scores[span.span_id] = round(score, 6)
    return scores


def _score_dense_spans(
    eligible: Sequence[TemporalSpan],
    query_vec: tuple[float, ...] | None,
    span_embeddings: Mapping[str, Sequence[float]] | None,
) -> dict[str, float]:
    if query_vec is None:
        return {}
    dense_scores: dict[str, float] = {}
    for span in eligible:
        cand_vec = span.embedding
        if cand_vec is None and span_embeddings is not None:
            raw = span_embeddings.get(span.span_id) or span_embeddings.get(span.sha256)
            cand_vec = _validate_finite_vector("span_embedding", raw) if raw is not None else None
        elif cand_vec is not None:
            cand_vec = _validate_finite_vector("span_embedding", cand_vec)
        if cand_vec is None:
            continue
        sim = _cosine_similarity(query_vec, cand_vec)
        if sim is not None and sim > 0.0:
            dense_scores[span.span_id] = round(sim, 6)
    return dense_scores


def _build_rrf_hits(
    by_id: Mapping[str, TemporalSpan],
    bm25_scores: Mapping[str, float],
    dense_scores: Mapping[str, float],
    *,
    limit: int,
    rrf_k: int,
) -> list[dict[str, Any]]:
    bm25_order = sorted(
        bm25_scores,
        key=lambda sid: (-bm25_scores[sid], by_id[sid].sha256, by_id[sid].span_start, sid),
    )
    dense_order = sorted(
        dense_scores,
        key=lambda sid: (-dense_scores[sid], by_id[sid].sha256, by_id[sid].span_start, sid),
    )
    bm25_ranks = {sid: rank for rank, sid in enumerate(bm25_order, start=1)}
    dense_ranks = {sid: rank for rank, sid in enumerate(dense_order, start=1)}

    scored: list[tuple[float, str]] = []
    for sid in set(bm25_ranks) | set(dense_ranks):
        rrf = (1.0 / (rrf_k + bm25_ranks[sid]) if sid in bm25_ranks else 0.0) + (
            1.0 / (rrf_k + dense_ranks[sid]) if sid in dense_ranks else 0.0
        )
        scored.append((round(rrf, 8), sid))

    scored.sort(
        key=lambda item: (
            -item[0],
            -bm25_scores.get(item[1], 0.0),
            -dense_scores.get(item[1], 0.0),
            by_id[item[1]].sha256,
            by_id[item[1]].span_start,
            item[1],
        )
    )
    return [
        _build_hit_record(
            by_id[sid],
            rrf=rrf,
            bm25_score=bm25_scores.get(sid, 0.0),
            bm25_rank=bm25_ranks.get(sid),
            dense_score=dense_scores.get(sid),
            dense_rank=dense_ranks.get(sid),
        )
        for rrf, sid in scored[:limit]
    ]


def _build_hit_record(
    span: TemporalSpan,
    *,
    rrf: float,
    bm25_score: float,
    bm25_rank: int | None,
    dense_score: float | None,
    dense_rank: int | None,
) -> dict[str, Any]:
    obs = span.observed_at
    vf = span.valid_from
    vu = span.valid_until
    return {
        "span_id": span.span_id,
        "sha256": span.sha256,
        "origin_key": span.origin_key,
        "title": span.title,
        "span_start": span.span_start,
        "span_end": span.span_end,
        "observed_at": obs.isoformat() if obs is not None else None,
        "valid_from": vf.isoformat() if vf is not None else None,
        "valid_until": vu.isoformat() if vu is not None else None,
        "belief_ids": list(span.belief_ids),
        "rrf_score": rrf,
        "bm25_score": bm25_score,
        "bm25_rank": bm25_rank,
        "dense_score": dense_score,
        "dense_rank": dense_rank,
        "text": span.text,
    }


def hybrid_rank_bitemporal_spans(
    query: str,
    spans: Sequence[TemporalSpan],
    *,
    as_of: datetime | str | None = None,
    valid_at: datetime | str | None = None,
    query_embedding: Sequence[float] | None = None,
    span_embeddings: Mapping[str, Sequence[float]] | None = None,
    limit: int = 8,
    rrf_k: int = DEFAULT_RRF_K,
) -> dict[str, Any]:
    """Filter spans by bitemporal bounds BEFORE computing BM25 + cosine RRF ($0)."""
    if limit < 1:
        raise ValueError(f"limit must be >= 1; got {limit}")
    if rrf_k < 1:
        raise ValueError(f"rrf_k must be >= 1; got {rrf_k}")
    clean_query_vec = (
        _validate_finite_vector("query_embedding", query_embedding) if query_embedding is not None else None
    )
    as_of_dt = _parse_cutoff("as_of", as_of)
    valid_at_dt = _parse_cutoff("valid_at", valid_at) or as_of_dt

    eligible, excluded_post_cutoff, excluded_invalid_interval = filter_bitemporal_spans(
        spans,
        as_of=as_of_dt,
        valid_at=valid_at_dt,
    )
    bm25_scores = _compute_span_bm25(eligible, _query_terms(query))
    dense_scores = _score_dense_spans(eligible, clean_query_vec, span_embeddings)
    hits = _build_rrf_hits(
        {span.span_id: span for span in eligible},
        bm25_scores,
        dense_scores,
        limit=limit,
        rrf_k=rrf_k,
    )

    return {
        "schema_version": BITEMPORAL_RETRIEVAL_SCHEMA_VERSION,
        "kind": BITEMPORAL_RETRIEVAL_KIND,
        "contract": {
            "read_only": True,
            "writes_canonical_state": False,
            "semantic_verdict": False,
            "cost_usd": 0.0,
        },
        "query": query,
        "as_of": as_of_dt.isoformat() if as_of_dt is not None else None,
        "valid_at": valid_at_dt.isoformat() if valid_at_dt is not None else None,
        "eligible_span_count": len(eligible),
        "excluded_post_cutoff_count": excluded_post_cutoff,
        "excluded_invalid_interval_count": excluded_invalid_interval,
        "excluded_unverified_count": 0,
        "dense_enabled": clean_query_vec is not None,
        "hits": hits,
    }


def _belief_links_by_sha(
    exp_dir: Path, canonical_name: str, corpus: CorpusStore, as_of: datetime | None
) -> dict[str, list[str]]:
    """Link only support recorded by the cutoff. A shared host is not a citation."""
    beliefs_dir = exp_dir / "beliefs"
    if not beliefs_dir.is_dir():
        return {}
    store = BeliefStore(canonical_name, storage_dir=beliefs_dir, read_only=True)
    if as_of is None:
        refs = {bid: belief.supporting_refs for bid, belief in store.beliefs.items()}
    else:
        historical = reconstruct_beliefs_as_of(store, as_of=as_of)
        refs = {bid: state["evidence_refs"] for bid, state in historical.items()}

    # Resolve exact stored locations only when they name one edition. Never
    # follow a replacement or fan a digest out to other versions of its origin.
    locations: dict[str, set[str]] = {}
    known = corpus.entries
    if as_of is not None:
        known = {
            sha: item
            for sha, item in corpus.entries.items()
            if (observed := parse_iso_temporal(item.fetched_at or item.added_at)) is not None and observed <= as_of
        }
    for sha, entry in known.items():
        for location in (entry.url, entry.origin_key):
            if location:
                locations.setdefault(location, set()).add(sha)

    links: dict[str, set[str]] = {}
    for bid, evidence in refs.items():
        for ref in evidence:
            cited = resolve_corpus_entry(ref, known)
            matches = {cited.sha256} if cited is not None else locations.get(ref.strip(), set())
            if len(matches) == 1:
                links.setdefault(next(iter(matches)), set()).add(bid)
    return {sha: sorted(ids) for sha, ids in links.items()}


def retrieve_bitemporal_spans(
    expert_name: str,
    query: str,
    *,
    as_of: str | datetime | None = None,
    valid_at: str | datetime | None = None,
    query_embedding: Sequence[float] | None = None,
    span_embeddings: Mapping[str, Sequence[float]] | None = None,
    limit: int = 8,
    rrf_k: int = DEFAULT_RRF_K,
    max_span_chars: int = DEFAULT_MAX_SPAN_CHARS,
    span_overlap_chars: int = DEFAULT_SPAN_OVERLAP_CHARS,
    base_path: Path | None = None,
) -> dict[str, Any]:
    """Retrieve verified raw corpus spans for an expert under hard bitemporal cutoffs ($0)."""
    cutoff = _parse_cutoff("as_of", as_of)
    store = ExpertStore(str(base_path) if base_path is not None else None, create=False)
    profile = store.load(expert_name, persist_migration=False)
    if profile is None:
        raise FileNotFoundError(f"Expert '{expert_name}' not found")
    canonical_name = profile.name
    exp_dir = canonical_expert_dir(canonical_name, base_path)

    corpus_dir = exp_dir / "corpus"
    spans: list[TemporalSpan] = []
    excluded_unverified = 0
    if (corpus_dir / "index.jsonl").is_file():
        corpus = CorpusStore(canonical_name, storage_dir=corpus_dir, use_index_lock=False)
        links = _belief_links_by_sha(exp_dir, canonical_name, corpus, cutoff)
        for sha, entry in sorted(corpus.entries.items()):
            verified = corpus.read_verified(sha)
            if verified is None:
                excluded_unverified += 1
                continue
            observed_at = parse_iso_temporal(entry.fetched_at or entry.added_at)
            valid_until = (
                parse_iso_temporal(entry.superseded_at) if entry.superseded_by and entry.superseded_at else None
            )
            # CorpusStore stamps superseded_at when it records the replacement.
            # Earlier observers cannot know that end date, even for an old span.
            if cutoff is not None and valid_until is not None and valid_until > cutoff:
                valid_until = None
            belief_ids = tuple(links.get(sha, ()))
            for start, end, chunk in chunk_verified_text(
                verified,
                max_chars=max_span_chars,
                overlap_chars=span_overlap_chars,
            ):
                spans.append(
                    TemporalSpan(
                        span_id=f"{sha[:16]}:{start}:{end}",
                        sha256=sha,
                        origin_key=entry.origin_key,
                        title=entry.title,
                        text=chunk,
                        span_start=start,
                        span_end=end,
                        observed_at=observed_at,
                        valid_from=observed_at,
                        valid_until=valid_until,
                        belief_ids=belief_ids,
                    )
                )

    result = hybrid_rank_bitemporal_spans(
        query,
        spans,
        as_of=as_of,
        valid_at=valid_at,
        query_embedding=query_embedding,
        span_embeddings=span_embeddings,
        limit=limit,
        rrf_k=rrf_k,
    )
    result["expert_name"] = canonical_name
    result["excluded_unverified_count"] = excluded_unverified
    return result


__all__ = [
    "BITEMPORAL_RETRIEVAL_KIND",
    "BITEMPORAL_RETRIEVAL_SCHEMA_VERSION",
    "DEFAULT_MAX_SPAN_CHARS",
    "DEFAULT_RRF_K",
    "DEFAULT_SPAN_OVERLAP_CHARS",
    "TemporalSpan",
    "chunk_verified_text",
    "filter_bitemporal_spans",
    "hybrid_rank_bitemporal_spans",
    "retrieve_bitemporal_spans",
]
