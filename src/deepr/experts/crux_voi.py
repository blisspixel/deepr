"""Crux table and Value-of-Information inquiry routing before consequential advice ($0)."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

CRUX_TABLE_SCHEMA_VERSION = "deepr-crux-table-v1"
CRUX_TABLE_KIND = "deepr.expert.crux_table"
DEFAULT_VOI_THRESHOLD = 0.05
ALLOWED_STAKES = ("low", "medium", "high")
_MAX_INQUIRIES = 3


@dataclass(frozen=True)
class CruxAssumption:
    """One model-proposed assumption whose resolution could shift a decision."""

    assumption_id: str
    statement: str
    p_true: float
    option_payoffs_if_true: Mapping[str, float]
    option_payoffs_if_false: Mapping[str, float]
    evidence_refs: tuple[str, ...] = ()
    local_lookup_query: str = ""
    verification_cost_usd: float = 0.0


def _require_finite_number(name: str, value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"{name} must be a finite number; got {value!r}")
    out = float(value)
    if not math.isfinite(out):
        raise ValueError(f"{name} must be finite; got {value!r}")
    return out


def _argmax_option(scores: Mapping[str, float], ordered_options: Sequence[str]) -> str:
    # Deterministic alphabetical tie-break on identical expected utilities.
    return min(ordered_options, key=lambda opt: (-scores[opt], opt))


def _validate_options(options: Sequence[str]) -> tuple[str, ...]:
    cleaned: list[str] = []
    seen: set[str] = set()
    for raw in options:
        opt = str(raw or "").strip()
        if not opt:
            raise ValueError("Decision options must be non-empty strings.")
        if opt in seen:
            raise ValueError(f"Duplicate decision option: {opt!r}")
        seen.add(opt)
        cleaned.append(opt)
    if len(cleaned) < 2:
        raise ValueError("At least two unique decision options are required to build a crux table.")
    return tuple(cleaned)


def _validate_assumption_payoffs(
    assumption_id: str,
    label: str,
    raw_payoffs: Mapping[str, float],
    options: Sequence[str],
) -> dict[str, float]:
    missing = [opt for opt in options if opt not in raw_payoffs]
    if missing:
        raise ValueError(f"Assumption {assumption_id!r} missing {label} payoff(s) for: {', '.join(missing)}")
    return {
        opt: _require_finite_number(f"assumption {assumption_id!r} {label}[{opt!r}]", raw_payoffs[opt])
        for opt in options
    }


def _score_assumption(
    item: CruxAssumption,
    options: Sequence[str],
) -> dict[str, Any]:
    aid = str(item.assumption_id or "").strip()
    stmt = str(item.statement or "").strip()
    if not aid:
        raise ValueError("Each assumption must have a non-empty assumption_id.")
    if not stmt:
        raise ValueError(f"Assumption {aid!r} must have a non-empty statement.")

    p = _require_finite_number(f"assumption {aid!r} p_true", item.p_true)
    if not (0.0 <= p <= 1.0):
        raise ValueError(f"Assumption {aid!r} p_true must be in [0, 1]; got {p}")
    v_cost = _require_finite_number(f"assumption {aid!r} verification_cost_usd", item.verification_cost_usd)
    if v_cost < 0.0:
        raise ValueError(f"Assumption {aid!r} verification_cost_usd must be >= 0; got {v_cost}")

    u_true = _validate_assumption_payoffs(aid, "option_payoffs_if_true", item.option_payoffs_if_true, options)
    u_false = _validate_assumption_payoffs(aid, "option_payoffs_if_false", item.option_payoffs_if_false, options)

    eu_by_option = {opt: p * u_true[opt] + (1.0 - p) * u_false[opt] for opt in options}
    baseline_best = _argmax_option(eu_by_option, options)
    best_if_true = _argmax_option(u_true, options)
    best_if_false = _argmax_option(u_false, options)

    eu_with_info = p * u_true[best_if_true] + (1.0 - p) * u_false[best_if_false]
    evpi = max(0.0, eu_with_info - eu_by_option[baseline_best])
    flips_decision = (best_if_true != best_if_false) and (evpi > 1e-12)
    flip_magnitude = abs(u_true[best_if_true] - u_true[baseline_best]) + abs(
        u_false[best_if_false] - u_false[baseline_best]
    )

    lookup = str(item.local_lookup_query or "").strip() or stmt
    refs = [str(ref).strip() for ref in item.evidence_refs if str(ref).strip()]
    return {
        "assumption_id": aid,
        "statement": stmt,
        "p_true": round(p, 6),
        "baseline_best_option": baseline_best,
        "best_if_true": best_if_true,
        "best_if_false": best_if_false,
        "evpi": round(evpi, 6),
        "flips_decision": flips_decision,
        "flip_magnitude": round(flip_magnitude, 6),
        "option_expected_utilities": {opt: round(val, 6) for opt, val in eu_by_option.items()},
        "evidence_refs": refs,
        "local_lookup_query": lookup,
        "verification_cost_usd": round(v_cost, 6),
    }


def build_crux_table(
    expert_name: str,
    decision_question: str,
    options: Sequence[str],
    assumptions: Sequence[CruxAssumption],
    *,
    stakes: str = "medium",
    voi_threshold: float = DEFAULT_VOI_THRESHOLD,
    conformal_status: str | None = None,
) -> dict[str, Any]:
    """Compute exact EVPI sensitivity cruxes and read-only S1 inquiry routing ($0)."""
    clean_expert = str(expert_name or "").strip()
    if not clean_expert:
        raise ValueError("expert_name must be a non-empty string.")
    clean_question = str(decision_question or "").strip()
    if not clean_question:
        raise ValueError("decision_question must be a non-empty string.")

    clean_stakes = str(stakes or "").strip().lower()
    if clean_stakes not in ALLOWED_STAKES:
        raise ValueError(f"stakes must be one of {ALLOWED_STAKES}; got {stakes!r}")

    threshold = _require_finite_number("voi_threshold", voi_threshold)
    if threshold < 0.0:
        raise ValueError(f"voi_threshold must be >= 0; got {threshold}")

    clean_conformal = (
        str(conformal_status).strip() if conformal_status is not None and str(conformal_status).strip() else None
    )
    clean_options = _validate_options(options)

    scored: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for item in assumptions:
        row = _score_assumption(item, clean_options)
        aid = str(row["assumption_id"])
        if aid in seen_ids:
            raise ValueError(f"Duplicate assumption_id: {aid!r}")
        seen_ids.add(aid)
        scored.append(row)

    scored.sort(key=lambda row: (-float(row["evpi"]), -float(row["flip_magnitude"]), str(row["assumption_id"])))
    has_flip = any(bool(row["flips_decision"]) for row in scored)
    max_evpi = max((float(row["evpi"]) for row in scored), default=0.0)

    if clean_stakes == "high" and (has_flip or clean_conformal == "abstain_all"):
        route = "abstain_or_gather_targeted_evidence"
    elif clean_stakes == "medium" and scored and max_evpi >= threshold:
        route = "abstain_or_gather_targeted_evidence"
    else:
        route = "proceed_with_explicit_caveats"

    inquiries: list[dict[str, Any]] = []
    for row in [r for r in scored if r["flips_decision"]][:_MAX_INQUIRIES]:
        query = str(row["local_lookup_query"])
        inquiries.append(
            {
                "assumption_id": row["assumption_id"],
                "evpi": row["evpi"],
                "query": query,
                "command_argv": [
                    "deepr",
                    "expert",
                    "consult",
                    clean_expert,
                    "--local",
                    "--allow-corpus-tools",
                    "-q",
                    query,
                ],
                "cost_usd": 0.0,
                "authorizes_spend": False,
            }
        )

    return {
        "schema_version": CRUX_TABLE_SCHEMA_VERSION,
        "kind": CRUX_TABLE_KIND,
        "contract": {
            "read_only": True,
            "writes_canonical_state": False,
            "semantic_verdict": False,
            "authorizes_spend": False,
            "cost_usd": 0.0,
        },
        "expert_name": clean_expert,
        "decision_question": clean_question,
        "stakes": clean_stakes,
        "voi_threshold": round(threshold, 6),
        "conformal_status": clean_conformal,
        "options": list(clean_options),
        "recommended_route": route,
        "has_decision_flipping_crux": has_flip,
        "max_evpi": round(max_evpi, 6),
        "cruxes": scored,
        "recommended_inquiries": inquiries,
    }


def build_crux_table_from_spec(expert_name: str, payload: Mapping[str, Any]) -> dict[str, Any]:
    """Validate a JSON crux-audit input specification and compute its crux table."""
    if not isinstance(payload, Mapping):
        raise ValueError("Crux specification must be a JSON object.")
    raw_options = payload.get("options")
    if not isinstance(raw_options, list):
        raise ValueError("'options' must be a list of option strings.")
    raw_assumptions = payload.get("assumptions")
    if not isinstance(raw_assumptions, list):
        raise ValueError("'assumptions' must be a list of assumption objects.")

    parsed_assumptions: list[CruxAssumption] = []
    for idx, raw in enumerate(raw_assumptions):
        if not isinstance(raw, Mapping):
            raise ValueError(f"assumptions[{idx}] must be a JSON object.")
        u_true = raw.get("option_payoffs_if_true")
        u_false = raw.get("option_payoffs_if_false")
        if not isinstance(u_true, Mapping) or not isinstance(u_false, Mapping):
            raise ValueError(
                f"assumptions[{idx}] must include option_payoffs_if_true and option_payoffs_if_false maps."
            )
        raw_refs = raw.get("evidence_refs") or ()
        if not isinstance(raw_refs, list | tuple):
            raise ValueError(f"assumptions[{idx}].evidence_refs must be a list when supplied.")
        parsed_assumptions.append(
            CruxAssumption(
                assumption_id=str(raw.get("assumption_id") or ""),
                statement=str(raw.get("statement") or ""),
                p_true=raw.get("p_true", -1.0),  # type: ignore[arg-type]
                option_payoffs_if_true=u_true,  # type: ignore[arg-type]
                option_payoffs_if_false=u_false,  # type: ignore[arg-type]
                evidence_refs=tuple(str(r) for r in raw_refs),
                local_lookup_query=str(raw.get("local_lookup_query") or ""),
                verification_cost_usd=raw.get("verification_cost_usd", 0.0),  # type: ignore[arg-type]
            )
        )

    raw_stakes = payload["stakes"] if "stakes" in payload else "medium"
    if not isinstance(raw_stakes, str):
        raise ValueError(f"stakes must be one of {ALLOWED_STAKES}; got {raw_stakes!r}")

    return build_crux_table(
        expert_name=expert_name,
        decision_question=str(payload.get("decision_question") or ""),
        options=[str(o) for o in raw_options],
        assumptions=parsed_assumptions,
        stakes=raw_stakes,
        voi_threshold=payload.get("voi_threshold", DEFAULT_VOI_THRESHOLD),  # type: ignore[arg-type]
        conformal_status=(str(payload["conformal_status"]) if payload.get("conformal_status") is not None else None),
    )


__all__ = [
    "ALLOWED_STAKES",
    "CRUX_TABLE_KIND",
    "CRUX_TABLE_SCHEMA_VERSION",
    "DEFAULT_VOI_THRESHOLD",
    "CruxAssumption",
    "build_crux_table",
    "build_crux_table_from_spec",
]
