"""Offline legacy TKG diagnostic and held-only apply controls."""

from __future__ import annotations

import json
import runpy
from pathlib import Path

import pytest
from click.testing import CliRunner

from deepr.cli.main import cli
from deepr.experts.beliefs import Belief, BeliefStore
from deepr.experts.brief_contracts import ExpertBrief, Position, SettledState
from deepr.experts.consult_context import load_brief
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.expert_layout import part_in
from deepr.experts.outcomes import ExpertOutcomeDraft, ExpertOutcomeStore, OutcomeConflictError
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.profile import ExpertProfile, ExpertStore
from deepr.experts.study_contracts import LensOutcome, StudyFinding, StudyResult
from deepr.experts.tkg_promotion import (
    TKG_PROMOTION_SCHEMA_VERSION,
    apply_tkg_promotion,
    preview_tkg_promotion,
)
from deepr.utils.atomic_io import atomic_write_json


def _seed_brief_study_and_corpus(tmp_path: Path, monkeypatch) -> tuple[str, Path, str]:
    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(tmp_path / "experts"))

    name = "Runtime Verifier"
    ExpertStore().save(ExpertProfile(name=name, vector_store_id="", domain="Runtime", provider="local"))
    exp_dir = canonical_expert_dir(name)

    corpus = CorpusStore(name, storage_dir=exp_dir / "corpus")
    entry, _ = corpus.add(
        "Loopback llama-server receipts pin SHA-256 binary and split GGUF shard digests.",
        origin_key="doc:llama-cpp-admission",
        trust_class="primary",
    )

    f1 = StudyFinding(
        lens="mechanism",
        axis="core",
        kind="rule",
        title="Pinned shard admission",
        finding_id="mechanism-1",
        payload={"mechanism": "Verifies binary and shard hashes."},
        grounded_anchor_count=1,
        corpus_shas=[entry.sha256],
    )
    f_unverified = StudyFinding(
        lens="failure",
        axis="core",
        kind="rule",
        title="Missing corpus source",
        finding_id="failure-1",
        payload={"failure": "Not backed by retained hash"},
        grounded_anchor_count=0,
        corpus_shas=["0" * 64],
    )
    study = StudyResult(
        expert_name=name,
        outcomes=[LensOutcome(lens="mechanism", axis="core", status="ok", findings=[f1, f_unverified])],
    )
    atomic_write_json(part_in(exp_dir, "noticed"), study.to_dict())

    p1 = Position(
        question="Does llama.cpp admission verify split GGUF shards?",
        stance="Yes, every split GGUF shard SHA-256 is verified prior to inference.",
        reasoning="Admission streams every shard hash against the pinned launch receipt.",
        would_change_my_mind="An admission run succeeding when shard 2 hash differs from launch receipt.",
        supported_by=["mechanism-1"],
        unresolved_dissent="Some local workflows skip hash verification via --skip-verify during initial launch tests.",
        confidence="high",
    )
    p2 = Position(
        question="Can a launcher binary symlink bypass admission?",
        stance="No, symlinked executables and GGUF shards are refused.",
        reasoning="Admission checks regular non-symlink paths before hashing.",
        would_change_my_mind="A passing admission check when binary path is a symbolic link.",
        supported_by=["mechanism-1"],
        confidence="moderate",
    )
    p_unfalsifiable = Position(
        question="Is admission generally good?",
        stance="Yes.",
        reasoning="Seems fine.",
        would_change_my_mind="",
        supported_by=["mechanism-1"],
    )
    p_unverified_src = Position(
        question="Does unbacked claim promote?",
        stance="No.",
        reasoning="Unbacked bytes.",
        would_change_my_mind="If 0000 hash verified.",
        supported_by=["failure-1"],
    )

    brief = ExpertBrief(
        expert_name=name,
        orientation="Admission binds process, binary, and shards.",
        positions=[p1, p2, p_unfalsifiable, p_unverified_src],
        state=SettledState(settled=[], live=[], unknown=[]),
    )
    atomic_write_json(part_in(exp_dir, "hold_current"), brief.to_dict())
    return name, exp_dir, entry.sha256


def _snapshot(root: Path) -> dict[str, tuple[str, bytes]]:
    return {
        path.relative_to(root).as_posix(): (
            "directory" if path.is_dir() else "file",
            b"" if path.is_dir() else path.read_bytes(),
        )
        for path in root.rglob("*")
    }


