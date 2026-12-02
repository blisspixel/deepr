"""Static file inventory for the research skill shared by the wheel and Agent Plugin."""

from __future__ import annotations

from importlib.resources import files

RESEARCH_SKILL_NAME = "deepr-research"
RESEARCH_SKILL_FILES = ("SKILL.md", "references/capability_boundary.md")


def research_skill_bytes() -> dict[str, bytes]:
    root = files("deepr.skills").joinpath("_bundled", RESEARCH_SKILL_NAME)
    return {name: root.joinpath(*name.split("/")).read_bytes() for name in RESEARCH_SKILL_FILES}
