"""Tests for incremental chunk-cached study, append-stable packing, and card pass (#453)."""

from __future__ import annotations

import json
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from click.testing import CliRunner

from deepr.cli.main import cli
from deepr.experts.card_pass import run_cross_source_card_pass
from deepr.experts.chat_backends import ExpertChatRequest
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.investigation.ollama_backend import NativeOllamaInvestigationBackend
from deepr.experts.source_card import CardClaim, SourceCard
from deepr.experts.study import run_study
from deepr.experts.study_checkpoint import StudyCheckpoint

DIGEST_A = "a" * 64
DIGEST_B = "b" * 64


def _make_big_corpus(tmp_path: Path, n_sources: int = 4) -> CorpusStore:
    store = CorpusStore("Inc Expert", storage_dir=tmp_path / "corpus")
    for idx in range(1, n_sources + 1):
        body = (f"Source {idx} states invariant rule-{idx} about durable leases and fencing.\n") * 25
        store.add(
            body,
            origin_key=f"origin-{idx:02d}",
            title=f"Doc {idx}",
            fetched_at=f"2026-12-0{idx}T00:00:00+00:00",
        )
    return store


def test_append_stable_packing_preserves_earlier_chunk_boundaries(tmp_path: Path) -> None:
    store = _make_big_corpus(tmp_path, n_sources=4)
    # Chunk size fits two ~1.6KB sources per chunk -> 2 chunks initially
    greedy_before = store.iter_study_chunks(chunk_chars=3_600, packing="sorted_greedy")
    stable_before = store.iter_study_chunks(chunk_chars=3_600, packing="append_stable")
    assert len(greedy_before) == 2
    assert len(stable_before) == 2

    # Add an early-alphabetical origin AFTER initial entries
    store.add(
        "Alpha override text updating downstream invariants.\n" * 25,
        origin_key="alpha-00",
        title="Alpha Addition",
        fetched_at="2026-12-20T00:00:00+00:00",
    )

    greedy_after = store.iter_study_chunks(chunk_chars=3_600, packing="sorted_greedy")
    stable_after = store.iter_study_chunks(chunk_chars=3_600, packing="append_stable")

    # Greedy shifted chunk 1 completely because alpha-00 sorted first
    assert greedy_after[0][0][0].origin_key == "alpha-00"
    assert [e.sha256 for e, _ in greedy_after[0]] != [e.sha256 for e, _ in greedy_before[0]]

    # Append-stable kept chunks 1 and 2 identical and isolated the new source at the tail
    assert [e.sha256 for e, _ in stable_after[0]] == [e.sha256 for e, _ in stable_before[0]]
    assert [e.sha256 for e, _ in stable_after[1]] == [e.sha256 for e, _ in stable_before[1]]
    assert stable_after[2][0][0].origin_key == "alpha-00"


def test_append_stable_replace_active_stays_in_predecessor_chunk_slot(tmp_path: Path) -> None:
    store = CorpusStore("Replace Slot Expert", storage_dir=tmp_path / "corpus")
    added = []
    for idx in range(1, 7):
        body = (f"Source {idx:02d} states fixed-length rule-{idx} about lease tokens.\n") * 25
        entry, _ = store.add(
            body,
            origin_key=f"origin-{idx:02d}",
            title=f"Doc {idx}",
            fetched_at=f"2026-12-0{idx}T00:00:00+00:00",
        )
        added.append(entry)

    before = store.iter_study_chunks(chunk_chars=3_600, packing="append_stable")
    assert len(before) == 3

    # Replace origin-03 (in chunk 2) with a same-sized entry carrying a newer timestamp.
    replacement_body = ("Source 03 REVISED states updated rule-3b about lease tokens.\n") * 25
    rep_entry, _ = store.add(
        replacement_body,
        origin_key="origin-03",
        title="Doc 3 Revised",
        fetched_at="2026-12-25T00:00:00+00:00",
    )
    assert store.replace_active(added[2].sha256, rep_entry.sha256)

    after = store.iter_study_chunks(chunk_chars=3_600, packing="append_stable")
    assert len(after) == 3
    assert [e.sha256 for e, _ in after[0]] == [e.sha256 for e, _ in before[0]]
    assert [e.sha256 for e, _ in after[2]] == [e.sha256 for e, _ in before[2]]
    assert [e.sha256 for e, _ in after[1]] == [rep_entry.sha256, added[3].sha256]


