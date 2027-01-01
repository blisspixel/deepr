"""Synthetic exact-shape v2 short PDF controls; actual native replay is separate."""

from __future__ import annotations

import base64
import copy
import hashlib
import json
import subprocess
from pathlib import Path

import pytest
from click.testing import CliRunner

from deepr.cli.main import cli
from deepr.experts.corpus_content_quality import assess_acquired_content
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.nemalo_handoff import NemaloHandoffError, parse_nemalo_evidence_payload
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.profile import ExpertProfile, ExpertStore

QUOTE = "Range probe 17"
MINIMAL = "sha256:02599da8753441d09fb0413e0f41f9dea97208ded038211adfa5044c62d97a5d"
MATRIX = "sha256:f1c0ed1ea75c2daab48418cff0433cb1b81518e00cf93c5976521f249ae70358"
REP = ("pdf-text/1", "pdf-layout/1")


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _envelope(asset: str = MINIMAL, rep: str = REP[0], unit: int = 0, quote: str = QUOTE, offset: int = 0) -> dict:
    # Fictional metadata and digest projections are NOT native receipts. Exact
    # field shape mirrors Nemalo's documented #200 synthetic fixture contract.
    extractor = "nemalo.pdf.text/1" if rep == REP[0] else "nemalo.pdf.layout/1"
    rep_id = "sha256:" + _hash(asset + rep)
    md = {
        "asset_id": asset,
        "library_id": "library:" + "a" * 32,
        "holding_sha256": _hash(asset + "holding"),
        "schema": "nemalo-holding-metadata/1",
        "format": "pdf",
        "recorded_status": "checked",
        "byte_status": "not_revalidated",
        "titles": ["Synthetic PDF"],
    }
    metadata_sha = _hash(asset + "metadata")
    retrieval = _hash(asset + rep + str(unit) + ":" + str(offset) + quote)
    token_fields = {
        "schema_version": 2,
        "asset_id": asset,
        "library_id": md["library_id"],
        "holding_sha256": md["holding_sha256"],
        "metadata_sha256": metadata_sha,
        "extractor": extractor,
        "representation_id": rep_id,
        "retrieval_sha256": retrieval,
    }
    token = "nemaloevidence2:" + base64.urlsafe_b64encode(
        json.dumps(token_fields, separators=(",", ":")).encode()
    ).decode().rstrip("=")
    loc = {
        "schema_version": 1,
        "asset_id": asset,
        "extractor": extractor,
        "representation_id": rep_id,
        "unit": unit,
        "start": offset,
        "end": offset + len(quote.encode()),
        "offset_unit": "utf8_bytes",
    }
    selected = {"representation": rep, "max_bytes": 4096}
    if unit:
        selected["unit"] = unit
    if offset:
        selected["text_offset"] = offset
    end_source = asset == MINIMAL
    extraction = {"text": "complete_selected_range", "known_gaps": []}
    evidence = {
        "schema": "nemalo-evidence/1",
        "kind": "source_text",
        "metadata": md,
        "metadata_sha256": metadata_sha,
        "extractor": extractor,
        "representation": rep,
        "representation_id": rep_id,
        "selection": selected,
        "quotation": quote,
        "locator": loc,
        "retrieval_sha256": retrieval,
        "reference": token,
        "coverage": {
            "scope": "single_returned_range",
            "returned_units": [unit],
            "unsupported_units": [],
            "gaps": [],
            "extraction": extraction,
            "has_continuation": not end_source,
            "end_of_unit": True,
            "end_of_source": end_source,
        },
        "limitations": [],
    }
    data = {
        "schema_version": 1,
        "status": "complete_range",
        "asset_id": asset,
        "extractor": extractor,
        "representation": rep,
        "representation_id": rep_id,
        "text": quote,
        "locator": copy.deepcopy(loc),
        "end_of_unit": True,
        "end_of_source": end_source,
        "coverage": copy.deepcopy(extraction),
        "evidence": evidence,
    }
    if not end_source:
        data["continuation"] = "synthetic-continuation"
    return {"schema_version": 1, "status": "ok", "data": data}


def _setup(tmp_path, monkeypatch):
    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(tmp_path / "experts"))
    ExpertStore().save(ExpertProfile(name="PDF Probe", vector_store_id="", domain="PDF", provider="local"))
    monkeypatch.setattr("shutil.which", lambda _name: "/test/nemalo")
    return canonical_expert_dir("PDF Probe")


