"""Regression tests for issue #405: core imports must not require python-docx."""

from __future__ import annotations

import subprocess
import sys
import textwrap

_BLOCK_DOCX = """
    import importlib.abc
    import sys

    class BlockDocx(importlib.abc.MetaPathFinder):
        def find_spec(self, fullname, path=None, target=None):
            if fullname == "docx" or fullname.startswith("docx."):
                raise ModuleNotFoundError("No module named 'docx'", name=fullname)
            return None

    sys.meta_path.insert(0, BlockDocx())
"""


def _run_without_docx(script: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", textwrap.dedent(_BLOCK_DOCX) + textwrap.dedent(script)],
        capture_output=True,
        check=False,
        text=True,
        timeout=60,
    )


def test_core_imports_do_not_require_docx() -> None:
    result = _run_without_docx(
        """
        import sys

        import deepr.core.reports
        import deepr.experts.learner
        import deepr.formatting as formatting

        assert formatting.normalize_markdown("# Title") == "# Title"
        assert "docx" not in sys.modules
        """
    )

    assert result.returncode == 0, result.stdout + result.stderr


def test_docx_conversion_without_extra_names_the_docs_extra() -> None:
    result = _run_without_docx(
        """
        import asyncio

        from deepr.formatting.converters import ReportConverter

        try:
            asyncio.run(ReportConverter().convert_to_docx("body", "Title"))
        except ModuleNotFoundError as exc:
            message = str(exc)
            assert "deepr-research[docs]" in message, message
            assert "release wheel" in message, message
        else:
            raise AssertionError("convert_to_docx should fail without python-docx")
        """
    )

    assert result.returncode == 0, result.stdout + result.stderr
