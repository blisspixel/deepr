"""Offline $0 unit tests for reviewed draft-to-canonical TKG promotion."""

from __future__ import annotations

import json
from pathlib import Path

from click.testing import CliRunner

from deepr.cli.main import cli
from deepr.experts.beliefs import BeliefStore
from deepr.experts.brief_contracts import ExpertBrief, Position, SettledState
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.expert_layout import part_in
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


def test_tkg_promotion_preview_filters_ungrounded_and_applies_edges_idempotently(tmp_path: Path, monkeypatch) -> None:
    name, exp_dir, sha = _seed_brief_study_and_corpus(tmp_path, monkeypatch)

    preview = preview_tkg_promotion(name, expert_dir=exp_dir)
    assert preview["schema_version"] == TKG_PROMOTION_SCHEMA_VERSION
    assert preview["applied"] is False
    assert preview["cost_usd"] == 0.0
    assert preview["status"] == "ready"
    assert len(preview["belief_candidates"]) == 3  # p1, p1_dissent, p2
    edge_types = [e["edge_type"] for e in preview["edge_candidates"]]
    assert "contradicts" in edge_types
    assert "supports" in edge_types
    reasons = {row["reason"] for row in preview["skipped_positions"]}
    assert reasons == {"unfalsifiable", "unverified_source_bytes"}

    # Preview never creates canonical beliefs.json
    assert not (exp_dir / "beliefs" / "beliefs.json").exists()

    # Apply through CLI `--apply --json`
    runner = CliRunner()
    res = runner.invoke(cli, ["expert", "promote-beliefs", name, "--apply", "--json"])
    assert res.exit_code == 0, res.output
    applied = json.loads(res.output)
    assert applied["applied"] is True
    assert applied["beliefs_added"] == 3
    assert applied["edges_added"] == 2

    store = BeliefStore(name, storage_dir=exp_dir / "beliefs", read_only=True)
    assert len(store.beliefs) == 3
    assert len(store.edges) == 2
    assert any(edge.edge_type == "contradicts" for edge in store.edges.values())
    assert any(edge.edge_type == "supports" for edge in store.edges.values())
    assert all(sha in b.evidence_refs for b in store.beliefs.values())
    assert store.iter_mutation_audit()

    # Re-applying is strictly idempotent
    second = apply_tkg_promotion(name, expert_dir=exp_dir)
    assert second["beliefs_added"] == 0
    assert second["edges_added"] == 0
    assert second["beliefs_skipped_existing"] == 3
    assert second["edges_skipped_existing"] == 2