def _args(lib, asset=MINIMAL, rep=REP[0], unit=0, offset=0, max_bytes=4096, reference=None):
    args = [
        "expert",
        "retain-nemalo",
        "PDF Probe",
        "--library",
        str(lib),
        "--asset",
        asset,
        "--representation",
        rep,
        "--unit",
        str(unit),
        "--max-bytes",
        str(max_bytes),
        "--json",
    ]
    if offset is not None:
        args.extend(["--text-offset", str(offset)])
    if reference:
        args.extend(["--evidence-reference", reference])
    return args


def _mock_result(monkeypatch, envelope, code=0):
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda argv, **_kw: subprocess.CompletedProcess(argv, code, json.dumps(envelope), ""),
    )


def _snapshot(root: Path):
    return {p.relative_to(root).as_posix(): p.read_bytes() if p.is_file() else None for p in root.rglob("*")}


def test_all_five_pages_two_views_preserve_distinct_bindings(tmp_path, monkeypatch):
    root = _setup(tmp_path, monkeypatch)
    runner = CliRunner()
    receipts = []
    for rep in REP:
        for asset, unit in [(MINIMAL, 0), *((MATRIX, u) for u in range(4))]:
            envelope = _envelope(asset, rep, unit)
            token = envelope["data"]["evidence"]["reference"]
            _mock_result(monkeypatch, envelope)
            for ref in (None, token):
                result = runner.invoke(cli, _args(tmp_path, asset, rep, unit, reference=ref))
                assert result.exit_code == 0, result.output
                receipt = json.loads(result.output)
                assert receipt["live_bytes_verified"] is True
                assert receipt["asset_id"] == asset
                assert receipt["locator"]["unit"] == unit
                assert (receipt["locator"]["start"], receipt["locator"]["end"]) == (0, 14)
                assert receipt["representation"] == rep
                assert receipt["delivered_sha256"] == _hash(QUOTE)
                assert receipt["reference"] == token
                assert receipt["provenance_mode"] == ("live_read" if ref is None else "live_replay")
                receipts.append(receipt)
            before = _snapshot(root)
            repeat = runner.invoke(cli, _args(tmp_path, asset, rep, unit, reference=token))
            assert repeat.exit_code == 0, repeat.output
            assert _snapshot(root) == before
    assert len({r["receipt_file"] for r in receipts}) == 20
    assert sum(r["independent_corroboration_count_increment"] for r in receipts) == 1
    store = CorpusStore("PDF Probe", storage_dir=root / "corpus")
    assert len(store.active_entries()) == 1
    assert store.read_verified(_hash(QUOTE)) == QUOTE


@pytest.mark.parametrize(
    ("field", "value"),
    [
        (("data", "locator", "end"), 15),
        (("data", "evidence", "locator", "offset_unit"), "chars"),
        (("data", "evidence", "locator", "start"), False),
        (("data", "evidence", "selection", "unit"), 1),
        (("data", "evidence", "selection", "text_offset"), 1),
        (("data", "evidence", "selection", "max_bytes"), 13),
        (("data", "evidence", "selection", "max_bytes"), True),
        (("data", "evidence", "selection", "cursor"), "unexpected"),
        (("data", "evidence", "coverage", "returned_units"), [False]),
        (("data", "evidence", "coverage", "gaps"), [{"element": "unreadable_content"}]),
        (("data", "evidence", "coverage", "extraction", "text"), "known_extraction_gaps"),
        (("data", "evidence", "reference"), "nemaloevidence2:unbound"),
        (("data", "evidence", "metadata", "holding_sha256"), "f" * 64),
    ],
)
def test_short_binding_refuses_before_writes(tmp_path, monkeypatch, field, value):
    root = _setup(tmp_path, monkeypatch)
    before = _snapshot(root)
    envelope = _envelope()
    node = envelope
    for k in field[:-1]:
        node = node[k]
    node[field[-1]] = value
    _mock_result(monkeypatch, envelope)
    reply = CliRunner().invoke(cli, _args(tmp_path))
    assert reply.exit_code != 0
    assert _snapshot(root) == before


