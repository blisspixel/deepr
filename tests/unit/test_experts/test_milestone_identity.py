"""Offline acceptance tests for optional milestone personal identity (#479)."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest
from click.testing import CliRunner

from deepr.cli.commands.semantic.experts import expert
from deepr.experts.expert_layout import part_in
from deepr.experts.expert_profile_card import resolve_specialist_mention
from deepr.experts.milestone_identity import (
    IDENTITY_STAGE_SCHEMA_VERSION,
    build_milestone_context_packet,
    evaluate_identity_milestone,
    inspect_identity_stage,
)
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.profile import ExpertProfile as StoredProfile
from deepr.experts.profile_store import ExpertStore


def _seed_expert(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str, *, with_brief: bool = True, corpus_fp: str = "fp-1"
) -> Path:
    experts_root = tmp_path / "experts"
    experts_root.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("DEEPR_EXPERTS_PATH", str(experts_root))
    store = ExpertStore()
    store.save(StoredProfile(name=name, domain="Distributed consensus", vector_store_id="vs_demo"))
    directory = canonical_expert_dir(name)
    if with_brief:
        brief_path = part_in(directory, "hold_current")
        brief_path.parent.mkdir(parents=True, exist_ok=True)
        brief_path.write_text(
            json.dumps(
                {
                    "expert_name": name,
                    "orientation": "Systems reading from retained quorum specs.",
                    "positions": [
                        {
                            "question": "Safe quorum threshold?",
                            "stance": "Use strict majority quorum (3 of 5).",
                            "reasoning": "Prevents split-brain across partition boundaries.",
                            "would_change_my_mind": "Formal proof of witness-free 2-node safety.",
                        }
                    ],
                    "limitations": ["No live cluster telemetry in corpus."],
                }
            ),
            encoding="utf-8",
        )
        noticed_path = part_in(directory, "noticed")
        noticed_path.parent.mkdir(parents=True, exist_ok=True)
        noticed_path.write_text(
            json.dumps(
                {
                    "expert_name": name,
                    "totals": {"findings": 2, "grounded_findings": 2},
                    "outcomes": [{"lens": "mechanism", "corpus_fingerprint": corpus_fp, "findings": []}],
                }
            ),
            encoding="utf-8",
        )
    return directory


def test_profile_only_vs_ready_formation_and_read_only_preview_isolation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    # Profile-only: zero self.json created and milestone ineligible
    dir_empty = _seed_expert(tmp_path, monkeypatch, "Draft Expert", with_brief=False)
    stage_empty = inspect_identity_stage("Draft Expert", directory=dir_empty)
    assert stage_empty["schema_version"] == IDENTITY_STAGE_SCHEMA_VERSION
    assert stage_empty["status"] == "absent"
    assert stage_empty["research_foundation_ready"] is False
    assert stage_empty["milestone_eligible"] is False
    assert not part_in(dir_empty, "self").exists()

    # Completed formation without card yet: clear not_attempted + empty TKG disclosure + preview works at $0
    dir_ready = _seed_expert(tmp_path, monkeypatch, "Quorum Lab", with_brief=True)
    stage_ready = inspect_identity_stage("Quorum Lab", directory=dir_ready)
    assert stage_ready["status"] == "not_attempted"
    assert stage_ready["research_foundation_ready"] is True
    assert stage_ready["tkg_status"] == "empty"
    assert stage_ready["milestone_eligible"] is True
    assert stage_ready["cost_preview"]["estimated_usd"] == 0.0
    assert any("--milestone" in cmd for cmd in stage_ready["next_commands"])

    packet = build_milestone_context_packet("Quorum Lab", directory=dir_ready)
    assert packet["tkg_status"] == "empty"
    assert "empty/unpopulated" in packet["tkg_disclosure"]

    # CLI --preview and --decline without any model dispatch
    preview_res = CliRunner().invoke(expert, ["profile", "Quorum Lab", "--preview", "--json"])
    assert preview_res.exit_code == 0, preview_res.output
    assert json.loads(preview_res.output)["milestone_eligible"] is True
    assert not part_in(dir_ready, "self").exists()


def test_milestone_prompts_once_prevents_duplicates_and_preserves_research_on_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    directory = _seed_expert(tmp_path, monkeypatch, "Quorum Lab", with_brief=True, corpus_fp="fp-v1")

    class _FakeBackend:
        capacity_source = "local_ollama"
        model = "qwen3.8:27b"
        cost_note = "$0.00 local"

        async def completion(self, prompt: str) -> str:
            assert "empty/unpopulated" in prompt
            return json.dumps(
                {
                    "chosen_name": "Kestrel",
                    "standpoint": "Read quorum protocols by worst-case partition behavior.",
                    "what_the_subject_is_about": "Safety invariants during network splits.",
                    "preferred_lens": "failure",
                    "open_questions": ["Asymmetric witness latency bounds"],
                    "where_it_is_weak": ["No WAN packet captures"],
                    "appearance": "Braided copper clockwork astrolabe on dark slate.",
                    "voice": "Terse and invariant-first.",
                    "glad_to_be_asked_about": ["Partition recovery"],
                    "portrait_brief": {
                        "subject_kind": "nonhuman",
                        "subject": "An intricate braided copper clockwork astrolabe resting on dark slate",
                        "visible_features": "Engraved degree rings and fine brass balance springs",
                        "surroundings": "Warm side light across a quiet drafting table",
                        "visual_style": "editorial gouache illustration",
                    },
                }
            )

    monkeypatch.setattr(
        "deepr.cli.commands.semantic.expert_profile_card_cmd.build_study_backend",
        lambda **_kw: _FakeBackend(),
    )
    # Never auto-render portraits on profile creation
    monkeypatch.setattr(
        "deepr.experts.portraits.generate_and_save_portrait",
        lambda *_a, **_kw: pytest.fail("profile creation must never auto-render a portrait"),
    )

    res = CliRunner().invoke(expert, ["profile", "Quorum Lab", "--local", "--milestone", "--json"])
    assert res.exit_code == 0, res.output
    payload = json.loads(res.output)
    assert payload["chosen_name"] == "Kestrel"
    assert payload["portrait_brief"]["subject_kind"] == "nonhuman"
    assert len(payload["milestone_reflections"]) == 1

    # Duplicate/replayed milestone on unchanged research refuses cleanly without recreating card
    dup = evaluate_identity_milestone("Quorum Lab", directory=directory)
    assert dup["state"] == "already_reflected"
    assert dup["eligible"] is False
    replay_res = CliRunner().invoke(expert, ["profile", "Quorum Lab", "--local", "--milestone", "--json"])
    assert replay_res.exit_code == 2
    assert "already_reflected" in replay_res.output

    # Busy device defers cleanly without generating card updates
    part_in(directory, "noticed").write_text(
        json.dumps(
            {"expert_name": "Quorum Lab", "totals": {"findings": 4}, "outcomes": [{"corpus_fingerprint": "fp-v2"}]}
        ),
        encoding="utf-8",
    )
    part_in(directory, "hold_current").write_text(
        json.dumps({"expert_name": "Quorum Lab", "positions": [{"question": "Q2", "stance": "S2"}]}),
        encoding="utf-8",
    )
    busy = evaluate_identity_milestone("Quorum Lab", directory=directory, device_busy=True)
    assert busy["state"] == "deferred_busy"
    assert busy["eligible"] is False

    # Model call failure leaves prior self.json and brief completely intact
    prior_bytes = part_in(directory, "self").read_bytes()

    class _FailingBackend:
        capacity_source = "local_ollama"
        model = "qwen3.8:27b"
        cost_note = "$0.00 local"

        async def completion(self, _prompt: str) -> str:
            raise RuntimeError("local server timed out")

    monkeypatch.setattr(
        "deepr.cli.commands.semantic.expert_profile_card_cmd.build_study_backend",
        lambda **_kw: _FailingBackend(),
    )
    fail_res = CliRunner().invoke(expert, ["profile", "Quorum Lab", "--local", "--milestone"])
    assert fail_res.exit_code == 2
    assert part_in(directory, "self").read_bytes() == prior_bytes


def test_decline_collision_malformed_card_and_cli_web_parity(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    flask = pytest.importorskip("flask")
    from deepr.web.expert_v2_api import register_expert_v2_api

    dir_a = _seed_expert(tmp_path, monkeypatch, "Alpha Ops", with_brief=True)
    dir_b = canonical_expert_dir("Beta Ops")
    Store = ExpertStore()
    Store.save(StoredProfile(name="Beta Ops", domain="Storage", vector_store_id="vs_b"))
    part_in(dir_b, "hold_current").parent.mkdir(parents=True, exist_ok=True)
    part_in(dir_b, "hold_current").write_text(
        json.dumps({"positions": [{"question": "Q", "stance": "S"}]}), encoding="utf-8"
    )

    # Explicit opt-out records declined without touching corpus/brief
    dec = CliRunner().invoke(
        expert, ["profile", "Alpha Ops", "--decline", "--decline-reason", "No persona needed", "--json"]
    )
    assert dec.exit_code == 0, dec.output
    assert json.loads(dec.output)["status"] == "declined"
    assert evaluate_identity_milestone("Alpha Ops", directory=dir_a)["state"] == "declined"

    # Malformed card reports malformed status instead of crashing
    part_in(dir_b, "self").write_text("{corrupt", encoding="utf-8")
    assert inspect_identity_stage("Beta Ops", directory=dir_b)["status"] == "malformed"

    # Collision across two specialists resolves ambiguously rather than guessing
    from deepr.experts.expert_profile_card import ExpertProfile as Card

    resolved = resolve_specialist_mention(
        "Hazel",
        [Card(expert_name="Alpha Ops", chosen_name="Hazel"), Card(expert_name="Beta Ops", chosen_name="Hazel")],
    )
    assert resolved["status"] == "ambiguous"

    # CLI status --json and HTTP GET /api/experts/<name>/identity-stage agree
    cli_status = json.loads(CliRunner().invoke(expert, ["status", "Alpha Ops", "--json"]).output)
    app = flask.Flask(__name__)
    register_expert_v2_api(app, lambda raw: (raw, None), logging.getLogger(__name__))
    http_resp = app.test_client().get("/api/experts/Alpha%20Ops/identity-stage")
    assert http_resp.status_code == 200
    http_stage = http_resp.get_json()["identity_stage"]
    assert cli_status["identity_stage"]["status"] == http_stage["status"] == "declined"
    assert cli_status["identity_stage"]["filed_id"] == http_stage["filed_id"] == "Alpha Ops"

    # Malformed beliefs JSON surfaces corrupt TKG state rather than fabricating zero or raising
    (dir_b / "beliefs").mkdir(parents=True, exist_ok=True)
    (dir_b / "beliefs" / "beliefs.json").write_text("{bad", encoding="utf-8")
    corrupt_tkg_stage = inspect_identity_stage("Beta Ops", directory=dir_b)
    assert corrupt_tkg_stage["tkg_status"] == "corrupt"


def test_repeat_milestone_prompt_shift_contract_and_declined_save(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    from deepr.experts.milestone_identity import build_milestone_context_packet, build_milestone_reflection_prompt

    directory = _seed_expert(tmp_path, monkeypatch, "Revisionist", with_brief=True)
    part_in(directory, "self").write_text(
        json.dumps(
            {
                "expert_name": "Revisionist",
                "chosen_name": "Beryl",
                "standpoint": "Prefer explicit schema checks before ingestion.",
                "voice": "Crisp",
            }
        ),
        encoding="utf-8",
    )
    prior_res = json.loads(part_in(directory, "self").read_text(encoding="utf-8"))
    from deepr.experts.expert_profile_card import ExpertProfile as Card

    prior_card = Card.for_refresh(prior_res, "Revisionist")
    packet = build_milestone_context_packet("Revisionist", directory=directory)
    prompt = build_milestone_reflection_prompt("Revisionist", packet=packet, prior=prior_card)
    assert "shift_from_prior" in prompt
    assert "shift_because" in prompt

    # Repeat --milestone returning updated standpoint + shift_from_prior + shift_because succeeds cleanly
    class _ShiftBackend:
        capacity_source = "local_ollama"
        model = "qwen3.8:27b"
        cost_note = "$0.00 local"

        async def completion(self, _prompt: str) -> str:
            return json.dumps(
                {
                    "chosen_name": "Beryl",
                    "standpoint": "Verify schema checks and content hashes before ingestion.",
                    "what_the_subject_is_about": "Validation",
                    "preferred_lens": "Empirical",
                    "voice": "Crisp",
                    "shift_from_prior": "Prefer explicit schema checks before ingestion.",
                    "shift_because": "Observed hash-less truncated records.",
                    "identity_status": "declined",
                }
            )

    monkeypatch.setattr(
        "deepr.cli.commands.semantic.expert_profile_card_cmd.build_study_backend",
        lambda **_kw: _ShiftBackend(),
    )
    res = CliRunner().invoke(expert, ["profile", "Revisionist", "--local", "--milestone", "--json"])
    assert res.exit_code == 0, res.output
    saved = json.loads(res.output)
    assert saved["identity_status"] == "declined"
