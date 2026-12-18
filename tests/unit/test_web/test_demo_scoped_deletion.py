"""Demo routes must never destroy real research data or invent spend.

An earlier /api/demo/load deleted every queue row and every report directory
on disk as a side effect of seeding samples. A later version kept real work
but recorded each sample job's made-up cost in the append-only cost ledger,
and left its prompt-named report directories behind on clear. Demo data is
namespaced with a "demo-" job id, and both demo routes may only touch that
namespace and may never write a ledger event.
"""

from __future__ import annotations

import asyncio
import json
import re
import sqlite3
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("flask")

from deepr.observability.cost_ledger import CostLedger
from deepr.queue.local_queue import SQLiteQueue
from deepr.storage.local import LocalStorage
from deepr.web import app as web_app
from deepr.web import demo_data, demo_seed

CONFIRM = {"confirm": "DELETE_ALL_DATA"}


@pytest.fixture
def demo_client(tmp_path, monkeypatch):
    queue = SQLiteQueue(tmp_path / "queue" / "research_queue.db")
    storage = LocalStorage(str(tmp_path / "reports"))
    monkeypatch.setattr(web_app, "queue", queue)
    monkeypatch.setattr(web_app, "storage", storage)
    monkeypatch.setenv("DEEPR_DEMO", "1")
    monkeypatch.setattr(
        subprocess, "run", lambda *_args, **_kwargs: SimpleNamespace(returncode=0, stdout="", stderr="")
    )
    web_app.app.config.update(TESTING=True, RATELIMIT_ENABLED=False)
    if web_app.limiter is not None:
        web_app.limiter.enabled = False
    with web_app.app.test_client() as client:
        yield client, queue, storage


def _rows(queue: SQLiteQueue) -> list[tuple[str, float | None, int | None, str | None]]:
    conn = sqlite3.connect(queue.db_path)
    try:
        return conn.execute("SELECT id, cost, tokens_used, report_paths FROM research_queue ORDER BY id").fetchall()
    finally:
        conn.close()


def _report_dirs(storage: LocalStorage) -> list[Path]:
    # LocalStorage keeps an always-present container for campaign reports.
    return [entry for entry in Path(storage.base_path).iterdir() if entry.is_dir() and entry.name != "campaigns"]


def _save_real_report(storage: LocalStorage) -> Path:
    saved = asyncio.run(
        storage.save_report(
            job_id="research-real-0001",
            filename="report.md",
            content=b"# Paid research\n",
            content_type="text/markdown",
            metadata={"prompt": "demo- looking prompt that belongs to a real job"},
        )
    )
    return Path(saved.url).parent


def test_demo_load_records_no_spend_in_the_cost_ledger(demo_client) -> None:
    client, queue, _storage = demo_client

    response = client.post("/api/demo/load", json=CONFIRM)

    assert response.status_code == 200
    body = response.get_json()
    assert body["errors"] == []
    assert body["created_jobs"] == len(demo_seed.SAMPLE_JOBS)
    rows = _rows(queue)
    assert len(rows) == len(demo_seed.SAMPLE_JOBS)
    assert all(job_id.startswith("demo-") for job_id, *_ in rows)
    assert sum(cost or 0 for _id, cost, *_ in rows) == pytest.approx(sum(s["cost"] for s in demo_seed.SAMPLE_JOBS))
    assert CostLedger().get_events() == []
    assert not CostLedger().ledger_path.exists()


def test_repeated_demo_load_replaces_reports_instead_of_accumulating(demo_client) -> None:
    client, _queue, storage = demo_client
    completed = sum(1 for sample in demo_seed.SAMPLE_JOBS if not sample.get("failed", False))

    assert client.post("/api/demo/load", json=CONFIRM).status_code == 200
    assert client.post("/api/demo/load", json=CONFIRM).status_code == 200

    report_dirs = _report_dirs(storage)
    assert len(report_dirs) == completed
    # Report storage names directories after the prompt, so the name is not
    # what identifies a demo report.
    assert not any(entry.name.startswith("demo-") for entry in report_dirs)


def test_demo_clear_removes_demo_reports_and_keeps_real_work(demo_client) -> None:
    client, queue, storage = demo_client
    real_dir = _save_real_report(storage)
    conn = sqlite3.connect(queue.db_path)
    conn.execute(
        "INSERT INTO research_queue (id, prompt, model, status, priority, submitted_at) VALUES (?, ?, ?, ?, ?, ?)",
        ("research-real-0001", "real", "m", "completed", 3, datetime.now(UTC).isoformat()),
    )
    conn.commit()
    conn.close()
    assert client.post("/api/demo/load", json=CONFIRM).status_code == 200

    response = client.post("/api/demo/clear", json=CONFIRM)

    assert response.status_code == 200
    assert response.get_json() == {"success": True, "cleared_jobs": len(demo_seed.SAMPLE_JOBS), "errors": []}
    assert [row[0] for row in _rows(queue)] == ["research-real-0001"]
    assert _report_dirs(storage) == [real_dir]
    assert (real_dir / "report.md").read_bytes() == b"# Paid research\n"
    assert CostLedger().get_events() == []


def test_remove_demo_report_dirs_trusts_the_recorded_owner(tmp_path) -> None:
    root = tmp_path / "reports"

    def make(name: str, job_id: str | None) -> Path:
        job_dir = root / name
        job_dir.mkdir(parents=True)
        (job_dir / "report.md").write_text("x", encoding="utf-8")
        if job_id is not None:
            (job_dir / "metadata.json").write_text(json.dumps({"job_id": job_id}), encoding="utf-8")
        return job_dir

    demo_named_by_prompt = make("2026-12-18_0729_compare-vector-databases_1e3dfe0f", "demo-1e3dfe0f")
    legacy_demo = make("demo-legacy", None)
    real_with_demo_name = make("demo-but-real", "research-42")
    real = make("2026-12-18_0900_real-question_abcd1234", "research-43")
    bare_prefix = make("demo-", None)
    unreadable = make("unreadable", None)
    (unreadable / "metadata.json").write_text("{not json", encoding="utf-8")

    assert demo_data.remove_demo_report_dirs(root) == 2

    assert not demo_named_by_prompt.exists()
    assert not legacy_demo.exists()
    assert real_with_demo_name.exists()
    assert real.exists()
    assert bare_prefix.exists()
    assert unreadable.exists()
    assert demo_data.remove_demo_report_dirs(tmp_path / "missing") == 0


def test_sample_results_cannot_be_stamped_onto_real_jobs(tmp_path) -> None:
    with pytest.raises(ValueError, match="demo jobs"):
        demo_data.stamp_demo_result(
            tmp_path / "queue.db",
            "research-real-0001",
            completed_at=datetime.now(UTC),
            report_paths={},
            cost=1.0,
            tokens_used=1,
        )
    assert not (tmp_path / "queue.db").exists()


def test_demo_routes_do_not_delete_outside_the_demo_namespace_in_source() -> None:
    # Structural guard: no web module may issue an unscoped queue delete, and
    # the app must not remove report directories itself.
    app_source = Path(web_app.__file__).read_text(encoding="utf-8")
    helper_source = Path(demo_data.__file__).read_text(encoding="utf-8")
    unscoped = r"DELETE FROM research_queue(?!\s+WHERE\s+id\s+LIKE\s+'demo-%')"
    assert not re.search(unscoped, app_source)
    assert not re.search(unscoped, helper_source)
    assert "rmtree(" not in app_source
    assert "update_results" not in app_source.split("def load_demo_data", 1)[1].split("def clear_demo_data", 1)[0]
    assert 'f"demo-{uuid.uuid4()}"' in app_source
