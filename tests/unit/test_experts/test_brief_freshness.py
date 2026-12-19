"""Unit tests and 3-arm deterministic evaluation for brief freshness guards (#398)."""

from __future__ import annotations

import json

from click.testing import CliRunner

from deepr.cli.main import cli
from deepr.evals.brief_freshness_eval import build_freshness_fixture, run_three_arm_freshness_eval
from deepr.experts.beliefs import Belief, BeliefStore
from deepr.experts.brief import assemble_brief
from deepr.experts.brief_contracts import ExpertBrief
from deepr.experts.brief_freshness import (
    BRIEF_FRESHNESS_SCHEMA_VERSION,
    BriefScope,
    build_freshness_receipt,
    evaluate_brief_freshness,
)
from deepr.experts.briefed_perspective import build_briefed_perspective
from deepr.experts.consult_support import study_fingerprint
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.council import ExpertPerspective
from deepr.experts.knowledge_linter import lint_expert_state
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.profile import ExpertProfile, ExpertStore


def test_three_arm_deterministic_freshness_eval_distinguishes_all_arms(tmp_path):
    report = run_three_arm_freshness_eval(tmp_path)
    assert report["cost_usd"] == 0.0
    assert report["model_calls"] == 0

    blind = report["arms"]["cached_blind"]
    guarded = report["arms"]["guarded_reuse"]
    rebuild = report["arms"]["always_rebuild"]

    # 1. cached_blind fails on correction, withdrawal, and in-scope addition (3 stale shortcuts)
    assert blind["evidence_correct"] == 3
    assert blind["stale_shortcuts"] == 3
    assert blind["brief_syntheses"] == 0

    # 2. guarded_reuse delivers exact evidence on all 6 scenarios with zero false staleness,
    #    zero stale shortcuts, 100% historical isolation, and zero needless regenerations
    assert guarded["evidence_correct"] == 6
    assert guarded["historical_isolation_ok"] == 1
    assert guarded["false_staleness"] == 0
    assert guarded["stale_shortcuts"] == 0
    assert guarded["needless_regenerations"] == 0
    assert guarded["brief_syntheses"] == 0
    assert guarded["source_fallbacks"] == 3

    # 3. always_rebuild delivers exact evidence on all 6 scenarios but pays 3 needless regenerations
    assert rebuild["evidence_correct"] == 6
    assert rebuild["historical_isolation_ok"] == 1
    assert rebuild["needless_regenerations"] == 3
    assert rebuild["brief_syntheses"] == 6

    statuses = {row["scenario_id"]: row["guard_status"] for row in report["scenarios"]}
    assert statuses["unchanged_fresh"] == "fresh"
    assert statuses["unrelated_out_of_scope_doc"] == "fresh"
    assert statuses["correction_reversing_windows_only"] == "stale_source_superseded"
    assert statuses["withdrawn_source"] == "stale_source_withdrawn"
    assert statuses["in_scope_new_addition"] == "stale_in_scope_addition"
    assert statuses["historical_as_of_before_correction"] == "historical_valid"


