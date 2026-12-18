"""Malformed dashboard requests are client errors, never unhandled failures.

Each case here reproduced as a 500, a hang, an unbounded read, or a wrong
value before the shared request parsing in ``deepr.web.request_body``.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock

import pytest

pytest.importorskip("flask")

from deepr.queue.base import JobStatus, ResearchJob
from deepr.queue.local_queue import SQLiteQueue
from deepr.web import app as web_app
from deepr.web import request_body, research_cost_api
from deepr.web.council_api import handle_expert_council_request

PAID = {"allow_metered_api": True, "confirm_metered_cost": True}


@pytest.fixture
def client():
    web_app.app.config.update(TESTING=True, RATELIMIT_ENABLED=False)
    if web_app.limiter is not None:
        web_app.limiter.enabled = False
    with web_app.app.test_client() as test_client:
        yield test_client


@pytest.fixture
def seeded_queue(tmp_path, monkeypatch) -> SQLiteQueue:
    queue = SQLiteQueue(tmp_path / "queue.db")
    start = datetime.now(UTC) - timedelta(hours=1)
    for index in range(6):
        job_id = f"job-{index}"
        asyncio.run(
            queue.enqueue(
                ResearchJob(
                    id=job_id,
                    prompt=f"Question {index}",
                    model="gpt-6.2-sol",
                    status=JobStatus.QUEUED,
                    submitted_at=start + timedelta(minutes=index),
                )
            )
        )
        if index < 2:
            asyncio.run(queue.update_status(job_id, JobStatus.FAILED, error="boom"))
    monkeypatch.setattr(web_app, "queue", queue)
    return queue


MUTATING_ROUTES = [
    ("POST", "/api/jobs"),
    ("POST", "/api/jobs/batch"),
    ("POST", "/api/jobs/bulk-cancel"),
    ("POST", "/api/cost/estimate"),
    ("PATCH", "/api/cost/limits"),
    ("PATCH", "/api/config"),
    ("POST", "/api/experts"),
    ("POST", "/api/experts/Some%20Expert/fill-gaps"),
    ("POST", "/api/experts/Some%20Expert/generate-portrait"),
    ("POST", "/api/benchmarks/estimate"),
    ("POST", "/api/benchmarks/start"),
    ("POST", "/api/demo/load"),
    ("POST", "/api/demo/clear"),
]


@pytest.mark.parametrize(("method", "path"), MUTATING_ROUTES)
def test_malformed_json_is_rejected_before_the_route_runs(client, method, path) -> None:
    response = client.open(path, method=method, data="{bad", content_type="application/json")

    assert response.status_code == 400
    assert response.get_json() == {
        "error": "Request body must be a JSON object",
        "error_code": request_body.INVALID_JSON_BODY,
    }


@pytest.mark.parametrize(("method", "path"), MUTATING_ROUTES)
@pytest.mark.parametrize("body", ["[1]", '"text"', "7", "null"])
def test_non_object_json_is_rejected(client, method, path, body) -> None:
    response = client.open(path, method=method, data=body, content_type="application/json")

    assert response.status_code == 400
    assert response.get_json()["error_code"] == request_body.INVALID_JSON_BODY


@pytest.mark.parametrize(("method", "path"), MUTATING_ROUTES)
def test_body_with_the_wrong_content_type_is_rejected(client, method, path) -> None:
    response = client.open(path, method=method, data='{"prompt": "x"}', content_type="text/plain")

    assert response.status_code == 415
    assert response.get_json()["error_code"] == request_body.INVALID_JSON_BODY


# Benchmark routes accept an empty body as "use the defaults" and then run
# the repository benchmark script, so they are exercised with a fake below.
BODY_REQUIRED_ROUTES = [route for route in MUTATING_ROUTES if "/benchmarks/" not in route[1]]


@pytest.mark.parametrize(("method", "path"), BODY_REQUIRED_ROUTES)
def test_empty_body_is_a_client_error_not_a_server_error(client, method, path, monkeypatch) -> None:
    monkeypatch.delenv("DEEPR_DEMO", raising=False)

    response = client.open(path, method=method)

    assert 400 <= response.status_code < 500
    assert response.is_json


def test_benchmark_estimate_treats_an_empty_body_as_defaults(client, monkeypatch) -> None:
    import json
    import subprocess
    from types import SimpleNamespace

    calls = []

    def fake_run(command, **_kwargs):
        calls.append(command)
        payload = json.dumps({"estimated_cost": 0.5, "model_count": 1, "provider_count": 1})
        return SimpleNamespace(returncode=0, stdout=f"DEEPR_BENCHMARK_ESTIMATE_JSON={payload}", stderr="")

    web_app._benchmark_estimate_cache.clear()
    monkeypatch.setattr(subprocess, "run", fake_run)

    response = client.post("/api/benchmarks/estimate")

    web_app._benchmark_estimate_cache.clear()
    assert response.status_code == 200
    assert len(calls) == 1


def test_body_check_runs_after_authentication(client, monkeypatch) -> None:
    monkeypatch.setattr(web_app, "_API_KEY", "dashboard-secret")
    monkeypatch.setattr(web_app, "_ALLOW_UNAUTHENTICATED_LOOPBACK", False)

    response = client.post("/api/jobs", data="{bad", content_type="application/json")

    assert response.status_code == 401


@pytest.mark.parametrize("prompt", [None, 7, ["a"], {"a": 1}, True, "   "])
def test_non_text_prompt_never_reaches_a_paid_path(client, monkeypatch, prompt) -> None:
    reserve = MagicMock()
    monkeypatch.setattr(web_app.research_costs, "reserve", reserve, raising=False)
    provider_factory = MagicMock()
    monkeypatch.setattr(web_app, "_default_openai_provider", provider_factory)

    response = client.post("/api/jobs", json={"prompt": prompt, **PAID})

    assert response.status_code == 400
    assert response.get_json() == {"error": "Prompt required"}
    reserve.assert_not_called()
    provider_factory.assert_not_called()


@pytest.mark.parametrize("query", [None, 7, ["a"], {"a": 1}, "  "])
def test_council_rejects_a_non_text_query_before_construction(query) -> None:
    factory = MagicMock()

    payload, status = handle_expert_council_request(
        {"query": query, **PAID},
        run_async=MagicMock(),
        jsonify_response=lambda value: value,
        council_factory=factory,
    )

    assert (payload, status) == ({"error": "query required"}, 400)
    factory.assert_not_called()


def test_batch_drops_non_text_prompts_and_bounds_priority() -> None:
    jobs, denial = research_cost_api.prepare_web_batch_jobs(
        [
            {"prompt": None},
            {"prompt": "kept", "priority": {"a": 1}},
            {"prompt": "kept too", "priority": "zzz"},
            {"prompt": "high", "priority": 99},
            {"prompt": "low", "priority": -4},
            {"prompt": "exact", "priority": 7},
        ],
        max_batch_size=50,
        max_prompt_length=1000,
        allowed_models={"gpt-6.2-sol"},
    )

    assert denial is None
    assert jobs is not None
    assert [(job.prompt, job.priority) for job in jobs] == [
        ("kept", 3),
        ("kept too", 3),
        ("high", 10),
        ("low", 1),
        ("exact", 7),
    ]


@pytest.mark.parametrize("query", ["limit=-1", "limit=0", "limit=-1&offset=-5", "limit=abc&offset=xyz"])
def test_job_listing_cannot_be_made_unbounded(client, seeded_queue, query) -> None:
    list_jobs = MagicMock(wraps=seeded_queue.list_jobs)
    seeded_queue.list_jobs = list_jobs  # type: ignore[method-assign]

    response = client.get(f"/api/jobs?{query}")

    assert response.status_code == 200
    page_request = list_jobs.call_args_list[0]
    assert 1 <= page_request.kwargs["limit"] <= web_app._MAX_QUERY_LIMIT
    body = response.get_json()
    assert body["total"] == 6
    assert body["count"] == len(body["jobs"]) >= 1


def test_job_total_matches_the_status_filter(client, seeded_queue) -> None:
    failed = client.get("/api/jobs?status=failed&limit=1").get_json()
    everything = client.get("/api/jobs?limit=1").get_json()

    assert (failed["count"], failed["total"]) == (1, 2)
    assert (everything["count"], everything["total"]) == (1, 6)


@pytest.mark.parametrize("path", ["/api/results?limit=-1&offset=-5", "/api/results/search?q=Question&limit=-1"])
def test_result_listing_ignores_negative_windows(client, seeded_queue, path) -> None:
    response = client.get(path)

    assert response.status_code == 200


@pytest.mark.parametrize(
    "update",
    [
        {"default_priority": {"x": "y"}},
        {"default_priority": "3"},
        {"default_priority": True},
        {"default_priority": 11},
        {"enable_web_search": "maybe"},
        {"default_model": 5},
    ],
)
def test_config_update_rejects_wrong_types_without_storing_them(client, update) -> None:
    before = dict(web_app._config)

    response = client.patch("/api/config", json=update)

    assert response.status_code == 400
    assert web_app._config == before


def test_config_limit_change_fails_closed_without_cost_controls(client, monkeypatch) -> None:
    monkeypatch.setattr(web_app, "cost_controller", None)

    response = client.patch("/api/config", json={"monthly_limit": 1})

    assert response.status_code == 503
    assert response.get_json() == {"error": "Cost controls unavailable; limits cannot be changed"}


def test_missing_portrait_is_not_served_as_the_dashboard_page(client) -> None:
    response = client.get("/portraits/nope.png")

    assert response.status_code == 404
    assert response.get_json() == {"error": "Not found"}


@pytest.mark.parametrize("name", [".", "()", "\u65e5\u672c\u8a9e", None, 7, ["a"]])
def test_expert_creation_rejects_names_without_a_usable_directory(client, tmp_path, monkeypatch, name) -> None:
    monkeypatch.setattr(web_app, "_experts_dir", tmp_path / "experts")

    response = client.post("/api/experts", json={"name": name, "profile_only": True})

    assert response.status_code == 400
    assert not (tmp_path / "experts").exists() or not any((tmp_path / "experts").iterdir())


@pytest.mark.parametrize("body", [{"top": "3"}, {"budget": "2"}, {"budget": None}, {"budget": -1}, {"budget": True}])
def test_fill_gaps_rejects_wrong_typed_bounds(client, body) -> None:
    response = client.post("/api/experts/Some%20Expert/fill-gaps", json={**body, **PAID})

    # The route may answer with its typed "metered work is blocked" refusal,
    # but it must decide deliberately instead of failing on the comparison.
    assert response.status_code != 500
    assert response.is_json


def test_portrait_rejects_a_non_text_provider(tmp_path) -> None:
    from deepr.experts.profile import ExpertProfile
    from deepr.experts.profile_store import ExpertStore
    from deepr.web.portrait_api import generate_expert_portrait_response

    ExpertStore(str(tmp_path)).save(ExpertProfile(name="Portrait Subject", vector_store_id="local-only:x"))

    with web_app.app.app_context():
        response, status = generate_expert_portrait_response(
            decoded_name="Portrait Subject",
            experts_dir=tmp_path,
            portraits_dir=tmp_path / "portraits",
            request_data={"provider": ["openai"]},
            last_generated={},
            allowed_providers={"openai", "local"},
            cooldown_seconds=0,
        )

    assert status == 400
    assert "Invalid provider" in response.get_json()["error"]


@pytest.mark.parametrize(
    ("origin", "connected"),
    [
        (None, True),
        ("http://allowed.example:5000", True),
        ("http://localhost", True),
        ("http://evil.example", False),
    ],
)
def test_socket_connect_with_an_origin_header_is_decided_not_crashed(monkeypatch, origin, connected) -> None:
    monkeypatch.setattr(web_app, "_API_KEY", "socket-secret")
    monkeypatch.setattr(web_app, "_ALLOW_UNAUTHENTICATED_LOOPBACK", False)
    monkeypatch.setattr(web_app, "_CORS_ORIGINS", ["http://allowed.example:5000"])
    headers = {"Origin": origin} if origin else {}

    socket = web_app.socketio.test_client(web_app.app, auth={"token": "socket-secret"}, headers=headers)

    assert socket.is_connected() is connected
    if socket.is_connected():
        socket.disconnect()


def test_average_job_cost_ignores_spend_that_no_job_accounts_for(client, seeded_queue, monkeypatch) -> None:
    for job_id, cost in (("job-2", 0.5), ("job-3", 1.5)):
        asyncio.run(seeded_queue.update_status(job_id, JobStatus.COMPLETED))
        asyncio.run(seeded_queue.update_results(job_id, {"markdown": "report.md"}, cost=cost, tokens_used=10))
    from deepr.observability.cost_ledger import CostLedger

    CostLedger().record_event(operation="expert_chat", provider="openai", cost_usd=10.0, source="expert.chat")

    response = client.get("/api/cost/summary")

    assert response.status_code == 200
    assert response.get_json()["summary"]["avg_cost_per_job"] == pytest.approx(1.0)


def test_request_body_helpers_are_strict() -> None:
    assert request_body.text_field({"prompt": None}, "prompt") == ""
    assert request_body.text_field({"prompt": "  hi "}, "prompt") == "hi"
    assert request_body.text_field({}, "prompt") == ""
    assert request_body.bounded_int(True, default=3, minimum=1, maximum=10) == 3
    assert request_body.bounded_int("12", default=3, minimum=1, maximum=10) == 10
    assert request_body.bounded_int(2.9, default=3, minimum=1, maximum=10) == 3
    assert request_body.page_window({"limit": "-1", "offset": "-9"}, default_limit=20, max_limit=50) == (1, 0)
    assert request_body.page_window({}, default_limit=20, max_limit=50) == (20, 0)
    assert request_body.page_window({"limit": "999"}, default_limit=20, max_limit=50) == (50, 0)


def test_a_name_that_maps_to_another_experts_folder_is_a_conflict(client, tmp_path, monkeypatch) -> None:
    from deepr.experts.paths import expert_slug

    first, second = "Kiosk Risk", "Kiosk (Risk)"
    assert expert_slug(first) == expert_slug(second)
    monkeypatch.setattr(web_app, "_experts_dir", tmp_path / "experts")
    assert client.post("/api/experts", json={"name": first, "profile_only": True}).status_code == 201
    profile = next((tmp_path / "experts").glob("*/profile.json"))
    before = profile.read_bytes()

    response = client.post("/api/experts", json={"name": second, "profile_only": True})

    assert response.status_code == 409
    assert first in response.get_json()["error"]
    assert profile.read_bytes() == before
    assert client.post("/api/experts", json={"name": first, "profile_only": True}).status_code == 409
