"""Unit tests for Wave 5 specialist identity, shift review, and wiki preservation (#417)."""

from __future__ import annotations

import pytest

from deepr.experts.brief_contracts import ExpertBrief, Position
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.expert_profile_card import (
    ExpertProfile,
    rename_chosen_name,
    resolve_specialist_mention,
    review_shift_proposal,
    stage_shift_proposal,
)
from deepr.experts.knowledge_wiki import write_knowledge_view
from deepr.experts.study_contracts import LensOutcome, StudyFinding, StudyResult
from deepr.utils.atomic_io import atomic_write_text


def test_resolve_specialist_mention_guards_against_ambiguous_display_names():
    alpha = ExpertProfile(expert_name="NetworkOps", chosen_name="Hazel", standpoint="Check keys.")
    beta = ExpertProfile(expert_name="StorageOps", chosen_name="Hazel", standpoint="Check WAL.")
    gamma = ExpertProfile(expert_name="CostOps", chosen_name="Silas", standpoint="Cap spend.")

    by_key = resolve_specialist_mention("NetworkOps", [alpha, beta, gamma])
    assert by_key["status"] == "resolved"
    assert by_key["matched_by"] == "stable_key"
    assert by_key["expert_name"] == "NetworkOps"

    by_unique = resolve_specialist_mention("Silas", [alpha, beta, gamma])
    assert by_unique["status"] == "resolved"
    assert by_unique["matched_by"] == "unique_chosen_name"
    assert by_unique["expert_name"] == "CostOps"

    ambiguous = resolve_specialist_mention("  hazel ", [alpha, beta, gamma])
    assert ambiguous["status"] == "ambiguous"
    assert ambiguous["expert_name"] == ""
    assert ambiguous["candidates"] == ["NetworkOps", "StorageOps"]


def test_rename_chosen_name_keeps_stable_key_portrait_and_blocks_collisions():
    profile = ExpertProfile(
        expert_name="NetworkOps",
        chosen_name="Hazel",
        standpoint="Require explicit retry keys on Windows.",
        appearance="Quiet surveyor holding brass calipers by dawn light.",
        voice="Concise, numerical, restrained.",
    )
    renamed = rename_chosen_name(
        profile,
        "Rowan",
        taken_names=["Silas", "Cairn"],
        reason="Disambiguate from colleague Hazel.",
        at="2026-12-22T00:00:00+00:00",
    )
    assert renamed.expert_name == "NetworkOps"
    assert renamed.chosen_name == "Rowan"
    assert renamed.appearance == profile.appearance
    assert any("Hazel -> Rowan" in q for q in renamed.open_questions)

    with pytest.raises(ValueError, match="collides"):
        rename_chosen_name(
            profile,
            "  SILAS ",
            taken_names=["Silas"],
            reason="Test collision",
            at="2026-12-22T00:00:00+00:00",
        )