def test_postdated_cutoff_and_missing_receipt_and_belief_revision_fail_closed(tmp_path):
    fx = build_freshness_fixture(tmp_path)
    brief = fx["brief_v1"]
    study = fx["study_v1"]
    v1_entry = fx["entries"]["v1_manual"]

    # Brief generated 2026-01-16 cannot answer an earlier 2026-01-01 as-of query
    earlier = evaluate_brief_freshness(brief, study=study, entries=[v1_entry], as_of="2026-01-01T00:00:00+00:00")
    assert earlier.status == "brief_postdates_cutoff"
    assert earlier.usable_for_as_of is False
    assert earlier.fallback_to_sources is True

    # Legacy brief with no receipt fails closed
    legacy = ExpertBrief(expert_name="Legacy")
    verdict_legacy = evaluate_brief_freshness(legacy, entries=[v1_entry])
    assert verdict_legacy.status == "unbound_missing_receipt"
    assert verdict_legacy.usable_for_current is False
    assert verdict_legacy.fallback_to_sources is True

    # Belief revision invalidates brief for current retrieval while historical cutoff before revision stays valid
    bstore = BeliefStore("Tern Beliefs", storage_dir=tmp_path / "beliefs")
    belief = Belief(
        id="b1",
        claim="Windows agents enable idempotency keys by default.",
        confidence=0.85,
        evidence_refs=[v1_entry.sha256],
    )
    bstore.add_belief(belief, change_reason="initial v2 manual")
    # Pin event timestamp to 2026-01-15 so historical cutoff 2026-02-01 isolates the later April revision
    lines = bstore.events_path.read_text(encoding="utf-8").splitlines()
    ev0 = json.loads(lines[0])
    ev0["timestamp"] = "2026-01-15T12:00:00+00:00"
    bstore.events_path.write_text(json.dumps(ev0) + "\n", encoding="utf-8")

    brief.freshness_receipt = build_freshness_receipt(
        brief,
        study=study,
        entries=[v1_entry],
        belief_store=bstore,
        scope=BriefScope(mode="explicit_origins_and_kinds", origins=("docs.tern.example",)),
        generated_at="2026-01-16T00:00:00+00:00",
    ).to_dict()
    assert evaluate_brief_freshness(brief, study=study, entries=[v1_entry], belief_store=bstore).status == "fresh"

    bstore.revise_belief(
        "b1",
        new_claim="Windows agents disable idempotency keys by default in v3.",
        new_confidence=0.9,
        reason="v3 release note correction",
    )
    all_lines = bstore.events_path.read_text(encoding="utf-8").splitlines()
    ev1 = json.loads(all_lines[-1])
    ev1["timestamp"] = "2026-04-10T12:00:00+00:00"
    all_lines[-1] = json.dumps(ev1)
    bstore.events_path.write_text("\n".join(all_lines) + "\n", encoding="utf-8")

    stale = evaluate_brief_freshness(brief, study=study, entries=[v1_entry], belief_store=bstore)
    assert stale.status == "stale_belief_revised"
    assert stale.usable_for_current is False
    assert stale.historical_only is True
    assert stale.revised_beliefs == ("b1",)

    hist = evaluate_brief_freshness(
        brief,
        study=study,
        entries=[v1_entry],
        belief_store=bstore,
        as_of="2026-02-01T00:00:00+00:00",
    )
    assert hist.status == "historical_valid"
    assert hist.usable_for_as_of is True
    assert hist.post_cutoff_changes_isolated >= 1


def test_assemble_brief_records_freshness_receipt_and_linter_detects_staleness(tmp_path):
    fx = build_freshness_fixture(tmp_path)
    corpus = CorpusStore("Tern Assemble", storage_dir=tmp_path / "assemble_corpus")
    v1, _ = corpus.add(
        "Tern v2 manual: retries safe by default on Windows.",
        origin_key="https://docs.tern.example/manual-v2",
        fetched_at="2026-01-15T10:00:00+00:00",
    )
    study = fx["study_v1"]
    study.findings[0].corpus_shas = [v1.sha256]

    parsed = {
        "orientation": "Tern v2 enables Windows idempotency keys by default.",
        "positions": [
            {
                "question": "Are retries safe on Windows?",
                "stance": "Yes in v2.",
                "reasoning": "From manual.",
                "would_change_my_mind": "A release note changing Windows default.",
                "supported_by": ["f-v1"],
                "confidence": "high",
            }
        ],
    }
    brief = assemble_brief(parsed, expert_name="Tern Assemble", result=study, corpus=corpus)
    assert brief.freshness_receipt["schema_version"] == BRIEF_FRESHNESS_SCHEMA_VERSION
    assert v1.sha256 in brief.freshness_receipt["cited_source_shas"]

    # Round-trip preserves freshness_receipt
    restored = ExpertBrief.from_dict(brief.to_dict())
    assert restored.freshness_receipt == brief.freshness_receipt

    # Lint passes clean while fresh
    clean_lint = lint_expert_state(
        expert_name="Tern Assemble",
        corpus_entries=corpus.entries,
        corpus_dir=tmp_path / "assemble_corpus",
        study=study,
        brief=brief,
    )
    assert not any(f.code == "stale_brief_evidence" for f in clean_lint.findings)

    # Superseding v1 with v3 triggers stale_brief_evidence warning in knowledge linter
    v3, _ = corpus.add(
        "Tern v3 release note: Windows idempotency keys OFF by default.",
        origin_key="https://docs.tern.example/release-v3",
        fetched_at="2026-04-10T12:00:00+00:00",
    )
    corpus.supersede(v1.sha256, v3.sha256)
    stale_lint = lint_expert_state(
        expert_name="Tern Assemble",
        corpus_entries=corpus.entries,
        corpus_dir=tmp_path / "assemble_corpus",
        study=study,
        brief=brief,
    )
    stale_findings = [f for f in stale_lint.findings if f.code == "stale_brief_evidence"]
    assert len(stale_findings) == 1
    assert stale_findings[0].severity == "warning"
    assert stale_findings[0].details["status"] == "stale_source_superseded"


