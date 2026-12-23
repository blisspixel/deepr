"""Expert OKF export command."""

from __future__ import annotations

import json as _json
import sys
from pathlib import Path

import click

from deepr.cli.colors import console, print_error, print_header, print_key_value, print_success, print_warning
from deepr.cli.commands.semantic.experts import expert
from deepr.cli.validation import ExpertNotFound


def _load_expert_or_exit(name: str):
    from deepr.experts.profile import ExpertStore

    store = ExpertStore()
    profile = store.load(name)
    if not profile:
        raise ExpertNotFound(name)
    return store, profile


def _build_okf_corpus_or_exit(path: str):
    from deepr.experts.okf import build_okf_ingestion_units

    try:
        return build_okf_ingestion_units(Path(path))
    except ValueError as exc:
        print_error(str(exc))
        sys.exit(2)


def _choose_absorb_backend(local: bool, api: bool, model: str | None) -> tuple[bool, str | None, str]:
    if local or api or model is not None:
        return local, model, ""

    from deepr.backends.admission import TASK_CLASS_ABSORB
    from deepr.backends.waterfall import choose_maintenance_backend

    choice = choose_maintenance_backend(TASK_CLASS_ABSORB)
    if not choice.is_local:
        raise ValueError(f"No admitted local OKF absorb capacity is available: {choice.reason}")
    return True, choice.model, choice.reason


def _make_absorber_or_exit(profile, *, use_local: bool, model: str | None):
    from deepr.experts.report_absorber import DEFAULT_EXTRACTION_MODEL, ESTIMATED_EXTRACTION_COST, ReportAbsorber

    if not use_local:
        return ReportAbsorber(profile, model=model or DEFAULT_EXTRACTION_MODEL), f"~${ESTIMATED_EXTRACTION_COST:.2f}"

    from deepr.backends.local import ollama_chat_client, resolve_local_maintenance_model

    local_model = resolve_local_maintenance_model(profile, explicit_model=model)
    if not local_model:
        print_error("No local model available. Is Ollama running? Next: deepr capacity --probe")
        sys.exit(2)
    absorber = ReportAbsorber(profile, model=local_model, client=ollama_chat_client(), estimated_cost=0.0)
    return absorber, f"$0 (local model {local_model})"


def _absorber_accepts_source_catalog(absorber) -> bool:
    import inspect

    try:
        sig = inspect.signature(absorber.absorb)
    except (TypeError, ValueError):
        return True
    return "source_ref_catalog" in sig.parameters or any(
        param.kind == inspect.Parameter.VAR_KEYWORD for param in sig.parameters.values()
    )


def _record_okf_cost_error(exc, settled_so_far: float, profile, store) -> None:
    increment = settled_so_far + float(getattr(exc, "actual_cost", 0.0) or 0.0)
    if increment > 0:
        profile.total_research_cost += increment
        store.save(profile)
    print_error(str(exc))
    sys.exit(2)


def _pointer_counts(absorbed, absorber, *, dry_run: bool) -> list[int]:
    beliefs = getattr(getattr(absorber, "belief_store", None), "beliefs", {}) or {}
    counts: list[int] = []
    for claim in absorbed:
        refs = list(getattr(claim, "source_refs", ()) or ())
        if not refs and not dry_run:
            stored = beliefs.get(getattr(claim, "belief_id", ""))
            if stored is not None:
                refs = [ref for ref in stored.supporting_refs if str(ref).startswith("okf:") and "#" in str(ref)]
        counts.append(len(refs))
    return counts


def _summarize_okf_coverage(
    corpus,
    unit_records: list[dict[str, object]],
    absorbed: list[object],
    rejected: list[object],
    skipped_budget: list[dict[str, str]],
    absorber,
    *,
    dry_run: bool,
) -> dict[str, object]:
    skipped_base = [item.to_dict() for item in getattr(corpus, "skipped_concepts", ())]
    counts = _pointer_counts(absorbed, absorber, dry_run=dry_run)
    with_ptrs = sum(1 for n in counts if n > 0)
    refusals = sum(1 for item in rejected if getattr(item, "reason", "") == "missing_replayable_provenance")
    return {
        "concepts_total": getattr(corpus, "concept_count", 0),
        "concepts_read": sum(len(list(rec["concepts"])) for rec in unit_records),
        "concepts_skipped": [*skipped_base, *skipped_budget],
        "units_count": len(getattr(corpus, "units", ())),
        "units_absorbed": len(unit_records),
        "uncataloged_concepts": list(getattr(corpus, "uncataloged_concepts", ())),
        "candidates_per_unit": [
            {"unit_id": rec["unit_id"], "candidates": rec["candidates"], "concepts": rec["concepts"]}
            for rec in unit_records
        ],
        "admitted_per_unit": [
            {"unit_id": rec["unit_id"], "absorbed": rec["absorbed"], "flagged": rec["flagged"]} for rec in unit_records
        ],
        "pointers_per_belief": {
            "beliefs_with_pointers": with_ptrs,
            "min": min(counts) if counts else 0,
            "max": max(counts) if counts else 0,
            "avg": round(sum(counts) / len(counts), 3) if counts else 0.0,
            "total": sum(counts),
        },
        "missing_provenance_refusals": refusals,
    }


