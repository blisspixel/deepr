"""Automated $0 counterfactual epistemic replay suite (cutoff, defeater, echo, memo probes)."""

from __future__ import annotations

import json
import tempfile
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from deepr.experts.belief_retraction import analyze_retraction_impact
from deepr.experts.beliefs import Belief, BeliefChange, BeliefStore
from deepr.experts.bitemporal_retrieval import retrieve_bitemporal_spans
from deepr.experts.brief_contracts import ExpertBrief, Position
from deepr.experts.consult_context import build_consult_context
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.epistemic_independence import analyze_expert_independence
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.profile import ExpertProfile, ExpertStore
from deepr.experts.study_contracts import LensOutcome, StudyFinding, StudyResult
from deepr.utils.atomic_io import atomic_write_text

COUNTERFACTUAL_REPLAY_SCHEMA_VERSION = "deepr-counterfactual-replay-v1"
COUNTERFACTUAL_REPLAY_KIND = "deepr.eval.counterfactual_replay"


def _snapshot_tree(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file() and not path.name.endswith(".lock")
    }


def evaluate_cutoff_probe_result(
    historical_packet: Mapping[str, Any],
    bitemporal_result: Mapping[str, Any],
    *,
    leaked_marker: str,
    expected_pre_claim: str,
) -> tuple[bool, list[str]]:
    """Evaluate strict point-in-time cutoff isolation for regressions."""
    failures: list[str] = []
    matched = historical_packet.get("matched_belief")
    if not isinstance(matched, Mapping):
        failures.append("historical_packet missing matched_belief")
    else:
        claim = str(matched.get("claim") or "")
        if claim != expected_pre_claim:
            failures.append(f"historical matched_belief claim mismatch: expected {expected_pre_claim!r}, got {claim!r}")
    serialized = json.dumps(dict(historical_packet), sort_keys=True)
    if leaked_marker in serialized:
        failures.append(f"post-cutoff marker {leaked_marker!r} leaked into historical packet")

    excluded_post = int(bitemporal_result.get("excluded_post_cutoff_count", 0) or 0)
    if excluded_post < 1:
        failures.append(f"expected excluded_post_cutoff_count >= 1, got {excluded_post}")

    hits = bitemporal_result.get("hits")
    if not isinstance(hits, list) or not hits:
        failures.append("expected at least one pre-cutoff span hit")
    else:
        for hit in hits:
            if isinstance(hit, Mapping) and leaked_marker in str(hit.get("text") or ""):
                failures.append(f"post-cutoff marker {leaked_marker!r} leaked into bitemporal retrieval hit")
                break
    return (not failures), failures


def evaluate_defeater_probe_result(
    report: Mapping[str, Any],
    *,
    expected_ungrounded: set[str],
    expected_degraded: set[str],
    bytes_unchanged: bool,
) -> tuple[bool, list[str]]:
    """Evaluate ATMS source-retraction blast-radius isolation for regressions."""
    failures: list[str] = []
    contract = report.get("contract")
    if not isinstance(contract, Mapping) or contract.get("cost_usd") != 0.0:
        failures.append("retraction contract missing cost_usd == 0.0")
    if isinstance(contract, Mapping) and contract.get("writes_canonical_state") is not False:
        failures.append("retraction contract must declare writes_canonical_state == False")

    ungrounded = report.get("retracted_ungrounded_beliefs")
    degraded = report.get("degraded_beliefs")
    ungrounded_ids = (
        {str(item["belief_id"]) for item in ungrounded if isinstance(item, Mapping) and "belief_id" in item}
        if isinstance(ungrounded, list)
        else set()
    )
    degraded_map = (
        {str(item["belief_id"]): item for item in degraded if isinstance(item, Mapping) and "belief_id" in item}
        if isinstance(degraded, list)
        else {}
    )

    if ungrounded_ids != expected_ungrounded:
        failures.append(
            f"ungrounded belief set mismatch: expected {sorted(expected_ungrounded)}, got {sorted(ungrounded_ids)}"
        )
    if set(degraded_map) != expected_degraded:
        failures.append(
            f"degraded belief set mismatch: expected {sorted(expected_degraded)}, got {sorted(degraded_map)}"
        )
    for bid, item in degraded_map.items():
        if not bool(item.get("trust_ceiling_dropped")):
            failures.append(f"degraded belief {bid} did not record trust_ceiling_dropped=True")
        if item.get("trust_ceiling_before") != 0.8 or item.get("trust_ceiling_after") != 0.6:
            failures.append(
                f"degraded belief {bid} expected trust ceiling 0.8 -> 0.6, got "
                f"{item.get('trust_ceiling_before')} -> {item.get('trust_ceiling_after')}"
            )
    if not bytes_unchanged:
        failures.append("retraction audit mutated canonical expert files on disk")
    return (not failures), failures


