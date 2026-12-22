"""Inspectable linked knowledge, $0 linting, and strict S2 history replay."""

from __future__ import annotations

import json
from pathlib import Path

import click

from deepr.cli.commands.semantic.experts import expert
from deepr.cli.validation import ExpertNotFound
from deepr.experts.beliefs import BeliefStore
from deepr.experts.brief_freshness import evaluate_brief_freshness
from deepr.experts.consult_context import load_brief, load_study
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.expert_layout import part_in
from deepr.experts.historical_evidence import diff_historical_evidence, pack_historical_evidence
from deepr.experts.knowledge_linter import lint_expert_directory
from deepr.experts.knowledge_wiki import write_knowledge_view
from deepr.experts.paths import canonical_expert_dir, expert_slug
from deepr.experts.playbooks import load_playbooks
from deepr.experts.portable_brief import export_portable_brief, plan_portable_brief_export
from deepr.experts.position_ledger import load_ledger
from deepr.experts.positions_export import (
    DEFAULT_MAX_CHARS,
    DEFAULT_MAX_POSITIONS,
    build_current_positions_view,
    write_current_positions_view,
)
from deepr.experts.profile import ExpertStore


def render_expert_knowledge(name: str):
    """Regenerate an existing expert's view without research or inference."""
    directory = canonical_expert_dir(name)
    study = load_study(part_in(directory, "noticed"))
    brief = load_brief(part_in(directory, "hold_current"))
    if study is None or brief is None:
        raise ValueError("A readable study and brief are required; a profile alone has no knowledge to project.")
    if expert_slug(study.expert_name) != expert_slug(name):
        raise ValueError("The saved study belongs to another expert.")
    history = load_ledger(part_in(directory, "hold_history"), expert_name=study.expert_name)
    playbooks = [pb.to_dict() for pb in load_playbooks(name, directory=directory)]
    store = CorpusStore(name)
    return write_knowledge_view(
        directory,
        study=study,
        brief=brief,
        entries=store.active_entries(),
        history=history.to_dict(),
        playbooks=playbooks or None,
        replaced=store.replaced_sources(),
    )


@expert.command(name="knowledge")
@click.argument("name")
def expert_knowledge(name: str) -> None:
    """Build linked Markdown pages and their evidence graph ($0, no model).

    View concepts, research, reasoned positions, sources, and recorded history.
    Generated pages preserve earlier views and do not certify advice quality.
    """
    profile = ExpertStore().load(name)
    if profile is None:
        raise ExpertNotFound(name)
    try:
        path = render_expert_knowledge(profile.name)
    except (OSError, ValueError) as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo(f"Linked knowledge: {path}")


@expert.command(name="lint")
@click.argument("name")
@click.option("--json", "json_output", is_flag=True, help="Emit structured JSON lint report and diff pack")
def expert_lint(name: str, json_output: bool) -> None:
    """Audit retained knowledge stores for structural and provenance defects ($0, read-only)."""
    profile = ExpertStore().load(name)
    if profile is None:
        raise ExpertNotFound(name)
    report = lint_expert_directory(profile.name)
    payload = report.to_dict()
    if json_output:
        click.echo(json.dumps(payload, indent=2, sort_keys=True))
        return
    counts = payload["counts_by_severity"]
    click.echo(
        f"Knowledge lint for {profile.name}: "
        f"{counts['error']} error(s), {counts['warning']} warning(s), {counts['info']} info ($0, read-only)"
    )
    for finding in payload["findings"]:
        click.echo(
            f"  [{finding['severity']}] {finding['code']} ({finding['target_kind']}:{finding['target_id']}): {finding['message']}"
        )


@expert.command(name="history-pack")
@click.argument("name")
@click.option("--as-of", "observed_until", required=True, help="Record cutoff ISO timestamp (observed_until)")
@click.option("--valid-at", default=None, help="Optional subject-validity ISO date/timestamp")
@click.option("--observed-since", default=None, help="Optional earliest observation ISO timestamp")
@click.option("--belief", "belief_ref", default="", help="Optional belief ID or claim prefix filter")
@click.option("--edge-type", default="", help="Optional edge type filter")
@click.option("--limit", type=int, default=20, help="Maximum edges returned")
@click.option("--json", "json_output", is_flag=True, help="Emit strict S2 historical packet as JSON")
def expert_history_pack(
    name: str,
    observed_until: str,
    valid_at: str | None,
    observed_since: str | None,
    belief_ref: str,
    edge_type: str,
    limit: int,
    json_output: bool,
) -> None:
    """Pack a strict S2 point-in-time historical evidence view as of --as-of ($0, read-only)."""
    profile = ExpertStore().load(name)
    if profile is None:
        raise ExpertNotFound(name)
    directory = canonical_expert_dir(profile.name)
    belief_store = BeliefStore(profile.name, storage_dir=directory / "beliefs", read_only=True)
    ledger = load_ledger(part_in(directory, "hold_history"), expert_name=profile.name)
    try:
        packet = pack_historical_evidence(
            belief_store,
            observed_until=observed_until,
            valid_at=valid_at,
            observed_since=observed_since,
            edge_type=edge_type,
            belief_ref=belief_ref,
            limit=limit,
            ledger=ledger,
            expert_name=profile.name,
        )
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    if json_output:
        click.echo(json.dumps(packet, indent=2, sort_keys=True))
        return
    click.echo(
        f"Strict historical packet for {profile.name} as of {packet['filters']['observed_until']}: "
        f"{packet['returned_edges']}/{packet['total_edges']} edge(s)"
    )


