"""Unicode lexical retrieval preserves the original retained source and excerpt coordinates."""

from __future__ import annotations

import random
import re
import unicodedata
from pathlib import Path

import pytest

from deepr.experts.corpus_store import CorpusStore
from deepr.experts.local_corpus_tools import _iter_terms, _query_terms, read_retained_source, search_retained_corpus
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.profile import ExpertProfile, ExpertStore


def test_retained_unicode_lexical_search(tmp_path: Path) -> None:
    experts_dir = tmp_path / "experts"
    store = ExpertStore(str(experts_dir), create=True)
    profile = ExpertProfile(
        name="Unicode Fixture", description="Synthetic lexical controls", domain="language", vector_store_id=""
    )
    store.save(profile)
    corpus = CorpusStore(profile.name, storage_dir=canonical_expert_dir(profile.name, experts_dir) / "corpus")
    docs = [
        ("", "noise " * 180 + "λόγος ἄνθρωπος ἄνθρωπος τέλος"),
        ("", "noise " * 180 + "λογος ανθρωπος unrelated"),
        ("", "noise " * 180 + "Überprüfung Straße"),
        ("", "noise " * 180 + "berpr fung strasse"),
        ("", "noise " * 180 + "ЧОВЕК ћирилица Београд"),
        ("", "noise " * 180 + "čovek žar čovečanstvo"),
        ("", "noise " * 180 + "virtūs mēns"),
        ("", "noise " * 180 + "virtus mens"),
        ("", "İ " * 300 + "quorum exact evidence" + " filler" * 150),
        ("Metadaten Δοκιμή", "unrelated source content"),
        ("", "λόγος tampered alternate"),
        ("", "λόγος inactive alternate"),
    ]
    entries = [
        corpus.add(body, title=title, origin_key=f"fixture:{i}", trust_class="primary")[0]
        for i, (title, body) in enumerate(docs)
    ]
    corpus._source_path(entries[10].sha256).write_text("tampered", encoding="utf-8")
    assert corpus.replace_active(entries[11].sha256, entries[0].sha256)
    cases = [
        ("ἄνθρωπος", [0]),
        (unicodedata.normalize("NFD", "ἄνθρωπος"), [0]),
        ("ανθρωπος", [1]),
        ("ΛΌΓΟΣ", [0]),
        ("ÜBERPRÜFUNG", [2]),
        ("STRASSE", [2, 3]),
        ("ћирилица", [4]),
        ("ČOVEK", [5]),
        ("virtūs", [6]),
        (unicodedata.normalize("NFD", "virtūs"), [6]),
        ("virtus", [7]),
        ("Überprüfung ћирилица", [2, 4]),
        ("δοκιμή", [9]),
        ("ἀνύπαρκτο", []),
        ("quorum", [8]),
    ]
    for query, expected in cases:
        result = search_retained_corpus(profile.name, query, max_results=8, base_path=experts_dir)
        assert result["ok"] is True
        assert {hit["sha256"] for hit in result["hits"]} == {entries[i].sha256 for i in expected}
        assert all(hit["trust_class"] == "primary" for hit in result["hits"])
        if query == "quorum":
            assert "quorum exact evidence" in result["hits"][0]["snippet"]
        if query == unicodedata.normalize("NFD", "ἄνθρωπος"):
            assert "ἄνθρωπος" in result["hits"][0]["snippet"]
    # Matching normalization never changes the stored edition/content key or reading offsets.
    original = docs[0][1]
    offset = original.index("ἄνθρωπος")
    result = read_retained_source(profile.name, entries[0].sha256, max_chars=8, offset=offset, base_path=experts_dir)
    assert result["ok"] is True
    assert result["content"] == original[offset : offset + 8]
    assert result["sha256"] == entries[0].sha256
    assert corpus.read_verified(entries[0].sha256) == original


