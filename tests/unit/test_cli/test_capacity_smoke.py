"""The local smoke CLI distinguishes interruptions from readiness evidence."""

import asyncio
import json
from unittest.mock import Mock

import pytest
from click.testing import CliRunner

from deepr.cli.commands import capacity_smoke
from deepr.cli.main import cli


@pytest.mark.parametrize("backend", ["llama_cpp", "ollama"])
@pytest.mark.parametrize("signal_type", [KeyboardInterrupt, asyncio.CancelledError])
@pytest.mark.parametrize("as_json", [True, False])
def test_interrupted_text_smoke_does_not_claim_slot_release(tmp_path, monkeypatch, backend, signal_type, as_json):
    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path / "data"))
    invocation = Mock(side_effect=signal_type("internal diagnostic"))
    monkeypatch.setattr(capacity_smoke, "run_text_smoke", invocation)
    args = ["capacity", "smoke-text", "--backend", backend, "--confirm"]
    result = CliRunner().invoke(cli, [*args, "--json"] if as_json else args)

    invocation.assert_called_once_with(backend=backend, model=None, context_tokens=None, allow_busy_gpu=False)
    assert result.exit_code == 1
    assert "internal diagnostic" not in result.output
    assert not list((tmp_path / "data").rglob("text_*.json"))
    if as_json:
        assert result.stderr == ""
        assert json.loads(result.stdout) == {
            "schema_version": "deepr-local-smoke-interruption-v1",
            "modality": "text",
            "backend": backend,
            "outcome": "canceled",
            "cancellation_settled": None,
        }
    else:
        assert result.stdout == ""
        assert "Aborted!" in result.stderr


def test_text_smoke_preserves_returned_receipt_and_nonzero_exit(monkeypatch):
    receipt = {"outcome": "deferred", "reason": "busy", "cancellation_settled": True}
    monkeypatch.setattr(capacity_smoke, "run_text_smoke", Mock(return_value=receipt))
    result = CliRunner().invoke(cli, ["capacity", "smoke-text", "--backend", "llama_cpp", "--confirm", "--json"])
    assert result.exit_code == 1
    assert result.stderr == ""
    assert json.loads(result.stdout) == receipt


@pytest.mark.parametrize("as_json", [True, False])
def test_smoke_preview_never_runs_a_probe(monkeypatch, as_json):
    probe = Mock(side_effect=AssertionError("unexpected probe"))
    monkeypatch.setattr(capacity_smoke, "run_text_smoke", probe)
    args = ["capacity", "smoke-text", "--backend", "llama_cpp", "--model", "local-test"]
    result = CliRunner().invoke(cli, [*args, "--json"] if as_json else args)
    assert result.exit_code == 0
    probe.assert_not_called()
    if as_json:
        assert json.loads(result.stdout)["confirm_required"] is True
    else:
        assert "--confirm" in result.stdout


@pytest.mark.parametrize("as_json", [True, False])
def test_readiness_keeps_text_and_image_status_separate(monkeypatch, as_json):
    status = {
        "text": {"state": "ready", "primary_backend": "llama_cpp"},
        "image": {"state": "unavailable", "backend": "local_cli", "actionable_refusal": "No image model"},
    }
    collect = Mock(return_value=status)
    monkeypatch.setattr(capacity_smoke, "collect_local_readiness", collect)
    args = ["capacity", "readiness", "--skip-connectivity"]
    result = CliRunner().invoke(cli, [*args, "--json"] if as_json else args)
    collect.assert_called_once_with(skip_connectivity=True, model=None, context_tokens=None)
    assert result.exit_code == 0
    if as_json:
        assert json.loads(result.stdout) == status
    else:
        assert "ready (backend=llama_cpp)" in result.stdout
        assert "unavailable (backend=local_cli)" in result.stdout
        assert "No image model" in result.stdout


def test_completed_probe_is_reported_once(monkeypatch):
    probe = Mock(return_value={"outcome": "passed", "model": "local-test"})
    monkeypatch.setattr(capacity_smoke, "run_text_smoke", probe)
    result = CliRunner().invoke(cli, ["capacity", "smoke-text", "--backend", "llama_cpp", "--confirm"])
    assert result.exit_code == 0
    assert "Smoke-text passed" in result.stdout
    probe.assert_called_once()