@expert.command(name="history-diff")
@click.argument("name")
@click.option("--from", "from_as_of", required=True, help="Earlier ISO 8601 record cutoff (T1)")
@click.option("--to", "to_as_of", required=True, help="Later ISO 8601 record cutoff (T2)")
@click.option("--edge-type", default="", help="Optional edge type filter")
@click.option("--belief", "belief_ref", default="", help="Optional belief ID or claim prefix filter")
@click.option("--json", "json_output", is_flag=True, help="Emit structured S2 historical diff JSON")
def expert_history_diff(
    name: str,
    from_as_of: str,
    to_as_of: str,
    edge_type: str,
    belief_ref: str,
    json_output: bool,
) -> None:
    """Compare two strict S2 point-in-time cutoffs from retained history ($0, read-only)."""
    profile = ExpertStore().load(name)
    if profile is None:
        raise ExpertNotFound(name)
    directory = canonical_expert_dir(profile.name)
    belief_store = BeliefStore(profile.name, storage_dir=directory / "beliefs", read_only=True)
    ledger = load_ledger(part_in(directory, "hold_history"), expert_name=profile.name)
    try:
        diff = diff_historical_evidence(
            belief_store,
            from_as_of=from_as_of,
            to_as_of=to_as_of,
            edge_type=edge_type,
            belief_ref=belief_ref,
            ledger=ledger,
            expert_name=profile.name,
        )
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    if json_output:
        click.echo(json.dumps(diff, indent=2, sort_keys=True))
        return
    s = diff["summary"]
    click.echo(
        f"Strict historical diff for {profile.name} ({diff['from_as_of']} -> {diff['to_as_of']}): "
        f"+{s['beliefs_added']} added, ~{s['beliefs_revised']} revised, "
        f"-{s['beliefs_archived']} archived, +{s['edges_added']}/-{s['edges_removed']} edges ($0, read-only)"
    )
    if s.get("beliefs_added_then_archived"):
        click.echo(f"{s['beliefs_added_then_archived']} added and archived inside the window.")


@expert.command(name="export-brief")
@click.argument("name")
@click.option("--out", "out_dir", type=click.Path(path_type=Path), required=True, help="Target output directory")
@click.option("--canvas", is_flag=True, help="Also emit an optional JSON Canvas 1.0 projection (brief.canvas)")
@click.option("--as-of", default=None, help="Optional ISO 8601 historical cutoff (excludes later revisions)")
@click.option("--dry-run", is_flag=True, help="Preview planned files and overwrite checks without writing")
@click.option("--force", is_flag=True, help="Allow overwriting existing files in --out")
@click.option("--json", "json_output", is_flag=True, help="Emit export plan/result JSON")
def expert_export_brief(
    name: str,
    out_dir: Path,
    canvas: bool,
    as_of: str | None,
    dry_run: bool,
    force: bool,
    json_output: bool,
) -> None:
    """Export an existing frozen expert brief as portable Markdown and optional JSON Canvas 1.0 ($0)."""
    profile = ExpertStore().load(name)
    if profile is None:
        raise ExpertNotFound(name)
    directory = canonical_expert_dir(profile.name)
    brief = load_brief(part_in(directory, "hold_current"))
    if brief is None:
        raise click.ClickException(f"No readable brief found for {profile.name}; form a brief first.")
    study = load_study(part_in(directory, "noticed"))
    corpus = CorpusStore(profile.name)
    ledger = load_ledger(part_in(directory, "hold_history"), expert_name=profile.name)
    try:
        plan = plan_portable_brief_export(
            brief=brief,
            out_dir=out_dir,
            study=study,
            entries=list(corpus.entries.values()),
            corpus=corpus,
            ledger=ledger,
            include_canvas=canvas,
            as_of=as_of,
        )
        result = export_portable_brief(plan, dry_run=dry_run, force=force)
    except (FileExistsError, ValueError, OSError) as exc:
        raise click.ClickException(str(exc)) from exc
    if json_output:
        click.echo(json.dumps(result, indent=2, sort_keys=True))
        return
    verb = "Planned (dry-run)" if dry_run else "Exported"
    names = ", ".join(item["relative_path"] for item in result["files"])
    click.echo(f"{verb} portable brief for {profile.name} to {out_dir}: {names} ($0, derived view only)")