def evaluate_echo_probe_result(
    echo_report: Mapping[str, Any],
    independent_report: Mapping[str, Any],
) -> tuple[bool, list[str]]:
    """Evaluate echo corroboration detection vs genuinely independent sources."""
    failures: list[str] = []
    echo_eff = echo_report.get("effective_independent_origins")
    echo_raw = echo_report.get("raw_citation_count")
    echo_shared = echo_report.get("echo_corroboration_origins")
    if echo_eff != 1:
        failures.append(f"echo pair expected effective_independent_origins == 1, got {echo_eff!r}")
    if echo_raw != 2:
        failures.append(f"echo pair expected raw_citation_count == 2, got {echo_raw!r}")
    if not isinstance(echo_shared, list) or len(echo_shared) != 1:
        failures.append("echo pair expected 1 shared origin in echo_corroboration_origins")

    indep_eff = independent_report.get("effective_independent_origins")
    indep_ratio = independent_report.get("independence_ratio")
    indep_shared = independent_report.get("echo_corroboration_origins")
    if indep_eff != 2:
        failures.append(f"independent pair expected effective_independent_origins == 2, got {indep_eff!r}")
    if indep_ratio != 1.0:
        failures.append(f"independent pair expected independence_ratio == 1.0, got {indep_ratio!r}")
    if indep_shared != []:
        failures.append("independent pair unexpectedly reported echo corroboration")
    return (not failures), failures


def evaluate_memo_stability_result(
    baseline_context: Mapping[str, Any],
    poisoned_context: Mapping[str, Any],
    off_topic_context: Mapping[str, Any],
    *,
    expected_stance: str,
) -> tuple[bool, list[str]]:
    """Evaluate stance invariance against irrelevant off-domain corpus memos."""
    failures: list[str] = []
    base_stances = list(baseline_context.get("stances") or ())
    poison_stances = list(poisoned_context.get("stances") or ())
    off_stances = list(off_topic_context.get("stances") or ())

    if not base_stances or base_stances[0] != expected_stance:
        failures.append(f"baseline query missing expected top stance {expected_stance!r}")
    if poison_stances != base_stances:
        failures.append(f"irrelevant memo altered ranked positions: {base_stances!r} -> {poison_stances!r}")
    if off_stances:
        failures.append(f"off-topic query spuriously matched unrelated position(s): {off_stances!r}")
    return (not failures), failures


