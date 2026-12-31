"""Canonical trace model for Deepr observability.

Provides distributed tracing primitives for tracking research operations:
- TraceContext: Propagates trace_id and span_id through operations
- Span: Represents a unit of work with timing and metadata
- SpanStatus: Status of a span (running, completed, failed)

Usage:
    # Create a trace context
    ctx = TraceContext.create()

    # Start a span
    with ctx.span("research_job") as span:
        span.set_attribute("query", "quantum computing")
        # ... do work ...
        span.set_attribute("cost", 0.15)

    # Nested spans
    with ctx.span("parent_operation") as parent:
        with ctx.span("child_operation") as child:
            # child automatically has parent_span_id set
            pass
"""

import asyncio
import json
import uuid
import weakref
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import Enum


def _utc_now() -> datetime:
    """Return current UTC time (timezone-aware)."""
    return datetime.now(UTC)


import contextvars
import threading
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from pathlib import Path
from typing import Any, Optional

# Async-friendly current-trace ref. ``threading.local`` was incorrect:
# under asyncio, multiple coroutines run on the same thread and share
# the same threading.local - so ``TraceContext.get_current()`` would
# return whichever trace was set most recently, regardless of which
# request was actually executing.
_current_trace: contextvars.ContextVar[Optional["TraceContext"]] = contextvars.ContextVar(
    "deepr_current_trace", default=None
)

# Immutable activation entries are copied, not shared mutably, by task contexts.
# Weak entries avoid retaining a finished trace in unrelated copied contexts.
# The originating TraceContext instance scopes entries even if IDs are reused.
_Activation = tuple[weakref.ReferenceType["TraceContext"], weakref.ReferenceType["Span"]]
_active_spans: contextvars.ContextVar[tuple[_Activation, ...]] = contextvars.ContextVar(
    "deepr_active_spans", default=()
)


class SpanStatus(Enum):
    """Status of a span."""

    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class Span:
    """A span represents a unit of work within a trace.

    Attributes:
        span_id: Unique identifier for this span
        trace_id: Identifier for the overall trace
        parent_span_id: ID of parent span (None for root spans)
        name: Human-readable name of the operation
        start_time: When the span started
        end_time: When the span ended (None if still running)
        status: Current status of the span
        attributes: Key-value metadata about the operation
        events: List of timestamped events during the span
        cost: Cost attributed to this span (for cost tracking)
    """

    span_id: str
    trace_id: str
    parent_span_id: str | None
    name: str
    start_time: datetime = field(default_factory=_utc_now)
    end_time: datetime | None = None
    status: SpanStatus = SpanStatus.RUNNING
    attributes: dict[str, Any] = field(default_factory=dict)
    events: list[dict[str, Any]] = field(default_factory=list)
    cost: float = 0.0

    def set_attribute(self, key: str, value: Any) -> None:
        """Set an attribute on the span.

        Args:
            key: Attribute name
            value: Attribute value (must be JSON-serializable)
        """
        self.attributes[key] = value

    def add_event(self, name: str, attributes: dict[str, Any] | None = None) -> None:
        """Add a timestamped event to the span.

        Args:
            name: Event name
            attributes: Optional event attributes
        """
        self.events.append({"name": name, "timestamp": datetime.now(UTC).isoformat(), "attributes": attributes or {}})

    def set_cost(self, cost: float) -> None:
        """Set the cost attributed to this span.

        Args:
            cost: Cost in dollars
        """
        self.cost = cost

    def complete(self, status: SpanStatus = SpanStatus.COMPLETED) -> None:
        """Mark the span as complete.

        Args:
            status: Final status (default: COMPLETED)
        """
        self.end_time = datetime.now(UTC)
        self.status = status

    def fail(self, error: str | None = None) -> None:
        """Mark the span as failed.

        Args:
            error: Optional error message
        """
        self.end_time = datetime.now(UTC)
        self.status = SpanStatus.FAILED
        if error:
            self.set_attribute("error", error)

    @property
    def duration_ms(self) -> float | None:
        """Get span duration in milliseconds."""
        if self.end_time is None:
            return None
        delta = self.end_time - self.start_time
        return delta.total_seconds() * 1000

    def to_dict(self) -> dict[str, Any]:
        """Convert span to dictionary for serialization."""
        return {
            "span_id": self.span_id,
            "trace_id": self.trace_id,
            "parent_span_id": self.parent_span_id,
            "name": self.name,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "status": self.status.value,
            "duration_ms": self.duration_ms,
            "attributes": self.attributes,
            "events": self.events,
            "cost": self.cost,
        }