def test_briefed_perspective_and_cli_surface_stale_fallback(tmp_path, monkeypatch):
    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(tmp_path / "experts"))
    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("DEEPR_REPORTS_PATH", str(tmp_path / "reports"))
    store = ExpertStore(str(tmp_path / "experts"))
    store.save(ExpertProfile(name="Tern Guard", description="Synthetic ops", vector_store_id="local"))

    edir = canonical_expert_dir("Tern Guard")
    corpus = CorpusStore("Tern Guard", storage_dir=edir / "corpus")
    v1, _ = corpus.add(
        "Tern v2 manual: Windows retries safe by default.",
        origin_key="https://docs.tern.example/manual-v2",
        fetched_at="2026-01-15T10:00:00+00:00",
    )
    fx = build_freshness_fixture(tmp_path / "fx_tmp")
    study = fx["study_v1"]
    study.expert_name = "Tern Guard"
    study.findings[0].corpus_shas = [v1.sha256]
    brief = fx["brief_v1"]
    brief.expert_name = "Tern Guard"
    brief.study_fingerprint = study_fingerprint(study)
    brief.freshness_receipt = build_freshness_receipt(
        brief,
        study=study,
        entries=[v1],
        scope=BriefScope(mode="explicit_origins_and_kinds", origins=("docs.tern.example",)),
        generated_at="2026-01-16T00:00:00+00:00",
    ).to_dict()

    (edir / "hold").mkdir(parents=True, exist_ok=True)
    (edir / "noticed").mkdir(parents=True, exist_ok=True)
    (edir / "hold/current.json").write_text(json.dumps(brief.to_dict()), encoding="utf-8")
    (edir / "noticed/current.json").write_text(json.dumps(study.to_dict()), encoding="utf-8")

    # Supersede v1 with v3 correction
    v3, _ = corpus.add(
        "Tern v3 release note: Windows idempotency keys OFF by default.",
        origin_key="https://docs.tern.example/release-v3",
        fetched_at="2026-04-10T12:00:00+00:00",
    )
    corpus.supersede(v1.sha256, v3.sha256)

    perspective = build_briefed_perspective(
        "Are retries safe on Windows?",
        "Tern Guard",
        "Synthetic ops",
        ExpertPerspective,
    )
    assert perspective is not None
    assert perspective.context["freshness"]["status"] == "stale_source_superseded"
    block_keys = [b.key for b in perspective.synthesis_blocks]
    assert "freshness:notice" in block_keys
    assert f"freshness_fallback:{v3.sha256[:12]}" in block_keys

    # CLI check for current vs historical as-of
    runner = CliRunner()
    res_cur = runner.invoke(cli, ["expert", "brief-freshness", "Tern Guard", "--json"])
    assert res_cur.exit_code == 0, res_cur.output
    cur_payload = json.loads(res_cur.output)
    assert cur_payload["status"] == "stale_source_superseded"
    assert cur_payload["usable_for_current"] is False
    assert cur_payload["fallback_to_sources"] is True

    res_hist = runner.invoke(
        cli,
        ["expert", "brief-freshness", "Tern Guard", "--as-of", "2026-02-01T00:00:00+00:00", "--json"],
    )
    assert res_hist.exit_code == 0, res_hist.output
    hist_payload = json.loads(res_hist.output)
    assert hist_payload["status"] == "historical_valid"
    assert hist_payload["usable_for_as_of"] is True
    assert hist_payload["post_cutoff_changes_isolated"] >= 1


def test_a_brief_without_a_receipt_gets_the_guard_and_current_sources(tmp_path):
    from deepr.experts.briefed_perspective import _freshness_fallback_blocks

    corpus = CorpusStore("Tern Guard", storage_dir=tmp_path / "corpus")
    old, _ = corpus.add("Tern v1: idempotency keys ON by default.", origin_key="docs.tern.example")
    new, _ = corpus.add("Tern v3: idempotency keys OFF by default.", origin_key="docs.tern.example")
    assert corpus.supersede(old.sha256, new.sha256)
    brief = ExpertBrief(expert_name="Tern Guard", orientation="Retries.")
    assert not brief.freshness_receipt

    verdict, blocks = _freshness_fallback_blocks(brief, None, corpus, "Are idempotency keys on by default?")

    assert verdict is not None and verdict["status"] == "unbound_missing_receipt"
    keys = [block.key for block in blocks]
    assert keys[0] == "freshness:notice"
    assert keys[1:] == [f"freshness_fallback:{new.sha256[:12]}"]
    assert "OFF by default" in blocks[1].text and "ON by default" not in blocks[1].text


def test_the_guard_needs_a_brief_and_a_corpus(tmp_path):
    from deepr.experts.briefed_perspective import _freshness_fallback_blocks

    corpus = CorpusStore("Tern Guard", storage_dir=tmp_path / "corpus")
    assert _freshness_fallback_blocks(None, None, corpus, "q") == (None, [])
    assert _freshness_fallback_blocks(ExpertBrief(expert_name="Tern Guard", orientation="x"), None, None, "q") == (
        None,
        [],
    )
