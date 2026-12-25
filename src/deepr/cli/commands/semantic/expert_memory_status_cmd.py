"""CLI command for read-only draft-evidence-vs-canonical-TKG lifecycle status (#481)."""

from __future__ import annotations

import json

import click

from deepr.cli.colors import print_header, print_key_value
from deepr.cli.commands.semantic.experts import expert
from deepr.cli.validation import ExpertNotFound
from deepr.experts.memory_lifecycle_status import inspect_memory_lifecycle
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.profile import ExpertStore


@expert.command(name="memory-status")
@click.argument("name")
@click.option("--json", "as_json", is_flag=True, help="Emit machine-readable memory lifecycle JSON")
def expert_memory_status(name: str, as_json: bool) -> None:
    """Show retained corpus, draft evidence graph, canonical TKG, and wiki state ($0, read-only)."""
    profile = ExpertStore().load(name)
    if not profile:
        raise ExpertNotFound(name)
    report = inspect_memory_lifecycle(
        profile.name,
        directory=canonical_expert_dir(profile.name),
        include_private_paths=False,
    )
    if as_json:
        click.echo(json.dumps(report, indent=2))
        return

    print_header(f"Memory Lifecycle: {profile.name}")
    corpus = report["retained_corpus"]
    graph = report["evidence_graph"]
    tkg = report["canonical_tkg"]
    wiki = report["derived_wiki"]
    print_key_value(
        "Retained Corpus", f"{corpus['status']} ({corpus['source_count']} sources, {corpus['verified_bytes']} bytes)"
    )
    print_key_value(
        "Draft Brief", f"{report['draft_brief']['status']} (binding={report['draft_brief']['study_binding']})"
    )
    print_key_value(
        "Draft Evidence Graph",
        f"{graph['status']} ({graph['node_count']} nodes, {graph['edge_count']} edges, is_canonical_tkg=False)",
    )
    print_key_value(
        "Canonical TKG",
        f"{tkg['status']} ({tkg['active_beliefs']} active, {tkg['archived_beliefs']} archived, {tkg['typed_edges']} edges)",
    )
    print_key_value("Derived Wiki", f"{wiki['status']} (authored_notes_preserved={wiki['authored_notes_preserved']})")