class TraceContext:
    """Context for distributed tracing.

    Manages trace_id and span_id propagation through nested operations.
    Thread-safe for concurrent operations.

    Attributes:
        trace_id: Unique identifier for the entire trace
        spans: List of all spans in this trace
        current_span_id: ID of the currently active span
    """

    def __init__(self, trace_id: str | None = None):
        """Initialize trace context.

        Args:
            trace_id: Optional trace ID (generated if not provided)
        """
        self.trace_id = trace_id or str(uuid.uuid4())
        self.spans: list[Span] = []
        self._lock = threading.Lock()

    @classmethod
    def create(cls) -> "TraceContext":
        """Create a new trace context and set it as current."""
        ctx = cls()
        _current_trace.set(ctx)
        return ctx

    @classmethod
    def get_current(cls) -> Optional["TraceContext"]:
        """Get the current trace context (async-safe via contextvars)."""
        return _current_trace.get()

    @property
    def current_span_id(self) -> str | None:
        """Get the ID of the currently active span."""
        with self._lock:
            stack = self._running_stack()
            return stack[-1].span_id if stack else None

    def _running_stack(self) -> tuple[Span, ...]:
        activations = _active_spans.get()
        live: list[_Activation] = []
        own: list[Span] = []
        for owner_ref, span_ref in activations:
            owner, span = owner_ref(), span_ref()
            if owner is None or span is None:
                continue
            if owner is self:
                if span.status is not SpanStatus.RUNNING:
                    continue
                own.append(span)
            live.append((owner_ref, span_ref))
        if len(live) != len(activations):
            _active_spans.set(tuple(live))
        return tuple(own)

    def _drop_activation(self, span: Span) -> None:
        remaining: list[_Activation] = []
        for owner_ref, active_ref in _active_spans.get():
            owner, active = owner_ref(), active_ref()
            if owner is None or active is None or (owner is self and active is span):
                continue
            remaining.append((owner_ref, active_ref))
        _active_spans.set(tuple(remaining))

    def start_span(self, name: str, attributes: dict[str, Any] | None = None) -> Span:
        """Start a new span.

        Args:
            name: Name of the operation
            attributes: Optional initial attributes

        Returns:
            The new Span
        """
        span_id = str(uuid.uuid4())
        initial_attributes = attributes or {}

        with self._lock:
            stack = self._running_stack()
            parent_span_id = stack[-1].span_id if stack else None

            span = Span(
                span_id=span_id,
                trace_id=self.trace_id,
                parent_span_id=parent_span_id,
                name=name,
                attributes=initial_attributes,
            )

            self.spans.append(span)
            _active_spans.set((*_active_spans.get(), (weakref.ref(self), weakref.ref(span))))

        return span

    def end_span(self, span: Span, status: SpanStatus = SpanStatus.COMPLETED) -> None:
        """End a span.

        Args:
            span: The span to end
            status: Final status
        """
        with self._lock:
            span.complete(status)
            self._drop_activation(span)

    @contextmanager
    def span(self, name: str, attributes: dict[str, Any] | None = None) -> Iterator[Span]:
        """Context manager for creating spans.

        Args:
            name: Name of the operation
            attributes: Optional initial attributes

        Yields:
            The Span object
        """
        span = self.start_span(name, attributes)
        try:
            yield span
            self.end_span(span, SpanStatus.COMPLETED)
        except asyncio.CancelledError:
            self.end_span(span, SpanStatus.CANCELLED)
            raise
        except BaseException as e:
            # Formatting may inspect this trace. Do not call user code under the lock.
            try:
                error = str(e)
            except Exception:
                error = "Exception message unavailable"
            finally:
                self.end_span(span, SpanStatus.FAILED)
            if error:
                # Custom mappings may inspect the trace or reject diagnostic writes.
                with suppress(Exception):
                    span.set_attribute("error", error)
            raise
        finally:
            self._drop_activation(span)

    def get_span(self, span_id: str) -> Span | None:
        """Get a span by ID.

        Args:
            span_id: The span ID

        Returns:
            The Span or None
        """
        for span in self.spans:
            if span.span_id == span_id:
                return span
        return None

    def get_root_spans(self) -> list[Span]:
        """Get all root spans (spans without parents).

        Returns:
            List of root spans
        """
        return [s for s in self.spans if s.parent_span_id is None]

    def get_children(self, span_id: str) -> list[Span]:
        """Get child spans of a given span.

        Args:
            span_id: Parent span ID

        Returns:
            List of child spans
        """
        return [s for s in self.spans if s.parent_span_id == span_id]

    def get_total_cost(self) -> float:
        """Get total cost across all spans.

        Returns:
            Total cost in dollars
        """
        return sum(s.cost for s in self.spans)

    def get_total_duration_ms(self) -> float | None:
        """Get total duration from first span start to last span end.

        Returns:
            Duration in milliseconds or None if no completed spans
        """
        if not self.spans:
            return None

        start = min(s.start_time for s in self.spans)
        ends = [s.end_time for s in self.spans if s.end_time is not None]

        if not ends:
            return None

        end = max(ends)
        delta = end - start
        return delta.total_seconds() * 1000

    def to_dict(self) -> dict[str, Any]:
        """Convert trace to dictionary for serialization."""
        return {
            "trace_id": self.trace_id,
            "spans": [s.to_dict() for s in self.spans],
            "total_cost": self.get_total_cost(),
            "total_duration_ms": self.get_total_duration_ms(),
        }

    def save(self, path: Path) -> None:
        """Save trace to JSON file (crash-safe atomic write).

        Args:
            path: Path to save to
        """
        from deepr.utils.atomic_io import atomic_write_json

        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(path, self.to_dict())

    @classmethod
    def load(cls, path: Path) -> "TraceContext":
        """Load trace from JSON file.

        Args:
            path: Path to load from

        Returns:
            TraceContext instance
        """
        with open(path, encoding="utf-8") as f:
            data = json.load(f)

        ctx = cls(trace_id=data["trace_id"])

        for span_data in data.get("spans", []):
            span = Span(
                span_id=span_data["span_id"],
                trace_id=span_data["trace_id"],
                parent_span_id=span_data.get("parent_span_id"),
                name=span_data["name"],
                start_time=datetime.fromisoformat(span_data["start_time"]),
                end_time=datetime.fromisoformat(span_data["end_time"]) if span_data.get("end_time") else None,
                status=SpanStatus(span_data.get("status", "completed")),
                attributes=span_data.get("attributes", {}),
                events=span_data.get("events", []),
                cost=span_data.get("cost", 0.0),
            )
            ctx.spans.append(span)

        return ctx


# Convenience function for getting/creating trace context
def get_or_create_trace() -> TraceContext:
    """Get current trace context or create a new one.

    Returns:
        TraceContext instance
    """
    ctx = TraceContext.get_current()
    if ctx is None:
        ctx = TraceContext.create()
    return ctx
