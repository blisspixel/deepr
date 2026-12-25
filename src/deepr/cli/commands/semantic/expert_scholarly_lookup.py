"""Explicit read-only scholarly metadata lookup, separate from acquisition."""

from __future__ import annotations

import json

import click

from deepr.cli.commands.semantic.experts import expert
from deepr.experts.scholarly_lookup import lookup_identifiers


@expert.command(name="scholarly-lookup")
@click.option("--pmid", "pmids", multiple=True, help="Exact PubMed ID (repeatable).")
@click.option("--doi", "dois", multiple=True, help="Exact bare DOI (repeatable).")
@click.option("--json", "as_json", is_flag=True, help="Emit bounded metadata/availability receipt.")
@click.pass_context
def scholarly_lookup(ctx: click.Context, pmids: tuple[str, ...], dois: tuple[str, ...], as_json: bool) -> None:
    """Look up up to four public scholarly IDs in Europe PMC ($0, no inference).

    Metadata only. Does not retain abstracts, fetch full text, or modify an
    expert. Existing acquire failures remain separate records. The supplied
    identifiers are sent to the public Europe PMC endpoint.
    """
    try:
        receipt = lookup_identifiers(pmids, dois)
    except ValueError as exc:
        raise click.UsageError(str(exc)) from exc
    if as_json:
        click.echo(json.dumps(receipt.to_dict(), indent=2, sort_keys=True))
    else:
        click.echo(f"Europe PMC metadata discovery: {receipt.status} (requests: {receipt.request_count}, $0)")
        for item in receipt.records:
            click.echo(
                f"{item.requested.kind.upper()} {item.requested.value}: {item.status} - {item.record_url or item.detail}"
            )
            if item.status == "matched":
                click.echo(
                    f"  Abstract available: {item.abstract_available}; OA reported: {item.open_access_reported}; licence: {item.reported_license}"
                )
        click.echo(receipt.detail)
        click.echo("No text retained, no full text fetched, and no corpus changed.")
    ctx.exit(receipt.exit_code)
