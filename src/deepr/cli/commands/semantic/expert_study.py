"""CLI: retain a corpus, study it through several lenses, render a notebook.

The loop this completes:

    expert retain   -> keep a source, with its origin and trust
    expert corpus   -> see what is retained
    expert study    -> read it through several lenses ($0 local or prepaid plan)
    expert notebook -> render what was found, in reading order

Study proposes; it never writes beliefs. Promoting a finding into an expert's
belief store stays an explicit absorb, because admission is a separate decision
from reading.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import sys
import uuid
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

import click

from deepr.cli.colors import console, print_header, print_key_value, print_next, print_success, print_warning
from deepr.cli.commands.semantic import expert_corpus_cmd as _expert_corpus_cmd  # noqa: F401
from deepr.cli.commands.semantic.experts import expert
from deepr.cli.commands.semantic.study_backend import StudyBackendError, build_study_backend
from deepr.cli.companion import companion_work, print_companion
from deepr.cli.validation import ExpertNotFound
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.expert_layout import hold_current_path, hold_history_path, hold_rendered_path, noticed_path
from deepr.experts.loop_lock import expert_verb_lock
from deepr.experts.notebook import NOTEBOOK_MARKER, build_notebook
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.study import run_study
from deepr.experts.study_checkpoint import StudyCheckpoint, read_record
from deepr.experts.study_lenses import DEFAULT_LENS_KEYS, LENSES, resolve_lenses
from deepr.utils.atomic_io import atomic_write_json

_MAX_SOURCE_CHARS = 400_000


def _study_chunk_run(
    name: str,
    contract: dict[str, Any],
    rebuild: bool,
    *,
    reuse_incremental: bool = True,
) -> tuple[StudyCheckpoint, Any]:
    expert_dir = canonical_expert_dir(name)
    directory = expert_dir / "noticed/runs"
    cache_dir = expert_dir / "noticed/chunk_cache"
    current = directory / "current.json"
    previous = None
    if not rebuild:
        try:
            operation = read_record(current).get("operation_id")
            if isinstance(operation, str) and re.fullmatch(r"[0-9a-f]{32}", operation):
                previous = directory / operation / "study-chunks"
        except (OSError, ValueError):
            pass
    operation = uuid.uuid4().hex
    chunks = StudyCheckpoint(
        directory / operation / "study-chunks",
        previous=previous,
        model_contract=contract,
        cache_dir=cache_dir,
        reuse_incremental=reuse_incremental and not rebuild,
    )

    def progress(_progress: dict[str, Any]) -> None:
        # Called only after prepare has durably copied every verified record.
        atomic_write_json(current, {"operation_id": operation}, fsync=True, fsync_parent=True)

    return chunks, progress


def canonical_study_path(expert_name: str) -> Path:
    """Where a study is written and where every reader of one looks.

    One function rather than a repeated literal: study wrote nowhere by default
    while brief read from here, so briefing a finished study meant rerunning it.
    """
    return noticed_path(expert_name)


def canonical_brief_path(expert_name: str) -> Path:
    """Where the structured brief lives, for anything that wants to consult it."""
    return hold_current_path(expert_name)


def canonical_position_ledger_path(expert_name: str) -> Path:
    """Where every version of every position this expert has held is kept."""
    return hold_history_path(expert_name)


def _live_positions(expert_name: str) -> list[Any]:
    """Positions this expert currently holds, for the brief to restate or revise.

    An unreadable ledger is not "no priors". Treating it as empty made a
    re-brief invent new questions and then overwrite the torn history.
    """
    from deepr.experts.position_ledger import LedgerUnreadableError, load_ledger

    try:
        return list(load_ledger(canonical_position_ledger_path(expert_name), expert_name=expert_name).live)
    except LedgerUnreadableError as exc:
        click.echo(f"Error: {exc}", err=True)
        sys.exit(2)


class PositionLedgerWriteError(RuntimeError):
    """The current brief cannot be recorded into durable position history."""


def _record_positions(
    expert_name: str,
    brief: Any,
    result: Any,
    *,
    retired_reasons: dict[str, str] | None = None,
    revision_reasons: dict[str, str] | None = None,
    corroboration_mode: str = "independent",
) -> dict[str, int]:
    """Fold this brief into the position ledger. Returns what changed.

    A brief file without a matching ledger write looks like a first brief on
    the next run. Fail visibly so the operator can repair the ledger.
    """
    from deepr.experts.consult_support import bound_findings
    from deepr.experts.position_ledger import LedgerUnreadableError, load_ledger, record_brief
    from deepr.experts.record_time import utc_now
    from deepr.utils.atomic_io import atomic_write_json

    path = canonical_position_ledger_path(expert_name)
    try:
        ledger = load_ledger(path, expert_name=expert_name)
        fingerprint = ""
        for outcome in reversed(list(getattr(result, "outcomes", []) or [])):
            if candidate := str(getattr(outcome, "corpus_fingerprint", "") or ""):
                fingerprint = candidate
                break

        changed = record_brief(
            ledger,
            list(brief.positions),
            at=utc_now(),
            corpus_fingerprint=fingerprint,
            findings=bound_findings(brief, result, expert_name),
            retired_reasons=retired_reasons,
            revision_reasons=revision_reasons,
            corroboration_mode=corroboration_mode,
        )
        atomic_write_json(path, ledger.to_dict(), fsync=True)
        return changed
    except LedgerUnreadableError:
        raise
    except Exception as exc:
        raise PositionLedgerWriteError(f"could not record position history for {expert_name!r}: {exc}") from exc


def _checkpoint_study(expert_name: str):
    """Persist the pass after every lens.

    A study is tens of model calls over many minutes. Holding all of it in
    memory until the end means one interruption throws away work that already
    succeeded and was already paid for.
    """

    def _write(result: Any) -> None:
        try:
            # Atomic, because this is the write most likely to be interrupted:
            # it rewrites the whole file after every lens across a run lasting
            # hours. A bare write_text that dies partway leaves a truncated
            # study.json, and the next stage reads it as the expert's findings.
            atomic_write_json(canonical_study_path(expert_name), result.to_dict(), sort_keys=True, fsync=True)
        except OSError as exc:
            logger.warning("Study checkpoint failed for %s: %s", expert_name, exc)

    return _write


def _resume_source(expert_name: str, *, rebuild: bool) -> list[Any] | None:
    """Completed lenses to reuse, or None when the operator asked for a re-read."""
    return None if rebuild else _resumable_outcomes(expert_name)


def _resumable_outcomes(expert_name: str) -> list[Any]:
    """Lens outcomes from an earlier pass, for `run_study` to filter.

    Everything on disk is returned. Deciding what is still usable happens in
    `run_study`, which fingerprints the corpus and discards any outcome formed
    over different material, so a corpus that moved is re-read without anyone
    passing `--rebuild`. That flag now means "re-read even though the corpus is
    unchanged", not "re-read because it changed".
    """
    from deepr.experts.study_contracts import StudyResult

    path = canonical_study_path(expert_name)
    if not path.exists():
        return []
    try:
        return StudyResult.from_dict(json.loads(path.read_text(encoding="utf-8"))).outcomes
    except (json.JSONDecodeError, OSError, TypeError, ValueError):
        return []


def _echo_progress(note: str) -> None:
    """Show where a study has got to, flushed so it appears while it runs.

    A chunked study is tens of model calls over many minutes. Buffered output
    means the operator sees nothing until the end, and a run that prints
    nothing for half an hour looks exactly like a hung one.
    """
    click.echo(f"  {note}", err=True)
    sys.stderr.flush()


def _load_profile(name: str) -> Any:
    from deepr.experts.profile import ExpertStore

    profile = ExpertStore().load(name)
    if not profile:
        raise ExpertNotFound(name)
    return profile


def _default_origin_key(url: str, path: Path) -> str:
    """Collapse to publisher, not file.

    Many files routinely come from one publisher. Counting each as its own
    origin would let a single site's crawl read as broad corroboration, which is
    the accounting error that makes quality reporting lie.
    """
    if url:
        from deepr.experts.belief_support import canonical_url_source_key

        if key := canonical_url_source_key(url):
            return key
    return f"path:{path.parent.name or path.stem}"


def _replacement_target(store: CorpusStore, reference: str, new_text: str) -> Any:
    """Resolve the source a correction replaces, before anything is written."""
    from deepr.experts.corpus_store import content_hash

    target = store.active_entry_for_reference(reference)
    new_sha = content_hash(new_text)
    if target.sha256 == new_sha:
        raise ValueError("the new source has the same text as the one it would replace")
    existing = store.entries.get(new_sha)
    if existing is not None and not existing.is_active:
        raise ValueError(
            f"this text was retained before and replaced by {existing.superseded_by[:12]}; "
            "it cannot replace a current source"
        )
    return target


def _mark_replaced(store: CorpusStore, old_sha: str, new_sha: str) -> None:
    """Record the replacement, or say plainly that only the retention happened."""
    try:
        recorded = store.replace_active(old_sha, new_sha)
    except Exception as exc:  # the source is already retained; report the half done state
        recorded = False
        click.echo(f"Error: {type(exc).__name__} while recording the replacement.", err=True)
    if not recorded:
        click.echo(
            f"Error: {new_sha[:12]} is retained, but {old_sha[:12]} was not marked replaced. "
            "Both are current. Check `deepr expert corpus`, then run the same command again.",
            err=True,
        )
        sys.exit(1)


def _warn_directives(directives: list[str]) -> None:
    """Say so when a retained source holds text that reads as instructions to a model."""
    if directives:
        console.print(
            f"[warning]Warning:[/warning] this source contains text that reads as instructions to a model "
            f"({', '.join(directives)}). It is kept as data, and consults will label it."
        )


@expert.command(name="retain")
@click.argument("name")
@click.argument("source", type=click.Path(exists=True, dir_okay=False, path_type=str))
@click.option("--url", default="", help="Source URL, used to derive publisher origin")
@click.option("--publisher", default="", help="Publisher label for the sources table")
@click.option("--title", default="", help="Human title for this source")
@click.option("--origin-key", default="", help="Override the derived origin key")
@click.option("--kind", default="", help="Declared source kind, such as transcript or commentary, on first retention")
@click.option(
    "--trust-class",
    type=click.Choice(["primary", "secondary", "tertiary"]),
    default="secondary",
    help="primary=operator-attested stance, secondary=official/first-party, tertiary=web",
)
@click.option(
    "--replaces",
    default="",
    help="sha256 (or its first 8+ characters) of a retained source this one corrects. The old text is kept.",
)
@click.option("--json", "as_json", is_flag=True, help="Emit JSON")
def expert_retain(
    name: str,
    source: str,
    url: str,
    publisher: str,
    title: str,
    origin_key: str,
    kind: str,
    trust_class: str,
    replaces: str,
    as_json: bool,
) -> None:
    """Retain SOURCE in NAME's corpus so it can be studied and re-read ($0).

    Retention is what makes a second reading possible. Without it an expert
    cannot be studied through another lens, cannot show the passage behind a
    finding, and cannot be re-derived when understanding of the field moves.

    Idempotent by content: retaining the same text twice is a no-op.

    A corrected copy of a source does not replace the earlier one on its own:
    both stay current. Name the earlier one with --replaces to mark it
    replaced. Its text is kept, later study passes stop reading it as current,
    and a brief built on it reports stale.

    EXAMPLES:

      deepr expert retain "My Expert" ./docs/spec.md --url https://example.org/spec
      deepr expert retain "My Expert" ./docs/spec-corrected.md --replaces 3f9a1c2b
    """
    profile = _load_profile(name)
    path = Path(source)
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        click.echo(
            "Error: source is not valid UTF-8. Convert it first; replacing bytes "
            "would hash a different text than the file on disk.",
            err=True,
        )
        sys.exit(2)
    except OSError as exc:
        click.echo(f"Error: cannot read source: {exc}", err=True)
        sys.exit(2)
    if len(text) > _MAX_SOURCE_CHARS:
        click.echo(f"Error: source exceeds {_MAX_SOURCE_CHARS} chars; split it first", err=True)
        sys.exit(2)

    store = CorpusStore(profile.name)
    try:
        replaced = _replacement_target(store, replaces, text) if replaces else None
        entry, was_new = store.add(
            text,
            origin_key=origin_key or _default_origin_key(url, path),
            title=title or path.stem,
            url=url,
            publisher=publisher,
            kind=kind,
            trust_class=trust_class,
        )
    except ValueError as exc:
        click.echo(f"Error: {exc}", err=True)
        sys.exit(2)
    if replaced is not None:
        _mark_replaced(store, replaced.sha256, entry.sha256)

    replaced_sha = replaced.sha256 if replaced is not None else ""
    from deepr.experts.source_directives import directive_kinds

    directives = directive_kinds(text)
    if as_json:
        payload = {**entry.to_dict(), "was_new": was_new, "replaced": replaced_sha, "directives": directives}
        click.echo(json.dumps({**payload, "cost_usd": 0.0}, indent=2))
        return
    _warn_directives(directives)
    if was_new:
        print_success(f"Retained {entry.sha256[:12]} ({entry.byte_len} bytes) as {entry.trust_class}")
    else:
        note = "" if replaced_sha else "; nothing written"
        console.print(f"[muted]Already retained ({entry.sha256[:12]}){note}.[/muted]")
    if replaced_sha:
        console.print(f"Replaced {replaced_sha[:12]}. Its text is kept and is no longer read as current.")
    print_key_value("Origin", entry.origin_key)
    if hold_current_path(profile.name).exists():
        print_next(f'deepr expert study "{profile.name}" --local')
    else:
        from subprocess import list2cmdline

        from deepr.experts.next_actions import formation_next_action

        action = formation_next_action(profile.name, has_sources=True)
        console.print("Next: " + list2cmdline(action["command_argv"][0]), markup=False)


@expert.command(name="study")
@click.argument("name")
@click.option(
    "--lens", "lenses", multiple=True, help=f"Lens to run (repeatable). Default: {', '.join(DEFAULT_LENS_KEYS)}"
)
@click.option("--all-lenses", is_flag=True, help="Run every available lens")
@click.option("--local", is_flag=True, help="Use local Ollama ($0, default)")
@click.option("--plan", default=None, help="Prepaid plan backend id (e.g. claude)")
@click.option("--plan-model", default=None, help="Model for the plan backend")
@click.option("--model", default=None, help="Explicit local model")
@click.option(
    "--max-corpus-chars",
    default=400_000,
    show_default=True,
    help="Corpus budget per lens. Sources may be truncated; the run reports coverage limits.",
)
@click.option(
    "--native-timeout-seconds",
    type=click.IntRange(30, 1800),
    default=None,
    help="Pinned llama.cpp only; explicit per-completion wall limit (default 120s).",
)
@click.option(
    "--native-max-output-tokens",
    type=click.IntRange(256, 16000),
    default=None,
    help="Pinned llama.cpp only; explicit output ceiling (default 16000).",
)
@click.option(
    "--native-reasoning-budget-tokens",
    type=click.IntRange(1, 8192),
    default=None,
    help="Pinned llama.cpp only; requested reasoning limit leaves at least 1024 tokens in the output budget.",
)
@click.option("--out", type=click.Path(dir_okay=False, path_type=str), default=None, help="Write the study JSON here")
@click.option("--notebook", "write_notebook", is_flag=True, help="Also render the notebook")
@click.option(
    "--keep-warm",
    is_flag=True,
    help="Leave the local model resident after the run (default: release VRAM)",
)
@click.option(
    "--rebuild",
    is_flag=True,
    help="Re-read every lens instead of resuming ones an earlier pass completed",
)
@click.option(
    "--incremental/--full-restudy",
    default=True,
    show_default=True,
    help="Reuse verified chunk checkpoints for unchanged material (--full-restudy re-reads every chunk)",
)
@click.option(
    "--repack",
    is_flag=True,
    help="Repack chunks in sorted (origin_key, sha256) order instead of append-stable ordering",
)
@click.option(
    "--card-pass",
    is_flag=True,
    help="Update source cards incrementally and run one bounded cross-source synthesis over cards",
)
@click.option("--json", "as_json", is_flag=True, help="Emit the study JSON to stdout")
def expert_study(
    name: str,
    lenses: tuple[str, ...],
    all_lenses: bool,
    local: bool,
    plan: str | None,
    plan_model: str | None,
    model: str | None,
    max_corpus_chars: int,
    native_timeout_seconds: int | None,
    native_max_output_tokens: int | None,
    native_reasoning_budget_tokens: int | None,
    out: str | None,
    write_notebook: bool,
    keep_warm: bool,
    rebuild: bool,
    incremental: bool,
    repack: bool,
    card_pass: bool,
    as_json: bool,
) -> None:
    """Read NAME's retained corpus through several lenses ($0 local or plan).

    Each lens asks a different question of the same material and runs
    independently; they are never asked to agree, and disagreement between them
    is a result rather than an error.

    Findings are proposed, not written. Nothing here alters the belief store.
    There is no --api option: a study pass is many calls, and paid dispatch is
    frozen.

    EXAMPLES:

      deepr expert study "My Expert" --local
      deepr expert study "My Expert" --lens failure --lens adversarial --local
      deepr expert study "My Expert" --plan claude --notebook
    """
    profile = _load_profile(name)
    lens_keys: list[str] | None = list(LENSES) if all_lenses else (list(lenses) or None)
    resolved, store, backend = _prepare_study(
        profile=profile,
        lens_keys=lens_keys,
        local=local,
        plan=plan,
        plan_model=plan_model,
        model=model,
        native_timeout_seconds=native_timeout_seconds,
        native_max_output_tokens=native_max_output_tokens,
        native_reasoning_budget_tokens=native_reasoning_budget_tokens,
    )

    if not as_json:
        print_header(f"Study: {profile.name}")
        print_key_value("Capacity", backend.cost_note)
        print_key_value("Lenses", ", ".join(lens.key for lens in resolved))
        console.print("[muted]Independent passes; lenses are not asked to agree.[/muted]\n")
        if backend.capacity_source.startswith("local:"):
            _report_vram_headroom(quiet=as_json)

    result = asyncio.run(
        _run_study_with_capacity(
            profile,
            resolved,
            store,
            backend,
            max_corpus_chars=max_corpus_chars,
            as_json=as_json,
            rebuild=rebuild or not incremental,
            incremental=incremental and not rebuild,
            repack=repack,
            card_pass=card_pass,
            keep_warm=keep_warm,
        )
    )

    payload = result.to_dict()
    serialized = json.dumps(payload, indent=2, sort_keys=True)
    # Always persist to the canonical path, because that is where `expert
    # brief` and `expert notebook` look. Requiring --out meant a study that
    # cost real time to produce could not be briefed from without rerunning it.
    atomic_write_json(canonical_study_path(profile.name), payload, sort_keys=True, fsync=True)
    if out:
        Path(out).write_text(serialized, encoding="utf-8")
    if write_notebook:
        _write_notebook(profile, result, store, quiet=as_json)

    if as_json:
        click.echo(json.dumps(payload, indent=2, sort_keys=True))
        sys.exit(result.exit_code)

    _render_study_summary(result)
    sys.exit(result.exit_code)


def _prepare_study(
    *,
    profile: Any,
    lens_keys: list[str] | None,
    local: bool,
    plan: str | None,
    plan_model: str | None,
    model: str | None,
    native_timeout_seconds: int | None = None,
    native_max_output_tokens: int | None = None,
    native_reasoning_budget_tokens: int | None = None,
) -> tuple[list[Any], CorpusStore, Any]:
    """Resolve lenses, corpus, and capacity, or exit before any model call."""
    try:
        resolved = resolve_lenses(lens_keys)
    except ValueError as exc:
        click.echo(f"Error: {exc}", err=True)
        sys.exit(2)

    store = CorpusStore(profile.name)
    if not store.active_entries():
        click.echo(
            f"Error: {profile.name} has no retained corpus. Acquire or retain sources first: "
            f'deepr expert acquire "{profile.name}" --url https://...',
            err=True,
        )
        sys.exit(2)

    try:
        native_bounds = {}
        if native_timeout_seconds is not None:
            native_bounds["native_timeout_seconds"] = native_timeout_seconds
        if native_max_output_tokens is not None:
            native_bounds["native_max_output_tokens"] = native_max_output_tokens
        if native_reasoning_budget_tokens is not None:
            native_bounds["native_reasoning_budget_tokens"] = native_reasoning_budget_tokens
        backend = build_study_backend(
            profile=profile, local=local, plan=plan, plan_model=plan_model, model=model, **native_bounds
        )
    except StudyBackendError as exc:
        click.echo(f"Error: {exc}", err=True)
        sys.exit(2)

    return resolved, store, backend


def _report_vram_headroom(*, quiet: bool) -> None:
    """Say what is holding VRAM, so a downgrade is a choice rather than a surprise.

    A study pass that quietly picks a weaker model because a browser and a screen
    recorder hold 8 GB is making a decision the operator would likely overrule if
    they could see it.
    """
    if quiet:
        return
    from deepr.backends.vram_report import collect_vram_report, describe_headroom

    report = collect_vram_report()
    # Roughly what a capable 24B model needs at 32K context.
    lines = describe_headroom(report, needed_bytes=21_500_000_000)
    for line in lines:
        console.print(f"[muted]{line}[/muted]")
    if lines:
        console.print("")


async def _warn_if_cpu_bound(model: str, *, quiet: bool) -> None:
    """Say when a model spilled to CPU instead of appearing to hang.

    A model whose weights plus context exceed VRAM runs on CPU, where a study
    pass takes hours instead of minutes. The run is still $0 and still correct;
    it just looks like a hang, and the operator deserves to know which it is.
    """
    from deepr.backends.local import local_model_runs_on_gpu

    on_gpu, detail = await local_model_runs_on_gpu(model)
    if on_gpu is False and detail and not quiet:
        print_warning(detail)


def _render_study_summary(result: Any) -> None:
    if (
        getattr(result, "exit_code", None) == 0
        and result.findings
        and len(result.findings) == len(result.grounded_findings)
    ):
        print_companion("success", "Findings anchored (recorded matches)", console=console)
    for outcome in result.outcomes:
        marker = "[success]ok[/success]" if outcome.status == "ok" else f"[error]{outcome.status}[/error]"
        detail = f" - {outcome.detail}" if outcome.detail else ""
        reused_note = (
            f" [{outcome.chunks_reused} reused, {outcome.chunks_read} read]"
            if getattr(outcome, "chunks_reused", 0)
            else ""
        )
        console.print(
            f"  {outcome.lens:16s} {outcome.elapsed_s:7.1f}s  {marker}  {len(outcome.findings)} finding(s){reused_note}{detail}"
        )

    console.print("")
    print_key_value("Findings", str(len(result.findings)))
    print_key_value("Anchored in corpus", str(len(result.grounded_findings)))
    # Shown always, including when it is zero. A pass that compared no sources
    # can still report dozens of findings and read as a success, which is
    # exactly what happened before this line existed.
    print_key_value("Drawing on 2+ sources", str(len(result.cross_source_findings)))
    if result.independence is not None:
        effective = result.independence.effective_source_count
        nominal = result.independence.source_count
        print_key_value("Independent origins", f"{effective:.1f} effective, from {nominal} source(s)")
    print_key_value("Cost", f"${result.cost_usd:.2f}")
    if result.limitations:
        console.print("\n[warning]Limitations[/warning]")
        for item in result.limitations:
            console.print(f"  - {item}")
    console.print(
        "\n[muted]Findings are proposed from sources, not verified conclusions. "
        "Nothing was written to the belief store.[/muted]"
    )


def _write_notebook(profile: Any, result: Any, store: CorpusStore, *, quiet: bool) -> None:

    path = canonical_expert_dir(profile.name) / "notebook.md"
    if path.exists() and NOTEBOOK_MARKER not in path.read_text(encoding="utf-8", errors="replace"):
        # A hand-edited file is not a derived view; refuse rather than clobber it.
        if not quiet:
            print_warning(f"{path} exists and is not a generated notebook; not overwriting.")
        return
    text = build_notebook(
        result,
        expert_name=profile.name,
        domain=getattr(profile, "domain", "") or "",
        purpose=getattr(profile, "description", "") or "",
        corpus_entries=store.active_entries(),
    )
    path.write_text(text, encoding="utf-8")
    if not quiet:
        print_success(f"Notebook: {path}")


def _run_brief_synthesis(
    *,
    profile: Any,
    result: Any,
    store: CorpusStore,
    backend: Any,
    prior_positions: list[Any],
    delta: bool,
) -> tuple[Any, dict[str, str] | None, dict[str, str] | None, str]:
    from deepr.experts.brief import build_brief

    if delta:
        from deepr.experts.brief_delta import DeltaRebriefError, delta_rebrief
        from deepr.experts.consult_context import load_brief

        prior_brief = load_brief(canonical_brief_path(profile.name))
        if prior_brief is not None and prior_brief.positions:
            try:
                d_res = asyncio.run(
                    delta_rebrief(
                        expert_name=profile.name,
                        prior_brief=prior_brief,
                        prior_positions=list(prior_brief.positions),
                        result=result,
                        corpus=store,
                        completion=backend.completion,
                        domain=getattr(profile, "domain", "") or "",
                    )
                )
            except DeltaRebriefError as exc:
                click.echo(f"Error: {exc}", err=True)
                sys.exit(2)
            return d_res.brief, d_res.retired_threads or None, d_res.revised_threads or None, "delta_kept"

    brief = asyncio.run(
        build_brief(
            expert_name=profile.name,
            result=result,
            corpus=store,
            completion=backend.completion,
            domain=getattr(profile, "domain", "") or "",
            prior_positions=prior_positions,
            **_brief_allowance(backend),
        )
    )
    return brief, None, None, "independent"


@expert.command(name="brief")
@click.argument("name")
@click.option(
    "--from-study",
    type=click.Path(exists=True, dir_okay=False, path_type=str),
    default=None,
    help="Study JSON to brief from (default: the expert's saved study)",
)
@click.option("--local", is_flag=True, help="Force local capacity")
@click.option("--plan", default=None, help="Prepaid plan backend id")
@click.option("--model", default=None, help="Explicit local model")
@click.option(
    "--delta",
    is_flag=True,
    help="Reconcile prior positions via keep/revise/retire/add operations instead of regenerating all positions",
)
@click.option("--out", type=click.Path(dir_okay=False, path_type=str), default=None)
@click.option("--json", "as_json", is_flag=True, help="Emit the brief JSON")
def expert_brief(
    name: str,
    from_study: str | None,
    local: bool,
    plan: str | None,
    model: str | None,
    delta: bool,
    out: str | None,
    as_json: bool,
) -> None:
    """Synthesize NAME's study into a consultable brief ($0 local or plan).

    The notebook is what you read to learn a subject. The brief is what makes a
    two-minute conversation useful: where things stand, what is settled so you
    can skip it, where the expert lands and why, and what would change its mind.

    This is the one stage that forms a view, so it runs under constraints:
    positions must cite the findings they rest on, must state what would
    overturn them, and must carry forward disagreement they did not resolve.
    Structural problems are reported rather than hidden.

    EXAMPLES:

      deepr expert brief "My Expert"
      deepr expert brief "My Expert" --delta
      deepr expert brief "My Expert" --plan claude --out brief.md
    """
    profile = _load_profile(name)
    result = _load_study_result(profile, from_study)
    if not result.grounded_findings:
        # Presence is not validity. Briefing an ungrounded study spends a model
        # call to invent positions that cite text nobody can open.
        click.echo(
            f"Error: the study produced no grounded findings, so a brief would rest "
            "on nothing checkable. Re-run: "
            f'deepr expert study "{profile.name}"',
            err=True,
        )
        sys.exit(2)

    # Read priors before any backend or model call. An unreadable ledger must
    # not become "no priors" after a paid synthesis.
    prior_positions = _live_positions(profile.name)

    try:
        backend = build_study_backend(profile=profile, local=local, plan=plan, model=model)
    except StudyBackendError as exc:
        click.echo(f"Error: {exc}", err=True)
        sys.exit(2)

    from deepr.experts.brief import render_brief

    store = CorpusStore(profile.name)
    if not as_json:
        print_header(f"Brief: {profile.name}")
        print_key_value("Capacity", backend.cost_note)
        print_key_value("From findings", str(len(result.findings)))
        console.print("")

    brief, retired_reasons, revision_reasons, corrob_mode = _run_brief_synthesis(
        profile=profile,
        result=result,
        store=store,
        backend=backend,
        prior_positions=prior_positions,
        delta=delta,
    )

    from deepr.experts.stage_contract import STAGE_BRIEF, get_stage

    brief_stage = get_stage(STAGE_BRIEF)
    if brief_stage is None or brief_stage.succeeds_when is None or not brief_stage.succeeds_when(brief.to_dict()):
        reason = brief.limitations[0] if brief.limitations else "no cited positions were produced"
        click.echo(
            f"Error: the brief is not consultable (every position must cite a finding). {reason}",
            err=True,
        )
        sys.exit(2)

    from deepr.experts.position_ledger import LedgerUnreadableError

    try:
        changed = _record_positions(
            profile.name,
            brief,
            result,
            retired_reasons=retired_reasons,
            revision_reasons=revision_reasons,
            corroboration_mode=corrob_mode,
        )
    except (LedgerUnreadableError, PositionLedgerWriteError) as exc:
        click.echo(f"Error: {exc}", err=True)
        sys.exit(2)

    payload = json.dumps(brief.to_dict(), indent=2, sort_keys=True)
    atomic_write_json(canonical_brief_path(profile.name), brief.to_dict(), sort_keys=True, fsync=True)

    if as_json:
        click.echo(payload)
        return

    text = render_brief(brief)
    target = Path(out) if out else hold_rendered_path(profile.name)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    console.print(text)

    if changed and any(changed.values()):
        console.print(
            f"\n[muted]Positions: {changed.get('new', 0)} new, {changed.get('revised', 0)} revised, "
            f"{changed.get('unchanged', 0)} unchanged, {changed.get('retired', 0)} retired, "
            f"{changed.get('not_restated', 0)} not restated.[/muted]"
        )
        if changed.get("not_restated"):
            print_warning(
                f"{changed['not_restated']} position(s) this expert held were not restated by this brief. "
                "They are closed in the ledger rather than deleted; check whether the corpus moved or the "
                "reading did."
            )

    print_success(f"Brief: {target}")
    for warning in brief.integrity_warnings():
        print_warning(warning)


def _brief_allowance(backend: Any) -> dict[str, int]:
    """Pass the backend's brief prompt allowance when it states one."""
    allowance = getattr(backend, "brief_prompt_chars", None)
    return {"max_prompt_chars": allowance} if isinstance(allowance, int) else {}


