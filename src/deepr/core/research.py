"""Research orchestration and coordination.

Provides the ResearchOrchestrator class that coordinates the complete research
workflow including:
- Research job submission with cost validation
- Document upload and vector store management
- Job completion processing and report generation
- Resource cleanup
- Temporal knowledge tracking (6.4)
- Context chaining between phases (6.4)

Instrumented with distributed tracing for observability (4.2 Auto-Generated Metadata).
"""

import json
import logging
import uuid
from math import isfinite
from pathlib import Path
from typing import Any

from ..formatting.converters import ReportConverter

# Observability infrastructure
from ..observability.metadata import MetadataEmitter
from ..observability.temporal_tracker import FindingType, TemporalKnowledgeTracker
from ..providers.base import DeepResearchProvider, ResearchRequest, ToolConfig

# Cost estimates sourced from the model registry (single source of truth).
# get_cost_estimate() looks up cost_per_query from providers/registry.py.
from ..providers.registry import MODEL_CAPABILITIES
from ..services.context_chainer import ContextChainer
from ..storage.base import StorageBackend
from ..utils.prompt_security import PromptSanitizer
from .documents import DocumentManager
from .reports import ReportGenerator

DEFAULT_COST_ESTIMATE = 0.20  # Fallback for unknown models

# Derived from registry for backward compatibility (used by tests).
MODEL_COST_ESTIMATES = {cap.model: cap.cost_per_query for cap in MODEL_CAPABILITIES.values()}

# Provider-side aliases that resolve to expensive deep-research models but
# do not appear as registry `cap.model` values directly. Without these the
# orchestrator and MCP fall back to DEFAULT_COST_ESTIMATE ($0.20) before
# enforcing per-job/global budgets, even though the underlying provider
# call costs ~$1-$2.50.
_DEEP_RESEARCH_AGENT_MODEL = "deep-research-max-preview-04-2026"
_DEEP_RESEARCH_AGENT_COST = MODEL_COST_ESTIMATES.get(_DEEP_RESEARCH_AGENT_MODEL, 2.50)
MODEL_COST_ESTIMATES.setdefault("gemini-deep-research", _DEEP_RESEARCH_AGENT_COST)
MODEL_COST_ESTIMATES.setdefault("deep-research", _DEEP_RESEARCH_AGENT_COST)

logger = logging.getLogger(__name__)


def _provider_identity(provider: DeepResearchProvider) -> str:
    """Return an adapter-declared pricing identity, or its concrete class name."""
    for attr in ("provider_key", "provider_name"):
        declared = getattr(provider, attr, "")
        if isinstance(declared, str) and declared.strip():
            return declared.strip()
    return provider.__class__.__name__


