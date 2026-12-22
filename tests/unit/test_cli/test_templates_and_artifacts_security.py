"""Security regression tests for templates subprocess invocation and HTML doc escaping."""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

from click.testing import CliRunner


def test_templates_use_invokes_sys_executable(monkeypatch, tmp_path: Path) -> None:
    """`deepr templates use` must invoke `sys.executable`, never a bare `python` lookup."""
    from deepr.cli.commands.templates import templates

    monkeypatch.chdir(tmp_path)
    templates_dir = tmp_path / ".deepr" / "templates"
    templates_dir.mkdir(parents=True, exist_ok=True)
    (templates_dir / "demo.json").write_text(
        json.dumps({"prompt": "Research {topic}", "model": "gpt-6.2-sol", "usage_count": 0}),
        encoding="utf-8",
    )

    recorded_cmds: list[list[str]] = []

    def _fake_run(cmd: list[str], *args, **kwargs):
        recorded_cmds.append(list(cmd))
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(subprocess, "run", _fake_run)

    runner = CliRunner()
    result = runner.invoke(templates, ["use", "demo", "--topic", "water", "--yes"])

    assert result.exit_code == 0, result.output
    assert len(recorded_cmds) == 1
    assert recorded_cmds[0][0] == sys.executable
    assert recorded_cmds[0][1:5] == ["-m", "deepr.cli.main", "research", "submit"]


def test_generate_docs_html_escapes_topic_title(monkeypatch, tmp_path: Path) -> None:
    """HTML documentation export must escape special characters inside `<title>`."""
    from deepr.cli.commands.semantic import artifacts

    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-fake-key-for-unit-test")

    class _FakeProvider:
        async def complete(self, prompt: str, model: str | None = None):
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content="# Heading\n\nBody text"))],
                cost=0.0,
            )

    monkeypatch.setattr("deepr.providers.create_provider", lambda *a, **kw: _FakeProvider())
    monkeypatch.setitem(
        sys.modules,
        "markdown",
        SimpleNamespace(markdown=lambda text, **kwargs: "<h1>Heading</h1><p>Body text</p>"),
    )

    out_path = tmp_path / "doc.html"
    dirty_topic = '<script>alert("xss")</script>'

    asyncio.run(
        artifacts._generate_docs(
            topic=dirty_topic,
            output_format="html",
            outline=False,
            files=(),
            provider="openai",
            model="gpt-6.2-sol",
            output=str(out_path),
            yes=True,
        )
    )

    rendered = out_path.read_text(encoding="utf-8")
    assert "<title>&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;</title>" in rendered
    assert "<title><script>" not in rendered
