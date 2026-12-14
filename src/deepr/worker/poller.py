"""Job polling worker for local deployment."""

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from ..config import load_config
from ..core.costs import CostController
from ..experts.research_cost_gate import (
    ResearchCostReservation,
    reconcile_research_cost_from_ledger,
    record_unreserved_research_cost,
    refund_research_cost,
    restore_research_cost_reservation,
    settle_research_cost,
)
from ..providers import ProviderType, create_provider
from ..providers.base import DeepResearchProvider, ResearchResponse
from ..queue import create_queue
from ..queue.base import JobStatus, QueueBackend, ResearchJob
from ..services.provider_completion import authoritative_completion_usage
from ..services.provider_status import (
    classify_provider_status,
    provider_exception_name,
    terminal_provider_error,
)
from ..storage import create_storage
from ..storage.base import StorageBackend

logger = logging.getLogger(__name__)
_MAX_CONCURRENT_POLLS = 8
_MIN_POLL_INTERVAL_SECONDS = 30
_MAX_PROVIDER_RECONCILIATION_AGE = timedelta(hours=24)


_PROVIDER_TYPES: dict[str, ProviderType] = {
    "openai": "openai",
    "anthropic": "anthropic",
    "azure": "azure",
    "gemini": "gemini",
    "xai": "xai",
    "azure-foundry": "azure-foundry",
}


def _response_content(response: ResearchResponse) -> str:
    """Collect text blocks from a completed provider response."""
    chunks: list[str] = []
    for block in response.output or []:
        if block.get("type") != "message":
            continue
        for item in block.get("content", []):
            if text := item.get("text", ""):
                chunks.append(text)
    return "\n".join(chunks) + ("\n" if chunks else "")


