"""Acquisition: the expert fetches for itself, and a refresh is not a new source.

This module had no tests at all, which is how a refresh came to create a
duplicate corpus entry every time. Nothing downstream could tell the difference
between one page fetched seven times and seven independent sources, so every
corroboration count inflated with the refresh cadence.
"""

from types import SimpleNamespace

import pytest

from deepr.experts.corpus_acquire import _as_source_text, acquire_sources
from deepr.experts.corpus_store import CorpusStore, content_hash

_BODY = "Retained pages must clear the nav-shell guard, so fixture bodies are realistic rather than a few words. " * 4


def _page(text=_BODY, title="A Title"):
    """A fetched page. Bodies must exceed the minimum-useful-length guard."""
    return SimpleNamespace(text=text, title=title, status_code=200)


def _fetcher(pages):
    """Serve canned pages by URL, recording what was asked for."""
    calls = []

    async def fetch(url):
        calls.append(url)
        page = pages.get(url)
        if isinstance(page, Exception):
            raise page
        return page

    fetch.calls = calls
    return fetch


@pytest.fixture
def store(tmp_path):
    return CorpusStore("Acquire Expert", storage_dir=tmp_path / "corpus")


class TestSourceIdentity:
    def test_retained_text_is_stable_across_fetches(self):
        """Nothing that varies between two fetches may enter the hashed body."""
        first = _as_source_text(_page(), "https://ex.com/a")
        second = _as_source_text(_page(), "https://ex.com/a")
        assert content_hash(first) == content_hash(second)

    def test_the_retrieval_date_is_not_part_of_the_content(self):
        """A date in the body made every refresh a brand new source."""
        text = _as_source_text(_page(), "https://ex.com/a")
        assert "fetched_at" not in text

    def test_different_bodies_stay_different_sources(self):
        a = _as_source_text(_page(_BODY + " one"), "https://ex.com/a")
        b = _as_source_text(_page(_BODY + " two"), "https://ex.com/a")
        assert content_hash(a) != content_hash(b)


class TestRefresh:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("status", [None, "200", True, 304, 302, 503])
    async def test_unknown_or_non_success_status_does_not_abort_other_sources(self, store, status):
        first = SimpleNamespace(text=_BODY, status_code=status)
        result = await acquire_sources(
            expert_name="E",
            urls=["https://ex.com/bad", "https://ex.com/good"],
            corpus=store,
            fetch_page=_fetcher({"https://ex.com/bad": first, "https://ex.com/good": _page()}),
        )
        assert result.sources[0].status == "fetch_failed"
        assert result.sources[0].observed_at
        assert result.sources[1].status == "retained"
        assert len(store.active_entries()) == 1

    @pytest.mark.asyncio
    async def test_refetching_an_unchanged_page_adds_no_source(self, store):
        pages = {"https://ex.com/a": _page()}

        await acquire_sources(expert_name="E", urls=list(pages), corpus=store, fetch_page=_fetcher(pages))
        after_first = len(store.active_entries())
        result = await acquire_sources(expert_name="E", urls=list(pages), corpus=store, fetch_page=_fetcher(pages))

        assert after_first == 1
        assert len(store.active_entries()) == 1
        assert result.exit_code == 0

    @pytest.mark.asyncio
    async def test_a_changed_page_is_retained_as_a_new_revision(self, store):
        url = "https://ex.com/a"
        await acquire_sources(
            expert_name="E", urls=[url], corpus=store, fetch_page=_fetcher({url: _page(_BODY + " first revision")})
        )
        await acquire_sources(
            expert_name="E", urls=[url], corpus=store, fetch_page=_fetcher({url: _page(_BODY + " second revision")})
        )

        assert len(store.entries) == 2

    @pytest.mark.asyncio
    async def test_one_origin_for_every_page_from_a_publisher(self, store):
        """Counting each page as its own origin would read as broad corroboration."""
        pages = {
            "https://ex.com/a": _page(_BODY + " page a"),
            "https://ex.com/b": _page(_BODY + " page b"),
        }
        await acquire_sources(expert_name="E", urls=list(pages), corpus=store, fetch_page=_fetcher(pages))

        assert len(store.active_entries()) == 2
        assert len(store.distinct_origins()) == 1


