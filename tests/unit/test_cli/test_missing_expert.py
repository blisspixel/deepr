"""First-run expert lookups fail predictably without mixing errors into stdout."""

import pytest
from click.testing import CliRunner

from deepr.cli.main import cli


@pytest.mark.parametrize(
    "verb",
    [
        "info",
        "resume",
        "next",
        "monitor",
        "self-model",
        "memory-card",
        "status",
        "brief",
        "graph",
        "viva",
        "digest",
        "delete",
        "contested",
        "currency",
        "lint",
        "knowledge",
        "outcomes",
        "build",
        "loop-status",
        "perspective",
        "subscriptions",
        "brief-freshness",
        "portrait",
    ],
)
def test_missing_expert_has_one_actionable_error(verb):
    args = ["expert", verb, "Nobody"]
    if verb == "perspective":
        args.append("Which policy applies?")
    result = CliRunner().invoke(cli, args)
    assert result.exit_code == 2, (result.output, result.exception)
    assert result.stdout == ""
    assert result.stderr.splitlines() == [
        "Error: Expert not found: Nobody",
        "Next: deepr expert list",
        'Next: deepr expert make "Expert Name" --local',
    ]


def test_missing_expert_json_keeps_stdout_clean():
    result = CliRunner().invoke(cli, ["expert", "next", "Nobody", "--json"])
    assert result.exit_code == 2
    assert result.stdout == ""
    assert "Next: deepr expert list" in result.stderr
    assert "Aborted!" not in result.stderr
