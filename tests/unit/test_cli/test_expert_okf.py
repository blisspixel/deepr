"""Tests for the expert OKF export command."""

from __future__ import annotations

import json
from types import SimpleNamespace

from click.testing import CliRunner

from deepr.cli.commands.semantic.experts import expert
from deepr.cli.main import cli
from deepr.experts.beliefs import Belief, BeliefStore
from deepr.experts.okf import build_okf_bundle, write_okf_bundle
from deepr.experts.profile import ExpertProfile
from deepr.experts.report_absorber import AbsorbedClaim, AbsorptionResult


def test_export_okf_registered():
    assert "export-okf" in expert.commands
    opts = {param.name for param in expert.commands["export-okf"].params}
    assert {"name", "output", "force", "include_llms", "json_output"} <= opts
    assert "absorb-okf" in expert.commands
    absorb_opts = {param.name for param in expert.commands["absorb-okf"].params}
    assert {"name", "path", "dry_run", "local", "api", "json_output"} <= absorb_opts


def test_export_okf_nonexistent_expert(monkeypatch):
    class FakeExpertStore:
        def load(self, name):
            assert name == "Ghost"
            return None

    monkeypatch.setattr("deepr.experts.profile.ExpertStore", FakeExpertStore)

    result = CliRunner().invoke(cli, ["expert", "export-okf", "Ghost", "out"])

    assert result.exit_code == 2
    assert "not found" in result.output.lower()


def test_export_okf_writes_bundle_json(monkeypatch, tmp_path):
    profile = ExpertProfile(name="OKF Expert", vector_store_id="vs-okf", domain="ai")

    class FakeExpertStore:
        def load(self, name):
            assert name == "OKF Expert"
            return profile

    monkeypatch.setattr("deepr.experts.profile.ExpertStore", FakeExpertStore)
    output = tmp_path / "bundle"

    result = CliRunner().invoke(cli, ["expert", "export-okf", "OKF Expert", str(output), "--json"])

    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert payload["concept_count"] == 0
    assert payload["schema_version"] == "deepr-okf-v1"
    assert payload["okf_version"] == "0.2"
    assert (output / "index.md").exists()
    assert (output / "llms.txt").exists()


def test_absorb_okf_rejects_local_and_api_together():
    result = CliRunner().invoke(cli, ["expert", "absorb-okf", "OKF Expert", ".", "--local", "--api"])

    assert result.exit_code == 2
    assert "not both" in result.output


def test_absorb_okf_local_dry_run_routes_parsed_text_to_absorber(monkeypatch, tmp_path):
    captured = {}
    profile = ExpertProfile(
        name="OKF Expert",
        vector_store_id="local-only:okf-expert",
        domain="ai",
        provider="local",
        model="qwen-profile",
    )
    store = BeliefStore("OKF Expert", storage_dir=tmp_path / "beliefs")
    store.add_belief(Belief("OKF claims need verification", 0.9, domain="ai"), check_conflicts=False)
    bundle = build_okf_bundle(profile, store, manifest=profile.get_manifest())
    okf_dir = tmp_path / "okf"
    write_okf_bundle(bundle, okf_dir)

    class FakeExpertStore:
        def load(self, name):
            assert name == "OKF Expert"
            return profile

        def save(self, saved_profile):
            captured["saved_profile"] = saved_profile

    class FakeReportAbsorber:
        def __init__(self, loaded_profile, *, model, client, estimated_cost=0.0):
            captured["profile"] = loaded_profile
            captured["model"] = model
            captured["client"] = client
            captured["estimated_cost"] = estimated_cost

        async def absorb(self, report_id, report_text, *, min_confidence, dry_run, budget):
            captured["report_id"] = report_id
            captured["report_text"] = report_text
            captured["min_confidence"] = min_confidence
            captured["dry_run"] = dry_run
            captured["budget"] = budget
            return SimpleNamespace(
                dry_run=True,
                estimated_cost=0.0,
                total_candidates=1,
                absorbed=[],
                flagged=[],
                to_dict=lambda: {"dry_run": True, "absorbed_count": 0},
            )

    monkeypatch.setattr("deepr.experts.profile.ExpertStore", FakeExpertStore)
    monkeypatch.setattr("deepr.experts.report_absorber.ReportAbsorber", FakeReportAbsorber)
    monkeypatch.setattr("deepr.backends.local.default_local_model", lambda: "qwen-global")
    monkeypatch.setattr("deepr.backends.local.ollama_chat_client", lambda: "client")

    result = CliRunner().invoke(
        cli,
        ["expert", "absorb-okf", "OKF Expert", str(okf_dir), "--local", "--dry-run", "--yes", "--json"],
    )

    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert payload["okf"]["concept_count"] == 3
    assert payload["absorption"]["dry_run"] is True
    assert captured["model"] == "qwen-profile"
    assert captured["estimated_cost"] == 0.0
    assert captured["dry_run"] is True
    assert captured["budget"] == 0.10
    assert captured["report_id"].startswith("okf:okf:")
    assert "OKF claims need verification" in captured["report_text"]
    assert "saved_profile" not in captured


