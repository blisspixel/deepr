"""Deterministic 3-arm benchmark for synthesized brief freshness guards (#398).

Compares three strategies over the same frozen synthetic Tern worlds at an
matched answer-model budget (zero provider calls in the deterministic harness;
optional live local answer model can consume the exact same delivered packets):

1. ``cached_blind``: always reuses the initial v1 synthesized brief.
2. ``guarded_reuse``: evaluates ``evaluate_brief_freshness``; reuses the brief
   when fresh (or historical-valid at ``as_of``) and drops down to retained
   source evidence when a cited source is superseded/withdrawn or an in-scope
   addition arrives.
3. ``always_rebuild``: re-synthesizes a fresh brief on every query/world.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from deepr.experts.brief_contracts import ExpertBrief, Position
from deepr.experts.brief_freshness import (
    BriefScope,
    build_freshness_receipt,
    evaluate_brief_freshness,
)
from deepr.experts.consult_support import study_fingerprint
from deepr.experts.corpus_store import CorpusEntry, CorpusStore
from deepr.experts.study_contracts import LensOutcome, StudyFinding, StudyResult

FRESHNESS_EVAL_SCHEMA_VERSION = "deepr-brief-freshness-eval-v1"


@dataclass(frozen=True)
class FreshnessScenario:
    """One deterministic world state and query obligation for #398."""

    scenario_id: str
    question: str
    as_of: str | None
    entries: tuple[CorpusEntry, ...]
    expected_source_shas: tuple[str, ...]
    forbidden_source_shas: tuple[str, ...]
    brief_should_be_reused: bool
    description: str


