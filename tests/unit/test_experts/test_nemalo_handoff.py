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


class TestNemaloReceiptIdentity:
    def test_same_excerpt_keeps_each_replay_without_inflating_origins(self, tmp_path, monkeypatch):
        root = _make_expert(tmp_path, monkeypatch) / "corpus"
        files = root / "nemalo"

        def replay(limit):
            text = "A short observation from a controlled study."
            payload = _sample_evidence_payload(
                quotation=text, start=9, end=9 + len(text), reference=f"nemaloevidence2:sample:{limit}"
            )
            evidence = payload["evidence"]
            evidence["selection"].update(text_offset=9, max_bytes=limit)
            evidence["retrieval_sha256"] = hashlib.sha256(str(limit).encode()).hexdigest()
            return retain_nemalo_evidence("Nemalo Scholar", payload, provenance_mode="live_replay")

        first = replay(112)
        second = replay(224)
        assert first["corpus_sha256"] == second["corpus_sha256"]
        assert len(list(files.glob("*.json"))) == 2
        assert len(CorpusStore("Nemalo Scholar", storage_dir=root).active_entries()) == 1
        for saved in (first, second):
            name = saved["receipt_file"]
            assert Path(name).name == name
            assert json.loads((files / name).read_text(encoding="utf-8")) == saved
            retry = replay(saved["max_bytes"])
            assert retry["receipt_file"] == name
            assert retry["independent_corroboration_count_increment"] == 0
            assert json.loads((files / name).read_text(encoding="utf-8")) == saved
        assert len(list(files.glob("*.json"))) == 2

    @pytest.mark.parametrize("field", ["mode", "limit", "reference", "library", "locator"])
    def test_distinct_binding_or_verification_never_replaces_first(self, tmp_path, monkeypatch, field):
        files = _make_expert(tmp_path, monkeypatch) / "corpus" / "nemalo"
        payload = _sample_evidence_payload()
        first = retain_nemalo_evidence("Nemalo Scholar", payload)
        evidence = payload["evidence"]
        if field == "limit":
            evidence["selection"]["max_bytes"] = 512
        if field == "reference":
            evidence["reference"] = "nemaloevidence2:other:binding"
        if field == "library":
            evidence["metadata"]["library_id"] = "lib-002"
        if field == "locator":
            evidence["locator"]["start"] = 9
        mode = "live_replay" if field == "mode" else "from_json"
        second = retain_nemalo_evidence("Nemalo Scholar", payload, provenance_mode=mode)
        assert first["receipt_file"] != second["receipt_file"]
        assert json.loads((files / first["receipt_file"]).read_text(encoding="utf-8")) == first
        assert json.loads((files / second["receipt_file"]).read_text(encoding="utf-8")) == second

    def test_legacy_and_damaged_receipts_are_never_replaced(self, tmp_path, monkeypatch):
        files = _make_expert(tmp_path, monkeypatch) / "corpus" / "nemalo"
        payload = _sample_evidence_payload()
        initial = retain_nemalo_evidence("Nemalo Scholar", payload)
        original = files / f"{initial['corpus_sha256'][:16]}.json"
        legacy = {k: v for k, v in initial.items() if k not in ("max_bytes", "receipt_file")}
        original.write_text(json.dumps(legacy), encoding="utf-8")
        second = retain_nemalo_evidence("Nemalo Scholar", payload)
        assert json.loads(original.read_text(encoding="utf-8")) == legacy
        target = files / second["receipt_file"]
        assert target != original
        for bad in ("{", "[]", json.dumps(dict(second, max_bytes=123))):
            target.write_text(bad, encoding="utf-8")
            with pytest.raises(OSError):
                retain_nemalo_evidence("Nemalo Scholar", payload)
            assert target.read_text(encoding="utf-8") == bad

    def test_competing_first_writes_keep_each_selection(self, tmp_path, monkeypatch):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier

        files = _make_expert(tmp_path, monkeypatch) / "corpus" / "nemalo"
        ready = Barrier(2)

        def retain(unit):
            payload = _sample_evidence_payload(unit=unit, reference=f"nemaloevidence2:sample:{unit}")
            ready.wait(timeout=10)
            return retain_nemalo_evidence("Nemalo Scholar", payload)

        with ThreadPoolExecutor(max_workers=2) as pool:
            saved = list(pool.map(retain, [1, 2]))
        assert len(list(files.glob("*.json"))) == 2
        assert sum(r["independent_corroboration_count_increment"] for r in saved) == 1
        for row in saved:
            assert json.loads((files / row["receipt_file"]).read_text(encoding="utf-8")) == row