@pytest.mark.parametrize(
    "overrides",
    [
        {"asset": MATRIX},
        {"rep": REP[1]},
        {"unit": 1},
        {"offset": 1},
        {"max_bytes": 512},
        {"reference": "nemaloevidence2:not-the-returned-reference"},
    ],
)
def test_changed_live_selectors_do_not_write(tmp_path, monkeypatch, overrides):
    root = _setup(tmp_path, monkeypatch)
    before = _snapshot(root)
    _mock_result(monkeypatch, _envelope())
    reply = CliRunner().invoke(cli, _args(tmp_path, **overrides))
    assert reply.exit_code != 0
    assert _snapshot(root) == before


@pytest.mark.parametrize(
    "quote",
    [
        "",
        "%PDF-1.4",
        "x\x00y",
        "endobj",
        "endstream",
        "startxref",
        "/Type /Page",
        "1 0 obj",
        "/Subtype /Link",
        "/Rect [0",
    ],
)
def test_short_invalid_text_still_refused(quote):
    with pytest.raises(NemaloHandoffError):
        parse_nemalo_evidence_payload(_envelope(quote=quote))


def test_omitted_offset_binds_native_zero_default(tmp_path, monkeypatch):
    root = _setup(tmp_path, monkeypatch)
    runner = CliRunner()
    _mock_result(monkeypatch, _envelope())
    reply = runner.invoke(cli, _args(tmp_path, offset=None))
    assert reply.exit_code == 0, reply.output
    before = _snapshot(root)
    # Internally consistent returned selector, locator and token, but not
    # the omitted request's zero default. Native response must not be kept.
    _mock_result(monkeypatch, _envelope(offset=1))
    reply = runner.invoke(cli, _args(tmp_path, offset=None))
    assert reply.exit_code != 0
    assert json.loads(reply.output)["reason"] == "response_offset_mismatch"
    assert _snapshot(root) == before


@pytest.mark.parametrize("end_source", [False, True])
def test_inconsistent_continuation_refuses_before_writes(tmp_path, monkeypatch, end_source):
    root = _setup(tmp_path, monkeypatch)
    before = _snapshot(root)
    envelope = _envelope(MINIMAL if end_source else MATRIX)
    data = envelope["data"]
    coverage = data["evidence"]["coverage"]
    # Keep the duplicate coverage internally consistent while violating the
    # complete PDF result contract: continuation iff not end_of_source.
    if end_source:
        data["continuation"] = "unexpected"
        coverage["has_continuation"] = True
    else:
        del data["continuation"]
        coverage["has_continuation"] = False
    _mock_result(monkeypatch, envelope)
    reply = CliRunner().invoke(cli, _args(tmp_path, MINIMAL if end_source else MATRIX))
    assert reply.exit_code != 0
    assert _snapshot(root) == before


def test_valid_multibyte_short_pdf_range_keeps_utf8_byte_length(tmp_path, monkeypatch):
    root = _setup(tmp_path, monkeypatch)
    text = "数学の方法"
    _mock_result(monkeypatch, _envelope(quote=text))
    reply = CliRunner().invoke(cli, _args(tmp_path))
    assert reply.exit_code == 0, reply.output
    receipt = json.loads(reply.output)
    assert receipt["live_bytes_verified"] is True
    assert receipt["locator"]["end"] == len(text.encode("utf-8")) == 15
    assert receipt["delivered_sha256"] == _hash(text)
    assert CorpusStore("PDF Probe", storage_dir=root / "corpus").read_verified(_hash(text)) == text


def test_captured_short_reference_is_not_native_verification(tmp_path, monkeypatch):
    root = _setup(tmp_path, monkeypatch)
    capture = tmp_path / "capture.json"
    capture.write_text(json.dumps(_envelope()), encoding="utf-8")
    result = CliRunner().invoke(cli, ["expert", "retain-nemalo", "PDF Probe", "--from-json", str(capture), "--json"])
    assert result.exit_code == 0, result.output
    receipt = json.loads(result.output)
    assert receipt["live_bytes_verified"] is False
    assert receipt["byte_status"] == "not_revalidated"
    assert CorpusStore("PDF Probe", storage_dir=root / "corpus").read_verified(_hash(QUOTE)) == QUOTE
    assert not assess_acquired_content(QUOTE).usable
    assert not assess_acquired_content(QUOTE, min_chars=20).usable
