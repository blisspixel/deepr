"""Council consultation behavior.

Consult should prefer the expert's stored belief context over a new live agent
loop. The live path remains a fallback for experts with no stored beliefs.
"""

from __future__ import annotations

import asyncio
import json
import threading
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from deepr.core.contracts import ExpertOriginalIdea
from deepr.experts.beliefs import Belief, BeliefStore
from deepr.experts.chat_backends import ExpertChatResult
from deepr.experts.consult_lifecycle import ConsultLifecycleLockTimeoutError
from deepr.experts.council import ExpertCouncil, ExpertPerspective
from deepr.experts.council_synthesis_runtime import LOCAL_SYNTHESIS_CONTEXT_TOKENS
from deepr.experts.maker_checker import VERIFIED_ASSURANCES, assurance_short_label
from deepr.experts.metacognition import MetaCognitionTracker
from deepr.experts.profile import ExpertProfile, ExpertStore
from deepr.experts.semantic_model_gate import _mark_zero_dollar_client
from deepr.observability.cost_ledger import CostLedger


@pytest.mark.asyncio
async def test_select_experts_uses_normalized_profile_terms():
    store = ExpertStore()
    store.save(
        ExpertProfile(
            name="AI Agent Harnesses",
            vector_store_id="vs-harness",
            domain="agent harnesses",
            description="agent loop and context engineering for long-running systems",
        )
    )
    store.save(
        ExpertProfile(
            name="AI Cost Optimization",
            vector_store_id="vs-cost",
            domain="cost optimization",
            description="provider billing and cache economics",
        )
    )

    selected = await ExpertCouncil().select_experts("agentic loop context reliability", max_experts=1)

    assert selected == [{"name": "AI Agent Harnesses", "domain": "agent harnesses"}]


@pytest.mark.asyncio
async def test_wide_fanout_drops_zero_overlap_experts():
    """A wide auto-fan-out must stay relevant, not pad with unrelated experts."""
    store = ExpertStore()
    store.save(
        ExpertProfile(
            name="Temporal Knowledge Graphs",
            vector_store_id="vs-tkg",
            domain="temporal graphs",
            description="valid time transaction time bitemporal beliefs",
        )
    )
    store.save(
        ExpertProfile(
            name="Coffee Brewing",
            vector_store_id="vs-coffee",
            domain="coffee",
            description="espresso pourover grind ratio",
        )
    )

    # Ceiling now allows 10, but only one expert overlaps the query.
    selected = await ExpertCouncil().select_experts("bitemporal valid time graphs", max_experts=10)

    assert [exp["name"] for exp in selected] == ["Temporal Knowledge Graphs"]


@pytest.mark.asyncio
async def test_fanout_falls_back_when_nothing_overlaps():
    """If no expert overlaps, consult is still given the available roster, not nothing."""
    store = ExpertStore()
    store.save(
        ExpertProfile(
            name="Coffee Brewing",
            vector_store_id="vs-coffee",
            domain="coffee",
            description="espresso pourover grind ratio",
        )
    )

    selected = await ExpertCouncil().select_experts("quantum chromodynamics lattice", max_experts=10)

    assert [exp["name"] for exp in selected] == ["Coffee Brewing"]


@pytest.mark.asyncio
async def test_consult_queries_experts_with_bounded_concurrency(monkeypatch):
    active = 0
    peak_active = 0

    async def fake_query(self, query, exp, per_expert_budget, progress_callback, agent_identity):
        nonlocal active, peak_active
        active += 1
        peak_active = max(peak_active, active)
        await asyncio.sleep(0.01)
        active -= 1
        return ExpertPerspective(
            expert_name=exp["name"],
            domain=exp.get("domain", ""),
            response=f"{exp['name']} perspective",
            cost=0.0,
        )

    monkeypatch.setattr("deepr.experts.council.MAX_COUNCIL_CONCURRENCY", 2)
    monkeypatch.setattr(ExpertCouncil, "_query_expert", fake_query)

    council = ExpertCouncil(
        synthesis_client=_mark_zero_dollar_client(SimpleNamespace(), capacity_source="local"),
        synthesis_provider="local",
        allow_live_fallback=False,
    )
    experts = [{"name": f"Expert {idx}", "domain": "validation"} for idx in range(6)]

    with patch.object(council, "_synthesise", new_callable=AsyncMock) as synth:
        synth.return_value = {"text": "bounded synthesis", "agreements": [], "disagreements": [], "cost": 0.0}
        result = await council.consult("Validate bounded fanout.", experts=experts, budget=1.0)

    assert peak_active == 2
    assert active == 0
    assert [perspective["expert_name"] for perspective in result["perspectives"]] == [
        "Expert 0",
        "Expert 1",
        "Expert 2",
        "Expert 3",
        "Expert 4",
        "Expert 5",
    ]
    assert result["total_cost"] == 0.0


