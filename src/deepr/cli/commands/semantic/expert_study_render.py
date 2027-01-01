"""Presentation helpers for the expert study command."""

from __future__ import annotations

from typing import Any

from deepr.cli.colors import console, print_key_value, print_success, print_warning
from deepr.cli.companion import print_companion
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.notebook import NOTEBOOK_MARKER, anchor_diagnostic_summary, build_notebook
from deepr.experts.paths import canonical_expert_dir


def _render_study_summary(result: Any) -> None:
    if (
        getattr(result, "exit_code", None) == 0
        and result.findings
        and len(result.findings) == len(result.grounded_findings)
    ):
        print_companion("success", "Findings have recorded legacy lexical hits", console=console)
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
    print_key_value("Findings with legacy lexical hits", str(len(result.grounded_findings)))
    print_key_value("Recorded lexical diagnostics", anchor_diagnostic_summary(result.findings))
    print_key_value("Semantic status", "Unknown (this proposal view does not verify meaning)")
    # Shown always, including when it is zero. A pass that compared no sources
    # can still report dozens of findings and read as a success, which is
    # exactly what happened before this line existed.
    print_key_value("Legacy lexical hits in 2+ sources", str(len(result.cross_source_findings)))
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
