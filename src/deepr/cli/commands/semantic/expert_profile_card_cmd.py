"""CLI: `deepr expert profile` - the expert's own account of how it reads its subject.

Everything else in the expert loop is about the material: what was retained,
what a lens found, which positions the findings support. None of it asks the
expert what it now thinks, and that is the difference between an index and
someone worth consulting.

This is also the missing rung. `expert health` reads `standpoint` from
`profile_card.json` for `has_perspective`, and nothing wrote that file, so the
top of the ladder was unreachable and the next action said "run profile" for a
command that did not exist.

The shift history is the part that matters most. Every study recomputes the
brief from the corpus, so nothing an expert concluded survives the next pass.
A profile is append-only: when a re-read moves the standpoint, the old one is
kept alongside what moved it. That history is the only place elapsed time
turns into something an expert has rather than something it has merely done.

$0. One model call, local or prepaid plan.
"""

from __future__ import annotations

import asyncio
import json
import sys
import unicodedata
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import click
from filelock import Timeout
from rich.markup import escape

from deepr.cli.colors import console, print_header, print_key_value, print_success, print_warning
from deepr.cli.commands.semantic.experts import expert
from deepr.cli.commands.semantic.study_backend import StudyBackendError, build_study_backend
from deepr.cli.validation import ExpertNotFound
from deepr.experts.expert_layout import part_in, self_path
from deepr.experts.expert_profile_card import (
    ExpertProfile,
    build_profile_prompt,
    parse_profile,
    shown_prior_standpoint,
)
from deepr.experts.model_provenance import record as provenance_record
from deepr.experts.paths import canonical_expert_dir, expert_names_lock
from deepr.utils.atomic_io import atomic_write_json

_MAX_MATERIAL_CHARS = 60_000


def canonical_profile_path(expert_name: str) -> Path:
    """Where the profile lives, and where `expert health` looks for it."""
    return self_path(expert_name)


def _names_already_taken(excluding: str) -> list[str]:
    """What the rest of the fleet answers to.

    Read from disk each time rather than cached: profiling several experts in
    one pass should let the second one see the name the first just chose.
    """
    taken: list[str] = []
    root = canonical_expert_dir("probe").parent
    if not root.is_dir():
        return taken
    owner = canonical_expert_dir(excluding)
    for directory in sorted(root.iterdir()):
        if not directory.is_dir() or directory == owner or directory.resolve().parent != root.resolve():
            continue
        try:
            path = part_in(directory, "self")
            if path.resolve().parent != directory.resolve() or path.is_symlink():
                continue
            account = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        name = account.get("chosen_name") if isinstance(account, dict) else None
        if isinstance(name, str) and name.strip():
            taken.append(" ".join(name.split()))
    return taken


def _load_profile(name: str) -> Any:
    from deepr.experts.profile import ExpertStore

    stored = ExpertStore().load(name)
    if not stored:
        raise ExpertNotFound(name)
    return stored


def _load_prior(expert_name: str) -> tuple[ExpertProfile | None, bytes | None]:
    """Retain the exact input so concurrent edits to metadata are visible too."""
    path = canonical_profile_path(expert_name)
    try:
        if path.is_symlink() or path.resolve().parent != canonical_expert_dir(expert_name).resolve():
            raise ValueError("Profile is redirected")
        if not path.exists():
            return None, None
        original = path.read_bytes()
        return ExpertProfile.for_refresh(json.loads(original.decode("utf-8")), expert_name), original
    except (OSError, OverflowError, RecursionError, TypeError, ValueError):
        click.echo(
            "Error: existing profile could not be read, so nothing was written. "
            "Shift history would have been lost. Repair self.json first.",
            err=True,
        )
        sys.exit(2)


