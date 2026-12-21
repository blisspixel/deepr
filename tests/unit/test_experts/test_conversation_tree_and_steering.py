"""Tests for Pi-style conversation trees, revision-pinned branch handoffs, and durable steering queues."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from click.testing import CliRunner

from deepr.cli.commands.semantic.experts import expert as expert_cli
from deepr.experts.conversation.models import (
    BackendSelection,
    ConsultationMode,
    ConversationBounds,
    ConversationContinueRequest,
    ConversationError,
    ConversationNotFound,
    ConversationStartRequest,
    ErrorCode,
    IdempotencyConflict,
    VersionConflict,
)
from deepr.experts.conversation.service import ExpertConversationService
from deepr.experts.conversation.steering import (
    MAX_PENDING_QUEUE_ITEMS,
    MAX_QUEUED_MESSAGE_CHARS,
    ConversationSteeringQueue,
    QueueItemState,
    QueueMessageKind,
)
from deepr.experts.conversation.store import ExpertConversationStore
from deepr.experts.conversation.tree import (
    BRANCH_HANDOFF_KIND,
    BRANCH_HANDOFF_SCHEMA_VERSION,
    TREE_KIND,
    TREE_SCHEMA_VERSION,
    render_conversation_tree,
)
from deepr.experts.profile import ExpertProfile, ExpertStore
from deepr.mcp.expert_conversation import MCPExpertConversationTools
from deepr.mcp.request_context import (
    MCPRequestIdentity,
    bind_mcp_request_identity,
    reset_mcp_request_identity,
)
from tests.unit.conversation_fixtures import CompletingExecutor, expert_snapshot


def _make_clock() -> Any:
    current = datetime(2026, 12, 21, 10, 0, tzinfo=UTC)

    def _next() -> datetime:
        nonlocal current
        current = current + timedelta(seconds=1)
        return current

    return _next


@pytest.mark.asyncio
async def test_conversation_tree_and_branch_handoff_revision_pinning(tmp_path: Path) -> None:
    store = ExpertConversationStore(tmp_path / "conversations.db", clock=_make_clock())
    executor = CompletingExecutor()
    service = ExpertConversationService(store, lambda: executor)

    started = await service.start(
        ConversationStartRequest(
            owner_id="owner-a",
            mode=ConsultationMode.FOCUSED,
            expert_snapshots=(expert_snapshot(),),
            message="Turn 1: check quorum retries",
            decision_brief="Root objective",
            idempotency_key="root-1",
            backend=BackendSelection.local("qwen3.6:27b"),
            bounds=ConversationBounds(max_turns=6, max_model_calls=6),
        )
    )
    root_id = started.conversation["conversation_id"]
    t2 = await service.continue_conversation(
        ConversationContinueRequest(
            owner_id="owner-a",
            conversation_id=root_id,
            expected_version=started.conversation["version"],
            message="Turn 2: analyze lease expiry",
            idempotency_key="root-2",
        )
    )
    assert t2.conversation["usage"]["turns_completed"] == 2

    handoff = await service.branch_handoff(
        owner_id="owner-a",
        conversation_id=root_id,
        at_turn_ordinal=1,
        max_bytes=2048,
    )
    assert handoff["schema_version"] == BRANCH_HANDOFF_SCHEMA_VERSION
    assert handoff["kind"] == BRANCH_HANDOFF_KIND
    assert handoff["writes_canonical_state"] is False
    assert handoff["cost_usd"] == 0.0
    assert handoff["cutoff_ordinal"] == 1
    assert handoff["snapshot_sha256"]
    assert handoff["roster_hash"]
    assert "Turn" in handoff["decision_brief_markdown"] or "Branch Handoff" in handoff["decision_brief_markdown"]
    assert len(handoff["decision_brief_markdown"].encode("utf-8")) <= 2048

    branch = await service.fork_conversation(
        owner_id="owner-a",
        parent_conversation_id=root_id,
        at_turn_ordinal=1,
        decision_brief=handoff["decision_brief_markdown"],
        reason="Test alternate quorum timeout",
        idempotency_key="fork-child-1",
    )
    child_id = branch.child_conversation_id

    tree = await service.get_tree(owner_id="owner-a", conversation_id=child_id)
    assert tree["schema_version"] == TREE_SCHEMA_VERSION
    assert tree["kind"] == TREE_KIND
    assert tree["writes_canonical_state"] is False
    assert tree["cost_usd"] == 0.0
    assert tree["root_conversation_id"] == root_id
    assert tree["focus_conversation_id"] == child_id
    assert tree["active_path"] == [root_id, child_id]
    assert tree["node_count"] == 2
    assert tree["root"]["children"][0]["is_focus"] is True
    assert tree["root"]["children"][0]["parent_edge"]["forked_at_turn_ordinal"] == 1

    rendered = render_conversation_tree(tree)
    assert root_id in rendered
    assert f"{child_id}" in rendered
    assert "(fork@t1: Test alternate quorum timeout)" in rendered
    assert "*focus" in rendered
    rendered.encode("cp1252")

    with pytest.raises(ConversationError) as bad_ord:
        await service.branch_handoff(owner_id="owner-a", conversation_id=root_id, at_turn_ordinal=99)
    assert bad_ord.value.code is ErrorCode.INVALID_REQUEST

    with pytest.raises(ConversationNotFound):
        await service.get_tree(owner_id="owner-b", conversation_id=root_id)

    closed = await asyncio_close(service, root_id=root_id)
    assert closed.conversation["state"] == "closed"
    purged_tree = await service.get_tree(owner_id="owner-a", conversation_id=root_id)
    assert purged_tree["root"]["content_deleted"] is True


async def asyncio_close(service: ExpertConversationService, *, root_id: str) -> Any:
    current = await service.get(owner_id="owner-a", conversation_id=root_id)
    return await service.delete_content(
        owner_id="owner-a",
        conversation_id=root_id,
        expected_version=current.conversation["version"],
    )


@pytest.mark.asyncio
async def test_steering_queue_priority_idempotency_and_failure_release(tmp_path: Path) -> None:
    store = ExpertConversationStore(tmp_path / "conversations.db", clock=_make_clock())
    executor = CompletingExecutor()
    service = ExpertConversationService(store, lambda: executor)

    started = await service.start(
        ConversationStartRequest(
            owner_id="owner-a",
            mode=ConsultationMode.FOCUSED,
            expert_snapshots=(expert_snapshot(),),
            message="Turn 1: initial question",
            idempotency_key="start-1",
            backend=BackendSelection.local("qwen3.6:27b"),
            bounds=ConversationBounds(max_turns=6, max_model_calls=6),
        )
    )
    conv_id = started.conversation["conversation_id"]
    version = started.conversation["version"]

    follow_1 = await service.queue_message(
        owner_id="owner-a",
        conversation_id=conv_id,
        message="Follow up 1",
        kind=QueueMessageKind.FOLLOW_UP,
        idempotency_key="q-f1",
    )
    follow_replay = await service.queue_message(
        owner_id="owner-a",
        conversation_id=conv_id,
        message="Follow up 1",
        kind="follow_up",
        idempotency_key="q-f1",
    )
    assert follow_replay.item_id == follow_1.item_id
    assert follow_replay.replayed is True

    with pytest.raises(IdempotencyConflict):
        await service.queue_message(
            owner_id="owner-a",
            conversation_id=conv_id,
            message="Mutated text",
            kind="follow_up",
            idempotency_key="q-f1",
        )

    steer_1 = await service.queue_message(
        owner_id="owner-a",
        conversation_id=conv_id,
        message="Urgent steer constraint",
        kind=QueueMessageKind.STEER,
        idempotency_key="q-s1",
    )
    listed = await service.list_queued_messages(owner_id="owner-a", conversation_id=conv_id)
    assert [item.item_id for item in listed] == [steer_1.item_id, follow_1.item_id]

    # Wrong expected_version must preserve queued head item as pending without silent loss.
    with pytest.raises(VersionConflict):
        await service.continue_next_queued(
            owner_id="owner-a",
            conversation_id=conv_id,
            expected_version=version + 10,
            idempotency_key="dispatch-conflict",
        )
    after_conflict = await service.list_queued_messages(owner_id="owner-a", conversation_id=conv_id)
    assert [item.state for item in after_conflict] == [QueueItemState.PENDING, QueueItemState.PENDING]

    # Next dispatch drains steer ahead of follow_up.
    completed_item, op_result = await service.continue_next_queued(
        owner_id="owner-a",
        conversation_id=conv_id,
        expected_version=version,
        idempotency_key="dispatch-1",
    )
    assert completed_item is not None and op_result is not None
    assert completed_item.item_id == steer_1.item_id
    assert completed_item.state is QueueItemState.COMPLETED
    assert completed_item.dispatched_turn_id == op_result.turn["turn_id"]

    cancelled = await service.cancel_queued_message(
        owner_id="owner-a",
        conversation_id=conv_id,
        item_id=follow_1.item_id,
    )
    assert cancelled.state is QueueItemState.CANCELLED
    assert await service.list_queued_messages(owner_id="owner-a", conversation_id=conv_id) == []

    # Queue validation: oversized text, max pending capacity, and cross-owner refusal.
    with pytest.raises(ConversationError):
        await service.queue_message(
            owner_id="owner-a",
            conversation_id=conv_id,
            message="x" * (MAX_QUEUED_MESSAGE_CHARS + 1),
            kind="follow_up",
            idempotency_key="q-huge",
        )

    queue = ConversationSteeringQueue(store)
    for idx in range(MAX_PENDING_QUEUE_ITEMS):
        queue.enqueue(
            owner_id="owner-a",
            conversation_id=conv_id,
            message=f"Pending item {idx}",
            kind="follow_up",
            idempotency_key=f"cap-{idx}",
        )
    with pytest.raises(ConversationError) as full_err:
        queue.enqueue(
            owner_id="owner-a",
            conversation_id=conv_id,
            message="Overflow item",
            kind="follow_up",
            idempotency_key="cap-overflow",
        )
    assert full_err.value.code is ErrorCode.INVALID_REQUEST

    with pytest.raises(ConversationNotFound):
        queue.list_queue(owner_id="owner-b", conversation_id=conv_id)


@pytest.mark.asyncio
async def test_mcp_and_cli_tree_and_queue_tools(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(tmp_path / "data" / "experts"))

    expert_store = ExpertStore()
    profile = ExpertProfile(name="reliability_engineering", description="Testing tree & queue MCP", vector_store_id="")
    expert_store.save(profile)

    store = ExpertConversationStore()
    service = ExpertConversationService(store, CompletingExecutor)
    mcp_tools = MCPExpertConversationTools(
        expert_store,
        service=service,
        model_resolver=_async_local_model,
    )

    token = bind_mcp_request_identity(MCPRequestIdentity.local_stdio())
    try:
        started = await mcp_tools.start(
            message="Turn 1 for MCP tree",
            idempotency_key="mcp-start-1",
            experts=["reliability_engineering"],
        )
        assert started["conversation"]["state"] == "open", started
        conv_id = started["conversation"]["conversation_id"]
        queued = await mcp_tools.queue_message(
            conversation_id=conv_id,
            message="Follow-up constraint",
            kind="steer",
            idempotency_key="mcp-q-1",
        )
        assert "item" in queued, queued
        assert queued["item"]["kind"] == "steer"
        assert queued["cost_usd"] == 0.0
        assert queued["writes_canonical_state"] is False

        queue_list = await mcp_tools.list_queue(conversation_id=conv_id)
        assert len(queue_list["items"]) == 1
        assert queue_list["items"][0]["item_id"] == queued["item"]["item_id"]

        tree_res = await mcp_tools.get_tree(conversation_id=conv_id)
        assert tree_res["tree"]["root_conversation_id"] == conv_id
        assert tree_res["cost_usd"] == 0.0
    finally:
        reset_mcp_request_identity(token)

    runner = CliRunner()
    cli_res = runner.invoke(expert_cli, ["conversation-tree", conv_id, "--json"])
    assert cli_res.exit_code == 0, cli_res.output
    parsed = json.loads(cli_res.output)
    assert parsed["root_conversation_id"] == conv_id

    missing_res = runner.invoke(expert_cli, ["conversation-tree", "conv_missing_00000000000000000000"])
    assert missing_res.exit_code == 2


async def _async_local_model() -> str:
    return "qwen3.6:27b"