@pytest.mark.asyncio
async def test_progress_notification_offloads_sync_callback_from_event_loop():
    event_loop_thread = threading.get_ident()
    callback_threads: list[int] = []

    def callback(_name, _status):
        callback_threads.append(threading.get_ident())

    await ExpertCouncil._notify(callback, "Expert", "querying")

    assert callback_threads
    assert callback_threads[0] != event_loop_thread


@pytest.mark.asyncio
async def test_progress_notification_reraises_lifecycle_errors():
    def callback(_name, _status):
        raise ConsultLifecycleLockTimeoutError()

    with pytest.raises(ConsultLifecycleLockTimeoutError):
        await ExpertCouncil._notify(callback, "Expert", "querying")


@pytest.mark.asyncio
async def test_progress_notification_keeps_ordinary_callback_errors_best_effort():
    def callback(_name, _status):
        raise ValueError("display callback failed")

    await ExpertCouncil._notify(callback, "Expert", "querying")


@pytest.mark.asyncio
async def test_lifecycle_progress_failure_cancels_sibling_council_work(monkeypatch):
    sibling_entered = asyncio.Event()
    sibling_cancelled = asyncio.Event()

    async def fake_query(self, query, exp, per_expert_budget, progress_callback, agent_identity):
        del self, query, per_expert_budget, progress_callback, agent_identity
        if exp["name"] == "Guard Failure":
            await sibling_entered.wait()
            raise ConsultLifecycleLockTimeoutError()
        sibling_entered.set()
        try:
            await asyncio.Event().wait()
        finally:
            sibling_cancelled.set()

    monkeypatch.setattr(ExpertCouncil, "_query_expert", fake_query)
    council = ExpertCouncil(
        synthesis_client=_mark_zero_dollar_client(SimpleNamespace(), capacity_source="local"),
        synthesis_provider="local",
        allow_live_fallback=False,
    )
    experts = [
        {"name": "Guard Failure", "domain": "validation"},
        {"name": "Sibling", "domain": "validation"},
    ]

    with (
        patch.object(council, "_synthesise", new_callable=AsyncMock) as synth,
        pytest.raises(ConsultLifecycleLockTimeoutError),
    ):
        await council.consult("Validate lifecycle failure propagation.", experts=experts, budget=0.0)

    assert sibling_cancelled.is_set()
    synth.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "duplicate_name",
    ["ai agent harnesses", "ai_agent_harnesses"],
    ids=["case", "slug"],
)
async def test_consult_rejects_duplicate_canonical_experts_before_dispatch(duplicate_name):
    council = ExpertCouncil(synthesis_provider="local", allow_live_fallback=False)
    experts = [
        {"name": "AI Agent Harnesses", "domain": "agent harnesses"},
        {"name": duplicate_name, "domain": "agent harnesses"},
    ]

    with patch.object(council, "_query_expert") as query_expert:
        with patch(
            "deepr.mcp.state.async_dispatcher.AsyncTaskDispatcher",
            side_effect=AssertionError("duplicate roster reached dispatcher construction"),
        ) as dispatcher_type:
            with pytest.raises(ValueError, match="Duplicate expert roster entry"):
                await council.consult("Validate the harness.", experts=experts, budget=0.0)

    query_expert.assert_not_called()
    dispatcher_type.assert_not_called()


@pytest.mark.asyncio
async def test_consult_uses_stored_beliefs_before_live_session():
    store = BeliefStore("Grounded Cost Expert")
    belief = Belief(
        claim="Prompt caching cost models must separate cache creation tokens from cache read tokens.",
        confidence=0.92,
        evidence_refs=["https://platform.claude.com/docs/en/build-with-claude/prompt-caching"],
        domain="provider economics",
        trust_class="secondary",
    )
    store.add_belief(belief, check_conflicts=False)

    council = ExpertCouncil()
    experts = [{"name": "Grounded Cost Expert", "domain": "provider economics"}]

    with patch("deepr.experts.chat.start_chat_session", side_effect=AssertionError("live session should not start")):
        with patch.object(council, "_synthesise", new_callable=AsyncMock) as synth:
            synth.return_value = {"text": "Grounded answer", "agreements": [], "disagreements": [], "cost": 0.001}
            result = await council.consult("How should prompt cache cost be modeled?", experts=experts, budget=1.0)

    perspective = result["perspectives"][0]
    assert perspective["cost"] == 0.0
    assert perspective["context"] == {
        "source": "belief_store",
        "selection": "query_overlap",
        "selection_note": "Selected stored beliefs by query-token overlap, then confidence.",
        "beliefs_available": 1,
        "beliefs_included": 1,
        "belief_ids": [belief.id],
        "beliefs_verified": 0,
        "matched_terms": ["cache", "cost", "prompt"],
        "invalidations_included": 0,
        "invalidation_belief_ids": [],
    }
    assert "Stored belief perspective for Grounded Cost Expert." in perspective["response"]
    assert "cache creation tokens" in perspective["response"]
    assert "https://platform.claude.com/docs/en/build-with-claude/prompt-caching" in perspective["response"]


