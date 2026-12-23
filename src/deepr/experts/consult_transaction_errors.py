"""Path-safe public errors for durable expert consult transactions."""

from __future__ import annotations

import logging
import math
from collections.abc import Mapping

from deepr.experts.consult_lifecycle import (
    ConsultLifecycleElapsedLimitError,
    ConsultLifecycleJournalError,
    ConsultLifecycleLockTimeoutError,
    ConsultLifecycleStorageError,
)
from deepr.experts.consult_traces import (
    ConsultTraceLockTimeoutError,
    ConsultTraceStorageError,
)

_logger = logging.getLogger("deepr.experts.consult_transaction")


class _ConsultDeadlineReached(Exception):
    """Internal marker distinguishing the host ceiling from provider timeouts."""


class ConsultElapsedLimitError(TimeoutError):
    """Raised when a consult reaches its elapsed-time ceiling."""

    def __init__(self, trace_id: str, max_elapsed_seconds: float, *, retryable: bool) -> None:
        self.trace_id = trace_id
        self.max_elapsed_seconds = max_elapsed_seconds
        self.retryable = retryable
        super().__init__(f"Consult {trace_id} exceeded its {max_elapsed_seconds:g}-second elapsed-time ceiling.")


class ConsultStorageError(RuntimeError):
    """Path-safe public storage failure with transaction lineage."""

    def __init__(
        self,
        trace_id: str,
        resource: str,
        *,
        retryable: bool = True,
        settlement_failure: str | None = None,
        partial_write_possible: bool = False,
        error_code: str,
    ) -> None:
        self.trace_id = trace_id
        self.retryable = retryable
        self.consult_settlement_failure = settlement_failure
        self.consult_lifecycle_terminal: str | None = None
        self.partial_write_possible = partial_write_possible
        self.error_code = error_code
        label = resource if resource in {"consult trace", "lifecycle"} else "consult"
        failure = "lock" if error_code == "CONSULT_STORAGE_LOCK_TIMEOUT" else "I/O"
        guidance = (
            "retry safely"
            if retryable
            else "do not retry the full consultation because provider work or durable state may be ambiguous"
        )
        super().__init__(f"Consult {trace_id} encountered a durable {label} {failure} failure; {guidance}")


class ConsultStorageLockTimeoutError(ConsultStorageError):
    """Path-safe bounded lock failure with transaction lineage."""

    def __init__(
        self,
        trace_id: str,
        resource: str,
        *,
        retryable: bool = True,
        settlement_failure: str | None = None,
    ) -> None:
        super().__init__(
            trace_id,
            resource,
            retryable=retryable,
            settlement_failure=settlement_failure,
            error_code="CONSULT_STORAGE_LOCK_TIMEOUT",
        )


class ConsultStorageIOError(ConsultStorageError):
    """Path-safe durable I/O failure with conservative retry metadata."""

    def __init__(
        self,
        trace_id: str,
        resource: str,
        *,
        retryable: bool,
        partial_write_possible: bool,
        settlement_failure: str | None = None,
    ) -> None:
        super().__init__(
            trace_id,
            resource,
            retryable=retryable,
            settlement_failure=settlement_failure,
            partial_write_possible=partial_write_possible,
            error_code="CONSULT_STORAGE_IO_ERROR",
        )


def _attach_durable_completion_failure(cancellation: object, error: BaseException) -> None:
    if isinstance(error, ConsultLifecycleElapsedLimitError | ConsultElapsedLimitError):
        code = "elapsed_limit_terminal"
        cancellation.__dict__["consult_lifecycle_terminal"] = "elapsed_limit"
    elif isinstance(error, ConsultLifecycleLockTimeoutError | ConsultTraceLockTimeoutError):
        code = "storage_lock_timeout"
    elif isinstance(error, ConsultLifecycleStorageError | ConsultTraceStorageError):
        code = "storage_io_error"
    elif isinstance(error, ConsultLifecycleJournalError):
        code = "lifecycle_journal_error"
    else:
        code = "durable_completion_error"
    cancellation.__dict__["consult_durable_completion_failure"] = code
    if hasattr(cancellation, "add_note"):
        cancellation.add_note(f"Consult durable completion reported {code} while cancellation was pending.")


def _transfer_settled_cancellation(source: BaseException, target: BaseException) -> bool:
    settlement = source.__dict__.get("council_synthesis_settlement")
    if not isinstance(settlement, Mapping) or settlement.get("settled") is not True:
        return False
    cost = settlement.get("cost")
    if isinstance(cost, bool) or not isinstance(cost, (int, float)):
        return False
    if not math.isfinite(float(cost)) or float(cost) < 0:
        return False
    target.__dict__["council_synthesis_settlement"] = dict(settlement)
    return True


def _attach_trace_id(error: BaseException, trace_id: str) -> None:
    try:
        error.__dict__["consult_trace_id"] = trace_id
    except Exception as exc:
        _logger.debug("Could not attach consult trace id to %s: %s", type(error).__name__, exc)


def _lifecycle_storage_failure_code(
    error: ConsultLifecycleLockTimeoutError | ConsultLifecycleJournalError | ConsultLifecycleStorageError,
) -> str:
    if isinstance(error, ConsultLifecycleLockTimeoutError):
        return "lifecycle_lock_timeout"
    if isinstance(error, ConsultLifecycleStorageError):
        return "lifecycle_storage_io_error"
    return "lifecycle_journal_error"


def _attach_settlement_failure(
    error: BaseException,
    settlement_error: ConsultLifecycleLockTimeoutError | ConsultLifecycleJournalError | ConsultLifecycleStorageError,
    *,
    trace_id: str,
) -> None:
    code = _lifecycle_storage_failure_code(settlement_error)
    _attach_trace_id(error, trace_id)
    try:
        error.__dict__["consult_settlement_failure"] = code
    except Exception:
        _logger.warning("Consult %s settlement failed (%s)", trace_id, code)
        return
    _logger.warning("Consult %s settlement failed (%s)", trace_id, code)


def _public_lifecycle_storage_error(
    trace_id: str,
    error: ConsultLifecycleLockTimeoutError | ConsultLifecycleJournalError | ConsultLifecycleStorageError,
    *,
    provider_work_started: bool,
) -> ConsultStorageError:
    if isinstance(error, ConsultLifecycleLockTimeoutError):
        return ConsultStorageLockTimeoutError(
            trace_id,
            "lifecycle",
            retryable=not provider_work_started,
            settlement_failure=_lifecycle_storage_failure_code(error),
        )
    partial_write_possible = isinstance(error, ConsultLifecycleStorageError) and error.partial_write_possible
    return ConsultStorageIOError(
        trace_id,
        "lifecycle",
        retryable=not provider_work_started
        and not partial_write_possible
        and not isinstance(error, ConsultLifecycleJournalError),
        partial_write_possible=partial_write_possible,
        settlement_failure=_lifecycle_storage_failure_code(error),
    )


__all__ = [
    "ConsultElapsedLimitError",
    "ConsultStorageError",
    "ConsultStorageIOError",
    "ConsultStorageLockTimeoutError",
]
