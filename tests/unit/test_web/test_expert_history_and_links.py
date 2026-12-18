"""The History tab shows the expert's own change log, and link counts count links."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

import deepr.experts.paths as expert_paths
import deepr.web.app as web_app
from deepr.experts.beliefs import Belief, BeliefStore
from deepr.web.expert_history import history_events
from deepr.web.result_summary import count_links


@pytest.fixture
def client():
    web_app.app.config.update(TESTING=True, RATELIMIT_ENABLED=False)
    if web_app.limiter is not None:
        web_app.limiter.enabled = False
    with web_app.app.test_client() as test_client:
        yield test_client


@pytest.fixture
def fleet(tmp_path, monkeypatch):
    """Point the expert root at a temporary folder, keeping the real name-to-folder rule."""
    real = expert_paths.canonical_expert_dir
    monkeypatch.setattr(expert_paths, "canonical_expert_dir", lambda name, base_path=None: real(name, tmp_path))
    return tmp_path


def _folder(fleet, name: str):
    return expert_paths.canonical_expert_dir(name)


def test_history_lists_recorded_changes_newest_first(client, fleet) -> None:
    store = BeliefStore("Atlas", storage_dir=_folder(fleet, "Atlas") / "beliefs")
    first, _ = store.add_belief(Belief(claim="The gateway retries uploads", confidence=0.7), dedup=False)
    store.add_belief(Belief(claim="Quorum size is three", confidence=0.8), dedup=False)
    store.archive_belief(first.id, reason="Superseded")

    response = client.get("/api/experts/Atlas/history")

    assert response.status_code == 200
    events = response.get_json()["events"]
    assert [event["type"] for event in events] == ["archived", "created", "created"]
    assert events[0]["description"].startswith("Archived: The gateway retries uploads")
    assert all(set(event) == {"id", "type", "description", "timestamp"} for event in events)
    assert len({event["id"] for event in events}) == len(events)


def test_history_is_empty_for_an_expert_with_no_recorded_claims(client, fleet) -> None:
    _folder(fleet, "Atlas").mkdir()

    response = client.get("/api/experts/Atlas/history")

    assert response.status_code == 200
    assert response.get_json() == {"events": []}


def test_history_for_an_unknown_expert_is_not_found(client, fleet) -> None:
    response = client.get("/api/experts/Nobody/history")

    assert response.status_code == 404


def test_history_is_bounded_and_shortens_long_claims() -> None:
    class Change:
        def __init__(self, index: int) -> None:
            self.belief_id = f"b{index}"
            self.change_type = "revised"
            self.old_claim = "old " * 200
            self.new_claim = "new " * 200
            self.timestamp = datetime(2026, 1, 1, tzinfo=UTC) + timedelta(minutes=index)

    events = history_events([Change(index) for index in range(250)], limit=200)

    assert len(events) == 200
    assert events[0]["id"] == "b249:249"
    assert len(events[0]["description"]) < 600
    assert "(was: old" in events[0]["description"]


def test_changes_without_a_claim_or_a_time_are_left_out() -> None:
    class Blank:
        belief_id = "b"
        change_type = "created"
        old_claim = ""
        new_claim = ""
        timestamp = None

    assert history_events([Blank()]) == []


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("", 0),
        ("The http protocol and https are mentioned, with no address.", 0),
        ("See https://a.example/x and https://a.example/x again.", 1),
        ("[one](https://a.example/x), <https://b.example/y>. Also HTTPS://A.example/x", 2),
        ("Ends a sentence at https://c.example/z.", 1),
    ],
)
def test_links_are_counted_once_each(text, expected) -> None:
    assert count_links(text) == expected