class TestNemaloPositiveAndSameWorkDedup:
    def test_preopened_stores_count_one_work_across_different_excerpts(self, tmp_path, monkeypatch):
        root = _make_expert(tmp_path, monkeypatch) / "corpus"
        stores = [CorpusStore("Nemalo Scholar", storage_dir=root) for _ in range(2)]
        for index, store in enumerate(stores):
            payload = _sample_evidence_payload(
                unit=index,
                quotation=f"Separate passage {index} in the same edition.",
                reference=f"nemaloevidence2:sample:{index}",
            )
            receipt = retain_nemalo_evidence("Nemalo Scholar", payload, corpus=store)
            assert receipt["was_new_entry"]
            assert receipt["prior_excerpts_from_same_work"] == index
            assert receipt["independent_corroboration_count_increment"] == 1 - index

    @pytest.mark.parametrize("echo", [None, True, 64.0, "64", [], {}, 64])
    def test_live_bounds_checked_in_bytes_before_writes(self, tmp_path, monkeypatch, echo):
        from types import SimpleNamespace

        root = _make_expert(tmp_path, monkeypatch)
        # A correct integer echo still cannot authorize 72 UTF-8 bytes under a cap of 64.
        text = "Résumé " * 8 if type(echo) is int else "Evidence from the cited edition."
        payload = _sample_evidence_payload(quotation=text, end=len(text))
        selection = payload["evidence"]["selection"]
        if echo is None:
            selection.pop("max_bytes")
        else:
            selection["max_bytes"] = echo
        monkeypatch.setattr("shutil.which", lambda _name: "/usr/bin/nemalo")
        monkeypatch.setattr(
            "subprocess.run", lambda *_a, **_k: SimpleNamespace(returncode=0, stdout=json.dumps(payload), stderr="")
        )
        args = [
            "expert",
            "retain-nemalo",
            "Nemalo Scholar",
            "--library",
            str(tmp_path),
            "--asset",
            _ASSET,
            "--unit",
            "1",
            "--max-bytes",
            "64",
            "--json",
        ]
        result = CliRunner().invoke(cli, args)
        assert result.exit_code == 1, result.output
        assert json.loads(result.output)["reason"] == "response_bounds_mismatch"
        with pytest.raises(NemaloHandoffError, match="Invalid live byte bound"):
            retain_nemalo_evidence("Nemalo Scholar", payload, provenance_mode="live_replay")
        assert not (root / "corpus/index.jsonl").exists()
        assert not list((root / "corpus/nemalo").glob("*.json"))

    @pytest.mark.parametrize("limit", [112, 224])
    def test_retained_receipt_keeps_requested_limit_for_short_reads(self, tmp_path, monkeypatch, limit):
        root = _make_expert(tmp_path, monkeypatch)
        payload = _sample_evidence_payload(quotation="A short observation from a controlled study.", start=9, end=53)
        payload["evidence"]["selection"].update(text_offset=9, max_bytes=limit)
        receipt = retain_nemalo_evidence("Nemalo Scholar", payload, provenance_mode="live_replay")
        saved = root / "corpus" / "nemalo" / f"{receipt['corpus_sha256'][:16]}.json"
        assert receipt["max_bytes"] == json.loads(saved.read_text(encoding="utf-8"))["max_bytes"] == limit
        assert receipt["locator"]["start"] == 9

    @pytest.mark.parametrize("value", [None, True, 3, 65537, "112", {"private": "untrusted"}])
    def test_captured_limit_is_never_inferred_or_coerced(self, tmp_path, monkeypatch, value):
        _make_expert(tmp_path, monkeypatch)
        payload = _sample_evidence_payload()
        payload["evidence"]["selection"] = {} if value is None else {"max_bytes": value}
        receipt = retain_nemalo_evidence("Nemalo Scholar", payload, provenance_mode="from_json")
        assert receipt["max_bytes"] is None
        assert receipt["live_bytes_verified"] is False
        assert "untrusted" not in json.dumps(receipt)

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
        assert receipt["max_bytes"] == 4096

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

        payload = _sample_evidence_payload(unit=0)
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


