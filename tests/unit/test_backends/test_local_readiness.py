"""Offline 12-fixture matrix for local text/image readiness and smoke receipts (#482)."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import Mock

import httpx
import pytest
from click.testing import CliRunner

from deepr.backends.capacity import OllamaGenerationReadiness
from deepr.backends.llama_cpp_admission import build_pinned_launch_receipt, save_launch_receipt
from deepr.backends.local_capacity import LocalCapacityObservation, LocalCapacityState
from deepr.backends.local_readiness import (
    LLAMA_CPP_LAUNCH_ENV,
    LLAMA_CPP_MODEL_ENV,
    LOCAL_READINESS_SCHEMA_VERSION,
    SMOKE_RECEIPT_SCHEMA_VERSION,
    collect_local_readiness,
    run_image_smoke,
    run_text_smoke,
)
from deepr.backends.vram_report import VramReport
from deepr.cli.main import cli


def _valid_png_bytes() -> bytes:
    import struct
    import zlib

    def chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    width = height = 4
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    raw_scanlines = b"".join(b"\x00" + (b"\x10\x50\x5a" * width) for _ in range(height))
    return (
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw_scanlines)) + chunk(b"IEND", b"")
    )


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv("DEEPR_LOCAL_MODEL", raising=False)
    monkeypatch.delenv("DEEPR_LOCAL_IMAGE_CLI", raising=False)
    monkeypatch.delenv("DEEPR_LOCAL_IMAGE_CLI_MANIFEST", raising=False)
    monkeypatch.delenv("DEEPR_LOCAL_IMAGE_URL", raising=False)
    monkeypatch.delenv("DEEPR_LEMONADE_URL", raising=False)
    monkeypatch.delenv(LLAMA_CPP_LAUNCH_ENV, raising=False)
    monkeypatch.delenv(LLAMA_CPP_MODEL_ENV, raising=False)
    monkeypatch.setattr(
        "deepr.backends.local_readiness.collect_vram_report",
        lambda: VramReport(gpu_name="Test GPU", total_bytes=24_000_000_000, free_bytes=20_000_000_000),
    )
    monkeypatch.setattr(
        "deepr.backends.local_readiness.probe_local_gpu_occupancy",
        lambda: LocalCapacityObservation(LocalCapacityState.FREE, "test", "free"),
    )


def test_01_02_03_04_skip_connectivity_no_backend_and_bad_image_manifest(tmp_path: Path, monkeypatch):
    # Fixture 1: --skip-connectivity sentinel refuses network calls completely
    monkeypatch.setattr(httpx, "Client", Mock(side_effect=AssertionError("no HTTP allowed")))
    offline = collect_local_readiness(skip_connectivity=True)
    assert offline["schema_version"] == LOCAL_READINESS_SCHEMA_VERSION
    assert offline["generation_executed"] is False
    assert offline["text_readiness_does_not_imply_image_readiness"] is True
    assert offline["text"]["state"] == "unknown"

    # Fixture 2 & 3: no Ollama running, no image configured, bad image manifest
    monkeypatch.setattr(
        "deepr.backends.local_readiness.observe_local_ollama_generation",
        lambda: OllamaGenerationReadiness("unverified", "not reachable", "unreachable"),
    )
    bad_manifest = tmp_path / "bad.json"
    bad_manifest.write_text(
        '{"model_name": "flux2", "base_files": [{"path": "/missing/model.safetensors"}]}', encoding="utf-8"
    )
    monkeypatch.setenv("DEEPR_LOCAL_IMAGE_CLI", "artomate")
    monkeypatch.setenv("DEEPR_LOCAL_IMAGE_CLI_MANIFEST", str(bad_manifest))
    monkeypatch.setattr("shutil.which", lambda name: f"/bin/{name}" if name == "artomate" else None)

    report = collect_local_readiness()
    assert report["text"]["state"] == "unconfigured"
    assert report["image"]["state"] == "blocked"
    assert "missing local asset file" in report["image"]["actionable_refusal"]


def test_05_06_generic_image_url_blocked_and_cloud_proxy_refused(monkeypatch):
    # Fixture 5 & 6: generic loopback image proxy URL blocked + Ollama loopback cloud proxy refused
    monkeypatch.setenv("DEEPR_LOCAL_IMAGE_URL", "http://127.0.0.1:9000")
    monkeypatch.setattr(
        "deepr.backends.local_readiness.observe_local_ollama_generation",
        lambda: OllamaGenerationReadiness(
            "refused", "cloud proxy disabled missing", "cloud_enabled", cloud_disabled=False, cloud_source="env"
        ),
    )
    report = collect_local_readiness()
    assert report["image"]["state"] == "blocked"
    assert report["image"]["backend"] == "generic_http_blocked"
    assert report["text"]["state"] == "blocked"
    assert report["text"]["backends"][0]["cloud_admission"] == "blocked_cloud_or_proxy"


def test_07_08_materialized_unqualified_qwen4_and_text_does_not_imply_image(tmp_path: Path, monkeypatch):
    # Fixture 7 & 8: split Qwen4 GGUF file on disk is materialized_unqualified (#474), and ready Ollama text != image ready
    shard1 = tmp_path / "Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf"
    shard2 = tmp_path / "Qwen4-35B-A3B-UD-IQ4_XS-00002-of-00002.gguf"
    shard1.write_bytes(b"s1")
    shard2.write_bytes(b"s2")
    monkeypatch.setenv(LLAMA_CPP_MODEL_ENV, str(shard1))
    monkeypatch.setattr(
        "deepr.backends.local_readiness.observe_local_ollama_generation",
        lambda: OllamaGenerationReadiness(
            "ready", "ready", "ready", cloud_disabled=True, cloud_source="config", model="qwen3.8:27b"
        ),
    )
    monkeypatch.setattr(
        "deepr.backends.local_readiness._inspect_ollama_tags",
        lambda _url, requested_model=None: (
            [
                {
                    "name": "qwen3.8:27b",
                    "size": 14_000_000_000,
                    "details": {"parameter_size": "27B", "quantization_level": "IQ4_XS"},
                }
            ],
            {"selected": "qwen3.8:27b", "running": [], "show": {}},
        ),
    )

    report = collect_local_readiness(context_tokens=8192)
    assert report["text"]["state"] == "loadable"
    assert report["text"]["backends"][0]["fit"]["status"] == "fits"
    assert report["text"]["backends"][1]["cloud_admission"] == "unqualified"
    assert report["text"]["backends"][1]["shard_count"] == 2
    assert report["image"]["state"] == "unconfigured"


def test_09_10_unknown_vram_gives_unknown_fit_and_busy_gpu_defers_smoke(monkeypatch):
    # Fixture 9 & 10: missing GPU VRAM gives unknown fit; busy GPU defers confirmed smoke with 0 cost
    monkeypatch.setattr(
        "deepr.backends.local_readiness.collect_vram_report",
        lambda: VramReport(gpu_name="", total_bytes=0, free_bytes=0),
    )
    monkeypatch.setattr(
        "deepr.backends.local_readiness.observe_local_ollama_generation",
        lambda: OllamaGenerationReadiness(
            "ready", "ready", "ready", cloud_disabled=True, cloud_source="config", model="mystery-model"
        ),
    )
    monkeypatch.setattr(
        "deepr.backends.local_readiness._inspect_ollama_tags",
        lambda _url, requested_model=None: (
            [{"name": "mystery-model", "size": 5_000_000_000, "details": {}}],
            {"selected": "mystery-model", "running": [], "show": {}},
        ),
    )
    report = collect_local_readiness()
    assert report["text"]["backends"][0]["fit"]["status"] == "unknown"

    monkeypatch.setattr(
        "deepr.backends.local_readiness.probe_local_gpu_occupancy",
        lambda: LocalCapacityObservation(LocalCapacityState.BUSY, "nvidia-smi", "95% busy"),
    )
    deferred_text = run_text_smoke(backend="ollama", model="mystery-model")
    deferred_img = run_image_smoke(backend="local_cli")
    assert deferred_text["outcome"] == "deferred"
    assert deferred_text["cost_usd"] == 0.0
    assert deferred_img["outcome"] == "deferred"


def test_11_12_smoke_preview_staleness_image_only_and_doctor_parity(tmp_path: Path, monkeypatch):
    # Fixture 11 & 12: CLI preview refuses inference without --confirm; image smoke writes scoped receipt and staleness flips when model changes
    runner = CliRunner()
    preview = runner.invoke(cli, ["capacity", "smoke-text", "--backend", "ollama", "--model", "qwen3.8:27b", "--json"])
    assert preview.exit_code == 0, preview.output
    assert json.loads(preview.output)["mode"] == "preview"

    # Valid manifest + image render produces exercised image state while text remains unconfigured
    weight_file = tmp_path / "weights.safetensors"
    weight_file.write_bytes(b"weights")
    good_manifest = tmp_path / "flux.json"
    good_manifest.write_text(
        json.dumps({"model_name": "FLUX.2 Klein Base 4B", "base_files": [{"path": str(weight_file)}]}), encoding="utf-8"
    )
    monkeypatch.setenv("DEEPR_LOCAL_IMAGE_CLI", "artomate")
    monkeypatch.setenv("DEEPR_LOCAL_IMAGE_CLI_MANIFEST", str(good_manifest))
    monkeypatch.setattr("shutil.which", lambda name: f"/bin/{name}" if name == "artomate" else None)
    monkeypatch.setattr("deepr.experts.local_image_cli.render", lambda _prompt: _valid_png_bytes())
    monkeypatch.setattr(
        "deepr.backends.local_readiness.observe_local_ollama_generation",
        lambda: OllamaGenerationReadiness("unverified", "offline", "unreachable"),
    )

    img_receipt = run_image_smoke(backend="local_cli")
    assert img_receipt["schema_version"] == SMOKE_RECEIPT_SCHEMA_VERSION
    assert img_receipt["outcome"] == "passed"
    assert img_receipt["checks"]["png_decodable"] is True

    readiness_after = collect_local_readiness()
    assert readiness_after["image"]["state"] == "exercised"
    assert readiness_after["text"]["state"] == "unconfigured"

    # Updating manifest invalidates previous scoped receipt (marks stale)
    weight_file.write_bytes(b"weights-v2")
    good_manifest.write_text(
        json.dumps({"model_name": "FLUX.2 Klein Base 4B", "base_files": [{"path": str(weight_file)}], "rev": 2}),
        encoding="utf-8",
    )
    readiness_stale = collect_local_readiness()
    assert readiness_stale["image"]["smoke"]["stale"] is True
    assert readiness_stale["image"]["state"] == "loadable"

    # Native launch receipt + run_text_smoke preview also stays consistent
    exe = tmp_path / "llama-server.exe"
    exe.write_bytes(b"bin")
    gguf = tmp_path / "tiny.gguf"
    gguf.write_bytes(b"gguf")
    launch = build_pinned_launch_receipt(
        base_url="http://127.0.0.1:8099",
        pid=111,
        executable_path=exe,
        model_path=gguf,
        model_id="tiny",
        context_tokens=2048,
    )
    launch_file = tmp_path / "launch.json"
    save_launch_receipt(launch, launch_file)
    monkeypatch.setenv(LLAMA_CPP_LAUNCH_ENV, str(launch_file))
    preview_native = CliRunner().invoke(cli, ["capacity", "smoke-text", "--backend", "llama_cpp", "--json"])
    assert preview_native.exit_code == 0, preview_native.output
    assert json.loads(preview_native.output)["backend"] == "llama_cpp"


def test_capacity_local_readiness_http_route_omits_private_paths(monkeypatch):
    import logging

    flask = pytest.importorskip("flask")
    from deepr.web.capacity_readiness_api import register_capacity_readiness_api

    captured: dict[str, object] = {}

    def fake_collect(**kwargs):
        captured.update(kwargs)
        return {
            "schema_version": LOCAL_READINESS_SCHEMA_VERSION,
            "cost_usd": 0.0,
            "text": {"state": "unconfigured", "backends": []},
            "image": {"state": "unconfigured", "backends": []},
        }

    monkeypatch.delenv("DEEPR_DEMO", raising=False)
    monkeypatch.setattr("deepr.web.capacity_readiness_api.collect_local_readiness", fake_collect)
    app = flask.Flask(__name__)
    register_capacity_readiness_api(app, logging.getLogger(__name__))
    app.config.update(TESTING=True)

    resp = app.test_client().get("/api/capacity/local-readiness")
    assert resp.status_code == 200
    assert resp.get_json()["readiness"]["schema_version"] == LOCAL_READINESS_SCHEMA_VERSION
    assert captured["skip_connectivity"] is False
    assert captured["include_private_paths"] is False


def test_capacity_local_readiness_http_route_skips_connectivity_in_demo_mode(monkeypatch, tmp_path):
    import logging

    flask = pytest.importorskip("flask")
    from deepr.web.capacity_readiness_api import register_capacity_readiness_api

    captured: dict[str, object] = {}

    def fake_collect(**kwargs):
        captured.update(kwargs)
        return {
            "schema_version": LOCAL_READINESS_SCHEMA_VERSION,
            "cost_usd": 0.0,
            "text": {"state": "unknown", "backends": []},
            "image": {"state": "unconfigured", "backends": []},
        }

    monkeypatch.setenv("DEEPR_DEMO", "1")
    monkeypatch.setattr("deepr.web.capacity_readiness_api.collect_local_readiness", fake_collect)
    app = flask.Flask(__name__)
    register_capacity_readiness_api(app, logging.getLogger(__name__))
    app.config.update(TESTING=True)

    resp = app.test_client().get("/api/capacity/local-readiness")
    assert resp.status_code == 200
    assert captured["skip_connectivity"] is True
    assert captured["include_private_paths"] is False

    # Also invoke the real collect_local_readiness path (hermetic temp data dir, no mocks on connectivity)
    monkeypatch.undo()
    monkeypatch.setenv("DEEPR_DEMO", "1")
    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path / "data"))
    for var in (
        "DEEPR_LLAMA_CPP_LAUNCH_RECEIPT",
        "DEEPR_LLAMA_CPP_MODEL",
        "DEEPR_LOCAL_IMAGE_URL",
        "DEEPR_LOCAL_IMAGE_CLI",
        "DEEPR_LOCAL_IMAGE_CLI_MANIFEST",
        "DEEPR_LEMONADE_URL",
    ):
        monkeypatch.delenv(var, raising=False)
    live_app = flask.Flask(__name__)
    register_capacity_readiness_api(live_app, logging.getLogger(__name__))
    live_app.config.update(TESTING=True)

    live_resp = live_app.test_client().get("/api/capacity/local-readiness")
    assert live_resp.status_code == 200
    body = live_resp.get_json()["readiness"]
    assert body["schema_version"] == LOCAL_READINESS_SCHEMA_VERSION
    assert body["read_only"] is True
    assert body["cost_usd"] == 0.0
    assert body["hardware"]["occupancy"]["detail"] == "Skipped under --skip-connectivity"


def test_local_readiness_regression_llama_cpp_smoke_ctx_image_isolation_and_redaction(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    import struct
    import zlib

    from deepr.backends.local_readiness import _check_png_bytes, collect_local_readiness, run_image_smoke, run_text_smoke
    from deepr.observability.cost_ledger import CostLedger

    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv("DEEPR_LOCAL_IMAGE_URL", raising=False)

    # 1. PNG decompression bomb rejected cleanly by _check_png_bytes
    def _chunk(ctype: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF)

    huge_zeros = zlib.compress(b"\x00" * (2 * 1024 * 1024))
    bomb_png = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0))
        + _chunk(b"IDAT", huge_zeros)
        + _chunk(b"IEND", b"")
    )
    ok_bomb, _ = _check_png_bytes(bomb_png)
    assert ok_bomb is False

    # 2. Image smoke records $0.00 ledger event and does not cross-contaminate lemonade vs local_cli
    tiny_png = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0))
        + _chunk(b"IDAT", zlib.compress(b"\x00" + b"\x10\x20\x30" * 2 + b"\x00" + b"\x10\x20\x30" * 2))
        + _chunk(b"IEND", b"")
    )
    monkeypatch.setenv("DEEPR_LOCAL_IMAGE_CLI", "artomate")
    monkeypatch.setattr("shutil.which", lambda name: "C:/bin/artomate.exe" if name == "artomate" else None)
    monkeypatch.setattr("deepr.backends.local_readiness.local_image_cli.render", lambda _p: tiny_png)
    monkeypatch.setattr("deepr.backends.local_readiness.probe_local_gpu_occupancy", lambda: type("O", (), {"state": "free", "detail": "ok", "to_dict": lambda s: {"state": "free"}})())
    smoke_cli = run_image_smoke(backend="local_cli")
    assert smoke_cli["outcome"] == "passed"
    assert any(ev.operation == "local_smoke_image" and ev.cost_usd == 0.0 for ev in CostLedger().get_events())

    # Switching to Lemonade must not inspect local_cli smoke receipt
    monkeypatch.delenv("DEEPR_LOCAL_IMAGE_CLI")
    monkeypatch.setenv("DEEPR_LEMONADE_URL", "http://127.0.0.1:13305")
    monkeypatch.setattr("deepr.backends.local_readiness.lemonade_image.attested_model", lambda: ("SDXL-Base-1.0", "sdxl.safetensors"))
    rep_lem = collect_local_readiness(skip_connectivity=False, include_private_paths=False)
    assert rep_lem["image"]["backend"] == "lemonade"
    assert rep_lem["image"]["state"] == "loadable"
    assert rep_lem["image"]["smoke"]["tested"] is False

    # 3. Unreadable manifest path is stripped when include_private_paths=False + llama_cpp primary in --skip-connectivity
    monkeypatch.delenv("DEEPR_LEMONADE_URL", raising=False)
    secret_manifest = tmp_path / "private_dir" / "missing-manifest.json"
    monkeypatch.setenv("DEEPR_LOCAL_IMAGE_CLI", "artomate")
    monkeypatch.setenv("DEEPR_LOCAL_IMAGE_CLI_MANIFEST", str(secret_manifest))

    binary = tmp_path / "llama-server.exe"
    binary.write_bytes(b"bin")
    gguf = tmp_path / "qwen4.gguf"
    gguf.write_bytes(b"gguf")
    launch = build_pinned_launch_receipt(
        base_url="http://127.0.0.1:8091",
        pid=9001,
        executable_path=binary,
        model_path=gguf,
        model_id="qwen4-test",
        context_tokens=8192,
    )
    launch_path = tmp_path / "launch.json"
    save_launch_receipt(launch, launch_path)
    monkeypatch.setenv("DEEPR_LLAMA_CPP_LAUNCH_RECEIPT", str(launch_path))

    class _FakeLlamaBackend:
        def __init__(self, *_a, **_k):
            pass

        async def complete(self, _req):
            return type("R", (), {"text": '{"supported_fact": "42 samples"}'})()

    monkeypatch.setattr("deepr.backends.llama_cpp.LlamaCppBackend", _FakeLlamaBackend)
    txt_smoke = run_text_smoke(backend="llama_cpp", context_tokens=32768)
    assert txt_smoke["outcome"] == "passed"
    assert txt_smoke["context_tokens"] == 8192

    monkeypatch.setattr(
        "deepr.backends.local_readiness.verify_llama_cpp_admission_sync",
        lambda *_a, **_k: {"health": {"status": "ok"}, "props": {}, "models": {"data": [{"id": "qwen4-test"}]}},
    )
    rep_cpp = collect_local_readiness(skip_connectivity=True, include_private_paths=False)
    assert str(tmp_path) not in json.dumps(rep_cpp)
    assert rep_cpp["text"]["primary_backend"] == "llama_cpp"
