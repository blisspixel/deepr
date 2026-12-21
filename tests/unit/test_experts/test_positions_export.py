"""Tests for capped current-positions export (Harness Gap #4)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from deepr.cli.main import cli
from deepr.experts.brief_contracts import ExpertBrief, Position, SettledState
from deepr.experts.brief_freshness import build_freshness_receipt
from deepr.experts.consult_support import study_fingerprint
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.expert_layout import part_in
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.positions_export import (
    CURRENT_POSITIONS_MARKER,
    CURRENT_POSITIONS_SCHEMA_VERSION,
    build_current_positions_view,
    write_current_positions_view,
)
from deepr.experts.profile import ExpertProfile, ExpertStore
from deepr.experts.study_contracts import LensOutcome, StudyFinding, StudyResult
from deepr.mcp.expert_knowledge_tools import export_expert_positions
from deepr.mcp.security.scoped_keys import (
    ScopedMCPKeyContext,
    authorize_scoped_mcp_tool_call,
    estimate_scoped_mcp_tool_cost,
)
from deepr.mcp.security.tool_allowlist import ResearchMode, ToolAllowlist


def _make_fixture(tmp_path: Path, *, expert_name: str = "Water Ops", supersede_v1: bool = False):
    corpus = CorpusStore(expert_name, storage_dir=tmp_path / "corpus")
    v1, _ = corpus.add(
        "Intertie v1 can carry 30 ML/day during winter.",
        origin_key=r"C:\Users\operator\memos\intertie-v1.md",
        publisher="Utility Ops",
        trust_class="primary",
        fetched_at="2026-12-01T10:00:00+00:00",
    )
    f1 = StudyFinding(
        lens="synopsis",
        axis="ops",
        kind="observations",
        title="Intertie capacity",
        finding_id="f-1",
        grounded_anchor_count=1,
        corpus_shas=[v1.sha256],
        anchors=["Intertie v1 can carry 30 ML/day during winter."],
    )
    f2 = StudyFinding(
        lens="mechanism",
        axis="ops",
        kind="observations",
        title="Filter backwash cadence",
        finding_id="f-2",
        grounded_anchor_count=1,
        corpus_shas=[v1.sha256],
        anchors=["Intertie v1"],
    )
    study = StudyResult(
        expert_name=expert_name,
        started_at="2026-12-02T10:00:00+00:00",
        outcomes=[LensOutcome(lens="synopsis", axis="ops", status="ok", findings=[f1, f2])],
    )
    fp = study_fingerprint(study)
    positions = [
        Position(
            question="Can the intertie cover 20 ML/day alone?",
            stance="Yes, at 30 ML/day capacity under winter rules.",
            reasoning="Measured flow exceeds 20 ML/day.",
            would_change_my_mind="A hydraulic test showing less than 20 ML/day.",
            unresolved_dissent="Pump station B maintenance may restrict winter flow.",
            supported_by=["f-1"],
            confidence="moderate",
            likelihood="likely",
        ),
        Position(
            question="What is the filter backwash interval?",
            stance="Every 28 hours under nominal turbidity.",
            reasoning="Operating log records 28-hour cycles.",
            would_change_my_mind="Raw turbidity exceeds 15 NTU for two consecutive shifts.",
            supported_by=["f-2"],
            confidence="high",
            likelihood="very likely",
        ),
        Position(
            question="What is the minimum chlorine residual?",
            stance="Maintain 0.8 mg/L at the clearwell outlet.",
            reasoning="Compliance target from manual.",
            would_change_my_mind="Updated regulator directive.",
            supported_by=["f-1"],
            confidence="high",
        ),
    ]
    brief = ExpertBrief(
        expert_name=expert_name,
        study_fingerprint=fp,
        orientation="Winter plant reliability and water-quality compliance.",
        positions=positions,
        state=SettledState(settled=["Meters calibrated"], live=["Winter intertie cap"], unknown=[]),
    )
    brief.freshness_receipt = build_freshness_receipt(
        brief,
        study=study,
        entries=list(corpus.entries.values()),
    ).to_dict()
    if supersede_v1:
        v2, _ = corpus.add(
            "Intertie correction: actual capacity is 12 ML/day.",
            origin_key="https://ops.example/intertie-correction",
            publisher="Utility Ops",
            trust_class="primary",
            fetched_at="2026-12-10T10:00:00+00:00",
        )
        corpus.supersede(v1.sha256, v2.sha256)
    return brief, study, corpus, v1.sha256


def test_positions_export_enforces_caps_hashes_redaction_and_replacement_flags(tmp_path: Path) -> None:
    brief, study, corpus, v1_sha = _make_fixture(tmp_path, supersede_v1=True)

    view = build_current_positions_view(
        expert_name="Water Ops",
        brief=brief,
        study=study,
        corpus=corpus,
        max_chars=4000,
        max_positions=2,
    )
    assert view.schema_version == CURRENT_POSITIONS_SCHEMA_VERSION
    assert view.char_count == len(view.markdown) <= 4000
    assert view.included_positions == 2
    assert view.total_positions == 3
    assert view.truncated is True
    assert view.omitted_positions == 1
    assert view.freshness_status == "stale_source_superseded"
    assert view.usable_for_current is False
    assert view.markdown.startswith(CURRENT_POSITIONS_MARKER)
    assert "derived_view: true" in view.markdown
    assert "authoritative: false" in view.markdown
    assert v1_sha[:12] in view.markdown
    assert "replaced ->" in view.markdown
    assert r"C:\Users\operator" not in view.markdown
    assert f"retained:{v1_sha[:12]}" in view.markdown

    tight = build_current_positions_view(
        expert_name="Water Ops",
        brief=brief,
        study=study,
        corpus=corpus,
        max_chars=600,
        max_positions=10,
    )
    assert len(tight.markdown) <= 600
    assert tight.char_count == len(tight.markdown)
    assert tight.truncated is True


def test_positions_export_validates_bounds_and_overwrite_policy(tmp_path: Path) -> None:
    brief, study, corpus, _ = _make_fixture(tmp_path)
    with pytest.raises(ValueError, match="max_chars"):
        build_current_positions_view(expert_name="Water Ops", brief=brief, max_chars=100)
    with pytest.raises(ValueError, match="max_positions"):
        build_current_positions_view(expert_name="Water Ops", brief=brief, max_positions=0)

    view = build_current_positions_view(expert_name="Water Ops", brief=brief, study=study, corpus=corpus)
    out = tmp_path / "positions.md"
    dry = write_current_positions_view(view, out, dry_run=True)
    assert dry["written"] is False and dry["dry_run"] is True and not out.exists()

    written = write_current_positions_view(view, out)
    assert written["written"] is True and out.is_file()
    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        write_current_positions_view(view, out)
    forced = write_current_positions_view(view, out, force=True)
    assert forced["written"] is True


def test_cli_and_mcp_export_positions(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path / "data"))
    store = ExpertStore()
    profile = ExpertProfile(name="Water Ops", description="Utility ops", vector_store_id="")
    store.save(profile)

    brief, study, corpus, v1_sha = _make_fixture(tmp_path / "seed")
    expert_dir = canonical_expert_dir(profile.name)
    noticed_path = part_in(expert_dir, "noticed")
    noticed_path.parent.mkdir(parents=True, exist_ok=True)
    noticed_path.write_text(json.dumps(study.to_dict()), encoding="utf-8")
    hold_path = part_in(expert_dir, "hold_current")
    hold_path.parent.mkdir(parents=True, exist_ok=True)
    hold_path.write_text(json.dumps(brief.to_dict()), encoding="utf-8")
    real_corpus = CorpusStore(profile.name)
    real_corpus.add(
        "Intertie v1 can carry 30 ML/day during winter.",
        origin_key="https://ops.example/v1",
        trust_class="primary",
        fetched_at="2026-12-01T10:00:00+00:00",
    )

    runner = CliRunner()
    stdout_res = runner.invoke(cli, ["expert", "export-positions", "Water Ops", "--max-positions", "2"])
    assert stdout_res.exit_code == 0, stdout_res.output
    assert CURRENT_POSITIONS_MARKER in stdout_res.output
    assert v1_sha[:12] in stdout_res.output

    out_file = tmp_path / "session-start.md"
    file_res = runner.invoke(
        cli,
        ["expert", "export-positions", "Water Ops", "--out", str(out_file), "--json"],
    )
    assert file_res.exit_code == 0, file_res.output
    file_payload = json.loads(file_res.output)
    assert file_payload["written"] is True and out_file.is_file()

    missing_res = runner.invoke(cli, ["expert", "export-positions", "Missing Expert"])
    assert missing_res.exit_code == 2

    mcp_res = asyncio.run(export_expert_positions(store, expert_name="Water Ops", max_chars=2500, max_positions=2))
    assert mcp_res["schema_version"] == CURRENT_POSITIONS_SCHEMA_VERSION
    assert mcp_res["cost_usd"] == 0.0
    assert mcp_res["writes_canonical_state"] is False
    assert mcp_res["included_positions"] == 2
    assert len(mcp_res["markdown"]) <= 2500

    bad_chars = asyncio.run(export_expert_positions(store, expert_name="Water Ops", max_chars=True))  # type: ignore[arg-type]
    assert bad_chars["category"] == "validation"
    absent = asyncio.run(export_expert_positions(store, expert_name="Missing Expert"))
    assert absent["error_code"] == "EXPERT_NOT_FOUND"

    # Security policy checks: blocked in READ_ONLY and expert-scoped
    ro = ToolAllowlist(mode=ResearchMode.READ_ONLY)
    assert not ro.is_allowed("deepr_export_expert_positions")
    std = ToolAllowlist(mode=ResearchMode.STANDARD)
    assert std.is_allowed("deepr_export_expert_positions")

    context = ScopedMCPKeyContext(key_id="water-only", mode=ResearchMode.STANDARD, expert_allowlist=("Water Ops",))
    allowed_decision = authorize_scoped_mcp_tool_call(
        context,
        "deepr_export_expert_positions",
        {"expert_name": "Water Ops", "_approved": True},
    )
    denied_decision = authorize_scoped_mcp_tool_call(
        context,
        "deepr_export_expert_positions",
        {"expert_name": "Other Expert", "_approved": True},
    )
    assert allowed_decision.allowed is True
    assert denied_decision.allowed is False
    assert denied_decision.error_code == "EXPERT_SCOPE_DENIED"
    assert estimate_scoped_mcp_tool_cost("deepr_export_expert_positions", {"expert_name": "Water Ops"}) == 0.0