class TestNemaloExactReplayAndBinding:
    def test_build_nemalo_read_argv_preserves_reference_and_explicit_selection(self, tmp_path: Path):
        from deepr.experts.nemalo_handoff import _build_nemalo_read_argv

        lib = tmp_path / "lib"
        lib.mkdir()
        ref = "nemaloevidence2:lib001:token_abc"
        argv = _build_nemalo_read_argv(
            "nemalo",
            lib,
            _ASSET,
            unit=1,
            text_offset=24,
            max_bytes=512,
            representation="pdf-layout/1",
            evidence_reference=ref,
        )
        assert "--unit" in argv and argv[argv.index("--unit") + 1] == "1"
        assert "--text-offset" in argv and argv[argv.index("--text-offset") + 1] == "24"
        assert "--representation" in argv and argv[argv.index("--representation") + 1] == "pdf-layout/1"
        assert "--max-bytes" in argv and argv[argv.index("--max-bytes") + 1] == "512"
        assert "--evidence-reference" in argv and argv[argv.index("--evidence-reference") + 1] == ref

        with pytest.raises(NemaloHandoffError) as v1_err:
            _build_nemalo_read_argv(
                "nemalo",
                lib,
                _ASSET,
                unit=1,
                text_offset=None,
                max_bytes=512,
                representation="pdf-layout/1",
                evidence_reference="nemaloevidence1:/tmp/lib:tok",
            )
        assert v1_err.value.reason == "legacy_reference_refused"

        with pytest.raises(NemaloHandoffError) as bad_ref:
            _build_nemalo_read_argv(
                "nemalo",
                lib,
                _ASSET,
                unit=1,
                text_offset=None,
                max_bytes=512,
                representation="pdf-layout/1",
                evidence_reference="badprefix:tok",
            )
        assert bad_ref.value.reason == "invalid_reference"

    def test_run_nemalo_content_read_verifies_request_response_binding_and_stale(self, tmp_path: Path, monkeypatch):
        from types import SimpleNamespace

        lib = tmp_path / "lib"
        lib.mkdir()
        monkeypatch.setattr("shutil.which", lambda _name: "/usr/bin/nemalo")

        # Ambiguous replay without explicit unit or representation fails before subprocess execution
        with pytest.raises(NemaloHandoffError) as missing_unit:
            run_nemalo_content_read(
                library_dir=lib,
                asset_id=_ASSET,
                representation="pdf-layout/1",
                evidence_reference="nemaloevidence2:lib123:tok456",
            )
        assert missing_unit.value.reason == "ambiguous_selection"

        with pytest.raises(NemaloHandoffError) as missing_rep:
            run_nemalo_content_read(
                library_dir=lib,
                asset_id=_ASSET,
                unit=1,
                evidence_reference="nemaloevidence2:lib123:tok456",
            )
        assert missing_rep.value.reason == "ambiguous_selection"

        def _pdf_payload(**overrides):
            base = _sample_evidence_payload(
                unit=overrides.get("unit", 1),
                start=overrides.get("start", 12),
                end=overrides.get("end", 120),
                reference=overrides.get("reference", "nemaloevidence2:lib123:tok456"),
                status=overrides.get("status", "complete_range"),
                stale_binding=overrides.get("stale_binding", ""),
            )
            ev = base["evidence"]
            ev["metadata"]["format"] = "pdf"
            ev["metadata"]["asset_id"] = overrides.get("asset_id", _ASSET)
            ev["locator"]["asset_id"] = overrides.get("asset_id", _ASSET)
            ev["extractor"] = "nemalo.pdf.layout/1"
            ev["representation"] = overrides.get("representation", "pdf-layout/1")
            ev["selection"] = {
                "representation": overrides.get("sel_representation", "pdf-layout/1"),
                "unit": overrides.get("sel_unit", 1),
                "max_bytes": overrides.get("max_bytes", 512),
            }
            return base

        # Exact replay with explicit unit, offset, representation, bounds succeeds
        seen_argvs: list[list[str]] = []

        def _ok_run(argv, **kwargs):
            seen_argvs.append(list(argv))
            return SimpleNamespace(returncode=0, stdout=json.dumps(_pdf_payload()), stderr="")

        monkeypatch.setattr("subprocess.run", _ok_run)
        result = run_nemalo_content_read(
            library_dir=lib,
            asset_id=_ASSET,
            unit=1,
            text_offset=12,
            max_bytes=512,
            representation="pdf-layout/1",
            evidence_reference="nemaloevidence2:lib123:tok456",
        )
        assert result["evidence"]["locator"]["unit"] == 1
        assert "--evidence-reference" in seen_argvs[0]

        # Negative mismatch cases + stale reference + nonzero exit raise before retention
        mismatch_cases = [
            (_pdf_payload(unit=0, sel_unit=0), 0, "response_unit_mismatch"),
            (_pdf_payload(start=99), 0, "response_offset_mismatch"),
            (
                _pdf_payload(representation="pdf-text/1", sel_representation="pdf-text/1"),
                0,
                "response_representation_mismatch",
            ),
            (_pdf_payload(max_bytes=256), 0, "response_bounds_mismatch"),
            (_pdf_payload(sel_unit={}), 0, "response_unit_mismatch"),
            (_pdf_payload(reference="nemaloevidence2:lib123:other"), 0, "response_reference_mismatch"),
            (_pdf_payload(status="stale_reference", stale_binding="selection"), 1, "stale_reference"),
            (
                {"schema_version": 1, "status": "error", "error_code": "invalid_cursor", "error_message": "bad cursor"},
                1,
                "invalid_cursor",
            ),
        ]
        for payload, rc, expected_reason in mismatch_cases:
            monkeypatch.setattr(
                "subprocess.run",
                lambda *_a, _p=payload, _rc=rc, **_kw: SimpleNamespace(
                    returncode=_rc, stdout=json.dumps(_p), stderr=""
                ),
            )
            with pytest.raises(NemaloHandoffError) as exc:
                run_nemalo_content_read(
                    library_dir=lib,
                    asset_id=_ASSET,
                    unit=1,
                    text_offset=12,
                    max_bytes=512,
                    representation="pdf-layout/1",
                    evidence_reference="nemaloevidence2:lib123:tok456",
                )
            assert exc.value.reason == expected_reason

    def test_cli_provenance_modes_refuses_missing_unit_and_dedups_pdf_representations(
        self, tmp_path: Path, monkeypatch
    ):
        from types import SimpleNamespace

        exp_dir = _make_expert(tmp_path, monkeypatch, name="PDF Scholar")
        lib = tmp_path / "lib"
        lib.mkdir()
        runner = CliRunner()

        # 1. Missing --unit on live read refused cleanly with zero corpus writes
        missing_res = runner.invoke(
            cli, ["expert", "retain-nemalo", "PDF Scholar", "--library", str(lib), "--asset", _ASSET]
        )
        assert missing_res.exit_code != 0
        assert "Explicit --unit is required" in missing_res.output
        assert len(CorpusStore("PDF Scholar", storage_dir=exp_dir / "corpus").active_entries()) == 0

        # 2. --from-json stays strictly distinct from live verification even if input says verified
        json_ev = _sample_evidence_payload(unit=1)
        json_ev["evidence"]["metadata"]["byte_status"] = "verified"
        ev_file = tmp_path / "ev_verified_claim.json"
        ev_file.write_text(json.dumps(json_ev), encoding="utf-8")
        res_json = runner.invoke(cli, ["expert", "retain-nemalo", "PDF Scholar", "--from-json", str(ev_file), "--json"])
        assert res_json.exit_code == 0, res_json.output
        receipt_json = json.loads(res_json.output)
        assert receipt_json["provenance_mode"] == "from_json"
        assert receipt_json["live_bytes_verified"] is False
        assert receipt_json["byte_status"] == "not_revalidated"

        # 3. Live read (pdf-text/1) and live replay (pdf-layout/1) from same work
        monkeypatch.setattr("shutil.which", lambda _name: "/usr/bin/nemalo")

        def _make_pdf_ev(rep: str, text: str) -> dict:
            ev = _sample_evidence_payload(
                unit=1, start=0, end=len(text), quotation=text, reference="nemaloevidence2:lib123:pdf1"
            )
            ev["evidence"]["metadata"]["format"] = "pdf"
            ev["evidence"]["extractor"] = f"nemalo.{rep.replace('/', '.')}"
            ev["evidence"]["representation"] = rep
            ev["evidence"]["selection"] = {"representation": rep, "unit": 1, "max_bytes": 512}
            return ev

        live_text = _make_pdf_ev(
            "pdf-text/1", "PageTwoMarker pdf-text stream excerpt from the synthetic two-page PDF fixture."
        )
        live_layout = _make_pdf_ev(
            "pdf-layout/1", "PageTwoMarker pdf-layout structured block excerpt from the synthetic two-page PDF fixture."
        )

        monkeypatch.setattr(
            "subprocess.run", lambda *_a, **_kw: SimpleNamespace(returncode=0, stdout=json.dumps(live_text), stderr="")
        )
        res_live = runner.invoke(
            cli,
            [
                "expert",
                "retain-nemalo",
                "PDF Scholar",
                "--library",
                str(lib),
                "--asset",
                _ASSET,
                "--unit",
                "1",
                "--max-bytes",
                "512",
                "--representation",
                "pdf-text/1",
                "--json",
            ],
        )
        assert res_live.exit_code == 0, res_live.output
        receipt_live = json.loads(res_live.output)
        assert receipt_live["provenance_mode"] == "live_read"
        assert receipt_live["live_bytes_verified"] is True
        assert receipt_live["independent_corroboration_count_increment"] == 0  # same work as json_ev above

        monkeypatch.setattr(
            "subprocess.run",
            lambda *_a, **_kw: SimpleNamespace(returncode=0, stdout=json.dumps(live_layout), stderr=""),
        )
        res_replay = runner.invoke(
            cli,
            [
                "expert",
                "retain-nemalo",
                "PDF Scholar",
                "--library",
                str(lib),
                "--asset",
                _ASSET,
                "--unit",
                "1",
                "--max-bytes",
                "512",
                "--representation",
                "pdf-layout/1",
                "--evidence-reference",
                "nemaloevidence2:lib123:pdf1",
                "--json",
            ],
        )
        assert res_replay.exit_code == 0, res_replay.output
        receipt_replay = json.loads(res_replay.output)
        assert receipt_replay["provenance_mode"] == "live_replay"
        assert receipt_replay["live_bytes_verified"] is True
        assert receipt_replay["independent_corroboration_count_increment"] == 0
        assert len(CorpusStore("PDF Scholar", storage_dir=exp_dir / "corpus").distinct_origins()) == 1


