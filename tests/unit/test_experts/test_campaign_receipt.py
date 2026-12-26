"""Offline 16-lane acceptance tests for read-only campaign receipt (#477)."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor

from click.testing import CliRunner

from deepr.cli.main import cli
from deepr.experts.campaign_receipt import (
    CAMPAIGN_MANIFEST_SCHEMA_VERSION,
    build_campaign_receipt,
    load_campaign_manifest,
    render_campaign_markdown,
)
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.profile import ExpertProfile, ExpertStore
from deepr.utils.atomic_io import atomic_write_json

_BODY = "Campaign test evidence body with enough prose to be a real retained document. " * 4


def _build_16_lane_fixture(tmp_path):
    experts_root = tmp_path / "experts"
    store = ExpertStore(base_path=str(experts_root))

    lanes = []
    # Wave 1: 9 lanes -> 7 complete, 1 incomplete, 1 stale
    for idx in range(1, 10):
        name = f"Wave1-Expert-{idx}"
        lanes.append({"expert_id": name, "wave": 1, "role": f"role-{idx}", "publication_eligible": True})
        exp_dir = canonical_expert_dir(name, base_path=experts_root)
        store.save(ExpertProfile(name=name, vector_store_id="", domain="Wave 1", provider="local", model="qwen3.8:27b"))
        corpus = CorpusStore(name, storage_dir=exp_dir / "corpus")
        corpus.add(f"{_BODY} w1-{idx}", origin_key=f"url:w1-{idx}.example", title="Src", trust_class="tertiary")
        if idx <= 7:
            atomic_write_json(
                exp_dir / "formation/current.json",
                {
                    "schema_version": "deepr-formation-v1",
                    "status": "research_complete",
                    "stage": "review",
                    "api_cost_usd": 0,
                },
            )
            atomic_write_json(
                exp_dir / "noticed/current.json",
                {
                    "coverage": {"corpus_sources": 1, "cited_sources": 1},
                    "totals": {"findings": 3, "grounded_findings": 3, "cross_source_findings": 0},
                },
            )
            atomic_write_json(
                exp_dir / "hold/current.json",
                {"positions": [{"question": "Q", "stance": "S", "supported_by": ["f1"]}]},
            )
        elif idx == 8:
            atomic_write_json(
                exp_dir / "formation/current.json",
                {
                    "schema_version": "deepr-formation-v1",
                    "status": "incomplete",
                    "stage": "study",
                    "progress": f"Failed at {tmp_path}",
                },
            )
        else:
            # Stale: studied 1 source, then a second source arrived
            atomic_write_json(
                exp_dir / "formation/current.json",
                {"schema_version": "deepr-formation-v1", "status": "research_complete", "stage": "review"},
            )
            atomic_write_json(exp_dir / "noticed/current.json", {"coverage": {"corpus_sources": 1, "cited_sources": 1}})
            atomic_write_json(
                exp_dir / "hold/current.json", {"positions": [{"question": "Q", "stance": "S", "supported_by": ["f1"]}]}
            )
            corpus.add(f"{_BODY} newer-addition", origin_key="url:new.example", title="New", trust_class="tertiary")

    # Wave 2: 7 lanes -> 3 complete (publication_eligible=False), 1 profile_only, 1 active, 1 canceled, 1 corrupt/unreadable
    for idx in range(1, 8):
        name = f"Wave2-Expert-{idx}"
        lanes.append({"expert_id": name, "wave": 2, "role": f"role2-{idx}", "publication_eligible": False})
        exp_dir = canonical_expert_dir(name, base_path=experts_root)
        if idx == 7:
            exp_dir.mkdir(parents=True, exist_ok=True)
            (exp_dir / "profile.json").write_text("{corrupt json", encoding="utf-8")
            continue
        store.save(ExpertProfile(name=name, vector_store_id="", domain="Wave 2", provider="local", model="qwen3.8:27b"))
        if idx <= 3:
            atomic_write_json(
                exp_dir / "formation/current.json",
                {"schema_version": "deepr-formation-v1", "status": "research_complete", "stage": "review"},
            )
            atomic_write_json(
                exp_dir / "noticed/current.json",
                {
                    "coverage": {"corpus_sources": 0, "cited_sources": 0},
                    "totals": {"findings": 2, "grounded_findings": 2},
                },
            )
            atomic_write_json(
                exp_dir / "hold/current.json", {"positions": [{"question": "Q", "stance": "S", "supported_by": ["f1"]}]}
            )
        elif idx == 5:
            atomic_write_json(
                exp_dir / "formation/current.json",
                {"schema_version": "deepr-formation-v1", "status": "running", "stage": "study"},
            )
        elif idx == 6:
            atomic_write_json(
                exp_dir / "formation/current.json",
                {"schema_version": "deepr-formation-v1", "status": "canceled", "stage": "study"},
            )

    # Add an unrelated extra expert that MUST NOT be included in declared manifest receipt
    store.save(ExpertProfile(name="Unrelated Extra Expert", vector_store_id="", domain="Other", provider="local"))

    manifest_path = tmp_path / "campaign.json"
    atomic_write_json(
        manifest_path,
        {
            "schema_version": CAMPAIGN_MANIFEST_SCHEMA_VERSION,
            "campaign_id": "dec-24-25-campaign",
            "title": "16-Lane Local Specialist Campaign",
            "lanes": lanes,
        },
    )
    return manifest_path, experts_root


def test_16_lane_campaign_receipt_parity_redaction_and_concurrent_reads(tmp_path, monkeypatch):
    runtime_dir = tmp_path / "runtime"
    monkeypatch.setenv("DEEPR_DATA_DIR", str(runtime_dir))
    manifest_path, experts_root = _build_16_lane_fixture(tmp_path)
    manifest = load_campaign_manifest(manifest_path)

    with ThreadPoolExecutor(max_workers=4) as pool:
        receipts = list(
            pool.map(
                lambda _: build_campaign_receipt(manifest, experts_root=experts_root, include_private_paths=False),
                range(4),
            )
        )

    # Strictly read-only: building default receipt must not materialize runtime cost directory
    assert not runtime_dir.exists()

    receipt = receipts[0]
    assert all(r == receipt for r in receipts)
    assert receipt["declared_lanes"] == 16
    assert receipt["launches_workers"] is False
    assert receipt["waves"]["1"]["completed"] == 7
    assert receipt["waves"]["1"]["stale"] == 1
    assert receipt["waves"]["1"]["incomplete_or_missing"] == 1
    assert receipt["waves"]["2"]["completed"] == 3
    assert receipt["waves"]["2"]["incomplete_or_missing"] == 4
    assert receipt["counts_by_status"]["completed_synthesis"] == 10
    assert receipt["counts_by_status"]["unknown_or_missing"] == 1
    wave2_completed = [row for row in receipt["lanes"] if row["wave"] == 2 and row["status"] == "completed_synthesis"]
    assert len(wave2_completed) == 3
    assert all(row["publication_eligible"] is False for row in wave2_completed)
    assert all(row["expert_id"] != "Unrelated Extra Expert" for row in receipt["lanes"])
    # Private tmp_path must be redacted by default
    assert str(tmp_path) not in json.dumps(receipt)

    runner = CliRunner()
    cli_res = runner.invoke(
        cli,
        [
            "fleet",
            "campaign-status",
            "--manifest",
            str(manifest_path),
            "--experts-root",
            str(experts_root),
            "--json",
            "--export-md",
            str(tmp_path / "handoff.md"),
        ],
    )
    assert cli_res.exit_code == 0, cli_res.output
    assert json.loads(cli_res.output)["declared_lanes"] == 16
    handoff_text = (tmp_path / "handoff.md").read_text(encoding="utf-8")
    assert "Wave 1: 7/9 completed" in handoff_text
    assert "Wave 2: 3/7 completed" in handoff_text
    assert render_campaign_markdown(receipt).startswith("# Campaign Review Handoff:")


def test_campaign_status_publication_ineligible_and_unsafe_expert_id_rejected(tmp_path):
    import pytest

    bad_manifest = tmp_path / "bad.json"
    atomic_write_json(
        bad_manifest,
        {
            "schema_version": CAMPAIGN_MANIFEST_SCHEMA_VERSION,
            "campaign_id": "bad",
            "lanes": [{"expert_id": "../escape"}],
        },
    )
    with pytest.raises(ValueError, match="unsafe"):
        load_campaign_manifest(bad_manifest)

    experts_root = tmp_path / "experts"
    store = ExpertStore(base_path=str(experts_root))
    store.save(ExpertProfile(name="Ineligible One", vector_store_id="", domain="Test", provider="local"))
    exp_dir = canonical_expert_dir("Ineligible One", base_path=experts_root)
    atomic_write_json(
        exp_dir / "hold/current.json", {"positions": [{"question": "Q", "stance": "S", "supported_by": ["f1"]}]}
    )
    receipt = build_campaign_receipt(
        {
            "schema_version": CAMPAIGN_MANIFEST_SCHEMA_VERSION,
            "campaign_id": "inelig",
            "lanes": [
                {
                    "expert_id": "Ineligible One",
                    "wave": 1,
                    "publication_status": "ineligible",
                    "publication_eligible": False,
                }
            ],
        },
        experts_root=experts_root,
    )
    assert receipt["counts_by_status"]["publication_ineligible"] == 1

    # Traversal or malformed manifest is rejected cleanly before reading experts
    corrupt_manifest = tmp_path / "corrupt_manifest.json"
    corrupt_manifest.write_text('{"schema_version": "other/1", "lanes": []}', encoding="utf-8")
    with pytest.raises(ValueError, match="schema_version"):
        load_campaign_manifest(corrupt_manifest)

    nonexistent = tmp_path / "missing.json"
    with pytest.raises(ValueError, match="existing regular file"):
        load_campaign_manifest(nonexistent)


def test_campaign_receipt_redacts_posix_and_windows_paths(tmp_path, monkeypatch):
    from deepr.experts.campaign_receipt import _redact_path

    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path / "runtime"))
    samples = [
        "/tmp/pytest-of-runner/pytest-0/case",
        "/private/var/folders/ab/cd/T/case",
        "/var/folders/ab/cd/T/case",
        "/home/runner/work/deepr",
        "/Users/alice/deepr",
        r"C:\Users\alice\deepr",
        "D:/models/qwen.gguf",
    ]
    for sample in samples:
        assert _redact_path(f"Failed at {sample}", include_private_paths=False) == "Failed at <redacted-path>"
        assert _redact_path(f"Failed at {sample}", include_private_paths=True) == f"Failed at {sample}"

    url = "https://example.com/tmp/doc"
    assert _redact_path(url, include_private_paths=False) == url

    experts_root = tmp_path / "experts"
    store = ExpertStore(base_path=str(experts_root))
    store.save(ExpertProfile(name="Linux Path Test", vector_store_id="", domain="Test", provider="local"))
    exp_dir = canonical_expert_dir("Linux Path Test", base_path=experts_root)
    atomic_write_json(
        exp_dir / "formation/current.json",
        {
            "schema_version": "deepr-formation-v1",
            "status": "incomplete",
            "stage": "study",
            "progress": "Failed at /tmp/pytest-of-runner/pytest-0/case and https://example.com/tmp/doc",
        },
    )
    manifest = {
        "schema_version": CAMPAIGN_MANIFEST_SCHEMA_VERSION,
        "campaign_id": "path-redaction",
        "lanes": [{"expert_id": "Linux Path Test", "wave": 1}],
    }
    redacted = build_campaign_receipt(manifest, experts_root=experts_root, include_private_paths=False)
    note = redacted["lanes"][0]["diagnostic_note"]
    assert "/tmp/pytest-of-runner" not in note
    assert "<redacted-path>" in note
    assert "https://example.com/tmp/doc" in note

    raw = build_campaign_receipt(manifest, experts_root=experts_root, include_private_paths=True)
    assert "/tmp/pytest-of-runner/pytest-0/case" in raw["lanes"][0]["diagnostic_note"]


def test_campaign_receipt_skips_corpus_and_artifacts_on_unsafe_symlink_and_invalid_id(tmp_path, monkeypatch):
    from pathlib import Path

    experts_root = tmp_path / "experts"
    store = ExpertStore(base_path=str(experts_root))
    store.save(ExpertProfile(name="Symlink Test", vector_store_id="", domain="Test", provider="local"))
    exp_dir = canonical_expert_dir("Symlink Test", base_path=experts_root)
    CorpusStore("Symlink Test", storage_dir=exp_dir / "corpus").add(
        "Unreadable under symlink", origin_key="url:a.example", title="Doc"
    )
    atomic_write_json(exp_dir / "hold/current.json", {"positions": []})

    orig_is_symlink = Path.is_symlink
    monkeypatch.setattr(Path, "is_symlink", lambda self: True if self == exp_dir else orig_is_symlink(self))
    receipt = build_campaign_receipt(
        {
            "schema_version": CAMPAIGN_MANIFEST_SCHEMA_VERSION,
            "campaign_id": "sym",
            "lanes": [
                {"expert_id": "Symlink Test", "wave": 1},
                {"expert_id": "CON", "wave": 1},
            ],
        },
        experts_root=experts_root,
    )
    assert receipt["lanes"][0]["status"] == "unknown_or_missing"
    assert receipt["lanes"][0]["corpus_current"]["active_source_count"] == 0
    assert receipt["lanes"][0]["artifact_refs"] == []
    assert "unsafe_expert_path" in receipt["lanes"][1]["state_errors"]
