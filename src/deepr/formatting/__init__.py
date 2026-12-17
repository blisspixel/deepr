"""Report formatting and conversion utilities."""

from __future__ import annotations

from importlib import import_module
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .converters import ReportConverter
    from .normalize import normalize_markdown
    from .style import apply_styles_to_doc, format_paragraph

_LAZY_EXPORTS: dict[str, tuple[str, str]] = {
    "ReportConverter": (".converters", "ReportConverter"),
    "apply_styles_to_doc": (".style", "apply_styles_to_doc"),
    "format_paragraph": (".style", "format_paragraph"),
    "normalize_markdown": (".normalize", "normalize_markdown"),
}


def __getattr__(name: str) -> Any:
    """Resolve public formatting exports without importing python-docx eagerly."""
    spec = _LAZY_EXPORTS.get(name)
    if spec is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module_name, attribute = spec
    value = getattr(import_module(module_name, __name__), attribute)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    """Include lazy public exports in introspection without importing them."""
    return sorted(set(globals()) | set(_LAZY_EXPORTS))


__all__ = ["ReportConverter", "apply_styles_to_doc", "format_paragraph", "normalize_markdown"]
