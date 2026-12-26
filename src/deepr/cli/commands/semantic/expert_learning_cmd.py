"""CLI commands for outcome-grounded reflection and TKG belief promotion."""

from __future__ import annotations

import json as _json

import click

from deepr.cli.commands.semantic.experts import expert
from deepr.cli.validation import ExpertNotFound
from deepr.experts.outcome_learning import build_outcome_reflection, stage_outcome_playbook_drafts
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.profile import ExpertStore
from deepr.experts.tkg_promotion import apply_tkg_promotion, preview_tkg_promotion


@expert.command(name="reflect-outcomes")
@click.argument("name")
@click.option(
    "--stage-playbooks",
    is_flag=True,
    help="Stage proposed failure-guard playbooks as drafts (never auto-approved).",
)
@click.option("--json", "as_json", is_flag=True, help="Emit deepr-outcome-reflection-v1 JSON.")
def expert_reflect_outcomes(name: str, stage_playbooks: bool, as_json: bool) -> None:
    """Analyze operator-attested outcomes and propose draft playbooks/alerts ($0)."""
    profile = ExpertStore().load(name)
    if profile is None:
        raise ExpertNotFound(name)

    expert_dir = canonical_expert_dir(profile.name)
    reflection = build_outcome_reflection(profile.name, expert_dir=expert_dir)
    if stage_playbooks:
        reflection["staging"] = stage_outcome_playbook_drafts(profile.name, reflection, expert_dir=expert_dir)

    if as_json:
        click.echo(_json.dumps(reflection, indent=2))
        return
    counts = reflection["counts"]
    click.echo(
        f"Outcome reflection for {profile.name} ($0.00): active={counts['active']} "
        f"(failed={counts['failed']}, mixed={counts['mixed']}), "
        f"alerts={len(reflection['belief_review_alerts'])}, "
        f"playbook_candidates={len(reflection['playbook_candidates'])}"
    )
    if stage_playbooks:
        staging = reflection["staging"]
        click.echo(
            f"Staged draft playbooks: {len(staging['staged_playbook_ids'])} "
            f"(duplicates skipped: {len(staging['skipped_duplicates'])})"
        )


@expert.command(name="promote-beliefs")
@click.argument("name")
@click.option(
    "--apply", is_flag=True, help="Commit eligible grounded brief positions and typed edges to canonical BeliefStore."
)
@click.option("--json", "as_json", is_flag=True, help="Emit deepr-tkg-promotion-v1 JSON.")
def expert_promote_beliefs(name: str, apply: bool, as_json: bool) -> None:
    """Preview or apply grounded brief position promotion into canonical TKG ($0)."""
    profile = ExpertStore().load(name)
    if profile is None:
        raise ExpertNotFound(name)

    expert_dir = canonical_expert_dir(profile.name)
    result = (
        apply_tkg_promotion(profile.name, expert_dir=expert_dir)
        if apply
        else preview_tkg_promotion(profile.name, expert_dir=expert_dir)
    )

    if as_json:
        click.echo(_json.dumps(result, indent=2))
        return
    if apply:
        click.echo(
            f"Promoted canonical TKG for {profile.name} ($0.00): "
            f"beliefs_added={result['beliefs_added']}, edges_added={result['edges_added']}, "
            f"skipped_positions={len(result['skipped_positions'])}"
        )
    else:
        click.echo(
            f"TKG promotion preview for {profile.name} ($0.00): status={result['status']}, "
            f"belief_candidates={len(result['belief_candidates'])}, "
            f"edge_candidates={len(result['edge_candidates'])}, "
            f"skipped_positions={len(result['skipped_positions'])}. Pass --apply to commit."
        )