class ResearchOrchestrator:
    """
    Orchestrates the complete research workflow.

    Responsibilities:
    - Coordinate research submissions
    - Manage document uploads and vector stores
    - Handle job completion and report generation
    - Clean up resources
    """

    def __init__(
        self,
        provider: DeepResearchProvider,
        storage: StorageBackend,
        document_manager: DocumentManager,
        report_generator: ReportGenerator,
        system_message: str | None = None,
        emitter: MetadataEmitter | None = None,
        enable_temporal_tracking: bool = True,
    ):
        """
        Initialize research orchestrator.

        Args:
            provider: AI provider instance
            storage: Storage backend instance
            document_manager: Document management instance
            report_generator: Report generation instance
            system_message: Custom system message (optional)
            emitter: Optional MetadataEmitter for span tracking
            enable_temporal_tracking: Enable temporal knowledge tracking (default True)
        """
        self.provider = provider
        self.storage = storage
        self.document_manager = document_manager
        self.report_generator = report_generator
        self.system_message = system_message or self._load_default_system_message()

        # Observability: MetadataEmitter for span tracking
        self._emitter = emitter or MetadataEmitter()

        # Temporal knowledge tracking (6.4)
        self._enable_temporal = enable_temporal_tracking
        self._temporal_trackers: dict[str, TemporalKnowledgeTracker] = {}
        self._context_chainer = ContextChainer()

        # Track active vector stores for cleanup
        self.active_vector_stores: dict[str, str] = {}  # job_id -> vector_store_id
        self._cost_tracking: dict[str, dict[str, Any]] = {}

    def _load_default_system_message(self) -> str:
        """Load system message from file or return default."""
        try:
            # Try to load from system_message.json
            paths = [
                Path("system_message.json"),
                Path(__file__).parent.parent.parent / "system_message.json",
            ]

            for path in paths:
                if path.exists():
                    with open(path, encoding="utf-8") as f:
                        data = json.load(f)
                        return str(data.get("message", self._get_fallback_message()))

        except (OSError, json.JSONDecodeError, KeyError):
            pass

        return self._get_fallback_message()

    @staticmethod
    def _get_fallback_message() -> str:
        """Get fallback system message."""
        return (
            "You are a professional researcher producing structured, insight-driven reports. "
            "Do not include inline links, parenthetical citations, numeric bracket citations, "
            "or footnote markers in the main body. Use clear, concise Markdown formatting. "
            "Be direct, detailed, and professional."
        )

    async def submit_research(
        self,
        prompt: str,
        model: str = "gpt-6.2-sol",
        documents: list[str] | None = None,
        vector_store_id: str | None = None,
        webhook_url: str | None = None,
        metadata: dict[str, Any] | None = None,
        cost_sensitive: bool = False,
        enable_web_search: bool = True,
        enable_code_interpreter: bool = False,
        custom_system_message: str | None = None,
        budget_limit: float | None = None,
        session_id: str | None = None,
        skip_sanitization: bool = False,
    ) -> str:
        """
        Submit a research job.

        Args:
            prompt: Research prompt/question
            model: Model to use (default: gpt-6.2-sol)
            documents: List of document file paths to include
            vector_store_id: Existing vector store ID to use (for experts)
            webhook_url: Webhook URL for completion notification
            metadata: Additional metadata for the job
            cost_sensitive: Use lighter model and fewer resources
            enable_web_search: Enable web search tool
            enable_code_interpreter: Enable code interpreter tool
            custom_system_message: Override system message for this job
            budget_limit: Optional budget limit for this job (validated against cost safety)
            session_id: Optional session ID for cost tracking
            skip_sanitization: Skip prompt sanitization (for trusted internal prompts)

        Returns:
            Job ID for tracking

        Raises:
            Exception: If submission fails
            ValueError: If budget would be exceeded or prompt is unsafe
        """
        # Start observability span for research submission
        with self._emitter.operation(
            "research_submit", prompt=prompt[:500], attributes={"model": model, "cost_sensitive": cost_sensitive}
        ) as op:
            # SECURITY: Sanitize prompt before any processing
            if not skip_sanitization:
                sanitizer = PromptSanitizer()
                sanitization_result = sanitizer.sanitize(prompt)

                # Block high-risk prompts entirely
                if sanitization_result.risk_level == "high":
                    op.add_event(
                        "prompt_blocked", {"risk_level": "high", "patterns": sanitization_result.patterns_detected}
                    )
                    raise ValueError(
                        f"Prompt blocked due to high-risk patterns detected: "
                        f"{', '.join(sanitization_result.patterns_detected)}. "
                        f"Please rephrase your research query."
                    )

                # Use sanitized prompt (neutralizes medium-risk patterns)
                if sanitization_result.patterns_detected:
                    op.add_event("prompt_sanitized", {"patterns": sanitization_result.patterns_detected})
                prompt = sanitization_result.sanitized

            # Generate the internal job ID before durable cost admission so the
            # reservation remains traceable even when provider submission fails.
            job_id = str(uuid.uuid4())
            op.set_attribute("job_id", job_id)

            original_model = model
            if cost_sensitive and "o3" in model:
                model = "gpt-6.1-terra"
                op.add_event("model_downgraded", {"from": original_model, "to": model})
            enhanced_prompt = self._enhance_prompt(prompt, documents is not None)

            from ..experts.research_cost_gate import reserve_configured_research_cost
            from ..services.research_bounds import admitted_builtin_web_search

            try:
                provider_identity = _provider_identity(self.provider)
                enable_web_search = admitted_builtin_web_search(provider_identity, model, enable_web_search)
                estimate, reservation = reserve_configured_research_cost(
                    job_id=job_id,
                    provider=provider_identity,
                    prompt=enhanced_prompt,
                    model=model,
                    enable_web_search=enable_web_search,
                    enable_code_interpreter=enable_code_interpreter and not cost_sensitive,
                    enable_file_search=bool(documents or vector_store_id),
                    max_cost_per_job=budget_limit,
                )
            except ValueError as exc:
                if budget_limit is not None and "exceeds limit" in str(exc):
                    raise ValueError(
                        f"Estimated research cost exceeds budget limit ${budget_limit:.2f}: {exc}"
                    ) from exc
                raise
            estimated_cost = estimate.max_cost
            op.set_attribute("estimated_cost", estimated_cost)

            tracking_session_id = session_id or f"research_{uuid.uuid4().hex[:8]}"
            op.set_attribute("session_id", tracking_session_id)
            op.add_event("budget_validated", {"estimated_cost": estimated_cost})
            try:
                request = await self._prepare_research_request(
                    job_id=job_id,
                    prompt=prompt,
                    enhanced_prompt=enhanced_prompt,
                    model=model,
                    documents=documents,
                    vector_store_id=vector_store_id,
                    metadata=metadata,
                    webhook_url=webhook_url,
                    enable_web_search=enable_web_search,
                    enable_code_interpreter=enable_code_interpreter and not cost_sensitive,
                    custom_system_message=custom_system_message,
                    op=op,
                )
            except Exception:
                from ..experts.research_cost_gate import refund_research_cost

                refund_research_cost(reservation)
                await self._cleanup_vector_store(job_id)
                self._temporal_trackers.pop(job_id, None)
                self._emitter.clear_temporal_tracker(job_id)
                raise

            # Submit to provider
            op.add_event("provider_submit_start", {"model": model})
            from ..services.research_submission import submit_reserved_provider_research

            response_id = await submit_reserved_provider_research(
                provider=self.provider,
                request=request,
                reservation=reservation,
                source="core.research.submit_research",
            )
            op.add_event("provider_submit_complete", {"response_id": response_id})

            self._cost_tracking[response_id] = {
                "internal_job_id": job_id,
                "session_id": tracking_session_id,
                "reservation": reservation,
                "estimated_cost": estimated_cost,
                "provider": provider_identity,
                "model": model,
                "enable_web_search": any(tool.type == "web_search_preview" for tool in request.tools),
                "enable_code_interpreter": any(tool.type == "code_interpreter" for tool in request.tools),
                "research_max_tool_calls": request.max_tool_calls,
                "prompt_preview": prompt[:50],
            }

            # Set final cost on span
            op.set_cost(estimated_cost)

            return response_id

    async def _prepare_research_request(
        self,
        *,
        job_id: str,
        prompt: str,
        enhanced_prompt: str,
        model: str,
        documents: list[str] | None,
        vector_store_id: str | None,
        metadata: dict[str, Any] | None,
        webhook_url: str | None,
        enable_web_search: bool,
        enable_code_interpreter: bool,
        custom_system_message: str | None,
        op: Any,
    ) -> ResearchRequest:
        """Prepare uploads, tools, metadata, and the exact provider request."""
        if self._enable_temporal:
            tracker = TemporalKnowledgeTracker(job_id=job_id)
            self._temporal_trackers[job_id] = tracker
            self._emitter.set_temporal_tracker(tracker, job_id=job_id)
            op.add_event("temporal_tracking_enabled", {"job_id": job_id})

        job_metadata = dict(metadata or {})
        job_metadata["job_id"] = job_id
        job_metadata["original_prompt"] = prompt[:500]

        if documents:
            op.set_attribute("documents_count", len(documents))
            op.add_event("document_upload_start", {"count": len(documents)})
            file_ids = await self.document_manager.upload_documents(documents, self.provider)
            if file_ids:
                op.add_event("document_upload_complete", {"file_ids_count": len(file_ids)})
                vector_store = await self.document_manager.create_vector_store(
                    f"deepr-{job_id}", file_ids, self.provider
                )
                vector_store_id = vector_store.id
                self.active_vector_stores[job_id] = vector_store_id
                op.set_attribute("vector_store_id", vector_store_id)
        elif vector_store_id:
            op.set_attribute("vector_store_id", vector_store_id)
            op.set_attribute("vector_store_existing", True)

        tools = self._build_tools(
            vector_store_id=vector_store_id,
            enable_web_search=enable_web_search,
            enable_code_interpreter=enable_code_interpreter,
        )
        op.set_attribute("tools_enabled", [tool.type for tool in tools])
        op.set_model(model, _provider_identity(self.provider))
        return ResearchRequest(
            prompt=enhanced_prompt,
            model=model,
            system_message=custom_system_message or self.system_message,
            tools=tools,
            metadata=job_metadata,
            webhook_url=webhook_url,
            tool_choice="required" if vector_store_id else "auto",
            idempotency_key=f"deepr-research-{job_id}",
        )

    def _settle_research_cost(
        self,
        job_id: str,
        response: Any,
        op: Any,
        *,
        source: str,
    ) -> float:
        """Settle reserved research cost using canonical completion evidence."""
        tracking = self._cost_tracking.get(job_id)
        if tracking is None:
            raise RuntimeError(f"Completion accounting state is unavailable for job {job_id}")

        from ..experts.research_cost_gate import ResearchCostReservation, settle_research_cost

        estimated_cost = float(tracking.get("estimated_cost", 0.0) or 0.0)
        if not isfinite(estimated_cost) or estimated_cost < 0:
            raise RuntimeError(f"Completion cost estimate is invalid for job {job_id}")
        reservation = tracking.get("reservation")
        if not isinstance(reservation, ResearchCostReservation):
            raise RuntimeError(f"Completion reservation is invalid for job {job_id}")
        from types import SimpleNamespace

        from ..services.provider_completion import authoritative_completion_usage

        completion_contract = SimpleNamespace(
            provider=str(tracking.get("provider", reservation.provider)),
            model=str(tracking.get("model", reservation.model)),
            enable_web_search=tracking.get("enable_web_search") is True,
            enable_code_interpreter=tracking.get("enable_code_interpreter") is True,
            metadata={
                "cost_reservation_model": reservation.model,
                "research_max_tool_calls": tracking.get("research_max_tool_calls"),
            },
        )
        actual_cost, tokens = authoritative_completion_usage(completion_contract, response)
        accounted_cost = actual_cost if actual_cost is not None else estimated_cost
        cost_source = "canonical_completion" if actual_cost is not None else "reservation_ceiling"
        settle_research_cost(
            reservation,
            actual_cost=actual_cost,
            tokens=tokens,
            request_id=job_id,
            source=source,
            settlement_metadata={"settlement_basis": cost_source},
        )
        op.add_event(
            "cost_settled",
            {
                "actual_cost": accounted_cost,
                "estimated_cost": estimated_cost,
                "cost_source": cost_source,
            },
        )
        op.set_cost(accounted_cost)
        return accounted_cost

    def _settle_completion_with_operation(
        self,
        job_id: str,
        response: Any,
        op: Any,
        *,
        source: str,
    ) -> float:
        """Settle once while retaining lifecycle state for durable callers."""
        tracking = self._cost_tracking.get(job_id)
        if tracking is None:
            raise RuntimeError(f"Completion accounting state is unavailable for job {job_id}")
        if tracking.get("completion_settled") is True:
            settled_cost = tracking.get("settled_cost")
            if (
                isinstance(settled_cost, bool)
                or not isinstance(settled_cost, (int, float))
                or not isfinite(float(settled_cost))
                or float(settled_cost) < 0
            ):
                raise RuntimeError(f"Completion settlement state is invalid for job {job_id}")
            return float(settled_cost)
        settled_cost = self._settle_research_cost(job_id, response, op, source=source)
        tracking["settled_cost"] = settled_cost
        tracking["completion_settled"] = True
        return settled_cost

    def settle_completion_cost(
        self,
        job_id: str,
        response: Any,
        *,
        source: str,
    ) -> float:
        """Canonically settle a completed provider response without releasing it."""
        if getattr(response, "status", None) != "completed":
            raise ValueError(f"Job {job_id} is not completed")
        with self._emitter.operation("research_cost_settlement", attributes={"job_id": job_id}) as op:
            return self._settle_completion_with_operation(job_id, response, op, source=source)

    def _enhance_prompt(self, prompt: str, has_documents: bool) -> str:
        """Enhance prompt with citation instructions."""
        prefix = "Use ONLY the attached document(s) as source material. " if has_documents else ""

        citation_instruction = (
            "Do NOT include inline citations, links, footnotes, bracketed numbers, "
            "or parenthetical sources in the body text. "
        )

        return f"{prefix}{citation_instruction}\n\n{prompt}"

    def _build_tools(
        self,
        vector_store_id: str | None = None,
        enable_web_search: bool = True,
        enable_code_interpreter: bool = False,
    ) -> list[ToolConfig]:
        """Build tools configuration based on requirements."""
        tools = []

        # Add file search if documents provided
        if vector_store_id:
            tools.append(ToolConfig(type="file_search", vector_store_ids=[vector_store_id]))

        # Add web search
        if enable_web_search:
            tools.append(ToolConfig(type="web_search_preview"))

        # Add code interpreter
        if enable_code_interpreter:
            tools.append(ToolConfig(type="code_interpreter", container={"type": "auto", "memory_limit": "1g"}))

        return tools

    async def process_completion(
        self,
        job_id: str,
        append_references: bool = False,
        output_formats: list[str] | None = None,
    ) -> None:
        """
        Process completed research job.

        Args:
            job_id: The job identifier
            append_references: Whether to append extracted references
            output_formats: List of formats to generate (default: all)

        Raises:
            Exception: If processing fails
        """
        # Start observability span for completion processing
        with self._emitter.operation(
            "research_completion", attributes={"job_id": job_id, "append_references": append_references}
        ) as op:
            # Get job results from provider
            op.add_event("fetch_status_start")
            response = await self.provider.get_status(job_id)
            op.set_attribute("job_status", response.status)

            if response.status != "completed":
                op.add_event("job_not_completed", {"status": response.status})
                raise ValueError(f"Job {job_id} is not completed (status: {response.status})")

            op.add_event("fetch_status_complete", {"status": response.status})
            cost_record = self._cost_tracking.get(job_id) or {}
            tracker_job_id = str(cost_record.get("internal_job_id") or job_id)
            self._settle_completion_with_operation(
                job_id,
                response,
                op,
                source="research_orchestrator.process_completion",
            )

            # Extract text from response
            raw_text = self.report_generator.extract_text_from_response(response)

            if not raw_text:
                op.add_event("no_content_found")
                raise ValueError(f"No content found in completed job {job_id}")

            # Track content size
            op.set_attribute("raw_text_length", len(raw_text))

            # Extract findings for temporal tracking (6.4)
            tracker = self._temporal_trackers.get(tracker_job_id) or self._temporal_trackers.get(job_id)
            if self._enable_temporal and tracker is not None:
                structured = self._context_chainer.structure_phase_output(
                    raw_output=raw_text,
                    phase=1,  # Single-phase research
                    tracker=tracker,
                )
                op.add_event(
                    "temporal_findings_extracted",
                    {
                        "finding_count": len(structured.key_findings),
                        "entity_count": len(structured.entities),
                        "open_questions": len(structured.open_questions),
                    },
                )
                self._emitter.set_temporal_tracker(tracker, job_id=tracker_job_id)

            # Extract metadata for title generation
            title = response.metadata.get("report_title", "Research Report") if response.metadata else "Research Report"
            op.set_attribute("report_title", title)

            # Optionally append references
            if append_references:
                references = ReportConverter.extract_references(raw_text)
                if references:
                    raw_text += "\n\n## References\n" + "\n".join(f"- {url}" for url in references)
                    op.add_event("references_appended", {"count": len(references)})

            # Generate all report formats
            op.add_event("report_generation_start", {"formats": output_formats or ["all"]})
            reports = await self.report_generator.generate_reports(
                text=raw_text,
                title=title,
                formats=output_formats,
            )
            op.add_event("report_generation_complete", {"formats_generated": list(reports.keys())})

            # Save reports to storage
            saved_formats = []
            for format_name, content in reports.items():
                content_type = self.storage.get_content_type(f"report.{format_name}")
                await self.storage.save_report(
                    job_id=job_id,
                    filename=f"report.{format_name}",
                    content=content,
                    content_type=content_type,
                    metadata={"title": title, "status": "completed"},
                )
                saved_formats.append(format_name)

            op.add_event("reports_saved", {"formats": saved_formats})
            op.set_attribute("formats_saved", saved_formats)

            await self.release_terminal_job(job_id)

    async def _cleanup_vector_store(self, job_id: str) -> None:
        """Clean up vector store for a job."""
        vector_store_id = self.active_vector_stores.pop(job_id, None)
        if vector_store_id:
            try:
                await self.provider.delete_vector_store(vector_store_id)
            except Exception as e:
                # Provider cleanup may fail for many reasons (network, auth, already
                # deleted, etc.); log and continue -- this is fire-and-forget.
                logger.error(
                    "ORPHANED vector store %s for job %s - manual cleanup required: %s", vector_store_id, job_id, e
                )

    async def release_terminal_job(self, job_id: str) -> None:
        """Release resources only after a caller durably records terminal state."""
        tracking = self._cost_tracking.get(job_id)
        if tracking is None:
            raise RuntimeError(f"Lifecycle state is unavailable for job {job_id}")
        if tracking.get("completion_settled") is not True and tracking.get("cancellation_settled") is not True:
            raise RuntimeError(f"Canonical cost settlement is incomplete for job {job_id}")
        internal_job_id = tracking.get("internal_job_id")
        if not isinstance(internal_job_id, str) or not internal_job_id:
            internal_job_id = str(getattr(tracking.get("reservation"), "job_id", job_id))
        await self._cleanup_vector_store(internal_job_id)
        self._temporal_trackers.pop(internal_job_id, None)
        try:
            self._emitter.clear_temporal_tracker(internal_job_id)
        except AttributeError:
            pass
        self._cost_tracking.pop(job_id, None)

    async def cancel_job(self, job_id: str, *, retain_tracking: bool = False) -> bool:
        """
        Cancel a running job.

        Args:
            job_id: The job identifier

        Returns:
            True if cancellation was successful
        """
        with self._emitter.operation("research_cancel", attributes={"job_id": job_id}) as op:
            tracking = self._cost_tracking.get(job_id)
            if tracking is None:
                raise RuntimeError(f"Cancellation accounting state is unavailable for job {job_id}")

            cancellation_confirmed = bool(tracking.get("cancellation_confirmed", False))
            success = cancellation_confirmed or await self.provider.cancel_job(job_id)
            op.set_attribute("cancel_success", success)

            if success:
                op.add_event("job_cancelled")
                tracking["cancellation_confirmed"] = True
                from ..experts.research_cost_gate import ResearchCostReservation, settle_research_cost

                reservation = tracking.get("reservation")
                if not isinstance(reservation, ResearchCostReservation):
                    raise RuntimeError(f"Cancellation reservation is invalid for job {job_id}")
                settle_research_cost(
                    reservation,
                    actual_cost=None,
                    request_id=job_id,
                    source="research_orchestrator.cancel_job",
                )
                tracking["cancellation_settled"] = True
                if not retain_tracking:
                    await self.release_terminal_job(job_id)
            else:
                op.add_event("cancel_failed")

            return success

    async def get_job_status(self, job_id: str) -> Any:
        """
        Get current job status.

        Args:
            job_id: The job identifier

        Returns:
            ResearchResponse with current status
        """
        return await self.provider.get_status(job_id)

    @property
    def trace(self) -> MetadataEmitter:
        """Get the MetadataEmitter for accessing trace data.

        Returns:
            MetadataEmitter instance with all recorded spans
        """
        return self._emitter

    def get_trace_summary(self) -> dict[str, Any]:
        """Get a summary of traced operations.

        Returns:
            Dictionary with trace summary including:
            - trace_id: Unique trace identifier
            - total_cost: Sum of costs across all operations
            - cost_breakdown: Cost by operation type
            - timeline: List of operations in order
        """
        return {
            "trace_id": self._emitter.trace_context.trace_id,
            "total_cost": self._emitter.get_total_cost(),
            "cost_breakdown": self._emitter.get_cost_breakdown(),
            "timeline": self._emitter.get_timeline(),
        }

    def save_trace(self, path: Path) -> None:
        """Save the trace to a JSON file.

        Args:
            path: Path to save the trace
        """
        self._emitter.save_trace(path)

    def get_temporal_tracker(self, job_id: str) -> TemporalKnowledgeTracker | None:
        """Get the temporal tracker for a specific job.

        Args:
            job_id: Job identifier

        Returns:
            TemporalKnowledgeTracker or None if not found/disabled
        """
        return self._temporal_trackers.get(job_id)

    def record_finding(
        self,
        job_id: str,
        text: str,
        phase: int = 1,
        confidence: float = 0.5,
        source: str | None = None,
        finding_type: FindingType = FindingType.FACT,
    ) -> None:
        """Record a finding for temporal tracking.

        Args:
            job_id: Job identifier
            text: Finding text
            phase: Phase number (default 1)
            confidence: Confidence score (0-1)
            source: Source URL or reference
            finding_type: Type of finding
        """
        if job_id in self._temporal_trackers:
            self._temporal_trackers[job_id].record_finding(
                text=text,
                phase=phase,
                confidence=confidence,
                source=source,
                finding_type=finding_type,
            )

    def build_phase_context(
        self,
        job_id: str,
        current_phase: int,
        max_tokens: int | None = None,
        focus_query: str | None = None,
    ) -> str:
        """Build structured context from prior phases for context chaining.

        Args:
            job_id: Job identifier
            current_phase: Current phase number
            max_tokens: Maximum tokens for context
            focus_query: Optional query to focus context on

        Returns:
            Formatted context string for the next phase
        """
        tracker = self._temporal_trackers.get(job_id)
        if not tracker:
            return ""

        # Get findings organized by phase
        prior_phases = []
        for phase_num in range(1, current_phase):
            phase_findings = tracker.get_timeline(phase=phase_num)
            if phase_findings:
                from ..services.context_chainer import ExtractedFinding, StructuredPhaseOutput

                # Convert temporal findings to structured output
                key_findings = [
                    ExtractedFinding(
                        text=f.text,
                        confidence=f.confidence,
                        finding_type=f.finding_type,
                        source=f.source,
                        importance=f.confidence,  # Use confidence as proxy for importance
                    )
                    for f in phase_findings
                ]

                structured = StructuredPhaseOutput(
                    phase=phase_num,
                    key_findings=key_findings,
                    summary=f"Phase {phase_num} findings",
                    entities=[],  # Could extract from metadata
                    open_questions=[],
                    contrast_markers=[],
                    confidence_avg=sum(f.confidence for f in phase_findings) / len(phase_findings)
                    if phase_findings
                    else 0.5,
                )
                prior_phases.append(structured)

        if not prior_phases:
            return ""

        return self._context_chainer.build_structured_context(
            prior_phases=prior_phases,
            current_phase=current_phase,
            max_tokens=max_tokens,
            focus_query=focus_query,
        )
