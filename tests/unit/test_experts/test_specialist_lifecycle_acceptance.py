"""Deterministic synthetic lifecycle acceptance suite: formation vs canonical TKG (#481)."""

from __future__ import annotations

import json
import logging
import time
from datetime import UTC, datetime
from pathlib import Path

import pytest
from click.testing import CliRunner

from deepr.cli.commands.semantic.experts import expert
from deepr.experts.beliefs import Belief, BeliefStore
from deepr.experts.brief_contracts import ExpertBrief, Position
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.evidence_graph import build_graph
from deepr.experts.expert_layout import canonical_expert_dir, evidence_graph_in, part_in
from deepr.experts.historical_evidence import pack_historical_evidence
from deepr.experts.knowledge_wiki import write_knowledge_view
from deepr.experts.memory_lifecycle_status import MEMORY_LIFECYCLE_SCHEMA_VERSION, inspect_memory_lifecycle
from deepr.experts.profile import ExpertProfile as StoredProfile
from deepr.experts.profile_store import ExpertStore
from deepr.experts.study_contracts import LensOutcome, StudyFinding, StudyResult
from deepr.mcp.expert_knowledge_tools import get_expert_memory_status
from deepr.utils.atomic_io import atomic_write_json, atomic_write_text


@pytest.mark.asyncio
async def test_synthetic_lifecycle_from_formation_to_reviewed_tkg_replay_wiki_and_negative_controls(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    flask = pytest.importorskip("flask")
    from deepr.web.expert_v2_api import register_expert_v2_api

    experts_root = tmp_path / "experts"
    experts_root.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(experts_root))

    store = ExpertStore()
    store.save(StoredProfile(name="Registry Specialist", domain="Registry invariants", vector_store_id="vs_reg"))
    store.save(StoredProfile(name="Isolated Sibling", domain="Unrelated", vector_store_id="vs_sib"))
    directory = canonical_expert_dir("Registry Specialist")
    sibling_dir = canonical_expert_dir("Isolated Sibling")

    # Edition 1 + opposing independent source + duplicate same-work origin + irrelevant update
    corpus = CorpusStore("Registry Specialist", storage_dir=directory / "corpus")
    s1, _ = corpus.add(
        "Edition 1 primary manual: retry window defaults to 60 seconds under cold start.",
        origin_key="primary-manual",
        title="Manual Edition 1",
        url="https://example.org/manual-v1",
        publisher="Primary Org",
        kind="docs",
        trust_class="primary",
        fetched_at="2026-10-01T00:00:00Z",
    )
    # Same work duplicate origin key (adds 0 independent origin)
    _s1_mirror, _ = corpus.add(
        "Mirror copy of Manual Edition 1: retry window defaults to 60 seconds.",
        origin_key="primary-manual",
        title="Manual Edition 1 Mirror",
        url="https://mirror.example.org/manual-v1",
        publisher="Primary Org",
        kind="docs",
        trust_class="primary",
        fetched_at="2026-10-02T00:00:00Z",
    )
    # Independent opposing evidence
    s_oppose, _ = corpus.add(
        "Independent benchmark report: 60s retry window causes cascading queue saturation.",
        origin_key="independent-bench",
        title="Queue Saturation Benchmark",
        url="https://bench.example.org/report",
        publisher="Bench Group",
        kind="docs",
        trust_class="secondary",
        fetched_at="2026-10-03T00:00:00Z",
    )
    entries = list(corpus.entries.values())

    finding = StudyFinding(
        finding_id="f_retry_1",
        lens="failure",
        axis="interrogation",
        kind="evidence",
        title="Initial 60s retry window",
        payload={"summary": "Primary manual specifies 60s default; benchmark warns of queue saturation."},
        anchors=["retry window defaults to 60 seconds"],
        corpus_shas=[s1.sha256, s_oppose.sha256],
        grounded_anchor_count=1,
    )
    study = StudyResult(
        expert_name="Registry Specialist",
        started_at="2026-10-04T00:00:00Z",
        outcomes=[
            LensOutcome(
                lens="failure", axis="interrogation", status="ok", corpus_fingerprint="fp-ed1", findings=[finding]
            )
        ],
    )
    brief = ExpertBrief(
        expert_name="Registry Specialist",
        orientation="Read retry windows with saturation telemetry.",
        positions=[
            Position(
                question="What retry window is safe under cold start?",
                stance="Prefer 60s baseline only when queue depth stays bounded.",
                reasoning="Manual sets 60s default; independent benchmark flags saturation risk.",
                would_change_my_mind="Edition 2 primary specification revises default below 60s.",
                unresolved_dissent="Bench Group warns against 60s under backlog.",
                confidence="moderate",
                confidence_basis="Single primary spec + independent benchmark",
                supported_by=["f_retry_1"],
            )
        ],
        limitations=["Draft formation has not been promoted to canonical TKG."],
    )
    part_in(directory, "noticed").parent.mkdir(parents=True, exist_ok=True)
    part_in(directory, "noticed").write_text(json.dumps(study.to_dict()), encoding="utf-8")
    part_in(directory, "hold_current").parent.mkdir(parents=True, exist_ok=True)
    part_in(directory, "hold_current").write_text(json.dumps(brief.to_dict()), encoding="utf-8")
    part_in(directory, "hold_history").write_text(
        json.dumps({"versions": [{"at": "2026-10-04T00:00:00Z", "position_count": 1}]}),
        encoding="utf-8",
    )
    atomic_write_json(
        evidence_graph_in(directory),
        build_graph(
            expert_name="Registry Specialist",
            study=study,
            brief=brief,
            corpus_entries=entries,
            at="2026-10-04T00:00:00Z",
        ).to_dict(),
    )

    authored_notes = directory / "knowledge" / "authored_notes.md"
    atomic_write_text(authored_notes, "# Operator Review Notes\n\nKeep private audit marker `NOTE-ANCHOR-91`.\n")
    write_knowledge_view(directory, study=study, brief=brief, entries=entries)

    # 1. Right after formation: evidence_graph populated (is_canonical_tkg=False), canonical_tkg explicitly empty
    status_pre = inspect_memory_lifecycle("Registry Specialist", directory=directory)
    assert status_pre["schema_version"] == MEMORY_LIFECYCLE_SCHEMA_VERSION
    assert status_pre["retained_corpus"]["source_count"] == 3
    assert status_pre["retained_corpus"]["duplicate_origins"] == 1
    assert status_pre["evidence_graph"]["is_canonical_tkg"] is False
    assert status_pre["evidence_graph"]["node_count"] > 0
    assert status_pre["canonical_tkg"]["is_canonical_tkg"] is True
    assert status_pre["canonical_tkg"]["status"] == "empty"
    assert status_pre["canonical_tkg"]["populated"] is False
    assert status_pre["derived_wiki"]["authored_notes_preserved"] is True

    # 2. Reviewed promotion into canonical TKG + Edition 2 supersession + contradictory claim visible
    t1 = datetime(2026, 10, 5, 12, 0, tzinfo=UTC)
    belief_store = BeliefStore("Registry Specialist", storage_dir=directory / "beliefs")
    b_v1 = Belief(
        id="b_v1",
        claim="Edition 1 sets default cold-start retry window to 60 seconds.",
        confidence=0.80,
        trust_class="primary",
        evidence_refs=[s1.sha256],
        created_at=t1,
        updated_at=t1,
    )
    b_opp = Belief(
        id="b_opp",
        claim="60s retry window causes cascading queue saturation.",
        confidence=0.72,
        trust_class="secondary",
        evidence_refs=[s_oppose.sha256],
        created_at=t1,
        updated_at=t1,
    )
    belief_store.add_belief(b_v1)
    belief_store.add_belief(b_opp)
    belief_store.add_edge(
        "b_opp",
        "b_v1",
        "contradicts",
        provenance="model_confirmed",
        temporal_context={"observed_at": t1.isoformat()},
    )
    time.sleep(0.02)
    cutoff_ed1 = datetime.now(UTC).isoformat()
    time.sleep(0.02)

    # Edition 2 correction supersedes b_v1 without altering prior as-of snapshot; unreviewed draft finding stays outside canonical TKG
    s2, _ = corpus.add(
        "Edition 2 primary manual errata: retry window lowered to 15 seconds.",
        origin_key="primary-manual-v2",
        title="Manual Edition 2",
        url="https://example.org/manual-v2",
        publisher="Primary Org",
        kind="docs",
        trust_class="primary",
        fetched_at="2026-11-01T00:00:00Z",
    )
    belief_store.revise_belief(
        "b_v1",
        "Edition 2 corrects cold-start retry window to 15 seconds.",
        new_confidence=0.90,
        reason="Edition 2 primary manual errata",
        evidence=s2.sha256,
    )

    # Strict as-of replay before Edition 2 retrieves Edition 1 claim text without leaking Edition 2
    hist_ed1 = pack_historical_evidence(
        belief_store,
        observed_until=cutoff_ed1,
        expert_name="Registry Specialist",
    )
    assert hist_ed1["edges"][0]["target"]["claim"] == "Edition 1 sets default cold-start retry window to 60 seconds."
    assert hist_ed1["edges"][0]["source"]["claim"] == "60s retry window causes cascading queue saturation."
    assert "f_retry_1" not in belief_store.beliefs

    # 3. Wiki rebuild preserves authored_notes.md and never mutates canonical beliefs
    pre_beliefs_bytes = (directory / "beliefs" / "beliefs.json").read_bytes()
    write_knowledge_view(directory, study=study, brief=brief, entries=list(corpus.entries.values()))
    assert (directory / "beliefs" / "beliefs.json").read_bytes() == pre_beliefs_bytes
    assert "NOTE-ANCHOR-91" in authored_notes.read_text(encoding="utf-8")

    # 4. Cross-specialist isolation: Sibling stays clean and never sees NOTE-ANCHOR-91 or Registry Specialist beliefs
    sibling_status = inspect_memory_lifecycle("Isolated Sibling", directory=sibling_dir)
    assert sibling_status["canonical_tkg"]["status"] == "empty"
    assert sibling_status["retained_corpus"]["source_count"] == 0

    # 5. CLI / MCP / Web HTTP 3-way parity on memory-status
    cli_report = json.loads(CliRunner().invoke(expert, ["memory-status", "Registry Specialist", "--json"]).output)
    mcp_report = await get_expert_memory_status(store, expert_name="Registry Specialist")

    app = flask.Flask(__name__)
    register_expert_v2_api(app, lambda raw: (raw, None), logging.getLogger(__name__))
    http_report = app.test_client().get("/api/experts/Registry%20Specialist/memory-status").get_json()["memory_status"]

    for surface in (cli_report, mcp_report, http_report):
        assert surface["canonical_tkg"]["status"] == "populated"
        assert surface["canonical_tkg"]["active_beliefs"] == 2
        assert surface["evidence_graph"]["is_canonical_tkg"] is False
        assert surface["derived_wiki"]["authored_notes_preserved"] is True

    # 6. Negative control: missing source bytes on disk reports corrupt corpus cleanly
    missing_path = next((directory / "corpus" / "sources").rglob(f"{s_oppose.sha256}.md"))
    missing_path.unlink()
    corrupt_status = inspect_memory_lifecycle("Registry Specialist", directory=directory)
    assert corrupt_status["retained_corpus"]["status"] == "corrupt"
    assert corrupt_status["retained_corpus"]["missing_hashes"] == [s_oppose.sha256[:12]]


