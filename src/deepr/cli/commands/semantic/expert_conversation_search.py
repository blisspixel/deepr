"""`deepr expert search-conversations`: find past turns in saved chats."""

from __future__ import annotations

import json
import sys

import click
from rich.markup import escape

from deepr.cli.colors import console, print_error, print_key_value, print_section_header
from deepr.cli.commands.semantic.experts import expert
from deepr.experts.conversation_search import search_conversations


@expert.command(name="search-conversations")
@click.argument("name")
@click.argument("query")
@click.option("--limit", type=click.IntRange(1, 200), default=20, show_default=True, help="Most turns to show.")
@click.option("--json", "json_output", is_flag=True, help="Emit machine-readable JSON.")
def expert_search_conversations(name: str, query: str, limit: int, json_output: bool) -> None:
    """Find past turns in an expert's saved conversations.

    Every word of QUERY must appear in a turn. Results are the turns
    themselves, newest session first, with their dates. Read-only and $0.

    EXAMPLES:
      deepr expert search-conversations "Water Systems" "intertie capacity"
      deepr expert search-conversations "Water Systems" backwash --json
    """
    from deepr.experts.profile import ExpertStore

    store = ExpertStore()
    profile = store.load(name)
    if profile is None:
        print_error(f"Expert not found: {name}")
        sys.exit(1)
    result = search_conversations(store.get_conversations_dir(profile.name), query, limit=limit)
    payload = {"expert_name": profile.name, **result.to_dict()}
    if json_output:
        click.echo(json.dumps(payload, indent=2, ensure_ascii=False))
        return

    print_section_header(f"Conversations: {profile.name}", f"Turns containing: {' '.join(result.terms)}")
    print_key_value("Sessions read", str(result.files_scanned))
    if result.files_skipped:
        print_key_value("Unreadable files skipped", str(result.files_skipped))
    if result.files_over_cap:
        print_key_value("Oldest files not read (cap)", str(result.files_over_cap))
    print_key_value("Matching turns", str(result.total_hits))
    if not result.hits:
        console.print("[muted]No saved turn contains every word of the query.[/muted]")
        return
    for hit in result.hits:
        when = hit.timestamp or hit.started_at or "undated"
        console.print(f"\n[bold]{escape(hit.session_id)}[/bold] [muted]turn {hit.turn}, {hit.role}, {when}[/muted]")
        console.print(f"  {escape(hit.snippet)}")
    if result.total_hits > len(result.hits):
        console.print(f"\n[muted]Showing {len(result.hits)} of {result.total_hits}. Use --limit for more.[/muted]")