class TestRetainErrorReceipt:
    @pytest.mark.parametrize(
        ("mode", "expected"),
        [
            ("cursor", "invalid_cursor"),
            ("stale", "stale_reference"),
            ("timeout", "nemalo_timeout"),
            ("wrong_page", "response_unit_mismatch"),
            ("disagreement", "quotation_mismatch"),
            ("bad_json", "invalid_json"),
            ("untrusted", "invalid_nemalo_evidence"),
            ("forged_timeout", "invalid_nemalo_evidence"),
            ("implicit", "ambiguous_selection"),
            ("unknown", "expert_not_found"),
        ],
    )
    def test_no_live_bytes_or_diagnostics_on_failure(self, tmp_path, monkeypatch, mode, expected):
        import subprocess

        exp_dir = _make_expert(tmp_path, monkeypatch)
        profile_path = exp_dir / "profile.json"
        profile = json.loads(profile_path.read_text(encoding="utf-8"))
        profile["schema_version"] = 4
        profile_path.write_text(json.dumps(profile), encoding="utf-8")
        before = {p: p.read_bytes() for p in exp_dir.rglob("*") if p.is_file()}
        monkeypatch.setattr("shutil.which", lambda _name: "/test/nemalo")
        sentinel = "never_expose_this_value"

        def fail_read(argv, **kwargs):
            if mode == "timeout":
                raise subprocess.TimeoutExpired(argv, kwargs["timeout"], stderr=sentinel)
            if mode in {"wrong_page", "disagreement"}:
                payload = _sample_evidence_payload(unit=0 if mode == "wrong_page" else 1)
                if mode == "disagreement":
                    del payload["evidence"]["delivered_sha256"]
                    payload["text"] = sentinel
                return subprocess.CompletedProcess(argv, 0, json.dumps({"status": "ok", "data": payload}), "")
            assert mode in {"cursor", "stale"}
            payload = {"status": "error", "error_code": "invalid_cursor", "error_message": sentinel}
            if mode == "stale":
                payload = {"status": "stale_reference", "stale_binding": sentinel}
            return subprocess.CompletedProcess(argv, 1, json.dumps(payload), sentinel)

        monkeypatch.setattr(subprocess, "run", fail_read)
        args = ["--library", str(tmp_path), "--asset", _ASSET]
        if mode in {"bad_json", "untrusted", "forged_timeout"}:
            status = "nemalo_timeout" if mode == "forged_timeout" else sentinel
            source = tmp_path / "packet.json"
            source.write_text("{" if mode == "bad_json" else json.dumps({"status": status}), encoding="utf-8")
            args = ["--from-json", str(source)]
        elif mode != "implicit":
            args.extend(
                [
                    "--unit",
                    "1",
                    "--representation",
                    "pdf-text/1",
                    "--evidence-reference",
                    "nemaloevidence2:lib123:" + sentinel,
                ]
            )
        name = "Missing" if mode == "unknown" else "Nemalo Scholar"
        result = CliRunner().invoke(cli, ["expert", "retain-nemalo", name, *args, "--json"])
        assert result.exit_code == (2 if mode == "unknown" else 1), result.output
        assert json.loads(result.stdout) == {
            "schema_version": "deepr-nemalo-handoff-error-v1",
            "status": "error",
            "reason": expected,
        }
        assert result.stderr == ""
        assert sentinel not in result.output and str(tmp_path) not in result.output
        assert before == {p: p.read_bytes() for p in exp_dir.rglob("*") if p.is_file()}

    def test_captured_text_disagreement_without_digest_is_rejected_before_writes(self, tmp_path, monkeypatch):
        exp_dir = _make_expert(tmp_path, monkeypatch)
        payload = _sample_evidence_payload()
        del payload["evidence"]["delivered_sha256"]
        payload["evidence"]["quotation"] = "Another excerpt that was not present in the returned text."
        source = tmp_path / "capture.json"
        source.write_text(json.dumps(payload), encoding="utf-8")
        args = ["expert", "retain-nemalo", "Nemalo Scholar", "--from-json", str(source), "--json"]
        result = CliRunner().invoke(cli, args)
        assert result.exit_code == 1
        assert json.loads(result.stdout)["reason"] == "invalid_nemalo_evidence"
        assert not (exp_dir / "corpus" / "index.jsonl").exists()

        del payload["text"]
        source.write_text(json.dumps(payload), encoding="utf-8")
        result = CliRunner().invoke(cli, args)
        assert result.exit_code == 0
        assert json.loads(result.stdout)["live_bytes_verified"] is False

    def test_terminal_still_gets_selection_help(self, tmp_path, monkeypatch):
        _make_expert(tmp_path, monkeypatch)
        result = CliRunner().invoke(
            cli, ["expert", "retain-nemalo", "Nemalo Scholar", "--library", str(tmp_path), "--asset", _ASSET]
        )
        assert result.exit_code == 1
        assert "Explicit --unit is required" in result.output
