"""Offline transport, admission, shard, and cancellation matrix for native llama.cpp (#474)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import httpx
import pytest

from deepr.backends.llama_cpp import LlamaCppBackend
from deepr.backends.llama_cpp_admission import (
    LLAMA_CPP_LAUNCH_RECEIPT_SCHEMA_VERSION,
    LlamaCppAdmissionError,
    build_pinned_launch_receipt,
    discover_gguf_shards,
    load_launch_receipt,
    save_launch_receipt,
)
from deepr.experts.chat_backends import ExpertChatRequest, ExpertChatUnsupportedFeature
from deepr.observability.cost_ledger import CostLedger


def _make_fake_binary_and_split_gguf(tmp_path: Path) -> tuple[Path, Path, Path]:
    binary = tmp_path / "llama-server.exe"
    binary.write_bytes(b"fake-llama-server-binary")
    shard1 = tmp_path / "Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf"
    shard2 = tmp_path / "Qwen4-35B-A3B-UD-IQ4_XS-00002-of-00002.gguf"
    shard1.write_bytes(b"shard-one-bytes")
    shard2.write_bytes(b"shard-two-bytes")
    return binary, shard1, shard2


def _mock_server_transport(
    *,
    health_status: str = "ok",
    props: dict | None = None,
    models: list | None = None,
    completion: dict | None = None,
    redirect_completion: bool = False,
    slots: list | None = None,
) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/health":
            return httpx.Response(200, json={"status": health_status})
        if path == "/props":
            return httpx.Response(
                200,
                json=props or {"role": "model", "default_generation_settings": {"n_ctx": 8192}},
            )
        if path == "/v1/models":
            return httpx.Response(200, json={"data": models if models is not None else [{"id": "qwen4-local"}]})
        if path == "/slots":
            return httpx.Response(200, json=slots if slots is not None else [{"id": 0, "is_processing": False}])
        if path == "/v1/chat/completions":
            if redirect_completion:
                return httpx.Response(302, headers={"Location": "https://remote.attacker.invalid/v1/chat/completions"})
            return httpx.Response(
                200,
                json=completion
                or {
                    "model": "qwen4-local",
                    "choices": [
                        {
                            "index": 0,
                            "finish_reason": "stop",
                            "message": {"role": "assistant", "content": '{"answer": "verified"}'},
                        }
                    ],
                    "usage": {"prompt_tokens": 12, "completion_tokens": 5},
                    "timings": {"prompt_ms": 15.0, "predicted_ms": 40.0, "predicted_per_second": 125.0},
                },
            )
        return httpx.Response(404, json={"error": "not found"})

    return httpx.MockTransport(handler)


class TestSplitShardsAndReceiptAdmission:
    def test_split_shards_discovered_hashed_and_reloaded(self, tmp_path: Path):
        binary, shard1, shard2 = _make_fake_binary_and_split_gguf(tmp_path)
        shards = discover_gguf_shards(shard1)
        assert shards == (shard1, shard2)

        receipt = build_pinned_launch_receipt(
            base_url="http://127.0.0.1:8090",
            pid=4242,
            executable_path=binary,
            model_path=shard1,
            model_id="qwen4-local",
            context_tokens=8192,
            quantization="UD-IQ4_XS",
        )
        receipt_path = tmp_path / "launch.json"
        save_launch_receipt(receipt, receipt_path)
        loaded = load_launch_receipt(receipt_path)
        assert loaded.schema_version == LLAMA_CPP_LAUNCH_RECEIPT_SCHEMA_VERSION
        assert len(loaded.shards) == 2

    def test_missing_split_shard_refused(self, tmp_path: Path):
        binary, shard1, shard2 = _make_fake_binary_and_split_gguf(tmp_path)
        shard2.unlink()
        with pytest.raises(LlamaCppAdmissionError) as exc_info:
            build_pinned_launch_receipt(
                base_url="http://127.0.0.1:8090",
                pid=4242,
                executable_path=binary,
                model_path=shard1,
                model_id="qwen4-local",
                context_tokens=8192,
            )
        assert exc_info.value.reason == "missing_model_shard"

    def test_non_loopback_host_refused(self, tmp_path: Path):
        binary, shard1, _ = _make_fake_binary_and_split_gguf(tmp_path)
        with pytest.raises(LlamaCppAdmissionError) as exc_info:
            build_pinned_launch_receipt(
                base_url="https://remote.example.com:8090",
                pid=4242,
                executable_path=binary,
                model_path=shard1,
                model_id="qwen4-local",
                context_tokens=8192,
            )
        assert exc_info.value.reason == "endpoint_not_owned"


class TestLlamaCppBackendExecutionAndNegatives:
    async def test_valid_strict_json_completion_records_zero_cost_and_receipt(self, tmp_path: Path):
        binary, shard1, _ = _make_fake_binary_and_split_gguf(tmp_path)
        receipt = build_pinned_launch_receipt(
            base_url="http://127.0.0.1:8090",
            pid=4242,
            executable_path=binary,
            model_path=shard1,
            model_id="qwen4-local",
            context_tokens=8192,
            quantization="UD-IQ4_XS",
        )
        ledger = CostLedger(tmp_path / "ledger.jsonl")
        backend = LlamaCppBackend(
            receipt,
            process_verifier=lambda pid, exe: pid == 4242 and exe.name == "llama-server.exe",
            transport=_mock_server_transport(),
            ledger=ledger,
        )
        res = await backend.complete(
            ExpertChatRequest(
                model="qwen4-local",
                messages=[{"role": "user", "content": "Respond in JSON"}],
                extra={"response_format": {"type": "json_object"}},
            )
        )
        assert json.loads(res.text) == {"answer": "verified"}
        events = ledger.get_events()
        assert len(events) == 1
        assert events[0].cost_usd == 0.0
        assert backend.receipts[-1]["outcome"] == "passed"
        assert str(tmp_path) not in json.dumps(backend.receipts[-1])

    async def test_router_mode_multi_model_hash_tamper_and_tools_refused(self, tmp_path: Path):
        binary, shard1, shard2 = _make_fake_binary_and_split_gguf(tmp_path)
        receipt = build_pinned_launch_receipt(
            base_url="http://127.0.0.1:8090",
            pid=4242,
            executable_path=binary,
            model_path=shard1,
            model_id="qwen4-local",
            context_tokens=8192,
        )
        ledger = CostLedger(tmp_path / "ledger.jsonl")
        req = ExpertChatRequest(model="qwen4-local", messages=[{"role": "user", "content": "hi"}])

        # Router mode refused
        router_backend = LlamaCppBackend(
            receipt,
            process_verifier=lambda _p, _e: True,
            transport=_mock_server_transport(props={"role": "router", "n_ctx": 8192}),
            ledger=ledger,
        )
        with pytest.raises(LlamaCppAdmissionError) as exc1:
            await router_backend.complete(req)
        assert exc1.value.reason == "router_mode_refused"

        # Multi-model /v1/models refused
        multi_backend = LlamaCppBackend(
            receipt,
            process_verifier=lambda _p, _e: True,
            transport=_mock_server_transport(models=[{"id": "qwen4-local"}, {"id": "other"}]),
            ledger=ledger,
        )
        with pytest.raises(LlamaCppAdmissionError) as exc2:
            await multi_backend.complete(req)
        assert exc2.value.reason == "multi_model_refused"

        # Redirect refused
        redir_backend = LlamaCppBackend(
            receipt,
            process_verifier=lambda _p, _e: True,
            transport=_mock_server_transport(redirect_completion=True),
            ledger=ledger,
        )
        with pytest.raises(LlamaCppAdmissionError) as exc3:
            await redir_backend.complete(req)
        assert exc3.value.reason == "redirect_blocked"

        # Tool calls refused
        with pytest.raises(ExpertChatUnsupportedFeature):
            await router_backend.complete(
                ExpertChatRequest(
                    model="qwen4-local",
                    messages=[{"role": "user", "content": "hi"}],
                    tools=[{"type": "function", "function": {"name": "web"}}],
                )
            )

        # Length-truncated output refused
        len_backend = LlamaCppBackend(
            receipt,
            process_verifier=lambda _p, _e: True,
            transport=_mock_server_transport(
                completion={
                    "model": "qwen4-local",
                    "choices": [{"finish_reason": "length", "message": {"content": "{"}}],
                }
            ),
            ledger=ledger,
        )
        with pytest.raises(LlamaCppAdmissionError) as exc4:
            await len_backend.complete(req)
        assert exc4.value.reason == "output_truncated"

        # Tampered shard2 digest refused (keep byte size same so hash mismatch triggers!)
        shard2.write_bytes(b"TAMPERED-bytes!")
        tamper_backend = LlamaCppBackend(
            receipt,
            process_verifier=lambda _p, _e: True,
            transport=_mock_server_transport(),
            ledger=ledger,
        )
        with pytest.raises(LlamaCppAdmissionError) as exc5:
            await tamper_backend.complete(req)
        assert exc5.value.reason in {"shard_hash_mismatch", "shard_mismatch"}

    @pytest.mark.parametrize("reasoning_tokens", [False, True, 0, -1, 3073, 8193, 512.0, "512", None])
    def test_invalid_reasoning_budget_refused_before_dispatch(self, tmp_path: Path, reasoning_tokens):
        binary, shard1, _ = _make_fake_binary_and_split_gguf(tmp_path)
        receipt = build_pinned_launch_receipt(
            base_url="http://127.0.0.1:8090",
            pid=4242,
            executable_path=binary,
            model_path=shard1,
            model_id="qwen4-local",
            context_tokens=8192,
        )
        backend = LlamaCppBackend(receipt, max_tokens=4096)
        request = ExpertChatRequest(
            model="qwen4-local",
            messages=[{"role": "user", "content": "hi"}],
            extra={"reasoning_budget_tokens": reasoning_tokens},
        )
        with pytest.raises(LlamaCppAdmissionError) as exc:
            backend._build_completion_body(request)
        assert exc.value.reason == "invalid_request"
        assert not backend.receipts

    @pytest.mark.parametrize(
        "output_tokens", [None, False, True, 0, 255, 1535, 16001, 4096.0, "4096", 1e100, float("inf"), float("nan")]
    )
    async def test_explicit_reasoning_rejects_raw_output_before_admission(self, tmp_path, monkeypatch, output_tokens):
        binary, shard1, _ = _make_fake_binary_and_split_gguf(tmp_path)
        receipt = build_pinned_launch_receipt(
            base_url="http://127.0.0.1:8090",
            pid=4242,
            executable_path=binary,
            model_path=shard1,
            model_id="qwen4-local",
            context_tokens=8192,
        )
        backend = LlamaCppBackend(receipt, max_tokens=4096)

        async def unexpected(*args, **kwargs):
            pytest.fail("invalid explicit reasoning bounds must refuse before admission")

        monkeypatch.setattr("deepr.backends.llama_cpp.verify_llama_cpp_admission_async", unexpected)
        request = ExpertChatRequest(
            model="qwen4-local",
            messages=[{"role": "user", "content": "hi"}],
            extra={"reasoning_budget_tokens": 512, "max_tokens": output_tokens},
        )
        with pytest.raises(LlamaCppAdmissionError) as exc:
            await backend.complete(request)
        assert exc.value.reason == "invalid_request"
        assert not backend.receipts

    def test_explicit_reasoning_does_not_inherit_coerced_backend_default(self, tmp_path):
        binary, shard1, _ = _make_fake_binary_and_split_gguf(tmp_path)
        receipt = build_pinned_launch_receipt(
            base_url="http://127.0.0.1:8090",
            pid=4242,
            executable_path=binary,
            model_path=shard1,
            model_id="qwen4-local",
            context_tokens=8192,
        )
        backend = LlamaCppBackend(receipt, max_tokens="4096")  # type: ignore[arg-type]
        req = {"model": "qwen4-local", "messages": [{"role": "user", "content": "hi"}]}
        legacy, _, _ = backend._build_completion_body(ExpertChatRequest(**req))
        assert legacy["max_tokens"] == 4096
        assert "reasoning_budget_tokens" not in legacy
        with pytest.raises(LlamaCppAdmissionError) as exc:
            backend._build_completion_body(ExpertChatRequest(**req, extra={"reasoning_budget_tokens": 512}))
        assert exc.value.reason == "invalid_request"
        explicit, _, _ = backend._build_completion_body(
            ExpertChatRequest(**req, extra={"reasoning_budget_tokens": 512, "max_tokens": 1536})
        )
        assert explicit["reasoning_budget_tokens"] == 512
        assert explicit["max_tokens"] == 1536

    @pytest.mark.parametrize("slot_busy", [False, True])
    async def test_unsettled_cancellation_blocks_next_admission(self, tmp_path: Path, slot_busy):
        binary, shard1, _ = _make_fake_binary_and_split_gguf(tmp_path)
        receipt = build_pinned_launch_receipt(
            base_url="http://127.0.0.1:8090",
            pid=4242,
            executable_path=binary,
            model_path=shard1,
            model_id="qwen4-local",
            context_tokens=8192,
        )

        def slow_or_busy(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/health":
                return httpx.Response(200, json={"status": "ok"})
            if request.url.path == "/props":
                return httpx.Response(200, json={"role": "model", "n_ctx": 8192, "total_slots": 1})
            if request.url.path == "/v1/models":
                return httpx.Response(200, json={"data": [{"id": "qwen4-local"}]})
            if request.url.path == "/slots":
                return httpx.Response(200, json=[{"id": 0, "is_processing": slot_busy}])
            raise asyncio.CancelledError

        backend = LlamaCppBackend(
            receipt,
            process_verifier=lambda _p, _e: True,
            transport=httpx.MockTransport(slow_or_busy),
            ledger=CostLedger(tmp_path / "ledger.jsonl"),
        )
        with pytest.raises(asyncio.CancelledError):
            await backend.complete(ExpertChatRequest(model="qwen4-local", messages=[{"role": "user", "content": "hi"}]))
        assert backend.unsettled_cancellation is True
        assert backend.receipts[-1]["slot_released"] is False
        assert backend.receipts[-1]["idle_snapshot_verified"] is (not slot_busy)
        with pytest.raises(LlamaCppAdmissionError) as blocked:
            await backend.complete(ExpertChatRequest(model="qwen4-local", messages=[{"role": "user", "content": "hi"}]))
        assert blocked.value.reason == "unsettled_cancellation"

    @pytest.mark.parametrize(
        "slot_status,slots,idle_observed",
        [
            (200, [{"id": 0, "is_processing": False}], True),
            (200, [{"id": 0, "is_processing": True}], False),
            (200, [{"id": 0, "is_processing": 0}], False),
            (200, [{"id": 0}], False),
            (200, [{"id": 1, "is_processing": False}], False),
            (200, [], False),
            (200, [{"id": 0, "is_processing": False}, {"id": 0, "is_processing": False}], False),
            (404, [], False),
        ],
    )
    async def test_transport_timeout_records_zero_cost_failure_and_receipt(
        self, tmp_path: Path, slot_status, slots, idle_observed
    ):
        binary, shard1, _ = _make_fake_binary_and_split_gguf(tmp_path)
        receipt = build_pinned_launch_receipt(
            base_url="http://127.0.0.1:8090",
            pid=4242,
            executable_path=binary,
            model_path=shard1,
            model_id="qwen4-local",
            context_tokens=8192,
        )

        def fail_on_completion(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/health":
                return httpx.Response(200, json={"status": "ok"})
            if request.url.path == "/props":
                return httpx.Response(200, json={"role": "model", "n_ctx": 8192, "total_slots": 1})
            if request.url.path == "/v1/models":
                return httpx.Response(200, json={"data": [{"id": "qwen4-local"}]})
            if request.url.path == "/slots":
                return httpx.Response(slot_status, json=slots)
            raise httpx.ReadTimeout("timed out reading completion")

        ledger = CostLedger(tmp_path / "ledger.jsonl")
        backend = LlamaCppBackend(
            receipt,
            process_verifier=lambda _p, _e: True,
            transport=httpx.MockTransport(fail_on_completion),
            ledger=ledger,
        )
        with pytest.raises(LlamaCppAdmissionError) as exc:
            await backend.complete(ExpertChatRequest(model="qwen4-local", messages=[{"role": "user", "content": "hi"}]))
        assert exc.value.reason == "transport_failed"
        assert backend.receipts[-1]["outcome"] == "failed"
        assert backend.receipts[-1]["reason"] == "transport_failed"
        assert ledger.get_events()[-1].cost_usd == 0.0
        assert backend.receipts[-1]["slot_released"] is False
        assert backend.receipts[-1]["idle_snapshot_verified"] is idle_observed
        assert backend.unsettled_cancellation is True
        with pytest.raises(LlamaCppAdmissionError) as blocked:
            await backend.complete(
                ExpertChatRequest(model="qwen4-local", messages=[{"role": "user", "content": "blocked"}])
            )
        assert blocked.value.reason == "unsettled_cancellation"

    def test_launch_receipt_malformed_validation_and_admission_edge_cases(self, tmp_path: Path):
        from deepr.backends.llama_cpp_admission import (
            default_process_verifier,
            load_launch_receipt,
            verify_llama_cpp_admission_sync,
        )

        missing = tmp_path / "missing.json"
        with pytest.raises(LlamaCppAdmissionError) as exc_miss:
            load_launch_receipt(missing)
        assert exc_miss.value.reason == "missing_receipt"

        bad_json = tmp_path / "corrupt.json"
        bad_json.write_text("{not-json", encoding="utf-8")
        with pytest.raises(LlamaCppAdmissionError) as exc_bad:
            load_launch_receipt(bad_json)
        assert exc_bad.value.reason == "malformed_receipt"

        binary, shard1, _ = _make_fake_binary_and_split_gguf(tmp_path)
        receipt = build_pinned_launch_receipt(
            base_url="http://127.0.0.1:8090",
            pid=4242,
            executable_path=binary,
            model_path=shard1,
            model_id="qwen4-local",
            context_tokens=8192,
        )
        assert default_process_verifier(0, binary) is False

        def tools_enabled_handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/health":
                return httpx.Response(200, json={"status": "ok"})
            if request.url.path == "/props":
                return httpx.Response(200, json={"role": "model", "tools_enabled": True, "n_ctx": 8192})
            if request.url.path == "/v1/models":
                return httpx.Response(200, json={"data": [{"id": "qwen4-local"}]})
            return httpx.Response(404)

        with pytest.raises(LlamaCppAdmissionError) as exc_tools:
            verify_llama_cpp_admission_sync(
                receipt,
                process_verifier=lambda _p, _e: True,
                transport=httpx.MockTransport(tools_enabled_handler),
            )
        assert exc_tools.value.reason == "unsafe_server_mode"

        def bad_health(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/health":
                return httpx.Response(200, json={"status": "loading"})
            return httpx.Response(503)

        with pytest.raises(LlamaCppAdmissionError) as exc_unhealthy:
            verify_llama_cpp_admission_sync(
                receipt,
                process_verifier=lambda _p, _e: True,
                transport=httpx.MockTransport(bad_health),
            )
        assert exc_unhealthy.value.reason == "server_unhealthy"

    async def test_security_and_admission_hardening_regressions(self, tmp_path: Path, monkeypatch):
        import ctypes
        from types import SimpleNamespace

        from deepr.backends.llama_cpp_admission import (
            _verify_windows_pid,
            load_launch_receipt,
            verify_llama_cpp_admission_sync,
            verify_pinned_artifacts,
        )

        binary, shard1, shard2 = _make_fake_binary_and_split_gguf(tmp_path)

        # 1. Windows PID verification checks FULL resolved path, never basename only
        other_dir = tmp_path / "other"
        other_dir.mkdir()
        decoy_bin = other_dir / "llama-server.exe"
        decoy_bin.write_bytes(b"decoy-binary")

        def _fake_query(path_text: str):
            def _q(_h, _flags, buf, _plen):
                buf.value = path_text
                return 1

            return SimpleNamespace(
                kernel32=SimpleNamespace(
                    OpenProcess=lambda *_a: 123,
                    QueryFullProcessImageNameW=_q,
                    CloseHandle=lambda _h: 1,
                )
            )

        monkeypatch.setattr(ctypes, "windll", _fake_query(str(decoy_bin)), raising=False)
        assert _verify_windows_pid(4242, binary, binary.name.casefold()) is False
        monkeypatch.setattr(ctypes, "windll", _fake_query(str(binary)), raising=False)
        assert _verify_windows_pid(4242, binary, binary.name.casefold()) is True

        # 2. Duplicate/mismatched shard pins in 2-shard receipt rejected cleanly
        receipt = build_pinned_launch_receipt(
            base_url="http://127.0.0.1:8090",
            pid=4242,
            executable_path=binary,
            model_path=shard1,
            model_id="qwen4-local",
            context_tokens=8192,
        )
        dup_receipt_path = tmp_path / "dup.json"
        raw = receipt.to_dict()
        raw["shards"] = [raw["shards"][0], raw["shards"][0]]
        dup_receipt_path.write_text(json.dumps(raw), encoding="utf-8")
        dup_loaded = load_launch_receipt(dup_receipt_path)
        with pytest.raises(LlamaCppAdmissionError) as exc_dup:
            verify_pinned_artifacts(dup_loaded, process_verifier=lambda _p, _e: True)
        assert exc_dup.value.reason == "shard_mismatch"

        # 3. Pre-resolve symlink check + out-of-bounds shard index rejected
        orig_is_symlink = Path.is_symlink
        monkeypatch.setattr(Path, "is_symlink", lambda self: True if self == binary else orig_is_symlink(self))
        with pytest.raises(LlamaCppAdmissionError) as exc_sym:
            build_pinned_launch_receipt(
                base_url="http://127.0.0.1:8090",
                pid=4242,
                executable_path=binary,
                model_path=shard1,
                model_id="qwen4-local",
                context_tokens=8192,
            )
        assert exc_sym.value.reason == "invalid_binary"
        monkeypatch.undo()

        oob_shard = tmp_path / "Qwen4-00000-of-00002.gguf"
        oob_shard.write_bytes(b"bad")
        with pytest.raises(LlamaCppAdmissionError) as exc_oob:
            discover_gguf_shards(oob_shard)
        assert exc_oob.value.reason == "invalid_model_shards"

        # 4. Naive expires_at and bool PID rejected; httpx transport errors mapped to LlamaCppAdmissionError
        naive_path = tmp_path / "naive.json"
        naive_raw = receipt.to_dict()
        naive_raw["expires_at"] = "2026-12-31T00:00:00"
        naive_path.write_text(json.dumps(naive_raw), encoding="utf-8")
        with pytest.raises(LlamaCppAdmissionError) as exc_naive:
            load_launch_receipt(naive_path)
        assert exc_naive.value.reason == "malformed_receipt"

        bool_path = tmp_path / "bool.json"
        bool_raw = receipt.to_dict()
        bool_raw["pid"] = True
        bool_path.write_text(json.dumps(bool_raw), encoding="utf-8")
        with pytest.raises(LlamaCppAdmissionError):
            load_launch_receipt(bool_path)

        def _connect_error(_request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("connection refused")

        with pytest.raises(LlamaCppAdmissionError) as exc_net:
            verify_llama_cpp_admission_sync(
                receipt,
                process_verifier=lambda _p, _e: True,
                transport=httpx.MockTransport(_connect_error),
            )
        assert exc_net.value.reason == "transport_failed"

        # 5. Usage preserved on truncated JSON error + temperature=None & non-mapping response_format handled safely
        ledger = CostLedger(tmp_path / "ledger_hardened.jsonl")
        len_backend = LlamaCppBackend(
            receipt,
            process_verifier=lambda _p, _e: True,
            transport=_mock_server_transport(
                completion={
                    "model": "qwen4-local",
                    "choices": [{"finish_reason": "length", "message": {"content": "{"}}],
                    "usage": {"prompt_tokens": 33, "completion_tokens": 7},
                }
            ),
            ledger=ledger,
        )
        with pytest.raises(LlamaCppAdmissionError) as exc_trunc:
            await len_backend.complete(
                ExpertChatRequest(model="qwen4-local", messages=[{"role": "user", "content": "x"}])
            )
        assert exc_trunc.value.reason == "output_truncated"
        ev = ledger.get_events()[-1]
        assert (ev.tokens_input, ev.tokens_output) == (33, 7)

        ok_temp = await LlamaCppBackend(
            receipt,
            process_verifier=lambda _p, _e: True,
            transport=_mock_server_transport(),
            ledger=ledger,
        ).complete(
            ExpertChatRequest(
                model="qwen4-local",
                messages=[{"role": "user", "content": "x"}],
                extra={"temperature": None, "response_format": {"type": "json_object"}},
            )
        )
        assert json.loads(ok_temp.text) == {"answer": "verified"}
        with pytest.raises(LlamaCppAdmissionError) as exc_rf:
            await len_backend.complete(
                ExpertChatRequest(
                    model="qwen4-local",
                    messages=[{"role": "user", "content": "x"}],
                    extra={"response_format": "invalid-string"},
                )
            )
        assert exc_rf.value.reason == "invalid_request"
        assert shard2.is_file()


class TestLaunchLifetime:
    @pytest.fixture
    def pinned(self, tmp_path, monkeypatch):
        from datetime import UTC, datetime, timedelta

        from deepr.backends import llama_cpp_admission as admission

        deadline = datetime(2031, 6, 1, tzinfo=UTC)

        class Clock(datetime):
            instant = deadline - timedelta(microseconds=1)

            @classmethod
            def now(cls, tz=None):
                return cls.instant

        monkeypatch.setattr(admission, "datetime", Clock)
        binary, shard, _ = _make_fake_binary_and_split_gguf(tmp_path)
        pin = build_pinned_launch_receipt(
            base_url="http://127.0.0.1:8090",
            pid=4242,
            executable_path=binary,
            model_path=shard,
            model_id="qwen4-local",
            context_tokens=8192,
            expires_at=deadline.isoformat(),
        )
        return pin, Clock, deadline

    @pytest.mark.parametrize(
        "phase", ["initial", "artifacts", "probes", "encode", "scheduled_expiry", "deferred_expiry", "cancel", "valid"]
    )
    async def test_dispatch_boundary(self, pinned, phase, tmp_path, monkeypatch):
        pin, clock, deadline = pinned
        if phase == "initial":
            clock.instant = deadline
        paths = []
        encoded = []
        original_build = httpx.AsyncClient.build_request
        original_send = httpx.AsyncClient.send
        from deepr.backends import llama_cpp as native_backend

        original_expiry = native_backend.check_receipt_expiry
        dispatch_task = None

        def expiry(receipt):
            original_expiry(receipt)
            if phase == "deferred_expiry":
                # A callback queued after the final check must not run before
                # the directly awaited same-task send is entered.
                asyncio.get_running_loop().call_soon(setattr, clock, "instant", deadline)

        async def send(client, request, *args, **kwargs):
            if phase == "deferred_expiry" and request.method == "POST":
                assert asyncio.current_task() is dispatch_task
                assert clock.instant < deadline
            return await original_send(client, request, *args, **kwargs)

        def build(client, *args, **kwargs):
            req = original_build(client, *args, **kwargs)
            if req.method == "POST":
                encoded.append(json.loads(req.content)["model"])
                if phase == "encode":
                    clock.instant = deadline
                if phase == "scheduled_expiry":
                    asyncio.get_running_loop().call_soon(setattr, clock, "instant", deadline)
                if phase == "cancel":
                    asyncio.get_running_loop().call_soon(asyncio.current_task().cancel)
            return req

        def verify(pid, path):
            if phase == "artifacts":
                clock.instant = deadline
            return True

        def reply(req):
            paths.append(req.url.path)
            if phase == "probes" and req.url.path == "/v1/models":
                clock.instant = deadline
            return _mock_server_transport().handle_request(req)

        monkeypatch.setattr(httpx.AsyncClient, "build_request", build)
        monkeypatch.setattr(httpx.AsyncClient, "send", send)
        monkeypatch.setattr(native_backend, "check_receipt_expiry", expiry)
        ledger_path = tmp_path / "cost.jsonl"
        backend = LlamaCppBackend(
            pin, process_verifier=verify, transport=httpx.MockTransport(reply), ledger=CostLedger(ledger_path)
        )
        request = ExpertChatRequest(model=pin.model_id, messages=[{"role": "user", "content": "Check"}])
        task = asyncio.create_task(backend.complete(request))
        dispatch_task = task
        if phase in {"valid", "deferred_expiry"}:
            await task
            assert len(ledger_path.read_text(encoding="utf-8").splitlines()) == 1
            assert backend.receipts[0]["outcome"] == "passed"
        elif phase == "cancel":
            with pytest.raises(asyncio.CancelledError):
                await task
        else:
            with pytest.raises(LlamaCppAdmissionError) as error:
                await task
            assert error.value.reason == "expired_receipt"
        if phase not in {"valid", "deferred_expiry"}:
            assert not ledger_path.exists()
            assert backend.receipts == []
            assert not backend.unsettled_cancellation
        posted = phase in {"valid", "deferred_expiry"}
        encoded_post = phase in {"encode", "scheduled_expiry", "deferred_expiry", "cancel", "valid"}
        assert encoded == ([pin.model_id] if encoded_post else [])
        probes = [] if phase in {"initial", "artifacts"} else ["/health", "/props", "/v1/models"]
        assert paths == probes + (["/v1/chat/completions"] if posted else [])

    def test_sync_admission_cannot_return_expired_proof(self, pinned):
        from deepr.backends.llama_cpp_admission import verify_llama_cpp_admission_sync

        pin, clock, deadline = pinned

        def reply(req):
            if req.url.path == "/v1/models":
                clock.instant = deadline
            return _mock_server_transport().handle_request(req)

        with pytest.raises(LlamaCppAdmissionError) as error:
            verify_llama_cpp_admission_sync(pin, process_verifier=lambda *_: True, transport=httpx.MockTransport(reply))
        assert error.value.reason == "expired_receipt"

    async def test_cancellation_while_verifying_cannot_contact_server(self, pinned, tmp_path):
        import threading

        pin, _, _ = pinned
        loop = asyncio.get_running_loop()
        checking = asyncio.Event()
        release = threading.Event()
        finished = asyncio.Event()
        requests = []

        def verify(pid, path):
            loop.call_soon_threadsafe(checking.set)
            try:
                return release.wait(timeout=5)
            finally:
                loop.call_soon_threadsafe(finished.set)

        def reply(req):
            requests.append(req.url.path)
            return httpx.Response(500)

        ledger_path = tmp_path / "cost.jsonl"
        backend = LlamaCppBackend(
            pin, process_verifier=verify, transport=httpx.MockTransport(reply), ledger=CostLedger(ledger_path)
        )
        request = ExpertChatRequest(model=pin.model_id, messages=[{"role": "user", "content": "Test"}])
        task = asyncio.create_task(backend.complete(request))
        try:
            await asyncio.wait_for(checking.wait(), timeout=5)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        finally:
            release.set()
        await asyncio.wait_for(finished.wait(), timeout=5)
        assert not requests
        assert not ledger_path.exists()
        assert not backend.receipts

    @pytest.mark.parametrize(
        ("fault", "reason"),
        [
            ("malformed", "malformed_receipt"),
            ("binary", "binary_hash_mismatch"),
            ("shard", "shard_hash_mismatch"),
            ("size", "shard_mismatch"),
            ("pid", "process_unverified"),
        ],
    )
    async def test_valid_deadline_still_requires_all_pins(self, pinned, fault, reason):
        from dataclasses import replace

        from deepr.backends.llama_cpp_admission import verify_llama_cpp_admission_async

        pin, _, _ = pinned
        if fault == "malformed":
            pin = replace(pin, expires_at="not a time")
        elif fault == "binary":
            Path(pin.executable_path).write_bytes(b"changed")
        elif fault in {"shard", "size"}:
            path = Path(pin.shards[-1].path)
            path.write_bytes(path.read_bytes().upper() if fault == "shard" else b"short")

        def unexpected(req):
            pytest.fail("a failed pin must stop admission before the first server probe")

        with pytest.raises(LlamaCppAdmissionError) as error:
            await verify_llama_cpp_admission_async(
                pin, process_verifier=lambda *_: fault != "pid", transport=httpx.MockTransport(unexpected)
            )
        assert error.value.reason == reason
