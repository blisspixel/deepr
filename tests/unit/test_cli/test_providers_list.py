"""Regression tests for `deepr providers list` width handling and JSON output (#376)."""

from __future__ import annotations

import json

import pytest
from click.testing import CliRunner

from deepr.cli import colors
from deepr.cli.commands import providers as providers_module
from deepr.cli.main import cli
from deepr.providers.registry import MODEL_CAPABILITIES


@pytest.mark.parametrize("width", [60, 80, 100, 120, 130, 160, 200])
def test_providers_list_never_truncates_model_ids_at_any_width(monkeypatch, width):
    test_console = colors.make_console(force_terminal=False, width=width)
    monkeypatch.setattr(providers_module, "console", test_console)

    result = CliRunner().invoke(cli, ["providers", "list"], terminal_width=width)

    assert result.exit_code == 0, result.output
    for cap in MODEL_CAPABILITIES.values():
        assert cap.model in result.output, f"Missing full model id {cap.model!r} at width={width}"
        if cap.deprecated and not cap.access_note:
            assert "[DEPRECATED]" in result.output
    assert "claude-fa…" not in result.output
    assert "claude-op…" not in result.output
    assert "…" not in result.output


def test_providers_list_json_contains_all_registered_models():
    result = CliRunner().invoke(cli, ["providers", "list", "--json"])

    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["schema_version"] == "deepr-providers-list-v1"
    assert payload["count"] == len(MODEL_CAPABILITIES)
    returned_keys = {entry["key"] for entry in payload["models"]}
    assert returned_keys == set(MODEL_CAPABILITIES.keys())

    by_key = {entry["key"]: entry for entry in payload["models"]}
    for key, cap in MODEL_CAPABILITIES.items():
        entry = by_key[key]
        assert entry["provider"] == cap.provider
        assert entry["model"] == cap.model
        assert entry["deprecated"] is cap.deprecated
        assert entry["successor"] == cap.successor
        assert entry["preview_only"] is cap.preview_only
        assert entry["cost_per_query"] == cap.cost_per_query
        assert entry["latency_ms"] == cap.latency_ms
        assert isinstance(entry["status"], str) and entry["status"]
