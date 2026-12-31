"""Offline synthetic tests for #475 formation preflight, typed failures, and pinned resume."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime

import pytest
from click.testing import CliRunner

from deepr.cli.main import cli
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.formation_diagnostics import (
    FormationCoverageRequirements,
    build_formation_status_receipt,
    preflight_formation,
)
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.profile import ExpertProfile, ExpertStore
from deepr.experts.study_checkpoint import identity, material_identity
from deepr.utils.atomic_io import atomic_write_json

_BODY = (
    "Synthetic scientific evidence text with enough sentences to pass readability validation and serve as a real "
    "source record inside a controlled formation fixture. "
) * 4


def _make_expert(tmp_path, monkeypatch, name: str) -> tuple[ExpertProfile, CorpusStore]:
    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(tmp_path / "experts"))
    store = ExpertStore()
    profile = ExpertProfile(name=name, vector_store_id="", domain="Testing", provider="local", model="qwen3.8:27b")
    store.save(profile)
    corpus = CorpusStore(name, storage_dir=canonical_expert_dir(name) / "corpus")
    return profile, corpus


class TestPreflightAndRequirements:
    def test_zero_eligible_sources_fails_closed(self, tmp_path, monkeypatch):
        _, corpus = _make_expert(tmp_path, monkeypatch, "Zero Sources")
        report = preflight_formation("Zero Sources", corpus)
        assert report["eligible_records"] == 0
        assert report["readable_records"] == 0
        assert report["requirements_met"] is False
        assert "zero_eligible_readable_sources" in report["refusal_reasons"]

    def test_one_source_eight_records_and_opt_in_cross_source_gate(self, tmp_path, monkeypatch):
        _, corpus = _make_expert(tmp_path, monkeypatch, "Narrow Origin")
        for idx in range(8):
            corpus.add(
                f"{_BODY} Record {idx} https://doi.org/10.1000/rec-{idx}",
                origin_key="url:single-publisher.example",
                title=f"Doc {idx}",
                url=f"https://single-publisher.example/{idx}",
                trust_class="tertiary",
            )
        default_preflight = preflight_formation("Narrow Origin", corpus)
        assert default_preflight["eligible_records"] == 8
        assert default_preflight["distinct_origins"] == 1
        assert default_preflight["requirements_met"] is True

        strict_preflight = preflight_formation(
            "Narrow Origin",
            corpus,
            max_corpus_chars=1000,
            requirements=FormationCoverageRequirements(min_sources=6, min_work_roots=6, require_cross_source=True),
        )
        assert strict_preflight["selected_records"] < 8
        assert strict_preflight["omitted_records"] > 0
        assert strict_preflight["requirements_met"] is False

    def test_work_root_gate_uses_complete_selected_readable_records(self, tmp_path, monkeypatch):
        name = "Selected Roots Expert"
        _, corpus = _make_expert(tmp_path, monkeypatch, name)
        first = _BODY + " first"
        second = _BODY + " δύναμις second"
        corpus.add(first, origin_key="url:a.example", title="First", url="https://doi.org/10.1000/first")
        corpus.add(second, origin_key="url:b.example", title="Second", url="https://doi.org/10.1000/second")
        req = FormationCoverageRequirements(min_work_roots=2)
        for cap, selected, partial in ((len(first), 1, 0), (len(first) + 1, 2, 1)):
            report = preflight_formation(name, corpus, max_corpus_chars=cap, requirements=req)
            assert report["distinct_work_roots_total"] == 2
            assert report["selected_records"] == selected
            assert report["complete_selected_readable_records"] == 1
            assert report["partial_selected_records"] == partial
            assert report["selected_work_roots_known"] == 1
            assert report["requirements_met"] is False
        report = preflight_formation(name, corpus, max_corpus_chars=len(first) + len(second), requirements=req)
        assert report["selected_work_roots_known"] == 2
        assert report["requirements_met"] is True

    def test_unknown_and_unreadable_records_do_not_establish_known_selected_roots(self, tmp_path, monkeypatch):
        name = "Unknown Roots Expert"
        _, corpus = _make_expert(tmp_path, monkeypatch, name)
        corpus.add(_BODY + " A", origin_key="url:a.example", title="Text A")
        corpus.add("%PDF-1.7\n1 0 obj\nendobj", origin_key="url:b.example", url="https://doi.org/10.1000/bad")
        report = preflight_formation(name, corpus, requirements=FormationCoverageRequirements(min_work_roots=1))
        assert report["selected_records"] == 2
        assert report["complete_selected_readable_records"] == 1
        assert report["selected_work_roots_unknown"] == 1
        assert report["selected_work_roots_known"] == 0
        assert report["requirements_met"] is False
        report = preflight_formation(name, corpus, requirements=FormationCoverageRequirements(min_sources=2))
        assert report["requirements_met"] is False

    def test_cli_rejects_two_available_roots_if_second_is_omitted(self, tmp_path, monkeypatch):
        name = "CLI Selected Roots"
        _, corpus = _make_expert(tmp_path, monkeypatch, name)
        first = _BODY * 30
        corpus.add(first, origin_key="url:a.example", url="https://doi.org/10.1000/a")
        corpus.add(_BODY, origin_key="url:b.example", url="https://doi.org/10.1000/b")
        result = CliRunner().invoke(
            cli,
            [
                "expert",
                "build",
                name,
                "--no-discovery",
                "--preflight",
                "--json",
                "--min-work-roots",
                "2",
                "--max-corpus-chars",
                str(len(first)),
            ],
        )
        assert result.exit_code != 0
        assert "complete_selected_known_work_roots (1) below min_work_roots (2)" in result.output


class TestSelectedEvidenceQualification:
    """#519: the opt-in work-root gate qualifies only what the reading plan reads completely."""

    _MIN_TWO = FormationCoverageRequirements(min_work_roots=2)

    def test_duplicate_editions_of_one_work_are_one_root(self, tmp_path, monkeypatch):
        name = "Duplicate Editions"
        _, corpus = _make_expert(tmp_path, monkeypatch, name)
        corpus.add(_BODY + " edition one", origin_key="url:a.example", url="https://doi.org/10.1000/same")
        corpus.add(_BODY + " edition two", origin_key="url:b.example", title="Reprint doi:10.1000/SAME")
        report = preflight_formation(name, corpus, requirements=self._MIN_TWO)
        assert report["complete_selected_readable_records"] == 2
        assert report["selected_work_roots_total"] == 1
        assert report["selected_work_roots_known"] == 1
        assert report["requirements_met"] is False
        assert "--min-work-roots" in report["next_action"]
        assert "unknown-identity" in report["next_action"]

    def test_unselected_second_work_and_unknown_root_do_not_pass(self, tmp_path, monkeypatch):
        name = "Unselected Roots"
        _, corpus = _make_expert(tmp_path, monkeypatch, name)
        first = _BODY + " first work"
        corpus.add(first, origin_key="url:a.example", url="https://doi.org/10.1000/one")
        corpus.add(_BODY + " untitled", origin_key="url:u.example", title="No identifier")
        corpus.add(_BODY + " second work", origin_key="url:b.example", url="https://doi.org/10.1000/two")
        report = preflight_formation(
            name, corpus, max_corpus_chars=len(first) + len(_BODY) + 9, requirements=self._MIN_TWO
        )
        assert report["eligible_records"] == 3
        assert report["distinct_work_roots_known"] == 2
        assert report["distinct_work_roots_unknown"] == 1
        assert report["selected_records"] == 2
        assert report["omitted_records"] == 1
        assert report["selected_work_roots_known"] == 1
        assert report["selected_work_roots_unknown"] == 1
        assert report["requirements_met"] is False
        assert "max_corpus_chars" in report["next_action"]
        assert report["max_corpus_chars"] == len(first) + len(_BODY) + 9
        assert report["planned_reading_chars"] == len(first) + len(_BODY) + 9
        assert report["available_reading_chars"] > report["planned_reading_chars"]

    def test_partial_final_source_is_selected_but_not_a_complete_root(self, tmp_path, monkeypatch):
        name = "Partial Final"
        _, corpus = _make_expert(tmp_path, monkeypatch, name)
        first = _BODY + " alpha"
        second = _BODY + " beta"
        corpus.add(first, origin_key="url:a.example", url="https://doi.org/10.1000/alpha")
        corpus.add(second, origin_key="url:b.example", url="https://doi.org/10.1000/beta")
        exact = len(first) + len(second)
        for cap, met, partial in ((exact - 1, False, 1), (exact, True, 0)):
            report = preflight_formation(name, corpus, max_corpus_chars=cap, requirements=self._MIN_TWO)
            assert report["selected_records"] == 2
            assert report["selected_readable_records"] == 2
            assert report["partial_selected_records"] == partial
            assert report["planned_reading_chars"] == cap
            assert report["requirements_met"] is met
            assert bool(report["next_action"]) is not met

    def test_corrupt_missing_and_superseded_sources_do_not_count(self, tmp_path, monkeypatch):
        name = "Damaged Sources"
        _, corpus = _make_expert(tmp_path, monkeypatch, name)
        corpus.add(_BODY + " good", origin_key="url:a.example", url="https://doi.org/10.1000/good")
        corrupt, _ = corpus.add(_BODY + " corrupt", origin_key="url:b.example", url="https://doi.org/10.1000/c")
        missing, _ = corpus.add(_BODY + " missing", origin_key="url:c.example", url="https://doi.org/10.1000/m")
        old, _ = corpus.add(_BODY + " old", origin_key="url:d.example", url="https://doi.org/10.1000/old")
        new, _ = corpus.add(_BODY + " new", origin_key="url:d.example", url="https://doi.org/10.1000/good")
        assert corpus.supersede(old.sha256, new.sha256)
        corpus._source_path(corrupt.sha256).write_text(_BODY + " tampered", encoding="utf-8")
        corpus._source_path(missing.sha256).unlink()
        report = preflight_formation(name, corpus, requirements=self._MIN_TWO)
        assert report["received_records"] == 5
        assert report["eligible_records"] == 4
        assert report["unreadable_records"] == 2
        assert report["selected_records"] == 2
        assert report["selected_work_roots_known"] == 1
        assert report["requirements_met"] is False
        assert "complete_selected_known_work_roots (1) below min_work_roots (2)" in report["refusal_reasons"]

    def test_unicode_and_crlf_boundary_counts_characters(self, tmp_path, monkeypatch):
        name = "Unicode CRLF"
        _, corpus = _make_expert(tmp_path, monkeypatch, name)
        first = (_BODY + " δύναμις 漢字").replace(". ", ".\r\n")
        second = _BODY + " second édition"
        corpus.add(first, origin_key="url:a.example", url="https://doi.org/10.1000/uni")
        corpus.add(second, origin_key="url:b.example", url="https://doi.org/10.1000/crlf")
        normalized_first = first.replace("\r\n", "\n")
        exact = len(normalized_first) + len(second)
        report = preflight_formation(name, corpus, max_corpus_chars=exact, requirements=self._MIN_TWO)
        assert report["planned_reading_chars"] == exact
        assert report["selected_bytes"] > exact
        assert report["selected_work_roots_known"] == 2
        assert report["requirements_met"] is True
        assert report["next_action"] == ""
        short = preflight_formation(name, corpus, max_corpus_chars=exact - 1, requirements=self._MIN_TWO)
        assert short["partial_selected_records"] == 1
        assert short["requirements_met"] is False

    def test_opt_out_is_unchanged_and_request_is_not_widened(self, tmp_path, monkeypatch):
        name = "Opt Out"
        _, corpus = _make_expert(tmp_path, monkeypatch, name)
        first = _BODY * 3
        corpus.add(first, origin_key="url:a.example", url="https://doi.org/10.1000/a")
        corpus.add(_BODY, origin_key="url:b.example")
        report = preflight_formation(name, corpus, max_corpus_chars=len(first))
        assert report["requirements_met"] is True
        assert report["refusal_reasons"] == []
        assert report["next_action"] == ""
        assert report["selected_records"] == 1
        assert report["max_corpus_chars"] == len(first)
        assert report["planned_reading_chars"] == len(first)
        assert report["distinct_work_roots_total"] == 2
        default = preflight_formation(name, corpus)
        assert default["max_corpus_chars"] == 120_000
        assert default["selected_records"] == 2


