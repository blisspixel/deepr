"""CLI commands for cross-project specialist discovery and scoped handoff (#484)."""

from __future__ import annotations

import json
from pathlib import Path

import click

from deepr.cli.colors import print_header, print_key_value
from deepr.cli.commands.semantic.experts import expert
from deepr.experts.cross_project_reuse import (
    ProjectScopeBoundary,
    build_scoped_project_brief,
    discover_reusable_specialists,
)


@expert.command(name="discover")
@click.argument("query")
@click.option("--scope", "scope_filter", default=None, help="Require declared scope/domain/question substring")
@click.option("--max-results", default=10, type=int, help="Maximum specialists to return (1-50)")
@click.option("--experts-root", type=click.Path(path_type=Path), default=None, help="Optional experts root override")
@click.option("--json", "as_json", is_flag=True, help="Emit machine-readable discovery JSON")
def expert_discover(
    query: str,
    scope_filter: str | None,
    max_results: int,
    experts_root: Path | None,
    as_json: bool,
) -> None:
    """Discover existing specialists by declared field, scope, evidence, and deliverables ($0, read-only)."""
    try:
        report = discover_reusable_specialists(
            query,
            experts_root=experts_root,
            scope_filter=scope_filter,
            max_results=max_results,
        )
    except ValueError as exc:
        raise click.UsageError(str(exc)) from exc
    if as_json:
        click.echo(json.dumps(report, indent=2))
        return

    print_header(f"Specialist Discovery: {report['match_status']}")
    print_key_value("Matches", str(report["match_count"]))
    for row in report["matches"]:
        click.echo(
            f"- {row['expert_name']} (id={row['stable_expert_id']}, "
            f"sources={row['retained_sources']}, domain={row['domain']})"
        )
    if not report["matches"]:
        click.echo(report["message"])


@expert.command(name="brief-handoff")
@click.argument("name")
@click.option("--project-id", required=True, help="Target consuming project identifier")
@click.option("--question", required=True, help="Bounded project-specific question")
@click.option("--host-id", default="cli", help="Calling harness or agent identifier")
@click.option(
    "--authorize-scope",
    is_flag=True,
    help="Explicit operator/caller authorization; project_id alone does not grant access",
)
@click.option("--allowed-origin", "allowed_origins", multiple=True, help="Exact origin key or HTTP(S) hostname")
@click.option(
    "--source-sha256",
    "source_pins",
    multiple=True,
    help="Require this exact active source digest. Repeat for a set. All must verify.",
)
@click.option("--private-marker", "private_markers", multiple=True, help="Private marker blocked from disclosure")
@click.option(
    "--inapplicable-context",
    "inapplicable_contexts",
    multiple=True,
    help="Keywords marking rules inapplicable in the target project",
)
@click.option("--temp-context", "temporary_context", multiple=True, help="Ephemeral project note (never persisted)")
@click.option("--as-of", default=None, help="Optional ISO 8601 observation cutoff")
@click.option("--experts-root", type=click.Path(path_type=Path), default=None, help="Optional experts root override")
@click.option("--json", "as_json", is_flag=True, help="Emit machine-readable scoped brief JSON")
def expert_brief_handoff(
    name: str,
    project_id: str,
    question: str,
    host_id: str,
    authorize_scope: bool,
    allowed_origins: tuple[str, ...],
    source_pins: tuple[str, ...],
    private_markers: tuple[str, ...],
    inapplicable_contexts: tuple[str, ...],
    temporary_context: tuple[str, ...],
    as_of: str | None,
    experts_root: Path | None,
    as_json: bool,
) -> None:
    """Export a read-only, scope-validated evidence brief for another project ($0, no memory mutation)."""
    try:
        boundary = ProjectScopeBoundary(
            project_id=project_id,
            host_id=host_id,
            question=question,
            scope_authorized=authorize_scope,
            allowed_origins=allowed_origins,
            allowed_source_shas=frozenset(source_pins) if source_pins else None,
            private_markers=private_markers,
            inapplicable_contexts=inapplicable_contexts,
            temporary_context=temporary_context,
            as_of=as_of,
        )
        brief_payload = build_scoped_project_brief(name, boundary, experts_root=experts_root)
    except ValueError as exc:
        raise click.UsageError(str(exc)) from exc
    if as_json:
        click.echo(json.dumps(brief_payload, indent=2))
        return

    print_header(f"Scoped Brief Handoff: {brief_payload['expert_name']}")
    print_key_value("Stable Expert ID", str(brief_payload["stable_expert_id"]))
    print_key_value("Abstained", str(brief_payload["abstained"]))
    if brief_payload["abstained"]:
        click.echo(str(brief_payload["abstention_reason"]))
        return
    claims = brief_payload["durable_base_expertise"]["claims"]
    print_key_value("Scoped Claims", str(len(claims)))
    print_key_value("Request Digest", str(brief_payload["request_digest"]))
