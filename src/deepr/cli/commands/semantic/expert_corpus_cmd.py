"""CLI commands for corpus inspection, acquisition, and notebook export."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

import click

from deepr.cli.colors import console, print_header, print_key_value, print_next, print_success, print_warning
from deepr.cli.commands.semantic.experts import expert
from deepr.cli.validation import ExpertNotFound
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.expert_layout import noticed_path
from deepr.experts.notebook import build_notebook
from deepr.experts.paths import canonical_expert_dir


def _load_profile(name: str) -> Any:
    from deepr.experts.profile import ExpertStore

    profile = ExpertStore().load(name)
    if not profile:
        raise ExpertNotFound(name)
    return profile


def _load_study_result_or_exit(profile: Any, from_study: str | None) -> Any:
    from deepr.experts.profile_store import same_expert_name
    from deepr.experts.study_contracts import StudyResult

    path = Path(from_study) if from_study else noticed_path(profile.name)
    if not path.exists():
        click.echo(
            f'Error: no study at {path}. Next: deepr expert study "{profile.name}"',
            err=True,
        )
        sys.exit(2)

    payload = json.loads(path.read_text(encoding="utf-8"))
    result = StudyResult.from_dict(payload, expert_name=profile.name)
    if not same_expert_name(result.expert_name, profile.name):
        click.echo(
            f'Error: the study at {path} belongs to "{result.expert_name}", not "{profile.name}". '
            f'Next: deepr expert study "{profile.name}"',
            err=True,
        )
        sys.exit(2)
    return result


@expert.command(name="acquire")
@click.argument("name")
@click.option("--url", "urls", multiple=True, help="URL to fetch (repeatable)")
@click.option(
    "--from-file",
    type=click.Path(exists=True, dir_okay=False, path_type=str),
    default=None,
    help="File of URLs, one per line (# comments allowed)",
)
@click.option(
    "--trust-class",
    type=click.Choice(["primary", "secondary", "tertiary"]),
    default="tertiary",
    help="Operator-chosen trust tier for this batch (default: unreviewed web retrieval)",
)
@click.option("--json", "as_json", is_flag=True, help="Emit JSON")
def expert_acquire(name: str, urls: tuple[str, ...], from_file: str | None, trust_class: str, as_json: bool) -> None:
    """Fetch sources into NAME's corpus (network only, no model, $0).

    The expert does its own acquisition: it fetches, extracts, and retains,
    rather than waiting for someone to hand it files. Idempotent by content, so
    re-running after a source changes retains the new revision and re-running
    against an unchanged one writes nothing.

    One failed URL does not abort the run; failures are reported.
    Automatic web retrieval defaults to tertiary; an explicit secondary or
    primary tier is an operator classification, not proof of source review.
    Refetching identical content does not reclassify existing entries.

    EXAMPLES:

      deepr expert acquire "My Expert" --url https://example.org/spec
      deepr expert acquire "My Expert" --from-file sources.txt
    """
    profile = _load_profile(name)
    target_urls = list(urls)
    if from_file:
        for line in Path(from_file).read_text(encoding="utf-8").splitlines():
            candidate = line.strip()
            if candidate and not candidate.startswith("#"):
                target_urls.append(candidate)
    if not target_urls:
        click.echo("Error: pass --url (repeatable) or --from-file", err=True)
        sys.exit(2)

    from deepr.experts.corpus_acquire import acquire_sources, default_fetch_page

    store = CorpusStore(profile.name)
    if not as_json:
        print_header(f"Acquire: {profile.name}")
        console.print(f"[muted]{len(target_urls)} URL(s), network only, $0[/muted]\n")

    result = asyncio.run(
        acquire_sources(
            expert_name=profile.name,
            urls=target_urls,
            corpus=store,
            fetch_page=default_fetch_page(),
            trust_class=trust_class,
        )
    )

    if as_json:
        click.echo(json.dumps(result.to_dict(), indent=2, sort_keys=True))
        sys.exit(result.exit_code)

    _render_acquire_result(result, store, profile.name)
    sys.exit(result.exit_code)


def _render_acquire_result(result: Any, store: CorpusStore, expert_name: str) -> None:
    for source in result.sources:
        if source.status == "retained":
            console.print(f"  [success]retained[/success]  {source.byte_len:>7,}b  {source.url}")
        elif source.status == "unchanged":
            console.print(f"  [muted]unchanged[/muted]           {source.url}")
        else:
            console.print(f"  [error]{source.status}[/error]  {source.url}  [muted]{source.detail}[/muted]")

    console.print("")
    print_key_value("Retained", str(len(result.retained)))
    print_key_value("Distinct origins", str(store.stats().distinct_origins))
    for item in result.limitations:
        print_warning(item)
    print_next(f'deepr expert study "{expert_name}" --local')


@expert.command(name="corpus")
@click.argument("name")
@click.option("--json", "as_json", is_flag=True, help="Emit JSON")
def expert_corpus(name: str, as_json: bool) -> None:
    """Show what NAME has retained ($0, no model).

    Counts are structural. They say what is held, never whether it is any good.
    """
    profile = _load_profile(name)
    store = CorpusStore(profile.name)
    stats = store.stats()

    if as_json:
        click.echo(json.dumps({**stats.to_dict(), "cost_usd": 0.0}, indent=2, sort_keys=True))
        return

    print_header(f"Corpus: {profile.name}")
    print_key_value("Sources retained", str(stats.active_count))
    if stats.entry_count > stats.active_count:
        print_key_value("Replaced, text kept", str(stats.entry_count - stats.active_count))
    print_key_value("Distinct origins", str(stats.distinct_origins))
    print_key_value("Total bytes", f"{stats.total_bytes:,}")
    print_key_value("Trust mix", str(stats.trust_mix) if stats.trust_mix else "-")
    if not stats.active_count:
        console.print("\n[warning]Nothing retained yet.[/warning] A study pass over an empty corpus finds nothing.")
        console.print(f'[muted]Retain a source: deepr expert retain "{profile.name}" ./doc.md[/muted]')
        return

    from deepr.experts.corpus_independence import measure_independence

    independence = measure_independence(store.active_entries())
    print_key_value("Independent origins", f"{independence.effective_source_count:.1f} effective")
    for concern in independence.concerns():
        print_warning(concern)
    console.print("\n[bold]Origins[/bold]")
    for origin in sorted(store.distinct_origins()):
        count = sum(entry.is_active for entry in store.entries_for_origin(origin))
        console.print(f"  {origin}  ({count} source(s))")


@expert.command(name="notebook")
@click.argument("name")
@click.option(
    "--from-study",
    type=click.Path(exists=True, dir_okay=False, path_type=str),
    default=None,
    help="Render a saved study JSON",
)
@click.option(
    "--out", type=click.Path(dir_okay=False, path_type=str), default=None, help="Write here instead of the expert dir"
)
def expert_notebook(name: str, from_study: str | None, out: str | None) -> None:
    """Render NAME's latest study as a notebook ($0, no model).

    A derived view: the retained corpus and the study record are canonical, and
    this file is safe to delete.
    """
    profile = _load_profile(name)

    result = _load_study_result_or_exit(profile, from_study)
    store = CorpusStore(profile.name)
    text = build_notebook(
        result,
        expert_name=profile.name,
        domain=getattr(profile, "domain", "") or "",
        purpose=getattr(profile, "description", "") or "",
        corpus_entries=store.active_entries(),
    )
    target = Path(out) if out else canonical_expert_dir(profile.name) / "notebook.md"
    target.write_text(text, encoding="utf-8")
    print_success(f"Notebook: {target}")