class TestTrustClassification:
    @pytest.mark.asyncio
    async def test_unreviewed_web_acquisition_does_not_infer_first_party_trust(self, store):
        pages = {
            "https://arxiv.org/abs/fixture-a": _page(_BODY + " abstract"),
            "https://en.wikipedia.org/wiki/Fixture": _page(_BODY + " encyclopedia"),
            "https://journal.example/article": _page(_BODY + " journal"),
        }
        await acquire_sources(expert_name="E", urls=list(pages), corpus=store, fetch_page=_fetcher(pages))
        assert store.stats().trust_mix == {"tertiary": 3}
        assert store.stats().distinct_origins == 3

    @pytest.mark.asyncio
    async def test_operator_classification_is_explicit_and_refetch_does_not_relabel(self, store):
        url = "https://publisher.example/article"
        pages = {url: _page()}
        await acquire_sources(
            expert_name="E", urls=[url], corpus=store, fetch_page=_fetcher(pages), trust_class="secondary"
        )
        result = await acquire_sources(expert_name="E", urls=[url], corpus=store, fetch_page=_fetcher(pages))
        assert result.sources[0].status == "unchanged"
        assert store.stats().trust_mix == {"secondary": 1}


class TestFailureIsolation:
    @pytest.mark.asyncio
    async def test_transport_failure_text_cannot_be_retained_as_a_source(self, store):
        page = SimpleNamespace(text="Connection failed. " * 100, title="Error", status_code=0)
        result = await acquire_sources(
            expert_name="E",
            urls=["https://ex.com/bad"],
            corpus=store,
            fetch_page=_fetcher({"https://ex.com/bad": page}),
        )
        assert result.sources[0].status == "fetch_failed"
        assert result.sources[0].http_status == 0
        assert result.sources[0].observed_at
        assert not store.active_entries()

    @pytest.mark.asyncio
    async def test_redirected_source_keeps_actual_publisher_and_observation(self, store):
        page = SimpleNamespace(
            text=_BODY, title="Original reference", status_code=200, url="https://publisher.org/reference"
        )
        result = await acquire_sources(
            expert_name="E",
            urls=["https://ex.com/link"],
            corpus=store,
            fetch_page=_fetcher({"https://ex.com/link": page}),
        )
        source = result.sources[0]
        assert source.url == "https://ex.com/link"
        assert source.final_url == "https://publisher.org/reference"
        assert source.origin_key == "url:publisher.org"
        assert store.active_entries()[0].fetched_at == source.observed_at

    @pytest.mark.asyncio
    async def test_one_failed_url_does_not_abort_the_others(self, store):
        pages = {
            "https://ex.com/good": _page(),
            "https://ex.com/bad": RuntimeError("connection reset"),
        }
        result = await acquire_sources(expert_name="E", urls=list(pages), corpus=store, fetch_page=_fetcher(pages))

        assert len(store.active_entries()) == 1
        assert result.exit_code != 0

    @pytest.mark.asyncio
    async def test_every_url_failing_is_reported_as_such(self, store):
        pages = {"https://ex.com/bad": RuntimeError("connection reset")}
        result = await acquire_sources(expert_name="E", urls=list(pages), corpus=store, fetch_page=_fetcher(pages))

        assert not store.active_entries()
        assert result.exit_code == 2

    @pytest.mark.asyncio
    async def test_a_repeated_url_is_fetched_once(self, store):
        url = "https://ex.com/a"
        fetch = _fetcher({url: _page()})
        await acquire_sources(expert_name="E", urls=[url, url, url], corpus=store, fetch_page=fetch)

        assert fetch.calls == [url]