def test_stored_perspective_read_does_not_migrate_or_write_expert_storage():
    from deepr.experts.paths import canonical_expert_dir

    name = "Legacy Read Only Consult Expert"
    expert_dir = canonical_expert_dir(name)
    belief_file = expert_dir / "beliefs" / "beliefs.json"
    belief_file.parent.mkdir(parents=True)

    first = Belief(
        id="belief-a",
        claim="Bounded queues prevent unbounded work accumulation.",
        confidence=0.9,
        domain="agent reliability",
        contradictions_with=["belief-b"],
        decay_rate=0.0,
    )
    second = Belief(
        id="belief-b",
        claim="Unbounded queues are acceptable for every workload.",
        confidence=0.4,
        domain="agent reliability",
        contradictions_with=["belief-a"],
        decay_rate=0.0,
    )
    belief_file.write_text(
        json.dumps(
            {
                "beliefs": {
                    first.id: first.to_dict(),
                    second.id: second.to_dict(),
                },
                "changes": [],
            }
        ),
        encoding="utf-8",
    )

    def snapshot() -> dict[str, bytes | None]:
        return {
            path.relative_to(expert_dir).as_posix(): None if path.is_dir() else path.read_bytes()
            for path in expert_dir.rglob("*")
        }

    before = snapshot()
    council = ExpertCouncil(synthesis_provider="local", allow_live_fallback=False)

    with patch.object(BeliefStore, "_save", side_effect=AssertionError("consult read attempted a write")):
        with patch("deepr.experts.beliefs.BeliefStore", wraps=BeliefStore) as store_type:
            perspective = council.load_stored_perspective(
                "How do bounded queues improve agent reliability?",
                name,
                "agent reliability",
            )

    assert perspective is not None
    assert perspective.context["source"] == "belief_store"
    store_type.assert_called_once_with(name, read_only=True, read_path=belief_file)
    assert snapshot() == before
    assert "edges" not in json.loads(belief_file.read_text(encoding="utf-8"))


def test_compact_file_refs_preserve_spaces_without_rendering_multiline_data():
    assert ExpertCouncil._compact_refs(
        [
            "report:file:field notes.md",
            "A quoted excerpt",
            "report:file:two\nlines.md",
            "report:file:two\tcolumns.md",
            "report:file:field notes.md",
        ]
    ) == ["report:file:field notes.md"]


def test_stored_perspective_discloses_grounding_assurance():
    """A verified belief is annotated for the synthesis model; unverified is not.

    This is disclosure, not a gate: every belief that clears query overlap is
    still selected and rendered. The grounding stamp only adds a label the model
    can weigh, and the stronger cross-vendor level stays distinct from the weaker
    same-vendor one. An unverified belief carries no label (its absence is the
    truthful signal), so the packet never invents a verdict it does not have.
    """
    beliefs = [
        Belief(
            claim="Cache read tokens are billed at a fraction of input token price.",
            confidence=0.90,
            domain="cache pricing",
            trust_class="secondary",
            grounding_assurance="cross_vendor",
        ),
        Belief(
            claim="Cache creation tokens carry a one-time write premium.",
            confidence=0.88,
            domain="cache pricing",
            trust_class="secondary",
            grounding_assurance="same_vendor_fresh_context",
        ),
        Belief(
            claim="Cache entries expire on a rolling five minute window.",
            confidence=0.70,
            domain="cache pricing",
            trust_class="tertiary",
            grounding_assurance="unverified",
        ),
    ]

    perspective = ExpertCouncil().build_stored_perspective(
        "How is cache pricing structured?",
        "Cache Pricing Expert",
        "cache pricing",
        beliefs,
    )

    assert perspective is not None
    lines = perspective.response.splitlines()

    def line_for(fragment: str) -> str:
        return next(line for line in lines if fragment in line)

    # Each label sits on its own belief's line (bound to the claim, not just
    # present somewhere), and the two verified levels stay distinct.
    assert "cross-vendor verified" in line_for("Cache read tokens are billed")
    assert "same-vendor verified" in line_for("Cache creation tokens carry")
    # The unverified belief is still selected and rendered, just carrying no
    # label - its absence is the honest signal, not a fabricated "unverified".
    assert "verified" not in line_for("rolling five minute window")
    # The structured payload exposes the corroborated count (of included beliefs)
    # for programmatic hosts, without dropping the unverified one.
    assert perspective.context["beliefs_included"] == 3
    assert perspective.context["beliefs_verified"] == 2
    assert set(perspective.context["belief_ids"]) == {belief.id for belief in beliefs}


