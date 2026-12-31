"""CLI for the local four-arm rehearsal: plan, run, blind and bind labels."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from click.testing import CliRunner

from deepr.cli.commands import eval_expert_value_rehearsal as cli
from deepr.cli.main import cli as root_cli
from deepr.evals import expert_value_rehearsal as rehearsal
from tests.unit.test_eval.test_expert_value_rehearsal import QUESTIONS, FakeLauncher, make_plan, make_policy
from tests.unit.test_eval.test_expert_value_sources import Bundle


@pytest.fixture
def workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    bundle = Bundle(tmp_path / "organizer")
    policy = tmp_path / "policy.json"
    policy.write_text(make_policy().model_dump_json(), encoding="utf-8")
    plan = tmp_path / "plan.json"
    plan.write_text(make_plan().model_dump_json(), encoding="utf-8")
    blueprint = tmp_path / "blueprint.json"
    blueprint.write_text(
        json.dumps(
            {"acceptance_cases": [{"id": c, "question": q, "success_criteria": ["s"]} for c, q in QUESTIONS.items()]}
        ),
        encoding="utf-8",
    )
    placement = tmp_path / "placement.json"
    placement.write_text(
        json.dumps(
            {
                "cases": [
                    {"acceptance_case_id": "c1", "source_world_id": "world-1"},
                    {"acceptance_case_id": "c2", "source_world_id": "world-2"},
                ]
            }
        ),
        encoding="utf-8",
    )

    class FakeRun(rehearsal.RehearsalRun):
        def __init__(self, **kwargs: Any) -> None:
            super().__init__(**kwargs, launcher=FakeLauncher())

    monkeypatch.setattr(cli, "RehearsalRun", FakeRun)
    monkeypatch.setattr(cli, "runtime_preflight", lambda _policy: {"ollama_version": "fixture"})
    monkeypatch.setattr(cli, "warmup_throughput", lambda _policy, **_kw: {"warmup_tokens_per_second": 40.0})
    return {
        "root": tmp_path,
        "index": bundle.index_path,
        "artifacts": bundle.root,
        "policy": policy,
        "plan": plan,
        "blueprint": blueprint,
        "placement": placement,
    }


def invoke(*args: str) -> Any:
    return CliRunner().invoke(root_cli, ["eval", "expert-value-rehearsal", *args])


def test_resume_identity_refuses_before_probes_or_warmup(
    workspace: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    w = workspace
    run_root = w["root"] / "old-run"
    run_root.mkdir()
    (run_root / "run.json").write_text(json.dumps({"application": {"module_sha256": {"old": "pin"}}}))
    before = {p.name: p.read_bytes() for p in run_root.iterdir()}

    def forbidden(*args: Any, **kwargs: Any) -> None:
        pytest.fail("resume reached a runtime probe or model warm-up before identity validation")

    monkeypatch.setattr(cli, "runtime_preflight", forbidden)
    monkeypatch.setattr(cli, "warmup_throughput", forbidden)
    result = invoke(
        "run",
        "--resume",
        "--policy",
        str(w["policy"]),
        "--plan",
        str(w["plan"]),
        "--from-file",
        str(w["index"]),
        "--artifact-root",
        str(w["artifacts"]),
        "--run-root",
        str(run_root),
    )
    assert result.exit_code == 1 and "identity" in result.output, result.output
    assert {p.name: p.read_bytes() for p in run_root.iterdir()} == before


def test_plan_run_blind_and_bind_end_to_end(workspace: dict[str, Path]) -> None:
    w = workspace
    result = invoke(
        "plan",
        "--blueprint",
        str(w["blueprint"]),
        "--placement",
        str(w["placement"]),
        "--output",
        str(w["root"] / "p.json"),
    )
    assert result.exit_code == 0, result.output
    assert "2 question-only case(s)" in result.output
    run_root = w["root"] / "run"
    common = ["--from-file", str(w["index"]), "--artifact-root", str(w["artifacts"])]
    result = invoke(
        "run", "--policy", str(w["policy"]), "--plan", str(w["plan"]), *common, "--run-root", str(run_root), "--json"
    )
    assert result.exit_code == 0, result.output
    summary = json.loads(result.output)
    assert summary["terminal_cells"] == 8 and summary["api_cost_usd"] == 0
    assert json.loads((run_root / "run.json").read_text())["runtime"] == {
        "ollama_version": "fixture",
        "warmup_tokens_per_second": 40.0,
    }
    packet, key = w["root"] / "review" / "packet.json", w["root"] / "private" / "key.json"
    result = invoke(
        "blind",
        "--run-root",
        str(run_root),
        "--blueprint",
        str(w["blueprint"]),
        "--placement",
        str(w["placement"]),
        *common,
        "--packet-out",
        str(packet),
        "--key-out",
        str(key),
    )
    assert result.exit_code == 0, result.output
    assert "8 of 8 planned answer(s)" in result.output
    entries = json.loads(key.read_text())["entries"]
    labels = w["root"] / "labels.json"
    labels.write_text(
        json.dumps({"reviewer": {"id": "r1"}, "labels": [{"opaque_id": e["opaque_id"], "score": 2} for e in entries]})
    )
    output = w["root"] / "bound.json"
    result = invoke(
        "bind-labels",
        "--run-root",
        str(run_root),
        "--key",
        str(key),
        "--packet",
        str(packet),
        "--labels",
        str(labels),
        "--output",
        str(output),
    )
    assert result.exit_code == 0, result.output
    assert json.loads(output.read_text())["status"] == "labels_bound"
    result = invoke(
        "bind-labels",
        "--run-root",
        str(run_root),
        "--key",
        str(key),
        "--packet",
        str(packet),
        "--labels",
        str(labels),
        "--output",
        str(output),
    )
    assert result.exit_code != 0 and "Refusing to overwrite" in result.output


def test_run_refuses_before_execution(workspace: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> None:
    w = workspace

    def mismatch(_policy: Any) -> dict[str, Any]:
        raise ValueError("installed local model digest differs from the frozen policy")

    monkeypatch.setattr(cli, "runtime_preflight", mismatch)
    result = invoke(
        "run",
        "--policy",
        str(w["policy"]),
        "--plan",
        str(w["plan"]),
        "--from-file",
        str(w["index"]),
        "--artifact-root",
        str(w["artifacts"]),
        "--run-root",
        str(w["root"] / "run"),
    )
    assert result.exit_code != 0 and "digest differs" in result.output
    assert not (w["root"] / "run").exists()


def test_run_human_summary_and_invalid_inputs(workspace: dict[str, Path]) -> None:
    w = workspace
    args = ["--from-file", str(w["index"]), "--artifact-root", str(w["artifacts"])]
    result = invoke(
        "run", "--policy", str(w["policy"]), "--plan", str(w["plan"]), *args, "--run-root", str(w["root"] / "run")
    )
    assert result.exit_code == 0 and "unreviewed" in result.output
    assert "[8/8]" in result.output and "worker construct-compiled: completed" in result.output
    bad = w["root"] / "bad-plan.json"
    bad.write_text("{}", encoding="utf-8")
    result = invoke(
        "run", "--policy", str(w["policy"]), "--plan", str(bad), *args, "--run-root", str(w["root"] / "run2")
    )
    assert result.exit_code != 0 and "refused before execution" in result.output
    result = invoke(
        "plan", "--blueprint", str(bad), "--placement", str(w["placement"]), "--output", str(w["root"] / "x.json")
    )
    assert result.exit_code != 0 and "Invalid blueprint" in result.output
    broken = w["root"] / "broken.json"
    broken.write_text("{", encoding="utf-8")
    result = invoke(
        "plan", "--blueprint", str(broken), "--placement", str(w["placement"]), "--output", str(w["root"] / "y.json")
    )
    assert result.exit_code != 0 and "Could not read" in result.output


def test_human_summary_discloses_failed_phase_and_unknown_usage(workspace, monkeypatch):
    from tests.unit.test_eval.test_rehearsal_resource_accounting import TimedOutMaintenance

    class FailedRun(rehearsal.RehearsalRun):
        def __init__(self, **kwargs):
            super().__init__(**kwargs, launcher=TimedOutMaintenance())

    monkeypatch.setattr(cli, "RehearsalRun", FailedRun)
    w = workspace
    result = invoke(
        "run",
        "--policy",
        str(w["policy"]),
        "--plan",
        str(w["plan"]),
        "--from-file",
        str(w["index"]),
        "--artifact-root",
        str(w["artifacts"]),
        "--run-root",
        str(w["root"] / "run"),
    )

    assert result.exit_code == 0, result.output
    assert "8 answered, 0 failed" in result.output
    assert "failed workers: 1" in result.output
    assert "worker calls with unknown usage: 1" in result.output
    assert "attempts without call record: 0" in result.output


def test_blind_keeps_key_apart_and_reports_refusals(workspace: dict[str, Path]) -> None:
    w = workspace
    common = ["--from-file", str(w["index"]), "--artifact-root", str(w["artifacts"])]
    same = w["root"] / "same"
    result = invoke(
        "blind",
        "--run-root",
        str(w["root"]),
        "--blueprint",
        str(w["blueprint"]),
        "--placement",
        str(w["placement"]),
        *common,
        "--packet-out",
        str(same / "p.json"),
        "--key-out",
        str(same / "k.json"),
    )
    assert result.exit_code != 0 and "outside the reviewer packet" in result.output
    (w["root"] / "empty" / "cells").mkdir(parents=True)
    result = invoke(
        "blind",
        "--run-root",
        str(w["root"] / "empty"),
        "--blueprint",
        str(w["blueprint"]),
        "--placement",
        str(w["placement"]),
        *common,
        "--packet-out",
        str(w["root"] / "a" / "p.json"),
        "--key-out",
        str(w["root"] / "b" / "k.json"),
    )
    assert result.exit_code != 0 and "Blinding refused" in result.output
    key = w["root"] / "k.json"
    key.write_text("{}", encoding="utf-8")
    result = invoke(
        "bind-labels",
        "--run-root",
        str(w["root"]),
        "--key",
        str(key),
        "--packet",
        str(key),
        "--labels",
        str(key),
        "--output",
        str(w["root"] / "o.json"),
    )
    assert result.exit_code != 0 and "Label binding refused" in result.output


def test_real_worker_subprocess_rejects_unknown_phase_without_credentials(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Exercise the actual interpreter, module entry point and scrubbed environment."""
    monkeypatch.setenv("OPENROUTER_API_KEY", "must-not-leak")
    policy = make_policy()
    out = tmp_path / "out"
    out.mkdir()
    spec = tmp_path / "spec.json"
    spec.write_text(
        json.dumps(
            {"run_id": "r", "worker_id": "w", "phase": "judge", "output_dir": str(out), "policy": policy.model_dump()}
        )
    )
    env = rehearsal.worker_environment(tmp_path, policy)
    code = rehearsal.subprocess_launcher(spec, env, tmp_path, timeout=120)
    result = json.loads((out / "result.json").read_text())
    assert code == 1
    assert result["status"] == "failed" and result["error"] == "unknown rehearsal phase"
    assert result["model_calls"] == 0
    assert result["deepr_package"] == str(Path(rehearsal.__file__).resolve().parents[1])
    assert env["PYTHONPATH"] == str(Path(rehearsal.__file__).resolve().parents[2])


