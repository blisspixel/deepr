"""Tests for split-conformal abstention bounds, Murphy regimes, and next-action routing."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import jsonschema
import pytest

from deepr.core.contracts import Claim, ExpertManifest
from deepr.experts.calibration import measure_calibration
from deepr.experts.conformal_abstention import (
    CONFORMAL_ABSTENTION_SCHEMA_VERSION,
    classify_murphy_regime,
    clopper_pearson_upper,
    compute_split_conformal_abstention,
)
from deepr.experts.next_actions import build_expert_next_actions
from deepr.experts.profile import ExpertProfile


def _healthy_profile(name: str = "CalibrationExpert") -> ExpertProfile:
    now = datetime.now(UTC)
    return ExpertProfile(
        name=name,
        domain="statistical calibration",
        vector_store_id="vs_cal",
        last_knowledge_refresh=now,
        knowledge_cutoff_date=now - timedelta(days=2),
    )


def _healthy_manifest(name: str = "CalibrationExpert") -> ExpertManifest:
    return ExpertManifest(
        expert_name=name,
        domain="statistical calibration",
        claims=[Claim.create("Proper scoring rules separate discrimination from calibration.", "calibration", 0.85)],
    )


class TestClopperPearsonUpper:
    def test_zero_errors_matches_analytical_formula(self) -> None:
        for n in (1, 10, 30, 100):
            for delta in (0.01, 0.05, 0.10):
                expected = 1.0 - (delta ** (1.0 / n))
                assert clopper_pearson_upper(0, n, delta) == pytest.approx(expected, rel=1e-9, abs=1e-9)

    def test_empty_or_all_errors_returns_one(self) -> None:
        assert clopper_pearson_upper(0, 0, 0.05) == 1.0
        assert clopper_pearson_upper(25, 25, 0.05) == 1.0

    def test_monotone_in_errors_and_strictly_above_empirical_rate(self) -> None:
        n = 50
        delta = 0.05
        prev = clopper_pearson_upper(0, n, delta)
        for errors in (1, 5, 15, 30, 49):
            upper = clopper_pearson_upper(errors, n, delta)
            assert upper > errors / n
            assert upper > prev
            assert 0.0 < upper <= 1.0
            prev = upper

    def test_invalid_inputs_raise(self) -> None:
        with pytest.raises(ValueError, match="Invalid binomial counts"):
            clopper_pearson_upper(0, -1, 0.05)
        with pytest.raises(ValueError, match="Invalid binomial counts"):
            clopper_pearson_upper(5, 4, 0.05)
        with pytest.raises(ValueError, match="delta"):
            clopper_pearson_upper(1, 10, 1.0)
        with pytest.raises(ValueError, match="finite"):
            compute_split_conformal_abstention([(float("nan"), True)], alpha=0.1, delta=0.05)
        with pytest.raises(ValueError, match="finite"):
            compute_split_conformal_abstention([(float("inf"), False)], alpha=0.1, delta=0.05)


class TestSplitConformalAbstention:
    def test_small_sample_returns_insufficient_samples(self) -> None:
        pairs = [(0.9, True)] * 29
        report = compute_split_conformal_abstention(pairs, alpha=0.10, delta=0.05, min_samples=30)
        assert report.schema_version == CONFORMAL_ABSTENTION_SCHEMA_VERSION
        assert report.sample_size == 29
        assert report.guarantee_status == "insufficient_samples"
        assert report.recommended_threshold is None
        assert report.accepted_count == 0
        assert report.accepted_fraction == 0.0
        assert report.abstained_fraction == 1.0
        assert report.clopper_pearson_upper_error is None

    def test_separable_pairs_find_calibrated_threshold(self) -> None:
        # 40 clearly ungrounded claims at low confidence, 40 grounded claims at high confidence.
        pairs = [(0.25 + 0.002 * i, False) for i in range(40)] + [(0.80 + 0.004 * i, True) for i in range(40)]
        report = compute_split_conformal_abstention(pairs, alpha=0.10, delta=0.05, min_samples=30)
        assert report.guarantee_status == "calibrated_bound"
        assert report.recommended_threshold is not None
        assert 0.5 <= report.recommended_threshold <= 0.85
        assert report.accepted_count >= 35
        assert report.accepted_fraction > 0.4
        assert report.empirical_error_on_accepted == pytest.approx(0.0)
        assert report.clopper_pearson_upper_error is not None
        assert report.clopper_pearson_upper_error <= 0.10

    def test_ungrounded_pairs_trigger_abstain_all(self) -> None:
        # Even highest confidence bucket stays overwhelmingly ungrounded.
        pairs = [(0.60 + 0.01 * i, False) for i in range(35)] + [(0.96, True), (0.97, False)]
        report = compute_split_conformal_abstention(pairs, alpha=0.05, delta=0.05, min_samples=30)
        assert report.guarantee_status == "abstain_all"
        assert report.recommended_threshold is None
        assert report.accepted_count == 0
        assert report.abstained_fraction == pytest.approx(1.0)


class TestMurphyRegimeAndMeasureCalibration:
    def test_all_four_murphy_regimes(self) -> None:
        assert (
            classify_murphy_regime(
                sample_size=20,
                brier_reliability=0.01,
                brier_resolution=0.10,
                brier_uncertainty=0.25,
                brier_skill_score=0.5,
                min_samples=30,
            )
            == "insufficient_samples"
        )
        assert (
            classify_murphy_regime(
                sample_size=50,
                brier_reliability=0.09,
                brier_resolution=0.04,
                brier_uncertainty=0.25,
                brier_skill_score=-0.1,
            )
            == "miscalibrated_high_reliability_error"
        )
        assert (
            classify_murphy_regime(
                sample_size=50,
                brier_reliability=0.01,
                brier_resolution=0.005,
                brier_uncertainty=0.25,
                brier_skill_score=-0.02,
            )
            == "low_discrimination_low_resolution"
        )
        assert (
            classify_murphy_regime(
                sample_size=50,
                brier_reliability=0.01,
                brier_resolution=0.12,
                brier_uncertainty=0.25,
                brier_skill_score=0.45,
            )
            == "well_calibrated_discriminating"
        )

    def test_measure_calibration_populates_conformal_and_regime_across_sample_sizes(self) -> None:
        empty_report = measure_calibration([])
        assert empty_report.murphy_regime == "insufficient_samples"
        assert empty_report.conformal_abstention["guarantee_status"] == "insufficient_samples"

        small_report = measure_calibration([(0.8, True)] * 10)
        assert small_report.murphy_regime == "insufficient_samples"
        assert small_report.conformal_abstention["sample_size"] == 10
        assert small_report.conformal_abstention["guarantee_status"] == "insufficient_samples"

        rich_pairs = [(0.15 + 0.003 * i, False) for i in range(25)] + [(0.82 + 0.003 * i, True) for i in range(25)]
        rich_report = measure_calibration(rich_pairs, target_grounding=0.85)
        assert rich_report.murphy_regime == "well_calibrated_discriminating"
        assert rich_report.conformal_abstention["guarantee_status"] == "calibrated_bound"
        assert rich_report.conformal_abstention["alpha"] == pytest.approx(0.15)


class TestNextActionsCalibrationRouting:
    def _schema(self) -> dict[str, Any]:
        schema_path = Path(__file__).resolve().parents[3] / "docs" / "schemas" / "expert-next-v1.json"
        return json.loads(schema_path.read_text(encoding="utf-8"))

    @pytest.mark.parametrize(
        ("regime", "expected_action_id"),
        [
            ("miscalibrated_high_reliability_error", "recalibrate_confidence_bounds"),
            ("low_discrimination_low_resolution", "improve_evidence_discrimination"),
        ],
    )
    def test_murphy_regimes_route_action_and_validate_against_schema(
        self, regime: str, expected_action_id: str
    ) -> None:
        payload = build_expert_next_actions(
            _healthy_profile(),
            _healthy_manifest(),
            has_attested_blueprint=True,
            calibration_summary={
                "sample_size": 60,
                "murphy_regime": regime,
                "brier_reliability": 0.08,
                "brier_resolution": 0.01,
                "conformal_abstention": {
                    "guarantee_status": "abstain_all",
                    "recommended_threshold": None,
                    "accepted_fraction": 0.0,
                    "clopper_pearson_upper_error": None,
                },
            },
        )
        action_ids = [item["id"] for item in payload["next_actions"]]
        assert expected_action_id in action_ids
        assert "review_abstention_gate" in action_ids
        assert payload["evidence"]["calibration"]["murphy_regime"] == regime
        jsonschema.validate(instance=payload, schema=self._schema())

    def test_calibrated_bound_omits_remediation_actions_and_preserves_evidence(self) -> None:
        payload = build_expert_next_actions(
            _healthy_profile(),
            _healthy_manifest(),
            has_attested_blueprint=True,
            calibration_summary={
                "sample_size": 50,
                "murphy_regime": "well_calibrated_discriminating",
                "brier_reliability": 0.005,
                "brier_resolution": 0.14,
                "conformal_abstention": {
                    "guarantee_status": "calibrated_bound",
                    "recommended_threshold": 0.78,
                    "accepted_fraction": 0.64,
                    "clopper_pearson_upper_error": 0.09,
                },
            },
        )
        action_ids = [item["id"] for item in payload["next_actions"]]
        assert "recalibrate_confidence_bounds" not in action_ids
        assert "improve_evidence_discrimination" not in action_ids
        assert "review_abstention_gate" not in action_ids
        assert payload["evidence"]["calibration"]["conformal_abstention"]["recommended_threshold"] == pytest.approx(
            0.78
        )
        jsonschema.validate(instance=payload, schema=self._schema())