def _aggregate_okf_unit_results(
    *,
    corpus,
    absorber,
    profile,
    dry_run: bool,
    budget: float,
    raw_results: list[tuple[object, object]],
    unit_records: list[dict[str, object]],
    skipped_budget: list[dict[str, str]],
    estimated_total: float,
    settled_total: float,
):
    from deepr.experts.report_absorber import AbsorptionResult

    coverage = _summarize_okf_coverage(
        corpus,
        unit_records,
        [claim for _, res in raw_results for claim in list(getattr(res, "absorbed", ()) or ())],
        [rej for _, res in raw_results for rej in list(getattr(res, "rejected", ()) or ())],
        skipped_budget,
        absorber,
        dry_run=dry_run,
    )
    if len(raw_results) == 1 and not skipped_budget and not isinstance(raw_results[0][1], AbsorptionResult):
        single = raw_results[0][1]
        single._okf_coverage = coverage  # type: ignore[attr-defined]
        return single

    combined = AbsorptionResult(
        expert_name=profile.name,
        report_id=corpus.report_id,
        dry_run=dry_run,
        total_candidates=sum(int(getattr(res, "total_candidates", 0) or 0) for _, res in raw_results),
        absorbed=[claim for _, res in raw_results for claim in list(getattr(res, "absorbed", ()) or ())],
        rejected=[rej for _, res in raw_results for rej in list(getattr(res, "rejected", ()) or ())],
        flagged=[flag for _, res in raw_results for flag in list(getattr(res, "flagged", ()) or ())],
        insufficient=[item for _, res in raw_results for item in list(getattr(res, "insufficient", ()) or ())],
        grounding_flagged=[
            item for _, res in raw_results for item in list(getattr(res, "grounding_flagged", ()) or ())
        ],
        checker_trace=[item for _, res in raw_results for item in list(getattr(res, "checker_trace", ()) or ())],
        estimated_cost=estimated_total,
        actual_cost=settled_total,
        budget=budget,
        contradictions_refuted=sum(int(getattr(res, "contradictions_refuted", 0) or 0) for _, res in raw_results),
        merges_blocked=sum(int(getattr(res, "merges_blocked", 0) or 0) for _, res in raw_results),
    )
    combined._okf_coverage = coverage  # type: ignore[attr-defined]
    return combined


def _run_single_okf_corpus_or_exit(
    absorber, corpus, *, min_confidence: float, dry_run: bool, budget: float, profile, store
):
    import asyncio

    from deepr.experts.report_absorber import ReportAbsorberCostError, ReportAbsorberError

    try:
        return asyncio.run(
            absorber.absorb(
                corpus.report_id,
                corpus.report_text,
                min_confidence=min_confidence,
                dry_run=dry_run,
                budget=budget,
            )
        )
    except ReportAbsorberCostError as exc:
        _record_okf_cost_error(exc, 0.0, profile, store)
    except ReportAbsorberError as exc:
        print_error(str(exc))
        sys.exit(2)
    except Exception as exc:
        print_error(f"OKF absorption failed: {exc}")
        sys.exit(1)


def _unit_absorb_kwargs(unit, *, accepts_catalog: bool, min_confidence: float, dry_run: bool, remaining: float):
    from deepr.experts.report_absorber import ReportAbsorberError

    kwargs: dict[str, object] = {
        "min_confidence": min_confidence,
        "dry_run": dry_run,
        "budget": remaining,
    }
    if unit.source_ref_catalog is not None:
        if not accepts_catalog:
            raise ReportAbsorberError("absorber does not support source_ref_catalog")
        kwargs["source_ref_catalog"] = unit.source_ref_catalog
    elif accepts_catalog:
        kwargs["source_ref_catalog"] = None
    return kwargs


