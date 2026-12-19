"""Fail-closed web research cost coordination."""

from __future__ import annotations

import logging
import threading
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from deepr.experts.research_cost_gate import (
    ResearchCostBlocked,
    ResearchCostReservation,
    reconcile_research_cost_from_ledger,
    record_unreserved_research_cost,
    refund_research_cost,
    reserve_research_cost,
    restore_research_cost_reservation,
    settle_research_cost,
)
from deepr.providers.base import ResearchRequest, ToolConfig
from deepr.queue.base import JobStatus, ResearchJob, client_job_metadata
from deepr.security.metered_consent import metered_api_consent_error
from deepr.services.provider_status import provider_exception_name
from deepr.services.research_bounds import (
    admitted_builtin_web_search,
    bounded_research_cost_estimate,
    builtin_web_search_reservable,
)
from deepr.services.research_cancellation import cancel_reserved_research
from deepr.web.request_body import bounded_int

logger = logging.getLogger(__name__)
OPENAI_NOT_CONFIGURED = "OpenAI is not configured; set OPENAI_API_KEY before submitting research"


class WebProviderNotConfiguredError(RuntimeError):
    """Raised when web research lacks required provider configuration."""


def resolve_web_research_provider(factory: Callable[[], Any]) -> tuple[Any | None, tuple[dict[str, str], int] | None]:
    """Resolve a gated provider without exposing construction exceptions."""
    try:
        return factory(), None
    except WebProviderNotConfiguredError:
        return None, ({"error": OPENAI_NOT_CONFIGURED}, 503)
    except Exception as exc:
        logger.error("Research provider construction failed: %s", type(exc).__name__)
        return None, ({"error": "Research provider is unavailable"}, 503)


def validate_web_research_input(
    *,
    prompt: str,
    model: str,
    max_prompt_length: int,
    allowed_models: set[str],
    metadata: object = None,
) -> tuple[dict[str, str], int] | None:
    """Return an HTTP-safe deterministic input denial, if any."""
    if not prompt:
        return {"error": "Prompt required"}, 400
    if len(prompt) > max_prompt_length:
        return {"error": f"Prompt exceeds {max_prompt_length} character limit"}, 400
    if model not in allowed_models:
        return {"error": "Invalid model"}, 400
    try:
        client_job_metadata(metadata)
    except ValueError:
        return {"error": "Invalid metadata"}, 400
    return None


def retryable_dispatch_payload(error: Exception, job_id: str) -> dict[str, Any] | None:
    """Return a safe queued response for a transient reservation read failure."""
    from deepr.services.research_submission import ResearchDispatchReservationError

    if not isinstance(error, ResearchDispatchReservationError) or not error.retryable:
        return None
    return {
        "error": "Research dispatch is waiting for durable cost authority",
        "error_code": "cost_authority_temporarily_unavailable",
        "job_id": job_id,
        "status": "queued",
        "retryable": True,
    }


BATCH_DISPATCH_UNAVAILABLE = {
    "error": "Batch submission is not available. Submit each job on its own.",
    "error_code": "BATCH_DISPATCH_UNAVAILABLE",
}


