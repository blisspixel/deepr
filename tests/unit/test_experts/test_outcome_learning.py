"""Offline $0 unit tests for closed outcome-grounded learning reflection and staging."""

from __future__ import annotations

import json
from pathlib import Path

from click.testing import CliRunner

from deepr.cli.main import cli
from deepr.experts.beliefs import Belief, BeliefStore
from deepr.experts.expert_profile_card import ExpertProfile
from deepr.experts.outcome_learning import (
    OUTCOME_REFLECTION_SCHEMA_VERSION,
    OUTCOME_STAGE_SCHEMA_VERSION,
    build_outcome_reflection,
    stage_outcome_playbook_drafts,
)
from deepr.experts.outcomes import ExpertOutcomeDraft, ExpertOutcomeStore
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.playbooks import STATUS_DRAFT, PlaybookStore
from deepr.experts.profile import ExpertProfile as LegacyProfile
from deepr.experts.profile import ExpertStore


def test_outcome_reflection_generates_alerts_shifts_and_draft_only_playbooks(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(tmp_path / "experts"))

    name = "Systems Diagnostician"
    ExpertStore().save(LegacyProfile(name=name, vector_store_id="", domain="Systems", provider="local"))
    exp_dir = canonical_expert_dir(name)

    beliefs = BeliefStore(name, storage_dir=exp_dir / "beliefs")
    beliefs.add_belief(
        Belief(
            id="bel_timeout",
            claim="Default 30s RPC timeout prevents cascade retries",
            confidence=0.85,
            domain="Systems",
            trust_class="primary",
            evidence_refs=["doc:rpc-v1"],
        )
    )

    profile = ExpertProfile(
        expert_name=name,
        chosen_name="Venn",
        standpoint="Short static timeouts prevent tail-latency cascades cleanly.",
    )
    (exp_dir / "self.json").write_text(json.dumps(profile.to_dict()), encoding="utf-8")

    outcomes = ExpertOutcomeStore(base_path=tmp_path / "experts")
    outcomes.record(
        ExpertOutcomeDraft(
            expert_name=name,
            decision_id="dec_timeout_v1",
            decision_summary="Apply 30s static RPC timeout during cold model warm-up",
            result="failed",
            observation="Cold start took 45s and caused retry storm across worker queue.",
            observed_at="2026-10-10T00:00:00+00:00",
            attested_by="operator",
            belief_ids=["bel_timeout"],
            evidence_refs=["trace:inc-91"],
        ),
        outcome_id="out_fail_1",
    )
    outcomes.record(
        ExpertOutcomeDraft(
            expert_name=name,
            decision_id="dec_warm_ok",
            decision_summary="Reuse pinned KV cache across repeated system prompts",
            result="succeeded",
            observation="Warm prompt evaluation reduced prompt latency noticeably.",
            observed_at="2026-10-11T00:00:00+00:00",
            attested_by="operator",
        ),
        outcome_id="out_ok_1",
    )

    before_conf = BeliefStore(name, storage_dir=exp_dir / "beliefs", read_only=True).beliefs["bel_timeout"].confidence
    reflection = build_outcome_reflection(name, expert_dir=exp_dir)

    assert reflection["schema_version"] == OUTCOME_REFLECTION_SCHEMA_VERSION
    assert reflection["contract"]["read_only"] is True
    assert reflection["contract"]["writes_canonical_state"] is False
    assert reflection["contract"]["cost_usd"] == 0.0
    assert reflection["counts"] == {"active": 2, "failed": 1, "mixed": 0, "unresolved": 0, "succeeded": 1}

    # Beliefs are alerted for recalibration but never auto-mutated
    assert len(reflection["belief_review_alerts"]) == 1
    assert reflection["belief_review_alerts"][0]["belief_id"] == "bel_timeout"
    assert reflection["belief_review_alerts"][0]["recommended_action"] == "review_or_recalibrate"
    after_conf = BeliefStore(name, storage_dir=exp_dir / "beliefs", read_only=True).beliefs["bel_timeout"].confidence
    assert after_conf == before_conf

    # Only failed/mixed produce draft playbook candidates and shift proposal
    assert len(reflection["playbook_candidates"]) == 1
    assert "Cold start took 45s" in reflection["playbook_candidates"][0]["counterexamples"][0]
    assert len(reflection["shift_candidates"]) == 1
    assert reflection["shift_candidates"][0]["status"] == "pending"
    assert PlaybookStore(name, directory=exp_dir).list_all() == []

    # Explicit staging writes DRAFT playbooks only (never approved automatically)
    staged = stage_outcome_playbook_drafts(name, reflection, expert_dir=exp_dir)
    assert staged["schema_version"] == OUTCOME_STAGE_SCHEMA_VERSION
    assert staged["staged_status"] == "draft"
    assert len(staged["staged_playbook_ids"]) == 1
    stored_pbs = PlaybookStore(name, directory=exp_dir).list_all()
    assert len(stored_pbs) == 1
    assert stored_pbs[0].status == STATUS_DRAFT

    # Repeating staging detects duplicate safely without crashing
    staged_again = stage_outcome_playbook_drafts(name, reflection, expert_dir=exp_dir)
    assert staged_again["staged_playbook_ids"] == []
    assert len(staged_again["skipped_duplicates"]) == 1

    # CLI reflect-outcomes --json works cleanly offline
    res = CliRunner().invoke(cli, ["expert", "reflect-outcomes", name, "--json"])
    assert res.exit_code == 0, res.output
    cli_payload = json.loads(res.output)
    assert cli_payload["playbook_candidates"][0]["already_staged"] is True
