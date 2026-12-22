"""The Trace Explorer reads the traces the CLI actually saves."""

import json

import pytest

from deepr.observability.metadata import MetadataEmitter
from deepr.observability.traces import TraceContext
from deepr.web import app as web_app
from deepr.web import trace_view

JOB = "abcdef1234567890ffff"


def _saved_trace(trace_dir, name):
    emitter = MetadataEmitter(TraceContext())
    root = emitter.start_task("research", prompt="How fast is the intertie?")
    root.set_attribute("job_id", JOB)
    child = emitter.start_task("synthesis", prompt="")
    child.set_model("model-x", "local")
    child.set_tokens(120, 30)
    child.set_cost(0.25)
    emitter.complete_task(child)
    emitter.complete_task(root)
    path = trace_dir / name
    emitter.save_trace(path)
    return path


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("DEEPR_DATA_DIR", str(tmp_path))
    web_app.app.config.update(TESTING=True, RATELIMIT_ENABLED=False)
    if web_app.limiter is not None:
        monkeypatch.setattr(web_app.limiter, "enabled", False)
    return web_app.app.test_client()


@pytest.mark.parametrize("name", [f"research_{JOB[:12]}.json", f"{JOB[:12]}_trace.json", f"{JOB}_trace.json"])
def test_every_name_a_writer_uses_is_found(tmp_path, name):
    path = _saved_trace(tmp_path, name)
    assert trace_view.find_trace_file(JOB, tmp_path) == path.resolve()


def test_an_unsafe_job_id_is_refused_and_a_missing_trace_is_none(tmp_path):
    with pytest.raises(trace_view.InvalidJobId):
        trace_view.find_trace_file("../x", tmp_path)
    with pytest.raises(trace_view.InvalidJobId):
        trace_view.find_trace_file("", tmp_path)
    assert trace_view.find_trace_file(JOB, tmp_path) is None
    assert trace_view.trace_files_for("../x", tmp_path) == []


def test_a_saved_trace_is_shaped_for_the_page(tmp_path):
    path = _saved_trace(tmp_path, f"research_{JOB[:12]}.json")
    view = trace_view.page_trace("ignored", json.loads(path.read_text(encoding="utf-8")))

    assert view["job_id"] == JOB
    assert view["prompt"] == "How fast is the intertie?"
    assert view["model"] == "model-x"
    assert view["total_tokens"] == 150
    names = {span["name"]: span for span in view["spans"]}
    assert set(names) == {"research", "synthesis"}
    synthesis = names["synthesis"]
    assert synthesis["parent_id"] == names["research"]["id"]
    assert synthesis["status"] == "completed" and synthesis["cost"] == 0.25 and synthesis["tokens"] == 150
    assert all(span["start_ms"] >= 0 and span["end_ms"] >= span["start_ms"] for span in view["spans"])
    assert view["total_duration_ms"] == max(span["end_ms"] for span in view["spans"])


def test_findings_keep_their_kind_without_promoting_an_inference_to_a_fact():
    data = {
        "spans": [{"start_time": "2026-12-19T10:00:00+00:00"}],
        "temporal": {
            "findings": [
                {
                    "text": "Seen",
                    "finding_type": "observation",
                    "confidence": 0.7,
                    "timestamp": "2026-12-19T10:00:01+00:00",
                },
                {
                    "text": "Guess",
                    "finding_type": "inference",
                    "confidence": 0.4,
                    "timestamp": "2026-12-19T10:00:02+00:00",
                },
                {"text": "Clash", "finding_type": "contradiction", "confidence": 0.9, "timestamp": "bad"},
            ]
        },
    }
    findings = trace_view.page_findings(data)
    assert [(f["content"], f["type"]) for f in findings] == [
        ("Seen", "fact"),
        ("Guess", "hypothesis"),
        ("Clash", "contradiction"),
    ]
    assert findings[0]["timestamp_ms"] == 1000.0 and findings[2]["timestamp_ms"] == 0.0


