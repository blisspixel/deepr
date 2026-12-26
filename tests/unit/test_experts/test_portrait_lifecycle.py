"""Offline acceptance tests for self-described $0 portrait lifecycle (#480)."""

from __future__ import annotations

import json
import logging
import re
import struct
import zlib
from pathlib import Path

import pytest
from click.testing import CliRunner

from deepr.cli.commands.semantic.experts import expert
from deepr.experts.expert_layout import part_in
from deepr.experts.expert_profile_card import PortraitBrief
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.portrait_lifecycle import (
    PORTRAIT_READINESS_SCHEMA_VERSION,
    PORTRAIT_RECEIPT_SCHEMA_VERSION,
    build_portrait_prompt_from_brief,
    inspect_portrait_readiness,
    render_qualified_local_portrait,
)
from deepr.experts.portraits import LOCAL_IMAGE_URL_ENV, _build_prompt, self_chosen_portrait_brief
from deepr.experts.profile import ExpertProfile as StoredProfile
from deepr.experts.profile_store import ExpertStore


def _valid_png_bytes(seed: int = 1) -> bytes:
    def chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    width = height = 4
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    pixel = bytes([seed % 250, 80, 120]) * width
    raw_scanlines = b"".join(b"\x00" + pixel for _ in range(height))
    return (
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw_scanlines)) + chunk(b"IEND", b"")
    )


def _seed_expert_with_card(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str, card: dict | None) -> Path:
    experts_root = tmp_path / "experts"
    experts_root.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(experts_root))
    store = ExpertStore()
    store.save(StoredProfile(name=name, domain="Hydrology", vector_store_id="vs_h"))
    directory = canonical_expert_dir(name)
    if card is not None:
        part_in(directory, "self").write_text(json.dumps({"expert_name": name, **card}), encoding="utf-8")
    return directory


def test_generic_loopback_blocked_and_nonhuman_brief_skips_demographic_stereotypes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    directory = _seed_expert_with_card(
        tmp_path,
        monkeypatch,
        "Estuary",
        {
            "chosen_name": "Estuary",
            "appearance": "Weathered bronze tide gauge in fog.",
            "portrait_brief": {
                "subject_kind": "nonhuman",
                "subject": "Weathered bronze tide gauge etched with watermark bands",
                "visible_features": "Verdigris dial needle set behind salt-streaked glass",
                "surroundings": "Low tidal mudflat mist at first light",
                "visual_style": "editorial gouache illustration",
                "avoid": ["human faces", "suits"],
            },
        },
    )
    monkeypatch.setenv(LOCAL_IMAGE_URL_ENV, "http://127.0.0.1:9999")
    monkeypatch.delenv("DEEPR_LOCAL_IMAGE_CLI", raising=False)
    monkeypatch.delenv("DEEPR_LEMONADE_IMAGE_URL", raising=False)

    blocked = inspect_portrait_readiness("Estuary", directory=directory, portraits_dir=tmp_path / "portraits")
    assert blocked["schema_version"] == PORTRAIT_READINESS_SCHEMA_VERSION
    assert blocked["backend_status"] == "blocked_generic_loopback"
    assert blocked["cost_scope"] == "blocked"
    assert blocked["card_status"] == "ready"

    brief = self_chosen_portrait_brief("Estuary")
    assert isinstance(brief, PortraitBrief)
    prompt, _ = build_portrait_prompt_from_brief(brief)
    assert prompt.startswith("Weathered bronze tide gauge etched with watermark bands.")
    built = _build_prompt("Estuary", "Hydrology", None, portrait_brief=brief)
    assert not built.startswith("Portrait of a ")
    for demographic in ("East Asian", "South Asian", "white", "Black", "Latino", "woman", "man", "non-binary person"):
        assert not re.search(rf"\b{re.escape(demographic)}\b", built)


def test_declined_and_ambiguous_descriptions_stop_before_dispatch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    dir_dec = _seed_expert_with_card(
        tmp_path,
        monkeypatch,
        "Decliner",
        {"identity_status": "declined", "portrait_brief": {"subject_kind": "declined", "declined": True}},
    )
    readiness_dec = inspect_portrait_readiness("Decliner", directory=dir_dec, portraits_dir=tmp_path / "portraits")
    assert readiness_dec["card_status"] == "declined"
    with pytest.raises(RuntimeError, match="declined"):
        render_qualified_local_portrait(
            "Decliner", provider="local_cli", directory=dir_dec, portraits_dir=tmp_path / "portraits"
        )

    dir_amb = _seed_expert_with_card(
        tmp_path,
        monkeypatch,
        "Ambiguous",
        {"portrait_brief": {"subject_kind": "unspecified", "surroundings": "Empty quiet archive room at dusk"}},
    )
    readiness_amb = inspect_portrait_readiness("Ambiguous", directory=dir_amb, portraits_dir=tmp_path / "portraits")
    assert readiness_amb["card_status"] == "ambiguous_description"
    with pytest.raises(ValueError, match="ambiguous"):
        build_portrait_prompt_from_brief(PortraitBrief.from_dict(readiness_amb["portrait_brief"]) or {})