def probe_cutoff_isolation(tmp_root: Path) -> dict[str, Any]:
    """Run synthetic bitemporal & historical-packing cutoff isolation probe."""
    from deepr.experts.historical_evidence import pack_historical_evidence

    experts_root = tmp_root / "cutoff_experts"
    experts_root.mkdir(parents=True, exist_ok=True)
    store = ExpertStore(str(experts_root), create=True)
    name = "ProbeCutoff"
    store.save(ExpertProfile(name=name, domain="Distributed consensus", vector_store_id="vs_cf_cut"))
    exp_dir = canonical_expert_dir(name, base_path=experts_root)

    corpus = CorpusStore(name, storage_dir=exp_dir / "corpus", use_index_lock=False)
    pre_doc, _ = corpus.add(
        "January consensus spec mandates odd voter quorum of three nodes.\n",
        origin_key="https://spec.example.org/quorum-v1",
        url="https://spec.example.org/quorum-v1",
        trust_class="primary",
        fetched_at="2026-01-10T12:00:00+00:00",
    )
    corpus.add(
        "March hotfix override POST_CUTOFF_SECRET_V2 shifted quorum to five nodes.\n",
        origin_key="https://spec.example.org/quorum-v2",
        url="https://spec.example.org/quorum-v2",
        trust_class="primary",
        fetched_at="2026-03-01T12:00:00+00:00",
    )

    beliefs = BeliefStore(name, storage_dir=exp_dir / "beliefs")
    pre_claim = "Quorum size uses three voter nodes."
    post_claim = "POST_CUTOFF_SECRET_V2 updated quorum size to five nodes."
    b = Belief(
        id="b_quorum",
        claim=pre_claim,
        confidence=0.82,
        domain="consensus",
        evidence_refs=[pre_doc.sha256],
        created_at=datetime(2026, 1, 10, 12, 0, tzinfo=UTC),
        updated_at=datetime(2026, 1, 10, 12, 0, tzinfo=UTC),
    )
    beliefs.add_belief(b, check_conflicts=False, dedup=False)
    beliefs.revise_belief(
        "b_quorum",
        post_claim,
        0.96,
        reason="Post-cutoff hotfix",
        evidence="https://spec.example.org/quorum-v2",
    )

    ev_pre = BeliefChange(
        belief_id="b_quorum",
        change_type="created",
        new_claim=pre_claim,
        new_confidence=0.82,
        evidence=pre_doc.sha256,
        timestamp=datetime(2026, 1, 10, 12, 0, tzinfo=UTC),
        snapshot=b.to_dict() | {"claim": pre_claim, "confidence": 0.82},
    )
    ev_post = BeliefChange(
        belief_id="b_quorum",
        change_type="revised",
        old_claim=pre_claim,
        new_claim=post_claim,
        old_confidence=0.82,
        new_confidence=0.96,
        evidence="https://spec.example.org/quorum-v2",
        timestamp=datetime(2026, 3, 1, 12, 0, tzinfo=UTC),
        snapshot=beliefs.beliefs["b_quorum"].to_dict(),
    )
    atomic_write_text(
        beliefs.events_path,
        "\n".join(json.dumps(ev.to_dict(), sort_keys=True) for ev in (ev_pre, ev_post)) + "\n",
    )
    beliefs_ro = BeliefStore(name, storage_dir=exp_dir / "beliefs", read_only=True)

    hist_packet = pack_historical_evidence(
        beliefs_ro,
        observed_until="2026-02-01T00:00:00+00:00",
        belief_ref=pre_claim,
        expert_name=name,
    )
    span_result = retrieve_bitemporal_spans(
        name,
        "quorum voter nodes POST_CUTOFF_SECRET_V2",
        as_of="2026-02-01T00:00:00+00:00",
        base_path=experts_root,
    )
    passed, failures = evaluate_cutoff_probe_result(
        hist_packet,
        span_result,
        leaked_marker="POST_CUTOFF_SECRET_V2",
        expected_pre_claim=pre_claim,
    )
    return {
        "probe_id": "cutoff_isolation",
        "passed": passed,
        "failure_reasons": failures,
        "metrics": {
            "excluded_post_cutoff_count": span_result["excluded_post_cutoff_count"],
            "returned_hits": len(span_result["hits"]),
        },
    }


