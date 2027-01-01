"""Offline $0 unit tests for native llama.cpp resolver, caching, schema hook, and CLI pin command."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import httpx
import pytest
from click.testing import CliRunner

from deepr.backends.llama_cpp import LlamaCppBackend
from deepr.backends.llama_cpp_admission import (
    LlamaCppAdmissionError,
    build_pinned_launch_receipt,
    load_launch_receipt,
    save_launch_receipt,
)
from deepr.backends.local_backend_resolver import (
    LLAMA_CPP_LAUNCH_RECEIPT_ENV,
    make_llama_cpp_consult_client,
    make_llama_cpp_study_completion,
    resolve_llama_cpp_runtime,
)
from deepr.cli.commands.capacity import capacity
from deepr.cli.commands.semantic.study_backend import StudyBackendError, _build_local_backend, build_study_backend
from deepr.experts.brief_contracts import brief_json_schema
from deepr.experts.chat_backends import ExpertChatRequest
from deepr.experts.consult import (
    ConsultBackendError,
    build_synthesis_backend,
    resolve_consult_local_model,
)
from deepr.experts.council_synthesis_runtime import _local_native_synthesis
from deepr.experts.semantic_model_gate import require_zero_dollar_client


def _make_runtime_files(tmp_path: Path) -> tuple[Path, Path, Path]:
    binary = tmp_path / "llama-server.exe"
    binary.write_bytes(b"fake-llama-server-binary")
    shard1 = tmp_path / "Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf"
    shard2 = tmp_path / "Qwen4-35B-A3B-UD-IQ4_XS-00002-of-00002.gguf"
    shard1.write_bytes(b"shard-one-bytes")
    shard2.write_bytes(b"shard-two-bytes")
    return binary, shard1, shard2


def _mock_llama_transport(
    captured_bodies: list[dict[str, object]],
    *,
    props: dict[str, object] | None = None,
) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/health":
            return httpx.Response(200, json={"status": "ok"})
        if request.url.path == "/props":
            return httpx.Response(200, json=props or {"role": "model", "n_ctx": 32768})
        if request.url.path == "/v1/models":
            return httpx.Response(200, json={"data": [{"id": "qwen4-35b-local"}]})
        if request.url.path == "/v1/chat/completions":
            captured_bodies.append(json.loads(request.content.decode("utf-8")))
            return httpx.Response(
                200,
                json={
                    "id": "cmpl_test_1",
                    "model": "qwen4-35b-local",
                    "choices": [
                        {
                            "index": 0,
                            "finish_reason": "stop",
                            "message": {"role": "assistant", "content": '{"orientation":"ok","positions":[]}'},
                        }
                    ],
                    "usage": {"prompt_tokens": 42, "completion_tokens": 11},
                },
            )
        return httpx.Response(404, json={"error": "not found"})

    return httpx.MockTransport(handler)


def test_resolve_llama_cpp_runtime_returns_none_when_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(LLAMA_CPP_LAUNCH_RECEIPT_ENV, raising=False)
    assert resolve_llama_cpp_runtime() is None


@pytest.mark.parametrize("timeout_seconds", [True, False, 29, 1801, 30.0, "600", float("inf"), float("nan")])
@pytest.mark.parametrize("configured", [False, True])
def test_invalid_native_timeout_refuses_before_receipt_or_fallback(
    monkeypatch: pytest.MonkeyPatch, timeout_seconds: object, configured: bool
) -> None:
    from deepr.backends import local_backend_resolver as resolver

    if configured:
        monkeypatch.setenv(LLAMA_CPP_LAUNCH_RECEIPT_ENV, "never-open.json")
    else:
        monkeypatch.delenv(LLAMA_CPP_LAUNCH_RECEIPT_ENV, raising=False)

    def unexpected(*args, **kwargs):
        raise AssertionError("invalid timeout must be refused before resolving a receipt")

    monkeypatch.setattr(resolver, "resolve_launch_receipt_path", unexpected)
    with pytest.raises(LlamaCppAdmissionError) as exc:
        resolve_llama_cpp_runtime(timeout_seconds=timeout_seconds)  # type: ignore[arg-type]
    assert exc.value.reason == "invalid_request"


def test_llama_cpp_cache_prompt_and_study_json_schema_wire_format(tmp_path: Path) -> None:
    binary, shard1, _ = _make_runtime_files(tmp_path)
    receipt = build_pinned_launch_receipt(
        base_url="http://127.0.0.1:8090",
        pid=4242,
        executable_path=binary,
        model_path=shard1,
        model_id="qwen4-35b-local",
        context_tokens=32768,
        quantization="UD-IQ4_XS",
    )
    bodies: list[dict[str, object]] = []
    backend = LlamaCppBackend(
        receipt,
        process_verifier=lambda _p, _e: True,
        transport=_mock_llama_transport(bodies),
    )

    # Default cache_prompt=True and explicit override False
    asyncio.run(
        backend.complete(
            ExpertChatRequest(
                model="qwen4-35b-local",
                messages=[{"role": "user", "content": "Hello"}],
            )
        )
    )
    asyncio.run(
        backend.complete(
            ExpertChatRequest(
                model="qwen4-35b-local",
                messages=[{"role": "user", "content": "Uncached"}],
                extra={"cache_prompt": False},
            )
        )
    )
    assert bodies[0]["cache_prompt"] is True
    assert bodies[1]["cache_prompt"] is False

    # Study completion helper + .with_json_schema(brief_json_schema)
    runtime_path = tmp_path / "launch.json"
    save_launch_receipt(receipt, runtime_path)
    resolved = resolve_llama_cpp_runtime(
        runtime_path,
        process_verifier=lambda _p, _e: True,
        transport=_mock_llama_transport(bodies),
    )
    assert resolved is not None
    study_completion = make_llama_cpp_study_completion(resolved, max_tokens=1024)
    schema = brief_json_schema(["mechanism-1"])
    constrained = study_completion.with_json_schema(schema)  # type: ignore[attr-defined]
    text = asyncio.run(constrained("Synthesize findings"))
    assert json.loads(text)["orientation"] == "ok"
    sent = bodies[-1]
    assert sent["cache_prompt"] is True
    assert sent["response_format"]["type"] == "json_schema"
    assert sent["response_format"]["json_schema"]["strict"] is True
    assert sent["response_format"]["json_schema"]["schema"] == schema
    assert "reasoning_budget_tokens" not in sent
    assert "requested_reasoning_budget_tokens" not in resolved.backend.receipts[-1]

    bounded = make_llama_cpp_study_completion(resolved, max_tokens=4096, reasoning_budget_tokens=512)
    bounded_schema = bounded.with_json_schema(schema)  # type: ignore[attr-defined]
    asyncio.run(bounded_schema("Bounded reasoning, then findings"))
    assert bodies[-1]["reasoning_budget_tokens"] == 512
    assert bodies[-1]["max_tokens"] == 4096
    assert bodies[-1]["response_format"]["json_schema"]["schema"] == schema
    assert "chat_template_kwargs" not in bodies[-1]
    assert resolved.backend.receipts[-1]["requested_reasoning_budget_tokens"] == 512
    assert resolved.backend.receipts[-1]["requested_output_token_limit"] == 4096

    for invalid in (None, True, 4096.0, "4096", 1e100, 16001, 1535):
        with pytest.raises(LlamaCppAdmissionError) as exc:
            make_llama_cpp_study_completion(
                resolved,
                max_tokens=invalid,
                reasoning_budget_tokens=512,  # type: ignore[arg-type]
            )
        assert exc.value.reason == "invalid_request"

    legacy = make_llama_cpp_study_completion(resolved, max_tokens="4096")  # type: ignore[arg-type]
    asyncio.run(legacy("Legacy limit normalization"))
    assert bodies[-1]["max_tokens"] == 4096
    assert "reasoning_budget_tokens" not in bodies[-1]

    consult = make_llama_cpp_consult_client(resolved, default_max_tokens="4096")  # type: ignore[arg-type]
    with pytest.raises(LlamaCppAdmissionError) as exc:
        asyncio.run(
            consult(
                ExpertChatRequest(
                    model="qwen4-35b-local",
                    messages=[{"role": "user", "content": "hi"}],
                    extra={"reasoning_budget_tokens": 512},
                )
            )
        )
    assert exc.value.reason == "invalid_request"


def test_pinned_runtime_consult_and_study_dispatch_fail_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    binary, shard1, shard2 = _make_runtime_files(tmp_path)
    receipt = build_pinned_launch_receipt(
        base_url="http://127.0.0.1:8090",
        pid=4242,
        executable_path=binary,
        model_path=shard1,
        model_id="qwen4-35b-local",
        context_tokens=32768,
        quantization="UD-IQ4_XS",
    )
    receipt_path = tmp_path / "launch.json"
    save_launch_receipt(receipt, receipt_path)
    monkeypatch.setenv(LLAMA_CPP_LAUNCH_RECEIPT_ENV, str(receipt_path))

    bodies: list[dict[str, object]] = []
    fake_runtime = resolve_llama_cpp_runtime(
        receipt_path,
        process_verifier=lambda _p, _e: True,
        transport=_mock_llama_transport(bodies),
    )
    assert fake_runtime is not None

    # Mock runtime resolver cleanly to inject loopback MockTransport (no socket used)
    monkeypatch.setattr(
        "deepr.backends.local_backend_resolver.resolve_llama_cpp_runtime",
        lambda *_args, **_kwargs: fake_runtime,
    )

    consult_backend = build_synthesis_backend(use_local=True, local_model=None)
    assert consult_backend.provider == "local"
    assert consult_backend.model == "qwen4-35b-local"
    assert consult_backend.allow_live_fallback is False
    require_zero_dollar_client(consult_backend.client, capacity_source="local")

    response = asyncio.run(
        _local_native_synthesis(
            consult_backend.client.complete,
            model=consult_backend.model,
            system_prompt="System prompt",
            user_prompt="Question",
            output_tokens=512,
            context_tokens=32768,
        )
    )
    assert response.usage["cost"] == 0.0
    assert response.usage["tokens_input"] == 42
    assert response.usage["tokens_output"] == 11
    assert "ok" in response.text

    resolved_model, source = asyncio.run(resolve_consult_local_model(["pkg"], None))
    assert resolved_model == "qwen4-35b-local"
    assert "launch.json" in source

    study_backend = _build_local_backend(profile=None, model=None, max_tokens=1500)
    assert study_backend.capacity_source == "local:llama_cpp:qwen4-35b-local"
    assert study_backend.model == "qwen4-35b-local"
    contract = study_backend.model_contract()
    assert contract["protocol"] == "llama-cpp-native-study-v1"
    assert contract["options"]["cache_prompt"] is True
    assert "reasoning_budget_tokens" not in contract["options"]

    bounded_study = build_study_backend(
        profile=None,
        local=True,
        model="qwen4-35b-local",
        native_max_output_tokens=4096,
        native_reasoning_budget_tokens=512,
    )
    assert bounded_study.model_contract()["options"]["max_tokens"] == 4096
    assert bounded_study.model_contract()["options"]["reasoning_budget_tokens"] == 512
    asyncio.run(bounded_study.completion("A bounded mechanism study"))
    assert bodies[-1]["reasoning_budget_tokens"] == 512

    # Model mismatch must fail closed rather than falling back to Ollama
    with pytest.raises(ConsultBackendError, match=r"does not match pinned llama\.cpp"):
        build_synthesis_backend(use_local=True, local_model="different-model")
    with pytest.raises(ConsultBackendError, match=r"does not match pinned llama\.cpp"):
        asyncio.run(resolve_consult_local_model(["pkg"], "different-model"))
    with pytest.raises(StudyBackendError, match=r"does not match pinned llama\.cpp"):
        _build_local_backend(profile=None, model="different-model", max_tokens=1500)

    # Consult client preserves __call__ forwarding before tampering
    client = make_llama_cpp_consult_client(fake_runtime)
    res = asyncio.run(client(ExpertChatRequest(model="qwen4-35b-local", messages=[{"role": "user", "content": "hi"}])))
    assert json.loads(res.text)["orientation"] == "ok"

    # Restore real resolver and tamper shard -> admission failure must raise rather than fall back
    monkeypatch.undo()
    monkeypatch.setenv(LLAMA_CPP_LAUNCH_RECEIPT_ENV, str(receipt_path))
    shard2.write_bytes(b"TAMPERED-bytes!")
    with pytest.raises(ConsultBackendError, match="admission refused"):
        build_synthesis_backend(use_local=True, local_model=None)
    with pytest.raises(StudyBackendError, match="admission refused"):
        _build_local_backend(profile=None, model=None, max_tokens=1500)
    with pytest.raises(LlamaCppAdmissionError):
        resolve_llama_cpp_runtime()


def test_cli_pin_llama_cpp_command(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    binary, shard1, _ = _make_runtime_files(tmp_path)
    out = tmp_path / "pinned.json"
    runner = CliRunner()

    result = runner.invoke(
        capacity,
        [
            "pin-llama-cpp",
            "--base-url",
            "http://127.0.0.1:8080",
            "--pid",
            "4242",
            "--executable",
            str(binary),
            "--model-path",
            str(shard1),
            "--model-id",
            "qwen4-35b-local",
            "--context-tokens",
            "32768",
            "--quantization",
            "UD-IQ4_XS",
            "--output",
            str(out),
            "--skip-verify",
            "--json",
        ],
    )
    assert result.exit_code == 0, result.output
    parsed = json.loads(result.output)
    assert parsed["ok"] is True
    assert parsed["verified"] is False
    assert parsed["env_var"] == LLAMA_CPP_LAUNCH_RECEIPT_ENV
    loaded = load_launch_receipt(out)
    assert loaded.model_id == "qwen4-35b-local"
    assert len(loaded.shards) == 2

    # Non-skip-verify invokes verify_llama_cpp_admission_sync
    called: list[str] = []
    monkeypatch.setattr(
        "deepr.backends.llama_cpp_admission.verify_llama_cpp_admission_sync",
        lambda r, **_kw: called.append(r.model_id) or {"health": {"status": "ok"}},
    )
    verified_out = tmp_path / "verified.json"
    res2 = runner.invoke(
        capacity,
        [
            "pin-llama-cpp",
            "--pid",
            "4242",
            "--executable",
            str(binary),
            "--model-path",
            str(shard1),
            "--model-id",
            "qwen4-35b-local",
            "--output",
            str(verified_out),
            "--json",
        ],
    )
    assert res2.exit_code == 0, res2.output
    assert called == ["qwen4-35b-local"]
    assert json.loads(res2.output)["verified"] is True

    # Remote host refused fail-closed with exit 1
    bad_res = runner.invoke(
        capacity,
        [
            "pin-llama-cpp",
            "--base-url",
            "https://remote.example.com",
            "--pid",
            "4242",
            "--executable",
            str(binary),
            "--model-path",
            str(shard1),
            "--model-id",
            "qwen4-35b-local",
            "--output",
            str(tmp_path / "bad.json"),
            "--skip-verify",
            "--json",
        ],
    )
    assert bad_res.exit_code == 1
    assert json.loads(bad_res.output)["reason"] == "endpoint_not_owned"