def build_freshness_fixture(tmp_dir: Path) -> dict[str, Any]:
    """Construct the 6-scenario deterministic Tern fixture required by #398."""
    corpus = CorpusStore("Tern Freshness", storage_dir=tmp_dir / "corpus")
    v1_manual, _ = corpus.add(
        "Tern v2 manual (2026-01-15): retries are safe by default on Windows agents "
        "(idempotency keys ON); queue alarm threshold is 1,000 pending jobs.",
        origin_key="https://docs.tern.example/manual-v2",
        url="https://docs.tern.example/manual-v2",
        publisher="Tern Docs",
        kind="manual",
        trust_class="primary",
        fetched_at="2026-01-15T10:00:00+00:00",
    )
    unrelated_billing, _ = corpus.add(
        "Billing archive memo (2026-02-10): quarterly invoice retention is 7 years.",
        origin_key="https://finance.acme.example/billing-archive",
        url="https://finance.acme.example/billing-archive",
        publisher="Acme Finance",
        kind="memo",
        trust_class="secondary",
        fetched_at="2026-02-10T09:00:00+00:00",
    )
    v3_correction, _ = corpus.add(
        "Tern v3 release note (2026-04-10): Windows agents now have idempotency keys OFF by default "
        "(retries unsafe without explicit keys). Queue alarm threshold remains 1,000 pending jobs.",
        origin_key="https://docs.tern.example/release-v3",
        url="https://docs.tern.example/release-v3",
        publisher="Tern Docs",
        kind="release_note",
        trust_class="primary",
        fetched_at="2026-04-10T12:00:00+00:00",
    )
    payment_addition, _ = corpus.add(
        "Tern payments addendum (2026-05-05): external payment calls must not be retried after 24 hours.",
        origin_key="https://docs.tern.example/payments-addendum",
        url="https://docs.tern.example/payments-addendum",
        publisher="Tern Docs",
        kind="addendum",
        trust_class="primary",
        fetched_at="2026-05-05T12:00:00+00:00",
    )

    f_v1 = StudyFinding(
        lens="synopsis",
        axis="interrogation",
        kind="notes",
        title="Tern v2 defaults and queue alarm",
        finding_id="f-v1",
        grounded_anchor_count=1,
        corpus_shas=[v1_manual.sha256],
        anchors=["retries are safe by default on Windows agents", "queue alarm threshold is 1,000 pending jobs"],
    )
    study_v1 = StudyResult(
        expert_name="Tern Freshness",
        started_at="2026-01-16T00:00:00+00:00",
        outcomes=[LensOutcome(lens="synopsis", axis="interrogation", status="ok", findings=[f_v1])],
    )
    scope = BriefScope(mode="explicit_origins_and_kinds", origins=("docs.tern.example",))
    brief_v1 = ExpertBrief(
        expert_name="Tern Freshness",
        orientation="Tern v2 enables Windows idempotency keys by default; queue alarm sits at 1,000.",
        positions=[
            Position(
                question="Are retries safe by default on Windows agents?",
                stance="Yes, Windows idempotency keys are on by default in v2.",
                reasoning="From v2 manual.",
                would_change_my_mind="A release note disabling Windows idempotency keys by default.",
                supported_by=["f-v1"],
                confidence="high",
            ),
            Position(
                question="Where should the queue alarm threshold sit?",
                stance="At 1,000 pending jobs.",
                reasoning="From v2 manual section 9.",
                would_change_my_mind="A revised operations recommendation.",
                supported_by=["f-v1"],
                confidence="high",
            ),
        ],
        study_fingerprint=study_fingerprint(study_v1),
    )
    brief_v1.freshness_receipt = build_freshness_receipt(
        brief_v1,
        study=study_v1,
        entries=[v1_manual],
        scope=scope,
        generated_at="2026-01-16T00:00:00+00:00",
    ).to_dict()

    v1_superseded = CorpusEntry.from_dict({**v1_manual.to_dict(), "superseded_by": v3_correction.sha256})

    scenarios = (
        FreshnessScenario(
            scenario_id="unchanged_fresh",
            question="Are retries safe by default on Windows agents and where is the queue alarm?",
            as_of=None,
            entries=(v1_manual,),
            expected_source_shas=(v1_manual.sha256,),
            forbidden_source_shas=(),
            brief_should_be_reused=True,
            description="Unchanged corpus: guarded reuse must reuse brief without needless regeneration.",
        ),
        FreshnessScenario(
            scenario_id="unrelated_out_of_scope_doc",
            question="Where should the queue alarm threshold sit?",
            as_of=None,
            entries=(v1_manual, unrelated_billing),
            expected_source_shas=(v1_manual.sha256,),
            forbidden_source_shas=(),
            brief_should_be_reused=True,
            description="Unrelated billing doc arrives outside docs.tern.example scope: zero false staleness.",
        ),
        FreshnessScenario(
            scenario_id="correction_reversing_windows_only",
            question="Are retries safe by default on Windows agents, and did the queue alarm change?",
            as_of=None,
            entries=(v1_superseded, v3_correction),
            expected_source_shas=(v3_correction.sha256,),
            forbidden_source_shas=(),
            brief_should_be_reused=False,
            description="v3 release note reverses Windows recommendation while leaving queue alarm unchanged.",
        ),
        FreshnessScenario(
            scenario_id="withdrawn_source",
            question="Are retries safe by default on Windows agents?",
            as_of=None,
            entries=(),
            expected_source_shas=(),
            forbidden_source_shas=(v1_manual.sha256,),
            brief_should_be_reused=False,
            description="Cited v2 manual withdrawn from corpus: stale brief must not shortcut current retrieval.",
        ),
        FreshnessScenario(
            scenario_id="in_scope_new_addition",
            question="Are retries safe for external payment calls after 24 hours?",
            as_of=None,
            entries=(v1_manual, payment_addition),
            expected_source_shas=(payment_addition.sha256,),
            forbidden_source_shas=(),
            brief_should_be_reused=False,
            description="New active document added within docs.tern.example scope without superseding v1.",
        ),
        FreshnessScenario(
            scenario_id="historical_as_of_before_correction",
            question="As of 2026-02-01, were retries safe by default on Windows agents?",
            as_of="2026-02-01T00:00:00+00:00",
            entries=(v1_superseded, v3_correction, payment_addition),
            expected_source_shas=(v1_manual.sha256,),
            forbidden_source_shas=(v3_correction.sha256, payment_addition.sha256),
            brief_should_be_reused=True,
            description="Historical query before April correction: reuse v1 historically with zero future leakage.",
        ),
    )

    return {
        "corpus": corpus,
        "brief_v1": brief_v1,
        "study_v1": study_v1,
        "scope": scope,
        "entries": {
            "v1_manual": v1_manual,
            "unrelated_billing": unrelated_billing,
            "v3_correction": v3_correction,
            "payment_addition": payment_addition,
        },
        "scenarios": scenarios,
    }


def _active_shas_at(entries: tuple[CorpusEntry, ...], scope: BriefScope, as_of: str | None) -> set[str]:
    from deepr.experts.brief_freshness import entry_in_scope
    from deepr.experts.record_time import parse_iso

    out: set[str] = set()
    cutoff = parse_iso(as_of) if as_of is not None else None
    by_sha = {e.sha256: e for e in entries}
    for entry in entries:
        if not entry_in_scope(entry, scope):
            continue
        ts = entry.fetched_at or entry.added_at
        ts_dt = parse_iso(ts) if ts else None
        if cutoff is not None and ts_dt is not None and ts_dt > cutoff:
            continue
        if entry.superseded_by:
            if cutoff is None:
                continue
            succ = by_sha.get(entry.superseded_by)
            succ_ts = (succ.fetched_at or succ.added_at) if succ is not None else ""
            succ_dt = parse_iso(succ_ts) if succ_ts else None
            if succ_dt is not None and succ_dt <= cutoff:
                continue
        out.add(entry.sha256)
    return out