def test_runtime_preflight_binds_digest_and_cloud_status(monkeypatch: pytest.MonkeyPatch) -> None:
    responses = {
        "/api/version": {"version": "0.34.3"},
        "/api/status": {"cloud": {"disabled": True, "source": "both"}},
        "/api/tags": {"models": [{"name": "fixture:14b", "digest": "a" * 64}]},
    }

    class Client:
        def __init__(self, **_kwargs: Any) -> None:
            pass

        def __enter__(self) -> Client:
            return self

        def __exit__(self, *_args: Any) -> None:
            return None

        def get(self, url: str) -> Any:
            payload = responses[url.split("11434")[1]]
            return type("R", (), {"json": lambda _self: payload})()

    import httpx

    monkeypatch.setattr(httpx, "Client", Client)
    runtime = rehearsal.runtime_preflight(make_policy())
    assert runtime["ollama_version"] == "0.34.3"
    responses["/api/tags"] = {"models": [{"name": "fixture:14b", "digest": "c" * 64}]}
    with pytest.raises(ValueError, match="digest differs"):
        rehearsal.runtime_preflight(make_policy())
    responses["/api/status"] = {"cloud": {"disabled": False, "source": "config"}}
    with pytest.raises(ValueError):
        rehearsal.runtime_preflight(make_policy())