def _append_over_budget_skips(units, start_index: int, skipped_budget: list[dict[str, str]]) -> None:
    for rem_unit in units[start_index:]:
        for cpath in rem_unit.concept_paths:
            skipped_budget.append({"path": cpath, "reason": "over_budget"})


def _record_partial_okf_failure(settled_total: float, profile, store, message: str, code: int) -> None:
    if settled_total > 0:
        profile.total_research_cost += settled_total
        store.save(profile)
    print_error(message)
    sys.exit(code)


async def _absorb_okf_units_async(
    absorber,
    units,
    *,
    min_confidence: float,
    dry_run: bool,
    budget: float,
    absorber_estimated_cost,
    absorption_result_cost,
):
    accepts_catalog = _absorber_accepts_source_catalog(absorber)
    unit_estimate = absorber_estimated_cost(absorber)
    state: dict[str, object] = {
        "settled_total": 0.0,
        "estimated_total": 0.0,
        "raw_results": [],
        "unit_records": [],
        "skipped_budget": [],
    }
    try:
        for index, unit in enumerate(units):
            settled_total = float(state["settled_total"])  # type: ignore[arg-type]
            remaining = max(float(budget) - settled_total, 0.0)
            if unit_estimate > 0 and remaining + 1e-12 < unit_estimate:
                _append_over_budget_skips(units, index, state["skipped_budget"])  # type: ignore[arg-type]
                break
            kwargs = _unit_absorb_kwargs(
                unit,
                accepts_catalog=accepts_catalog,
                min_confidence=min_confidence,
                dry_run=dry_run,
                remaining=remaining,
            )
            unit_res = await absorber.absorb(unit.report_id, unit.report_text, **kwargs)
            state["raw_results"].append((unit, unit_res))  # type: ignore[attr-defined]
            state["settled_total"] = settled_total + absorption_result_cost(unit_res)
            state["estimated_total"] = float(state["estimated_total"]) + float(  # type: ignore[arg-type]
                getattr(unit_res, "estimated_cost", 0.0) or 0.0
            )
            state["unit_records"].append(  # type: ignore[attr-defined]
                {
                    "unit_id": unit.unit_id,
                    "concepts": list(unit.concept_paths),
                    "candidates": int(getattr(unit_res, "total_candidates", 0) or 0),
                    "absorbed": len(list(getattr(unit_res, "absorbed", ()) or ())),
                    "flagged": len(list(getattr(unit_res, "flagged", ()) or ())),
                }
            )
    except Exception as exc:
        state["error"] = exc
    return state


def _run_okf_units_loop(
    absorber,
    units,
    *,
    min_confidence: float,
    dry_run: bool,
    budget: float,
    profile,
    store,
):
    import asyncio

    from deepr.experts.report_absorber import (
        ReportAbsorberCostError,
        ReportAbsorberError,
        absorber_estimated_cost,
        absorption_result_cost,
    )

    state = asyncio.run(
        _absorb_okf_units_async(
            absorber,
            units,
            min_confidence=min_confidence,
            dry_run=dry_run,
            budget=budget,
            absorber_estimated_cost=absorber_estimated_cost,
            absorption_result_cost=absorption_result_cost,
        )
    )
    settled_total = float(state["settled_total"])  # type: ignore[arg-type]
    error = state.get("error")
    if error is not None:
        if isinstance(error, ReportAbsorberCostError):
            _record_okf_cost_error(error, settled_total, profile, store)
        elif isinstance(error, ReportAbsorberError):
            _record_partial_okf_failure(settled_total, profile, store, str(error), 2)
        else:
            _record_partial_okf_failure(settled_total, profile, store, f"OKF absorption failed: {error}", 1)

    return (
        state["raw_results"],
        state["unit_records"],
        state["skipped_budget"],
        state["estimated_total"],
        settled_total,
    )