def test_shift_proposal_separates_style_from_substantive_advice_and_rejects_drift():
    profile = ExpertProfile(
        expert_name="PolicyOps",
        chosen_name="Silas",
        standpoint="Maintain 24h retry hold when cluster quorum is unverified.",
        voice="Formal operational prose.",
    )

    style_prop = stage_shift_proposal(
        profile,
        at="2026-12-22T01:00:00+00:00",
        change_kind="style",
        proposed_standpoint=profile.standpoint,
        because="Adopt shorter bulleted sentences.",
    )
    after_style, style_decision = review_shift_proposal(
        profile, style_prop, approved=True, reviewer_note="voice polish ok", proposed_voice="Short direct sentences."
    )
    assert style_decision.status == "approved"
    assert after_style.voice == "Short direct sentences."
    assert after_style.standpoint == profile.standpoint
    assert after_style.shifts == []

    # Unsupported memo inference rejected by reviewer: leaves standpoint & shifts untouched.
    drift_prop = stage_shift_proposal(
        profile,
        at="2026-12-22T02:00:00+00:00",
        change_kind="substantive_advice",
        proposed_standpoint="Remove retry hold due to uniform memo panic.",
        supporting_passages=("Uniform memo notes blue shirts.",),
        uncertainty="No operational telemetry.",
        because="Inferred panic from uniform color.",
    )
    after_reject, reject_decision = review_shift_proposal(
        after_style, drift_prop, approved=False, reviewer_note="Unsupported inference from irrelevant memo."
    )
    assert reject_decision.status == "rejected"
    assert after_reject.standpoint == profile.standpoint
    assert after_reject.shifts == []

    # Warranted scoped correction approved: appends shift and updates standpoint.
    real_prop = stage_shift_proposal(
        profile,
        at="2026-12-22T03:00:00+00:00",
        change_kind="substantive_advice",
        proposed_standpoint="Extend retry hold only after 52s WAL TRUNCATE pause is ruled out.",
        supporting_passages=("Benchmark B4 recorded 52s WAL TRUNCATE pause.",),
        uncertainty="Tested on single primary node only.",
        because="Observed 52s WAL pause outlasts 45s lease.",
    )
    after_accept, accept_decision = review_shift_proposal(
        after_reject, real_prop, approved=True, reviewer_note="Verified benchmark B4.", corpus_fingerprint="fp-2"
    )
    assert accept_decision.status == "approved"
    assert "52s WAL TRUNCATE" in after_accept.standpoint
    assert len(after_accept.shifts) == 1
    assert after_accept.shifts[0].was == profile.standpoint


def test_knowledge_wiki_renders_profile_shifts_and_preserves_authored_notes(tmp_path):
    expert_dir = tmp_path / "experts" / "PolicyOps"
    corpus = CorpusStore("PolicyOps", storage_dir=expert_dir / "corpus")
    entry, _ = corpus.add(
        "Benchmark B4 measured a 52-second WAL TRUNCATE pause.",
        origin_key="bench.example/b4",
        title="Benchmark B4",
        fetched_at="2026-12-22T00:00:00Z",
    )
    finding = StudyFinding(
        lens="failure",
        axis="interrogation",
        kind="evidence",
        title="WAL pause",
        finding_id="f_wal",
        payload={"summary": "52s WAL TRUNCATE pause exceeds 45s lease."},
        corpus_shas=[entry.sha256],
        grounded_anchor_count=1,
    )
    study = StudyResult(
        expert_name="PolicyOps",
        started_at="2026-12-22T01:00:00Z",
        outcomes=[LensOutcome(lens="failure", axis="interrogation", status="ok", findings=[finding])],
    )
    brief = ExpertBrief(
        expert_name="PolicyOps",
        orientation="Rule out WAL pauses before retry.",
        positions=[
            Position(
                question="When are retries safe?",
                stance="Only when lease > 52s or idempotency key is set.",
                reasoning="B4 shows 52s WAL pause.",
                would_change_my_mind="WAL patch cutting pause below 5s.",
                supported_by=["f_wal"],
            )
        ],
    )
    authored_path = expert_dir / "knowledge" / "authored_notes.md"
    authored_text = "# Local operator note\nKeep B4 baseline pinned; unrelated PRIVATE_PEER_SECRET stays outside.\n"
    atomic_write_text(authored_path, authored_text)

    profile = ExpertProfile(
        expert_name="PolicyOps",
        chosen_name="Silas",
        voice="Direct prose.",
        standpoint="Lease must exceed WAL pause.",
    )
    profile.record_shift(
        at="2026-12-22T03:00:00+00:00",
        was="Static 45s lease suffices.",
        now="Lease must exceed 52s WAL pause.",
        because="Benchmark B4 measurement",
        fingerprint="fp-b4",
    )
    index_path = write_knowledge_view(
        expert_dir,
        study=study,
        brief=brief,
        entries=[entry],
        history=None,
        profile_card=profile.to_dict(),
    )
    rendered = index_path.read_text(encoding="utf-8")
    assert "## Identity and perspective shifts" in rendered
    assert "### Recorded standpoint shifts" in rendered
    assert "Static 45s lease suffices." in rendered
    assert "## Authored notes" in rendered
    assert "../../authored_notes.md" in rendered
    assert authored_path.read_text(encoding="utf-8") == authored_text
