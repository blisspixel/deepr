"""Tests for Wave 4: S2 historical diff, pre-cutoff trust ceilings, Pi conversation branching, and MCP/CLI/Web wiring."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from click.testing import CliRunner
from flask import Flask

from deepr.cli.commands.semantic.experts import expert as expert_cli
from deepr.experts.beliefs import Belief, BeliefChange, BeliefStore
from deepr.experts.brief_contracts import Position
from deepr.experts.conversation.branching import BRANCH_KIND, BRANCH_SCHEMA_VERSION, ConversationBranchManager
from deepr.experts.conversation.models import (
    BackendSelection,
    ConsultationMode,
    ConversationBounds,
    ConversationContinueRequest,
    ConversationNotFound,
    ConversationStartRequest,
    TurnExecutionResult,
    TurnState,
    TurnUsage,
)
from deepr.experts.conversation.service import ExpertConversationService
from deepr.experts.conversation.store import ExpertConversationStore
from deepr.experts.expert_layout import part_in
from deepr.experts.historical_evidence import (
    HISTORICAL_DIFF_KIND,
    HISTORICAL_DIFF_SCHEMA_VERSION,
    diff_historical_evidence,
    reconstruct_endpoint_as_of,
)
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.position_ledger import PositionLedger, record_brief
from deepr.experts.profile import ExpertProfile, ExpertStore
from deepr.mcp.expert_conversation import MCPExpertConversationTools
from deepr.mcp.expert_knowledge_tools import (
    get_expert_history_diff,
    list_expert_playbooks,
    propose_expert_playbook,
)
from deepr.mcp.request_context import (
    MCPRequestIdentity,
    bind_mcp_request_identity,
    reset_mcp_request_identity,
)
from deepr.mcp.security.scoped_keys import _FIXED_TOOL_COST_ESTIMATES_USD, _TOOL_EXPERT_ARG_KEYS
from deepr.mcp.security.tool_allowlist import ToolAllowlist, ToolCategory
from deepr.utils.atomic_io import atomic_write_json
from deepr.web.expert_v2_api import register_expert_v2_api
from tests.unit.conversation_fixtures import CompletingExecutor, expert_snapshot
from tests.unit.test_experts.history_support import record_edges_when_observed


class _FakeTurnExecutor:
    def __init__(self, reply_prefix: str = "Reply") -> None:
        self.reply_prefix = reply_prefix
        self.calls: list[str] = []

    async def execute(self, context: Any) -> TurnExecutionResult:
        self.calls.append(context.message)
        return TurnExecutionResult(
            state=TurnState.COMPLETED,
            stop_reason="completed",
            retryable=False,
            usage=TurnUsage(model_calls=1, input_tokens=40, output_tokens=20, elapsed_ms=15, cost_usd=0.0),
            artifact={
                "schema_version": "deepr-consult-v1",
                "kind": "deepr.expert.consult",
                "experts_consulted": list(context.expert_names),
                "answer": f"{self.reply_prefix}: {context.message}",
            },
        )


def test_attribution_ref_does_not_inflate_belief_trust_ceiling() -> None:
    b = Belief(
        id="b-attr-cap",
        claim="Single-source tertiary claim with compact attribution ref",
        confidence=0.95,
        domain="test",
        trust_class="tertiary",
        evidence_refs=["https://example.com/post", "attribution:speaker=Tomas;ts=14:28"],
    )
    assert b._independent_source_count() == 1
    assert b._trust_ceiling() == 0.60


def test_pre_cutoff_trust_ceiling_and_strict_historical_diff(tmp_path: Path) -> None:
    store = BeliefStore("Temporal Expert", storage_dir=tmp_path / "beliefs")
    t1 = datetime(2026, 4, 1, 0, 0, tzinfo=UTC)
    t2 = datetime(2026, 4, 10, 0, 0, tzinfo=UTC)
    t3 = datetime(2026, 4, 20, 0, 0, tzinfo=UTC)

    # b1 starts tertiary single-source at T1 (raw 0.90 -> effective 0.60),
    # gains second independent origin at T2 (effective 0.80), and becomes primary at T3 (effective 0.95).
    store.changes.extend(
        [
            BeliefChange(
                belief_id="b1",
                change_type="created",
                new_claim="API v1 defaults to sync mode",
                new_confidence=0.90,
                evidence="https://blog-a.example/v1",
                timestamp=t1,
                snapshot={"trust_class": "tertiary", "evidence_refs": ["https://blog-a.example/v1"]},
            ),
            BeliefChange(
                belief_id="b-drop",
                change_type="created",
                new_claim="Legacy flag required",
                new_confidence=0.70,
                evidence="doc:legacy",
                timestamp=t1,
                snapshot={"trust_class": "secondary", "evidence_refs": ["doc:legacy"]},
            ),
            BeliefChange(
                belief_id="b1",
                change_type="revised",
                old_claim="API v1 defaults to sync mode",
                new_claim="API v2 defaults to async mode",
                old_confidence=0.90,
                new_confidence=0.92,
                evidence="https://blog-b.example/v2",
                timestamp=t2,
                snapshot={
                    "trust_class": "tertiary",
                    "evidence_refs": ["https://blog-a.example/v1", "https://blog-b.example/v2"],
                },
            ),
            BeliefChange(
                belief_id="b-drop",
                change_type="archived",
                old_claim="Legacy flag required",
                new_claim="",
                new_confidence=0.0,
                timestamp=t2,
            ),
            BeliefChange(
                belief_id="b-new",
                change_type="created",
                new_claim="Streaming responses enabled",
                new_confidence=0.85,
                evidence="doc:release-notes",
                timestamp=t2,
                snapshot={"trust_class": "primary", "evidence_refs": ["doc:release-notes"]},
            ),
            BeliefChange(
                belief_id="b1",
                change_type="revised",
                old_claim="API v2 defaults to async mode",
                new_claim="API v2 defaults to async mode (confirmed)",
                old_confidence=0.92,
                new_confidence=0.95,
                evidence="doc:official-spec",
                timestamp=t3,
                snapshot={
                    "trust_class": "primary",
                    "evidence_refs": ["https://blog-a.example/v1", "https://blog-b.example/v2", "doc:official-spec"],
                },
            ),
        ]
    )
    store.add_edge(
        "b-new",
        "b1",
        "supports",
        provenance="doc:release-notes",
        temporal_context={"valid_from": "2026-04-10", "observed_at": t2.isoformat()},
    )
    record_edges_when_observed(store)
    store._save()

    ep_t1 = reconstruct_endpoint_as_of(store, "b1", as_of="2026-04-05T00:00:00+00:00")
    assert ep_t1["trust_class"] == "tertiary"
    assert ep_t1["independent_source_count"] == 1
    assert ep_t1["trust_ceiling"] == 0.60
    assert ep_t1["effective_confidence"] == 0.60

    ep_t2 = reconstruct_endpoint_as_of(store, "b1", as_of="2026-04-15T00:00:00+00:00")
    assert ep_t2["trust_class"] == "tertiary"
    assert ep_t2["independent_source_count"] == 2
    assert ep_t2["trust_ceiling"] == 0.80
    assert ep_t2["effective_confidence"] == 0.80

    ep_t3 = reconstruct_endpoint_as_of(store, "b1", as_of="2026-04-25T00:00:00+00:00")
    assert ep_t3["trust_class"] == "primary"
    assert ep_t3["trust_ceiling"] == 1.0
    assert ep_t3["effective_confidence"] == 0.95

    ledger = PositionLedger(expert_name="Temporal Expert")
    record_brief(
        ledger,
        [
            Position(
                question="Default execution mode?",
                stance="Sync",
                reasoning="Observed in v1.",
                would_change_my_mind="A v2 release note.",
            )
        ],
        at=t1.isoformat(),
    )
    record_brief(
        ledger,
        [
            Position(
                question="Default execution mode?",
                stance="Async",
                reasoning="Updated in v2.",
                would_change_my_mind="A v3 release note.",
            )
        ],
        at=t2.isoformat(),
    )

    diff = diff_historical_evidence(
        store,
        from_as_of="2026-04-05T00:00:00+00:00",
        to_as_of="2026-04-15T00:00:00+00:00",
        ledger=ledger,
        expert_name="Temporal Expert",
    )
    assert diff["schema_version"] == HISTORICAL_DIFF_SCHEMA_VERSION
    assert diff["kind"] == HISTORICAL_DIFF_KIND
    assert diff["cost_usd"] == 0.0
    assert diff["writes_canonical_state"] is False
    assert diff["summary"]["beliefs_added"] == 1
    assert diff["summary"]["beliefs_revised"] == 1
    assert diff["summary"]["beliefs_archived"] == 1
    assert diff["summary"]["edges_added"] == 1
    assert diff["summary"]["positions_revised"] == 1
    # Post-T2 T3 event must NOT leak into T1->T2 diff
    revised_b1 = diff["beliefs"]["revised"][0]
    assert revised_b1["after"]["claim"] == "API v2 defaults to async mode"
    assert revised_b1["after"]["effective_confidence"] == 0.80

    with pytest.raises(ValueError, match="strictly earlier"):
        diff_historical_evidence(
            store,
            from_as_of="2026-04-15T00:00:00+00:00",
            to_as_of="2026-04-05T00:00:00+00:00",
        )


@pytest.mark.asyncio
async def test_pi_style_conversation_branching_preserves_lineage_projection_and_bounds(tmp_path: Path) -> None:
    now = datetime(2026, 12, 15, 1, 0, tzinfo=UTC)
    clock_state = [now]

    def _clock() -> datetime:
        clock_state[0] = clock_state[0] + timedelta(seconds=1)
        return clock_state[0]

    store = ExpertConversationStore(tmp_path / "conversations.db", clock=_clock)
    executor = CompletingExecutor()
    service = ExpertConversationService(store, lambda: executor)

    snap = expert_snapshot()
    start_res = await service.start(
        ConversationStartRequest(
            owner_id="owner-a",
            mode=ConsultationMode.FOCUSED,
            expert_snapshots=(snap,),
            message="Turn 1: check quorum writes",
            decision_brief="Main investigation",
            idempotency_key="start-1",
            backend=BackendSelection.local("qwen3.6:27b"),
            bounds=ConversationBounds(max_turns=4, max_model_calls=4),
        )
    )
    parent_id = start_res.conversation["conversation_id"]
    cont_res = await service.continue_conversation(
        ConversationContinueRequest(
            owner_id="owner-a",
            conversation_id=parent_id,
            expected_version=start_res.conversation["version"],
            message="Turn 2: check failover",
            idempotency_key="cont-2",
        )
    )
    assert cont_res.conversation["usage"]["turns_completed"] == 2

    # Fork back at turn 1 (Pi-style branch!)
    branch = await service.fork_conversation(
        owner_id="owner-a",
        parent_conversation_id=parent_id,
        at_turn_ordinal=1,
        decision_brief="Alternate branch: read-only replicas",
        reason="Explore alternate hypothesis without mutating parent",
        idempotency_key="fork-turn1-a",
    )
    assert branch.parent_conversation_id == parent_id
    assert branch.forked_at_turn_ordinal == 1
    assert branch.replayed is False
    child_id = branch.child_conversation_id
    assert child_id != parent_id

    # Idempotent replay returns identical branch
    branch_replay = await service.fork_conversation(
        owner_id="owner-a",
        parent_conversation_id=parent_id,
        at_turn_ordinal=1,
        idempotency_key="fork-turn1-a",
    )
    assert branch_replay.child_conversation_id == child_id
    assert branch_replay.replayed is True

    # Projection verification passes 100% on forked conversation!
    proj = store.verify_projection(child_id)
    assert proj["matches"] is True, proj

    # Child inherits turn-1 usage (cannot reset bounds!) and parent stays at 2 turns
    child_state = await service.get(owner_id="owner-a", conversation_id=child_id)
    assert child_state.conversation["usage"]["turns_completed"] == 1
    assert child_state.conversation["usage"]["model_calls"] == 1
    parent_state = await service.get(owner_id="owner-a", conversation_id=parent_id)
    assert parent_state.conversation["usage"]["turns_completed"] == 2

    # Continuing child advances independently without touching parent
    child_cont = await service.continue_conversation(
        ConversationContinueRequest(
            owner_id="owner-a",
            conversation_id=child_id,
            expected_version=child_state.conversation["version"],
            message="Child turn 2: test async replica lag",
            idempotency_key="child-cont-2",
        )
    )
    assert child_cont.conversation["usage"]["turns_completed"] == 2
    assert store.verify_projection(child_id)["matches"] is True

    # Lineage listing works from both parent and child
    parent_branches = await service.list_branches(owner_id="owner-a", conversation_id=parent_id)
    child_branches = await service.list_branches(owner_id="owner-a", conversation_id=child_id)
    assert parent_branches["parent_branch"] is None
    assert len(parent_branches["child_branches"]) == 1
    assert child_branches["parent_branch"]["parent_conversation_id"] == parent_id
    assert child_branches["parent_branch"]["schema_version"] == BRANCH_SCHEMA_VERSION
    assert child_branches["parent_branch"]["kind"] == BRANCH_KIND

    # Cross-owner fork is refused with ConversationNotFound
    with pytest.raises(ConversationNotFound):
        ConversationBranchManager(store).fork_conversation(owner_id="owner-b", parent_conversation_id=parent_id)


@pytest.mark.asyncio
async def test_wave4_cli_web_v2_and_mcp_wiring(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(tmp_path / "data" / "experts"))

    expert_store = ExpertStore()
    profile = ExpertProfile(name="Wave4 Expert", description="Testing Wave 4 seams", vector_store_id="")
    expert_store.save(profile)
    directory = canonical_expert_dir(profile.name)

    t1 = datetime(2026, 6, 1, 0, 0, tzinfo=UTC)
    t2 = datetime(2026, 6, 10, 0, 0, tzinfo=UTC)
    beliefs = BeliefStore(profile.name, storage_dir=directory / "beliefs")
    beliefs.changes.extend(
        [
            BeliefChange(belief_id="b1", change_type="created", new_claim="V1", new_confidence=0.6, timestamp=t1),
            BeliefChange(
                belief_id="b1",
                change_type="revised",
                old_claim="V1",
                new_claim="V2",
                old_confidence=0.6,
                new_confidence=0.9,
                timestamp=t2,
            ),
        ]
    )
    beliefs._save()
    ledger = PositionLedger(expert_name=profile.name)
    record_brief(
        ledger,
        [Position(question="Q?", stance="S1", reasoning="R1", would_change_my_mind="Evidence.")],
        at=t1.isoformat(),
    )
    atomic_write_json(part_in(directory, "hold_history"), ledger.to_dict())

    # 1. CLI history-diff
    runner = CliRunner()
    cli_res = runner.invoke(
        expert_cli,
        [
            "history-diff",
            profile.name,
            "--from",
            "2026-06-05T00:00:00+00:00",
            "--to",
            "2026-06-15T00:00:00+00:00",
            "--json",
        ],
    )
    assert cli_res.exit_code == 0, cli_res.output
    assert json.loads(cli_res.output)["summary"]["beliefs_revised"] == 1

    # 2. Web v2 GET /api/experts/<name>/history-diff
    app = Flask(__name__)
    register_expert_v2_api(app, lambda n: (n, None), logging.getLogger("test"))
    client = app.test_client()
    r_ok = client.get("/api/experts/Wave4%20Expert/history-diff?from=2026-06-05T00:00:00Z&to=2026-06-15T00:00:00Z")
    assert r_ok.status_code == 200
    assert r_ok.get_json()["summary"]["beliefs_revised"] == 1
    r_bad = client.get("/api/experts/Wave4%20Expert/history-diff?from=2026-06-15T00:00:00Z&to=2026-06-05T00:00:00Z")
    assert r_bad.status_code == 400

    # 3. MCP knowledge + playbook + fork tools & security maps
    allowlist = ToolAllowlist()
    for tool_name in (
        "deepr_expert_history_diff",
        "deepr_list_expert_playbooks",
        "deepr_propose_expert_playbook",
        "deepr_fork_expert_conversation",
    ):
        cfg = allowlist.get_tool_config(tool_name)
        assert cfg is not None
        assert cfg.category == ToolCategory.SENSITIVE
        assert _FIXED_TOOL_COST_ESTIMATES_USD[tool_name] == 0.0
    assert _TOOL_EXPERT_ARG_KEYS["deepr_expert_history_diff"] == ("expert_name",)
    assert _TOOL_EXPERT_ARG_KEYS["deepr_list_expert_playbooks"] == ("expert_name",)
    assert _TOOL_EXPERT_ARG_KEYS["deepr_propose_expert_playbook"] == ("expert_name",)

    mcp_diff = await get_expert_history_diff(
        expert_store,
        expert_name=profile.name,
        from_as_of="2026-06-05T00:00:00+00:00",
        to_as_of="2026-06-15T00:00:00+00:00",
    )
    assert mcp_diff["summary"]["beliefs_revised"] == 1

    staged = await propose_expert_playbook(
        expert_store,
        expert_name=profile.name,
        title="Verify cutoffs",
        applicability="Historical audits",
        steps=["Inspect T1", "Compare T2"],
    )
    assert staged["executes_code"] is False
    assert staged["playbook"]["status"] == "draft"

    listed = await list_expert_playbooks(expert_store, expert_name=profile.name, status="draft")
    assert len(listed["playbooks"]) == 1

    # MCP fork tool end-to-end with owned conversation
    conv_store = ExpertConversationStore(tmp_path / "mcp_conv.db")
    conv_service = ExpertConversationService(conv_store, lambda: CompletingExecutor())
    mcp_conv = MCPExpertConversationTools(expert_store, service=conv_service)
    identity = MCPRequestIdentity.local_stdio()
    token = bind_mcp_request_identity(identity)
    try:
        started = await conv_service.start(
            ConversationStartRequest(
                owner_id=identity.owner_id,
                mode=ConsultationMode.FOCUSED,
                expert_snapshots=(expert_snapshot(),),
                message="Hello",
                idempotency_key="mcp-start-1",
                backend=BackendSelection.local("qwen3.6:27b"),
            )
        )
        forked = await mcp_conv.fork_conversation(
            conversation_id=started.conversation["conversation_id"],
            at_turn_ordinal=1,
            reason="MCP fork test",
            idempotency_key="mcp-fork-1",
        )
        assert forked["cost_usd"] == 0.0
        assert forked["branch"]["parent_conversation_id"] == started.conversation["conversation_id"]
    finally:
        reset_mcp_request_identity(token)


def test_a_belief_created_and_withdrawn_inside_the_window_is_reported(tmp_path: Path) -> None:
    """It is absent at both ends, so comparing the two ends alone lost it."""
    store = BeliefStore("Temporal Expert", storage_dir=tmp_path / "beliefs")
    start = datetime(2026, 4, 1, tzinfo=UTC)
    store.changes.extend(
        [
            BeliefChange(
                belief_id="brief",
                change_type="created",
                new_claim="The beta flag is required",
                new_confidence=0.7,
                evidence="doc:beta",
                timestamp=start + timedelta(days=2),
                snapshot={"trust_class": "secondary", "evidence_refs": ["doc:beta"]},
            ),
            BeliefChange(
                belief_id="brief",
                change_type="archived",
                old_claim="The beta flag is required",
                new_claim="The beta flag is required",
                old_confidence=0.7,
                new_confidence=0.7,
                timestamp=start + timedelta(days=5),
                snapshot={"trust_class": "secondary", "evidence_refs": ["doc:beta"]},
            ),
        ]
    )

    diff = diff_historical_evidence(
        store,
        from_as_of=start.isoformat(),
        to_as_of=(start + timedelta(days=9)).isoformat(),
        expert_name="Temporal Expert",
    )

    assert [item["belief_id"] for item in diff["beliefs"]["added_then_archived"]] == ["brief"]
    assert diff["summary"]["beliefs_added_then_archived"] == 1
    assert diff["beliefs"]["added"] == []
    assert diff["beliefs"]["archived"] == []