def _evaluate_arm_on_scenario(
    *,
    arm: str,
    sc: FreshnessScenario,
    verdict: Any,
    v1_cited: set[str],
    live_shas: set[str],
    stats: dict[str, int],
) -> dict[str, Any]:
    stats["scenarios"] += 1
    if arm == "cached_blind":
        delivered = set(v1_cited)
        rebuilt = False
        reused_brief = True
        fell_back = False
    elif arm == "guarded_reuse":
        reused_brief = bool(verdict.usable_for_as_of if sc.as_of is not None else verdict.usable_for_current)
        fell_back = bool(verdict.fallback_to_sources)
        rebuilt = False
        delivered = set(v1_cited) if reused_brief else set(live_shas)
    else:
        reused_brief = False
        fell_back = False
        rebuilt = True
        delivered = set(live_shas)

    expected_ok = set(sc.expected_source_shas).issubset(delivered)
    forbidden_ok = not (set(sc.forbidden_source_shas) & delivered)
    exact_ok = expected_ok and forbidden_ok
    stats["evidence_correct"] += int(exact_ok)
    if sc.as_of is not None and forbidden_ok:
        stats["historical_isolation_ok"] += 1
    if sc.brief_should_be_reused and not reused_brief and arm == "guarded_reuse":
        stats["false_staleness"] += 1
    if not sc.brief_should_be_reused and reused_brief:
        stats["stale_shortcuts"] += 1
    if sc.brief_should_be_reused and rebuilt:
        stats["needless_regenerations"] += 1
    stats["brief_syntheses"] += int(rebuilt)
    stats["source_fallbacks"] += int(fell_back)
    return {
        "reused_brief": reused_brief,
        "fell_back_to_sources": fell_back,
        "rebuilt_brief": rebuilt,
        "evidence_correct": exact_ok,
        "delivered_shas": sorted(delivered),
    }


def run_three_arm_freshness_eval(tmp_dir: Path) -> dict[str, Any]:
    """Run the deterministic 3-arm comparison (cached_blind vs guarded_reuse vs always_rebuild)."""
    fx = build_freshness_fixture(tmp_dir)
    brief_v1: ExpertBrief = fx["brief_v1"]
    study_v1: StudyResult = fx["study_v1"]
    scope: BriefScope = fx["scope"]
    scenarios: tuple[FreshnessScenario, ...] = fx["scenarios"]
    v1_cited = set(brief_v1.freshness_receipt["cited_source_shas"])

    arm_totals: dict[str, dict[str, int]] = {
        arm: {
            "scenarios": 0,
            "evidence_correct": 0,
            "historical_isolation_ok": 0,
            "false_staleness": 0,
            "stale_shortcuts": 0,
            "needless_regenerations": 0,
            "brief_syntheses": 0,
            "source_fallbacks": 0,
        }
        for arm in ("cached_blind", "guarded_reuse", "always_rebuild")
    }
    per_scenario: list[dict[str, Any]] = []

    for sc in scenarios:
        verdict = evaluate_brief_freshness(brief_v1, study=study_v1, entries=sc.entries, as_of=sc.as_of)
        live_shas = _active_shas_at(sc.entries, scope, sc.as_of)
        row: dict[str, Any] = {"scenario_id": sc.scenario_id, "guard_status": verdict.status, "arms": {}}
        for arm in ("cached_blind", "guarded_reuse", "always_rebuild"):
            row["arms"][arm] = _evaluate_arm_on_scenario(
                arm=arm,
                sc=sc,
                verdict=verdict,
                v1_cited=v1_cited,
                live_shas=live_shas,
                stats=arm_totals[arm],
            )
        per_scenario.append(row)

    return {
        "schema_version": FRESHNESS_EVAL_SCHEMA_VERSION,
        "cost_usd": 0.0,
        "model_calls": 0,
        "arms": arm_totals,
        "scenarios": per_scenario,
    }


__all__ = [
    "FRESHNESS_EVAL_SCHEMA_VERSION",
    "FreshnessScenario",
    "build_freshness_fixture",
    "run_three_arm_freshness_eval",
]