class JobPoller:
    """
    Polls provider API for job status updates.

    This is the local-first approach that doesn't require webhooks or ngrok.
    Works reliably on workstations, containers, and cloud deployments.
    """

    def __init__(
        self,
        poll_interval: int = 30,
        socketio: Any = None,
        queue: QueueBackend | None = None,
        provider: DeepResearchProvider | None = None,
        storage: StorageBackend | None = None,
    ) -> None:
        """
        Initialize job poller.

        Args:
            poll_interval: Seconds between polls (default: 30)
            socketio: Optional Socket.IO instance for real-time events
        """
        if type(poll_interval) is not int or poll_interval <= 0:
            raise ValueError("poll_interval must be a positive integer")
        self.poll_interval = max(poll_interval, _MIN_POLL_INTERVAL_SECONDS)
        self.socketio = socketio
        self.running = False
        self._in_flight_job_ids: set[str] = set()
        # CostController.record_cost is not idempotent; completion retries must
        # not re-add the same job's spend to in-process daily/monthly totals.
        self._cost_controller_recorded_job_ids: set[str] = set()
        self._expired_reconciliation_attempted_job_ids: set[str] = set()

        # Load config
        config = load_config()
        self._config = config
        self._reservation_provider = str(config.get("provider") or "openai")
        self._explicit_provider = provider is not None

        # Initialize components
        self.queue: QueueBackend = queue or create_queue(
            config.get("queue", "local"), db_path=config.get("queue_db_path") or "queue/research_queue.db"
        )

        self.storage: StorageBackend = storage or create_storage(
            config.get("storage", "local"), base_path=config.get("results_dir") or "data/reports"
        )

        self.provider: DeepResearchProvider = provider or create_provider(
            config.get("provider", "openai"), api_key=config.get("api_key")
        )
        self._providers: dict[str, DeepResearchProvider] = {}

        self.cost_controller = CostController(
            max_cost_per_job=float(config.get("max_cost_per_job", 1.0)),
            max_daily_cost=float(config.get("max_daily_cost", 2.0)),
            max_monthly_cost=float(config.get("max_monthly_cost", 5.0)),
        )

    def _provider_for_job(self, job: ResearchJob) -> DeepResearchProvider:
        """Resolve the provider adapter matching ``job.provider``."""
        raw_provider = getattr(job, "provider", None)
        job_provider = raw_provider.strip().lower() if isinstance(raw_provider, str) else ""
        if not job_provider:
            return self.provider
        default_key = getattr(self.provider, "provider_key", None)
        default_name = default_key.strip().lower() if isinstance(default_key, str) and default_key.strip() else ""
        if job_provider in {default_name, self._reservation_provider.strip().lower()}:
            return self.provider
        if self._explicit_provider and not default_name:
            return self.provider
        if job_provider in self._providers:
            return self._providers[job_provider]
        provider_type = _PROVIDER_TYPES.get(job_provider)
        if provider_type is None:
            raise ValueError(f"Unknown provider: {job_provider}")
        resolved = create_provider(provider_type)
        self._providers[job_provider] = resolved
        return resolved

    async def start(self) -> None:
        """Start the polling worker."""
        self.running = True
        logger.info(f"Job poller started (interval: {self.poll_interval}s)")

        while self.running:
            try:
                await self._poll_cycle()
            except Exception as exc:
                from deepr.utils.security import sanitize_log_message

                logger.error("Error in poll cycle: %s", sanitize_log_message(str(exc)))

            await asyncio.sleep(self.poll_interval)

        logger.info("Job poller stopped")

    async def stop(self) -> None:
        """Stop the polling worker."""
        self.running = False

    async def _poll_cycle(self) -> None:
        """Execute one poll cycle."""
        await self._recover_interrupted_submission_claims()
        # Page through every PROCESSING job. A single limit=100 newest-first
        # slice starved older jobs once the backlog exceeded one page.
        page_size = 100
        jobs: list[ResearchJob] = []
        page_offset = 0
        while True:
            page = await self.queue.list_jobs(
                status=JobStatus.PROCESSING,
                limit=page_size,
                offset=page_offset,
            )
            if not page:
                break
            jobs.extend(page)
            if len(page) < page_size:
                break
            page_offset += page_size

        if not jobs:
            logger.debug("No active jobs to poll")
            return

        unique_jobs: list[ResearchJob] = []
        seen_job_ids: set[str] = set()
        for job in jobs:
            job_id = str(job.id)
            if job_id in seen_job_ids:
                logger.warning("Ignoring duplicate active job %s in one poll cycle", job_id)
                continue
            seen_job_ids.add(job_id)
            unique_jobs.append(job)

        logger.info("Polling %s active jobs", len(unique_jobs))
        for offset in range(0, len(unique_jobs), _MAX_CONCURRENT_POLLS):
            batch = unique_jobs[offset : offset + _MAX_CONCURRENT_POLLS]
            await asyncio.gather(*(self._poll_job(job) for job in batch))

    async def _recover_interrupted_submission_claims(self) -> None:
        """Recheck claims this process did not submit.

        A startup-only pass would leave an in-grace claim processing forever.
        The existing reconciler keeps the grace period, does not submit, and
        does not refund ambiguous work.
        """
        from deepr.services.research_cost_reconciliation import reconcile_research_cost_reservations

        try:
            await reconcile_research_cost_reservations(
                self.queue,
                default_provider=self._reservation_provider,
            )
        except Exception:
            logger.exception("Interrupted submission reconciliation failed")

    async def _poll_job(self, job: ResearchJob) -> None:
        """Check one job while isolating non-cancellation failures."""
        try:
            await self.check_job_status(job)
        except Exception:
            logger.exception("Error checking job %s", job.id)

    async def check_job_status(self, job: ResearchJob) -> None:
        """Poll one job unless the same job is already in flight."""
        job_id = str(job.id)
        if job_id in self._in_flight_job_ids:
            logger.debug("Job %s already has a status check in flight", job_id)
            return
        self._in_flight_job_ids.add(job_id)
        try:
            await self._check_job_status(job)
        finally:
            self._in_flight_job_ids.discard(job_id)

    async def _check_job_status(self, job: ResearchJob) -> None:
        """Check status of a single job."""
        try:
            if not job.provider_job_id:
                logger.warning(f"Job {job.id} has no provider_job_id, skipping")
                return

            reconciliation_age = self._provider_reconciliation_age(job)
            if reconciliation_age is None:
                await self._expire_provider_reconciliation(job, "missing a durable provider-submission timestamp")
                return
            if reconciliation_age > _MAX_PROVIDER_RECONCILIATION_AGE:
                await self._expire_provider_reconciliation(
                    job,
                    f"exceeded the {_MAX_PROVIDER_RECONCILIATION_AGE.total_seconds() / 3600:.0f}-hour hard limit",
                )
                return

            # Get status from provider
            provider = self._provider_for_job(job)
            response = await provider.get_status(job.provider_job_id)

            provider_status = classify_provider_status(response.status)
            logger.debug("Job %s provider status class: %s", job.id, provider_status)

            # Handle completion
            if provider_status == "completed":
                await self._handle_completion(job, response)

            elif terminal_error := terminal_provider_error(provider_status):
                if provider_status == "cancelled":
                    await self._handle_failure(job, terminal_error, status=JobStatus.CANCELLED)
                else:
                    await self._handle_failure(job, terminal_error)

            elif provider_status == "unsupported":
                logger.warning("Job %s returned an unsupported provider status", job.id)

            # Update progress if available (in_progress stays as is)
            elif provider_status == "in_progress":
                logger.debug(f"Job {job.id} still in progress")

            # Check for stuck jobs in "queued" status
            elif provider_status == "queued":
                await self._handle_queued_job(job)

        except Exception as exc:
            logger.warning(
                "Provider status check failed for job %s (%s)",
                job.id,
                provider_exception_name(exc),
            )
            # Don't mark as failed yet, might be temporary network issue

    @staticmethod
    def _provider_reconciliation_age(job: ResearchJob) -> timedelta | None:
        """Return durable provider-job age, or None for an unsafe snapshot."""
        started_at = getattr(job, "started_at", None)
        submitted_at = getattr(job, "submitted_at", None)
        anchor = started_at if isinstance(started_at, datetime) else submitted_at
        if not isinstance(anchor, datetime):
            return None
        if anchor.tzinfo is None:
            anchor = anchor.replace(tzinfo=UTC)
        return datetime.now(UTC) - anchor

    async def _expire_provider_reconciliation(self, job: ResearchJob, reason: str) -> None:
        """Make one cancellation attempt, then stop automatic external traffic."""
        job_id = str(job.id)
        first_attempt = job_id not in self._expired_reconciliation_attempted_job_ids
        self._expired_reconciliation_attempted_job_ids.add(job_id)
        cancellation_confirmed = False
        if first_attempt and job.provider_job_id:
            try:
                provider = self._provider_for_job(job)
                cancellation_confirmed = bool(await provider.cancel_job(job.provider_job_id))
            except Exception:
                logger.warning("Provider cancellation failed for expired reconciliation job %s", job.id)

        base_error = f"Provider reconciliation {reason}"
        if cancellation_confirmed:
            await self._handle_failure(
                job,
                f"{base_error}; provider cancellation confirmed",
                status=JobStatus.CANCELLED,
                terminal_on_cleanup_failure=True,
            )
            return

        accounting_state = "the unresolved reservation remains held and blocks paid dispatch"
        reservation = None
        try:
            reservation = restore_research_cost_reservation(
                job_id=job.id,
                metadata=job.metadata,
                provider=str(getattr(job, "provider", "") or ""),
                model=str(job.model),
            )
        except Exception:
            logger.exception("Could not restore cost authority for expired reconciliation job %s", job.id)
        if reservation is None and job.provider_job_id:
            try:
                record_unreserved_research_cost(
                    job_id=job.id,
                    provider=str(getattr(job, "provider", "") or ""),
                    model=str(job.model),
                    actual_cost=None,
                    request_id=str(job.provider_job_id),
                    source="worker.poller._expire_provider_reconciliation",
                )
                accounting_state = "the configured ceiling was recorded conservatively"
            except Exception:
                logger.exception("Could not freeze paid dispatch for expired reconciliation job %s", job.id)
                accounting_state = "cost accounting is unresolved, so paid dispatch remains frozen"
                return
        elif reservation is None:
            accounting_state = "cost accounting is unresolved, so paid dispatch remains frozen"
            return
        error = (
            f"{base_error}; provider cancellation was not confirmed; {accounting_state}; "
            "manual provider-account reconciliation is required"
        )
        await self._handle_failure(job, error, terminal_on_cleanup_failure=True)

    async def _handle_queued_job(self, job: ResearchJob) -> None:
        """Cancel a provider job only after it has remained queued too long."""
        provider_job_id = job.provider_job_id
        if not job.submitted_at or not provider_job_id:
            return

        submitted = job.submitted_at
        if not submitted.tzinfo:
            submitted = submitted.replace(tzinfo=UTC)
        queue_time_minutes = (datetime.now(UTC) - submitted).total_seconds() / 60
        if queue_time_minutes <= 10:
            logger.debug("Job %s queued for %.1f minutes", job.id, queue_time_minutes)
            return

        await self._expire_provider_reconciliation(
            job,
            f"remained queued for {queue_time_minutes:.1f} minutes",
        )

    def _record_completion_cost(
        self,
        job: ResearchJob,
        *,
        cost: float | None,
        tokens: int,
    ) -> tuple[ResearchCostReservation | None, float]:
        """Update both cost observers while retaining retry-safe reservation state."""
        reservation = restore_research_cost_reservation(
            job_id=job.id,
            metadata=job.metadata,
            provider=str(getattr(job, "provider", "") or ""),
            model=str(job.model),
        )
        if reservation is not None:
            settle_research_cost(
                reservation,
                actual_cost=cost,
                tokens=tokens,
                request_id=str(job.provider_job_id or ""),
                source="worker.poller._handle_completion",
            )
            accounted_cost = float(cost) if cost is not None else reservation.estimated_cost
        else:
            accounted_cost = record_unreserved_research_cost(
                job_id=job.id,
                provider=str(getattr(job, "provider", "") or ""),
                model=str(job.model),
                actual_cost=cost,
                tokens=tokens,
                request_id=str(job.provider_job_id or ""),
                source="worker.poller._handle_completion",
            )

        try:
            job_key = str(job.id)
            if job_key not in self._cost_controller_recorded_job_ids:
                self.cost_controller.record_cost(actual_cost=accounted_cost)
                self._cost_controller_recorded_job_ids.add(job_key)
        except Exception:
            logger.debug("CostController.record_cost failed for job %s", job.id, exc_info=True)
        return reservation, accounted_cost

    async def _cleanup_completed_job(self, job: ResearchJob) -> None:
        """Remove provider uploads and clear their durable cleanup metadata."""
        from ..cli.commands.run_submission import cleanup_persisted_uploads

        provider = self._provider_for_job(job)
        if not await cleanup_persisted_uploads(provider, job):
            raise RuntimeError(f"Provider upload cleanup incomplete for completed job {job.id}")
        has_cleanup_metadata = bool(job.metadata.get("provider_file_ids") or job.metadata.get("vector_store_id"))
        if has_cleanup_metadata and not await self.queue.clear_cleanup_metadata(job.id):
            raise RuntimeError(f"Provider cleanup state missing for completed job {job.id}")

    async def _handle_completion(self, job: ResearchJob, response: ResearchResponse) -> None:
        """Handle job completion."""
        from ..queue.base import JobStatus

        try:
            logger.info(f"Job {job.id} completed, saving results")

            content = _response_content(response)
            report_saved = bool(content.strip())
            report_location = "report.md"
            if report_saved:
                saved = await self.storage.save_report(
                    job_id=job.id,
                    filename="report.md",
                    content=content.encode("utf-8"),
                    content_type="text/markdown",
                    metadata={
                        "prompt": job.prompt,
                        "model": job.model,
                        "status": "completed",
                        "provider_job_id": job.provider_job_id,
                    },
                )
                saved_url = getattr(saved, "url", None)
                if isinstance(saved_url, str) and saved_url:
                    report_location = saved_url

            cost, tokens = authoritative_completion_usage(job, response)
            reservation, cost = self._record_completion_cost(job, cost=cost, tokens=tokens)

            results_updated = await self.queue.update_results(
                job_id=job.id,
                report_paths={"markdown": report_location} if report_saved else {},
                cost=cost,
                tokens_used=tokens,
            )
            if not results_updated:
                raise RuntimeError(f"Queue update_results failed for job {job.id}")
            if not reconcile_research_cost_from_ledger(reservation, job_id=job.id):
                raise RuntimeError(f"Canonical cost settlement missing for completed job {job.id}")

            await self._cleanup_completed_job(job)

            if report_saved:
                status_updated = await self.queue.update_status(job.id, JobStatus.COMPLETED)
                if not status_updated:
                    raise RuntimeError(f"Queue update_status(COMPLETED) failed for job {job.id}")
            else:
                status_updated = await self.queue.update_status(
                    job.id,
                    JobStatus.FAILED,
                    error=(
                        "Provider reported completion but no report content was extracted; "
                        "cost settled conservatively and no artifact was saved"
                    ),
                )
                if not status_updated:
                    raise RuntimeError(f"Queue update_status(FAILED) failed for job {job.id}")
            # The job is no longer eligible for completion retries. Release the
            # in-process dedup key so a long-running poller does not retain one
            # string for every job it has ever completed.
            self._cost_controller_recorded_job_ids.discard(str(job.id))
            self._expired_reconciliation_attempted_job_ids.discard(str(job.id))

            if report_saved:
                logger.info("Job %s completed successfully (cost: $%.4f)", job.id, cost or 0.0)
            else:
                logger.error("Job %s billed as complete but produced no report content", job.id)

        except Exception:
            logger.exception("Error handling completion for job %s", job.id)
            # Provider completion is authoritative. Retain PROCESSING so the
            # next poll refetches durable cleanup evidence and retries local
            # finalization instead of rewriting completed provider work as failed.

    async def _handle_failure(
        self,
        job: ResearchJob,
        error: str,
        *,
        status: JobStatus = JobStatus.FAILED,
        terminal_on_cleanup_failure: bool = False,
    ) -> None:
        """Close a terminal provider outcome and persist its local status."""
        try:
            logger.error("Job %s reached %s: %s", job.id, status.value, error)
            try:
                reservation = restore_research_cost_reservation(
                    job_id=job.id,
                    metadata=job.metadata,
                    provider=getattr(job, "provider", "") or "",
                    model=job.model,
                )
                provider_job_id = job.provider_job_id if isinstance(job.provider_job_id, str) else ""
                if reservation is not None and provider_job_id:
                    settle_research_cost(
                        reservation,
                        actual_cost=None,
                        request_id=provider_job_id,
                        source="worker.poller._handle_failure",
                    )
                elif provider_job_id:
                    record_unreserved_research_cost(
                        job_id=job.id,
                        provider=str(getattr(job, "provider", "") or ""),
                        model=str(job.model),
                        actual_cost=None,
                        request_id=provider_job_id,
                        source="worker.poller._handle_failure",
                    )
                else:
                    refund_research_cost(reservation)
                if provider_job_id and not reconcile_research_cost_from_ledger(reservation, job_id=job.id):
                    raise RuntimeError(f"Canonical cost settlement missing for terminal job {job.id}")
            except Exception:
                logger.exception("Failed to close provider cost for failed job %s", job.id)
                provider_job_id = job.provider_job_id if isinstance(job.provider_job_id, str) else ""
                if provider_job_id:
                    try:
                        record_unreserved_research_cost(
                            job_id=job.id,
                            provider=str(getattr(job, "provider", "") or ""),
                            model=str(job.model),
                            actual_cost=None,
                            request_id=provider_job_id,
                            source="worker.poller._handle_failure",
                        )
                    except Exception:
                        logger.exception(
                            "Failed to freeze paid dispatch after cost-closure failure for job %s",
                            job.id,
                        )
                        if not terminal_on_cleanup_failure:
                            return
                        error = f"{error}; cost accounting remains unresolved and paid dispatch is frozen"
                elif not terminal_on_cleanup_failure:
                    return
                else:
                    error = f"{error}; cost accounting remains unresolved and paid dispatch is frozen"

            from ..cli.commands.run_submission import cleanup_persisted_uploads

            try:
                cleanup_closed = await cleanup_persisted_uploads(self.provider, job)
            except Exception:
                cleanup_closed = False
                logger.exception("Provider upload cleanup failed for terminal job %s", job.id)
            if not cleanup_closed:
                logger.error("Provider upload cleanup incomplete for failed job %s", job.id)
                if not terminal_on_cleanup_failure:
                    return
                error = f"{error}; provider resource cleanup is unconfirmed"
            has_cleanup_metadata = bool(job.metadata.get("provider_file_ids") or job.metadata.get("vector_store_id"))
            if cleanup_closed and has_cleanup_metadata and not await self.queue.clear_cleanup_metadata(job.id):
                logger.error("Provider cleanup state missing for failed job %s", job.id)
                if not terminal_on_cleanup_failure:
                    return
                error = f"{error}; provider cleanup metadata remains for manual reconciliation"

            status_updated = await self.queue.update_status(job_id=job.id, status=status, error=error)
            if not status_updated:
                logger.error("Failed to persist %s status for job %s", status.value.upper(), job.id)
                return
            self._cost_controller_recorded_job_ids.discard(str(job.id))
            self._expired_reconciliation_attempted_job_ids.discard(str(job.id))

        except Exception:
            logger.exception("Error handling failure for job %s", job.id)


async def run_poller(poll_interval: int = 30) -> None:
    """
    Run the job poller.

    This is the main entry point for the worker process.
    """
    poller = JobPoller(poll_interval=poll_interval)

    try:
        await poller.start()
    except KeyboardInterrupt:
        logger.info("Received interrupt signal")
        await poller.stop()


if __name__ == "__main__":
    # Set up logging
    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")

    # Run poller
    asyncio.run(run_poller())