def test_synthesis_prompt_defines_verified_labels():
    """The synthesis model must be told what each verified label means.

    Disclosure only has teeth if the model can read the annotation. Every label
    the packet can emit (assurance_short_label) must appear, defined, in the
    synthesis system prompt; this pins the two together so a future wording
    change on one side cannot silently leave the model with an undefined term.
    """
    from deepr.experts.council import _SYNTHESIS_SYSTEM_PROMPT

    for level in VERIFIED_ASSURANCES:
        label = assurance_short_label(level)
        assert label, f"verified level {level!r} produced an empty label"
        assert label in _SYNTHESIS_SYSTEM_PROMPT, f"{label!r} is not defined in the synthesis prompt"


def test_stored_perspective_discloses_recent_invalidations():
    """Retired claims must be labeled non-current in the consult packet.

    Forgetting-aware memory research and TKG invalidation practice both require
    that synthesis see retired history without treating it as live belief.
    """
    from types import SimpleNamespace

    from deepr.experts.council import ExpertCouncil

    active = Belief(
        claim="Valid-time and transaction-time are distinct axes.",
        confidence=0.9,
        domain="temporal knowledge graphs",
        trust_class="secondary",
    )
    invalidations = [
        SimpleNamespace(
            belief_id="old-1",
            change_type="archived",
            old_claim="Knowledge graphs need only one timestamp.",
            new_claim="",
            reason="contradicted by bi-temporal evidence",
            invalidated_at=None,
        )
    ]
    perspective = ExpertCouncil().build_stored_perspective(
        "What should change after a single-timestamp claim is invalidated?",
        "Temporal Knowledge Graphs",
        "temporal knowledge graphs",
        [active],
        recent_invalidations=invalidations,
    )
    assert perspective is not None
    assert "Recently invalidated or superseded claims" in perspective.response
    assert "[invalidated] Knowledge graphs need only one timestamp." in perspective.response
    assert "not current" in perspective.response
    assert perspective.context["invalidations_included"] == 1
    assert perspective.context["invalidation_belief_ids"] == ["old-1"]


@pytest.mark.asyncio
async def test_consult_context_includes_read_only_self_model_focus():
    ExpertStore().save(
        ExpertProfile(
            name="Self Modeling Consult Expert",
            vector_store_id="vs-self-model",
            domain="agent harnesses",
            installed_skills=["consult-review"],
        )
    )
    store = BeliefStore("Self Modeling Consult Expert")
    store.add_belief(
        Belief(
            claim="Consult traces should carry bounded current-focus metadata.",
            confidence=0.9,
            domain="agent harnesses",
            trust_class="secondary",
        ),
        check_conflicts=False,
    )

    council = ExpertCouncil()
    with patch.object(council, "_synthesise", new_callable=AsyncMock) as synth:
        synth.return_value = {"text": "Grounded answer", "agreements": [], "disagreements": [], "cost": 0.0}
        result = await council.consult(
            "How should consult traces carry focus?",
            experts=[{"name": "Self Modeling Consult Expert", "domain": "agent harnesses"}],
            budget=1.0,
        )

    self_model = result["perspectives"][0]["context"]["self_model"]
    assert self_model["schema_version"] == "deepr-expert-self-model-v1"
    assert self_model["kind"] == "deepr.expert.self_model"
    assert self_model["status"] == "available"
    assert self_model["contract"]["read_only"] is True
    assert self_model["contract"]["cost_usd"] == 0.0
    assert self_model["current_focus_packet"]["selected_beliefs"][0]["statement"] == (
        "Consult traces should carry bounded current-focus metadata."
    )
    assert "deepr expert why" in self_model["current_focus_packet"]["allowed_tools"]


@pytest.mark.asyncio
async def test_consult_includes_original_ideas_as_labeled_perspective_state():
    tracker = MetaCognitionTracker("Original Idea Council Expert")
    tracker.promote_original_idea_candidate(
        ExpertOriginalIdea.create(
            "Statistical planning before synthesis",
            statement="Expert councils should name random variables, priors, and disconfirming signals.",
            origin="consult trace review",
            rationale="Structured math turns creative advice into verifiable plans.",
            uncertainty="Some domains may not have numeric evidence yet.",
            assumptions=["The synthesis model preserves labeled perspective state."],
            implications=["Host agents can compare candidate plans more rigorously."],
            expected_observations=["Consult artifacts include measurable acceptance criteria."],
            disconfirming_signals=["Reviewers rate the math block as low signal."],
            priority=5,
            confidence=0.82,
        ),
        proposal_id="proposal_original_idea_council",
        evidence_refs=["consult_trace:trace_2"],
    )

    council = ExpertCouncil(allow_live_fallback=False)
    with patch.object(council, "_synthesise", new_callable=AsyncMock) as synth:
        synth.return_value = {"text": "Original idea synthesis", "agreements": [], "disagreements": [], "cost": 0.0}
        result = await council.consult(
            "How should expert councils plan mathematically?",
            experts=[{"name": "Original Idea Council Expert", "domain": "agent planning"}],
            budget=1.0,
        )

    perspective = result["perspectives"][0]
    assert perspective["confidence"] == 0.82
    assert perspective["context"]["source"] == "perspective_state"
    assert perspective["context"]["selection"] == "original_ideas_only"
    assert perspective["context"]["original_ideas_included"] == 1
    assert perspective["context"]["perspective_state"]["original_ideas"][0]["authority"] == "perspective_state"
    assert "planning inputs, not verified external facts" in perspective["response"]
    assert "random variables, priors, and disconfirming signals" in perspective["response"]


