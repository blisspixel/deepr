"""End-to-end wiring tests for Wave 1: compaction, takes, lint, history-pack, MCP, web v2, and next_actions."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from flask import Flask

from deepr.core.contracts import Claim, ExpertManifest
from deepr.experts.belief_edges import Edge
from deepr.experts.beliefs import Belief, BeliefChange, BeliefStore
from deepr.experts.conversation.context import build_bounded_turn_context, build_frozen_snapshot
from deepr.experts.conversation.local_executor import _evidence_catalog, _messages
from deepr.experts.conversation.models import (
    MAX_RECENT_TURNS,
    BackendSelection,
    ConsultationMode,
    ConversationBounds,
    ConversationExecutionContext,
)
from deepr.experts.conversation.service import ExpertConversationService
from deepr.experts.conversation.store import ExpertConversationStore
from deepr.experts.next_actions import build_expert_next_actions
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.profile import ExpertProfile, ExpertStore
from deepr.mcp import expert_conversation as adapter_module
from deepr.mcp.expert_conversation import MCPExpertConversationTools
from deepr.mcp.expert_knowledge_tools import get_expert_history_pack, get_expert_lint
from deepr.mcp.request_context import (
    MCPRequestIdentity,
    bind_mcp_request_identity,
    reset_mcp_request_identity,
)
from deepr.mcp.runtime_registry import create_runtime_registry
from deepr.mcp.security.scoped_keys import _FIXED_TOOL_COST_ESTIMATES_USD, _TOOL_EXPERT_ARG_KEYS
from deepr.mcp.security.tool_allowlist import ResearchMode, ToolAllowlist, ToolCategory
from deepr.web.expert_v2_api import register_expert_v2_api
from tests.unit.conversation_fixtures import CompletingExecutor, expert_snapshot
from tests.unit.test_experts.history_support import record_edges_when_observed


class _EmptyExpertStore:
    def list_all(self) -> list[Any]:
        return []


async def _local_model() -> str:
    return "fixture-local-model"


def _make_turn(index: int) -> dict[str, Any]:
    turn_id = f"turn_000000000000000{index:02d}"
    return {
        "turn_id": turn_id,
        "request": f"Question {index}",
        "artifact": {
            "direct_answer": f"Answer {index}",
            "assumptions": [f"Assumption from turn {index}"],
            "evidence": [
                {
                    "evidence_ref": f"expert:Alpha:claim_{index}",
                    "source_type": "expert_state",
                    "citation": f"Source quote for turn {index}",
                }
            ],
            "dissent": [f"Dissent recorded in turn {index}"],
            "decision_implications": [f"Proposal from turn {index}"],
            "unresolved_gaps": [f"Open gap from turn {index}"],
            "recommended_next_question": f"Follow up {index}?",
        },
    }


def _seed_historical_expert(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str = "Atlas") -> Path:
    experts_root = tmp_path / "experts"
    experts_root.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(experts_root))
    store = ExpertStore()
    profile = ExpertProfile(name=name, domain="Distributed consensus systems", vector_store_id="vs_test")
    store.save(profile)

    expert_dir = canonical_expert_dir(name)
    beliefs_dir = expert_dir / "beliefs"
    beliefs_dir.mkdir(parents=True, exist_ok=True)
    belief_store = BeliefStore(name, storage_dir=beliefs_dir)

    from deepr.utils.atomic_io import append_jsonl_durable

    b1 = Belief(
        id="b_pre",
        claim="Protocol v1 uses quorum size 3",
        confidence=0.80,
        domain="consensus",
        evidence_refs=["doc:v1"],
        created_at=datetime(2026, 1, 10, 12, 0, tzinfo=UTC),
        updated_at=datetime(2026, 1, 10, 12, 0, tzinfo=UTC),
    )
    b2 = Belief(
        id="b_anchor",
        claim="Cluster has 5 voting nodes",
        confidence=0.90,
        domain="consensus",
        evidence_refs=["doc:cluster"],
        created_at=datetime(2026, 1, 10, 12, 0, tzinfo=UTC),
        updated_at=datetime(2026, 1, 10, 12, 0, tzinfo=UTC),
    )
    belief_store.beliefs[b1.id] = b1
    belief_store.beliefs[b2.id] = b2
    for b in (b1, b2):
        ev = BeliefChange(
            belief_id=b.id,
            change_type="added",
            new_claim=b.claim,
            new_confidence=b.confidence,
            evidence=b.evidence_refs[0],
            timestamp=datetime(2026, 1, 10, 12, 0, tzinfo=UTC),
            snapshot=b.to_dict(),
        )
        belief_store.changes.append(ev)
        append_jsonl_durable(belief_store.events_path, ev.to_dict(), fsync=True)
        belief_store._snapshot.note_own_event()
    belief_store._save()

    belief_store.add_edge(
        "b_anchor",
        "b_pre",
        "supports",
        provenance="doc:v1",
        temporal_context={"observed_at": "2026-01-10T12:00:00+00:00"},
    )
    # Add a dangling edge so lint catches a real structural error too
    dangling = Edge(
        src_id="b_pre",
        dst_id="b_missing_target",
        edge_type="supports",
        temporal_contexts=[{"observed_at": "2026-01-10T12:00:00+00:00"}],
    )
    belief_store.edges[dangling.key] = dangling
    record_edges_when_observed(belief_store)

    # Post-cutoff revision (2026-03-01) that must NOT leak into as_of=2026-02-01
    b1.claim = "Protocol v2 raised quorum size to 4"
    b1.confidence = 0.95
    b1.evidence_refs.append("doc:v2")
    b1.updated_at = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)
    ev_post = BeliefChange(
        belief_id="b_pre",
        change_type="revised",
        old_claim="Protocol v1 uses quorum size 3",
        new_claim=b1.claim,
        old_confidence=0.80,
        new_confidence=0.95,
        evidence="doc:v2",
        timestamp=datetime(2026, 3, 1, 12, 0, tzinfo=UTC),
        snapshot=b1.to_dict(),
    )
    belief_store.changes.append(ev_post)
    append_jsonl_durable(belief_store.events_path, ev_post.to_dict(), fsync=True)
    belief_store._snapshot.note_own_event()
    belief_store._save()
    return expert_dir


def test_bounded_turn_context_compacts_evicted_turns_and_exposes_to_executor() -> None:
    snap = build_frozen_snapshot(
        conversation_id="conv_012345678901234567890123",
        snapshot_id="snap_1",
        expert_snapshots=(expert_snapshot(),),
        created_at=datetime(2026, 12, 14, tzinfo=UTC),
    )

    # Without eviction, compaction stays None and payload omits episode_compaction
    small = build_bounded_turn_context(
        snapshot=snap,
        decision_brief="Decide architecture",
        message="Follow up",
        recent_turn_candidates=[_make_turn(1), _make_turn(2)],
        max_context_bytes=65_536,
    )
    assert small.episode_compaction is None
    assert "episode_compaction" not in small.execution_payload()
    assert "compaction_sha256" not in small.lineage_payload()

    # With more turns than MAX_RECENT_TURNS, evicted turns are compacted deterministically
    turns = [_make_turn(i) for i in range(1, MAX_RECENT_TURNS + 3)]
    compacted = build_bounded_turn_context(
        snapshot=snap,
        decision_brief="Decide architecture",
        message="Latest question",
        recent_turn_candidates=turns,
        max_context_bytes=65_536,
    )
    assert len(compacted.recent_turns) == MAX_RECENT_TURNS
    assert compacted.episode_compaction is not None
    assert compacted.episode_compaction["schema_version"] == "deepr-episode-compaction-v1"
    assert compacted.episode_compaction["source_turn_ids"] == [turns[0]["turn_id"], turns[1]["turn_id"]]
    assert compacted.context_bytes <= 65_536
    lineage = compacted.lineage_payload()
    assert lineage["compaction_sha256"] == compacted.episode_compaction["card_sha256"]
    assert lineage["compacted_turn_ids"] == [turns[0]["turn_id"], turns[1]["turn_id"]]

    # Local executor receives compacted turns and allows citing evicted turn refs
    exec_ctx = ConversationExecutionContext(
        conversation_id="conv_012345678901234567890123",
        turn_id="turn_9999999999999999",
        attempt_id="att_1",
        mode=ConsultationMode.FOCUSED,
        expert_names=("Alpha",),
        backend=BackendSelection.local("fixture-local-model"),
        message="Latest question",
        decision_brief="Decide architecture",
        context_snapshot=snap,
        recent_turns=compacted.recent_turns,
        decision_ledger=compacted.decision_ledger,
        context_bytes=compacted.context_bytes,
        context_sha256=compacted.context_sha256,
        bounds=ConversationBounds(),
        remaining={"turns": 10, "model_calls": 10, "input_tokens": 10000, "output_tokens": 4000, "elapsed_ms": 60000},
        episode_compaction=compacted.episode_compaction,
    )
    catalog = _evidence_catalog(exec_ctx)
    assert f"prior_turn:{turns[0]['turn_id']}" in catalog
    assert "expert:Alpha:claim_1" in catalog
    messages = _messages(exec_ctx, catalog)
    assert "compacted_earlier_turns" in messages[1]["content"]


@pytest.mark.asyncio
async def test_mcp_conversation_compaction_and_takes_lifecycle(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        adapter_module,
        "compile_conversation_snapshots",
        lambda *_args, **_kwargs: (expert_snapshot(),),
    )
    executor = CompletingExecutor()
    service = ExpertConversationService(
        ExpertConversationStore(tmp_path / "conversations.db"),
        lambda: executor,
    )
    adapter = MCPExpertConversationTools(_EmptyExpertStore(), service=service, model_resolver=_local_model)

    started = await adapter.start(
        message="Should we adopt Raft or Paxos?",
        idempotency_key="start-takes-1",
        decision_brief="Select consensus protocol",
    )
    conv_id = started["conversation"]["conversation_id"]
    turn_id = started["turn"]["turn_id"]

    proposed = await adapter.propose_take(
        conversation_id=conv_id,
        source_turn_id=turn_id,
        question="Compare Raft vs Multi-Paxos tail latency under packet loss",
        gap_reason="Frozen snapshot lacks 2026 WAN benchmarks",
        plan_steps=["Collect WAN benchmarks", "Check failure recovery times", "Synthesize bounds"],
        stop_rule="Stop after 3 peer-reviewed benchmarks or $0.00 local budget",
        route="local",
        cost_ceiling_usd=0.0,
    )
    assert proposed["dispatched"] is False
    assert proposed["cost_usd"] == 0.0
    assert proposed["writes_canonical_state"] is False
    take_id = proposed["take"]["take_id"]
    assert proposed["take"]["state"] == "proposed"

    listed = await adapter.list_takes(conversation_id=conv_id)
    assert listed["cost_usd"] == 0.0
    assert len(listed["takes"]) == 1
    assert listed["takes"][0]["take_id"] == take_id

    compacted = await adapter.compact(conversation_id=conv_id)
    assert compacted["schema_version"] == "deepr-episode-compaction-v1"
    assert compacted["writes_canonical_state"] is False
    assert compacted["cost_usd"] == 0.0
    assert compacted["source_turn_ids"] == [turn_id]
    assert compacted["source_take_ids"] == [take_id]
    assert len(compacted["sections"]["takes"]) == 1

    # Cross-owner isolation blocks compaction, listing, and decline
    other = MCPRequestIdentity(
        owner_id="other-owner",
        transport="stdio",
        authentication="local",
        authenticated=True,
        peer_is_loopback=True,
    )
    token = bind_mcp_request_identity(other)
    try:
        denied = await adapter.compact(conversation_id=conv_id)
        assert denied["error"]["code"] == "not_found"
        denied_takes = await adapter.list_takes(conversation_id=conv_id)
        assert denied_takes["error"]["code"] == "not_found"
    finally:
        reset_mcp_request_identity(token)

    declined = await adapter.decline_take(
        conversation_id=conv_id,
        take_id=take_id,
        reason="Out of current sprint scope",
    )
    assert declined["take"]["state"] == "declined"
    assert declined["take"]["stop_reason"] == "Out of current sprint scope"
    assert declined["cost_usd"] == 0.0


@pytest.mark.asyncio
async def test_belief_scope_does_not_open_unrelated_ledger(tmp_path, monkeypatch):
    from click.testing import CliRunner

    from deepr.cli.main import cli
    from deepr.experts.expert_layout import part_in
    from deepr.mcp.expert_knowledge_tools import get_expert_history_diff

    _seed_historical_expert(tmp_path, monkeypatch, name="Atlas")
    path = part_in(canonical_expert_dir("Atlas"), "hold_history")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{", encoding="utf-8")
    start, end = "2026-02-01T00:00:00Z", "2026-04-01T00:00:00Z"
    store = ExpertStore()
    app = Flask(__name__)
    register_expert_v2_api(app, lambda raw: (raw, None), app.logger)
    client = app.test_client()
    for command, args, query, handler, dates in (
        ("history-pack", ["--as-of", start], {"as_of": start}, get_expert_history_pack, {"observed_until": start}),
        (
            "history-diff",
            ["--from", start, "--to", end],
            {"from": start, "to": end},
            get_expert_history_diff,
            {"from_as_of": start, "to_as_of": end},
        ),
    ):
        mcp = await handler(store, expert_name="Atlas", belief_ref="b_pre", **dates)
        assert mcp.get("packet_boundary", "").startswith("strict_historical"), mcp
        web = client.get(f"/api/experts/Atlas/{command}", query_string={**query, "belief_ref": "b_pre"})
        assert web.status_code == 200
        local = CliRunner().invoke(cli, ["expert", command, "Atlas", *args, "--belief", "b_pre", "--json"])
        assert local.exit_code == 0, local.output
        for packet in (mcp, web.get_json(), json.loads(local.output)):
            assert packet["packet_boundary"] == mcp["packet_boundary"]
            assert "positions" not in packet
        assert client.get(f"/api/experts/Atlas/{command}", query_string=query).status_code == 400
    assert path.read_bytes() == b"{"


@pytest.mark.asyncio
async def test_mcp_lint_and_history_pack_tools_and_security_policies(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _seed_historical_expert(tmp_path, monkeypatch, name="Atlas")
    store = ExpertStore()

    lint_result = await get_expert_lint(store, expert_name="Atlas")
    assert lint_result["schema_version"] == "deepr-knowledge-lint-v1"
    assert lint_result["cost_usd"] == 0.0
    assert lint_result["writes_canonical_state"] is False
    assert lint_result["ok"] is False
    assert lint_result["counts_by_code"]["dangling_edge"] == 1

    missing_lint = await get_expert_lint(store, expert_name="DoesNotExist")
    assert missing_lint["error_code"] == "EXPERT_NOT_FOUND"

    # Strict S2 boundary: as_of 2026-02-01 must see v1 claim/confidence, NOT v2 from 2026-03-01
    hist = await get_expert_history_pack(
        store,
        expert_name="Atlas",
        observed_until="2026-02-01T00:00:00+00:00",
        belief_ref="b_pre",
    )
    assert hist["packet_boundary"] == "strict_historical"
    assert hist["cost_usd"] == 0.0
    assert hist["writes_canonical_state"] is False
    assert hist["matched_belief"]["claim"] == "Protocol v1 uses quorum size 3"
    assert hist["matched_belief"]["confidence"] == pytest.approx(0.80)
    assert hist["edges"][0]["target"]["claim"] == "Protocol v1 uses quorum size 3"

    bad_hist = await get_expert_history_pack(store, expert_name="Atlas", observed_until="not-a-date")
    assert bad_hist["error_code"] == "INVALID_TEMPORAL_FILTER"

    # Verify registry, allowlist, and scoped-key bindings for all 6 new MCP tools
    registry = create_runtime_registry()
    new_tools = (
        "deepr_lint_expert",
        "deepr_expert_history_pack",
        "deepr_compact_expert_conversation",
        "deepr_propose_expert_take",
        "deepr_list_expert_takes",
        "deepr_decline_expert_take",
    )
    read_only = ToolAllowlist(mode=ResearchMode.READ_ONLY)
    standard = ToolAllowlist(mode=ResearchMode.STANDARD)
    unrestricted = ToolAllowlist(mode=ResearchMode.UNRESTRICTED)
    for name in new_tools:
        assert registry.get(name) is not None, f"Missing schema for {name}"
        cfg = standard._tools[name]
        assert cfg.category is ToolCategory.SENSITIVE
        assert not read_only.is_allowed(name)
        assert standard.require_confirmation(name)
        assert unrestricted.is_allowed(name)
        assert _FIXED_TOOL_COST_ESTIMATES_USD[name] == 0.0

    assert _TOOL_EXPERT_ARG_KEYS["deepr_lint_expert"] == ("expert_name",)
    assert _TOOL_EXPERT_ARG_KEYS["deepr_expert_history_pack"] == ("expert_name",)


def test_web_v2_lint_and_history_pack_routes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _seed_historical_expert(tmp_path, monkeypatch, name="Atlas")
    app = Flask(__name__)
    register_expert_v2_api(app, lambda raw: (raw, None), app.logger)
    client = app.test_client()

    # Missing expert -> 404
    assert client.get("/api/experts/UnknownExpert/lint").status_code == 404
    assert client.get("/api/experts/UnknownExpert/history-pack?as_of=2026-02-01T00:00:00Z").status_code == 404

    # Lint route -> 200 with dangling edge finding
    lint_resp = client.get("/api/experts/Atlas/lint")
    assert lint_resp.status_code == 200
    lint_json = lint_resp.get_json()
    assert lint_json["schema_version"] == "deepr-knowledge-lint-v1"
    assert lint_json["counts_by_code"]["dangling_edge"] == 1
    assert lint_json["writes_canonical_state"] is False

    # History-pack validation errors -> 400
    assert client.get("/api/experts/Atlas/history-pack").status_code == 400
    assert client.get("/api/experts/Atlas/history-pack?as_of=bad-date").status_code == 400

    # History-pack strict S2 boundary -> 200
    hp_resp = client.get("/api/experts/Atlas/history-pack?as_of=2026-02-01T00:00:00Z&belief_ref=b_pre")
    assert hp_resp.status_code == 200
    hp_json = hp_resp.get_json()
    assert hp_json["packet_boundary"] == "strict_historical"
    assert hp_json["cost_usd"] == 0.0
    assert hp_json["writes_canonical_state"] is False
    assert hp_json["matched_belief"]["claim"] == "Protocol v1 uses quorum size 3"


def test_next_actions_surfaces_lint_findings_when_provided() -> None:
    profile = ExpertProfile(
        name="Atlas",
        domain="Distributed consensus systems",
        vector_store_id="vs_test",
        knowledge_cutoff_date=datetime.now(UTC),
    )
    manifest = ExpertManifest(
        expert_name="Atlas",
        domain="Distributed consensus systems",
        claims=[
            Claim(
                id="c1", domain="Distributed consensus systems", statement="Quorum requires majority", confidence=0.85
            )
        ],
    )
    baseline = build_expert_next_actions(profile, manifest, has_attested_blueprint=True)
    assert all(a["id"] != "inspect_lint_findings" for a in baseline["next_actions"])

    with_lint = build_expert_next_actions(
        profile,
        manifest,
        has_attested_blueprint=True,
        lint_summary={"error": 2, "warning": 1},
    )
    lint_actions = [a for a in with_lint["next_actions"] if a["id"] == "inspect_lint_findings"]
    assert len(lint_actions) == 1
    assert lint_actions[0]["priority"] == 2
    assert lint_actions[0]["command_argv"] == [["deepr", "expert", "lint", "Atlas"]]
