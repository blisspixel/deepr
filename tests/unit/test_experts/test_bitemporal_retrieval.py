"""Tests for hybrid BM25 + embedding raw-span retrieval with hard bitemporal cutoffs."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from deepr.experts.beliefs import Belief, BeliefStore
from deepr.experts.bitemporal_retrieval import (
    BITEMPORAL_RETRIEVAL_KIND,
    BITEMPORAL_RETRIEVAL_SCHEMA_VERSION,
    TemporalSpan,
    chunk_verified_text,
    filter_bitemporal_spans,
    hybrid_rank_bitemporal_spans,
    retrieve_bitemporal_spans,
)
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.profile import ExpertProfile, ExpertStore


def _snapshot_tree(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file() and not path.name.endswith(".lock")
    }


def test_mixed_date_cutoff_blocks_post_cutoff_and_missing_observation_spans() -> None:
    pre = TemporalSpan(
        span_id="pre_1",
        sha256="a" * 64,
        origin_key="https://spec.example.org/v1",
        title="January Quorum Spec",
        text="Cluster quorum size was fixed at three replicas in January release notes.",
        span_start=0,
        span_end=72,
        observed_at=datetime(2026, 1, 15, tzinfo=UTC),
        valid_from=datetime(2026, 1, 15, tzinfo=UTC),
        embedding=(0.7, 0.7),
    )
    post = TemporalSpan(
        span_id="post_1",
        sha256="b" * 64,
        origin_key="https://spec.example.org/v2",
        title="March Quorum Hotfix",
        text="Secret leaked March change: quorum hotfix raised size to five replicas!",
        span_start=0,
        span_end=71,
        observed_at=datetime(2026, 3, 1, tzinfo=UTC),
        valid_from=datetime(2026, 3, 1, tzinfo=UTC),
        embedding=(1.0, 0.0),  # Perfect cosine similarity with query_embedding below
    )
    undated = TemporalSpan(
        span_id="undated_1",
        sha256="c" * 64,
        origin_key="https://legacy.example.org/undated",
        title="Undated Memo",
        text="Quorum hotfix raised size in undated legacy file.",
        span_start=0,
        span_end=50,
        observed_at=None,
        embedding=(1.0, 0.0),
    )

    result = hybrid_rank_bitemporal_spans(
        "quorum hotfix size five replicas",
        [pre, post, undated],
        as_of="2026-02-01T00:00:00+00:00",
        query_embedding=(1.0, 0.0),
    )

    assert result["schema_version"] == BITEMPORAL_RETRIEVAL_SCHEMA_VERSION
    assert result["kind"] == BITEMPORAL_RETRIEVAL_KIND
    assert result["contract"] == {
        "read_only": True,
        "writes_canonical_state": False,
        "semantic_verdict": False,
        "cost_usd": 0.0,
    }
    assert result["excluded_post_cutoff_count"] == 2
    assert result["eligible_span_count"] == 1
    assert [hit["span_id"] for hit in result["hits"]] == ["pre_1"]
    assert all("March" not in hit["text"] and "undated" not in hit["text"].lower() for hit in result["hits"])


def test_half_open_validity_interval_boundaries() -> None:
    spans = [
        TemporalSpan(
            span_id="s1",
            sha256="1" * 64,
            origin_key="https://a.example.org",
            title="Window",
            text="Temporary override interval.",
            span_start=0,
            span_end=28,
            observed_at=datetime(2026, 1, 1, tzinfo=UTC),
            valid_from=datetime(2026, 1, 10, tzinfo=UTC),
            valid_until=datetime(2026, 2, 1, tzinfo=UTC),
        )
    ]

    before, _, ex_before = filter_bitemporal_spans(spans, valid_at="2026-01-09T23:59:59+00:00")
    assert before == [] and ex_before == 1

    at_start, _, ex_start = filter_bitemporal_spans(spans, valid_at="2026-01-10T00:00:00+00:00")
    assert len(at_start) == 1 and ex_start == 0

    at_end, _, ex_end = filter_bitemporal_spans(spans, valid_at="2026-02-01T00:00:00+00:00")
    assert at_end == [] and ex_end == 1


def test_rrf_fuses_bm25_and_dense_and_validates_inputs() -> None:
    # span_both has moderate BM25 AND highest dense similarity; span_lex has higher BM25 only.
    span_lex = TemporalSpan(
        span_id="lex_only",
        sha256="d" * 64,
        origin_key="https://lex.example.org",
        title="Bitemporal index",
        text="bitemporal index index index without dense match",
        span_start=0,
        span_end=48,
        observed_at=datetime(2026, 1, 5, tzinfo=UTC),
        embedding=(0.0, 1.0),
    )
    span_both = TemporalSpan(
        span_id="both",
        sha256="e" * 64,
        origin_key="https://both.example.org",
        title="Dual consensus",
        text="bitemporal dual evidence with semantic alignment",
        span_start=0,
        span_end=48,
        observed_at=datetime(2026, 1, 5, tzinfo=UTC),
        embedding=(1.0, 0.0),
    )

    out = hybrid_rank_bitemporal_spans(
        "bitemporal",
        [span_lex, span_both],
        as_of="2026-02-01T00:00:00+00:00",
        query_embedding=(1.0, 0.0),
    )
    assert out["dense_enabled"] is True
    assert out["hits"][0]["span_id"] == "both"
    assert out["hits"][0]["dense_rank"] == 1
    assert out["hits"][0]["bm25_rank"] == 2
    assert out["hits"][0]["rrf_score"] > out["hits"][1]["rrf_score"]

    with pytest.raises(ValueError, match="finite"):
        hybrid_rank_bitemporal_spans("q", [span_both], query_embedding=(float("nan"), 0.0))

    span_no_vec = TemporalSpan(
        span_id="no_vec",
        sha256="f" * 64,
        origin_key="https://novec.example.org",
        title="No inline vector",
        text="bitemporal vector validation",
        span_start=0,
        span_end=28,
        observed_at=datetime(2026, 1, 5, tzinfo=UTC),
    )
    with pytest.raises(ValueError, match="finite"):
        hybrid_rank_bitemporal_spans(
            "q",
            [span_no_vec],
            query_embedding=(1.0, 0.0),
            span_embeddings={"no_vec": (float("inf"), 0.0, 0.0)},
        )

    with pytest.raises(ValueError, match="ISO 8601"):
        hybrid_rank_bitemporal_spans("q", [span_both], as_of="not-a-date")

    assert chunk_verified_text("Alpha beta.\n\nGamma delta epsilon zeta.", max_chars=20, overlap_chars=4)


def test_retrieve_bitemporal_spans_supersession_time_travel_and_readonly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    experts_root = tmp_path / "experts"
    experts_root.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(experts_root))

    store = ExpertStore()
    store.save(ExpertProfile(name="TemporalAtlas", domain="Database releases", vector_store_id="vs_ta"))
    exp_dir = canonical_expert_dir("TemporalAtlas")

    corpus = CorpusStore("TemporalAtlas", storage_dir=exp_dir / "corpus")
    v1, _ = corpus.add(
        "Release 1.0 enables synchronous checkpoint flush on every commit.\n",
        origin_key="https://db.example.org/changelog",
        url="https://db.example.org/changelog",
        trust_class="primary",
        fetched_at="2026-01-10T00:00:00+00:00",
    )
    v2, _ = corpus.add(
        "Release 2.0 enables batched asynchronous checkpoint flush after recovery fixes.\n",
        origin_key="https://db.example.org/changelog",
        url="https://db.example.org/changelog",
        trust_class="primary",
        fetched_at="2026-03-01T00:00:00+00:00",
    )
    corpus.supersede(v1.sha256, v2.sha256)
    # Deterministic supersession timestamp strictly between Jan 10 and Mar 1.
    corpus.entries[v1.sha256].superseded_at = "2026-02-15T00:00:00+00:00"
    corpus._save()

    # Record the belief before the February cutoff, independent of the wall clock.
    class JanuaryClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 1, 11, tzinfo=tz)

    monkeypatch.setattr("deepr.experts.beliefs.datetime", JanuaryClock)
    belief_store = BeliefStore("TemporalAtlas", storage_dir=exp_dir / "beliefs")
    belief_store.add_belief(
        Belief(
            id="b_flush",
            claim="Checkpoint flush semantics evolved across DB releases.",
            confidence=0.9,
            domain="db",
            evidence_refs=[v1.sha256],
            trust_class="primary",
        ),
        check_conflicts=False,
        dedup=False,
    )

    before = _snapshot_tree(exp_dir)

    early = retrieve_bitemporal_spans(
        "TemporalAtlas",
        "checkpoint flush",
        as_of="2026-02-01T00:00:00+00:00",
        base_path=experts_root,
    )
    assert [hit["sha256"] for hit in early["hits"]] == [v1.sha256]
    assert early["hits"][0]["belief_ids"] == ["b_flush"]
    assert early["hits"][0]["valid_until"] is None
    after_notice = retrieve_bitemporal_spans(
        "TemporalAtlas",
        "checkpoint flush",
        as_of="2026-02-15T00:00:00+00:00",
        valid_at="2026-02-01T00:00:00+00:00",
        base_path=experts_root,
    )
    assert after_notice["hits"][0]["sha256"] == v1.sha256
    assert after_notice["hits"][0]["valid_until"] == "2026-02-15T00:00:00+00:00"
    assert "synchronous" in early["hits"][0]["text"]

    late = retrieve_bitemporal_spans(
        "TemporalAtlas",
        "checkpoint flush",
        as_of="2026-03-15T00:00:00+00:00",
        base_path=experts_root,
    )
    assert [hit["sha256"] for hit in late["hits"]] == [v2.sha256]
    assert "batched asynchronous" in late["hits"][0]["text"]
    assert late["hits"][0]["belief_ids"] == []

    assert _snapshot_tree(exp_dir) == before

    with pytest.raises(FileNotFoundError, match="MissingExpert"):
        retrieve_bitemporal_spans("MissingExpert", "query", base_path=experts_root)


def test_cutoff_isolates_belief_links_across_correction_and_archive(tmp_path, monkeypatch):
    from datetime import timedelta

    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(tmp_path))
    name = "LinkHistory"
    ExpertStore().save(ExpertProfile(name=name, domain="Synthetic releases", vector_store_id="local-only:test"))
    directory = canonical_expert_dir(name)
    corpus = CorpusStore(name, storage_dir=directory / "corpus")

    def retain(title, url):
        entry, _ = corpus.add(
            f"Release evidence for {title}.", origin_key=url, url=url, fetched_at="2001-01-01T00:00:00Z"
        )
        return entry.sha256

    url = "https://example.org/editions"
    first = retain("first", url)
    second = retain("second", url)
    separate = retain("alternative", "https://example.org/other")
    store = BeliefStore(name, storage_dir=directory / "beliefs")

    def add(bid, ref):
        _, event = store.add_belief(
            Belief(id=bid, claim=bid, confidence=0.6, evidence_refs=[ref]), check_conflicts=False, dedup=False
        )
        assert event is not None
        return event.timestamp

    created = add("initial", "corpus:" + first)
    later = add("later", "sha256:" + second)
    change = store.revise_belief("initial", "Changed finding", 0.5, "Correction", evidence=separate)
    assert change is not None
    store.archive_belief("initial", reason="Retired")
    archived = list(store.iter_events())[-1]
    assert archived.change_type == "archived"
    add("ambiguous_url", url)
    add("exact_location", "https://example.org/other")
    before = _snapshot_tree(directory)

    def linked(cutoff=None):
        result = retrieve_bitemporal_spans(name, "release evidence", as_of=cutoff, base_path=tmp_path)
        return {hit["sha256"]: hit["belief_ids"] for hit in result["hits"]}

    assert linked(created - timedelta(microseconds=1)) == {first: [], second: [], separate: []}
    assert linked(created) == {first: ["initial"], second: [], separate: []}
    assert linked(later) == {first: ["initial"], second: ["later"], separate: []}
    assert linked(change.timestamp) == {first: [], second: ["later"], separate: ["initial"]}
    assert linked(archived.timestamp) == {first: [], second: ["later"], separate: []}
    assert linked() == {first: [], second: ["later"], separate: ["exact_location"]}
    assert before == _snapshot_tree(directory)


def test_later_edition_does_not_erase_historical_location_link(tmp_path, monkeypatch):
    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(tmp_path))
    name = "Archive"
    ExpertStore().save(ExpertProfile(name=name, domain="Editions", vector_store_id="local-only:test"))
    directory = canonical_expert_dir(name)
    corpus = CorpusStore(name, storage_dir=directory / "corpus")
    url = "https://example.org/paper"
    first, _ = corpus.add("Paper one", origin_key=url, fetched_at="2000-01-01")
    store = BeliefStore(name, storage_dir=directory / "beliefs")
    _, event = store.add_belief(Belief(id="by_url", claim="Original", confidence=0.8, evidence_refs=[url]))
    assert event is not None

    def query():
        return retrieve_bitemporal_spans(name, "paper", as_of=event.timestamp, base_path=tmp_path)["hits"]

    early = query()
    assert early[0]["sha256"] == first.sha256
    assert early[0]["belief_ids"] == ["by_url"]
    corpus.add("Paper two", origin_key=url, fetched_at="2200-01-01")
    assert query() == early


def test_unicode_bm25_uses_same_keys_for_query_body_and_metadata_before_cutoff() -> None:
    observed = datetime(2026, 1, 1, tzinfo=UTC)
    cutoff = datetime(2026, 2, 1, tzinfo=UTC)
    future = datetime(2026, 3, 1, tzinfo=UTC)
    cases = [
        ("ΛΌΓΟΣ", "λο\u0301γος", "λογος", ""),
        ("STRASSE", "Straße", "street", ""),
        ("ČOVEK", "čovek", "човек", ""),
        ("ΔΟΚΙΜΉ", "unrelated body", "δοκιμη", "δοκιμή"),
    ]
    for query, body, unrelated, title in cases:
        original = "Intro. " + body
        offset = original.index(body)
        spans = [
            TemporalSpan("match", "a" * 64, "fixture:a", title, body, offset, len(original), observed),
            TemporalSpan("unrelated", "b" * 64, "fixture:b", "", unrelated, 0, len(unrelated), observed),
            TemporalSpan("future", "c" * 64, "fixture:c", title, body, 0, len(body), future),
            TemporalSpan("unknown", "d" * 64, "fixture:d", title, body, 0, len(body), None),
        ]
        result = hybrid_rank_bitemporal_spans(query, spans, as_of=cutoff)
        assert result["excluded_post_cutoff_count"] == 2
        assert result["eligible_span_count"] == 2
        assert [hit["span_id"] for hit in result["hits"]] == ["match"]
        hit = result["hits"][0]
        assert hit["bm25_score"] > 0
        assert hit["text"] == original[hit["span_start"] : hit["span_end"]]
        assert hit["sha256"] == "a" * 64