def _load_study_result(profile: Any, from_study: str | None) -> Any:
    """Rehydrate a saved study, or exit telling the operator how to make one."""
    from deepr.experts.study_contracts import StudyResult

    path = Path(from_study) if from_study else canonical_study_path(profile.name)
    if not path.exists():
        click.echo(
            f'Error: no study at {path}. Next: deepr expert study "{profile.name}"',
            err=True,
        )
        sys.exit(2)

    payload = json.loads(path.read_text(encoding="utf-8"))
    result = StudyResult.from_dict(payload, expert_name=profile.name)
    # A study keeps the name of the expert that read the sources. Building one
    # expert's brief and positions from another's reading would file a peer's
    # findings under the wrong owner.
    from deepr.experts.profile_store import same_expert_name

    if not same_expert_name(result.expert_name, profile.name):
        click.echo(
            f'Error: the study at {path} belongs to "{result.expert_name}", not "{profile.name}". '
            f'Next: deepr expert study "{profile.name}"',
            err=True,
        )
        sys.exit(2)
    return result


async def _prepare_local_chunk_run(
    name: str,
    backend: Any,
    rebuild: bool,
    quiet: bool,
    *,
    reuse_incremental: bool = True,
) -> tuple[Any, Any]:
    from deepr.backends.local import snapshot_ollama_cleanup_model

    initial = backend.capacity_source
    if backend.preflight:
        await backend.preflight()
    if model := snapshot_ollama_cleanup_model(backend, initial):
        await _warn_if_cpu_bound(model, quiet=quiet)
    return (
        _study_chunk_run(name, backend.model_contract(), rebuild, reuse_incremental=reuse_incremental)
        if backend.model_contract
        else (None, None)
    )