def test_subprocess_timeout_is_terminal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import subprocess

    def slow(*_args: Any, **_kwargs: Any) -> Any:
        raise subprocess.TimeoutExpired(cmd="worker", timeout=1)

    monkeypatch.setattr(subprocess, "run", slow)
    assert rehearsal.subprocess_launcher(tmp_path / "spec.json", {}, tmp_path, timeout=1) == -1


class _WarmupBackend:
    def __init__(self, raw: dict[str, Any], digest: str = "a" * 64) -> None:
        self.raw, self.last_attested_digest, self._digest = raw, "", digest
        self.requests: list[Any] = []

    async def complete(self, request: Any, *, correlation_id: str = "") -> Any:
        from deepr.experts.investigation.ollama_backend import NativeOllamaInvestigationBackend

        self.requests.append(request)

        async def get_json(url: str, _timeout: float) -> dict[str, Any]:
            if url.endswith("/api/status"):
                return {"cloud": {"disabled": True, "source": "both"}}
            return {
                "models": [
                    {
                        "name": request.model,
                        "model": request.model,
                        "size": 1000000,
                        "digest": self._digest,
                        "details": {"format": "gguf"},
                    }
                ]
            }

        async def post_json(_url: str, _payload: dict[str, Any], _timeout: float) -> dict[str, Any]:
            return {"message": {"content": "fixture"}, **self.raw}

        backend = NativeOllamaInvestigationBackend(model=request.model, get_json=get_json, post_json=post_json)
        result = await backend.complete(request, correlation_id=correlation_id)
        self.last_attested_digest = backend.last_attested_digest
        return result


