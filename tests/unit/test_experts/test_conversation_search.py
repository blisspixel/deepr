"""Past turns are found by their words and returned as recorded."""

from __future__ import annotations

import asyncio
import json

import pytest
from click.testing import CliRunner

from deepr.experts.conversation_search import MAX_FILES, query_terms, search_conversations


def _save(folder, session_id, started_at, messages):
    folder.mkdir(parents=True, exist_ok=True)
    data = {"session_id": session_id, "expert_name": "Water", "started_at": started_at, "messages": messages}
    (folder / f"{session_id}.json").write_text(json.dumps(data), encoding="utf-8")


@pytest.fixture
def folder(tmp_path):
    root = tmp_path / "conversations"
    _save(
        root,
        "20261201_090000_aaaa",
        "2026-12-01T09:00:00+00:00",
        [
            {
                "role": "user",
                "content": "What can the Calder Reach intertie supply?",
                "timestamp": "2026-12-01T09:00:05",
            },
            {"role": "assistant", "content": "The intertie can supply 12 megalitres per day."},
        ],
    )
    _save(
        root,
        "20261210_140000_bbbb",
        "2026-12-10T14:00:00+00:00",
        [
            {"role": "user", "content": "How often are the filters backwashed?"},
            {
                "role": "assistant",
                "content": [{"type": "text", "text": "Intertie supply was 12 ML/d; filters every 48 h."}],
            },
        ],
    )
    return root


def test_query_terms_are_distinct_lowercase_words():
    assert query_terms("Intertie  SUPPLY intertie, supply!") == ["intertie", "supply"]
    assert query_terms("  ...  ") == []


def test_every_word_must_appear_and_newest_session_comes_first(folder):
    result = search_conversations(folder, "intertie supply")

    assert [(hit.session_id, hit.turn) for hit in result.hits] == [
        ("20261210_140000_bbbb", 1),
        ("20261201_090000_aaaa", 0),
        ("20261201_090000_aaaa", 1),
    ]
    assert result.total_hits == 3 and result.files_scanned == 2
    first = result.hits[2]
    assert first.role == "assistant" and "12 megalitres" in first.snippet
    assert result.hits[1].timestamp == "2026-12-01T09:00:05"


def test_a_word_missing_from_a_turn_excludes_it(folder):
    assert search_conversations(folder, "intertie backwashed").hits == []
    assert [hit.turn for hit in search_conversations(folder, "backwashed").hits] == [0]


def test_limit_bounds_hits_but_total_counts_all(folder):
    result = search_conversations(folder, "intertie", limit=1)
    assert len(result.hits) == 1 and result.total_hits == 3


def test_unreadable_files_are_counted_not_repaired(folder):
    broken = folder / "20261215_000000_cccc.json"
    broken.write_text("{not json", encoding="utf-8")
    (folder / "20261216_000000_dddd.json").write_text(json.dumps({"messages": "no"}), encoding="utf-8")

    result = search_conversations(folder, "intertie")

    assert result.files_skipped == 2 and result.files_scanned == 2
    assert broken.read_text(encoding="utf-8") == "{not json"


def test_a_missing_folder_or_empty_query_finds_nothing(tmp_path, folder):
    assert search_conversations(tmp_path / "absent", "intertie").to_dict()["total_hits"] == 0
    assert search_conversations(folder, "   ").files_scanned == 0


def test_the_file_cap_is_reported(tmp_path, monkeypatch):
    import deepr.experts.conversation_search as module

    root = tmp_path / "conversations"
    for index in range(3):
        _save(root, f"2026120{index}_000000_eeee", f"2026-12-0{index + 1}", [{"role": "user", "content": "intertie"}])
    monkeypatch.setattr(module, "MAX_FILES", 2)

    result = module.search_conversations(root, "intertie")

    assert result.files_scanned == 2 and result.files_over_cap == 1
    assert MAX_FILES == 2000


def test_the_payload_says_what_matching_means(folder):
    payload = search_conversations(folder, "intertie").to_dict()
    assert payload["schema_version"] == "deepr-conversation-search-v1"
    assert "lexical" in payload["matching"] and payload["cost_usd"] == 0.0


@pytest.fixture
def expert_store(tmp_path, monkeypatch, folder):
    from deepr.experts.profile import ExpertProfile, ExpertStore

    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(tmp_path / "experts"))
    store = ExpertStore()
    store.save(ExpertProfile(name="Water", vector_store_id="local", provider="local", model="fixture"))
    target = store.get_conversations_dir("Water")
    target.mkdir(parents=True, exist_ok=True)
    for path in folder.glob("*.json"):
        (target / path.name).write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    return store


def test_cli_prints_turns_and_json(expert_store):
    from deepr.cli.main import cli

    runner = CliRunner()
    plain = runner.invoke(cli, ["expert", "search-conversations", "Water", "intertie supply"])
    as_json = runner.invoke(cli, ["expert", "search-conversations", "Water", "intertie", "--json", "--limit", "1"])
    missing = runner.invoke(cli, ["expert", "search-conversations", "Nobody", "intertie"])

    assert plain.exit_code == 0, plain.output
    assert "20261210_140000_bbbb" in plain.output and "Matching turns" in plain.output
    payload = json.loads(as_json.output)
    assert payload["expert_name"] == "Water" and len(payload["hits"]) == 1 and payload["total_hits"] == 3
    assert missing.exit_code == 2


def test_mcp_tool_returns_turns_and_validates_input(expert_store):
    from deepr.mcp.expert_knowledge_tools import search_expert_conversations

    found = asyncio.run(search_expert_conversations(expert_store, expert_name="Water", query="backwashed"))
    assert [hit["turn"] for hit in found["hits"]] == [0]

    for kwargs in (
        {"expert_name": "", "query": "x"},
        {"expert_name": "Water", "query": ""},
        {"expert_name": "Water", "query": "x", "limit": 0},
        {"expert_name": "Water", "query": "x", "limit": "many"},
        {"expert_name": "Water", "query": "x" * 501},
    ):
        assert asyncio.run(search_expert_conversations(expert_store, **kwargs))["category"] == "validation"
    absent = asyncio.run(search_expert_conversations(expert_store, expert_name="Nobody", query="x"))
    assert absent["error_code"] == "EXPERT_NOT_FOUND"
