"""Tests for S3 review-gated procedural playbooks across store, linter, wiki, CLI, and Web v2."""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path

import pytest
from click.testing import CliRunner
from flask import Flask

from deepr.cli.commands.semantic.experts import expert as expert_cli
from deepr.experts.brief_contracts import ExpertBrief, Position
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.knowledge_linter import lint_expert_directory
from deepr.experts.knowledge_wiki import build_knowledge_view, write_knowledge_view
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.playbooks import (
    PLAYBOOK_KIND,
    PLAYBOOK_SCHEMA_VERSION,
    STATUS_DEPRECATED,
    STATUS_DRAFT,
    STATUS_REVIEWED,
    PlaybookError,
    PlaybookStore,
    PlaybookUnreadableError,
    load_playbooks,
    playbooks_path,
)
from deepr.experts.profile import ExpertProfile, ExpertStore
from deepr.experts.study_contracts import LensOutcome, StudyFinding, StudyResult
from deepr.web.expert_v2_api import register_expert_v2_api


def test_playbook_store_enforces_review_gated_lifecycle_and_contract(tmp_path: Path) -> None:
    store = PlaybookStore("Packaging", directory=tmp_path)
    assert store.list_all() == []

    draft = store.propose(
        title="Verify pinned PyPI wheel",
        applicability="When reviewing a lockfile entry for a target Python interpreter",
        required_inputs=["lockfile excerpt", "target interpreter version"],
        steps=[
            "Inspect pinned package name, version, and SHA-256 digest in lockfile.",
            "Query PyPI release and PEP 691 simple index metadata for yanked status and Requires-Python.",
            "Compare wheel digest against PyPI metadata and list unchecked runtime items.",
        ],
        counterexamples=["Private internal wheels not published on PyPI"],
        source_refs=["a" * 64],
        note="Initial draft from packaging audit",
    )
    assert draft.status == STATUS_DRAFT
    assert len(draft.revision_history) == 1
    assert draft.revision_history[0].event_type == "proposed"

    # Duplicate title + applicability refused
    with pytest.raises(PlaybookError, match="already exists"):
        store.propose(
            title="  verify   pinned pypi wheel ",
            applicability="when reviewing a lockfile entry for a target python interpreter",
            steps=["Step one", "Step two"],
        )

    # Fewer than 2 steps refused
    with pytest.raises(PlaybookError, match="between 2 and 12"):
        store.propose(title="Too short", applicability="Any case", steps=["Only one step"])

    # Approve transitions draft -> reviewed
    reviewed = store.approve(draft.playbook_id, review_note="Checked against Collection 007 rubric.")
    assert reviewed.status == STATUS_REVIEWED
    assert reviewed.review_note == "Checked against Collection 007 rubric."
    assert len(reviewed.revision_history) == 2
    assert reviewed.revision_history[-1].event_type == "approved"

    # Re-approving a reviewed playbook is refused
    with pytest.raises(PlaybookError, match="Only draft playbooks"):
        store.approve(draft.playbook_id)

    # Status filtering works
    assert [pb.playbook_id for pb in store.list_all(status=STATUS_REVIEWED)] == [draft.playbook_id]
    assert store.list_all(status=STATUS_DRAFT) == []

    # Deprecate requires non-empty reason and preserves history
    with pytest.raises(PlaybookError, match="reason"):
        store.deprecate(draft.playbook_id, reason="   ")
    deprecated = store.deprecate(draft.playbook_id, reason="Superseded by PEP 751 pylock workflow.")
    assert deprecated.status == STATUS_DEPRECATED
    assert deprecated.deprecation_reason == "Superseded by PEP 751 pylock workflow."
    assert len(deprecated.revision_history) == 3
    assert [e.event_type for e in deprecated.revision_history] == ["proposed", "approved", "deprecated"]

    # Double deprecation refused
    with pytest.raises(PlaybookError, match="already deprecated"):
        store.deprecate(draft.playbook_id, reason="Duplicate")

    # Serialized on-disk payload preserves non-executable review-gated contract
    raw = json.loads(playbooks_path("Packaging", directory=tmp_path).read_text(encoding="utf-8"))
    assert raw["schema_version"] == PLAYBOOK_SCHEMA_VERSION
    assert raw["kind"] == PLAYBOOK_KIND
    assert raw["contract"] == {
        "executes_code": False,
        "self_modifying": False,
        "review_gated": True,
        "cost_usd": 0.0,
    }
    assert raw["counts"] == {"draft": 0, "reviewed": 0, "deprecated": 1}