def test_routes_serve_a_saved_trace_and_refuse_a_bad_id(client, tmp_path):
    _saved_trace(tmp_path / "traces", f"research_{JOB[:12]}.json")

    trace = client.get(f"/api/traces/{JOB}").get_json()["trace"]
    assert trace["job_id"] == JOB and len(trace["spans"]) == 2
    assert client.get(f"/api/traces/{JOB}/temporal").get_json() == {"findings": []}
    assert client.get("/api/traces/zzzz").get_json() == {"trace": None}
    assert client.get("/api/traces/a.b").status_code == 400


def test_has_trace_and_jobs_results_routes_expose_trace_links(client, tmp_path, monkeypatch):
    from datetime import UTC, datetime

    from deepr.queue.base import JobStatus, ResearchJob

    trace_dir = tmp_path / "traces"
    _saved_trace(trace_dir, f"research_{JOB[:12]}.json")
    assert trace_view.has_trace(JOB, trace_dir) is True
    assert trace_view.has_trace("missingjob123", trace_dir) is False
    assert trace_view.has_trace("../escape", trace_dir) is False

    traced_job = ResearchJob(
        id=JOB,
        prompt="Traced job",
        model="local-fixture",
        status=JobStatus.COMPLETED,
        submitted_at=datetime.now(UTC),
        completed_at=datetime.now(UTC),
    )
    plain_job = ResearchJob(
        id="plainjob123456",
        prompt="Untraced job",
        model="local-fixture",
        status=JobStatus.COMPLETED,
        submitted_at=datetime.now(UTC),
        completed_at=datetime.now(UTC),
    )

    class _FakeQueue:
        async def list_jobs(self, status=None, limit=100):
            return [traced_job, plain_job]

        async def get_job(self, job_id):
            return {JOB: traced_job, "plainjob123456": plain_job}.get(job_id)

    class _FakeStorage:
        async def get_report(self, job_id, filename="report.md"):
            return b"# Report"

    monkeypatch.setattr(web_app, "queue", _FakeQueue())
    monkeypatch.setattr(web_app, "storage", _FakeStorage())

    jobs = {j["id"]: j for j in client.get("/api/jobs").get_json()["jobs"]}
    assert jobs[JOB]["has_trace"] is True
    assert jobs["plainjob123456"]["has_trace"] is False
    assert client.get(f"/api/jobs/{JOB}").get_json()["job"]["has_trace"] is True

    results = {r["id"]: r for r in client.get("/api/results").get_json()["results"]}
    assert results[JOB]["has_trace"] is True
    assert results["plainjob123456"]["has_trace"] is False
    assert client.get(f"/api/results/{JOB}").get_json()["result"]["has_trace"] is True


def test_export_markdown_sanitizes_content_disposition_filename(client, monkeypatch):
    from datetime import UTC, datetime

    from deepr.queue.base import JobStatus, ResearchJob

    dirty_id = 'ab_1"2;3\r\n'
    job = ResearchJob(
        id=dirty_id,
        prompt="Sanitize test",
        model="local-fixture",
        status=JobStatus.COMPLETED,
        submitted_at=datetime.now(UTC),
        completed_at=datetime.now(UTC),
    )

    class _FakeQueue:
        async def get_job(self, job_id):
            return job if job_id == dirty_id else None

    class _FakeStorage:
        async def get_report(self, job_id, filename="report.md"):
            return b"# Clean Report"

    monkeypatch.setattr(web_app, "queue", _FakeQueue())
    monkeypatch.setattr(web_app, "storage", _FakeStorage())

    resp = client.get("/api/results/ab_1%222%3B3%0D%0A/export/markdown")
    assert resp.status_code == 200
    assert resp.headers["Content-Disposition"] == 'attachment; filename="report-ab_123.md"'
    assert "\r" not in resp.headers["Content-Disposition"]
    assert "\n" not in resp.headers["Content-Disposition"]
