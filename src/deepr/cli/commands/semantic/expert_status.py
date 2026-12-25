"""CLI: `deepr expert status` - where one expert is in the loop, and why.

The loop is seven stages, each writing a JSON file the next reads. Asked what
was wrong with that as a harness, Deepr's own harness-design expert answered:

    Loose JSON handoffs create hidden coupling. Schema drift, partial writes,
    stale files, incompatible versions and missing provenance can silently
    corrupt later stages. [...] Producing every JSON file does not prove the
    final result is correct.

Both halves happened here in one afternoon. A synthesis timed out; a brief was
written holding zero positions; the command exited 0 printing the path. The
profile stage read that file, found it present and parseable, and produced a
standpoint about *the pipeline failing* rather than about the subject.

``stage_contract`` encodes the fix declaratively. This is the surface that
makes it visible: what is done, what is ready, what is blocked and by what, and
- the one no existing view could show - what **failed**, meaning the artifact
exists and does not carry what it promised.

$0. Reads files, calls no model, touches no network.
"""

from __future__ import annotations

import json
from pathlib import Path
from subprocess import list2cmdline
from typing import Any

import click

from deepr.cli.colors import console, print_header, print_key_value, print_warning
from deepr.cli.commands.semantic.experts import expert
from deepr.cli.validation import ExpertNotFound
from deepr.experts.expert_layout import resolve_relative
from deepr.experts.formation import read_formation_state
from deepr.experts.formation_diagnostics import build_formation_status_receipt
from deepr.experts.memory_lifecycle_status import inspect_memory_lifecycle
from deepr.experts.milestone_identity import inspect_identity_stage
from deepr.experts.next_actions import formation_next_action
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.stage_contract import STAGES, StageState, evaluate_all, next_stage

_STATUS_COLOR = {"done": "success", "ready": "accent", "failed": "error", "blocked": "warning"}

_STATUS_MEANING = {
    "done": "produced what it promised",
    "ready": "inputs are satisfied, has not run",
    "failed": "the artifact exists and carries nothing",
    "blocked": "an input is missing or empty",
}


def _load_profile(name: str) -> Any:
    from deepr.experts.profile import ExpertStore

    profile = ExpertStore().load(name)
    if not profile:
        raise ExpertNotFound(name)
    return profile


def _read_artifacts(directory: Path) -> dict[str, dict[str, Any] | None]:
    """Load every artifact the contract refers to, or None where unusable.

    Missing and unparseable are deliberately the same value. An input that
    cannot be read is no more usable than one that is absent, and treating a
    corrupt file as present is how the corruption reaches the next stage.
    """
    wanted = {stage.produces for stage in STAGES if stage.produces}
    wanted |= {requirement.artifact for stage in STAGES for requirement in stage.requires}

    artifacts: dict[str, dict[str, Any] | None] = {}
    for relative in sorted(wanted):
        path = resolve_relative(directory, relative)
        if not path.exists():
            artifacts[relative] = None
            continue
        try:
            if path.suffix == ".jsonl":
                from deepr.experts.corpus_store import active_source_count

                artifacts[relative] = {"active_count": active_source_count(path.read_text(encoding="utf-8"))}
            else:
                loaded = json.loads(path.read_text(encoding="utf-8"))
                artifacts[relative] = loaded if isinstance(loaded, dict) else None
        except (json.JSONDecodeError, OSError, TypeError, ValueError):
            artifacts[relative] = None
    return artifacts


def _formation_status(
    name: str,
    artifacts: dict[str, dict[str, Any] | None],
    states: list[StageState],
    formation: dict[str, Any] | None,
) -> dict[str, Any] | None:
    """Expose candidate study failure without publishing it as current knowledge."""
    action = None
    if formation and not any(state.name == "brief" and state.succeeded for state in states):
        action = formation_next_action(
            name,
            has_sources=any(bool((value or {}).get("active_count")) for value in artifacts.values()),
            formation=formation,
        )
        if (formation or {}).get("study_attempt"):
            for state in states:
                if state.name == "study" and not state.produced:
                    state.produced, state.succeeded, state.blockers = True, False, []
                    state.success_means = f"Candidate study retained, not published. {action['reason']}"

    return action