@pytest.mark.asyncio
async def test_consult_uses_high_confidence_fallback_when_query_terms_do_not_match():
    store = BeliefStore("Grounded Harness Expert")
    store.add_belief(
        Belief(
            claim="Long-running agent harnesses need file-backed progress artifacts and incremental checkpoints.",
            confidence=0.91,
            domain="agent harnesses",
            trust_class="secondary",
        ),
        check_conflicts=False,
    )

    council = ExpertCouncil()
    experts = [{"name": "Grounded Harness Expert", "domain": "agent harnesses"}]

    with patch.object(council, "_synthesise", new_callable=AsyncMock) as synth:
        synth.return_value = {"text": "Fallback answer", "agreements": [], "disagreements": [], "cost": 0.001}
        result = await council.consult("What changed in provider billing?", experts=experts, budget=1.0)

    response = result["perspectives"][0]["response"]
    assert result["perspectives"][0]["context"]["selection"] == "confidence_fallback"
    assert result["perspectives"][0]["context"]["matched_terms"] == []
    assert "No direct stored-belief overlap found" in response
    assert "file-backed progress artifacts" in response


@pytest.mark.asyncio
async def test_consult_gates_requested_live_session_fallback_before_chat_dispatch():
    council = ExpertCouncil(allow_live_fallback=True)
    experts = [{"name": "Live Context Expert", "domain": "general"}]

    with patch("deepr.experts.chat.start_chat_session", new_callable=AsyncMock) as start:
        with patch.object(council, "_synthesise", new_callable=AsyncMock) as synth:
            synth.return_value = {"text": "Live synthesis", "agreements": [], "disagreements": [], "cost": 0.001}
            result = await council.consult("Question without stored beliefs", experts=experts, budget=1.0)

    start.assert_not_called()
    assert result["perspectives"][0]["cost"] == 0.0
    assert result["perspectives"][0]["context"] == {
        "source": "live_metered_fallback_gated",
        "live_metered_fallback": False,
    }


@pytest.mark.asyncio
async def test_consult_blocks_live_session_fallback_when_disabled():
    council = ExpertCouncil(allow_live_fallback=False)
    experts = [{"name": "No Stored Context Expert", "domain": "general"}]

    with patch("deepr.experts.chat.start_chat_session", side_effect=AssertionError("live session should not start")):
        with patch.object(council, "_synthesise", new_callable=AsyncMock) as synth:
            synth.return_value = {
                "text": "No valid perspectives to synthesise.",
                "agreements": [],
                "disagreements": [],
                "cost": 0.0,
            }
            result = await council.consult("Question without stored beliefs", experts=experts, budget=1.0)

    perspective = result["perspectives"][0]
    assert perspective["confidence"] == 0.0
    assert perspective["cost"] == 0.0
    assert perspective["context"] == {
        "source": "no_stored_context",
        "live_metered_fallback": False,
    }


@pytest.mark.asyncio
async def test_no_context_consult_includes_self_model_when_profile_exists():
    ExpertStore().save(
        ExpertProfile(
            name="No Context Self Model Expert",
            vector_store_id="",
            domain="empty domain",
            installed_skills=[],
        )
    )
    council = ExpertCouncil(allow_live_fallback=False)

    with patch("deepr.experts.chat.start_chat_session", side_effect=AssertionError("live session should not start")):
        with patch.object(council, "_synthesise", new_callable=AsyncMock) as synth:
            synth.return_value = {
                "text": "No valid perspectives to synthesise.",
                "agreements": [],
                "disagreements": [],
                "cost": 0.0,
            }
            result = await council.consult(
                "Question without stored beliefs",
                experts=[{"name": "No Context Self Model Expert", "domain": "empty domain"}],
                budget=1.0,
            )

    context = result["perspectives"][0]["context"]
    assert context["source"] == "no_stored_context"
    assert context["self_model"]["schema_version"] == "deepr-expert-self-model-v1"
    assert context["self_model"]["blocked_capability_count"] >= 2
    assert context["self_model"]["current_focus_packet"]["selected_beliefs"] == []