@pytest.mark.asyncio
async def test_per_chunk_incremental_cache_reuses_unchanged_and_preserves_finding_ids(tmp_path: Path) -> None:
    store = _make_big_corpus(tmp_path, n_sources=4)
    cache_dir = tmp_path / "chunk_cache"
    calls: list[str] = []

    async def _complete(prompt: str) -> str:
        calls.append(prompt)
        for line in prompt.splitlines():
            if "invariant rule-" in line:
                return json.dumps(
                    {
                        "fail_patterns": [
                            {
                                "name": f"Rule from {line[:25]}",
                                "anchors": [line[:80]],
                            }
                        ]
                    }
                )
        return json.dumps({"fail_patterns": []})

    cp1 = StudyCheckpoint(tmp_path / "run1", cache_dir=cache_dir, model_contract={"digest": DIGEST_A})
    r1 = await run_study(
        expert_name="Inc Expert",
        corpus=store,
        completion=_complete,
        lens_keys=["failure"],
        chunk_chars=3_600,
        packing="append_stable",
        chunk_checkpoint=cp1,
    )
    assert r1.outcomes[0].chunks_total == 2
    assert r1.outcomes[0].chunks_reused == 0
    assert r1.outcomes[0].chunks_read == 2
    assert len(calls) == 2

    # Repeat unchanged corpus -> zero model calls and identical finding IDs
    calls.clear()
    cp2 = StudyCheckpoint(tmp_path / "run2", cache_dir=cache_dir, model_contract={"digest": DIGEST_A})
    r2 = await run_study(
        expert_name="Inc Expert",
        corpus=store,
        completion=_complete,
        lens_keys=["failure"],
        chunk_chars=3_600,
        packing="append_stable",
        chunk_checkpoint=cp2,
    )
    assert len(calls) == 0
    assert r2.outcomes[0].chunks_reused == 2
    assert r2.outcomes[0].chunks_read == 0
    assert [f.finding_id for f in r2.findings] == [f.finding_id for f in r1.findings]

    # Add a new early-sorting source -> append-stable reuses both prior chunks, reads only 1 new chunk
    store.add(
        ("Source alpha invariant rule-99 introduces new fence.\n") * 25,
        origin_key="alpha-00",
        title="Alpha 99",
    )
    calls.clear()
    cp3 = StudyCheckpoint(tmp_path / "run3", cache_dir=cache_dir, model_contract={"digest": DIGEST_A})
    r3 = await run_study(
        expert_name="Inc Expert",
        corpus=store,
        completion=_complete,
        lens_keys=["failure"],
        chunk_chars=3_600,
        packing="append_stable",
        chunk_checkpoint=cp3,
    )
    assert r3.outcomes[0].chunks_total == 3
    assert r3.outcomes[0].chunks_reused == 2
    assert r3.outcomes[0].chunks_read == 1
    assert len(calls) == 1

    # Changed model digest or reuse_incremental=False invalidates cache reuse
    calls.clear()
    cp4 = StudyCheckpoint(tmp_path / "run4", cache_dir=cache_dir, model_contract={"digest": DIGEST_B})
    r4 = await run_study(
        expert_name="Inc Expert",
        corpus=store,
        completion=_complete,
        lens_keys=["failure"],
        chunk_chars=3_600,
        packing="append_stable",
        chunk_checkpoint=cp4,
    )
    assert r4.outcomes[0].chunks_reused == 0
    assert r4.outcomes[0].chunks_read == 3
    assert len(calls) == 3

    calls.clear()
    cp5 = StudyCheckpoint(
        tmp_path / "run5",
        cache_dir=cache_dir,
        model_contract={"digest": DIGEST_A},
        reuse_incremental=False,
    )
    r5 = await run_study(
        expert_name="Inc Expert",
        corpus=store,
        completion=_complete,
        lens_keys=["failure"],
        chunk_chars=3_600,
        packing="append_stable",
        chunk_checkpoint=cp5,
    )
    assert r5.outcomes[0].chunks_reused == 0
    assert r5.outcomes[0].chunks_read == 3