def test_corrupt_playbooks_file_raises_and_surfaces_in_linter(tmp_path: Path) -> None:
    path = playbooks_path("Broken", directory=tmp_path)
    path.write_text("{not valid json", encoding="utf-8")

    with pytest.raises(PlaybookUnreadableError):
        load_playbooks("Broken", directory=tmp_path)

    report = lint_expert_directory("Broken", directory=tmp_path)
    assert report.ok is False
    codes = {f.code for f in report.findings}
    assert "playbook_store_unreadable" in codes


def test_knowledge_linter_checks_playbook_sources_and_counterexamples(tmp_path: Path) -> None:
    corpus = CorpusStore("Audit", storage_dir=tmp_path / "corpus")
    old_entry, _ = corpus.add("Old spec", origin_key="spec.example", title="Spec v1", fetched_at="2026-01-01T00:00:00Z")
    new_entry, _ = corpus.add("New spec", origin_key="spec.example", title="Spec v2", fetched_at="2026-02-01T00:00:00Z")
    corpus.entries[old_entry.sha256].superseded_by = new_entry.sha256
    corpus._save()

    store = PlaybookStore("Audit", directory=tmp_path)
    pb1 = store.propose(
        title="Check spec migration",
        applicability="Migrating from v1 to v2",
        steps=["Read old spec", "Compare new spec"],
        source_refs=[old_entry.sha256, "f" * 64],
    )
    store.approve(pb1.playbook_id, review_note="Approved without counterexamples")

    # Deprecated playbooks do not trigger active source/counterexample noise
    pb2 = store.propose(
        title="Legacy procedure",
        applicability="Old system",
        steps=["Step A", "Step B"],
        source_refs=["e" * 64],
    )
    store.deprecate(pb2.playbook_id, reason="Retired")

    report = lint_expert_directory("Audit", directory=tmp_path)
    by_code = {f.code: f for f in report.findings}
    assert "playbook_missing_corpus_source" in by_code
    assert "playbook_superseded_source" in by_code
    assert "reviewed_playbook_missing_counterexamples" in by_code
    assert all(f.target_id != pb2.playbook_id for f in report.findings)
    assert report.summary["playbooks"] == 2


def test_knowledge_wiki_preserves_identity_without_playbooks_and_renders_when_present(tmp_path: Path) -> None:
    corpus = CorpusStore("Runtime", storage_dir=tmp_path / "corpus")
    entry, _ = corpus.add(
        "Always check lockfile SHA256.",
        origin_key="docs.example",
        title="Lockfile guide",
        url="https://docs.example/lockfile",
        fetched_at="2026-09-20T12:00:00Z",
    )
    finding = StudyFinding(
        lens="mechanism",
        axis="interrogation",
        kind="concepts",
        title="Lockfile verification",
        finding_id="f-lock",
        payload={"mechanism": "Hashes bind artifact bytes."},
        corpus_shas=[entry.sha256],
        grounded_anchor_count=1,
        ungrounded_anchor_count=0,
    )
    study = StudyResult(
        expert_name="Runtime",
        started_at="2026-09-20T13:00:00Z",
        outcomes=[LensOutcome(lens="mechanism", axis="interrogation", status="ok", findings=[finding])],
    )
    brief = ExpertBrief(
        expert_name="Runtime",
        orientation="Verify digests before install.",
        positions=[
            Position(
                question="Should lockfile hashes be checked?",
                stance="Yes.",
                reasoning="Prevents supply chain drift.",
                would_change_my_mind="None.",
                supported_by=[finding.finding_id],
            )
        ],
    )

    id_none, pages_none = build_knowledge_view(study=study, brief=brief, entries=[entry], history={"revisions": []})
    id_empty, pages_empty = build_knowledge_view(
        study=study, brief=brief, entries=[entry], history={"revisions": []}, playbooks=[]
    )
    assert id_none == id_empty
    assert pages_none == pages_empty
    assert "## Procedural playbooks" not in pages_none["index.md"]

    store = PlaybookStore("Runtime", directory=tmp_path)
    pb = store.propose(
        title="Lockfile audit",
        applicability="Before every release cut",
        required_inputs=["uv.lock"],
        steps=["Read uv.lock", "Verify hashes against PyPI"],
        counterexamples=["Local editable path installs"],
        source_refs=[entry.sha256, "episode:ep_001"],
    )
    reviewed = store.approve(pb.playbook_id, review_note="Verified")

    id_with, pages_with = build_knowledge_view(
        study=study,
        brief=brief,
        entries=[entry],
        history={"revisions": []},
        playbooks=[reviewed.to_dict()],
    )
    assert id_with != id_none
    assert "## Procedural playbooks" in pages_with["index.md"]
    assert "Lockfile audit" in pages_with["index.md"]

    index_path = write_knowledge_view(
        tmp_path,
        study=study,
        brief=brief,
        entries=[entry],
        history={"revisions": []},
        playbooks=[reviewed.to_dict()],
    )
    for relative, content in pages_with.items():
        if relative.endswith(".md"):
            for link in re.findall(r"\]\(([^)]+)\)", content):
                if not link.startswith("<https:"):
                    assert (index_path.parent / relative).parent.joinpath(link).resolve().is_file(), link