def _name_key(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def _save_card(
    profile: ExpertProfile, prior: ExpertProfile | None, original: bytes | None, provenance: dict[str, Any]
) -> tuple[Path, dict[str, Any]]:
    """Serialize name allocation and recheck the prior only after generation."""
    if not profile.has_standpoint and profile.identity_status != "declined":
        raise ValueError("The model returned no usable standpoint.")
    if (
        prior
        and prior.has_standpoint
        and profile.identity_status != "declined"
        and len(profile.shifts) == len(prior.shifts)
    ):
        if shown_prior_standpoint(prior) != profile.standpoint:
            raise ValueError("The proposed standpoint changed without a reason.")
        profile.standpoint = prior.standpoint
    directory = canonical_expert_dir(profile.expert_name)
    with expert_names_lock(directory.parent):
        if not directory.is_dir() or _load_prior(profile.expert_name)[1] != original:
            raise ValueError("Profile changed during generation. Read it again before retrying.")
        if profile.chosen_name and not (prior and prior.chosen_name.strip()):
            if _name_key(profile.chosen_name) in {_name_key(n) for n in _names_already_taken(profile.expert_name)}:
                raise ValueError("Another specialist already uses the proposed name. Retry with a distinct name.")
        path = canonical_profile_path(profile.expert_name)
        payload = {**profile.to_dict(), "model_provenance": provenance}
        atomic_write_json(path, payload, fsync=True)
        return path, payload


def _material(expert_name: str) -> tuple[str, str, int]:
    """What the expert has read: its brief and what the study found.

    Returns (material, corpus_fingerprint, sources_read). The fingerprint is
    carried so a later profile can tell "I re-read the same corpus and changed
    my mind" from "the corpus grew under me".
    """
    from deepr.experts.brief import render_brief
    from deepr.experts.consult_context import load_brief, load_study

    directory = canonical_expert_dir(expert_name)
    brief = load_brief(part_in(directory, "hold_current"))
    if brief is None or not brief.positions:
        # An empty brief is worse than a missing one, because it looks like
        # material. Measured: a timed-out synthesis left a brief holding zero
        # positions and only a limitation, and profiling against it produced a
        # standpoint about the pipeline failing instead of about the subject.
        # The "did it return a standpoint" check cannot catch that - a
        # description of the failure is a perfectly non-empty standpoint.
        detail = "has no brief" if brief is None else "has a brief holding no positions"
        click.echo(
            f"Error: {expert_name} {detail}, so it has not landed anywhere to describe. "
            f'Next: deepr expert brief "{expert_name}"',
            err=True,
        )
        sys.exit(2)

    study = load_study(part_in(directory, "noticed"))
    # The fingerprint lives on each LensOutcome, not on the result. Reading it
    # off the result returned "" every time, so the one field designed to
    # anchor a change of mind to a corpus state never held a value. Take the
    # newest lens's fingerprint: all lenses in a completed pass share one, and
    # in a resumed pass the newest is the corpus the standpoint was formed on.
    fingerprint = ""
    for outcome in reversed(list(getattr(study, "outcomes", []) or [])) if study else []:
        if candidate := str(getattr(outcome, "corpus_fingerprint", "") or ""):
            fingerprint = candidate
            break
    sources = int(getattr(getattr(study, "independence", None), "source_count", 0) or 0) if study else 0
    return render_brief(brief)[:_MAX_MATERIAL_CHARS], fingerprint, sources


def _parse_json(text: str) -> dict[str, Any]:
    candidate = (text or "").strip()
    start, end = candidate.find("{"), candidate.rfind("}")
    if start != -1 and end > start:
        candidate = candidate[start : end + 1]
    try:
        parsed = json.loads(candidate)
    except (RecursionError, ValueError, TypeError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _render_lists(profile: ExpertProfile) -> None:
    """The three lists, in the order someone choosing an expert wants them.

    A table rather than three near-identical blocks: they differ only in
    heading, colour and which attribute they read, and writing that out three
    times is where the branch count came from.
    """
    sections = (
        ("Would be glad to be asked about", "accent", profile.glad_to_be_asked_about, False),
        ("Still working on", "warning", profile.open_questions, False),
        ("Knows it is weak on", "muted", profile.where_it_is_weak, True),
    )
    for heading, colour, items, dim_items in sections:
        if not items:
            continue
        console.print(f"\n[{colour}]{heading}[/{colour}]")
        for item in items:
            console.print(f"  [muted]- {escape(item)}[/muted]" if dim_items else f"  - {escape(item)}")


def _render(profile: ExpertProfile, *, path: Path) -> None:
    if profile.chosen_name:
        print_key_value("Calls itself", escape(profile.chosen_name))
    if profile.standpoint:
        console.print(f"\n[text]{escape(profile.standpoint)}[/text]")
    if profile.preferred_lens:
        console.print(f"\n[muted]Reads it best through: {escape(profile.preferred_lens)}[/muted]")

    _render_lists(profile)

    if profile.shifts:
        console.print(f"\n[live]Has changed its mind {len(profile.shifts)} time(s)[/live]")
        for shift in profile.shifts[-3:]:
            console.print(f"  - was: {escape(shift.was)}")
            console.print(f"    now: {escape(shift.now)}")
            console.print(f"    [muted]because: {escape(shift.because)}[/muted]")

    for note in profile.concerns():
        print_warning(note)

    console.print()
    print_success(f"Written to {path}")
    _render_portrait_if_free(profile)


def _render_portrait_if_free(profile: Any) -> None:
    """Point operators to the separate opt-in $0 portrait command without auto-rendering."""
    expert_name = str(getattr(profile, "expert_name", "") or "expert")
    console.print(
        f"[muted]Portrait generation is opt-in and not automatic. Preview with: "
        f'deepr expert portrait "{escape(expert_name)}" --preview[/muted]'
    )


def _handle_profile_preview(expert_name: str, *, as_json: bool) -> None:
    from deepr.experts.milestone_identity import inspect_identity_stage

    stage = inspect_identity_stage(
        expert_name, directory=canonical_expert_dir(expert_name), include_private_paths=False
    )
    if as_json:
        click.echo(json.dumps(stage, indent=2))
        return
    print_header(f"Identity Stage Preview: {expert_name}")
    print_key_value("Filed ID", stage["filed_id"])
    print_key_value("Status", stage["status"])
    print_key_value("Milestone", f"{stage['milestone_state']} ({stage['milestone_reason']})")
    print_key_value("Temporal Belief Store", f"{stage['tkg_status']} ({stage['tkg_belief_count']} belief(s))")
    print_key_value("Cost Preview", f"${stage['cost_preview']['estimated_usd']:.2f} ({stage['cost_preview']['scope']})")
    for cmd in stage.get("next_commands", []):
        print_key_value("Next", cmd)


def _handle_profile_decline(expert_name: str, *, reason: str, as_json: bool) -> None:
    from deepr.experts.milestone_identity import record_identity_decline

    stage = record_identity_decline(expert_name, reason=reason, directory=canonical_expert_dir(expert_name))
    if as_json:
        click.echo(json.dumps(stage, indent=2))
    else:
        print_success(f"Recorded opt-out from personal identity for {expert_name}.")


def _build_profile_prompt_for_run(
    stored_name: str, *, material: str, prior: ExpertProfile | None, milestone: bool
) -> tuple[str, dict[str, Any] | None]:
    if not milestone:
        prompt = build_profile_prompt(
            stored_name, material=material, prior=prior, taken_names=_names_already_taken(stored_name)
        )
        return prompt, None
    from deepr.experts.milestone_identity import (
        build_milestone_context_packet,
        build_milestone_reflection_prompt,
        evaluate_identity_milestone,
    )

    directory = canonical_expert_dir(stored_name)
    gate = evaluate_identity_milestone(stored_name, directory=directory)
    if not gate["eligible"]:
        raise ValueError(f"Milestone prompt skipped ({gate['state']}): {gate['reason']}")
    packet = build_milestone_context_packet(stored_name, directory=directory)
    if packet["tkg_status"] == "corrupt":
        raise ValueError("Milestone prompt skipped (blocked_corrupt_tkg): Temporal belief store is unreadable.")
    prompt = build_milestone_reflection_prompt(
        stored_name, packet=packet, prior=prior, taken_names=_names_already_taken(stored_name)
    )
    return prompt, packet


def _record_milestone_entry(profile: ExpertProfile, parsed: dict[str, Any], packet: dict[str, Any] | None) -> None:
    if packet is None:
        return
    entry = {
        "at": datetime.now(UTC).isoformat(),
        "milestone_id": str(packet.get("milestone_id") or ""),
        "corpus_fingerprint": str(packet.get("corpus_fingerprint") or ""),
        "tkg_status": str(packet.get("tkg_status") or "empty"),
        "summary": str(parsed.get("research_summary") or parsed.get("standpoint") or "")[:400],
        "uncertainties": list(profile.open_questions[:4]),
        "name_retained": profile.chosen_name,
    }
    if packet.get("tkg_revision_token"):
        entry["tkg_revision_token"] = str(packet["tkg_revision_token"])
    profile.milestone_reflections = [*profile.milestone_reflections, entry]


@expert.command(name="profile")
@click.argument("name")
@click.option("--local", is_flag=True, help="Use local Ollama ($0)")
@click.option("--plan", default=None, help="Prepaid plan backend id (e.g. claude)")
@click.option("--plan-model", default=None, help="Model for the plan backend")
@click.option("--model", default=None, help="Explicit local model")
@click.option("--preview", is_flag=True, help="Read-only $0 preview of identity stage and next commands")
@click.option("--milestone", is_flag=True, help="Run the milestone reflection prompt against the grounded packet")
@click.option("--decline", is_flag=True, help="Record explicit opt-out without model calls")
@click.option("--decline-reason", default="", help="Optional reason recorded with --decline")
@click.option("--json", "as_json", is_flag=True, help="Emit the profile JSON")
def expert_profile_cmd(
    name: str,
    local: bool,
    plan: str | None,
    plan_model: str | None,
    model: str | None,
    preview: bool,
    milestone: bool,
    decline: bool,
    decline_reason: str,
    as_json: bool,
) -> None:
    """Ask NAME to account for how it reads its own subject ($0)."""
    stored = _load_profile(name)
    if preview:
        _handle_profile_preview(stored.name, as_json=as_json)
        return
    if decline:
        _handle_profile_decline(stored.name, reason=decline_reason, as_json=as_json)
        return

    material, fingerprint, sources = _material(stored.name)
    prior, original = _load_prior(stored.name)

    try:
        prompt, packet = _build_profile_prompt_for_run(stored.name, material=material, prior=prior, milestone=milestone)
        backend = build_study_backend(profile=stored, local=local, plan=plan, plan_model=plan_model, model=model)
    except (StudyBackendError, ValueError) as exc:
        click.echo(f"Error: {exc}", err=True)
        sys.exit(2)

    if not as_json:
        print_header(f"Profile: {stored.name}")
        print_key_value("Capacity", backend.cost_note)
        if prior is not None:
            print_key_value("Prior standpoint", "shown, so a change of mind can be recorded as one")

    try:
        raw = asyncio.run(backend.completion(prompt))
    except Exception as exc:
        click.echo(f"Error: the model call failed: {type(exc).__name__}: {exc}", err=True)
        sys.exit(2)

    parsed = _parse_json(raw)
    try:
        profile = parse_profile(
            parsed,
            expert_name=stored.name,
            at=datetime.now(UTC).isoformat(),
            prior=prior,
            corpus_fingerprint=fingerprint,
            sources_read=sources,
        )
        _record_milestone_entry(profile, parsed, packet)
    except ValueError as error:
        click.echo(f"Error: {error}. Any existing profile has been left alone.", err=True)
        sys.exit(2)

    provenance = provenance_record(backend.capacity_source, backend.model).to_dict()

    try:
        path, payload = _save_card(profile, prior, original, provenance)
    except (ValueError, Timeout) as error:
        click.echo(f"Error: {error} Existing profile left alone.", err=True)
        sys.exit(2)

    if as_json:
        click.echo(json.dumps(payload, indent=2))
    else:
        _render(profile, path=path)
