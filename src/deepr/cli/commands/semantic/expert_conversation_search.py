"""`deepr expert search-conversations`: find past turns in saved chats."""

from __future__ import annotations

import json
import sys

import click
from rich.markup import escape

from deepr.cli.colors import console, print_error, print_key_value, print_section_header
from deepr.cli.commands.semantic.experts import expert
from deepr.cli.validation import ExpertNotFound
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
        raise ExpertNotFound(name)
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


@expert.command(name="conversation-tree")
@click.argument("conversation_id")
@click.option(
    "--owner-id",
    default="mcp:stdio:local-v1",
    show_default=True,
    help="Conversation owner identity binding.",
)
@click.option("--json", "json_output", is_flag=True, help="Emit machine-readable JSON.")
def expert_conversation_tree(conversation_id: str, owner_id: str, json_output: bool) -> None:
    """Inspect a durable conversation's branch family tree and turn lineage ($0)."""
    from deepr.experts.conversation.models import ConversationError
    from deepr.experts.conversation.store import ExpertConversationStore
    from deepr.experts.conversation.tree import build_conversation_tree, render_conversation_tree

    store = ExpertConversationStore()
    try:
        tree = build_conversation_tree(store, owner_id=owner_id, conversation_id=conversation_id)
    except ConversationError as exc:
        if json_output:
            click.echo(json.dumps(exc.to_envelope(), indent=2))
        else:
            print_error(exc.safe_message)
        sys.exit(2)

    if json_output:
        click.echo(json.dumps(tree, indent=2))
        return

    rendered = render_conversation_tree(tree)
    print_section_header(f"Conversation Tree ({tree['root_conversation_id']})")
    click.echo(rendered)