def test_ascii_tokens_and_original_unicode_spans() -> None:
    old = re.compile(r"[a-z0-9][a-z0-9_-]{1,}")
    rng = random.Random(97)
    alphabet = "ABCdef_g-012 !,/.\t"
    for _ in range(400):
        text = "".join(rng.choice(alphabet) for _ in range(rng.randrange(0, 150)))
        expected = [(m.start(), m.end(), m.group(0)) for m in old.finditer(text.lower())]
        assert list(_iter_terms(text)) == expected

    sample = "İ " * 20 + unicodedata.normalize("NFD", "ἄνθρωπος") + " Straße"
    for start, end, key in _iter_terms(sample):
        assert key == unicodedata.normalize("NFC", unicodedata.normalize("NFC", sample[start:end]).casefold())
    assert _query_terms("ἄνθρωπος ανθρωπος") == ["ἄνθρωποσ", "ανθρωποσ"]
    # No implicit transliteration or accent stripping.
    assert _query_terms("čovek човек") == ["čovek", "човек"]


def _script_fixture(tmp_path: Path) -> tuple[Path, CorpusStore]:
    experts_dir = tmp_path / "experts"
    store = ExpertStore(str(experts_dir), create=True)
    profile = ExpertProfile(
        name="Script Fixture", description="Synthetic lexical controls", domain="language", vector_store_id=""
    )
    store.save(profile)
    corpus = CorpusStore(profile.name, storage_dir=canonical_expert_dir(profile.name, experts_dir) / "corpus")
    return experts_dir, corpus


@pytest.mark.parametrize(
    ("query", "content"),
    [
        ("素数", "素数を調べる"),
        ("素数", "素数有无穷多个"),
        ("水", "海水魚"),
        ("𠀀", "甲𠀀乙"),
        ("ภาษา", "ภาษาไทย"),
        ("ปลา", "แมวกินปลาอยู่ในสวน"),
        ("AI", "AI研究"),
        ("研究", "AI研究"),
        ("AI", "한국AI"),
        ("क्\u200dष", "क्\u200dष"),
    ],
)
def test_search_script_candidates_preserve_source_identity(tmp_path: Path, query: str, content: str) -> None:
    experts_dir, corpus = _script_fixture(tmp_path)
    entry, _ = corpus.add(
        "前" * 400 + content,
        origin_key="url:https://example.com/original",
        title="Original",
    )
    found = search_retained_corpus("Script Fixture", query, base_path=experts_dir)
    assert [hit["sha256"] for hit in found["hits"]] == [entry.sha256]
    assert query in found["hits"][0]["snippet"]
    original = read_retained_source("Script Fixture", entry.sha256, offset=400, base_path=experts_dir)
    assert original["content"] == content


@pytest.mark.parametrize(
    ("query", "content"),
    [
        ("素数", "素 数"),
        ("水", "水\ufe0f"),
        ("水", "水\u200d火"),
        ("水", "火\u200d水"),
        ("水", "水\u200c火"),
        ("水", "火\u200c水"),
        ("水", "火\u200d\ufe0f水"),
        ("研究", "研究\u200d者"),
        ("研究", "者\u200c研究"),
        ("ภาษา", "ภาษา\u200dไทย"),
        ("ภาษา", "ไทย\u200cภาษา"),
        ("ปลา", "แมวกินป่าอยู่ในสวน"),
        ("AI", "rain"),
        ("한국", "한국어"),
        ("cafe", "café"),
        ("العلم", "العِلْم"),
        ("nauka", "наука"),
        ("क्", "क्\u200dष"),
        ("क्\u200cष", "क्\u200dष"),
    ],
)
def test_search_script_candidates_do_not_invent_lexical_equivalence(tmp_path: Path, query: str, content: str) -> None:
    experts_dir, corpus = _script_fixture(tmp_path)
    corpus.add(content, origin_key="url:https://example.com/original", title="Original")
    found = search_retained_corpus("Script Fixture", query, base_path=experts_dir)
    assert found["hits"] == []