def test_warmup_refuses_a_saturated_gpu_and_records_the_attempt(tmp_path: Path) -> None:
    policy = make_policy()
    fast_backend = _WarmupBackend({"eval_count": 80, "eval_duration": 2_000_000_000})
    fast = rehearsal.warmup_throughput(policy, min_tokens_per_second=5, backend=fast_backend)
    assert fast["warmup_tokens_per_second"] == 40.0
    assert fast_backend.requests[0].extra["seed"] == policy.seed
    with pytest.raises(ValueError, match="below the 5 floor"):
        rehearsal.warmup_throughput(
            policy, min_tokens_per_second=5, backend=_WarmupBackend({"eval_count": 3, "eval_duration": 12_000_000_000})
        )
    with pytest.raises(ValueError, match=r"0\.00 tokens/s"):
        rehearsal.warmup_throughput(policy, min_tokens_per_second=5, backend=_WarmupBackend({}))
    with pytest.raises(ValueError, match="digest differs"):
        rehearsal.warmup_throughput(
            policy, min_tokens_per_second=5, backend=_WarmupBackend({"eval_count": 80, "eval_duration": 1}, "c" * 64)
        )
    from deepr.observability.cost_ledger import CostLedger

    events = CostLedger().ledger_path.read_text(encoding="utf-8")
    records = [json.loads(line) for line in events.splitlines()]
    assert len(records) == 12
    assert len({record["metadata"]["attempt_id"] for record in records}) == 4
    assert all(record["request_id"].startswith("rehearsal-warmup:") for record in records)
    assert all(record["cost_usd"] == 0.0 for record in records)
    assert sum(record["metadata"]["status"] == "dispatching" for record in records) == 4