async def _run_study_with_capacity(
    profile: Any,
    resolved: Any,
    store: CorpusStore,
    backend: Any,
    *,
    max_corpus_chars: int,
    as_json: bool,
    rebuild: bool,
    keep_warm: bool,
    incremental: bool = True,
    repack: bool = False,
    card_pass: bool = False,
) -> Any:
    initial_capacity_source = backend.capacity_source
    local_model = initial_capacity_source.removeprefix("local:") if initial_capacity_source.startswith("local:") else ""
    cleanup_eligible = False
    cleanup_model = None
    packing = "sorted_greedy" if (repack or not incremental) else "append_stable"
    try:
        with expert_verb_lock(profile.name, "study") as acquired:
            if not acquired:
                raise StudyBackendError("A study operation is already running for this expert")
            chunks = None
            progress = None
            if local_model:
                chunks, progress = await _prepare_local_chunk_run(
                    profile.name, backend, rebuild, as_json, reuse_incremental=incremental and not rebuild
                )
                cleanup_eligible = True
                from deepr.backends.local import snapshot_ollama_cleanup_model

                cleanup_model = snapshot_ollama_cleanup_model(backend, initial_capacity_source)
            with companion_work("Study retained sources", console=console, enabled=not as_json) as status:
                result = await run_study(
                    expert_name=profile.name,
                    corpus=store,
                    completion=backend.completion,
                    max_output_tokens=getattr(backend, "max_output_tokens", None),
                    lens_keys=[lens.key for lens in resolved],
                    max_corpus_chars=max_corpus_chars,
                    chunk_chars=backend.chunk_chars,
                    packing=packing,
                    capacity_source=backend.capacity_source,
                    model=backend.model,
                    on_progress=None if as_json else status.update if status else _echo_progress,
                    checkpoint=_checkpoint_study(profile.name),
                    resume_from=None if chunks else _resume_source(profile.name, rebuild=rebuild),
                    chunk_checkpoint=chunks,
                    on_chunk_progress=progress,
                )
            if card_pass and not any(outcome.status == "capacity_refused" for outcome in result.outcomes):
                from deepr.experts.card_pass import run_card_pass, run_cross_source_card_pass

                exp_dir = canonical_expert_dir(profile.name)
                c_res = await run_card_pass(
                    expert_name=profile.name,
                    corpus=store,
                    expert_dir=exp_dir,
                    completion=backend.completion,
                    rebuild=rebuild,
                )
                cross = await run_cross_source_card_pass(
                    cards=c_res.cards,
                    corpus=store,
                    completion=backend.completion,
                )
                cross.corpus_fingerprint = result.outcomes[-1].corpus_fingerprint if result.outcomes else ""
                result.outcomes.append(cross)
                result.limitations.append(
                    f"Card pass: {c_res.built} card(s) built, {c_res.reused} reused; "
                    f"cross-source pass status={cross.status} ({len(cross.findings)} finding(s))."
                )
            if any(outcome.status == "capacity_refused" for outcome in result.outcomes):
                cleanup_eligible = False
            return result
    finally:
        # Pin weights during the run, release at the end. Leaving a large
        # model resident for the rest of the keep-alive window blocks every
        # other GPU user on the machine for work that is already finished.
        if cleanup_eligible and not keep_warm and cleanup_model:
            from deepr.backends.local import release_local_model, snapshot_ollama_cleanup_model

            if snapshot_ollama_cleanup_model(backend, initial_capacity_source) == cleanup_model:
                await release_local_model(cleanup_model)
