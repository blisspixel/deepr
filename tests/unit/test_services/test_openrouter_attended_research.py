"""Attended settlement regression using real holds and an offline dispatch."""

from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import click
import pytest

from deepr.core.cost_caps import read_operator_budget
from deepr.core.costs import CostEstimate
from deepr.experts.cost_safety import CostSafetyManager
from deepr.experts.research_cost_gate import ResearchCostBlocked, reserve_research_cost
from deepr.experts.research_reservation_store import ResearchReservationStore
from deepr.observability.cost_ledger import CostLedger
from deepr.providers import openrouter_catalog_check as catalog
from deepr.services import openrouter_attended_research as attended


@pytest.mark.parametrize("charge", [0.008, 0.02])
def test_attended_preserves_actual_charge_and_freezes_overrun(monkeypatch, charge):
    manager = CostSafetyManager()
    estimate = CostEstimate(
        min_cost=0.005,
        max_cost=0.01,
        expected_cost=0.008,
        model="test-model",
        reasoning="synthetic reservation",
    )

    # The existing fixture supplies synthetic OpenAI authority. Use that real
    # durable hold while replacing only OpenRouter admission and dispatch.
    def reserve(job_id, **kwargs):
        return reserve_research_cost(
            job_id=job_id,
            provider="openai",
            model="test-model",
            estimate=estimate,
            max_cost_per_job=0.01,
            max_daily_cost=1.0,
            max_monthly_cost=5.0,
            manager=manager,
        )

    route_check = Mock(return_value=(SimpleNamespace(model="qwen/qwen3.8-omni-flash", catalog_eligible=True),))
    monkeypatch.setattr(catalog, "check_openrouter_catalog", route_check)
    parent = SimpleNamespace(close=Mock())
    publish = Mock()
    monkeypatch.setattr(attended.sys, "stdin", SimpleNamespace(isatty=lambda: True))
    monkeypatch.setattr(attended, "paid_api_provider_scope", lambda _: nullcontext())
    monkeypatch.setattr(attended, "bounded_research_cost_estimate", lambda **_: estimate)
    monkeypatch.setattr(attended, "_confirm_openrouter_spend", lambda **_: None)
    monkeypatch.setattr(attended, "open_parent_budget_transaction", lambda **_: parent)
    monkeypatch.setattr(attended, "resolve_spend_caps", lambda **_: {"daily": 1, "weekly": 5, "monthly": 5})
    monkeypatch.setattr(attended, "reserve_research_cost", reserve)
    monkeypatch.setattr(attended, "require_unproxied_paid_transport", lambda: None)
    monkeypatch.setattr(attended, "load_openrouter_api_key", lambda: "offline-fixture")
    monkeypatch.setattr(
        attended,
        "_dispatch_openrouter_completion",
        lambda **_: SimpleNamespace(
            cost_usd=charge,
            completion_tokens=4,
            generation_id="offline-generation",
        ),
    )
    monkeypatch.setattr(attended, "_print_and_store", publish)
    arguments = dict(
        query="bounded question",
        model="qwen/qwen3.8-omni-flash",
        limit=0.01,
        yes=False,
        no_web=True,
        no_code=True,
        upload=(),
        scrape=None,
    )
    if charge > 0.01:
        with pytest.raises(click.ClickException, match="Paid API frozen"):
            attended.run_attended_openrouter_research(**arguments)
        assert read_operator_budget().freeze_kind == "cost_ceiling_divergence"
        publish.assert_not_called()
        parent.close.assert_not_called()
        with pytest.raises(ResearchCostBlocked):
            reserve("after-overrun")
    else:
        attended.run_attended_openrouter_research(**arguments)
        assert read_operator_budget().frozen is False
        publish.assert_called_once()
        parent.close.assert_called_once()

    route_check.assert_called_once_with(("qwen/qwen3.8-omni-flash",))
    events = CostLedger().get_events()
    assert len(events) == 1
    assert events[0].cost_usd == pytest.approx(charge)
    assert events[0].request_id == "offline-generation"
    assert events[0].metadata["actual_cost_reported"] is True
    assert events[0].metadata.get("cost_ceiling_diverged", False) is (charge > 0.01)
    assert ResearchReservationStore().state(events[0].metadata["cost_reservation_id"]) == "settled"


@pytest.mark.parametrize("scenario", ["price", "absent", "ambiguous", "unavailable", "wrong_model", "declined"])
def test_route_check_precedes_any_hold_or_inference(monkeypatch, scenario):
    slug = "openai/gpt-6.2-sol"
    # Reproduce the December 17 public prices without sending any traffic.
    endpoint = {
        "tag": "openai",
        "provider_name": "OpenAI",
        "status": 0,
        "context_length": 1050000,
        "max_prompt_tokens": 922000,
        "max_completion_tokens": 128000,
        "supported_parameters": ["max_tokens", "response_format"],
        "pricing": {
            "prompt": "0.000005",
            "completion": "0.00003",
            "input_cache_read": "0.0000005",
            "input_cache_write": "0.00000625",
            "internal_reasoning": "0.00003",
        },
    }
    proof = catalog.evaluate_openrouter_endpoint_document(
        slug,
        catalog.FetchedOpenRouterDocument(
            payload={"data": {"id": slug, "endpoints": [endpoint]}}, source_sha256="a" * 64
        ),
    )
    assert not proof.catalog_eligible and len(proof.failures) == 5
    assert any("cache-write price" in failure for failure in proof.failures)
    check = Mock(return_value=(proof,))
    if scenario == "absent":
        check.return_value = ()
    if scenario == "ambiguous":
        valid = SimpleNamespace(model=slug, catalog_eligible=True)
        check.return_value = (valid, valid)
    if scenario == "wrong_model":
        check.return_value = (SimpleNamespace(model="x-ai/grok-4.7", catalog_eligible=True),)
    if scenario == "unavailable":
        check.side_effect = catalog.OpenRouterCatalogCheckError("untrusted diagnostic")
    monkeypatch.setattr(catalog, "check_openrouter_catalog", check)
    monkeypatch.setattr(attended.sys, "stdin", SimpleNamespace(isatty=lambda: True))
    monkeypatch.setattr(attended, "load_openrouter_api_key", lambda: "offline-fixture")
    monkeypatch.setattr(attended, "paid_api_provider_scope", lambda _: nullcontext())
    monkeypatch.setattr(attended, "bounded_research_cost_estimate", lambda **_: SimpleNamespace(max_cost=0.01))
    monkeypatch.setattr(attended, "require_unproxied_paid_transport", lambda: None)
    confirm = Mock(side_effect=click.ClickException("Cancelled") if scenario == "declined" else None)
    monkeypatch.setattr(attended, "_confirm_openrouter_spend", confirm)
    forbidden = Mock(side_effect=AssertionError("must stop before reservation"))
    for operation in ("open_parent_budget_transaction", "reserve_research_cost", "_dispatch_openrouter_completion"):
        monkeypatch.setattr(attended, operation, forbidden)
    with pytest.raises(
        click.ClickException, match="Cancelled" if scenario == "declined" else "openrouter-check"
    ) as err:
        attended.run_attended_openrouter_research(
            query="private question",
            model=slug,
            limit=0.01,
            yes=False,
            no_web=True,
            no_code=True,
            upload=(),
            scrape=None,
        )
    assert "untrusted diagnostic" not in str(err.value)
    confirm.assert_called_once()
    if scenario == "declined":
        check.assert_not_called()
    else:
        check.assert_called_once_with((slug,))
    forbidden.assert_not_called()
    assert not CostLedger().get_events()
