"""Read one Gemini Interactions report without treating inputs or drafts as its answer."""

from typing import Any
from urllib.parse import urlsplit


def _report_parts(interaction: Any) -> list[Any]:
    steps = getattr(interaction, "steps", None)
    if isinstance(steps, list) and steps:
        parts: list[Any] = []
        for step in reversed(steps):
            if step.type == "thought":
                continue
            if step.type != "model_output":
                break
            if getattr(step, "error", None):
                return []
            parts.extend(part for part in reversed(step.content or ()) if part.type == "text")
        return parts[::-1]
    return list(getattr(interaction, "outputs", None) or ())


def report_text(interaction: Any) -> str:
    """Only accept the SDK convenience field when no step sequence is available."""
    steps = getattr(interaction, "steps", None)
    text = getattr(interaction, "output_text", None)
    if not (isinstance(steps, list) and steps) and isinstance(text, str) and text.strip():
        return text
    report = "\n".join(part.text for part in _report_parts(interaction) if getattr(part, "text", None))
    if not report.strip():
        raise ValueError("Completed Gemini interaction has no final text report")
    return report


def _web_citation(url: str | None, title: str | None) -> dict[str, str] | None:
    if not url:
        return None
    try:
        parsed = urlsplit(url)
        if parsed.scheme in {"https", "http"} and parsed.hostname:
            return {"url": url, "title": title or ""}
    except ValueError:
        return None
    return None


def report_citations(interaction: Any) -> list[dict[str, str]]:
    """Keep annotations attached to the final report, including legacy grounding chunks."""
    citations = []
    for part in _report_parts(interaction):
        for annotation in getattr(part, "annotations", None) or ():
            if annotation.type == "url_citation" and (item := _web_citation(annotation.url, annotation.title)):
                citations.append(item)
        metadata = getattr(part, "grounding_metadata", None)
        for chunk in getattr(metadata, "grounding_chunks", None) or ():
            web = getattr(chunk, "web", None)
            if web and (item := _web_citation(getattr(web, "uri", None), getattr(web, "title", None))):
                citations.append(item)
    return citations


def search_query_count(interaction: Any) -> int:
    """Count queries once across all steps, independent of the number of citations."""
    steps = getattr(interaction, "steps", None)
    if isinstance(steps, list) and steps:
        return sum(len(step.arguments.queries or ()) for step in steps if step.type == "google_search_call")
    return sum(
        len(getattr(getattr(part, "grounding_metadata", None), "web_search_queries", None) or ())
        for part in _report_parts(interaction)
    )
