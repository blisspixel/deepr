"""Fixed-column enqueue contract (no external providers)."""

import sqlite3
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

from deepr.queue import JobStatus, ResearchJob, SQLiteQueue


class FixedColumnsTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp_path = Path(tmp.name)

    async def test_enqueue_fixed_columns_full_roundtrip(self):
        queue = SQLiteQueue(self.tmp_path / "queue.db")
        now = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
        job = ResearchJob(
            id="fixed-columns",
            prompt="'); DROP TABLE research_queue; --",
            model="model",
            provider="provider",
            status=JobStatus.COMPLETED,
            priority=9,
            submitted_at=now,
            started_at=now,
            completed_at=now,
            documents=["doc-1", "doc-2"],
            enable_web_search=False,
            enable_code_interpreter=True,
            cost_limit=3.25,
            provider_job_id="provider-job",
            worker_id="worker",
            attempts=2,
            last_error="error",
            report_paths={"md": "report.md"},
            cost=1.25,
            tokens_used=123,
            tenant_id="tenant",
            workspace_id="workspace",
            submitted_by="operator",
            tags=["tag"],
            callback_url="https://example.invalid/callback",
            metadata={"text": "quote ' ;"},
            auto_routed=True,
            routing_decision={"reason": "local"},
            batch_id="batch",
        )
        # Values must bind by fixed schema identity, never arbitrary mapping order.
        expected = queue._job_to_dict(job)
        with patch.object(queue, "_job_to_dict", return_value=dict(reversed(tuple(expected.items())))):
            assert await queue.enqueue(job) == job.id
        retrieved = await queue.get_job(job.id)
        assert retrieved is not None
        assert queue._job_to_dict(retrieved) == expected
        with self.assertRaises(sqlite3.IntegrityError):
            await queue.enqueue(job)
        retrieved = await queue.get_job(job.id)
        assert retrieved is not None
        assert queue._job_to_dict(retrieved) == expected

    async def test_enqueue_schema_drift_refuses_and_rolls_back(self):
        queue = SQLiteQueue(self.tmp_path / "queue.db")
        job = ResearchJob(id="drift", prompt="fixture")
        expected = queue._job_to_dict(job)

        extra = dict(expected)
        extra["unexpected_column"] = "untrusted"
        with (
            patch.object(queue, "_job_to_dict", return_value=extra),
            self.assertRaisesRegex(ValueError, "insert schema"),
        ):
            await queue.enqueue(job)
        assert await queue.get_job(job.id) is None

        missing = dict(expected)
        missing.pop("prompt")
        with patch.object(queue, "_job_to_dict", return_value=missing), self.assertRaisesRegex(KeyError, "prompt"):
            await queue.enqueue(job)
        assert await queue.get_job(job.id) is None

        # No transaction residue prevents a subsequent valid insertion.
        assert await queue.enqueue(job) == job.id
        assert await queue.get_job(job.id) is not None
