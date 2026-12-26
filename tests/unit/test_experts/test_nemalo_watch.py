"""Offline $0 unit tests for continuous Nemalo library watch, delta sync, and discovery."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from click.testing import CliRunner

from deepr.cli.main import cli
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.nemalo_handoff import NemaloHandoffError
from deepr.experts.nemalo_watch import (
    NEMALO_DISCOVERY_SCHEMA_VERSION,
    NEMALO_WATCH_SCHEMA_VERSION,
    discover_nemalo_sources,
    sync_nemalo_library,
)
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.profile import ExpertProfile, ExpertStore

_ASSET_PDF = "sha256:" + ("a" * 64)
_ASSET_AUDIO = "sha256:" + ("f" * 64)
_PDF_QUOTATION = (
    "Controlled benchmark evidence from page two shows layout grouping joins split spans cleanly across blocks."
)


def _mock_pdf_evidence(ref: str = "nemaloevidence2:lib001:pdf_tok") -> dict:
    q_bytes = _PDF_QUOTATION.encode("utf-8")
    return {
        "schema_version": 1,
        "status": "complete_range",
        "asset_id": _ASSET_PDF,
        "text": _PDF_QUOTATION,
        "evidence": {
            "schema": "nemalo-evidence/1",
            "kind": "source_text",
            "metadata": {
                "schema": "holding-metadata/1",
                "library_id": "lib-001",
                "asset_id": _ASSET_PDF,
                "holding_sha256": "b" * 64,
                "recorded_bytes": 2048,
                "format": "pdf",
                "recorded_status": "checked",
                "byte_status": "not_revalidated",
                "titles": ["Layout Extraction Study"],
                "identities": [{"role": "edition", "id": "doi:10.1000/layout-pdf"}],
                "sources": [{"kind": "file"}],
            },
            "metadata_sha256": "c" * 64,
            "extractor": "nemalo.pdf.layout/1",
            "representation": "pdf-layout/1",
            "representation_id": "sha256:" + ("d" * 64),
            "selection": {"representation": "pdf-layout/1", "unit": 0, "max_bytes": 4096},
            "quotation": _PDF_QUOTATION,
            "locator": {
                "schema_version": 1,
                "asset_id": _ASSET_PDF,
                "unit": 0,
                "start": 0,
                "end": len(q_bytes),
                "offset_unit": "utf8_bytes",
            },
            "delivered_sha256": hashlib.sha256(q_bytes).hexdigest(),
            "retrieval_sha256": "e" * 64,
            "reference": ref,
            "coverage": {"gaps": [], "unsupported_units": []},
        },
    }


def test_sync_nemalo_library_preview_apply_noop_and_stale_ref_detection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(tmp_path / "experts"))

    name = "Catalog Watcher"
    ExpertStore().save(ExpertProfile(name=name, vector_store_id="", domain="Research", provider="local"))
    exp_dir = canonical_expert_dir(name)
    lib = tmp_path / "lib"
    lib.mkdir()

    monkeypatch.setattr("shutil.which", lambda _n: "/usr/bin/nemalo")

    state = {"op_seq": 2, "ev_status": "current"}

    def _fake_subprocess(argv: list[str], **_kwargs) -> SimpleNamespace:
        cmd = argv[1:3]
        if cmd == ["library", "status"]:
            return SimpleNamespace(
                returncode=0,
                stdout=json.dumps(
                    {
                        "schema_version": 1,
                        "status": "ok",
                        "data": {"library_id": "lib-001", "operations_sequence": state["op_seq"]},
                    }
                ),
                stderr="",
            )
        if cmd == ["library", "list"]:
            return SimpleNamespace(
                returncode=0,
                stdout=json.dumps(
                    {
                        "schema_version": 1,
                        "status": "ok",
                        "data": {
                            "library_id": "lib-001",
                            "holdings": [
                                {"id": _ASSET_PDF, "format": "pdf", "titles": ["Layout Extraction Study"]},
                                {"id": _ASSET_AUDIO, "format": "mp3", "titles": ["Audio Track"]},
                            ],
                        },
                    }
                ),
                stderr="",
            )
        if cmd == ["library", "evidence-check"]:
            return SimpleNamespace(
                returncode=0,
                stdout=json.dumps(
                    {
                        "schema_version": 1,
                        "status": "ok",
                        "data": {
                            "schema": "nemalo-evidence-check/1",
                            "library_id": "lib-001",
                            "byte_status": "not_revalidated",
                            "operations_sequence": state["op_seq"],
                            "narration_sequence": 0,
                            "items": [
                                {
                                    "reference": "nemaloevidence2:lib001:pdf_tok",
                                    "status": state["ev_status"],
                                    "asset_id": _ASSET_PDF,
                                }
                            ],
                        },
                    }
                ),
                stderr="",
            )
        if cmd == ["content", "read"]:
            assert "--representation" in argv and argv[argv.index("--representation") + 1] == "pdf-layout/1"
            return SimpleNamespace(returncode=0, stdout=json.dumps(_mock_pdf_evidence()), stderr="")
        raise AssertionError(f"Unexpected argv: {argv}")

    monkeypatch.setattr("subprocess.run", _fake_subprocess)

    # 1. Preview makes zero corpus/watch writes and flags unsupported mp3
    preview = sync_nemalo_library(name, library_dir=lib, apply=False, expert_dir=exp_dir)
    assert preview["schema_version"] == NEMALO_WATCH_SCHEMA_VERSION
    assert preview["applied"] is False
    assert preview["status"] == "preview"
    assert [h["asset_id"] for h in preview["pending_holdings"]] == [_ASSET_PDF]
    assert preview["pending_holdings"][0]["representation"] == "pdf-layout/1"
    assert preview["skipped_holdings"] == [{"asset_id": _ASSET_AUDIO, "reason": "unsupported_format:mp3"}]
    assert not (exp_dir / "nemalo_watch.json").exists()

    # 2. Apply via CLI retains excerpt and writes watch state
    runner = CliRunner()
    res = runner.invoke(cli, ["expert", "sync-nemalo", name, "--library", str(lib), "--apply", "--json"])
    assert res.exit_code == 0, res.output
    synced = json.loads(res.output)
    assert synced["applied"] is True
    assert synced["status"] == "synced"
    assert len(synced["retained_receipts"]) == 1
    assert synced["retained_receipts"][0]["provenance_mode"] == "live_read"
    assert len(CorpusStore(name, storage_dir=exp_dir / "corpus").active_entries()) == 1

    # 3. Unchanged operations_sequence short-circuits cleanly as up_to_date
    noop = sync_nemalo_library(name, library_dir=lib, apply=False, expert_dir=exp_dir)
    assert noop["status"] == "up_to_date"
    assert noop["pending_holdings"] == []

    # 4. Stale reference detected on next run even when flagged via library evidence-check
    state["op_seq"] = 3
    state["ev_status"] = "stale_reference"
    stale_check = sync_nemalo_library(name, library_dir=lib, apply=False, expert_dir=exp_dir)
    assert stale_check["status"] == "preview"
    assert len(stale_check["stale_references"]) == 1
    assert stale_check["stale_references"][0]["status"] == "stale_reference"


def test_discover_nemalo_sources_flags_existing_corpus_and_refuses_bad_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(tmp_path / "experts"))

    name = "Catalog Discoverer"
    ExpertStore().save(ExpertProfile(name=name, vector_store_id="", domain="Research", provider="local"))
    exp_dir = canonical_expert_dir(name)
    corpus = CorpusStore(name, storage_dir=exp_dir / "corpus")
    corpus.add("Existing study text", origin_key="doi:10.1000/already-held")

    monkeypatch.setattr("shutil.which", lambda _n: "/usr/bin/nemalo")
    monkeypatch.setattr(
        "subprocess.run",
        lambda *_a, **_kw: SimpleNamespace(
            returncode=0,
            stdout=json.dumps(
                {
                    "schema_version": 1,
                    "status": "ok",
                    "data": {
                        "source": "openalex",
                        "query": "kv cache",
                        "total": 2,
                        "results": [
                            {
                                "id": "openalex:W1",
                                "title": "Already Held Paper",
                                "authors": ["A. Researcher"],
                                "doi": "10.1000/already-held",
                                "year": 2026,
                                "access_type": "open_access",
                            },
                            {
                                "id": "openalex:W2",
                                "title": "New Candidate Paper",
                                "authors": ["B. Author"],
                                "doi": "10.1000/new-work",
                                "year": 2026,
                                "access_type": "open_access",
                            },
                        ],
                    },
                }
            ),
            stderr="",
        ),
    )

    found = discover_nemalo_sources(name, query="kv cache", source="openalex", expert_dir=exp_dir)
    assert found["schema_version"] == NEMALO_DISCOVERY_SCHEMA_VERSION
    assert found["downloads_performed"] is False
    assert found["candidates"][0]["already_in_corpus"] is True
    assert found["candidates"][1]["already_in_corpus"] is False
    assert found["candidates"][1]["evaluate_command"] == "nemalo evaluate openalex:W2"

    res = CliRunner().invoke(cli, ["expert", "discover-nemalo", name, "kv cache", "--json"])
    assert res.exit_code == 0, res.output
    assert json.loads(res.output)["downloads_performed"] is False

    with pytest.raises(NemaloHandoffError) as bad_src:
        discover_nemalo_sources(name, query="kv cache", source="unknown", expert_dir=exp_dir)
    assert bad_src.value.reason == "invalid_source"