def test_qualified_render_binding_corrupt_png_concurrent_edit_replacement_and_card_update(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    flask = pytest.importorskip("flask")
    from deepr.web.expert_v2_api import register_expert_v2_api

    manifest = tmp_path / "flux.local.json"
    manifest.write_text(json.dumps({"model_name": "FLUX.2 Klein Base 4B"}), encoding="utf-8")
    monkeypatch.setenv("DEEPR_LOCAL_IMAGE_CLI", "artomate")
    monkeypatch.setenv("DEEPR_LOCAL_IMAGE_CLI_MANIFEST", str(manifest))
    monkeypatch.setattr("shutil.which", lambda name: "C:/tools/artomate.exe" if name == "artomate" else None)

    portraits_dir = tmp_path / "portraits"
    directory = _seed_expert_with_card(
        tmp_path,
        monkeypatch,
        "Tide Keeper",
        {
            "chosen_name": "Tide Keeper",
            "standpoint": "Read sediment cores sequentially.",
            "portrait_brief": {
                "subject_kind": "abstract",
                "subject": "Concentric sediment strata cross-section formed from ink wash ripples",
                "visible_features": "Fine cobalt and ochre horizon lines",
            },
        },
    )
    store = ExpertStore()

    # 1. Malformed PNG is rejected cleanly without writing a file
    with pytest.raises(RuntimeError, match="missing the PNG file header"):
        render_qualified_local_portrait(
            "Tide Keeper",
            store=store,
            provider="local_cli",
            renderer=lambda _p: b"not-a-png",
            directory=directory,
            portraits_dir=portraits_dir,
        )
    assert not (portraits_dir / "tide-keeper.png").exists()

    # 2. Valid PNG renders, verifies, records receipt, and updates store
    receipt_v1 = render_qualified_local_portrait(
        "Tide Keeper",
        store=store,
        provider="local_cli",
        renderer=lambda _p: _valid_png_bytes(1),
        directory=directory,
        portraits_dir=portraits_dir,
    )
    assert receipt_v1["schema_version"] == PORTRAIT_RECEIPT_SCHEMA_VERSION
    assert receipt_v1["cost_usd"] == 0.0
    assert receipt_v1["model_id"] == "FLUX.2 Klein Base 4B"
    assert (portraits_dir / "tide-keeper.png").is_file()

    # 3. Concurrent card edit during render refuses replacement and keeps prior PNG intact
    def mutating_renderer(_prompt: str) -> bytes:
        part_in(directory, "self").write_text(
            json.dumps(
                {
                    "expert_name": "Tide Keeper",
                    "chosen_name": "Tide Keeper",
                    "standpoint": "Updated concurrently",
                    "portrait_brief": {"subject_kind": "abstract", "subject": "Changed mid-render"},
                }
            ),
            encoding="utf-8",
        )
        return _valid_png_bytes(2)

    prior_bytes = (portraits_dir / "tide-keeper.png").read_bytes()
    with pytest.raises(RuntimeError, match="changed during portrait rendering"):
        render_qualified_local_portrait(
            "Tide Keeper",
            store=store,
            provider="local_cli",
            force=True,
            renderer=mutating_renderer,
            directory=directory,
            portraits_dir=portraits_dir,
        )
    assert (portraits_dir / "tide-keeper.png").read_bytes() == prior_bytes

    # 4. Card update marks readiness stale_card_update WITHOUT auto-re-rendering, and explicit force archives prior PNG
    readiness = inspect_portrait_readiness("Tide Keeper", directory=directory, portraits_dir=portraits_dir)
    assert readiness["image_status"] == "stale_card_update"
    assert readiness["card_updated_since_render"] is True
    assert (portraits_dir / "tide-keeper.png").read_bytes() == prior_bytes

    receipt_v2 = render_qualified_local_portrait(
        "Tide Keeper",
        store=store,
        provider="local_cli",
        force=True,
        renderer=lambda _p: _valid_png_bytes(3),
        directory=directory,
        portraits_dir=portraits_dir,
    )
    assert receipt_v2["archived_prior_filename"].startswith("tide-keeper-")
    assert len(list((portraits_dir / "archive").glob("tide-keeper-*.png"))) == 1

    # 5. CLI --preview and HTTP /portrait-readiness agree at $0
    preview = json.loads(CliRunner().invoke(expert, ["portrait", "Tide Keeper", "--preview", "--json"]).output)
    assert preview["mode"] == "preview"
    assert preview["estimated_cost_usd"] == 0.0

    app = flask.Flask(__name__)
    register_expert_v2_api(app, lambda raw: (raw, None), logging.getLogger(__name__))
    http_resp = app.test_client().get("/api/experts/Tide%20Keeper/portrait-readiness")
    assert http_resp.status_code == 200
    assert http_resp.get_json()["portrait_readiness"]["backend"] == "local_cli"

    # 6. PNG header with zero width/height IHDR is rejected cleanly without mutating files
    from deepr.experts.portrait_lifecycle import validate_png_bytes

    def _chunk(ctype: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF)

    zero_dim_png = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", struct.pack(">IIBBBBB", 0, 10, 8, 2, 0, 0, 0))
        + _chunk(b"IDAT", zlib.compress(b"\x00"))
        + _chunk(b"IEND", b"")
    )
    check_zero = validate_png_bytes(zero_dim_png)
    assert check_zero["valid"] is False
    assert "bounds" in check_zero["error"].lower()
    bad_crc_png = (
        b"\x89PNG\r\n\x1a\n"
        + struct.pack(">I", 13)
        + b"IHDR"
        + struct.pack(">IIBBBBB", 4, 4, 8, 2, 0, 0, 0)
        + struct.pack(">I", 0)
    )
    check_crc = validate_png_bytes(bad_crc_png)
    assert check_crc["valid"] is False
    assert "CRC" in check_crc["error"]