def test_tkg_promotion_legacy_preview_and_apply_hold(tmp_path: Path, monkeypatch) -> None:
    name, exp_dir, _sha = _seed_brief_study_and_corpus(tmp_path, monkeypatch)
    before = _snapshot(tmp_path)
    preview = preview_tkg_promotion(name, expert_dir=exp_dir)
    assert preview["schema_version"] == TKG_PROMOTION_SCHEMA_VERSION
    assert preview["applied"] is False
    assert preview["cost_usd"] == 0.0
    assert preview["status"] == "review_required"
    assert preview["semantic_reviewed"] is False
    assert preview["apply_supported"] is False
    assert len(preview["belief_candidates"]) == 2
    assert preview["edge_candidates"] == []
    assert any(row["unresolved_dissent"] for row in preview["belief_candidates"])
    reasons = {row["reason"] for row in preview["skipped_positions"]}
    assert reasons == {"unfalsifiable", "unverified_source_bytes"}
    assert _snapshot(tmp_path) == before

    runner = CliRunner()
    for suffix in ([], ["--json"]):
        result = runner.invoke(cli, ["expert", "promote-beliefs", name, "--apply", *suffix])
        assert result.exit_code == 2, result.output
        if suffix:
            applied = json.loads(result.output)
            assert applied["status"] == "review_required"
            assert applied["applied"] is False
            assert applied["beliefs_added"] == applied["edges_added"] == 0
        else:
            assert "Canonical promotion held" in result.output
        assert _snapshot(tmp_path) == before

    second = apply_tkg_promotion(name, expert_dir=exp_dir, actor="claimed-reviewer")
    assert second["status"] == "review_required" and not second["applied"]
    assert _snapshot(tmp_path) == before
    assert not (exp_dir / "beliefs" / "beliefs.json").exists()


def test_existing_hash_only_provenance_reported_without_modification(tmp_path: Path, monkeypatch) -> None:
    name, exp_dir, sha = _seed_brief_study_and_corpus(tmp_path, monkeypatch)
    store = BeliefStore(name, storage_dir=exp_dir / "beliefs")
    old = Belief(
        id="brief_123",
        claim="Old unreviewed claim",
        confidence=0.5,
        evidence_refs=[sha],
        grounding_assurance="verified_corpus_hash",
    )
    other = Belief(id="existing_other", claim="Separate source", confidence=0.5)
    store.add_belief(old, check_conflicts=False, dedup=False)
    store.add_belief(other, check_conflicts=False, dedup=False)
    store.add_edge(old.id, other.id, "supports", provenance="shared_corpus_evidence:old")
    before = _snapshot(tmp_path)
    result = preview_tkg_promotion(name, expert_dir=exp_dir)
    assert result["legacy_hash_only_provenance"] == {
        "belief_ids_with_hash_only_label": [old.id],
        "edges_with_legacy_observation_count": 1,
    }
    assert result["edge_candidates"] == []
    assert _snapshot(tmp_path) == before
    assert not apply_tkg_promotion(name, expert_dir=exp_dir)["applied"]
    for suffix in ([], ["--json"]):
        response = CliRunner().invoke(cli, ["expert", "promote-beliefs", name, "--apply", *suffix])
        assert response.exit_code == 2, response.output
    assert _snapshot(tmp_path) == before


def test_missing_profile_holds_text_and_json_without_creation(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(tmp_path / "experts"))
    before = _snapshot(tmp_path)
    for apply in ([], ["--apply"]):
        for suffix in ([], ["--json"]):
            result = CliRunner().invoke(cli, ["expert", "promote-beliefs", "Missing Expert", *apply, *suffix])
            assert result.exit_code == 2, result.output
            if suffix:
                payload = json.loads(result.output)
                assert payload["status"] == "no_profile" and payload["applied"] is False
            else:
                assert "Expert not found" in result.output
            assert _snapshot(tmp_path) == before


def test_diagnostic_rejects_unknown_citation_and_inactive_source(tmp_path: Path, monkeypatch) -> None:
    name, exp_dir, sha = _seed_brief_study_and_corpus(tmp_path, monkeypatch)
    brief_path = part_in(exp_dir, "hold_current")
    brief = load_brief(brief_path)
    assert brief is not None
    brief.positions[0].supported_by.append("unknown-id")
    atomic_write_json(brief_path, brief.to_dict())
    corpus = CorpusStore(name, storage_dir=exp_dir / "corpus")
    successor, _ = corpus.add(
        "Later edition, retained separately.", origin_key="doc:llama-cpp-admission", trust_class="primary"
    )
    assert corpus.supersede(sha, successor.sha256)
    assert not CorpusStore(name, storage_dir=exp_dir / "corpus").entries[sha].is_active
    before = _snapshot(tmp_path)
    result = preview_tkg_promotion(name, expert_dir=exp_dir)
    assert result["belief_candidates"] == [] and result["edge_candidates"] == []
    assert result["semantic_reviewed"] is False
    assert _snapshot(tmp_path) == before


