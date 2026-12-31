"""One attended command to form a local expert's research foundation."""

from __future__ import annotations

import asyncio
import json as _json

import click

from deepr.cli.colors import console
from deepr.cli.commands.semantic.experts import expert
from deepr.cli.commands.semantic.local_expert import build_command, local_formation_options
from deepr.cli.commands.semantic.study_backend import build_study_backend
from deepr.cli.companion import companion_work, print_companion
from deepr.cli.validation import ExpertNotFound
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.formation import FormationLimits, form_expert, read_formation_state
from deepr.experts.formation_diagnostics import FormationCoverageRequirements, preflight_formation
from deepr.experts.profile import ExpertStore


def build_local_expert(
    profile,
    *,
    model: str | None = None,
    discover: bool = True,
    limits: FormationLimits | None = None,
    refresh_sources: bool = False,
    fresh_default: bool = False,
    requirements: FormationCoverageRequirements | None = None,
):
    limits = limits or FormationLimits()
    limits.validate()
    previous = read_formation_state(profile.name) or {}
    if previous.get("model") is not None and not isinstance(previous["model"], str):
        raise ValueError("Previous formation model identity is malformed; inspect its retained operation record")
    recorded = profile.model if profile.provider == "local" and not fresh_default else None
    selected = model or previous.get("model") or recorded
    selected = selected if selected and selected != "ollama" else None
    with companion_work("Build research foundation", console=console) as status:
        backend = build_study_backend(profile=profile, local=True, model=selected)
        click.echo("Building research, perspective, and linked knowledge with owned local capacity ($0 API cost).")
        result = asyncio.run(
            form_expert(
                profile,
                backend,
                limits=limits,
                discover=discover,
                refresh_sources=refresh_sources,
                requirements=requirements,
                on_progress=lambda note: status.update(note) if status else click.echo(f"  {note}"),
            )
        )
    click.echo(f"Formation: {result['status']}")
    if result["status"] != "research_complete":
        print_companion("error", "Formation incomplete", console=console)
        command = build_command(
            profile.name,
            selected,
            discover=discover,
            max_minutes=limits.max_elapsed_seconds // 60,
            max_corpus_chars=limits.max_corpus_chars,
            **(requirements.to_dict() if requirements else {}),
        )
        category = result.get("failure_category")
        cat_note = f"\nFailure category: {category}." if category else ""
        raise click.ClickException(
            f"{result['progress'].rstrip('.')}. Completed evidence was retained for inspection.{cat_note}\nResume with: {command}"
        )
    click.echo(f"Knowledge: {result['knowledge_index']}")
    click.echo("Research foundation built. Practical advice and currentness still require review.")
    return result


@expert.command(name="build")
@click.argument("name")
@click.option("--local-model", default=None, help="Installed local model for research and study")
@click.option("--no-discovery", is_flag=True, help="Study retained sources without new web acquisition")
@click.option(
    "--refresh-sources", is_flag=True, help="Explicitly reacquire sources instead of reusing verified acquisition"
)
@click.option(
    "--min-sources",
    type=click.IntRange(0, 100),
    default=0,
    help="Opt-in minimum complete readable selected source records",
)
@click.option(
    "--min-work-roots",
    type=click.IntRange(0, 100),
    default=0,
    help="Opt-in minimum known work roots in complete readable selected records",
)
@click.option(
    "--require-cross-source", is_flag=True, help="Fail closed if fewer than 2 complete readable selected records exist"
)
@click.option("--preflight", is_flag=True, help="Report $0 corpus/chunk preflight coverage without running model calls")
@click.option("--json", "as_json", is_flag=True, help="With --preflight, emit JSON preflight receipt")
@local_formation_options
def expert_build(
    name: str,
    local_model: str | None,
    no_discovery: bool,
    refresh_sources: bool,
    min_sources: int,
    min_work_roots: int,
    require_cross_source: bool,
    preflight: bool,
    as_json: bool,
    max_minutes: int,
    max_corpus_chars: int,
):
    """Research and form an existing untrained local profile at $0 API cost.

    Uses bounded free search, local study, a reasoned brief, graph, and Markdown.
    Existing formed experts require explicit maintenance instead of replacement.
    """
    profile = ExpertStore().load(name)
    if profile is None:
        raise ExpertNotFound(name)
    try:
        requirements = FormationCoverageRequirements(
            min_sources=min_sources,
            min_work_roots=min_work_roots,
            require_cross_source=require_cross_source,
        )
        requirements.validate()
        if preflight:
            report = preflight_formation(
                profile.name,
                CorpusStore(profile.name),
                max_corpus_chars=max_corpus_chars,
                requirements=requirements,
            )
            if as_json:
                click.echo(_json.dumps(report, indent=2, sort_keys=True))
            else:
                click.echo(
                    f"Preflight {profile.name}: {report['readable_records']}/{report['eligible_records']} readable, "
                    f"{report['selected_records']} selected ({report['planned_reading_chars']}/"
                    f"{report['max_corpus_chars']} planned chars), "
                    f"{report['complete_selected_readable_records']} complete readable, "
                    f"{report['partial_selected_records']} partial; "
                    f"{report['selected_work_roots_known']} known selected roots, planned not reviewed; "
                    f"{report['lens_chunk_plan']['total_planned_calls']} planned model calls ($0)."
                )
                if not report["requirements_met"]:
                    click.echo("Refusal reasons: " + "; ".join(report["refusal_reasons"]))
            if not report["requirements_met"]:
                detail = "; ".join(report["refusal_reasons"])
                if report.get("next_action"):
                    detail += f". Next: {report['next_action']}"
                raise click.ClickException(detail)
            return
        if refresh_sources and no_discovery:
            raise ValueError("--refresh-sources and --no-discovery cannot be combined")
        limits = FormationLimits(max_elapsed_seconds=max_minutes * 60, max_corpus_chars=max_corpus_chars)
        build_local_expert(
            profile,
            model=local_model,
            discover=not no_discovery,
            limits=limits,
            refresh_sources=refresh_sources,
            requirements=requirements if (min_sources or min_work_roots or require_cross_source) else None,
        )
    except (OSError, ValueError) as exc:
        raise click.ClickException(str(exc)) from exc
