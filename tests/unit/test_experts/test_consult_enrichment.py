"""Offline $0 unit tests for practitioner context enrichment and brief JSON schema."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from deepr.experts.beliefs import Belief, BeliefStore
from deepr.experts.brief import build_brief
from deepr.experts.brief_contracts import (
    CONFIDENCE_LEVELS,
    LIKELIHOOD_BANDS,
    RESOLUTIONS,
    ExpertBrief,
    Position,
    SettledState,
    brief_json_schema,
)
from deepr.experts.consult_context import build_consult_context, render_consult_packet
from deepr.experts.consult_prompt import brief_synthesis_blocks
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.expert_profile_card import ExpertProfile, PerspectiveShift
from deepr.experts.outcomes import ExpertOutcomeDraft, ExpertOutcomeStore
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.playbooks import PlaybookStore
from deepr.experts.study_contracts import LensOutcome, StudyFinding, StudyResult


def _setup_expert_state(tmp_path: Path) -> tuple[str, Path, ExpertBrief, StudyResult, CorpusStore]:
    expert_name = "Packaging Practitioner"
    expert_dir = canonical_expert_dir(expert_name, tmp_path / "experts")
    expert_dir.mkdir(parents=True, exist_ok=True)

    pb_store = PlaybookStore(expert_name, directory=expert_dir)
    reviewed = pb_store.propose(
        title="Verify pinned lockfile wheel",
        applicability="When validating wheel SHA-256 hashes for lockfiles",
        required_inputs=["lockfile entry", "python version"],
        steps=[
            "Read package version and SHA-256 digest from uv.lock.",
            "Compare against PEP 691 metadata for target interpreter.",
        ],
        counterexamples=["Private internal registry wheels omit PEP 691 metadata"],
        source_refs=["a" * 64],
    )
    pb_store.approve(reviewed.playbook_id, review_note="Verified on CI lockfiles")

    draft_pb = pb_store.propose(
        title="Unreviewed Draft Heuristic",
        applicability="Draft only procedure",
        steps=["Draft step 1", "Draft step 2"],
    )
    deprecated_pb = pb_store.propose(
        title="Legacy Deprecated Method",
        applicability="Obsolete workflow",
        steps=["Old step 1", "Old step 2"],
    )
    pb_store.deprecate(deprecated_pb.playbook_id, reason="Superseded by lockfile check")
    assert draft_pb.playbook_id != reviewed.playbook_id

    outcomes_store = ExpertOutcomeStore(base_path=tmp_path / "experts")
    outcomes_store.record(
        ExpertOutcomeDraft(
            expert_name=expert_name,
            decision_id="dec_old",
            decision_summary="Skip PEP 691 hash verification on mirror",
            result="succeeded",
            observation="Initial script assumed mirror preserved digests.",
            observed_at="2026-10-01T00:00:00+00:00",
            attested_by="operator",
        ),
        outcome_id="out_superseded",
    )
    outcomes_store.record(
        ExpertOutcomeDraft(
            expert_name=expert_name,
            decision_id="dec_old",
            decision_summary="Skip PEP 691 hash verification on mirror",
            result="failed",
            observation="Unsigned mirror rewrite caused production checksum failure.",
            observed_at="2026-10-05T00:00:00+00:00",
            attested_by="operator",
            supersedes_outcome_id="out_superseded",
        ),
        outcome_id="out_failed_correction",
    )
    outcomes_store.record(
        ExpertOutcomeDraft(
            expert_name=expert_name,
            decision_id="dec_ok",
            decision_summary="Pin frozen wheel digests per platform",
            result="succeeded",
            observation="Clean reproducible build across Windows and Linux.",
            observed_at="2026-10-02T00:00:00+00:00",
            attested_by="operator",
        ),
        outcome_id="out_ok",
    )

    profile = ExpertProfile(
        expert_name=expert_name,
        chosen_name="Maren",
        standpoint="Lockfiles remain reliable only when wheel digests match interpreter tags.",
        open_questions=["How should yanked wheels behave inside air-gapped mirrors?"],
        where_it_is_weak=["Conditionally compiled native CUDA extensions across ABI bumps."],
    )
    profile.shifts = [
        PerspectiveShift(
            at="2026-10-12",
            was="Assume lockfile name resolution suffices",
            now="Verify wheel digest and Requires-Python tag per host",
            because="Mirror metadata mismatch regression broke Windows wheels.",
            corpus_fingerprint="fp-2",
        )
    ]
    (expert_dir / "self.json").write_text(json.dumps(profile.to_dict()), encoding="utf-8")

    beliefs = BeliefStore(expert_name, storage_dir=expert_dir / "beliefs")
    b1 = Belief(
        id="b_lock",
        claim="Frozen lockfile digests prevent unintended wheel substitutions",
        confidence=0.9,
        domain="packaging",
        trust_class="primary",
        evidence_refs=["src:pep691"],
    )
    b2 = Belief(
        id="b_mirror",
        claim="Uncached mirror proxies can strip or rewrite wheel metadata headers",
        confidence=0.8,
        domain="packaging",
        trust_class="secondary",
        evidence_refs=["src:audit1"],
    )
    b3 = Belief(
        id="b_repro",
        claim="Signed PEP 691 hashes restore deterministic CI resolution",
        confidence=0.85,
        domain="packaging",
        trust_class="primary",
        evidence_refs=["src:ci"],
    )
    beliefs.add_belief(b1)
    beliefs.add_belief(b2)
    beliefs.add_belief(b3)
    beliefs.add_edge("b_mirror", "b_lock", "contradicts", provenance="audit:incident-42")
    beliefs.add_edge("b_repro", "b_lock", "enables", provenance="ci:verification")

    (expert_dir / "crux_table.json").write_text(
        json.dumps(
            {
                "cruxes": [
                    {
                        "decision_option": "mirror_fallback",
                        "crux_question": "Does the internal mirror preserve PEP 691 sha256 metadata?",
                        "status": "open",
                        "value_of_information": 0.91,
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    corpus = CorpusStore(expert_name, storage_dir=expert_dir / "corpus")
    entry, _ = corpus.add("PEP 691 requires SHA-256 hashes per artifact link.", origin_key="url:peps.python.org")
    finding = StudyFinding(
        lens="mechanism",
        axis="core",
        kind="rule",
        title="PEP 691 wheel verification",
        finding_id="mechanism-1",
        payload={"mechanism": "PEP 691 exposes per-file sha256 checksums."},
        grounded_anchor_count=1,
        corpus_shas=[entry.sha256],
    )
    study = StudyResult(
        expert_name=expert_name,
        outcomes=[LensOutcome(lens="mechanism", axis="core", status="ok", findings=[finding])],
    )
    pos = Position(
        question="Should lockfile wheel digests be verified on Windows mirrors?",
        stance="Yes, enforce PEP 691 digest checks.",
        reasoning="Mirror proxies broke builds when hash validation was skipped.",
        would_change_my_mind="An audit proving the mirror enforces immutable content addressing.",
        supported_by=["mechanism-1"],
        unresolved_dissent="Some teams allow mirror fallback in offline runners.",
        likelihood="very likely",
        confidence="high",
    )
    brief = ExpertBrief(
        expert_name=expert_name,
        orientation="Always check wheel digests across mirror boundaries.",
        positions=[pos],
        state=SettledState(settled=["Lockfiles catch version drift."], live=["Mirror fidelity"], unknown=[]),
        study_fingerprint="fp-study-1",
    )
    return expert_name, expert_dir, brief, study, corpus


def test_practitioner_context_enrichment_filters_ranks_and_renders(tmp_path: Path) -> None:
    expert_name, expert_dir, brief, study, corpus = _setup_expert_state(tmp_path)

    ctx = build_consult_context(
        expert_name=expert_name,
        question="How should we verify lockfile wheel hashes on Windows mirrors?",
        brief=brief,
        result=study,
        corpus=corpus,
        expert_dir=expert_dir,
    )

    assert len(ctx.practitioner_playbooks) == 1
    assert ctx.practitioner_playbooks[0]["title"] == "Verify pinned lockfile wheel"
    assert "Private internal registry wheels omit PEP 691 metadata" in ctx.practitioner_playbooks[0]["counterexamples"]

    outcome_ids = [item["outcome_id"] for item in ctx.outcome_history]
    assert outcome_ids == ["out_failed_correction", "out_ok"]
    assert "out_superseded" not in outcome_ids

    assert len(ctx.perspective_history) == 1
    assert "Mirror metadata mismatch regression" in ctx.perspective_history[0]["because"]
    assert any(item.startswith("Weakness:") for item in ctx.self_identified_limits)
    assert any(item.startswith("Open question:") for item in ctx.self_identified_limits)

    edge_types = [item.get("edge_type") for item in ctx.belief_graph_paths if item.get("kind") == "edge"]
    assert "contradicts" in edge_types
    assert "enables" in edge_types
    assert any(item.get("kind") == "crux" for item in ctx.belief_graph_paths)

    packet_text = render_consult_packet(ctx)
    assert "Reviewed practitioner playbooks (non-executable reference only):" in packet_text
    assert "Unreviewed Draft Heuristic" not in packet_text
    assert "Legacy Deprecated Method" not in packet_text
    assert "Episodic outcome history (operator-attested; does not auto-update beliefs):" in packet_text
    assert "[FAILED]" in packet_text
    assert "Perspective shifts and self-identified epistemic limits:" in packet_text
    assert "Belief graph structure, tensions, and open cruxes:" in packet_text
    assert "[unresolved dissent" in packet_text
    assert "[crux open]" in packet_text

    blocks = {block.key: block.text for block in brief_synthesis_blocks(ctx)}
    assert {"playbooks", "outcomes", "perspective_shifts", "belief_graph"}.issubset(blocks.keys())


def test_build_consult_context_without_expert_dir_keeps_snapshot_fields_empty(tmp_path: Path) -> None:
    expert_name, _dir, brief, study, corpus = _setup_expert_state(tmp_path)
    ctx = build_consult_context(
        expert_name=expert_name,
        question="Verify lockfile wheel hashes",
        brief=brief,
        result=study,
        corpus=corpus,
    )
    assert ctx.practitioner_playbooks == []
    assert ctx.outcome_history == []
    assert ctx.perspective_history == []
    assert ctx.self_identified_limits == []
    assert ctx.belief_graph_paths == []


def test_malformed_or_symlinked_enrichment_files_fail_safely(tmp_path: Path) -> None:
    expert_name = "Resilient Expert"
    expert_dir = canonical_expert_dir(expert_name, tmp_path / "experts")
    expert_dir.mkdir(parents=True, exist_ok=True)
    (expert_dir / "self.json").write_text("{broken-json", encoding="utf-8")
    (expert_dir / "playbooks.json").write_text('{"schema_version":"bad"}', encoding="utf-8")

    target = tmp_path / "outside.json"
    target.write_text('{"cruxes":[]}', encoding="utf-8")
    crux_link = expert_dir / "crux_table.json"
    try:
        crux_link.symlink_to(target)
    except (OSError, NotImplementedError):
        pass

    ctx = build_consult_context(
        expert_name=expert_name,
        question="Test malformed artifacts",
        brief=None,
        result=None,
        corpus=None,
        expert_dir=expert_dir,
    )
    assert any("unavailable" in w or "ignored" in w for w in ctx.integrity_warnings)


def test_brief_json_schema_and_build_brief_hook(tmp_path: Path) -> None:
    schema = brief_json_schema(["mechanism-1", "failure-1", "mechanism-1"])
    pos_props = schema["properties"]["positions"]["items"]["properties"]
    assert pos_props["supported_by"]["items"]["enum"] == ["mechanism-1", "failure-1"]
    assert pos_props["likelihood"]["enum"] == [*LIKELIHOOD_BANDS.keys(), ""]
    assert pos_props["confidence"]["enum"] == [*CONFIDENCE_LEVELS, ""]
    assert pos_props["resolution"]["enum"] == list(RESOLUTIONS)

    corpus = CorpusStore("Schema Expert", storage_dir=tmp_path / "corpus")
    entry, _ = corpus.add("Wheel metadata includes sha256 digests.", origin_key="url:peps.python.org")
    finding = StudyFinding(
        lens="mechanism",
        axis="core",
        kind="rule",
        title="Digest exposure",
        finding_id="mechanism-1",
        payload={"mechanism": "Hashes appear per artifact link."},
        grounded_anchor_count=1,
        corpus_shas=[entry.sha256],
    )
    study = StudyResult(
        expert_name="Schema Expert",
        outcomes=[LensOutcome(lens="mechanism", axis="core", status="ok", findings=[finding])],
    )

    payload = json.dumps(
        {
            "orientation": "Digests appear per wheel link.",
            "positions": [
                {
                    "question": "Are hashes present?",
                    "stance": "Yes.",
                    "reasoning": "PEP 691 publishes checksums.",
                    "would_change_my_mind": "A mirror benchmark showing stripped metadata.",
                    "supported_by": ["mechanism-1"],
                    "unresolved_dissent": "",
                    "confidence_basis": "one primary source",
                    "likelihood": "likely",
                    "confidence": "moderate",
                    "resolution": "single",
                }
            ],
            "state": {"settled": ["PEP 691 spec exists"], "live": [], "unknown": []},
            "key_quantities": [],
            "anticipated_questions": [],
            "common_failures": [],
        }
    )

    captured_schemas: list[dict[str, object]] = []

    class SchemaAwareCompletion:
        def __init__(self, attached: dict[str, object] | None = None) -> None:
            self.attached = attached

        def with_json_schema(self, json_schema: dict[str, object]) -> SchemaAwareCompletion:
            captured_schemas.append(json_schema)
            return SchemaAwareCompletion(attached=json_schema)

        async def __call__(self, _prompt: str) -> str:
            assert self.attached is not None
            return payload

    async def plain_completion(_prompt: str) -> str:
        return payload

    brief_one = asyncio.run(
        build_brief(
            result=study,
            completion=SchemaAwareCompletion(),
            expert_name="Schema Expert",
            corpus=corpus,
        )
    )
    assert len(captured_schemas) == 1
    assert captured_schemas[0]["properties"]["positions"]["items"]["properties"]["supported_by"]["items"]["enum"] == [
        "mechanism-1"
    ]
    assert brief_one.positions[0].supported_by == ["mechanism-1"]

    brief_two = asyncio.run(
        build_brief(
            result=study,
            completion=plain_completion,
            expert_name="Schema Expert",
            corpus=corpus,
        )
    )
    assert brief_two.orientation == "Digests appear per wheel link."