def _run_okf_absorb_or_exit(
    absorber,
    corpus,
    *,
    min_confidence: float,
    dry_run: bool,
    budget: float,
    profile,
    store,
):
    units = getattr(corpus, "units", None)
    if units is None:
        return _run_single_okf_corpus_or_exit(
            absorber,
            corpus,
            min_confidence=min_confidence,
            dry_run=dry_run,
            budget=budget,
            profile=profile,
            store=store,
        )

    if not units:
        return _aggregate_okf_unit_results(
            corpus=corpus,
            absorber=absorber,
            profile=profile,
            dry_run=dry_run,
            budget=budget,
            raw_results=[],
            unit_records=[],
            skipped_budget=[],
            estimated_total=0.0,
            settled_total=0.0,
        )

    raw_results, unit_records, skipped_budget, estimated_total, settled_total = _run_okf_units_loop(
        absorber,
        units,
        min_confidence=min_confidence,
        dry_run=dry_run,
        budget=budget,
        profile=profile,
        store=store,
    )
    return _aggregate_okf_unit_results(
        corpus=corpus,
        absorber=absorber,
        profile=profile,
        dry_run=dry_run,
        budget=budget,
        raw_results=raw_results,
        unit_records=unit_records,
        skipped_budget=skipped_budget,
        estimated_total=estimated_total,
        settled_total=settled_total,
    )


def _settle_okf_absorption(store, profile, result) -> None:
    from deepr.experts.knowledge_freshness import advance_from_absorption
    from deepr.experts.report_absorber import absorption_result_cost

    settled_cost = absorption_result_cost(result)
    if settled_cost > 0:
        profile.total_research_cost += settled_cost
    knowledge_changed = advance_from_absorption(profile, result)
    if settled_cost > 0 or knowledge_changed:
        store.save(profile)


def _emit_okf_absorption(profile, corpus, result, coverage: dict[str, object] | None = None) -> None:
    print_header(f"Absorb OKF into {profile.name}")
    if result.dry_run:
        console.print("[warning]DRY RUN[/warning] - nothing written")
    print_key_value("OKF concepts", str(corpus.concept_count))
    if coverage is not None:
        print_key_value("Extraction units", str(coverage.get("units_absorbed", 0)))
        print_key_value("Concepts read", str(coverage.get("concepts_read", 0)))
        ptrs = coverage.get("pointers_per_belief") or {}
        if isinstance(ptrs, dict):
            print_key_value("Replayable pointers", str(ptrs.get("total", 0)))
    print_key_value("Candidates", str(result.total_candidates))
    print_key_value("Absorbed", str(len(result.absorbed)))
    print_key_value("Flagged contradictions", str(len(result.flagged)))
    print_key_value("Report id", corpus.report_id)
    if not result.dry_run and (result.absorbed or result.flagged):
        print_success("OKF source passed through the verified absorb gate.")
    elif not result.absorbed and not result.flagged:
        print_warning("No OKF claims were absorbed.")


@expert.command(name="export-okf")
@click.argument("name")
@click.argument("output", type=click.Path(file_okay=False))
@click.option(
    "--force",
    is_flag=True,
    help="Replace the complete dedicated export root even when ownership or content checks fail",
)
@click.option("--llms/--no-llms", "include_llms", default=True, show_default=True, help="Emit llms.txt discovery file")
@click.option("--json", "json_output", is_flag=True, help="Emit the export result as JSON")
def export_okf(name: str, output: str, force: bool, include_llms: bool, json_output: bool):
    """Export an expert as a portable OKF 0.2 Markdown bundle.

    The export is a regenerated derived view over the structured belief store,
    event log, typed edges, gaps, and contested claims. It never becomes the
    source of truth and never spends money. The output is a dedicated generated
    directory. Do not store hand maintained files inside it.

    EXAMPLES:
      deepr expert export-okf "AI Strategy Expert" ./okf/ai-strategy
      deepr expert export-okf "AI Strategy Expert" ./okf/ai-strategy --json
    """
    from deepr.experts.beliefs import BeliefStore
    from deepr.experts.okf import build_okf_bundle, write_okf_bundle
    from deepr.experts.okf_contract import OKF_VERSION
    from deepr.experts.profile import ExpertStore

    store = ExpertStore()
    profile = store.load(name)
    if not profile:
        raise ExpertNotFound(name)

    bundle = build_okf_bundle(
        profile,
        BeliefStore(profile.name),
        include_llms=include_llms,
    )
    try:
        result = write_okf_bundle(bundle, Path(output), force=force)
    except ValueError as exc:
        print_error(str(exc))
        sys.exit(2)

    if json_output:
        click.echo(_json.dumps(result.to_dict(), indent=2))
        return

    print_header(f"OKF export: {profile.name}")
    print_key_value("OKF version", OKF_VERSION)
    print_key_value("Output", str(result.output_dir))
    print_key_value("Concepts", str(result.concept_count))
    print_key_value("Gaps", str(result.gap_count))
    print_key_value("Events", str(result.event_count))
    print_key_value("Open contested claims", str(result.contested_count))
    print_key_value("Files", str(len(result.files)))
    print_success("OKF bundle written.")
    console.print("[muted]Derived view. Regenerate any time; the belief store stays canonical.[/muted]")