@expert.command(name="brief-freshness")
@click.argument("name")
@click.option("--as-of", default=None, help="Optional ISO 8601 historical cutoff")
@click.option("--json", "json_output", is_flag=True, help="Emit freshness guard verdict JSON")
def expert_brief_freshness(name: str, as_of: str | None, json_output: bool) -> None:
    """Check whether NAME's synthesized brief is fresh against retained sources and beliefs ($0, read-only)."""
    profile = ExpertStore().load(name)
    if profile is None:
        raise ExpertNotFound(name)
    directory = canonical_expert_dir(profile.name)
    brief = load_brief(part_in(directory, "hold_current"))
    if brief is None:
        raise click.ClickException(f"No readable brief found for {profile.name}.")
    study = load_study(part_in(directory, "noticed"))
    corpus_dir = directory / "corpus"
    entries = list(CorpusStore(profile.name, storage_dir=corpus_dir).entries.values()) if corpus_dir.is_dir() else []
    beliefs_dir = directory / "beliefs"
    belief_store = BeliefStore(profile.name, storage_dir=beliefs_dir, read_only=True) if beliefs_dir.is_dir() else None
    try:
        verdict = evaluate_brief_freshness(
            brief,
            study=study,
            entries=entries,
            belief_store=belief_store,
            as_of=as_of,
        )
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    payload = verdict.to_dict()
    if json_output:
        click.echo(json.dumps(payload, indent=2, sort_keys=True))
        return
    click.echo(
        f"Brief freshness for {profile.name}: {payload['status']} "
        f"(usable_for_current={payload['usable_for_current']}, "
        f"fallback_to_sources={payload['fallback_to_sources']}, $0, read-only)"
    )
    for reason in payload["reasons"]:
        click.echo(f"  - {reason}")


@expert.command(name="export-positions")
@click.argument("name")
@click.option("--out", "out_path", type=click.Path(path_type=Path), default=None, help="Target Markdown path")
@click.option("--max-chars", type=int, default=DEFAULT_MAX_CHARS, show_default=True, help="Maximum Markdown length")
@click.option(
    "--max-positions",
    type=int,
    default=DEFAULT_MAX_POSITIONS,
    show_default=True,
    help="Maximum positions to include",
)
@click.option("--dry-run", is_flag=True, help="Preview file plan and overwrite check without writing")
@click.option("--force", is_flag=True, help="Allow overwriting an existing file at --out")
@click.option("--json", "json_output", is_flag=True, help="Emit structured current-positions JSON")
def expert_export_positions(
    name: str,
    out_path: Path | None,
    max_chars: int,
    max_positions: int,
    dry_run: bool,
    force: bool,
    json_output: bool,
) -> None:
    """Export a capped current-positions view with source hashes for session start ($0, derived view)."""
    profile = ExpertStore().load(name)
    if profile is None:
        raise ExpertNotFound(name)
    directory = canonical_expert_dir(profile.name)
    brief = load_brief(part_in(directory, "hold_current"))
    if brief is None:
        raise click.ClickException(f"No readable brief found for {profile.name}; form a brief first.")
    study = load_study(part_in(directory, "noticed"))
    corpus_dir = directory / "corpus"
    corpus = CorpusStore(profile.name, storage_dir=corpus_dir, use_index_lock=False) if corpus_dir.is_dir() else None
    try:
        view = build_current_positions_view(
            expert_name=profile.name,
            brief=brief,
            study=study,
            corpus=corpus,
            max_chars=max_chars,
            max_positions=max_positions,
        )
        if out_path is not None:
            payload = write_current_positions_view(view, out_path, dry_run=dry_run, force=force)
        else:
            payload = view.to_dict()
    except (FileExistsError, ValueError, OSError) as exc:
        raise click.ClickException(str(exc)) from exc
    if json_output:
        click.echo(json.dumps(payload, indent=2, sort_keys=True))
        return
    if out_path is not None:
        verb = "Planned (dry-run)" if dry_run else "Exported"
        click.echo(
            f"{verb} current positions for {profile.name} to {out_path} "
            f"({view.included_positions}/{view.total_positions} positions, {view.char_count} chars, $0 derived view)"
        )
        return
    click.echo(view.markdown, nl=False)


