"""Review-gated $0 procedural playbook CLI commands (S3 seam)."""

from __future__ import annotations

import json

import click

from deepr.cli.commands.semantic.experts import expert
from deepr.cli.validation import ExpertNotFound
from deepr.experts.playbooks import (
    ALLOWED_PLAYBOOK_STATUSES,
    PlaybookError,
    PlaybookStore,
    serialize_playbooks,
)
from deepr.experts.profile import ExpertStore


def _require_expert_name(name: str) -> str:
    profile = ExpertStore().load(name)
    if profile is None:
        raise ExpertNotFound(name)
    return profile.name


@expert.group(name="playbooks")
def expert_playbooks() -> None:
    """Manage review-gated non-executable procedural playbooks ($0, S3 seam)."""


@expert_playbooks.command(name="list")
@click.argument("name")
@click.option(
    "--status",
    type=click.Choice(sorted(ALLOWED_PLAYBOOK_STATUSES)),
    default=None,
    help="Filter playbooks by review lifecycle status.",
)
@click.option("--json", "json_output", is_flag=True, help="Emit structured JSON output.")
def list_playbooks_cmd(name: str, status: str | None, json_output: bool) -> None:
    """List procedural playbooks for an expert ($0, read-only)."""
    expert_name = _require_expert_name(name)
    try:
        items = PlaybookStore(expert_name).list_all(status=status)
    except PlaybookError as exc:
        raise click.ClickException(str(exc)) from exc
    payload = serialize_playbooks(expert_name, items)
    if json_output:
        click.echo(json.dumps(payload, indent=2, sort_keys=True))
        return
    if not items:
        click.echo(f"No procedural playbooks recorded for {expert_name}.")
        return
    click.echo(f"Procedural playbooks for {expert_name} ({len(items)}, $0, non-executable):")
    for pb in items:
        click.echo(f"  [{pb.status}] {pb.playbook_id}: {pb.title} ({len(pb.steps)} steps)")


@expert_playbooks.command(name="propose")
@click.argument("name")
@click.option("--title", required=True, help="Short descriptive playbook title.")
@click.option("--applicability", required=True, help="Conditions where this investigation method applies.")
@click.option("--step", "steps", multiple=True, required=True, help="Ordered investigation step (repeat 2-12 times).")
@click.option("--input", "required_inputs", multiple=True, help="Required input or artifact before starting.")
@click.option("--counterexample", "counterexamples", multiple=True, help="Case where this procedure does not apply.")
@click.option("--source-ref", "source_refs", multiple=True, help="Supporting corpus SHA256 or episode reference.")
@click.option("--note", default="", help="Optional provenance note for the proposal.")
@click.option("--json", "json_output", is_flag=True, help="Emit created draft playbook as JSON.")
def propose_playbook_cmd(
    name: str,
    title: str,
    applicability: str,
    steps: tuple[str, ...],
    required_inputs: tuple[str, ...],
    counterexamples: tuple[str, ...],
    source_refs: tuple[str, ...],
    note: str,
    json_output: bool,
) -> None:
    """Stage a new procedural playbook as draft (never auto-approved, $0)."""
    expert_name = _require_expert_name(name)
    try:
        record = PlaybookStore(expert_name).propose(
            title=title,
            applicability=applicability,
            steps=steps,
            required_inputs=required_inputs,
            counterexamples=counterexamples,
            source_refs=source_refs,
            note=note,
        )
    except PlaybookError as exc:
        raise click.ClickException(str(exc)) from exc
    if json_output:
        click.echo(json.dumps(record.to_dict(), indent=2, sort_keys=True))
        return
    click.echo(f"Proposed draft playbook {record.playbook_id} for {expert_name}: {record.title}")


@expert_playbooks.command(name="approve")
@click.argument("name")
@click.argument("playbook_id")
@click.option("--note", "review_note", default="", help="Optional review rationale.")
@click.option("--yes", "-y", is_flag=True, help="Explicitly confirm operator review promotion from draft to reviewed.")
@click.option("--json", "json_output", is_flag=True, help="Emit approved playbook as JSON.")
def approve_playbook_cmd(
    name: str,
    playbook_id: str,
    review_note: str,
    yes: bool,
    json_output: bool,
) -> None:
    """Promote a draft playbook to reviewed after explicit operator confirmation ($0)."""
    if not yes:
        raise click.ClickException("Playbook approval requires explicit operator confirmation (--yes).")
    expert_name = _require_expert_name(name)
    try:
        record = PlaybookStore(expert_name).approve(playbook_id, review_note=review_note)
    except PlaybookError as exc:
        raise click.ClickException(str(exc)) from exc
    if json_output:
        click.echo(json.dumps(record.to_dict(), indent=2, sort_keys=True))
        return
    click.echo(f"Approved playbook {record.playbook_id} for {expert_name} (status: {record.status}).")


@expert_playbooks.command(name="deprecate")
@click.argument("name")
@click.argument("playbook_id")
@click.option("--reason", required=True, help="Recorded reason for retiring the playbook.")
@click.option("--yes", "-y", is_flag=True, help="Explicitly confirm operator deprecation.")
@click.option("--json", "json_output", is_flag=True, help="Emit deprecated playbook as JSON.")
def deprecate_playbook_cmd(
    name: str,
    playbook_id: str,
    reason: str,
    yes: bool,
    json_output: bool,
) -> None:
    """Deprecate a playbook while preserving immutable revision history ($0)."""
    if not yes:
        raise click.ClickException("Playbook deprecation requires explicit operator confirmation (--yes).")
    expert_name = _require_expert_name(name)
    try:
        record = PlaybookStore(expert_name).deprecate(playbook_id, reason=reason)
    except PlaybookError as exc:
        raise click.ClickException(str(exc)) from exc
    if json_output:
        click.echo(json.dumps(record.to_dict(), indent=2, sort_keys=True))
        return
    click.echo(f"Deprecated playbook {record.playbook_id} for {expert_name}: {record.deprecation_reason}")