def test_absorb_okf_accepted_write_advances_both_freshness_fields(monkeypatch, tmp_path):
    from deepr.cli.commands.semantic import expert_okf

    profile = ExpertProfile(name="OKF Freshness Expert", vector_store_id="local-only:okf", domain="ai")
    captured = {}

    class FakeStore:
        def save(self, saved_profile):
            captured["saved"] = saved_profile

    corpus = SimpleNamespace(
        report_id="okf:test:1",
        report_text="Verified OKF source text",
        to_dict=lambda: {"report_id": "okf:test:1"},
    )
    absorption = AbsorptionResult(
        expert_name=profile.name,
        report_id=corpus.report_id,
        dry_run=False,
        total_candidates=1,
        absorbed=[AbsorbedClaim("Accepted OKF claim", 0.8, "belief-1", "added")],
    )

    monkeypatch.setattr(expert_okf, "_load_expert_or_exit", lambda name: (FakeStore(), profile))
    monkeypatch.setattr(expert_okf, "_build_okf_corpus_or_exit", lambda path: corpus)
    monkeypatch.setattr(expert_okf, "_choose_absorb_backend", lambda *args: (True, "qwen", ""))
    monkeypatch.setattr(expert_okf, "_make_absorber_or_exit", lambda *args, **kwargs: (object(), "$0"))
    monkeypatch.setattr(expert_okf, "_run_okf_absorb_or_exit", lambda *args, **kwargs: absorption)

    result = CliRunner().invoke(
        cli,
        ["expert", "absorb-okf", profile.name, str(tmp_path), "--local", "--yes", "--json"],
    )

    assert result.exit_code == 0, result.output
    assert captured["saved"] is profile
    assert profile.knowledge_cutoff_date == absorption.generated_at
    assert profile.last_knowledge_refresh == absorption.generated_at


def test_absorb_okf_roundtrip_more_than_25_beliefs_preserves_replay_pointers_and_tertiary_cap(monkeypatch, tmp_path):
    import json as json_lib
    import re
    from types import SimpleNamespace

    from deepr.cli.commands.semantic import expert_okf
    from deepr.experts.semantic_model_gate import _mark_zero_dollar_client

    src_profile = ExpertProfile(name="Source OKF", vector_store_id="local-only:src", domain="systems")
    src_store = BeliefStore("Source OKF", storage_dir=tmp_path / "src_beliefs")
    domains = [
        "raft",
        "tls",
        "sqlite",
        "oauth",
        "dns",
        "grpc",
        "wasm",
        "ebpf",
        "quic",
        "cuda",
        "avx",
        "zlib",
        "yaml",
        "cron",
        "ldap",
        "imap",
        "smtp",
        "bgpv4",
        "sctp",
        "rdma",
        "nvme",
        "btrfs",
        "lvm2",
        "cgroup",
        "seccomp",
        "apparmor",
        "oidc",
        "saml",
        "webauthn",
        "kerberos",
    ]
    for idx, topic in enumerate(domains, 1):
        src_store.add_belief(
            Belief(
                claim=f"Protocol {topic.upper()} module {idx} enforces signature token-{idx} during startup.",
                confidence=0.85,
                domain=topic,
                evidence_refs=[
                    f"https://docs.example.org/{topic}/v{idx}",
                    f"https://spec.example.net/{topic}/rfc-{idx}",
                ],
            ),
            check_conflicts=False,
        )
    okf_dir = tmp_path / "okf_30"
    write_okf_bundle(build_okf_bundle(src_profile, src_store, manifest=src_profile.get_manifest()), okf_dir)

    dst_profile = ExpertProfile(
        name="Target OKF",
        vector_store_id="local-only:dst",
        domain="systems",
        provider="local",
        model="qwen3.8:27b",
    )
    dst_store = BeliefStore("Target OKF", storage_dir=tmp_path / "dst_beliefs")
    dst_expert_store = SimpleNamespace(load=lambda _n: dst_profile, save=lambda _p: None)

    class FakeCompletions:
        def __init__(self):
            self.loops = set()

        async def create(self, **kwargs):
            import asyncio

            self.loops.add(id(asyncio.get_running_loop()))
            user_prompt = kwargs["messages"][1]["content"]
            claims = []
            sections = user_prompt.split("## OKF concept:")[1:]
            for section in sections:
                if "enforces signature" not in section:
                    continue
                m_claim = re.search(
                    r"(Protocol [A-Z0-9]+ module \d+ enforces signature token-\d+ during startup\.)", section
                )
                labels = re.findall(r"- \[(S\d+)\]", section)
                if m_claim and labels:
                    claims.append(
                        {
                            "statement": m_claim.group(1),
                            "confidence": 0.85,
                            "evidence": [m_claim.group(1)],
                            "source_refs": labels,
                        }
                    )
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=json_lib.dumps({"claims": claims})))],
                usage=None,
            )

    completions = FakeCompletions()
    fake_client = _mark_zero_dollar_client(
        SimpleNamespace(chat=SimpleNamespace(completions=completions)),
        capacity_source="local",
    )

    from deepr.experts.report_absorber import ReportAbsorber

    monkeypatch.setattr(expert_okf, "_load_expert_or_exit", lambda _n: (dst_expert_store, dst_profile))
    monkeypatch.setattr(
        expert_okf,
        "_make_absorber_or_exit",
        lambda loaded_profile, **kwargs: (
            ReportAbsorber(
                loaded_profile, belief_store=dst_store, model="qwen3.8:27b", client=fake_client, estimated_cost=0.0
            ),
            "$0",
        ),
    )

    result = CliRunner().invoke(
        cli,
        ["expert", "absorb-okf", "Target OKF", str(okf_dir), "--local", "--yes", "--json"],
    )

    assert result.exit_code == 0, result.output
    assert len(completions.loops) == 1
    payload = json.loads(result.output)
    assert payload["coverage"]["concepts_total"] == 32
    assert payload["coverage"]["concepts_read"] == 32
    assert payload["coverage"]["units_absorbed"] >= 5
    assert payload["absorption"]["absorbed_count"] == 30
    assert payload["coverage"]["pointers_per_belief"]["beliefs_with_pointers"] == 30
    assert payload["coverage"]["pointers_per_belief"]["min"] == 2
    assert payload["coverage"]["missing_provenance_refusals"] == 0
    assert len(dst_store.beliefs) == 30
    for belief in dst_store.beliefs.values():
        replay_ptrs = [ref for ref in belief.supporting_refs if ref.startswith("okf:") and "#" in ref]
        assert len(replay_ptrs) == 2
        assert belief.trust_class == "tertiary"
        assert belief._independent_source_count() == 1
        assert belief._trust_ceiling() == 0.60
        assert belief.get_current_confidence() <= 0.60