@expert.command(name="absorb-okf")
@click.argument("name")
@click.argument("path", type=click.Path(exists=True))
@click.option(
    "--min-confidence",
    type=float,
    default=0.6,
    show_default=True,
    help="Drop candidate claims the OKF source supports more weakly than this",
)
@click.option("--model", default=None, help="Override the extraction model")
@click.option(
    "--budget",
    type=click.FloatRange(min=0.0, min_open=True),
    default=0.10,
    show_default=True,
    help="Hard ceiling across extraction and dynamically routed semantic verdicts",
)
@click.option("--dry-run", is_flag=True, help="Preview what would be absorbed; write nothing")
@click.option("--local", is_flag=True, help="Force extraction on the local Ollama model at $0")
@click.option("--api", is_flag=True, help="Force the metered API even if a local model is admitted")
@click.option("--yes", "-y", is_flag=True, help="Skip the confirmation prompt")
@click.option("--json", "json_output", is_flag=True, help="Emit the structured absorption result as JSON")
def absorb_okf(
    name: str,
    path: str,
    min_confidence: float,
    model: str | None,
    budget: float,
    dry_run: bool,
    local: bool,
    api: bool,
    yes: bool,
    json_output: bool,
):
    """Absorb an OKF bundle through Deepr's verified report absorber.

    Parses OKF concept Markdown and frontmatter into a synthetic source report,
    then routes that text through the same extraction, grounding, dedup, and
    contradiction gates used by `deepr expert absorb`. The bundle is never
    trusted as authoritative state.

    EXAMPLES:
      deepr expert absorb-okf "AI Strategy Expert" ./okf/ai-strategy --dry-run
      deepr expert absorb-okf "AI Strategy Expert" ./okf/ai-strategy --local -y
    """
    if local and api:
        print_error("Use either --local or --api, not both.")
        sys.exit(2)

    store, profile = _load_expert_or_exit(name)
    corpus = _build_okf_corpus_or_exit(path)
    try:
        use_local, model, selection_note = _choose_absorb_backend(local, api, model)
    except ValueError as exc:
        print_error(str(exc))
        print_error("Use --api only when metered capacity is intentionally authorized.")
        sys.exit(2)
    absorber, cost_note = _make_absorber_or_exit(profile, use_local=use_local, model=model)
    from deepr.experts.report_absorber import absorber_estimated_cost

    if absorber_estimated_cost(absorber) > 0:
        cost_note = f"{cost_note}; hard run ceiling ${budget:.2f}"
    if selection_note and not json_output:
        console.print(f"[muted]{selection_note}[/muted]")

    if not yes:
        intent = "preview (writes nothing)" if dry_run else f"absorb OKF into '{name}'"
        units = getattr(corpus, "units", None)
        if units is not None:
            prompt = (
                f"Run extraction ({cost_note}) across {len(units)} unit(s) "
                f"({getattr(corpus, 'concept_count', 0)} concept(s)) and {intent}?"
            )
        else:
            prompt = f"Run extraction ({cost_note}) and {intent}?"
        if not click.confirm(prompt, default=False):
            print_warning("Cancelled.")
            sys.exit(0)

    result = _run_okf_absorb_or_exit(
        absorber,
        corpus,
        min_confidence=min_confidence,
        dry_run=dry_run,
        budget=budget,
        profile=profile,
        store=store,
    )

    _settle_okf_absorption(store, profile, result)

    coverage = getattr(result, "_okf_coverage", None)
    if coverage is None:
        coverage = _summarize_okf_coverage(
            corpus,
            [],
            list(getattr(result, "absorbed", ()) or ()),
            list(getattr(result, "rejected", ()) or ()),
            [],
            absorber,
            dry_run=dry_run,
        )
    payload = {"okf": corpus.to_dict(), "absorption": result.to_dict(), "coverage": coverage}
    if json_output:
        click.echo(_json.dumps(payload, indent=2))
        return

    _emit_okf_absorption(profile, corpus, result, coverage=coverage)
