"""Register the offline $0 counterfactual epistemic replay suite."""

from __future__ import annotations

import json
from pathlib import Path

import click

from deepr.cli.commands.eval import evaluate
from deepr.config import experts_root
from deepr.utils.atomic_io import atomic_write_json


@evaluate.command("counterfactual-replay")
@click.option(
    "--output",
    type=click.Path(dir_okay=False, path_type=Path),
    help="Optional JSON report path outside configured expert stores.",
)
@click.option("--json", "json_output", is_flag=True, help="Emit structured replay diagnostics as JSON.")
def eval_counterfactual_replay(output: Path | None, json_output: bool) -> None:
    """Run offline $0 counterfactual epistemic probes (cutoff, defeater, echo, memo)."""
    from deepr.evals.counterfactual_replay import run_counterfactual_replay

    if output is not None:
        resolved_output = output.resolve(strict=False)
        resolved_experts = experts_root().resolve(strict=False)
        if resolved_output.is_relative_to(resolved_experts):
            raise click.UsageError("--output must stay outside the experts store directory")

    report = run_counterfactual_replay()
    if output is not None:
        try:
            atomic_write_json(output, report, indent=2, fsync=True)
        except OSError as exc:
            raise click.ClickException(f"Could not write counterfactual replay report: {exc}") from exc

    if json_output:
        click.echo(json.dumps(report, indent=2, ensure_ascii=True))
    else:
        status = "PASSED" if report["passed"] else "FAILED"
        click.echo(
            f"Counterfactual replay {status}: {report['probes_passed']}/{report['probes_total']} probes ($0, offline)"
        )
        for item in report["probes"]:
            tag = "PASS" if item["passed"] else "FAIL"
            click.echo(f"  [{tag}] {item['probe_id']}")
            for reason in item["failure_reasons"]:
                click.echo(f"    - {reason}")
        if output is not None:
            click.echo(f"Wrote replay report: {output}")

    if not report["passed"]:
        raise click.exceptions.Exit(1)


__all__ = ["eval_counterfactual_replay"]