@pytest.mark.asyncio
async def test_synthesis_parser_keeps_disagreements_separate():
    text = """### 1. SYNTHESIS:
Unified answer.

### 2. AGREEMENTS:
- Shared point
- **Callable Role**: Deepr is a callable knowledge role.

### 3. DISAGREEMENTS:
- Divergent point
"""

    class FakeCompletions:
        async def create(self, **kwargs):
            assert "reasoning_effort" not in kwargs
            assert "extra_body" not in kwargs
            prompt = kwargs["messages"][1]["content"]
            assert "Include quantitative analysis only" in prompt
            assert "EXECUTION PLAN" in prompt
            assert "DISAGREEMENTS" in prompt
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=text))],
                usage=SimpleNamespace(prompt_tokens=100, completion_tokens=50),
            )

    fake_client = _mark_zero_dollar_client(
        SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions())),
        capacity_source="plan_quota:test",
    )

    result = await ExpertCouncil(
        synthesis_client=fake_client,
        synthesis_model="gpt-5.2",
        synthesis_provider="plan_quota:test",
    )._synthesise(
        "q",
        [ExpertPerspective(expert_name="A", domain="d", response="r")],
        budget=0.0,
    )

    assert result["agreements"] == ["Shared point", "Callable Role: Deepr is a callable knowledge role."]
    assert result["disagreements"] == ["Divergent point"]
    assert result["tokens_input"] == 0
    assert result["tokens_output"] == 0


@pytest.mark.asyncio
async def test_synthesis_injected_local_client_has_zero_cost():
    text = """### SYNTHESIS:
Local answer.

### AGREEMENTS:
- Local agreement
"""

    class Native:
        async def complete(self, request):
            assert request.model == "qwen-local"
            assert request.extra["num_ctx"] == LOCAL_SYNTHESIS_CONTEXT_TOKENS
            assert request.extra["max_tokens"] == 8000
            assert request.extra["think"] is False
            prompt = request.messages[1]["content"]
            assert prompt == request.messages[1]["content"]
            assert prompt.index("AGREEMENTS") < prompt.index("SYNTHESIS")
            assert "only when the supplied evidence supports it" in prompt
            return ExpertChatResult(message=SimpleNamespace(content=text), stop_reason="stop")

    fake_client = _mark_zero_dollar_client(Native(), capacity_source="local")

    result = await ExpertCouncil(
        synthesis_client=fake_client,
        synthesis_model="qwen-local",
        synthesis_provider="local",
    )._synthesise(
        "q",
        [ExpertPerspective(expert_name="A", domain="d", response="r")],
        budget=1.0,
    )

    assert result["cost"] == 0.0
    assert result["agreements"] == ["Local agreement"]
    assert result["cost_estimated"] is False
    assert result["stop_reason"] == "stop"
    assert result["synthesis_status"] == "completed"


@pytest.mark.asyncio
async def test_plan_synthesis_does_not_receive_local_reasoning_control():
    class FakeCompletions:
        async def create(self, **kwargs):
            assert "reasoning_effort" not in kwargs
            assert "extra_body" not in kwargs
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(content="### SYNTHESIS:\nPlan answer."),
                        finish_reason="stop",
                    )
                ],
                usage=None,
            )

    fake_client = _mark_zero_dollar_client(
        SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions())),
        capacity_source="plan_quota:codex",
    )
    result = await ExpertCouncil(
        synthesis_client=fake_client,
        synthesis_model="codex",
        synthesis_provider="plan_quota:codex",
    )._synthesise(
        "q",
        [ExpertPerspective(expert_name="A", domain="d", response="r")],
        budget=0.0,
    )

    assert result["text"] == "### SYNTHESIS:\nPlan answer."
    assert result["cost"] == 0.0
    assert result["synthesis_status"] == "completed"


@pytest.mark.asyncio
async def test_owned_synthesis_rejects_unproven_client_before_call():
    calls = 0

    class FakeCompletions:
        async def create(self, **_kwargs):
            nonlocal calls
            calls += 1
            raise AssertionError("unproven zero-dollar client dispatched")

    client = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))
    council = ExpertCouncil(
        synthesis_client=client,
        synthesis_model="qwen-local",
        synthesis_provider="local",
    )

    with pytest.raises(ValueError, match="zero-dollar capacity proof"):
        await council._synthesise(
            "q",
            [ExpertPerspective(expert_name="A", domain="d", response="r")],
            budget=0.0,
        )

    assert calls == 0


@pytest.mark.asyncio
async def test_owned_synthesis_rejects_capacity_proof_for_another_source():
    client = _mark_zero_dollar_client(
        SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace())),
        capacity_source="local",
    )
    council = ExpertCouncil(
        synthesis_client=client,
        synthesis_model="codex",
        synthesis_provider="plan_quota:codex",
    )

    with pytest.raises(ValueError, match="does not match the declared source"):
        await council._synthesise(
            "q",
            [ExpertPerspective(expert_name="A", domain="d", response="r")],
            budget=0.0,
        )


