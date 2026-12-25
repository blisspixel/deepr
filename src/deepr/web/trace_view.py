"""Find a saved research trace and shape it for the dashboard Trace Explorer.

The CLI saves traces with ``MetadataEmitter.save_trace``: spans carry ISO
times and free-form attributes. The page expects millisecond offsets, token
counts and the job prompt and model. This module is the one place that maps
between them, so neither the writer nor the page has to know the other.
It reports what the trace recorded and invents nothing it did not.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from deepr.utils.security import is_contained_path

_JOB_ID_CHARS = frozenset("abcdefghijklmnopqrstuvwxyz0123456789-_")
_STATUS = {"completed": "completed", "failed": "failed", "cancelled": "failed"}
# The page draws three kinds. An inference is not a fact, so it is shown as a
# hypothesis; an observation or a confirmation is shown as a fact.
_FINDING_TYPES = {
    "fact": "fact",
    "observation": "fact",
    "confirmation": "fact",
    "inference": "hypothesis",
    "hypothesis": "hypothesis",
    "contradiction": "contradiction",
}


class InvalidJobId(ValueError):
    """The job id cannot name a trace file."""


def trace_file_names(job_id: str) -> list[str]:
    """Every name a writer has used for this job's trace, newest convention first."""
    short = job_id[:12]
    return list(dict.fromkeys([f"research_{short}.json", f"{short}_trace.json", f"{job_id}_trace.json"]))


def find_trace_file(job_id: str, trace_dir: Path) -> Path | None:
    if not job_id or not set(job_id.lower()) <= _JOB_ID_CHARS:
        raise InvalidJobId(job_id)
    root = trace_dir.resolve()
    for name in trace_file_names(job_id):
        path = (root / name).resolve()
        if not is_contained_path(path, root):
            raise InvalidJobId(job_id)
        if path.is_file():
            return path
    return None


def trace_files_for(job_id: str, trace_dir: Path) -> list[Path]:
    """The exact trace for this job, else any saved trace whose name holds its first eight characters."""
    try:
        exact = find_trace_file(job_id, trace_dir)
    except InvalidJobId:
        return []
    return [exact] if exact else sorted(trace_dir.glob(f"*{job_id[:8]}*.json"))


def has_trace(job_id: str, trace_dir: Path) -> bool:
    """Return True when a saved trace exists for this job."""
    try:
        return find_trace_file(job_id, trace_dir) is not None
    except InvalidJobId:
        return False


def load_trace(job_id: str, trace_dir: Path) -> dict[str, Any] | None:
    path = find_trace_file(job_id, trace_dir)
    if path is None:
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else None


def _instant(value: Any) -> datetime | None:
    try:
        return datetime.fromisoformat(str(value)) if value else None
    except ValueError:
        return None


def _number(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def _trace_start(data: dict[str, Any]) -> datetime | None:
    starts = [s for s in (_instant(span.get("start_time")) for span in _spans(data)) if s is not None]
    return min(starts) if starts else None


def _spans(data: dict[str, Any]) -> list[dict[str, Any]]:
    return [span for span in data.get("spans") or [] if isinstance(span, dict)]


def _page_span(span: dict[str, Any], base: datetime | None) -> dict[str, Any]:
    attributes = span.get("attributes") if isinstance(span.get("attributes"), dict) else {}
    start = _instant(span.get("start_time"))
    start_ms = (start - base).total_seconds() * 1000 if start and base else 0.0
    duration_ms = _number(span.get("duration_ms"))
    sources = attributes.get("context_sources")
    row: dict[str, Any] = {
        "id": str(span.get("span_id") or ""),
        "name": str(span.get("name") or ""),
        "start_ms": round(start_ms, 3),
        "end_ms": round(start_ms + duration_ms, 3),
        "duration_ms": round(duration_ms, 3),
        "status": _STATUS.get(str(span.get("status") or ""), "running"),
        "cost": _number(span.get("cost")),
        "tokens": int(_number(attributes.get("tokens_input")) + _number(attributes.get("tokens_output"))),
    }
    if span.get("parent_span_id"):
        row["parent_id"] = str(span["parent_span_id"])
    if attributes.get("model"):
        row["model"] = str(attributes["model"])
    if isinstance(sources, list):
        row["sources_count"] = len(sources)
    return row


def page_trace(job_id: str, data: dict[str, Any]) -> dict[str, Any]:
    """The Trace Explorer view of one saved trace."""
    base = _trace_start(data)
    spans = [_page_span(span, base) for span in _spans(data)]
    attributes = [span.get("attributes") for span in _spans(data) if isinstance(span.get("attributes"), dict)]
    recorded_job = next((str(a["job_id"]) for a in attributes if a.get("job_id")), "")
    expert_name = next((str(a["expert_name"]) for a in attributes if a.get("expert_name")), "") or str(
        data.get("expert_name") or ""
    )
    payload: dict[str, Any] = {
        "job_id": recorded_job or job_id,
        "trace_id": str(data.get("trace_id") or ""),
        "spans": spans,
        "total_duration_ms": max((span["end_ms"] for span in spans), default=0.0),
        "total_cost": _number(data.get("total_cost")),
        "total_tokens": sum(span["tokens"] for span in spans),
        "prompt": next((str(a["prompt"]) for a in attributes if a.get("prompt")), ""),
        "model": next((str(a["model"]) for a in attributes if a.get("model")), ""),
    }
    if expert_name:
        payload["expert_name"] = expert_name
    citation_audit = data.get("citation_evidence_audit")
    if isinstance(citation_audit, dict):
        payload["citation_evidence_audit"] = citation_audit
    return payload


def page_findings(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Temporal findings recorded in the trace, timed from its first span."""
    temporal = data.get("temporal") if isinstance(data.get("temporal"), dict) else {}
    raw = temporal.get("findings") or data.get("temporal_findings") or []
    base = _trace_start(data)
    findings = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        at = _instant(item.get("timestamp"))
        kind = str(item.get("finding_type") or item.get("type") or "")
        findings.append(
            {
                "timestamp_ms": round((at - base).total_seconds() * 1000, 3) if at and base else 0.0,
                "type": _FINDING_TYPES.get(kind, "hypothesis"),
                "content": str(item.get("text") or item.get("content") or ""),
                "confidence": _number(item.get("confidence")),
            }
        )
    return findings