def test_portrait_lemonade_env_bomb_fallback_and_provider_enforcement(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    from deepr.experts.portrait_lifecycle import preview_portrait_render, validate_png_bytes
    from deepr.observability.cost_ledger import CostLedger

    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv("DEEPR_LOCAL_IMAGE_CLI", raising=False)
    monkeypatch.delenv("DEEPR_LOCAL_IMAGE_CLI_MANIFEST", raising=False)
    monkeypatch.setenv("DEEPR_LEMONADE_URL", "http://127.0.0.1:13305")
    monkeypatch.setenv("DEEPR_LEMONADE_IMAGE_MODEL", "Flux-2-Klein-4B")
    monkeypatch.setattr("deepr.experts.lemonade_image.is_available", lambda: True)
    monkeypatch.setattr("deepr.experts.lemonade_image.attested_model", lambda: ("Flux-2-Klein-4B", "flux.safetensors"))

    directory = _seed_expert_with_card(
        tmp_path,
        monkeypatch,
        "Lemon Sage",
        {
            "appearance": "Botanical illustrator at a sunlit drafting desk.",
            "portrait_brief": {"subject_kind": "human_like", "surroundings": "Quiet conservatory"},
        },
    )
    readiness = inspect_portrait_readiness("Lemon Sage", directory=directory, portraits_dir=tmp_path / "portraits")
    assert readiness["backend"] == "lemonade"
    assert readiness["model_id"] == "Flux-2-Klein-4B"

    # Subjectless portrait_brief with non-empty appearance falls back cleanly instead of crashing preview/_build_prompt
    preview = preview_portrait_render("Lemon Sage", directory=directory, portraits_dir=tmp_path / "portraits")
    assert preview["eligible"] is True
    assert "Botanical illustrator" in preview["prompt"]

    # Explicit mismatched provider is refused cleanly
    wrong_provider = preview_portrait_render(
        "Lemon Sage", provider="local_cli", directory=directory, portraits_dir=tmp_path / "portraits"
    )
    assert wrong_provider["eligible"] is False
    with pytest.raises(RuntimeError, match="not verified"):
        render_qualified_local_portrait(
            "Lemon Sage",
            provider="local_cli",
            renderer=lambda _p: _valid_png_bytes(4),
            directory=directory,
            portraits_dir=tmp_path / "portraits",
        )

    # Qualified render writes $0.00 ledger event cleanly
    receipt = render_qualified_local_portrait(
        "Lemon Sage",
        provider="lemonade",
        renderer=lambda _p: _valid_png_bytes(5),
        directory=directory,
        portraits_dir=tmp_path / "portraits",
    )
    assert receipt["backend"] == "lemonade"
    assert any(ev.operation == "portrait_render" and ev.cost_usd == 0.0 for ev in CostLedger().get_events())

    # Decompression bomb IDAT exceeds 2x2 scanline limit and is rejected
    def _chunk(ctype: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF)

    bomb = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0))
        + _chunk(b"IDAT", zlib.compress(b"\x00" * (1024 * 1024)))
        + _chunk(b"IEND", b"")
    )
    bomb_res = validate_png_bytes(bomb)
    assert bomb_res["valid"] is False
    assert "bounds" in bomb_res["error"].lower()