def test_memory_lifecycle_reports_current_binding_edges_archives_and_blocks_parent_symlinks(tmp_path, monkeypatch):
    directory = tmp_path / "experts" / "edge_specialist"
    directory.mkdir(parents=True)
    corpus = CorpusStore("Edge Specialist", storage_dir=directory / "corpus")
    s1, _ = corpus.add(
        "Primary source document for edge and archival lifecycle check.",
        origin_key="url:edge.example",
        title="Edge Doc",
        trust_class="primary",
    )
    finding = StudyFinding(
        finding_id="f1",
        lens="failure",
        axis="interrogation",
        kind="evidence",
        title="Verified claim",
        payload={"summary": "Verified passage"},
        anchors=["verified passage"],
        corpus_shas=[s1.sha256],
        grounded_anchor_count=1,
    )
    study = StudyResult(
        expert_name="Edge Specialist",
        started_at="2026-10-04T00:00:00Z",
        outcomes=[
            LensOutcome(
                lens="failure",
                axis="interrogation",
                status="ok",
                corpus_fingerprint="fp-edge",
                findings=[finding],
            )
        ],
    )
    from deepr.experts.consult_support import study_fingerprint

    brief = ExpertBrief(
        expert_name="Edge Specialist",
        study_fingerprint=study_fingerprint(study),
        orientation="Edge orientation",
        positions=[
            Position(
                question="Q",
                stance="Verified stance",
                reasoning="Verified reasoning",
                would_change_my_mind="Contravening primary source",
                supported_by=["f1"],
            )
        ],
    )
    atomic_write_json(part_in(directory, "noticed"), study.to_dict())
    atomic_write_json(part_in(directory, "hold_current"), brief.to_dict())

    bs = BeliefStore("Edge Specialist", storage_dir=directory / "beliefs")
    b1 = Belief(id="b1", claim="Active belief one", confidence=0.8, evidence_refs=[s1.sha256])
    b2 = Belief(id="b2", claim="Archived belief two", confidence=0.6, evidence_refs=[s1.sha256])
    bs.add_belief(b1)
    bs.add_belief(b2)
    bs.add_edge("b1", "b2", "supports", provenance="model_confirmed")
    bs.archive_belief("b2", reason="Superseded in test")

    report = inspect_memory_lifecycle("Edge Specialist", directory=directory)
    assert report["draft_brief"]["study_binding"] == "matched"
    assert report["draft_brief"]["status"] == "present"
    assert report["canonical_tkg"]["typed_edges"] == 1
    assert report["canonical_tkg"]["active_beliefs"] == 1
    assert report["canonical_tkg"]["archived_beliefs"] == 1

    # Symlinked parent directory beliefs/ fails containment check
    beliefs_dir = directory / "beliefs"
    orig_is_symlink = Path.is_symlink
    monkeypatch.setattr(Path, "is_symlink", lambda self: True if self == beliefs_dir else orig_is_symlink(self))
    symlinked = inspect_memory_lifecycle("Edge Specialist", directory=directory)
    assert symlinked["canonical_tkg"]["status"] == "corrupt"
