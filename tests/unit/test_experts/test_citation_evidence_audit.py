"""Offline 10-case substantive citation & denominator fixture suite (#476)."""

from __future__ import annotations

import json

from deepr.experts.citation_evidence_audit import (
    audit_substantive_citations,
    compare_checker_vs_checklist,
)


def _manifest(*entries: tuple[str, dict]) -> dict:
    return {"experts": [{"expert": "Audit Expert", "block_aliases": dict(entries)}]}


class TestTenCaseSubstantiveAuditFixtures:
    def test_01_dated_2023_assessment_categorical_present_framing_flagged(self):
        manifest = _manifest(
            ("S1", {"key": "window:2023-audit", "observed_at": "2023-04-10", "origin_key": "url:org1.example"})
        )
        prompt = "[S1] In 2023 benchmarks, queue latency spiked under batch size 64."
        answer = "Queue latency always spikes universally under batch size 64 [S1]."
        audit = audit_substantive_citations(answer, manifest, user_prompt=prompt)
        assert "dated_assessment_scope_risk" in audit["claim_units"][0]["risk_flags"]

    def test_02_later_contrary_edition_detected(self):
        manifest = _manifest(
            ("S1", {"key": "window:v2-erratum", "observed_at": "2026-01-10", "origin_key": "url:org1.example"})
        )
        prompt = "[S1] A later edition retracted the earlier threshold and showed contradictory stability."
        answer = "The threshold guarantees full stability across workloads [S1]."
        audit = audit_substantive_citations(answer, manifest, user_prompt=prompt)
        assert "conflict_or_later_edition_present" in audit["claim_units"][0]["risk_flags"]

    def test_03_same_work_alias_echo_flagged(self):
        manifest = _manifest(
            ("S1", {"key": "window:arXiv:2212.14787v1", "origin_key": "url:arxiv.org"}),
            ("S2", {"key": "window:arXiv:2212.14787v2", "origin_key": "url:arxiv.org"}),
        )
        prompt = "[S1] IIT 4.0 preprint formulation.\n[S2] IIT 4.0 revised preprint formulation."
        answer = "Two independent analyses confirm this formulation [S1, S2]."
        audit = audit_substantive_citations(answer, manifest, user_prompt=prompt)
        assert "same_work_alias_echo" in audit["claim_units"][0]["risk_flags"]

    def test_04_selected_subset_without_comparators_flagged(self):
        manifest = _manifest(("S1", {"key": "window:one-origin", "origin_key": "url:single.org"}))
        prompt = "[S1] Only one framework was sampled in this subset."
        answer = "The sampled framework explains the observed signal [S1]."
        audit = audit_substantive_citations(answer, manifest, user_prompt=prompt, corpus_origin_count=4)
        kinds = {item["kind"] for item in audit["highest_risk_gaps"]}
        assert "single_perspective_subset" in kinds

    def test_05_supported_metadata_headings_plus_unsupported_factual_claims(self):
        manifest = _manifest(("S1", {"key": "window:source-title", "origin_key": "url:org.example"}))
        prompt = "[S1] Annual Report 2025."
        answer = (
            "# Overview [S1]\n"
            "Citations: [S1]\n"
            "The deployment cut failure rates by 90 percent across all regions."
        )
        audit = audit_substantive_citations(answer, manifest, user_prompt=prompt)
        assert audit["counts"]["non_claim_structure_excluded"] == 2
        assert audit["counts"]["eligible_factual_claims"] == 1
        assert "uncited_factual_claim" in audit["claim_units"][0]["risk_flags"]
        kinds = {item["kind"] for item in audit["highest_risk_gaps"]}
        assert "metadata_or_heading_only_support" in kinds

    def test_06_missing_delivered_anchor(self):
        manifest = _manifest(("P1", {"key": "position:q1", "anchor_resolved": False, "origin_key": "url:org.example"}))
        answer = "Retries must hold until worker state clears [P1]."
        audit = audit_substantive_citations(answer, manifest, user_prompt="")
        assert audit["claim_units"][0]["provenance_stages"]["delivered"] is False
        assert "missing_delivered_anchor" in audit["claim_units"][0]["risk_flags"]

    def test_07_explicit_abstention_preserved_without_penalty(self):
        manifest = _manifest(("S1", {"key": "window:partial", "origin_key": "url:org.example"}))
        prompt = "[S1] Partial benchmark run on Linux x86_64 only."
        answer = (
            "Linux x86_64 runs finished within 200ms [S1]. "
            "We cannot verify macOS ARM64 latency because it is missing from the retained sources."
        )
        audit = audit_substantive_citations(answer, manifest, user_prompt=prompt)
        assert audit["counts"]["abstention_statements"] == 1
        assert audit["counts"]["eligible_factual_claims"] == 1
        assert audit["original_answer_retained"] is True

    def test_08_correlation_vs_causation_extrapolation_flagged(self):
        manifest = _manifest(("S1", {"key": "window:obs", "origin_key": "url:obs.example"}))
        prompt = "[S1] Observational telemetry showed cache misses are correlated with higher retry depth."
        answer = "Cache misses directly cause retry depth failures [S1]."
        audit = audit_substantive_citations(answer, manifest, user_prompt=prompt)
        assert "causal_extrapolation_risk" in audit["claim_units"][0]["risk_flags"]

    def test_09_two_distinct_independent_origins_clean(self):
        manifest = _manifest(
            ("S1", {"key": "window:doi:10.1000/a", "observed_at": "2026-06-01", "origin_key": "url:lab-a.org"}),
            ("S2", {"key": "window:doi:10.1000/b", "observed_at": "2026-06-05", "origin_key": "url:lab-b.org"}),
        )
        prompt = (
            "[S1] Lab A observed deterministic replay parity in 2026.\n"
            "[S2] Lab B independently reproduced replay parity in 2026."
        )
        answer = "Both Lab A and Lab B measured replay parity in 2026 studies [S1, S2]."
        audit = audit_substantive_citations(answer, manifest, user_prompt=prompt, corpus_origin_count=2)
        assert audit["claim_units"][0]["risk_flags"] == []
        assert audit["independent_review_status"] == "not_performed"

    def test_10_plausible_unsupported_prose_and_checker_comparison(self):
        manifest = _manifest(("S1", {"key": "window:2023-obs", "observed_at": "2023-02-01", "origin_key": "url:org.example"}))
        prompt = "[S1] In 2023, observational tests associated queue spikes with disk latency."
        answer = (
            "Queue spikes directly cause disk crashes universally [S1].\n"
            "Automatic failover clears all queued jobs without operator review."
        )
        advisory_checks = {
            "results": [
                {
                    "alias": "S1",
                    "sentence": "Queue spikes directly cause disk crashes universally.",
                    "supported": True,  # deliberate advisory checker false positive!
                }
            ]
        }
        audit = audit_substantive_citations(answer, manifest, user_prompt=prompt, advisory_checks=advisory_checks)
        comparison = compare_checker_vs_checklist(audit, gold_labels={0: False, 1: False})
        assert comparison["checker_false_positives"] == 1
        assert comparison["checklist_flagged_unsupported"] == 2
        assert json.loads(json.dumps(audit))["counts"]["eligible_factual_claims"] == 2
