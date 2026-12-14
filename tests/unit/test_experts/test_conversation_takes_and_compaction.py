"""Tests for #386 expert-conversation takes and 9-section episode compaction."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from deepr.experts.conversation import (
    BackendSelection,
    ConversationBounds,
    ConversationContinueRequest,
    ConversationStartRequest,
    ConversationTakeManager,
    ExpertConversationService,
    ExpertConversationStore,
    ExpertSnapshotInput,
    ResearchProposal,
    TakeJobReceipt,
    TakeReturnSummary,
    TakeState,
    build_episode_compaction_card,
)
from deepr.experts.conversation.models import ConsultationMode, ConversationError, ErrorCode, sha256_json
from tests.unit.conversation_fixtures import CompletingExecutor


class _Clock:
    def __init__(self) -> None:
        self.current = datetime(2026, 12, 14, 16, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        self.current += timedelta(seconds=1)
        return self.current


def _snapshot_input(name: str = "Systems Expert", version: str = "v1") -> ExpertSnapshotInput:
    packet = {
        "expert": {"name": name, "version": version},
        "claims": [{"id": f"c-{version}", "claim": f"fact-{version}"}],
    }
    return ExpertSnapshotInput(
        expert_name=name,
        state_sha256=sha256_json(packet),
        source_position=f"snapshot:{version}",
        packet=packet,
    )


def _proposal(question: str = "Audit Bus B failover under thermal spikes", ceiling: float = 0.50) -> ResearchProposal:
    return ResearchProposal(
        question=question,
        gap_reason="Frozen snapshot only covers night-shift routing, not failover behavior.",
        plan_steps=(
            "Inspect Bus B failover spec.",
            "Compare thermal alert thresholds across revisions.",
            "Document unverified gaps and limits.",
        ),
        route="local",
        cost_ceiling_usd=ceiling,
        stop_rule="Stop after 3 primary sources or ceiling reached.",
    )


async def _start_conversation(
    db_path: Path, clock: _Clock
) -> tuple[ExpertConversationStore, ExpertConversationService, Any]:
    store = ExpertConversationStore(db_path, clock=clock)
    executor = CompletingExecutor()
    service = ExpertConversationService(store, lambda: executor)
    started = await service.start(
        ConversationStartRequest(
            owner_id="owner-1",
            idempotency_key="start-1",
            message="What does our frozen snapshot know about Bus B routing?",
            decision_brief="Decide whether firmware R4 is safe to deploy.",
            mode=ConsultationMode.FOCUSED,
            expert_snapshots=(_snapshot_input("reliability_engineering", "v1"),),
            backend=BackendSelection.local("qwen2.5:14b"),
            bounds=ConversationBounds(max_turns=10, max_model_calls=20, max_cost_usd=0.0),
        )
    )
    return store, service, started


@pytest.mark.asyncio
async def test_take_proposal_admit_edit_budget_isolation_return_replay_and_absorb(tmp_path: Path) -> None:
    """Covers all 5 acceptance criteria of issue #386."""
    db_path = tmp_path / "conversations.db"
    clock = _Clock()
    store, service, started = await _start_conversation(db_path, clock)
    conv_id = started.conversation["conversation_id"]
    turn_id = started.turn["turn_id"]
    original_snapshot_id = started.conversation["context_snapshot_id"]

    takes = ConversationTakeManager(store)

    # AC1: Proposing creates no job, reservation, or provider call.
    submitted_calls: list[dict[str, Any]] = []

    def submitter(proposal: ResearchProposal, ceiling: float, lineage: dict[str, str]) -> TakeJobReceipt:
        idx = len(submitted_calls) + 1
        submitted_calls.append({"proposal": proposal, "ceiling": ceiling, "lineage": lineage})
        return TakeJobReceipt(
            job_id=f"job-take-{idx}",
            reservation_id=f"res-take-{idx}",
            reserved_ceiling_usd=ceiling,
        )

    prop1 = _proposal("Initial unedited question", ceiling=0.80)
    take1 = takes.propose_take(
        owner_id="owner-1",
        conversation_id=conv_id,
        source_turn_id=turn_id,
        proposal=prop1,
    )
    assert take1.state is TakeState.PROPOSED
    assert take1.job_id is None
    assert take1.reservation_id is None
    assert submitted_calls == []

    # Declined proposal also creates no job or reservation.
    declined = takes.propose_take(
        owner_id="owner-1",
        conversation_id=conv_id,
        source_turn_id=turn_id,
        proposal=_proposal("Low-priority tangent", ceiling=0.20),
    )
    declined = takes.decline_take(owner_id="owner-1", take_id=declined.take_id)
    assert declined.state is TakeState.DECLINED
    assert declined.job_id is None
    assert submitted_calls == []

    # AC1 + AC2: Edited proposal admits the edited version, bounded by parent budget (0.60 < 0.80).
    edited1 = _proposal("Edited question: verify Bus B failover latency", ceiling=0.80)
    admitted1 = takes.admit_take(
        owner_id="owner-1",
        take_id=take1.take_id,
        parent_budget_usd=0.60,
        job_submitter=submitter,
        edited_proposal=edited1,
    )
    assert admitted1.state is TakeState.ADMITTED
    assert admitted1.active_proposal.question == "Edited question: verify Bus B failover latency"
    assert admitted1.effective_ceiling_usd == pytest.approx(0.60)
    assert admitted1.job_id == "job-take-1"
    assert admitted1.reservation_id == "res-take-1"
    assert submitted_calls[0]["proposal"].question == edited1.question
    assert submitted_calls[0]["lineage"]["conversation_id"] == conv_id
    assert submitted_calls[0]["lineage"]["source_snapshot_id"] == original_snapshot_id

    # AC2: Exhausting take 1's budget stops take 1, NOT the parent conversation.
    exhausted1 = takes.record_budget_exhausted(
        owner_id="owner-1",
        take_id=admitted1.take_id,
        actual_cost_usd=0.25,
    )
    assert exhausted1.state is TakeState.BUDGET_EXHAUSTED
    # Parent conversation stays open and can continue against the frozen snapshot.
    turn2 = await service.continue_conversation(
        ConversationContinueRequest(
            owner_id="owner-1",
            conversation_id=conv_id,
            expected_version=started.conversation["version"],
            idempotency_key="turn-2",
            message="Continue discussing while take 1 stopped on budget.",
        )
    )
    assert turn2.conversation["state"] == "open"
    assert turn2.conversation["context_snapshot_id"] == original_snapshot_id

    # AC5: Two concurrent takes from the same conversation keep separate lineage, budgets, and return posts.
    # Remaining parent budget after take1 settled at $0.25 is $1.00 - $0.25 = $0.75.
    take_a = takes.propose_take(
        owner_id="owner-1",
        conversation_id=conv_id,
        source_turn_id=turn2.turn["turn_id"],
        proposal=_proposal("Concurrent take A: thermal sensor calibration", ceiling=0.40),
    )
    take_b = takes.propose_take(
        owner_id="owner-1",
        conversation_id=conv_id,
        source_turn_id=turn2.turn["turn_id"],
        proposal=_proposal("Concurrent take B: Bus B electrical isolation", ceiling=0.50),
    )
    admitted_a = takes.admit_take(
        owner_id="owner-1",
        take_id=take_a.take_id,
        parent_budget_usd=1.00,
        job_submitter=submitter,
    )
    admitted_b = takes.admit_take(
        owner_id="owner-1",
        take_id=take_b.take_id,
        parent_budget_usd=1.00,
        job_submitter=submitter,
    )
    assert admitted_a.effective_ceiling_usd == pytest.approx(0.40)
    # Parent remaining after take1 (0.25) + take_a (0.40) is 0.35 -> bounds take_b's 0.50 ceiling to 0.35!
    assert admitted_b.effective_ceiling_usd == pytest.approx(0.35)
    assert admitted_a.job_id != admitted_b.job_id
    assert admitted_a.reservation_id != admitted_b.reservation_id

    # AC3: Settle take A with spend matching settlement, survive restart, and do not duplicate on replay.
    summary_a = TakeReturnSummary(
        headline="Thermal sensors drift <0.2C over 12 months.",
        key_points=("Calibration log covers 40 units.", "Bus B threshold margin is 4.5C."),
        unverified_notes=("Single vendor datasheet; field endurance test not yet published.",),
        actual_cost_usd=0.18,
        cost_ceiling_usd=0.40,
        report_ref="reports/job-take-2/report.md",
    )
    # Mismatched spend vs settlement must be rejected.
    with pytest.raises(ConversationError) as mismatch:
        takes.settle_and_post_return(
            owner_id="owner-1",
            take_id=admitted_a.take_id,
            summary=summary_a,
            settled_cost_usd=0.22,
        )
    assert mismatch.value.code is ErrorCode.INVALID_REQUEST

    post_a = takes.settle_and_post_return(
        owner_id="owner-1",
        take_id=admitted_a.take_id,
        summary=summary_a,
        settled_cost_usd=0.18,
    )
    assert post_a.status == "ready_for_review"
    assert post_a.replayed is False
    assert post_a.summary.to_dict()["spend_line"] == "$0.1800 / $0.4000"

    # Settle concurrent take B separately.
    summary_b = TakeReturnSummary(
        headline="Bus B uses opto-isolated differential transceivers.",
        key_points=("Isolation rating is 2.5kV.",),
        unverified_notes=("Preprint bench test only.",),
        actual_cost_usd=0.12,
        cost_ceiling_usd=0.35,
        report_ref="reports/job-take-3/report.md",
    )
    post_b = takes.settle_and_post_return(
        owner_id="owner-1",
        take_id=admitted_b.take_id,
        summary=summary_b,
        settled_cost_usd=0.12,
    )
    assert post_b.return_post_id != post_a.return_post_id

    # Simulate full process restart: reopen store and take manager from disk.
    reopened_store = ExpertConversationStore(db_path, clock=clock)
    reopened_takes = ConversationTakeManager(reopened_store)
    posts_after_restart = reopened_takes.list_return_posts(owner_id="owner-1", conversation_id=conv_id)
    assert [p.return_post_id for p in posts_after_restart] == [post_a.return_post_id, post_b.return_post_id]

    # Replay settlement after restart -> idempotent, zero duplicate return post!
    replayed_a = reopened_takes.settle_and_post_return(
        owner_id="owner-1",
        take_id=admitted_a.take_id,
        summary=summary_a,
        settled_cost_usd=0.18,
    )
    assert replayed_a.replayed is True
    assert replayed_a.return_post_id == post_a.return_post_id
    assert len(reopened_takes.list_return_posts(owner_id="owner-1", conversation_id=conv_id)) == 2

    # AC4: Expert snapshot used by later turns stays unchanged until explicit absorb.
    reopened_service = ExpertConversationService(reopened_store, lambda: CompletingExecutor())
    turn3 = await reopened_service.continue_conversation(
        ConversationContinueRequest(
            owner_id="owner-1",
            conversation_id=conv_id,
            expected_version=turn2.conversation["version"],
            idempotency_key="turn-3",
            message="Check snapshot before explicit absorb.",
        )
    )
    assert turn3.conversation["context_snapshot_id"] == original_snapshot_id
    assert reopened_takes.list_snapshot_forks(owner_id="owner-1", conversation_id=conv_id) == []

    # Explicit host absorb records a snapshot fork (old -> new snapshot id).
    absorbed_events: list[str] = []
    fork = reopened_takes.absorb_take(
        owner_id="owner-1",
        take_id=admitted_a.take_id,
        new_expert_snapshots=(_snapshot_input("reliability_engineering", "v2"),),
        absorb_fn=lambda rec: absorbed_events.append(rec.take_id),
    )
    assert absorbed_events == [admitted_a.take_id]
    assert fork.parent_snapshot_id == original_snapshot_id
    assert fork.new_snapshot_id != original_snapshot_id
    assert reopened_takes.get_take(owner_id="owner-1", take_id=admitted_a.take_id).state is TakeState.ABSORBED
    assert len(reopened_takes.list_snapshot_forks(owner_id="owner-1", conversation_id=conv_id)) == 1


