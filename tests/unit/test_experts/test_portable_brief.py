"""Unit tests and frozen disagreement/stale-source comparison for portable brief export (#399)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from deepr.cli.main import cli
from deepr.experts.brief_attribution import OrientationStatement
from deepr.experts.brief_contracts import ExpertBrief, Position, SettledState
from deepr.experts.consult_support import study_fingerprint
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.export_validation import ARTIFACT_CLASS_PORTABLE_BRIEF, validate_export
from deepr.experts.portable_brief import (
    PORTABLE_BRIEF_MARKER,
    PORTABLE_BRIEF_SCHEMA_VERSION,
    ExportScope,
    export_portable_brief,
    plan_portable_brief_export,
    validate_json_canvas_v1,
)
from deepr.experts.position_ledger import PositionLedger, record_brief
from deepr.experts.profile import ExpertProfile, ExpertStore
from deepr.experts.study_contracts import LensOutcome, StudyFinding, StudyResult


def _build_frozen_disagreement_fixture(tmp_path: Path):
    """Frozen synthetic disagreement, stale-source, revision, and private-scope fixture."""
    corpus = CorpusStore("Tern Ops", storage_dir=tmp_path / "corpus")
    v1_entry, _ = corpus.add(
        "Tern v2 operations manual: retries are safe with 30s backoff ceiling on Windows agents.",
        origin_key="https://docs.tern.example/manual-v2",
        url="https://docs.tern.example/manual-v2",
        publisher="Tern Docs",
        trust_class="primary",
        fetched_at="2026-01-15T10:00:00+00:00",
    )
    v2_entry, _ = corpus.add(
        "Tern v3 release note: on Windows agents idempotency keys are OFF by default; backoff cap is 60s.",
        origin_key="https://docs.tern.example/release-v3",
        url="https://docs.tern.example/release-v3",
        publisher="Tern Docs",
        trust_class="primary",
        fetched_at="2026-04-10T12:00:00+00:00",
    )
    corpus.supersede(v1_entry.sha256, v2_entry.sha256)
    contested_a, _ = corpus.add(
        "Load lab benchmark A: 60s backoff cap avoids retry storms under regional failover.",
        origin_key="https://bench.tern.example/lab-a",
        url="https://bench.tern.example/lab-a",
        publisher="Lab A",
        trust_class="secondary",
        fetched_at="2026-07-10T09:00:00+00:00",
    )
    private_entry, _ = corpus.add(
        "CONFIDENTIAL_INTERNAL_TOKEN=sk-private-do-not-export internal incident memo.",
        origin_key=r"C:\Users\operator\private\incident-secret.md",
        url="file:///C:/Users/operator/private/incident-secret.md",
        publisher="Private Operator",
        trust_class="tertiary",
        fetched_at="2026-07-12T09:00:00+00:00",
    )

    f_v1 = StudyFinding(
        lens="synopsis",
        axis="interrogation",
        kind="notes",
        title="Manual v2 baseline",
        finding_id="f-v1",
        grounded_anchor_count=1,
        corpus_shas=[v1_entry.sha256],
        anchors=["retries are safe with 30s backoff ceiling on Windows agents"],
    )
    f_v2 = StudyFinding(
        lens="mechanism",
        axis="interrogation",
        kind="notes",
        title="Release v3 Windows correction",
        finding_id="f-v2",
        grounded_anchor_count=1,
        corpus_shas=[v2_entry.sha256],
        anchors=["on Windows agents idempotency keys are OFF by default; backoff cap is 60s"],
    )
    f_bench = StudyFinding(
        lens="contention",
        axis="interrogation",
        kind="notes",
        title="Backoff cap contention",
        finding_id="f-bench",
        grounded_anchor_count=1,
        corpus_shas=[contested_a.sha256, v1_entry.sha256],
        anchors=["60s backoff cap avoids retry storms under regional failover"],
    )
    f_private = StudyFinding(
        lens="operational",
        axis="interrogation",
        kind="notes",
        title="Private memo",
        finding_id="f-priv",
        grounded_anchor_count=1,
        corpus_shas=[private_entry.sha256],
        anchors=["CONFIDENTIAL_INTERNAL_TOKEN=sk-private-do-not-export"],
    )

    study = StudyResult(
        expert_name="Tern Ops",
        started_at="2026-07-20T12:00:00+00:00",
        outcomes=[
            LensOutcome(
                lens="synopsis",
                axis="interrogation",
                status="ok",
                findings=[f_v1, f_v2, f_bench, f_private],
            )
        ],
    )
    fp = study_fingerprint(study)

    old_brief = ExpertBrief(
        expert_name="Tern Ops",
        study_fingerprint=fp,
        positions=[
            Position(
                question="Are retries safe by default on Windows agents?",
                stance="Yes, retries are safe by default on Windows agents with a 30s cap.",
                reasoning="Based on v2 manual.",
                would_change_my_mind="A release note turning idempotency keys off by default on Windows.",
                supported_by=["f-v1"],
                confidence="high",
            )
        ],
    )
    current_brief = ExpertBrief(
        expert_name="Tern Ops",
        orientation=(
            "Tern v3 disables Windows idempotency keys by default. "
            "Operators should separate retry policy from idempotency verification."
        ),
        orientation_statements=[
            OrientationStatement(
                text="Tern v3 disables Windows idempotency keys by default.",
                origin="studied_sources",
                supported_by=["f-v2"],
            ),
            OrientationStatement(
                text="Operators should separate retry policy from idempotency verification.",
                origin="reasoning",
            ),
        ],
        positions=[
            Position(
                question="Are retries safe by default on Windows agents?",
                stance="No on Tern v3 Windows agents unless idempotency keys are explicitly enabled.",
                reasoning="The v3 release note supersedes the v2 manual default.",
                would_change_my_mind="A patch restoring Windows default idempotency keys.",
                supported_by=["f-v2"],
                confidence="high",
                likelihood="almost certain",
                resolution="single",
            ),
            Position(
                question="What retry backoff ceiling prevents storms without starvation?",
                stance="60s is favored by Lab A, while legacy v2 guidance held 30s.",
                reasoning="Sources disagree on tail-latency impact.",
                would_change_my_mind="A multi-region load test comparing 30s and 60s under failover.",
                supported_by=["f-bench"],
                unresolved_dissent="Legacy v2 manual favors 30s while Lab A favors 60s.",
                confidence="moderate",
                resolution="irreducible",
            ),
            Position(
                question="How does Tern behave on macOS agents?",
                stance="Unknown from retained sources.",
                reasoning="No retained source covers macOS agents.",
                would_change_my_mind="An official macOS agent manual or benchmark.",
                supported_by=[],
                confidence="low",
                resolution="conditional",
            ),
            Position(
                question="Internal secret check?",
                stance="Should not leak out-of-scope private source content.",
                reasoning="Referenced private entry is outside permitted export scope.",
                would_change_my_mind="N/A",
                supported_by=["f-priv"],
                confidence="low",
            ),
        ],
        state=SettledState(
            settled=["v3 Windows agents require explicit idempotency keys."],
            live=["Optimal retry backoff ceiling under regional failover."],
            unknown=["macOS agent default retry behavior."],
        ),
        study_fingerprint=fp,
    )

    ledger = PositionLedger(expert_name="Tern Ops")
    record_brief(ledger, old_brief.positions, corpus_fingerprint="fp-v1", at="2026-01-16T00:00:00+00:00")
    record_brief(ledger, current_brief.positions, corpus_fingerprint="fp-v2", at="2026-07-20T12:00:00+00:00")

    permitted_scope = ExportScope(
        allowed_source_shas=frozenset({v1_entry.sha256, v2_entry.sha256, contested_a.sha256}),
    )
    return {
        "corpus": corpus,
        "study": study,
        "brief": current_brief,
        "ledger": ledger,
        "v1_entry": v1_entry,
        "v2_entry": v2_entry,
        "contested_a": contested_a,
        "private_entry": private_entry,
        "scope": permitted_scope,
    }


def test_markdown_and_canvas_comparison_preserves_receipts_status_revisions_and_scope(tmp_path):
    fx = _build_frozen_disagreement_fixture(tmp_path)
    md_dir = tmp_path / "md_only"
    canvas_dir = tmp_path / "with_canvas"
    hist_dir = tmp_path / "historical_v1"

    md_plan = plan_portable_brief_export(
        brief=fx["brief"],
        out_dir=md_dir,
        study=fx["study"],
        entries=list(fx["corpus"].entries.values()),
        corpus=fx["corpus"],
        ledger=fx["ledger"],
        include_canvas=False,
        scope=fx["scope"],
    )
    md_result = export_portable_brief(md_plan)

    canvas_plan = plan_portable_brief_export(
        brief=fx["brief"],
        out_dir=canvas_dir,
        study=fx["study"],
        entries=list(fx["corpus"].entries.values()),
        corpus=fx["corpus"],
        ledger=fx["ledger"],
        include_canvas=True,
        scope=fx["scope"],
    )
    canvas_result = export_portable_brief(canvas_plan)

    hist_plan = plan_portable_brief_export(
        brief=fx["brief"],
        out_dir=hist_dir,
        study=fx["study"],
        entries=list(fx["corpus"].entries.values()),
        corpus=fx["corpus"],
        ledger=fx["ledger"],
        include_canvas=True,
        as_of="2026-02-01T00:00:00+00:00",
        scope=fx["scope"],
    )
    export_portable_brief(hist_plan)

    # Markdown-only vs Markdown+Canvas file sets and identical Markdown bytes
    assert {f["relative_path"] for f in md_result["files"]} == {"brief.md", "manifest.json"}
    assert {f["relative_path"] for f in canvas_result["files"]} == {"brief.md", "brief.canvas", "manifest.json"}
    md_text = (md_dir / "brief.md").read_text(encoding="utf-8")
    assert md_text == (canvas_dir / "brief.md").read_text(encoding="utf-8")
    assert PORTABLE_BRIEF_MARKER in md_text

    # 1. Exact status taxonomy, quoted vs inferred separation, stale marker, and revision history
    assert "**Evidence status:** `supported`" in md_text
    assert "**Evidence status:** `contested`" in md_text
    assert "**Evidence status:** `unknown`" in md_text
    assert "[inferred judgment]" in md_text
    assert "`[quoted]`" in md_text
    assert "[STALE: superseded by" in md_text
    assert "## What changed (revision history)" in md_text
    assert "Later correction" in md_text

    # 2. Private out-of-scope source and local paths NEVER leak into Markdown or Canvas
    canvas_text = (canvas_dir / "brief.canvas").read_text(encoding="utf-8")
    for text in (md_text, canvas_text):
        assert "CONFIDENTIAL_INTERNAL_TOKEN" not in text
        assert "incident-secret.md" not in text
        assert fx["private_entry"].sha256[:12] not in text
        assert "C:\\Users" not in text
        assert "file://" not in text

    # 3. Canvas 1.0 strictly valid, distinguishes supports / contradicts / superseded_by / revised_from,
    #    and separates format conformance from tested consumer support
    canvas_data = json.loads(canvas_text)
    assert validate_json_canvas_v1(canvas_data) == []
    edge_labels = {edge["label"] for edge in canvas_data["edges"]}
    assert {"supports", "contradicts", "superseded_by", "revised_from"}.issubset(edge_labels)
    assert canvas_result["manifest"]["canvas"]["format_conformance"] == "json-canvas-1.0-valid"
    assert canvas_result["manifest"]["canvas"]["tested_consumer_support"] == "not_tested"
    assert canvas_result["manifest"]["counts"]["omitted_out_of_scope_sources"] == 1

    # 4. Historical as-of export isolates v1 and never leaks later v3 correction
    hist_md = (hist_dir / "brief.md").read_text(encoding="utf-8")
    hist_canvas = (hist_dir / "brief.canvas").read_text(encoding="utf-8")
    assert "historical_as_of" in hist_md
    assert "30s cap" in hist_md
    assert "release-v3" not in hist_md
    assert fx["v2_entry"].sha256[:12] not in hist_md
    assert fx["v2_entry"].sha256[:12] not in hist_canvas
    assert "Later correction" not in hist_md

    # 5. Export validator recognizes and validates both Markdown-only and Canvas bundles
    for target in (md_dir, canvas_dir, hist_dir):
        report = validate_export(target)
        assert report["artifact_class"] == ARTIFACT_CLASS_PORTABLE_BRIEF
        assert report["status"] == "valid"
        assert report["failed_count"] == 0


def test_dry_run_and_overwrite_refusal_without_force(tmp_path):
    fx = _build_frozen_disagreement_fixture(tmp_path)
    out = tmp_path / "export_guard"

    plan = plan_portable_brief_export(
        brief=fx["brief"],
        out_dir=out,
        study=fx["study"],
        entries=list(fx["corpus"].entries.values()),
        corpus=fx["corpus"],
        include_canvas=False,
        scope=fx["scope"],
    )
    dry = export_portable_brief(plan, dry_run=True)
    assert dry["written"] is False
    assert dry["dry_run"] is True
    assert not out.exists()

    written = export_portable_brief(plan, dry_run=False, force=False)
    assert written["written"] is True
    assert (out / "brief.md").exists()

    # Re-planning detects existing files and refuses overwrite unless force=True
    plan2 = plan_portable_brief_export(
        brief=fx["brief"],
        out_dir=out,
        study=fx["study"],
        entries=list(fx["corpus"].entries.values()),
        corpus=fx["corpus"],
        include_canvas=False,
        scope=fx["scope"],
    )
    assert set(plan2.would_overwrite) == {"brief.md", "manifest.json"}
    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        export_portable_brief(plan2, force=False)

    forced = export_portable_brief(plan2, force=True)
    assert forced["written"] is True


def test_validate_json_canvas_v1_rejects_external_embeds_and_broken_edges():
    bad = {
        "nodes": [
            {"id": "n1", "type": "link", "x": 0, "y": 0, "width": 100, "height": 100, "url": "https://x.test"},
            {"id": "n1", "type": "text", "x": "bad", "y": 0, "width": 100, "height": 100, "color": "9"},
        ],
        "edges": [
            {"id": "e1", "fromNode": "n1", "toNode": "missing", "fromSide": "diagonal"},
        ],
        "extra": True,
    }
    errors = validate_json_canvas_v1(bad)
    assert any("Unexpected top-level keys" in e for e in errors)
    assert any("external embed" in e for e in errors)
    assert any("Duplicate node id" in e for e in errors)
    assert any("must be an integer" in e for e in errors)
    assert any("invalid JSON Canvas color" in e for e in errors)
    assert any("unknown node" in e for e in errors)
    assert any("invalid fromSide" in e for e in errors)


def test_cli_export_brief_dry_run_write_and_overwrite_refusal(tmp_path, monkeypatch):
    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(tmp_path / "experts"))
    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("DEEPR_REPORTS_PATH", str(tmp_path / "reports"))
    store = ExpertStore(str(tmp_path / "experts"))
    profile = ExpertProfile(name="Tern CLI", description="Synthetic ops", vector_store_id="local")
    store.save(profile)

    from deepr.experts.paths import canonical_expert_dir

    edir = canonical_expert_dir("Tern CLI")
    fx = _build_frozen_disagreement_fixture(tmp_path / "src_tmp")
    (edir / "hold").mkdir(parents=True, exist_ok=True)
    (edir / "noticed").mkdir(parents=True, exist_ok=True)
    brief = fx["brief"]
    brief.expert_name = "Tern CLI"
    (edir / "hold/current.json").write_text(json.dumps(brief.to_dict()), encoding="utf-8")
    (edir / "noticed/current.json").write_text(json.dumps(fx["study"].to_dict()), encoding="utf-8")

    out_dir = tmp_path / "cli_out"
    runner = CliRunner()
    res_dry = runner.invoke(cli, ["expert", "export-brief", "Tern CLI", "--out", str(out_dir), "--dry-run", "--json"])
    assert res_dry.exit_code == 0, res_dry.output
    dry_payload = json.loads(res_dry.output)
    assert dry_payload["schema_version"] == PORTABLE_BRIEF_SCHEMA_VERSION
    assert dry_payload["written"] is False
    assert not out_dir.exists()

    res_write = runner.invoke(cli, ["expert", "export-brief", "Tern CLI", "--out", str(out_dir), "--canvas", "--json"])
    assert res_write.exit_code == 0, res_write.output
    write_payload = json.loads(res_write.output)
    assert write_payload["written"] is True
    assert (out_dir / "brief.md").exists()
    assert (out_dir / "brief.canvas").exists()

    res_refuse = runner.invoke(cli, ["expert", "export-brief", "Tern CLI", "--out", str(out_dir)])
    assert res_refuse.exit_code != 0
    assert "Refusing to overwrite" in res_refuse.output