def test_absorb_okf_respects_cumulative_budget_and_quotes_plan_in_prompt(monkeypatch, tmp_path):
    from deepr.cli.commands.semantic import expert_okf

    src_profile = ExpertProfile(name="Budget OKF", vector_store_id="local-only:src", domain="ai")
    src_store = BeliefStore("Budget OKF", storage_dir=tmp_path / "src_budget")
    for idx in range(10):
        src_store.add_belief(
            Belief(
                claim=f"Budgeted module {idx} checks token {idx} across distinct domain alpha-{idx}.",
                confidence=0.85,
                domain=f"d{idx}",
                evidence_refs=[f"https://example.org/budget/{idx}"],
            ),
            check_conflicts=False,
        )
    okf_dir = tmp_path / "okf_budget"
    write_okf_bundle(build_okf_bundle(src_profile, src_store, manifest=src_profile.get_manifest()), okf_dir)

    dst_profile = ExpertProfile(name="Budget Target", vector_store_id="vs-budget", domain="ai")
    saved_costs = []
    dst_store = SimpleNamespace(save=lambda p: saved_costs.append(p.total_research_cost))
    seen_calls = []

    class FakeMeteredAbsorber:
        estimated_cost = 0.03

        async def absorb(self, report_id, report_text, *, min_confidence, dry_run, budget, source_ref_catalog=None):
            seen_calls.append((report_id, budget, bool(source_ref_catalog)))
            return AbsorptionResult(
                expert_name="Budget Target",
                report_id=report_id,
                dry_run=dry_run,
                total_candidates=1,
                absorbed=[
                    AbsorbedClaim(
                        "Claim", 0.85, f"b-{len(seen_calls)}", "added", list((source_ref_catalog or {}).values())[:1]
                    )
                ],
                estimated_cost=0.03,
                actual_cost=0.03,
                budget=budget,
            )

    monkeypatch.setattr(expert_okf, "_load_expert_or_exit", lambda _n: (dst_store, dst_profile))
    monkeypatch.setattr(expert_okf, "_make_absorber_or_exit", lambda *a, **kw: (FakeMeteredAbsorber(), "~$0.03"))

    # Decline confirmation first to verify unit + concept counts appear in prompt
    cancelled = CliRunner().invoke(
        cli,
        ["expert", "absorb-okf", "Budget Target", str(okf_dir), "--api", "--budget", "0.05"],
        input="n\n",
    )
    assert cancelled.exit_code == 0
    assert "unit(s)" in cancelled.output
    assert "concept(s)" in cancelled.output

    result = CliRunner().invoke(
        cli,
        ["expert", "absorb-okf", "Budget Target", str(okf_dir), "--api", "--budget", "0.05", "--yes", "--json"],
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert len(seen_calls) == 1
    assert payload["coverage"]["units_absorbed"] == 1
    over_budget_skips = [item for item in payload["coverage"]["concepts_skipped"] if item["reason"] == "over_budget"]
    assert len(over_budget_skips) == 4
    assert abs(dst_profile.total_research_cost - 0.03) < 1e-9
    assert len(saved_costs) == 1
