"""Split-conformal selective abstention and Murphy regime classification ($0)."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

CONFORMAL_ABSTENTION_SCHEMA_VERSION = "deepr-conformal-abstention-v1"
MIN_CONFORMAL_CALIBRATION_SAMPLES = 30
_BISECTION_STEPS = 64


def _validate_rates(alpha: float, delta: float, min_samples: int) -> None:
    if isinstance(alpha, bool) or not math.isfinite(alpha) or not (0.0 < alpha < 1.0):
        raise ValueError(f"alpha must be a finite number in (0, 1); got {alpha}")
    if isinstance(delta, bool) or not math.isfinite(delta) or not (0.0 < delta < 1.0):
        raise ValueError(f"delta must be a finite number in (0, 1); got {delta}")
    if isinstance(min_samples, bool) or min_samples < 1:
        raise ValueError(f"min_samples must be >= 1; got {min_samples}")


def _binomial_cdf(k: int, n: int, p: float) -> float:
    """Exact P(Binomial(n, p) <= k) using log-gamma without SciPy."""
    if k < 0:
        return 0.0
    if k >= n or p <= 0.0:
        return 1.0
    if p >= 1.0:
        return 0.0
    log_p = math.log(p)
    log_q = math.log1p(-p)
    log_n_fact = math.lgamma(n + 1)
    total = 0.0
    for j in range(k + 1):
        log_term = log_n_fact - math.lgamma(j + 1) - math.lgamma(n - j + 1) + j * log_p + (n - j) * log_q
        total += math.exp(log_term)
    return min(1.0, max(0.0, total))


def clopper_pearson_upper(errors: int, total: int, delta: float) -> float:
    """Exact one-sided (1 - delta) Clopper-Pearson upper confidence bound on error rate."""
    if errors < 0 or total < 0 or errors > total:
        raise ValueError(f"Invalid binomial counts: errors={errors}, total={total}")
    if not (0.0 < delta < 1.0):
        raise ValueError(f"delta must be in (0, 1); got {delta}")
    if total == 0 or errors >= total:
        return 1.0
    if errors == 0:
        return float(1.0 - (delta ** (1.0 / total)))
    lo = errors / total
    hi = 1.0
    for _ in range(_BISECTION_STEPS):
        mid = 0.5 * (lo + hi)
        if _binomial_cdf(errors, total, mid) > delta:
            lo = mid
        else:
            hi = mid
    return hi


def _split_conformal_quantile(supported_scores: Sequence[float], alpha: float) -> float | None:
    if not supported_scores:
        return None
    nonconformity = sorted(1.0 - p for p in supported_scores)
    m = len(nonconformity)
    rank = min(m, max(1, math.ceil((m + 1) * (1.0 - alpha))))
    return nonconformity[rank - 1]


@dataclass(frozen=True)
class ConformalAbstentionReport:
    """Finite-sample selective abstention analysis over labeled calibration pairs."""

    sample_size: int
    alpha: float
    delta: float
    min_samples: int
    guarantee_status: str  # insufficient_samples | calibrated_bound | abstain_all
    recommended_threshold: float | None
    conformal_quantile: float | None
    accepted_count: int
    accepted_fraction: float
    abstained_fraction: float
    empirical_error_on_accepted: float | None
    clopper_pearson_upper_error: float | None
    notes: list[str] = field(default_factory=list)
    schema_version: str = CONFORMAL_ABSTENTION_SCHEMA_VERSION

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "sample_size": self.sample_size,
            "alpha": round(self.alpha, 4),
            "delta": round(self.delta, 4),
            "min_samples": self.min_samples,
            "guarantee_status": self.guarantee_status,
            "recommended_threshold": (
                round(self.recommended_threshold, 4) if self.recommended_threshold is not None else None
            ),
            "conformal_quantile": (round(self.conformal_quantile, 4) if self.conformal_quantile is not None else None),
            "accepted_count": self.accepted_count,
            "accepted_fraction": round(self.accepted_fraction, 4),
            "abstained_fraction": round(self.abstained_fraction, 4),
            "empirical_error_on_accepted": (
                round(self.empirical_error_on_accepted, 4) if self.empirical_error_on_accepted is not None else None
            ),
            "clopper_pearson_upper_error": (
                round(self.clopper_pearson_upper_error, 4) if self.clopper_pearson_upper_error is not None else None
            ),
            "notes": list(self.notes),
        }


def compute_split_conformal_abstention(
    pairs: Sequence[tuple[float, bool]],
    *,
    alpha: float = 0.10,
    delta: float = 0.05,
    min_samples: int = MIN_CONFORMAL_CALIBRATION_SAMPLES,
) -> ConformalAbstentionReport:
    """Derive a selective-abstention threshold bounded by Clopper-Pearson risk control ($0)."""
    _validate_rates(alpha, delta, min_samples)
    cleaned: list[tuple[float, bool]] = []
    for p, g in pairs:
        if isinstance(p, bool):
            raise ValueError(f"pair confidence must be a finite number; got {p!r}")
        p_val = float(p)
        if not math.isfinite(p_val):
            raise ValueError(f"pair confidence must be finite; got {p!r}")
        cleaned.append((max(0.0, min(1.0, p_val)), bool(g)))
    n = len(cleaned)
    conformal_q = _split_conformal_quantile([p for p, g in cleaned if g], alpha)

    if n < min_samples:
        return ConformalAbstentionReport(
            sample_size=n,
            alpha=alpha,
            delta=delta,
            min_samples=min_samples,
            guarantee_status="insufficient_samples",
            recommended_threshold=None,
            conformal_quantile=conformal_q,
            accepted_count=0,
            accepted_fraction=0.0,
            abstained_fraction=1.0 if n > 0 else 0.0,
            empirical_error_on_accepted=None,
            clopper_pearson_upper_error=None,
            notes=[
                f"sample_size={n} < min_samples={min_samples}; split-conformal abstention requires "
                f"at least {min_samples} labeled observations."
            ],
        )

    best: tuple[float, int, float, float] | None = None
    for tau in sorted({p for p, _ in cleaned}, reverse=True):
        accepted = [(p, g) for p, g in cleaned if p >= tau]
        m = len(accepted)
        errs = sum(1 for _, g in accepted if not g)
        ucb = clopper_pearson_upper(errs, m, delta)
        if ucb <= alpha:
            # Scan descending thresholds and overwrite with each qualifying lower threshold
            # so coverage is maximized while staying inside the Clopper-Pearson error cap.
            best = (tau, m, errs / m, ucb)

    if best is None:
        return ConformalAbstentionReport(
            sample_size=n,
            alpha=alpha,
            delta=delta,
            min_samples=min_samples,
            guarantee_status="abstain_all",
            recommended_threshold=None,
            conformal_quantile=conformal_q,
            accepted_count=0,
            accepted_fraction=0.0,
            abstained_fraction=1.0,
            empirical_error_on_accepted=None,
            clopper_pearson_upper_error=None,
            notes=[
                f"No confidence cutoff satisfies Clopper-Pearson upper error <= {alpha:.2f} at delta={delta:.2f}; "
                "abstain or collect more labeled calibration evidence."
            ],
        )

    tau_star, accepted_count, empirical_err, ucb_star = best
    accepted_frac = accepted_count / n
    return ConformalAbstentionReport(
        sample_size=n,
        alpha=alpha,
        delta=delta,
        min_samples=min_samples,
        guarantee_status="calibrated_bound",
        recommended_threshold=tau_star,
        conformal_quantile=conformal_q,
        accepted_count=accepted_count,
        accepted_fraction=accepted_frac,
        abstained_fraction=max(0.0, 1.0 - accepted_frac),
        empirical_error_on_accepted=empirical_err,
        clopper_pearson_upper_error=ucb_star,
        notes=[],
    )


def classify_murphy_regime(
    *,
    sample_size: int,
    brier_reliability: float,
    brier_resolution: float,
    brier_uncertainty: float,
    brier_skill_score: float | None,
    min_samples: int = MIN_CONFORMAL_CALIBRATION_SAMPLES,
) -> str:
    """Classify calibration vs discrimination quality from Murphy (1973) Brier decomposition."""
    if sample_size < min_samples:
        return "insufficient_samples"
    if brier_reliability >= 0.03 or (brier_uncertainty > 0.0 and brier_reliability >= 0.25 * brier_uncertainty):
        return "miscalibrated_high_reliability_error"
    if brier_uncertainty <= 0.0 or brier_resolution < 0.10 * brier_uncertainty:
        return "low_discrimination_low_resolution"
    if brier_skill_score is not None and brier_skill_score <= 0.05:
        return "low_discrimination_low_resolution"
    return "well_calibrated_discriminating"


__all__ = [
    "CONFORMAL_ABSTENTION_SCHEMA_VERSION",
    "MIN_CONFORMAL_CALIBRATION_SAMPLES",
    "ConformalAbstentionReport",
    "classify_murphy_regime",
    "clopper_pearson_upper",
    "compute_split_conformal_abstention",
]