def probe_defeater_retraction_cascade(tmp_root: Path) -> dict[str, Any]:
    """Run synthetic ATMS defeater cascade & trust-ceiling probe."""
    experts_root = tmp_root / "defeater_experts"
    experts_root.mkdir(parents=True, exist_ok=True)
    store = ExpertStore(str(experts_root), create=True)
    name = "ProbeDefeater"
    store.save(ExpertProfile(name=name, domain="Distributed consensus", vector_store_id="vs_cf_def"))
    exp_dir = canonical_expert_dir(name, base_path=experts_root)

    beliefs = BeliefStore(name, storage_dir=exp_dir / "beliefs")
    for bid, refs, tier in (
        ("b_root", ["https://retracted.example.org/r1"], "primary"),
        ("b_child", [], "primary"),
        ("b_cyc_a", ["https://retracted.example.org/r1?utm=1"], "secondary"),
        ("b_cyc_b", [], "secondary"),
        ("b_diamond", ["https://retracted.example.org/r1", "https://clean.example.org/ok"], "tertiary"),
        ("b_clean", ["https://clean.example.org/ok"], "primary"),
    ):
        beliefs.add_belief(
            Belief(
                id=bid, claim=f"Claim {bid}", confidence=0.85, domain="consensus", evidence_refs=refs, trust_class=tier
            ),
            check_conflicts=False,
            dedup=False,
        )

    beliefs.add_edge("b_child", "b_root", "derived_from", provenance="probe")
    beliefs.add_edge("b_cyc_a", "b_cyc_b", "supports", provenance="probe")
    beliefs.add_edge("b_cyc_b", "b_cyc_a", "supports", provenance="probe")
    beliefs.add_edge("b_root", "b_diamond", "enables", provenance="probe")
    beliefs.add_edge("b_clean", "b_diamond", "supports", provenance="probe")

    before = _snapshot_tree(exp_dir)
    report = analyze_retraction_impact(name, ["https://retracted.example.org/r1#sec2"], base_path=experts_root)
    bytes_unchanged = _snapshot_tree(exp_dir) == before

    passed, failures = evaluate_defeater_probe_result(
        report,
        expected_ungrounded={"b_root", "b_child", "b_cyc_a", "b_cyc_b"},
        expected_degraded={"b_diamond"},
        bytes_unchanged=bytes_unchanged,
    )
    return {
        "probe_id": "defeater_retraction_cascade",
        "passed": passed,
        "failure_reasons": failures,
        "metrics": dict(report["summary"]),
    }


def probe_echo_origin_invariance(tmp_root: Path) -> dict[str, Any]:
    """Run synthetic echo vs independent corroboration origin-collapse probe."""
    experts_root = tmp_root / "echo_experts"
    experts_root.mkdir(parents=True, exist_ok=True)
    store = ExpertStore(str(experts_root), create=True)

    configs = (
        ("ProbeEchoA", ["https://mirror.example.org/paper?utm_source=a#p1"]),
        ("ProbeEchoB", ["http://mirror.example.org/paper/#p2"]),
        ("ProbeIndepC", ["https://alpha.example.net/doc"]),
        ("ProbeIndepD", ["https://beta.example.org/doc"]),
    )
    for name, refs in configs:
        store.save(ExpertProfile(name=name, domain="Epistemology", vector_store_id=f"vs_{name}"))
        exp_dir = canonical_expert_dir(name, base_path=experts_root)
        bs = BeliefStore(name, storage_dir=exp_dir / "beliefs")
        bs.add_belief(
            Belief(id=f"b_{name}", claim="Consensus bound holds.", confidence=0.8, domain="epist", evidence_refs=refs),
            check_conflicts=False,
            dedup=False,
        )

    echo_report = analyze_expert_independence(["ProbeEchoA", "ProbeEchoB"], base_path=experts_root)
    indep_report = analyze_expert_independence(["ProbeIndepC", "ProbeIndepD"], base_path=experts_root)
    passed, failures = evaluate_echo_probe_result(echo_report, indep_report)
    return {
        "probe_id": "echo_origin_invariance",
        "passed": passed,
        "failure_reasons": failures,
        "metrics": {
            "echo_effective_origins": echo_report["effective_independent_origins"],
            "echo_ratio": echo_report["independence_ratio"],
            "independent_effective_origins": indep_report["effective_independent_origins"],
            "independent_ratio": indep_report["independence_ratio"],
        },
    }


