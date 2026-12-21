"""Tests for $0 knowledge linter, S2 history-pack CLI, and #315 belief attribution delivery."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from click.testing import CliRunner

from deepr.cli.commands.semantic.experts import expert as expert_cli
from deepr.experts.belief_edges import Edge
from deepr.experts.beliefs import Belief, BeliefChange, BeliefStore
from deepr.experts.brief_contracts import ExpertBrief, Position, SettledState
from deepr.experts.corpus_store import CorpusEntry, CorpusStore
from deepr.experts.council import ExpertCouncil
from deepr.experts.knowledge_linter import lint_expert_state
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.profile import ExpertProfile, ExpertStore
from deepr.experts.self_model import build_expert_self_model
from deepr.experts.study_contracts import LensOutcome, StudyFinding, StudyResult
from tests.unit.test_experts.history_support import record_edges_when_observed


def test_knowledge_linter_detects_all_structural_and_provenance_defects(tmp_path: Path) -> None:
    beliefs = BeliefStore("Lint Target", storage_dir=tmp_path / "beliefs")
    b1 = Belief(
        id="b-orphan",
        claim="Orphan claim without refs",
        confidence=0.7,
        domain="lint",
        evidence_refs=[],
    )
    old_sha = "a" * 64
    new_sha = "b" * 64
    b2 = Belief(
        id="b-stale",
        claim="Claim citing superseded source and contradicting another",
        confidence=0.8,
        domain="lint",
        evidence_refs=[old_sha],
        contradictions_with=["b-orphan"],
    )
    beliefs.beliefs[b1.id] = b1
    beliefs.beliefs[b2.id] = b2
    beliefs.edges[("supports", "b-stale", "b-missing")] = Edge(
        src_id="b-stale",
        dst_id="b-missing",
        edge_type="supports",
        temporal_contexts=[{"valid_from": "2026-01-01"}],
    )

    entries = {
        old_sha: CorpusEntry(sha256=old_sha, origin_key="orig:a", title="Old doc", superseded_by=new_sha),
        new_sha: CorpusEntry(sha256=new_sha, origin_key="orig:a", title="New doc", fetched_at=""),
    }
    study = StudyResult(
        expert_name="Lint Target",
        outcomes=[
            LensOutcome(
                lens="synopsis",
                axis="overview",
                status="ok",
                findings=[
                    StudyFinding(
                        finding_id="f-1",
                        lens="synopsis",
                        axis="overview",
                        kind="observations",
                        title="Grounded finding on superseded source",
                        payload={"item": "x"},
                        corpus_shas=[old_sha, "c" * 64],
                        anchors=["unmatched quote"],
                        grounded_anchor_count=0,
                        ungrounded_anchor_count=1,
                    )
                ],
            )
        ],
    )
    brief = ExpertBrief(
        expert_name="Lint Target",
        study_fingerprint="fp-mismatch",
        orientation="Summary",
        positions=[
            Position(
                question="Q1",
                stance="S1",
                reasoning="R1",
                would_change_my_mind="New contradicting primary evidence.",
                supported_by=["f-missing"],
            )
        ],
        state=SettledState(),
    )

    report = lint_expert_state(
        expert_name="Lint Target",
        belief_store=beliefs,
        corpus_entries=entries,
        corpus_dir=tmp_path / "corpus",
        study=study,
        brief=brief,
    )
    payload = report.to_dict()
    codes = set(payload["counts_by_code"])
    assert payload["ok"] is False
    assert payload["cost_usd"] == 0.0
    assert payload["writes_canonical_state"] is False
    assert {
        "orphan_belief",
        "unresolved_contradiction",
        "superseded_source_citation",
        "dangling_edge",
        "missing_observation_timestamp",
        "missing_source_observation_time",
        "missing_retained_bytes",
        "unmatched_finding_anchor",
        "missing_finding_source",
        "brief_study_binding_mismatch",
        "unresolved_position_citation",
    }.issubset(codes)
    assert all(item["requires_review"] is True for item in payload["proposed_diff_pack"])


def test_cli_expert_lint_and_history_pack_are_read_only_and_zero_cost(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path / "data"))
    store = ExpertStore()
    profile = ExpertProfile(name="Replay Expert", description="Testing lint and history CLI", vector_store_id="")
    store.save(profile)

    directory = canonical_expert_dir(profile.name)
    belief_store = BeliefStore(profile.name, storage_dir=directory / "beliefs")
    t1 = datetime(2026, 5, 1, 0, 0, tzinfo=UTC)
    t2 = datetime(2026, 5, 10, 0, 0, tzinfo=UTC)
    b = Belief(id="b1", claim="V2 live claim", confidence=0.95, domain="test", evidence_refs=["doc-v2"])
    src = Belief(id="bsrc", claim="Receipt", confidence=0.80, domain="test", evidence_refs=["doc-v1"])
    belief_store.beliefs[b.id] = b
    belief_store.beliefs[src.id] = src
    belief_store.changes.extend(
        [
            BeliefChange(
                belief_id="b1",
                change_type="created",
                new_claim="V1 pre-cutoff claim",
                new_confidence=0.60,
                evidence="doc-v1",
                timestamp=t1,
            ),
            BeliefChange(
                belief_id="bsrc",
                change_type="created",
                new_claim="Receipt",
                new_confidence=0.80,
                evidence="doc-v1",
                timestamp=t1,
            ),
            BeliefChange(
                belief_id="b1",
                change_type="revised",
                old_claim="V1 pre-cutoff claim",
                new_claim="V2 live claim",
                old_confidence=0.60,
                new_confidence=0.95,
                evidence="doc-v2",
                timestamp=t2,
            ),
        ]
    )
    belief_store.add_edge(
        "b1",
        "bsrc",
        "derived_from",
        provenance="doc-v1",
        temporal_context={"valid_from": "2026-05-01", "observed_at": t1.isoformat()},
    )
    record_edges_when_observed(belief_store)
    belief_store._save()

    corpus = CorpusStore(profile.name)
    corpus.add("Retained text body", origin_key="local:test", title="Test doc", fetched_at=t1.isoformat())

    runner = CliRunner()
    lint_res = runner.invoke(expert_cli, ["lint", profile.name, "--json"])
    assert lint_res.exit_code == 0, lint_res.output
    lint_payload = json.loads(lint_res.output)
    assert lint_payload["schema_version"] == "deepr-knowledge-lint-v1"
    assert lint_payload["ok"] is True
    assert lint_payload["cost_usd"] == 0.0

    hist_res = runner.invoke(
        expert_cli,
        ["history-pack", profile.name, "--as-of", "2026-05-05T00:00:00+00:00", "--belief", "b1", "--json"],
    )
    assert hist_res.exit_code == 0, hist_res.output
    hist_payload = json.loads(hist_res.output)
    assert hist_payload["packet_boundary"] == "strict_historical"
    assert hist_payload["edges"][0]["source"]["claim"] == "V1 pre-cutoff claim"
    assert hist_payload["edges"][0]["source"]["confidence"] == 0.60


def test_council_delivers_structured_attribution_and_self_model_does_not_inflate_source_count() -> None:
    """Regression test for #315 live-validation bug in ExpertCouncil and self_model."""
    belief = Belief(
        id="b-attr",
        claim="Firmware build R4 routes thermal alerts exclusively to Bus B during night shifts",
        confidence=1.0,
        domain="Verbena array firmware",
        trust_class="secondary",
        evidence_refs=[
            "report:file:Verbena S7 transcript.txt",
            "attribution: speaker=Tomas; timestamp=14:28",
            'Lead engineer Tomas says: "For the Verbena array, firmware build R4 routes thermal alerts exclusively to Bus B."',
        ],
    )
    compact = ExpertCouncil._compact_refs(belief.evidence_refs)
    assert "report:file:Verbena S7 transcript.txt" in compact
    assert "attribution: speaker=Tomas; timestamp=14:28" in compact
    assert all("Lead engineer Tomas says" not in ref for ref in compact)

    council = ExpertCouncil()
    perspective = council.build_stored_perspective(
        "Where does firmware build R4 route thermal alerts and who said it?",
        "Verbena Absorbed",
        "Verbena array firmware",
        [belief],
        perspective_state={"counts": {"original_ideas": 0}, "original_ideas": []},
    )
    assert perspective is not None
    assert "attribution: speaker=Tomas; timestamp=14:28" in perspective.response
    assert "report:file:Verbena S7 transcript.txt" in perspective.response

    from deepr.core.contracts import ExpertManifest

    manifest = ExpertManifest(
        expert_name="Verbena Absorbed",
        domain="Verbena array firmware",
        claims=[belief.to_claim()],
    )
    profile = ExpertProfile(name="Verbena Absorbed", description="Verbena array firmware", vector_store_id="")
    model = build_expert_self_model(profile, manifest)
    assert model["current_focus_packet"]["selected_beliefs"][0]["source_count"] == 1


def test_knowledge_linter_follows_replacement_chains_and_prefixed_belief_refs() -> None:
    s1, s2, s3 = "1" * 64, "2" * 64, "3" * 64
    beliefs = BeliefStore("Chain Expert")
    beliefs.beliefs["b-prefixed"] = Belief(
        id="b-prefixed",
        claim="Prefixed claim",
        confidence=0.8,
        domain="ops",
        evidence_refs=[f"corpus:{s1}"],
    )
    entries = {
        s1: CorpusEntry(sha256=s1, origin_key="orig:1", superseded_by=s2),
        s2: CorpusEntry(sha256=s2, origin_key="orig:2", superseded_by=s3),
        s3: CorpusEntry(sha256=s3, origin_key="orig:3", fetched_at="2026-12-10T00:00:00+00:00"),
    }
    report = lint_expert_state(expert_name="Chain Expert", belief_store=beliefs, corpus_entries=entries)
    finding = next(item for item in report.findings if item.code == "superseded_source_citation")
    assert s3[:12] in finding.proposed_action
    assert finding.details["superseded_by"] == s2
    assert finding.details["current_successor"] == s3