def prepare_web_batch_jobs(
    value: object,
    *,
    max_batch_size: int,
    max_prompt_length: int,
    allowed_models: set[str],
) -> tuple[list[ResearchJob] | None, tuple[dict[str, str], int] | None]:
    """Validate a complete public batch before creating any durable jobs."""
    if not isinstance(value, list) or not value:
        return None, ({"error": "No jobs provided"}, 400)
    if len(value) > max_batch_size:
        return None, ({"error": f"Batch size exceeds limit of {max_batch_size}"}, 400)
    if not all(isinstance(item, dict) for item in value):
        return None, ({"error": "Each batch job must be an object"}, 400)

    items = [dict(item) for item in value]
    try:
        metadata_items = [client_job_metadata(item.get("metadata")) for item in items]
    except ValueError:
        return None, ({"error": "Invalid metadata"}, 400)
    jobs: list[ResearchJob] = []
    for item, metadata in zip(items, metadata_items, strict=True):
        raw_prompt = item.get("prompt", "")
        prompt = raw_prompt.strip() if isinstance(raw_prompt, str) else ""
        model = str(item.get("model", "gpt-6.2-sol"))
        if model not in allowed_models:
            return None, ({"error": "Invalid model"}, 400)
        if not prompt or len(prompt) > max_prompt_length:
            continue
        mode = item.get("mode")
        if mode:
            metadata["mode"] = mode
        jobs.append(
            ResearchJob(
                id=str(uuid.uuid4()),
                prompt=prompt,
                model=model,
                provider="openai",
                priority=bounded_int(item.get("priority", 3), default=3, minimum=1, maximum=10),
                enable_web_search=admitted_builtin_web_search(
                    "openai", model, bool(item.get("enable_web_search", True))
                ),
                status=JobStatus.QUEUED,
                submitted_at=datetime.now(UTC),
                metadata=metadata,
            )
        )
    return jobs, None