def test_cli_and_web_v2_playbooks_flow(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(tmp_path / "data" / "experts"))

    expert_store = ExpertStore()
    profile = ExpertProfile(name="Playbook Expert", description="Testing S3 playbooks", vector_store_id="")
    expert_store.save(profile)
    canonical_expert_dir(profile.name).mkdir(parents=True, exist_ok=True)

    app = Flask(__name__)
    register_expert_v2_api(app, lambda n: (n, None), logging.getLogger("test"))
    client = app.test_client()

    # Absent playbooks.json -> 404 on Web v2
    resp_404 = client.get("/api/experts/Playbook%20Expert/playbooks")
    assert resp_404.status_code == 404

    runner = CliRunner()
    res_propose = runner.invoke(
        expert_cli,
        [
            "playbooks",
            "propose",
            profile.name,
            "--title",
            "Audit wheel metadata",
            "--applicability",
            "Python 3.15 upgrades",
            "--step",
            "Inspect Requires-Python",
            "--step",
            "Check yanked flag",
            "--counterexample",
            "Source-only internal packages",
            "--json",
        ],
    )
    assert res_propose.exit_code == 0, res_propose.output
    draft = json.loads(res_propose.output)
    assert draft["status"] == STATUS_DRAFT
    pid = draft["playbook_id"]

    # Approve without --yes must fail closed
    res_no_yes = runner.invoke(expert_cli, ["playbooks", "approve", profile.name, pid])
    assert res_no_yes.exit_code != 0
    assert "--yes" in res_no_yes.output

    # Approve with --yes succeeds
    res_approve = runner.invoke(
        expert_cli,
        ["playbooks", "approve", profile.name, pid, "--note", "Reviewed by maintainer", "--yes", "--json"],
    )
    assert res_approve.exit_code == 0, res_approve.output
    assert json.loads(res_approve.output)["status"] == STATUS_REVIEWED

    # Web v2 returns 200 with full contract + supports status filter + rejects invalid status
    resp_200 = client.get("/api/experts/Playbook%20Expert/playbooks?status=reviewed")
    assert resp_200.status_code == 200
    body = resp_200.get_json()
    assert body["contract"]["executes_code"] is False
    assert body["contract"]["review_gated"] is True
    assert len(body["playbooks"]) == 1
    assert body["playbooks"][0]["playbook_id"] == pid

    resp_bad = client.get("/api/experts/Playbook%20Expert/playbooks?status=bogus")
    assert resp_bad.status_code == 400

    # Deprecate requires --yes
    res_dep_no = runner.invoke(expert_cli, ["playbooks", "deprecate", profile.name, pid, "--reason", "Old"])
    assert res_dep_no.exit_code != 0

    res_dep = runner.invoke(
        expert_cli,
        ["playbooks", "deprecate", profile.name, pid, "--reason", "Replaced", "--yes", "--json"],
    )
    assert res_dep.exit_code == 0, res_dep.output
    assert json.loads(res_dep.output)["status"] == STATUS_DEPRECATED

    # List CLI shows deprecated item cleanly
    res_list = runner.invoke(expert_cli, ["playbooks", "list", profile.name, "--status", "deprecated", "--json"])
    assert res_list.exit_code == 0, res_list.output
    listed = json.loads(res_list.output)
    assert listed["counts"]["deprecated"] == 1