def test_demo_legacy_linked_outcome_refresh_preserves_bytes_and_exact_conflict(tmp_path: Path) -> None:
    script = Path(__file__).resolve().parents[3] / "scripts" / "create_demo_experts.py"
    record_demo = runpy.run_path(str(script))["_record_demo_outcome"]
    store = ExpertOutcomeStore(base_path=tmp_path / "experts")
    draft = ExpertOutcomeDraft(
        expert_name="Legacy Demo",
        decision_id="decision_fixture",
        decision_summary="A generated fixture decision",
        result="failed",
        observation="A generated observation, not real evidence",
        observed_at="2026-12-01T00:00:00+00:00",
        attested_by="operator",
        evidence_refs=["a" * 64],
    )
    linked = draft.model_copy(update={"belief_ids": ["brief_fixture"]})
    store.record(linked, outcome_id="outcome_legacy")
    path = store.path_for(draft.expert_name)
    original = path.read_bytes()
    for _ in range(2):
        record_demo(store, draft, "outcome_legacy")
        assert path.read_bytes() == original
        assert len(store.load_all(draft.expert_name)) == 1
    changed = draft.model_copy(update={"observation": "Different fixture observation"})
    with pytest.raises(OutcomeConflictError):
        record_demo(store, changed, "outcome_legacy")
    assert path.read_bytes() == original
    record_demo(store, draft, "outcome_new")
    new_bytes = path.read_bytes()
    assert new_bytes.startswith(original)
    record_demo(store, draft, "outcome_new")
    assert path.read_bytes() == new_bytes
    assert [row.belief_ids for row in store.load_all(draft.expert_name)] == [["brief_fixture"], []]


def test_legacy_diagnostic_handles_nontext_edge_provenance_without_mutating(tmp_path: Path, monkeypatch) -> None:
    name, exp_dir, _sha = _seed_brief_study_and_corpus(tmp_path, monkeypatch)
    store = BeliefStore(name, storage_dir=exp_dir / "beliefs")
    a = Belief(id="brief_1", claim="Generated first claim", confidence=0.5)
    b = Belief(id="brief_2", claim="Generated second claim", confidence=0.5)
    store.add_belief(a, check_conflicts=False, dedup=False)
    store.add_belief(b, check_conflicts=False, dedup=False)
    store.add_edge(a.id, b.id, "supports", provenance="shared_corpus_evidence:fixture")
    file = exp_dir / "beliefs" / "beliefs.json"
    snapshot = json.loads(file.read_text(encoding="utf-8"))
    snapshot["edges"][0]["provenance"].insert(0, 17)
    atomic_write_json(file, snapshot)
    before = _snapshot(tmp_path)
    preview = preview_tkg_promotion(name, expert_dir=exp_dir)
    assert preview["legacy_hash_only_provenance"]["edges_with_legacy_observation_count"] == 1
    assert preview["edge_candidates"] == []
    assert _snapshot(tmp_path) == before


def test_legacy_diagnostic_rechecks_shared_sha_for_each_finding(tmp_path: Path, monkeypatch) -> None:
    from deepr.experts.consult_context import load_study

    name, exp_dir, sha = _seed_brief_study_and_corpus(tmp_path, monkeypatch)
    study_path = part_in(exp_dir, "noticed")
    study = load_study(study_path)
    assert study is not None
    study.outcomes[0].findings.append(
        StudyFinding(
            lens="mechanism",
            axis="core",
            kind="rule",
            title="Second fixture finding",
            finding_id="mechanism-2",
            grounded_anchor_count=1,
            corpus_shas=[sha],
        )
    )
    atomic_write_json(study_path, study.to_dict())
    brief_path = part_in(exp_dir, "hold_current")
    brief = load_brief(brief_path)
    assert brief is not None
    brief.positions = [brief.positions[0]]
    brief.positions[0].supported_by = ["mechanism-1", "mechanism-2"]
    atomic_write_json(brief_path, brief.to_dict())
    before = _snapshot(tmp_path)
    original_read = CorpusStore.read_verified
    calls = 0

    def read_verified(self, requested):
        nonlocal calls
        calls += 1
        return original_read(self, requested) if calls == 1 else None

    monkeypatch.setattr(CorpusStore, "read_verified", read_verified)
    preview = preview_tkg_promotion(name, expert_dir=exp_dir)
    assert calls == 2
    assert preview["belief_candidates"] == []
    assert preview["skipped_positions"][0]["reason"] == "unverified_source_bytes"
    assert _snapshot(tmp_path) == before
