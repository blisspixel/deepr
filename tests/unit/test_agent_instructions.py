"""Guards for shared repository agent instruction files (#378)."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_claude_md_includes_agents_md_directly():
    claude_path = REPO_ROOT / "CLAUDE.md"
    assert claude_path.is_file()
    assert claude_path.read_text(encoding="utf-8") == "@AGENTS.md\n"


def test_agents_md_keeps_baseline_markers_and_bounds():
    text = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "<!-- agent-baseline v1. Shared across repositories. Edit the canonical copy, not this block. -->" in text
    assert "<!-- end agent-baseline v1 -->" in text
    assert len(text.encode("utf-8")) < 32768
    assert len(text.splitlines()) <= 200
    assert "\u2014" not in text
    assert "\u2013" not in text