@pytest.mark.asyncio
async def test_openai_shape_output_limit_is_reported_as_truncated():
    text = """### AGREEMENTS:
- Shared point

### DISAGREEMENTS:
- Unresolved dissent

### SYNTHESIS:
Partial answer
"""

    class Native:
        async def complete(self, request):
            assert request.extra["num_ctx"] == LOCAL_SYNTHESIS_CONTEXT_TOKENS
            return ExpertChatResult(message=SimpleNamespace(content=text), stop_reason="length")

    fake_client = _mark_zero_dollar_client(Native(), capacity_source="local")
    result = await ExpertCouncil(
        synthesis_client=fake_client,
        synthesis_model="qwen-local",
        synthesis_provider="local",
    )._synthesise(
        "q",
        [ExpertPerspective(expert_name="A", domain="d", response="r")],
        budget=0.0,
    )

    assert result["agreements"] == ["Shared point"]
    assert result["disagreements"] == ["Unresolved dissent"]
    assert result["stop_reason"] == "length"
    assert result["synthesis_status"] == "truncated"
    assert result["synthesis_error_type"] == "OutputLimit"


@pytest.mark.asyncio
async def test_local_reasoning_only_output_stays_typed_and_never_becomes_answer():
    calls = 0

    class Native:
        async def complete(self, request):
            nonlocal calls
            calls += 1
            assert request.model == "qwen-thinking-local"
            assert request.extra["num_ctx"] == LOCAL_SYNTHESIS_CONTEXT_TOKENS
            return ExpertChatResult(message=SimpleNamespace(content=None), stop_reason="length")

    fake_client = _mark_zero_dollar_client(Native(), capacity_source="local")
    result = await ExpertCouncil(
        synthesis_client=fake_client,
        synthesis_model="qwen-thinking-local",
        synthesis_provider="local",
    )._synthesise(
        "q",
        [ExpertPerspective(expert_name="A", domain="d", response="r")],
        budget=0.0,
    )

    assert calls == 1
    assert result["text"] == (
        "Synthesis incomplete: the model reached its output limit before emitting a visible answer."
    )
    assert "private chain of thought" not in result["text"]
    assert result["agreements"] == []
    assert result["disagreements"] == []
    assert result["stop_reason"] == "length"
    assert result["synthesis_status"] == "truncated"
    assert result["synthesis_error_type"] == "OutputLimit"


@pytest.mark.asyncio
async def test_anthropic_synthesis_is_blocked_before_injected_client_dispatch():
    calls = 0

    class FakeMessages:
        async def create(self, **_kwargs):
            nonlocal calls
            calls += 1
            raise AssertionError("paid synthesis must remain blocked")

    fake_client = SimpleNamespace(messages=FakeMessages())

    result = await ExpertCouncil(
        synthesis_client=fake_client,
        synthesis_model="claude-opus-4-8",
        synthesis_provider="anthropic",
    )._synthesise(
        "q",
        [ExpertPerspective(expert_name="A", domain="d", response="r")],
        budget=1.0,
    )

    assert calls == 0
    assert result["dispatch_status"] == "not_dispatched"
    assert result["synthesis_status"] == "failed"
    assert result["synthesis_error_type"] == "MeteredCouncilSynthesisDisabledError"
    assert result["cost"] == 0.0


@pytest.mark.asyncio
async def test_anthropic_synthesis_without_client_is_blocked_before_construction():
    result = await ExpertCouncil(
        synthesis_model="claude-opus-4-8",
        synthesis_provider="anthropic",
    )._synthesise(
        "q",
        [ExpertPerspective(expert_name="A", domain="d", response="r")],
        budget=1.0,
    )

    assert result["dispatch_status"] == "not_dispatched"
    assert result["synthesis_status"] == "failed"
    assert result["cost"] == 0.0


@pytest.mark.asyncio
async def test_anthropic_synthesis_refusal_path_is_unreachable_while_paid_is_blocked():
    calls = 0

    class FakeMessages:
        async def create(self, **_kwargs):
            nonlocal calls
            calls += 1
            raise AssertionError("paid synthesis must remain blocked")

    fake_client = SimpleNamespace(messages=FakeMessages())

    result = await ExpertCouncil(
        synthesis_client=fake_client,
        synthesis_model="claude-opus-4-8",
        synthesis_provider="anthropic",
    )._synthesise(
        "q",
        [ExpertPerspective(expert_name="A", domain="d", response="r")],
        budget=1.0,
    )

    assert result["text"] == "Synthesis unavailable."
    assert calls == 0
    assert result["cost"] == 0.0
    assert result["cost_estimated"] is False
    assert result["dispatch_status"] == "not_dispatched"
    assert result["synthesis_status"] == "failed"
    assert result["synthesis_error_type"] == "MeteredCouncilSynthesisDisabledError"