@pytest.mark.asyncio
async def test_cross_source_card_pass_grounds_against_retained_bytes(tmp_path: Path) -> None:
    store = CorpusStore("Card Cross", storage_dir=tmp_path / "corpus")
    e1, _ = store.add("Source A recommends 200ms base backoff with jitter.", origin_key="url:a.example", title="Doc A")
    e2, _ = store.add(
        "Source B requires a 500ms floor so circuit breakers trip promptly.", origin_key="url:b.example", title="Doc B"
    )
    cards = [
        SourceCard(
            sha256=e1.sha256,
            origin_key=e1.origin_key,
            title=e1.title,
            what_it_is="Policy note A",
            establishes=["200ms base backoff"],
            claims=[CardClaim("Uses 200ms backoff", anchor="200ms base backoff with jitter", is_grounded=True)],
        ),
        SourceCard(
            sha256=e2.sha256,
            origin_key=e2.origin_key,
            title=e2.title,
            what_it_is="Policy note B",
            establishes=["500ms floor requirement"],
            claims=[CardClaim("Requires 500ms floor", anchor="500ms floor so circuit breakers trip", is_grounded=True)],
        ),
    ]

    async def _complete(_prompt: str) -> str:
        return json.dumps(
            {
                "tensions": [
                    {
                        "title": "Backoff floor tension between Doc A and Doc B",
                        "position_a": "200ms base",
                        "position_b": "500ms floor",
                        "anchors": [
                            "200ms base backoff with jitter",
                            "500ms floor so circuit breakers trip promptly",
                        ],
                    },
                    {
                        "title": "Ungrounded fabricated claim",
                        "anchors": ["phrase that is nowhere in any document"],
                    },
                ]
            }
        )

    outcome = await run_cross_source_card_pass(cards=cards, corpus=store, completion=_complete)
    assert outcome.lens == "contention_cards"
    assert outcome.status == "ok"
    assert len(outcome.findings) == 2
    grounded = outcome.findings[0]
    assert grounded.is_grounded
    assert set(grounded.corpus_shas) == {e1.sha256, e2.sha256}
    assert not outcome.findings[1].is_grounded

    # Single card skips cleanly
    skipped = await run_cross_source_card_pass(cards=cards[:1], corpus=store, completion=_complete)
    assert skipped.status == "skipped"


@pytest.mark.asyncio
async def test_ollama_backend_captures_cached_prompt_and_load_duration(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path / "data"))

    async def _fake_get(url: str, _timeout: float) -> dict:
        if url.endswith("/api/status"):
            return {"cloud": {"disabled": True, "source": "config"}}
        return {
            "models": [
                {
                    "name": "qwen3.8:27b",
                    "model": "qwen3.8:27b",
                    "size": 1024,
                    "digest": DIGEST_A,
                    "details": {"format": "gguf"},
                }
            ]
        }

    async def _fake_post(_url: str, _payload: dict, _timeout: float) -> dict:
        return {
            "id": "req-cached-1",
            "done_reason": "stop",
            "message": {"content": '{"ok": true}'},
            "prompt_eval_count": 320,
            "prompt_eval_cached_count": 256,
            "eval_count": 48,
            "load_duration": 4200000,
        }

    backend = NativeOllamaInvestigationBackend(
        model="qwen3.8:27b",
        base_url="http://127.0.0.1:12434",
        get_json=_fake_get,
        post_json=_fake_post,
    )
    res = await backend.complete(
        ExpertChatRequest(
            messages=[{"role": "user", "content": "hi"}],
            model="qwen3.8:27b",
            extra={"num_ctx": 4096},
        )
    )
    assert res.usage.prompt_tokens == 320
    assert res.usage.completion_tokens == 48
    assert res.usage.cached_prompt_tokens == 256
    assert res.usage.load_duration_ns == 4200000


