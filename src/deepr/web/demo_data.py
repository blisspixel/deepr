"""Scoped storage operations for the web demo mode.

Demo jobs are synthetic. Their ids carry the ``demo-`` prefix so that the
demo routes can never touch real work, and their sample cost is display
data only: it is written straight to the demo queue row and never reaches
the append-only cost ledger, which records real spend.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
from collections.abc import Mapping
from contextlib import closing
from datetime import datetime
from pathlib import Path

DEMO_JOB_PREFIX = "demo-"


def is_demo_job_id(job_id: object) -> bool:
    """Return True only for a non-empty demo-namespaced job id."""
    return isinstance(job_id, str) and job_id.startswith(DEMO_JOB_PREFIX) and len(job_id) > len(DEMO_JOB_PREFIX)


def delete_demo_jobs(db_path: str | Path) -> int:
    """Delete demo queue rows and return how many were removed."""
    with closing(sqlite3.connect(str(db_path))) as conn:
        cursor = conn.execute("DELETE FROM research_queue WHERE id LIKE 'demo-%'")
        conn.commit()
        return int(cursor.rowcount or 0)


def _stored_job_id(job_dir: Path) -> str | None:
    try:
        payload = json.loads((job_dir / "metadata.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(payload, dict):
        return None
    job_id = payload.get("job_id")
    return job_id if isinstance(job_id, str) and job_id else None


def remove_demo_report_dirs(base_path: str | Path) -> int:
    """Remove report directories that belong to demo jobs and nothing else.

    Report storage names a new directory after the prompt, so the directory
    name alone does not identify a demo report. A directory is eligible when
    its recorded job id is in the demo namespace. A directory with no
    readable record is eligible only when its own name carries the prefix.
    Symbolic links and everything else are left alone.
    """
    root = Path(base_path)
    if not root.is_dir():
        return 0
    removed = 0
    for job_dir in sorted(root.iterdir()):
        if job_dir.is_symlink() or not job_dir.is_dir():
            continue
        stored = _stored_job_id(job_dir)
        owner = stored if stored is not None else job_dir.name
        if not is_demo_job_id(owner):
            continue
        shutil.rmtree(job_dir)
        removed += 1
    return removed


def stamp_demo_result(
    db_path: str | Path,
    job_id: str,
    *,
    completed_at: datetime,
    report_paths: Mapping[str, str],
    cost: float,
    tokens_used: int,
) -> None:
    """Write sample result fields onto one demo queue row.

    This deliberately bypasses ``queue.update_results``. That method records
    a cost-ledger event for every positive cost, which is correct for real
    work and wrong for fabricated sample figures.
    """
    if not is_demo_job_id(job_id):
        raise ValueError("sample results may only be written to demo jobs")
    with closing(sqlite3.connect(str(db_path))) as conn:
        conn.execute(
            "UPDATE research_queue SET completed_at = ?, report_paths = ?, cost = ?, tokens_used = ? WHERE id = ?",
            (completed_at.isoformat(), json.dumps(dict(report_paths)), float(cost), int(tokens_used), job_id),
        )
        conn.commit()
