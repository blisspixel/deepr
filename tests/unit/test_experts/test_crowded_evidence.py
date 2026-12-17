"""Follow stale-brief evidence through the final prompt, including ordinary reference lookup."""

import json

from deepr.evals.brief_freshness_eval import build_freshness_fixture
from deepr.experts.brief_freshness import build_freshness_receipt, evaluate_brief_freshness
from deepr.experts.briefed_perspective import build_briefed_perspective
from deepr.experts.consult_prompt import build_synthesis_packet
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.council import ExpertPerspective
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.profile import ExpertProfile, ExpertStore

QUESTION = "Are Tern retries safe by default on Windows agents?"
CORRECTION = "Tern v3 Windows agents require explicit keys before retries."
CONFLICT = "Windows agents in the Tern pilot retained automatic keys for retries."


def crowded_corpus(tmp_path, monkeypatch):
    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(tmp_path / "experts"))
    fixture = build_freshness_fixture(tmp_path / "source")
    brief, study = fixture["brief_v1"], fixture["study_v1"]
    ExpertStore().save(ExpertProfile(name=brief.expert_name, vector_store_id="local"))
    root = canonical_expert_dir(brief.expert_name)
    corpus = CorpusStore(brief.expert_name)
    original = fixture["entries"]["v1_manual"]
    text = fixture["corpus"].read(original.sha256)
    corpus.add(text, origin_key=original.origin_key, fetched_at=original.fetched_at)
    for i in range(6):
        corpus.add(
            f"Reprint {i}. {text}",
            origin_key=f"https://docs.tern.example/archive-{i}",
            fetched_at="2026-01-15T12:00:00+00:00",
        )
    brief.freshness_receipt = build_freshness_receipt(
        brief,
        study=study,
        entries=list(corpus.entries.values()),
        scope=fixture["scope"],
        generated_at="2026-01-16T00:00:00+00:00",
    ).to_dict()
    for directory, artifact in (("hold", brief), ("noticed", study)):
        (root / directory).mkdir(parents=True, exist_ok=True)
        (root / directory / "current.json").write_text(json.dumps(artifact.to_dict()), encoding="utf-8")
    return corpus, brief, study, original


def test_crowded_fallback_delivers_deep_correction_and_disagreement(tmp_path, monkeypatch):
    corpus, brief, study, old = crowded_corpus(tmp_path, monkeypatch)
    replacement, _ = corpus.add(
        "Unrelated configuration details. " * 105 + CORRECTION,
        origin_key="https://docs.tern.example/release-v3",
        fetched_at="2026-04-12T00:00:00+00:00",
    )
    corpus.supersede(old.sha256, replacement.sha256)
    corpus.add(CONFLICT, origin_key="https://docs.tern.example/pilot", fetched_at="2026-04-13T00:00:00+00:00")
    other, _ = corpus.add(
        "Tern appliance update for another product.",
        origin_key="https://other.example/appliance",
        fetched_at="2026-04-14T00:00:00+00:00",
    )
    historical = evaluate_brief_freshness(
        brief, study=study, entries=list(corpus.entries.values()), as_of="2026-02-01T00:00:00+00:00"
    )
    assert historical.usable_for_as_of and not historical.added_in_scope_sources
    perspective = build_briefed_perspective(QUESTION, brief.expert_name, "Synthetic ops", ExpertPerspective)
    prompt, receipt = build_synthesis_packet(QUESTION, [perspective])
    assert "FRESHNESS GUARD NOTICE" in prompt
    assert CORRECTION in prompt and CONFLICT in prompt
    assert len(prompt) <= receipt["user_prompt_limit_chars"]
    assert replacement.sha256 in receipt["experts"][0]["passages_delivered"]
    sources = [b for b in perspective.synthesis_blocks if b.key.startswith("freshness_fallback:")]
    assert len(sources) == 4
    assert sources[0].passages == (replacement.sha256,)
    assert all(other.sha256 not in block.passages for block in sources)
    assert corpus.read(old.sha256) and not corpus.entries[old.sha256].is_active


def test_missing_replacement_bytes_cannot_masquerade_as_evidence(tmp_path, monkeypatch):
    corpus, brief, _, old = crowded_corpus(tmp_path, monkeypatch)
    missing, _ = corpus.add(CORRECTION, origin_key="https://docs.tern.example/new")
    corpus.supersede(old.sha256, missing.sha256)
    corpus._source_path(missing.sha256).unlink()
    perspective = build_briefed_perspective(QUESTION, brief.expert_name, "Synthetic ops", ExpertPerspective)
    prompt, _ = build_synthesis_packet(QUESTION, [perspective])
    assert "FRESHNESS GUARD NOTICE" in prompt and CORRECTION not in prompt
    assert "unavailable" in prompt and missing.sha256[:12] in prompt


def test_altered_bytes_stay_out_of_ordinary_lookup_and_fallback(tmp_path, monkeypatch):
    corpus, brief, _, old = crowded_corpus(tmp_path, monkeypatch)
    replacement, _ = corpus.add(CORRECTION, origin_key="https://docs.tern.example/new")
    corpus.supersede(old.sha256, replacement.sha256)
    altered = QUESTION + " Unrecorded override of the original."
    for sha in (old.sha256, replacement.sha256):
        corpus._source_path(sha).write_text(altered, encoding="utf-8")
    perspective = build_briefed_perspective(QUESTION, brief.expert_name, "Synthetic ops", ExpertPerspective)
    prompt, receipt = build_synthesis_packet(QUESTION, [perspective])
    assert "unavailable" in prompt and "Unrecorded override" not in prompt
    delivered = receipt["experts"][0]["passages_delivered"]
    assert old.sha256 not in delivered and replacement.sha256 not in delivered