class TestTypedFailuresAndPinnedResume:
    def test_21_of_21_chunks_plus_insufficient_brief_preserves_prior_brief(self, tmp_path, monkeypatch):
        name = "Brief Fail Expert"
        _, corpus = _make_expert(tmp_path, monkeypatch, name)
        corpus.add(_BODY + " alpha", origin_key="url:a.example", title="A", trust_class="tertiary")
        exp_dir = canonical_expert_dir(name)
        prior_brief = {
            "orientation": "Existing brief",
            "positions": [{"question": "Q", "stance": "S", "supported_by": ["f1"]}],
        }
        atomic_write_json(exp_dir / "hold/current.json", prior_brief)

        op_id = uuid.uuid4().hex
        run_dir = exp_dir / "formation/runs" / op_id
        atomic_write_json(
            exp_dir / "formation/current.json",
            {
                "schema_version": "deepr-formation-v1",
                "operation_id": op_id,
                "expert": name,
                "model": "qwen3.8:27b",
                "model_contract": {"digest": "a" * 64},
                "status": "incomplete",
                "stage": "perspective",
                "progress": "Formation brief did not produce its required evidence",
                "updated_at": datetime.now(UTC).isoformat(),
                "model_calls": 22,
                "limitations": [],
            },
        )
        atomic_write_json(run_dir / "study.json", {"totals": {"findings": 10, "grounded_findings": 8}})

        receipt = build_formation_status_receipt(name, directory=exp_dir)
        assert receipt["failure_category"] == "brief_evidence_requirement"
        assert receipt["prior_brief_intact"] is True
        assert "positions citing grounded study findings" in receipt["missing_requirements"]
        assert receipt["coverage"]["zero_cross_source_note"]

    def test_11_of_12_chunks_identifies_missing_chunk_and_blocks_disguised_corpus_change(self, tmp_path, monkeypatch):
        name = "Partial Study Expert"
        _, corpus = _make_expert(tmp_path, monkeypatch, name)
        corpus.add(_BODY + " one", origin_key="url:one.example", title="One", trust_class="tertiary")
        exp_dir = canonical_expert_dir(name)
        op_id = uuid.uuid4().hex
        run_dir = exp_dir / "formation/runs" / op_id
        material = material_identity(corpus.load_study_material(max_chars=120_000, packing="append_stable"))
        prompts = {f"chunk-{idx:02d}": "b" * 64 for idx in range(12)}
        atomic_write_json(
            run_dir / "study-chunks/manifest.json",
            {
                "schema_version": "deepr-study-chunks-v1",
                "contract": {"material": material, "chunk_chars": 14_000},
                "contract_id": identity({"material": material, "chunk_chars": 14_000}),
                "prompts": prompts,
            },
        )
        for idx in range(11):
            atomic_write_json(run_dir / f"study-chunks/chunk-{idx:02d}.json", {"chunk_id": f"chunk-{idx:02d}"})
        atomic_write_json(
            exp_dir / "formation/current.json",
            {
                "schema_version": "deepr-formation-v1",
                "operation_id": op_id,
                "expert": name,
                "model": "qwen3.8:27b",
                "model_contract": {"digest": "c" * 64},
                "status": "incomplete",
                "stage": "study",
                "progress": "Study incomplete after chunk 11",
                "updated_at": datetime.now(UTC).isoformat(),
                "model_calls": 11,
                "limitations": [],
            },
        )

        receipt = build_formation_status_receipt(name, directory=exp_dir, model="qwen3.8:27b")
        assert receipt["failure_category"] == "incomplete_lens"
        assert receipt["failed_chunks"] == ["chunk-11"]
        assert receipt["resume_plan"]["eligible"] is True
        assert receipt["resume_plan"]["reusable_chunks"] == 11
        assert receipt["resume_plan"]["missing_chunks"] == ["chunk-11"]

        # Mutate corpus -> disguised resume MUST fail closed!
        corpus.add(_BODY + " new source added", origin_key="url:two.example", title="Two", trust_class="tertiary")
        changed_receipt = build_formation_status_receipt(name, directory=exp_dir, model="qwen3.8:27b")
        assert changed_receipt["resume_plan"]["eligible"] is False
        assert changed_receipt["resume_plan"]["corpus_pin_matches"] is False

    def test_cli_status_and_preflight_agree_with_zero_network(self, tmp_path, monkeypatch):
        name = "CLI Parity Expert"
        _, corpus = _make_expert(tmp_path, monkeypatch, name)
        corpus.add(_BODY + " parity", origin_key="url:p.example", title="Parity", trust_class="tertiary")

        runner = CliRunner()
        res_preflight = runner.invoke(cli, ["expert", "build", name, "--preflight", "--json"])
        assert res_preflight.exit_code == 0, res_preflight.output
        preflight_payload = json.loads(res_preflight.output)
        assert preflight_payload["cost_usd"] == 0.0
        assert preflight_payload["eligible_records"] == 1

        res_status = runner.invoke(cli, ["expert", "status", name, "--json"])
        assert res_status.exit_code == 0, res_status.output
        status_payload = json.loads(res_status.output)
        assert status_payload["formation_diagnostics"]["preflight"]["eligible_records"] == 1


def test_formation_retry_preserves_coverage_gates(tmp_path, monkeypatch):
    from importlib import import_module
    from unittest.mock import AsyncMock

    import click

    command = import_module("deepr.cli.commands.semantic.expert_build")
    profile, _ = _make_expert(tmp_path, monkeypatch, "Bounded retry")
    requirements = FormationCoverageRequirements(min_sources=7, min_work_roots=3, require_cross_source=True)
    monkeypatch.setattr(command, "build_study_backend", lambda **kwargs: object())
    monkeypatch.setattr(
        command, "form_expert", AsyncMock(return_value={"status": "incomplete", "progress": "More evidence required"})
    )
    with pytest.raises(click.ClickException) as error:
        command.build_local_expert(profile, discover=False, requirements=requirements)
    hint = str(error.value).split("Resume with: ")[1]
    for option in ("--no-discovery", "--min-sources 7", "--min-work-roots 3", "--require-cross-source"):
        assert option in hint