def _print_formation_section(formation: dict[str, Any] | None, diagnostics: dict[str, Any]) -> None:
    if formation:
        print_key_value("Formation", f"{formation.get('status', 'unknown')}: {formation.get('progress', '')}")
        print_key_value("Formation observed", formation.get("updated_at", "unknown"))
        if diagnostics.get("failure_category") not in (None, "none"):
            print_key_value("Failure category", diagnostics["failure_category"])
            print_key_value("Prior brief intact", "yes" if diagnostics.get("prior_brief_intact") else "no")
    cov = diagnostics.get("coverage") or {}
    if cov.get("retained_sources"):
        print_key_value(
            "Corpus coverage",
            f"{cov.get('studied_sources', 0)}/{cov.get('retained_sources', 0)} studied, "
            f"{cov.get('cited_sources', 0)} cited, {cov.get('cross_source_findings_count', 0)} cross-source",
        )
    resume = diagnostics.get("resume_plan") or {}
    if formation and formation.get("status") != "research_complete":
        if resume.get("eligible"):
            print_key_value(
                "Pinned resume",
                f"eligible ({resume.get('reusable_chunks', 0)} reusable, {len(resume.get('missing_chunks', []))} missing)",
            )
        elif resume.get("reason_if_ineligible"):
            print_key_value("Pinned resume", f"ineligible ({resume['reason_if_ineligible']})")


@expert.command(name="status")
@click.argument("name")
@click.option("--json", "as_json", is_flag=True, help="Emit the stage states as JSON")
def expert_status(name: str, as_json: bool) -> None:
    """Show where NAME is in the loop, and what is blocking it ($0, no model).

    Four states, and the third is the one no other view could show:

    \b
      done     produced what it promised
      ready    inputs satisfied, has not run
      failed   the artifact exists and carries nothing
      blocked  an input is missing or empty

    A stage that wrote a file is not a stage that produced a result. Checking
    only for presence is what let a timed-out brief become a standpoint about
    the pipeline failing.

    EXAMPLES:

      deepr expert status "My Expert"
    """
    profile = _load_profile(name)
    artifacts = _read_artifacts(canonical_expert_dir(profile.name))
    states = evaluate_all(artifacts)
    try:
        formation = read_formation_state(profile.name)
    except (OSError, ValueError):
        formation = {"status": "unreadable", "progress": "Inspect formation/current.json before retrying the build."}

    action = _formation_status(profile.name, artifacts, states, formation)
    expert_dir = canonical_expert_dir(profile.name)
    diagnostics = build_formation_status_receipt(profile.name, directory=expert_dir)
    identity_stage = inspect_identity_stage(profile.name, directory=expert_dir, include_private_paths=False)
    memory_lifecycle = inspect_memory_lifecycle(profile.name, directory=expert_dir, include_private_paths=False)

    if as_json:
        payload = {
            "expert": profile.name,
            "stages": [state.to_dict() for state in states],
            "next": "build" if action else (nxt.name if (nxt := next_stage(states)) else None),
            "next_action": action,
            "cost_usd": 0.0,
            "formation": formation,
            "formation_diagnostics": diagnostics,
            "identity_stage": identity_stage,
            "memory_lifecycle": memory_lifecycle,
        }
        click.echo(json.dumps(payload, indent=2))
        return

    print_header(f"Status: {profile.name}")
    _print_formation_section(formation, diagnostics)
    print_key_value(
        "Identity Stage",
        f"{identity_stage['status']} (chosen_name={identity_stage['chosen_name'] or 'unset'}, "
        f"milestone={identity_stage['milestone_state']})",
    )
    print_key_value(
        "Memory Separation",
        f"evidence_graph={memory_lifecycle['evidence_graph']['node_count']} nodes (not canonical TKG), "
        f"canonical_tkg={memory_lifecycle['canonical_tkg']['status']} "
        f"({memory_lifecycle['canonical_tkg']['active_beliefs']} active beliefs)",
    )
    for state in states:
        colour = _STATUS_COLOR.get(state.status, "text")
        console.print(f"  [{colour}]{state.status:8s}[/{colour}] {state.name:10s} [muted]{state.success_means}[/muted]")
        for blocker in state.blockers:
            console.print(f"             [muted]blocked: {blocker.reason}[/muted]")
            console.print(f"             [muted]         fix with `deepr {blocker.fix}`[/muted]")

    console.print()
    if failed := [s for s in states if s.status == "failed"]:
        print_warning(
            f"{len(failed)} stage(s) wrote an artifact that carries nothing. Re-run those before "
            "building on top of them - a later stage cannot tell the difference."
        )

    if action:
        print_key_value("Next", list2cmdline(action["command_argv"][0]))
    elif nxt := next_stage(states):
        print_key_value("Next", f"{nxt.name} - {_STATUS_MEANING[nxt.status]}")
    else:
        print_key_value("Next", "nothing; every stage has produced what it promised")