class WebResearchCostCoordinator:
    """Own web-job reservations from estimate through completion or failure."""

    def __init__(self, controller: Any, estimator: Any) -> None:
        self._controller = controller
        self._estimator = estimator
        self._reservations: dict[str, ResearchCostReservation] = {}
        self._lock = threading.Lock()

    def reserve(
        self,
        *,
        job_id: str,
        prompt: str,
        model: str,
    ) -> tuple[dict[str, float] | None, ResearchCostReservation | None, tuple[dict[str, Any], int] | None]:
        """Estimate, check, and atomically reserve web research spend."""
        if self._controller is None or self._estimator is None:
            logger.error("Paid submission denied because cost controls are unavailable")
            return None, None, ({"error": "Cost controls unavailable; submission denied"}, 503)
        try:
            estimate = bounded_research_cost_estimate(
                request=ResearchRequest(
                    prompt=prompt,
                    model=model,
                    system_message="You are a research assistant. Provide comprehensive, citation-backed analysis.",
                    tools=[ToolConfig(type="web_search_preview")] if builtin_web_search_reservable(model) else [],
                ),
                provider="openai",
            )
        except Exception as exc:
            logger.error("Paid submission denied because cost estimation failed: %s", exc)
            return None, None, ({"error": "Cost estimation unavailable; submission denied"}, 503)
        try:
            allowed, deny_reason = self._controller.check_cost_limit(estimate)
        except Exception as exc:
            logger.error("Paid submission denied because the cost limit check failed: %s", exc)
            return None, None, ({"error": "Cost limit check unavailable; submission denied"}, 503)
        estimated_cost = {
            "min_cost": estimate.min_cost,
            "max_cost": estimate.max_cost,
            "expected_cost": estimate.expected_cost,
        }
        if not allowed:
            return (
                estimated_cost,
                None,
                (
                    {"error": deny_reason or "Cost limit exceeded", "estimated_cost": estimated_cost},
                    429,
                ),
            )
        try:
            from deepr.core.cost_caps import resolve_spend_caps

            authority = resolve_spend_caps()
            reservation = reserve_research_cost(
                job_id=job_id,
                provider="openai",
                model=model,
                estimate=estimate,
                max_cost_per_job=min(self._controller.max_cost_per_job, authority["per_job"]),
                max_daily_cost=min(self._controller.max_daily_cost, authority["daily"]),
                max_weekly_cost=authority["weekly"],
                max_monthly_cost=min(self._controller.max_monthly_cost, authority["monthly"]),
            )
        except ResearchCostBlocked:
            return (
                estimated_cost,
                None,
                ({"error": "Research cost limit exceeded", "estimated_cost": estimated_cost}, 429),
            )
        except Exception as exc:
            logger.error("Paid submission denied because cost reservation failed: %s", exc)
            return None, None, ({"error": "Cost reservation unavailable; submission denied"}, 503)
        return estimated_cost, reservation, None

    def remember(self, reservation: ResearchCostReservation | None) -> None:
        if reservation is None:
            return
        with self._lock:
            self._reservations[reservation.job_id] = reservation

    def refund(self, reservation: ResearchCostReservation | None) -> None:
        if reservation is not None:
            with self._lock:
                self._reservations.pop(reservation.job_id, None)
        refund_research_cost(reservation)

    def forget(self, job_id: str) -> None:
        """Drop an in-memory handle after another service closes its cost."""
        with self._lock:
            self._reservations.pop(job_id, None)

    def cleanup_uploads(
        self,
        *,
        loop: Any,
        queue: Any,
        job: Any,
        provider_factory: Callable[[], Any],
    ) -> None:
        """Delete provider resources and persist idempotent cleanup evidence."""
        from deepr.cli.commands.run_submission import cleanup_persisted_uploads

        cleaned = loop.run_until_complete(cleanup_persisted_uploads(provider_factory(), job))
        if not cleaned:
            raise RuntimeError(f"Provider upload cleanup incomplete for job {job.id}")
        metadata = getattr(job, "metadata", {}) or {}
        has_cleanup_metadata = bool(metadata.get("provider_file_ids") or metadata.get("vector_store_id"))
        if has_cleanup_metadata and not loop.run_until_complete(queue.clear_cleanup_metadata(job.id)):
            raise RuntimeError(f"Provider cleanup state missing for job {job.id}")

    def _take(self, job: Any) -> ResearchCostReservation | None:
        with self._lock:
            reservation = self._reservations.pop(str(job.id), None)
        return reservation or restore_research_cost_reservation(
            job_id=str(job.id),
            metadata=getattr(job, "metadata", None),
            provider=str(getattr(job, "provider", "") or "openai"),
            model=str(getattr(job, "model", "") or ""),
        )

    def refund_job(self, job: Any) -> None:
        refund_research_cost(self._take(job))

    def fail_job(self, job: Any) -> None:
        """Conservatively settle accepted failures and refund pre-submit jobs."""
        reservation = self._take(job)
        provider_job_id = str(getattr(job, "provider_job_id", "") or "")
        if reservation is not None and provider_job_id:
            settle_research_cost(
                reservation,
                actual_cost=None,
                request_id=provider_job_id,
                source="web.poller._handle_failure",
            )
        elif provider_job_id:
            record_unreserved_research_cost(
                job_id=str(job.id),
                provider=str(getattr(job, "provider", "") or "openai"),
                model=str(getattr(job, "model", "") or ""),
                actual_cost=None,
                request_id=provider_job_id,
                source="web.poller._handle_failure",
            )
        else:
            refund_research_cost(reservation)
        if provider_job_id and not reconcile_research_cost_from_ledger(reservation, job_id=str(job.id)):
            raise RuntimeError(f"Canonical cost settlement missing for terminal job {job.id}")

    async def cancel_job(self, *, queue: Any, job: Any, provider_factory: Callable[[], Any]) -> bool:
        """Close provider, queue, and reservation state in safety order."""
        active_provider = None
        metadata = getattr(job, "metadata", {}) or {}
        has_provider_resources = bool(metadata.get("provider_file_ids") or metadata.get("vector_store_id"))
        needs_provider = has_provider_resources or (
            getattr(job, "status", None) != JobStatus.CANCELLED and getattr(job, "provider_job_id", None)
        )
        if needs_provider:
            try:
                active_provider = provider_factory()
            except Exception as exc:
                logger.error(
                    "Cannot configure provider cancellation for job %s (%s)",
                    job.id,
                    provider_exception_name(exc),
                )
                return False
        outcome = await cancel_reserved_research(
            queue=queue,
            provider=active_provider,
            job=job,
            default_provider=str(getattr(job, "provider", "") or "openai"),
            source="web.cancel_job",
        )
        if outcome.cost_closed:
            self.forget(str(job.id))
        return outcome.confirmed

    def safe_settle_job(self, job: Any, *, actual_cost: float | None, tokens: int) -> None:
        """Settle completion without breaking queue finalization on ledger errors."""
        try:
            self.settle_job(job, actual_cost=actual_cost, tokens=tokens)
        except Exception:
            logger.exception("Poller: failed to record provider cost for job %s", job.id)

    def reconcile_completed_job(self, job: Any) -> bool:
        """Require canonical spend and release any hold closed by queue fallback."""
        reservation = self._take(job)
        recorded = reconcile_research_cost_from_ledger(reservation, job_id=str(job.id))
        if reservation is not None and not recorded:
            self.remember(reservation)
        return recorded

    def finalize_completed_job(
        self,
        *,
        loop: Any,
        queue: Any,
        job: Any,
        actual_cost: float | None,
        tokens: int | None,
        report_saved: bool = True,
        report_url: str | None = None,
    ) -> None:
        """Persist results, settle cost, and only then mark completion.

        The provider billed either way, so cost always settles - but a
        "completed" job with no persisted report is a loss, not a success:
        it lands as FAILED with an explicit error instead of silently
        reading COMPLETED with nothing on disk (the July 1 incident shape).
        Report paths are recorded whenever a report was saved, even when
        the provider returned no usage payload.
        """
        # Settle before queue result writes. Both use job:{id}:completion;
        # writing the queue row first steals that key as research_job and
        # leaves the durable hold open after settlement conflicts.
        accounted_cost = self.settle_job(job, actual_cost=actual_cost, tokens=tokens or 0)
        if not self.reconcile_completed_job(job):
            raise RuntimeError(f"Canonical cost settlement missing for completed job {job.id}")
        if report_saved:
            loop.run_until_complete(
                queue.update_results(
                    job_id=job.id,
                    report_paths={"markdown": report_url or "report.md"},
                    cost=accounted_cost,
                    tokens_used=tokens,
                )
            )
            loop.run_until_complete(queue.update_status(job_id=job.id, status=JobStatus.COMPLETED))
            return
        if accounted_cost is not None or tokens is not None:
            loop.run_until_complete(
                queue.update_results(
                    job_id=job.id,
                    report_paths={},
                    cost=accounted_cost,
                    tokens_used=tokens,
                )
            )
        loop.run_until_complete(
            queue.update_status(
                job_id=job.id,
                status=JobStatus.FAILED,
                error=(
                    "Provider reported completion but no report content was extracted; "
                    "cost settled conservatively and no artifact was saved"
                ),
            )
        )

    def settle_job(self, job: Any, *, actual_cost: float | None, tokens: int) -> float | None:
        """Settle actual cost, or the reserved estimate when usage is absent."""
        reservation = self._take(job)
        request_id = str(getattr(job, "provider_job_id", "") or "")
        if reservation is not None:
            settle_research_cost(
                reservation,
                actual_cost=actual_cost,
                tokens=tokens,
                request_id=request_id,
                source="web.poller._handle_completion",
            )
            return float(actual_cost) if actual_cost is not None else reservation.estimated_cost
        return record_unreserved_research_cost(
            job_id=str(job.id),
            provider=str(getattr(job, "provider", "") or "openai"),
            model=str(getattr(job, "model", "") or ""),
            actual_cost=actual_cost,
            tokens=tokens,
            request_id=request_id,
            source="web.poller._handle_completion",
        )


__all__ = [
    "OPENAI_NOT_CONFIGURED",
    "WebProviderNotConfiguredError",
    "WebResearchCostCoordinator",
    "metered_api_consent_error",
    "resolve_web_research_provider",
    "retryable_dispatch_payload",
    "validate_web_research_input",
]
