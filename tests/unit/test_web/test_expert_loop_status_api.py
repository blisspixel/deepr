"""Tests for the expert loop-status web API route."""

from __future__ import annotations

import logging
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

pytest.importorskip("flask")

from flask import Flask, jsonify

from deepr.web.expert_loop_status_api import register_expert_loop_status_api, register_expert_read_apis


def _safe_int(value, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _decode_name(name: str):
    return name, None


@pytest.fixture
def client():
    app = Flask(__name__)
    register_expert_loop_status_api(
        app,
        Path("data") / "experts",
        _decode_name,
        _safe_int,
        1000,
        logging.getLogger(__name__),
    )
    app.config.update(TESTING=True)
    return app.test_client()


def test_loop_status_route_returns_rollup(client):
    profile = MagicMock()
    profile.name = "Platform Expert"

    with (
        patch("deepr.web.expert_loop_status_api.ExpertStore") as store_type,
        patch("deepr.web.expert_loop_status_api.build_loop_status_rollup") as build_rollup,
        patch("deepr.web.expert_loop_status_api.build_expert_dashboard_telemetry") as build_telemetry,
    ):
        store_type.return_value.load.return_value = profile
        build_rollup.return_value = {"expert_name": "Platform Expert", "count": 1}
        build_telemetry.return_value = {"freshness": {"status": "fresh"}}

        resp = client.get("/api/experts/Platform%20Expert/loop-status?limit=200")

    assert resp.status_code == 200
    assert resp.get_json() == {
        "loop_status": {
            "expert_name": "Platform Expert",
            "count": 1,
            "expert_state": {"freshness": {"status": "fresh"}},
        }
    }
    store_type.return_value.load.assert_called_once_with("Platform Expert")
    build_rollup.assert_called_once_with("Platform Expert", limit=100)
    build_telemetry.assert_called_once_with(profile)


def test_loop_status_route_returns_404_for_missing_expert(client):
    with patch("deepr.web.expert_loop_status_api.ExpertStore") as store_type:
        store_type.return_value.load.return_value = None

        resp = client.get("/api/experts/Ghost/loop-status")

    assert resp.status_code == 404
    assert resp.get_json() == {"error": "Expert not found"}


def test_loop_status_route_uses_decode_error():
    app = Flask(__name__)

    def bad_decode(name: str):
        return "", (jsonify({"error": f"bad name: {name}"}), 400)

    register_expert_loop_status_api(
        app,
        Path("data") / "experts",
        bad_decode,
        _safe_int,
        1000,
        logging.getLogger(__name__),
    )
    app.config.update(TESTING=True)

    resp = app.test_client().get("/api/experts/bad/loop-status")

    assert resp.status_code == 400
    assert resp.get_json() == {"error": "bad name: bad"}


def test_fleet_campaign_status_route_validates_filenames_and_filters(tmp_path: Path, monkeypatch):
    import json

    from deepr.experts.campaign_receipt import CAMPAIGN_MANIFEST_SCHEMA_VERSION
    from deepr.experts.profile import ExpertProfile, ExpertStore

    experts_root = tmp_path / "experts"
    ExpertStore(base_path=str(experts_root)).save(
        ExpertProfile(name="Wave Spec", vector_store_id="", domain="Testing", provider="local")
    )
    runtime_root = tmp_path / "runtime"
    campaigns_dir = runtime_root / "campaigns"
    campaigns_dir.mkdir(parents=True)
    (campaigns_dir / "valid.json").write_text(
        json.dumps(
            {
                "schema_version": CAMPAIGN_MANIFEST_SCHEMA_VERSION,
                "campaign_id": "test-campaign",
                "lanes": [{"expert_id": "Wave Spec", "wave": 1}],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr("deepr.config.runtime_data_path", lambda *parts: runtime_root.joinpath(*parts))

    app = Flask(__name__)
    register_expert_read_apis(
        app,
        experts_root,
        _decode_name,
        _safe_int,
        1000,
        logging.getLogger(__name__),
    )
    app.config.update(TESTING=True)
    tc = app.test_client()

    ok = tc.get("/api/fleet/campaign-status?manifest=valid.json")
    assert ok.status_code == 200
    body = ok.get_json()
    assert body["declared_lanes"] == 1
    assert body["read_only"] is True
    assert body["launches_workers"] is False

    for bad_name in ("", "../valid.json", "sub/valid.json", "dot..dot.json", "bad.txt"):
        resp = tc.get(f"/api/fleet/campaign-status?manifest={bad_name}")
        assert resp.status_code == 400

    missing = tc.get("/api/fleet/campaign-status?manifest=missing.json")
    assert missing.status_code == 404

    bad_wave = tc.get("/api/fleet/campaign-status?manifest=valid.json&wave=abc")
    assert bad_wave.status_code == 400