def test_run_refuses_when_warmup_is_too_slow(workspace: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> None:
    w = workspace

    def slow(_policy: Any, **_kw: Any) -> dict[str, Any]:
        raise ValueError("local generation is 0.25 tokens/s, below the 5 floor; free the GPU and retry")

    monkeypatch.setattr(cli, "warmup_throughput", slow)
    result = invoke(
        "run",
        "--policy",
        str(w["policy"]),
        "--plan",
        str(w["plan"]),
        "--from-file",
        str(w["index"]),
        "--artifact-root",
        str(w["artifacts"]),
        "--run-root",
        str(w["root"] / "run"),
    )
    assert result.exit_code != 0 and "free the GPU" in result.output
    assert not (w["root"] / "run").exists()


def test_blind_refuses_a_key_nested_under_the_packet_directory(workspace: dict[str, Path]) -> None:
    w = workspace
    result = invoke(
        "blind",
        "--run-root",
        str(w["root"]),
        "--blueprint",
        str(w["blueprint"]),
        "--placement",
        str(w["placement"]),
        "--from-file",
        str(w["index"]),
        "--artifact-root",
        str(w["artifacts"]),
        "--packet-out",
        str(w["root"] / "share" / "packet.json"),
        "--key-out",
        str(w["root"] / "share" / "private" / "key.json"),
    )
    assert result.exit_code != 0 and "outside the reviewer packet" in result.output
    assert not (w["root"] / "share").exists()


def test_unreachable_local_server_is_a_clean_refusal(
    workspace: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    import httpx

    w = workspace

    def down(_policy: Any) -> dict[str, Any]:
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(cli, "runtime_preflight", down)
    result = invoke(
        "run",
        "--policy",
        str(w["policy"]),
        "--plan",
        str(w["plan"]),
        "--from-file",
        str(w["index"]),
        "--artifact-root",
        str(w["artifacts"]),
        "--run-root",
        str(w["root"] / "run"),
    )
    assert result.exit_code != 0 and "refused before execution: connection refused" in result.output
    assert "Traceback" not in result.output


def test_workbook_command_requires_matching_attested_blueprint(
    workspace: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    from deepr.cli.commands import eval_expert_value

    w = workspace
    run_root = w["root"] / "run"
    common = ["--from-file", str(w["index"]), "--artifact-root", str(w["artifacts"])]
    assert (
        invoke(
            "run", "--policy", str(w["policy"]), "--plan", str(w["plan"]), *common, "--run-root", str(run_root)
        ).exit_code
        == 0
    )
    packet, key = w["root"] / "review" / "packet.json", w["root"] / "private" / "key.json"
    assert (
        invoke(
            "blind",
            "--run-root",
            str(run_root),
            "--blueprint",
            str(w["blueprint"]),
            "--placement",
            str(w["placement"]),
            *common,
            "--packet-out",
            str(packet),
            "--key-out",
            str(key),
        ).exit_code
        == 0
    )
    labels = w["root"] / "labels.json"
    labels.write_text(
        json.dumps(
            {
                "reviewer": {"id": "r1"},
                "labels": [{"opaque_id": e["opaque_id"]} for e in json.loads(key.read_text())["entries"]],
            }
        )
    )
    binding = w["root"] / "binding.json"
    assert (
        invoke(
            "bind-labels",
            "--run-root",
            str(run_root),
            "--key",
            str(key),
            "--packet",
            str(packet),
            "--labels",
            str(labels),
            "--output",
            str(binding),
        ).exit_code
        == 0
    )
    claims = w["root"] / "claims.json"
    claims.write_text(json.dumps({"source_worlds": []}))

    class Mismatched:
        expert_name, revision, content_hash = "Other", 1, "0" * 64
        acceptance_cases: list[Any] = []

    monkeypatch.setattr(eval_expert_value, "_load_current_blueprint", lambda _name: Mismatched())
    result = invoke(
        "workbook",
        "--run-root",
        str(run_root),
        "--expert",
        "Other",
        "--placement",
        str(w["placement"]),
        "--world-claims",
        str(claims),
        "--key",
        str(key),
        "--binding",
        str(binding),
        "--review-set-id",
        "r",
        "--output",
        str(w["root"] / "workbook.json"),
    )
    assert (
        result.exit_code != 0
        and "Workbook refused" in result.output
        and "apply the reviewed blueprint" in result.output
    )
    assert not (w["root"] / "workbook.json").exists()


@pytest.mark.parametrize(
    "fault",
    [
        "duplicate",
        "extra-arm",
        "different-world",
        "unplanned-cell",
        "wrong-placement",
        "duplicate-plan",
        "swapped-arms",
        "reused-answer",
        "duplicate-placement",
        "wrong-worker",
        "missing-question",
        "duplicate-blueprint",
    ],
)
def test_blind_refuses_nonmatching_cells_before_writing(workspace: dict[str, Path], fault: str) -> None:
    w = workspace
    run_root = w["root"] / "run"
    common = ["--from-file", str(w["index"]), "--artifact-root", str(w["artifacts"])]
    result = invoke(
        "run", "--policy", str(w["policy"]), "--plan", str(w["plan"]), *common, "--run-root", str(run_root), "--json"
    )
    assert result.exit_code == 0, result.output
    cells = run_root / "cells"
    original = next((cells / "world-1" / "c1").glob("*.json"))
    cell = json.loads(original.read_bytes())
    if fault == "duplicate":
        (cells / "second-copy.json").write_bytes(original.read_bytes())
    elif fault == "unplanned-cell":
        # The new location matches the altered metadata but conflicts with the plan.
        cell["source_world_id"] = "world-2"
        moved = cells / "world-2" / "c1" / original.name
        moved.parent.mkdir()
        original.rename(moved)
        moved.write_text(json.dumps(cell), encoding="utf-8")
    elif fault == "missing-question":
        del cell["question_sha256"]
        original.write_text(json.dumps(cell), encoding="utf-8")
    elif fault == "duplicate-blueprint":
        blueprint = json.loads(w["blueprint"].read_bytes())
        item = blueprint["acceptance_cases"][0]
        blueprint["acceptance_cases"].append({**item, "success_criteria": ["altered criteria"]})
        w["blueprint"].write_text(json.dumps(blueprint), encoding="utf-8")
    elif fault in {"swapped-arms", "reused-answer", "wrong-worker"}:
        peer_path = next(p for p in original.parent.glob("*.json") if p != original)
        peer = json.loads(peer_path.read_bytes())
        if fault == "swapped-arms":
            cell["arm"], peer["arm"] = peer["arm"], cell["arm"]
            peer_path.write_text(json.dumps(peer), encoding="utf-8")
        elif fault == "wrong-worker":
            cell["worker_id"] = peer["worker_id"]
        else:
            cell["answer_ref"] = peer["answer_ref"]
            cell["answer_sha256"] = peer["answer_sha256"]
        original.write_text(json.dumps(cell), encoding="utf-8")
    elif fault == "duplicate-placement":
        placement = json.loads(w["placement"].read_bytes())
        placement["cases"].insert(0, {"acceptance_case_id": "c1", "source_world_id": "world-2"})
        w["placement"].write_text(json.dumps(placement), encoding="utf-8")
    elif fault == "wrong-placement":
        placement = json.loads(w["placement"].read_bytes())
        placement["cases"][0]["source_world_id"] = "world-2"
        w["placement"].write_text(json.dumps(placement), encoding="utf-8")
    elif fault == "duplicate-plan":
        plan = json.loads((run_root / "plan.json").read_bytes())
        plan["cases"].append(plan["cases"][0])
        (run_root / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
    else:
        if fault == "extra-arm":
            cell["arm"] = "other"
        else:
            cell["source_world_id"] = "world-2"
        original.write_text(json.dumps(cell), encoding="utf-8")

    packet, key = w["root"] / "review" / "packet.json", w["root"] / "private" / "key.json"
    result = invoke(
        "blind",
        "--run-root",
        str(run_root),
        "--blueprint",
        str(w["blueprint"]),
        "--placement",
        str(w["placement"]),
        *common,
        "--packet-out",
        str(packet),
        "--key-out",
        str(key),
    )
    assert result.exit_code == 1, result.output
    assert "Blinding refused" in result.output
    assert not packet.exists() and not key.exists()