def test_cli_study_exposes_incremental_repack_and_card_pass_flags(tmp_path: Path, monkeypatch) -> None:
    from deepr.cli.commands.semantic import expert_study as es_mod
    from deepr.experts.corpus_store import CorpusStore as RealCorpusStore
    from deepr.experts.paths import canonical_expert_dir
    from deepr.experts.profile import ExpertProfile, ExpertStore

    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(tmp_path / "experts"))
    ExpertStore(str(tmp_path / "experts")).save(
        ExpertProfile(name="CLI Inc", description="Test", vector_store_id="local", provider="local")
    )
    edir = canonical_expert_dir("CLI Inc")
    cs = RealCorpusStore("CLI Inc", storage_dir=edir / "corpus")
    cs.add("Alpha fact one about durable checkpoints and leases.", origin_key="url:one.org", title="One")
    cs.add("Beta fact two confirming fencing token monotonically increases.", origin_key="url:two.org", title="Two")

    seen_packing: list[str] = []

    async def fake_completion(prompt: str) -> str:
        if "retained source cards" in prompt:
            return json.dumps(
                {
                    "tensions": [
                        {
                            "title": "Lease vs fencing token interaction",
                            "anchors": [
                                "durable checkpoints and leases",
                                "fencing token monotonically increases",
                            ],
                        }
                    ]
                }
            )
        if "what_it_is" in prompt:
            return json.dumps(
                {
                    "what_it_is": "Source note",
                    "summary": "Facts.",
                    "establishes": ["fact"],
                    "notable": [],
                    "stops_at": "scope",
                    "claims": [{"statement": "durable", "anchor": "durable checkpoints", "hedged": False}],
                    "leans_on": [],
                }
            )
        return json.dumps(
            {
                "findings": [
                    {
                        "title": "Anchored observation",
                        "anchors": ["durable checkpoints and leases"],
                    }
                ]
            }
        )

    fake_backend = SimpleNamespace(
        completion=fake_completion,
        model="qwen3.8:27b",
        capacity_source="local:qwen3.8:27b",
        chunk_chars=14_000,
        cost_note="$0 local",
        max_output_tokens=1024,
        preflight=AsyncMock(),
        model_contract=lambda: {"digest": DIGEST_A},
    )
    real_run_study = es_mod.run_study

    async def spy_run_study(**kwargs):
        seen_packing.append(kwargs.get("packing", ""))
        return await real_run_study(**kwargs)

    monkeypatch.setattr(es_mod, "build_study_backend", lambda **_kw: fake_backend)
    monkeypatch.setattr(es_mod, "run_study", spy_run_study)
    monkeypatch.setattr(es_mod, "expert_verb_lock", lambda *_a: nullcontext(True))

    res = CliRunner().invoke(
        cli,
        ["expert", "study", "CLI Inc", "--lens", "contention", "--incremental", "--card-pass", "--keep-warm", "--json"],
    )
    assert res.exit_code == 0, res.output
    assert seen_packing == ["append_stable"]
    payload = json.loads(res.output)
    assert any(o["lens"] == "contention_cards" for o in payload["outcomes"])

    # Also validate --repack chooses sorted_greedy
    res2 = CliRunner().invoke(
        cli,
        ["expert", "study", "CLI Inc", "--lens", "contention", "--repack", "--full-restudy", "--keep-warm", "--json"],
    )
    assert res2.exit_code == 0, res2.output
    assert seen_packing[-1] == "sorted_greedy"