@pytest.mark.asyncio
async def test_structured_episode_compaction_card_has_9_sections_and_bounds_bytes(tmp_path: Path) -> None:
    db_path = tmp_path / "conversations.db"
    clock = _Clock()
    store, _service, started = await _start_conversation(db_path, clock)
    conv_id = started.conversation["conversation_id"]
    turn = started.turn
    takes_mgr = ConversationTakeManager(store)
    take = takes_mgr.propose_take(
        owner_id="owner-1",
        conversation_id=conv_id,
        source_turn_id=turn["turn_id"],
        proposal=_proposal("Check Bus B failover", ceiling=0.25),
    )
    snapshot = store.get_snapshot(owner_id="owner-1", conversation_id=conv_id)

    card = build_episode_compaction_card(
        conversation_id=conv_id,
        snapshot=snapshot,
        decision_brief="Decide whether firmware R4 is safe to deploy.",
        turns=[turn],
        host_confirmed_decisions=[{"decision": "Keep Bus B enabled for night shifts", "confirmed_by": "host"}],
        takes=[take],
        return_posts=[],
        max_bytes=8192,
    )
    payload = card.to_dict()
    assert payload["schema_version"] == "deepr-episode-compaction-v1"
    assert payload["writes_canonical_state"] is False
    assert set(payload["sections"].keys()) == {
        "goal",
        "frozen_snapshot",
        "host_confirmed_decisions",
        "decision_proposals",
        "bounded_evidence_quotes",
        "assumptions",
        "dissent",
        "open_questions",
        "takes",
    }
    assert payload["sections"]["bounded_evidence_quotes"][0]["source_turn_id"] == turn["turn_id"]
    assert len(payload["sections"]["bounded_evidence_quotes"][0]["quote_sha256"]) == 64
    assert payload["sections"]["takes"][0]["take_id"] == take.take_id
    assert payload["card_bytes"] <= 8192

    # Tight byte cap trims low-priority tails cleanly without crashing.
    tiny = build_episode_compaction_card(
        conversation_id=conv_id,
        snapshot=snapshot,
        decision_brief="Short goal",
        turns=[turn],
        takes=[take],
        max_bytes=512,
    )
    assert tiny.card_bytes <= 512 or tiny.truncated_sections
