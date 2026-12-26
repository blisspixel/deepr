"""Offline acceptance tests and negative controls for Nemalo evidence handoff (#478)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from deepr.cli.main import cli
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.nemalo_handoff import (
    MAX_NEMALO_QUOTATION_BYTES,
    NEMALO_EVIDENCE_SCHEMA,
    NEMALO_HANDOFF_RECEIPT_SCHEMA_VERSION,
    NemaloHandoffError,
    parse_nemalo_evidence_check,
    parse_nemalo_evidence_payload,
    retain_nemalo_evidence,
    run_nemalo_content_read,
)
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.profile import ExpertProfile, ExpertStore

_ASSET = "sha256:" + ("a" * 64)
_GOOD_TEXT = (
    "Controlled benchmark evidence from chapter two shows that single-model pinned servers preserve "
    "deterministic token boundaries across runs when context limits stay fixed. "
)


def _sample_evidence_payload(
    *,
    quotation: str = _GOOD_TEXT,
    reference: str = "nemaloevidence2:lib123:tok456",
    schema: str = NEMALO_EVIDENCE_SCHEMA,
    status: str = "complete_range",
    stale_binding: str = "",
    unit: int = 1,
    start: int = 0,
    end: int = 120,
    identities: list | None = None,
    gaps: list | None = None,
) -> dict:
    q_bytes = quotation.encode("utf-8")
    return {
        "schema_version": 1,
        "status": status,
        "stale_binding": stale_binding,
        "asset_id": _ASSET,
        "text": quotation,
        "evidence": {
            "schema": schema,
            "kind": "source_text",
            "metadata": {
                "schema": "nemalo-holding-metadata/1",
                "library_id": "lib-001",
                "asset_id": _ASSET,
                "holding_sha256": "b" * 64,
                "recorded_bytes": 4096,
                "format": "epub",
                "recorded_status": "checked",
                "byte_status": "not_revalidated",
                "titles": ["Deterministic Reasoning Systems"],
                "languages": ["en"],
                "identities": identities
                if identities is not None
                else [{"scheme": "doi", "value": "10.1000/nemalo-study"}],
                "sources": [{"kind": "oapen", "declared_rights": ["CC-BY-4.0"], "declared_licenses": ["CC-BY-4.0"]}],
                "recordings": [],
                "user_declarations": [],
            },
            "metadata_sha256": "c" * 64,
            "extractor": "nemalo.epub.text/2",
            "representation": "epub-text/2",
            "representation_id": "sha256:" + ("d" * 64),
            "selection": {"representation": "epub-text/2", "unit": unit, "max_bytes": 4096},
            "quotation": quotation,
            "locator": {
                "schema_version": 1,
                "asset_id": _ASSET,
                "extractor": "nemalo.epub.text/2",
                "representation_id": "sha256:" + ("d" * 64),
                "unit": unit,
                "start": start,
                "end": end,
                "offset_unit": "utf8_bytes",
            },
            "delivered_sha256": hashlib.sha256(q_bytes).hexdigest(),
            "delivered_bytes": len(q_bytes),
            "retrieval_sha256": "e" * 64,
            "reference": reference,
            "coverage": {
                "scope": "returned_range",
                "returned_units": [unit],
                "unsupported_units": [],
                "gaps": gaps if gaps is not None else [{"reason": "table_relationships_not_extracted", "offset": 42}],
                "has_continuation": False,
                "end_of_unit": True,
                "end_of_source": False,
                "range_status": "complete_range",
            },
            "limitations": ["Plain source text only."],
        },
    }


def _make_expert(tmp_path: Path, monkeypatch, name: str = "Nemalo Scholar") -> Path:
    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(tmp_path / "experts"))
    store = ExpertStore()
    store.save(ExpertProfile(name=name, vector_store_id="", domain="Scholarship", provider="local"))
    return canonical_expert_dir(name)


class TestNemaloPositiveAndSameWorkDedup:
    def test_retains_two_excerpts_from_same_work_without_inflating_origins(self, tmp_path: Path, monkeypatch):
        exp_dir = _make_expert(tmp_path, monkeypatch)
        payload1 = _sample_evidence_payload(unit=1)
        payload2 = _sample_evidence_payload(
            unit=2,
            quotation="Chapter three confirms that locator boundaries stay explicit when a table gap is omitted from extracted text.",
        )

        r1 = retain_nemalo_evidence("Nemalo Scholar", payload1)
        r2 = retain_nemalo_evidence("Nemalo Scholar", payload2)

        assert r1["schema_version"] == NEMALO_HANDOFF_RECEIPT_SCHEMA_VERSION
        assert r1["independent_corroboration_count_increment"] == 1
        assert r2["independent_corroboration_count_increment"] == 0
        assert r2["prior_excerpts_from_same_work"] == 1
        assert r1["byte_status"] == "not_revalidated"
        assert r1["gaps"] == [{"reason": "table_relationships_not_extracted", "offset": 42}]

        corpus = CorpusStore("Nemalo Scholar", storage_dir=exp_dir / "corpus")
        assert len(corpus.active_entries()) == 2
        assert len(corpus.distinct_origins()) == 1

    def test_cli_retain_nemalo_from_json_and_evidence_check_honesty(self, tmp_path: Path, monkeypatch):
        _make_expert(tmp_path, monkeypatch)
        ev_file = tmp_path / "ev.json"
        ev_file.write_text(json.dumps(_sample_evidence_payload()), encoding="utf-8")

        runner = CliRunner()
        res = runner.invoke(cli, ["expert", "retain-nemalo", "Nemalo Scholar", "--from-json", str(ev_file), "--json"])
        assert res.exit_code == 0, res.output
        receipt = json.loads(res.output)
        assert receipt["asset_id"] == _ASSET

        checked = parse_nemalo_evidence_check(
            {
                "schema": "nemalo-evidence-check/1",
                "library_id": "lib-001",
                "byte_status": "not_revalidated",
                "operations_sequence": 5,
                "narration_sequence": 1,
                "items": [{"reference": "nemaloevidence2:lib123:tok456", "status": "current", "asset_id": _ASSET}],
            }
        )
        assert checked["byte_status"] == "not_revalidated"


class TestNemaloNegativeControls:
    def test_stale_reference_wrong_schema_pdf_dump_legacy_v1_and_oversized_refused(self, tmp_path: Path, monkeypatch):
        _make_expert(tmp_path, monkeypatch)

        with pytest.raises(NemaloHandoffError) as stale:
            parse_nemalo_evidence_payload(_sample_evidence_payload(status="stale_reference", stale_binding="holding"))
        assert stale.value.reason == "stale_reference"
        assert stale.value.stale_binding == "holding"

        with pytest.raises(NemaloHandoffError) as bad_schema:
            parse_nemalo_evidence_payload(_sample_evidence_payload(schema="nemalo-evidence/99"))
        assert bad_schema.value.reason == "unknown_schema"

        with pytest.raises(NemaloHandoffError) as legacy:
            parse_nemalo_evidence_payload(_sample_evidence_payload(reference="nemaloevidence1:/tmp/lib:tok"))
        assert legacy.value.reason == "legacy_reference_refused"

        with pytest.raises(NemaloHandoffError) as pdf_dump:
            parse_nemalo_evidence_payload(
                _sample_evidence_payload(
                    quotation="%PDF-1.7\n1 0 obj << /Type /Annot /Subtype /Link /A << /URI (https://x) >> >> endobj"
                )
            )
        assert pdf_dump.value.reason == "unusable_content"

        with pytest.raises(NemaloHandoffError) as oversized:
            parse_nemalo_evidence_payload(_sample_evidence_payload(quotation="x " * MAX_NEMALO_QUOTATION_BYTES))
        assert oversized.value.reason == "oversized_quotation"

    def test_missing_nemalo_binary_fails_cleanly_without_shell(self, tmp_path: Path, monkeypatch):
        lib = tmp_path / "lib"
        lib.mkdir()
        monkeypatch.setattr("shutil.which", lambda _name: None)
        with pytest.raises(NemaloHandoffError) as exc:
            run_nemalo_content_read(library_dir=lib, asset_id=_ASSET)
        assert exc.value.reason == "nemalo_unavailable"

    def test_real_nemalo_051_cli_wrapper_and_edition_id_parsed(self):
        wrapped = {
            "schema_version": 1,
            "command": "content",
            "action": "read",
            "status": "ok",
            "data": {
                **_sample_evidence_payload(identities=[{"role": "edition", "id": "isbn:9780000000002"}]),
                "evidence": {
                    **_sample_evidence_payload()["evidence"],
                    "metadata": {
                        **_sample_evidence_payload()["evidence"]["metadata"],
                        "identities": [{"role": "edition", "id": "isbn:9780000000002"}],
                    },
                },
            },
        }
        parsed = parse_nemalo_evidence_payload(wrapped)
        assert parsed.work_root == "isbn:9780000000002"
        assert parsed.byte_status == "not_revalidated"

    def test_evidence_check_envelope_subprocess_bounds_and_sequences(self, tmp_path: Path, monkeypatch):
        from types import SimpleNamespace

        from deepr.experts.nemalo_handoff import parse_nemalo_evidence_check, retain_nemalo_from_sequences

        wrapped_check = {
            "schema_version": 1,
            "command": "library",
            "action": "evidence-check",
            "status": "ok",
            "data": {
                "schema": "nemalo-evidence-check/1",
                "library_id": "lib-001",
                "byte_status": "attempted_upgrade",
                "operations_sequence": 7,
                "narration_sequence": 2,
                "items": [{"asset_id": _ASSET, "status": "current"}],
                "limitations": ["Journals only"],
            },
        }
        parsed_check = parse_nemalo_evidence_check(wrapped_check)
        assert parsed_check["byte_status"] == "not_revalidated"
        assert parsed_check["operations_sequence"] == 7

        with pytest.raises(NemaloHandoffError, match="nemalo-evidence-check/1"):
            parse_nemalo_evidence_check({"schema": "other/1"})

        lib = tmp_path / "lib"
        lib.mkdir()
        with pytest.raises(NemaloHandoffError) as bad_asset:
            run_nemalo_content_read(library_dir=lib, asset_id="bad-id")
        assert bad_asset.value.reason == "invalid_asset_id"

        with pytest.raises(NemaloHandoffError) as bad_bounds:
            run_nemalo_content_read(library_dir=lib, asset_id=_ASSET, max_bytes=2)
        assert bad_bounds.value.reason == "invalid_bounds"

        monkeypatch.setattr("shutil.which", lambda _name: "/usr/bin/nemalo")
        monkeypatch.setattr(
            "subprocess.run",
            lambda *args, **kwargs: SimpleNamespace(returncode=1, stdout="", stderr="db error"),
        )
        with pytest.raises(NemaloHandoffError) as empty_out:
            run_nemalo_content_read(library_dir=lib, asset_id=_ASSET)
        assert empty_out.value.reason == "nemalo_exec_failed"

        payload = _sample_evidence_payload()
        monkeypatch.setattr(
            "subprocess.run",
            lambda *args, **kwargs: SimpleNamespace(returncode=0, stdout=json.dumps(payload), stderr=""),
        )
        _make_expert(tmp_path, monkeypatch)
        with pytest.raises(NemaloHandoffError) as no_units:
            retain_nemalo_from_sequences("Nemalo Scholar", library_dir=lib, asset_id=_ASSET, units=())
        assert no_units.value.reason == "empty_units"
        receipts = retain_nemalo_from_sequences("Nemalo Scholar", library_dir=lib, asset_id=_ASSET, units=(0,))
        assert len(receipts) == 1
        assert receipts[0]["asset_id"] == _ASSET

    def test_delivered_sha256_mismatch_and_cli_option_injection_rejected(self, tmp_path: Path, monkeypatch):
        tampered = _sample_evidence_payload()
        tampered["evidence"]["delivered_sha256"] = "0" * 64
        with pytest.raises(NemaloHandoffError) as sha_err:
            parse_nemalo_evidence_payload(tampered)
        assert sha_err.value.reason == "delivered_sha256_mismatch"

        lib = tmp_path / "lib"
        lib.mkdir()
        monkeypatch.setattr("shutil.which", lambda _name: "/usr/bin/nemalo")
        with pytest.raises(NemaloHandoffError) as flag_err:
            run_nemalo_content_read(library_dir=lib, asset_id=_ASSET, representation="--exec=evil")
        assert flag_err.value.reason == "invalid_cli_argument"