@expert.command(name="independence-check")
@click.argument("names", nargs=-1, required=True)
@click.option("--json", "json_output", is_flag=True, help="Emit structured epistemic independence JSON")
def expert_independence_check(names: tuple[str, ...], json_output: bool) -> None:
    """Measure cross-expert origin overlap, echo corroboration, and version skew ($0, read-only)."""
    from deepr.experts.epistemic_independence import analyze_expert_independence

    store = ExpertStore(create=False)
    resolved: list[str] = []
    for raw_name in names:
        profile = store.load(raw_name, persist_migration=False)
        if profile is None:
            raise ExpertNotFound(raw_name)
        resolved.append(profile.name)
    try:
        report = analyze_expert_independence(resolved)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if json_output:
        click.echo(json.dumps(report, indent=2, sort_keys=True))
        return

    click.echo(
        f"Independence analysis for {', '.join(report['experts_analyzed'])}: "
        f"{report['effective_independent_origins']}/{report['raw_citation_count']} effective origins "
        f"(ratio={report['independence_ratio']:.3f}, $0, read-only)"
    )
    if report["echo_corroboration_origins"]:
        click.echo(f"Shared origins (echo risk): {len(report['echo_corroboration_origins'])}")
    if report["staleness_divergence_pairs"]:
        click.echo(f"Staleness divergences (stale vs active successor): {len(report['staleness_divergence_pairs'])}")


@expert.command(name="retraction-impact")
@click.argument("name")
@click.option(
    "--source",
    "sources",
    multiple=True,
    required=True,
    help="Retracted source URL, corpus SHA-256, or corpus:<sha256> reference (repeatable).",
)
@click.option("--json", "json_output", is_flag=True, help="Emit structured retraction blast-radius JSON")
def expert_retraction_impact(name: str, sources: tuple[str, ...], json_output: bool) -> None:
    """Compute ATMS source-retraction blast radius across beliefs and positions ($0, read-only)."""
    from deepr.experts.belief_retraction import analyze_retraction_impact

    store = ExpertStore(create=False)
    profile = store.load(name, persist_migration=False)
    if profile is None:
        raise ExpertNotFound(name)
    try:
        report = analyze_retraction_impact(profile.name, list(sources))
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if json_output:
        click.echo(json.dumps(report, indent=2, sort_keys=True))
        return

    s = report["summary"]
    click.echo(
        f"Retraction impact for {report['expert_name']}: "
        f"ungrounded_beliefs={s['retracted_ungrounded_count']}, "
        f"degraded_beliefs={s['degraded_partial_support_count']}, "
        f"unaffected_beliefs={s['unaffected_belief_count']} ($0, read-only)"
    )
    if s["retracted_ungrounded_position_count"] or s["degraded_position_count"]:
        click.echo(
            f"Positions impacted: ungrounded={s['retracted_ungrounded_position_count']}, "
            f"degraded={s['degraded_position_count']}"
        )
    if s["affected_contradiction_count"]:
        click.echo(f"Affected contradiction edges: {s['affected_contradiction_count']}")


@expert.command(name="crux-audit")
@click.argument("name")
@click.option(
    "--from-file",
    "spec_path",
    required=True,
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    help="Path to JSON crux specification (options and assumptions).",
)
@click.option("--json", "json_output", is_flag=True, help="Emit structured crux table and VoI route as JSON.")
def expert_crux_audit(name: str, spec_path: Path, json_output: bool) -> None:
    """Compute pre-advice EVPI crux sensitivity and VoI local lookup route ($0, read-only)."""
    from deepr.experts.crux_voi import build_crux_table_from_spec

    store = ExpertStore(create=False)
    profile = store.load(name, persist_migration=False)
    if profile is None:
        raise ExpertNotFound(name)
    try:
        raw_spec = json.loads(spec_path.read_text(encoding="utf-8"))
        report = build_crux_table_from_spec(profile.name, raw_spec)
    except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
        raise click.ClickException(f"Invalid crux specification: {exc}") from exc

    if json_output:
        click.echo(json.dumps(report, indent=2, sort_keys=True))
        return

    click.echo(
        f"Crux audit for {report['expert_name']} (stakes={report['stakes']}): "
        f"route={report['recommended_route']}, max_evpi={report['max_evpi']:.4f} ($0, read-only)"
    )
    for item in report["cruxes"][:5]:
        flag = "FLIP" if item["flips_decision"] else "INVARIANT"
        click.echo(f"  - [{flag}] {item['assumption_id']}: evpi={item['evpi']:.4f} ({item['statement']})")
    for inquiry in report["recommended_inquiries"]:
        click.echo(f"  Next local lookup: {' '.join(inquiry['command_argv'])}")