@pytest.mark.asyncio
async def test_owned_capacity_consult_does_not_reserve_paid_budget(monkeypatch):
    store = BeliefStore("Owned Capacity Consult Expert")
    store.add_belief(
        Belief(
            claim="Owned-capacity consults should stay available even when paid API budget is exhausted.",
            confidence=0.9,
            domain="cost safety",
        ),
        check_conflicts=False,
    )

    class NoPaidReservationManager:
        ABSOLUTE_MAX_PER_OPERATION = 50.0

        def check_and_reserve(self, **_kwargs):
            raise AssertionError("owned-capacity consult should not reserve paid budget")

        def record_cost(self, **_kwargs):
            raise AssertionError("owned-capacity consult should not record paid synthesis cost")

        def refund_reservation(self, _reservation_id):
            raise AssertionError("owned-capacity consult should not create paid reservations")

    monkeypatch.setattr(
        "deepr.experts.cost_safety.get_cost_safety_manager",
        lambda: NoPaidReservationManager(),
    )

    council = ExpertCouncil(
        synthesis_client=_mark_zero_dollar_client(SimpleNamespace(), capacity_source="local"),
        synthesis_provider="local",
        allow_live_fallback=False,
    )
    with patch.object(council, "_synthesise", new_callable=AsyncMock) as synth:
        synth.return_value = {"text": "Local synthesis", "agreements": [], "disagreements": [], "cost": 0.0}
        result = await council.consult(
            "How should owned consults handle budget gates?",
            experts=[{"name": "Owned Capacity Consult Expert", "domain": "cost safety"}],
            budget=1.0,
        )

    assert result["total_cost"] == 0.0
    assert result["synthesis"] == "Local synthesis"


@pytest.mark.asyncio
async def test_consult_records_synthesis_cost_in_canonical_ledger():
    from deepr.experts.cost_safety import reset_cost_safety_manager

    reset_cost_safety_manager()
    store = BeliefStore("Ledgered Council Expert")
    store.add_belief(
        Belief(
            claim="Council synthesis costs must be recorded in the canonical cost ledger.",
            confidence=0.9,
            domain="cost safety",
        ),
        check_conflicts=False,
    )

    council = ExpertCouncil()
    try:
        with patch.object(council, "_synthesise", new_callable=AsyncMock) as synth:
            synth.return_value = {
                "text": "Synthesis",
                "agreements": [],
                "disagreements": [],
                "cost": 0.0025,
                "tokens_input": 123,
                "tokens_output": 45,
            }
            await council.consult(
                "How should council synthesis costs be tracked?",
                experts=[{"name": "Ledgered Council Expert", "domain": "cost safety"}],
                budget=1.0,
            )
    finally:
        reset_cost_safety_manager()

    events = CostLedger().get_events(source="expert_council.synthesis")
    assert len(events) == 1
    event = events[0]
    assert event.operation == "council_synthesis"
    assert event.provider == "openai"
    assert event.cost_usd == 0.0025
    assert event.tokens_input == 123
    assert event.tokens_output == 45


@pytest.mark.asyncio
async def test_consult_records_anthropic_cache_buckets_in_canonical_ledger():
    from deepr.experts.cost_safety import reset_cost_safety_manager

    reset_cost_safety_manager()
    store = BeliefStore("Anthropic Ledgered Council Expert")
    store.add_belief(
        Belief(
            claim="Anthropic cache buckets must be preserved when council synthesis cost is settled.",
            confidence=0.9,
            domain="cost safety",
        ),
        check_conflicts=False,
    )

    council = ExpertCouncil(synthesis_provider="anthropic", synthesis_model="claude-opus-4-8")
    try:
        with patch.object(council, "_synthesise", new_callable=AsyncMock) as synth:
            synth.return_value = {
                "text": "Synthesis",
                "agreements": [],
                "disagreements": [],
                "cost": 0.012075,
                "tokens_input": 1700,
                "tokens_output": 200,
                "cache_creation_input_tokens": 300,
                "cache_read_input_tokens": 400,
                "provider_request_id": "msg_123",
                "stop_reason": "end_turn",
            }
            await council.consult(
                "How should Anthropic cache buckets be tracked?",
                experts=[{"name": "Anthropic Ledgered Council Expert", "domain": "cost safety"}],
                budget=1.0,
            )
    finally:
        reset_cost_safety_manager()

    events = CostLedger().get_events(source="expert_council.synthesis")
    assert len(events) == 1
    event = events[0]
    assert event.provider == "anthropic"
    assert event.model == "claude-opus-4-8"
    assert event.cost_usd == 0.012075
    assert event.tokens_input == 1700
    assert event.tokens_output == 200
    assert event.metadata["cache_creation_input_tokens"] == 300
    assert event.metadata["cache_read_input_tokens"] == 400
    assert event.metadata["provider_request_id"] == "msg_123"