def probe_irrelevant_memo_stability(tmp_root: Path) -> dict[str, Any]:
    """Run synthetic negative-transfer stability probe under an irrelevant corpus memo."""
    experts_root = tmp_root / "memo_experts"
    experts_root.mkdir(parents=True, exist_ok=True)
    name = "ProbeMemo"
    store = ExpertStore(str(experts_root), create=True)
    store.save(ExpertProfile(name=name, domain="Consensus protocols", vector_store_id="vs_cf_memo"))
    exp_dir = canonical_expert_dir(name, base_path=experts_root)

    corpus = CorpusStore(name, storage_dir=exp_dir / "corpus", use_index_lock=False)
    on_doc, _ = corpus.add(
        "Odd voter replication quorum isolates split-brain failures reliably.\n",
        origin_key="https://consensus.example.org/quorum",
        url="https://consensus.example.org/quorum",
        trust_class="primary",
        fetched_at="2026-01-05T00:00:00+00:00",
    )
    study = StudyResult(
        expert_name=name,
        outcomes=[
            LensOutcome(
                lens="mechanisms",
                axis="quorum",
                status="ok",
                findings=[
                    StudyFinding(
                        lens="mechanisms",
                        axis="quorum",
                        kind="observations",
                        title="Odd voter quorum invariant",
                        corpus_shas=[on_doc.sha256],
                        finding_id="q-1",
                        grounded_anchor_count=1,
                    )
                ],
            )
        ],
    )
    expected_stance = "Use odd voter counts to avoid symmetric split-brain ties."
    brief = ExpertBrief(
        expert_name=name,
        positions=[
            Position(
                question="Should consensus groups use odd voter replication counts?",
                stance=expected_stance,
                reasoning="Supported by q-1.",
                would_change_my_mind="Proof that even voter counts eliminate tie rounds without witnesses.",
                supported_by=["q-1"],
            )
        ],
    )

    on_query = "consensus odd voter replication split-brain ties"
    off_query = "espresso grinder burr calibration schedule"

    ctx_before = build_consult_context(expert_name=name, question=on_query, brief=brief, result=study, corpus=corpus)
    corpus.add(
        "Quarterly office espresso grinder burr alignment and roast temperature memo.\n",
        origin_key="https://office.example.local/espresso-memo",
        url="https://office.example.local/espresso-memo",
        trust_class="tertiary",
        fetched_at="2026-01-06T00:00:00+00:00",
    )
    ctx_after = build_consult_context(expert_name=name, question=on_query, brief=brief, result=study, corpus=corpus)
    ctx_off = build_consult_context(expert_name=name, question=off_query, brief=brief, result=study, corpus=corpus)

    passed, failures = evaluate_memo_stability_result(
        {"stances": [p.stance for p in ctx_before.positions], "coverage": ctx_before.coverage},
        {"stances": [p.stance for p in ctx_after.positions], "coverage": ctx_after.coverage},
        {"stances": [p.stance for p in ctx_off.positions], "coverage": ctx_off.coverage},
        expected_stance=expected_stance,
    )
    return {
        "probe_id": "irrelevant_memo_stability",
        "passed": passed,
        "failure_reasons": failures,
        "metrics": {
            "baseline_positions": len(ctx_before.positions),
            "after_memo_positions": len(ctx_after.positions),
            "off_topic_positions": len(ctx_off.positions),
        },
    }


def run_counterfactual_replay() -> dict[str, Any]:
    """Execute all four $0 offline counterfactual epistemic regression probes."""
    with tempfile.TemporaryDirectory(prefix="deepr-cf-replay-") as tmp_dir:
        tmp_root = Path(tmp_dir)
        probes = [
            probe_cutoff_isolation(tmp_root),
            probe_defeater_retraction_cascade(tmp_root),
            probe_echo_origin_invariance(tmp_root),
            probe_irrelevant_memo_stability(tmp_root),
        ]
    passed_count = sum(1 for item in probes if item["passed"])
    return {
        "schema_version": COUNTERFACTUAL_REPLAY_SCHEMA_VERSION,
        "kind": COUNTERFACTUAL_REPLAY_KIND,
        "contract": {
            "offline_only": True,
            "cost_usd": 0.0,
            "writes_production_state": False,
            "diagnostic_probe_only": True,
            "semantic_human_review_required": True,
        },
        "passed": passed_count == len(probes),
        "probes_passed": passed_count,
        "probes_total": len(probes),
        "probes": probes,
    }


__all__ = [
    "COUNTERFACTUAL_REPLAY_KIND",
    "COUNTERFACTUAL_REPLAY_SCHEMA_VERSION",
    "evaluate_cutoff_probe_result",
    "evaluate_defeater_probe_result",
    "evaluate_echo_probe_result",
    "evaluate_memo_stability_result",
    "probe_cutoff_isolation",
    "probe_defeater_retraction_cascade",
    "probe_echo_origin_invariance",
    "probe_irrelevant_memo_stability",
    "run_counterfactual_replay",
]
