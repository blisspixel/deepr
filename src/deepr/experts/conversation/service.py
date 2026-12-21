"""Protocol-neutral orchestration for durable expert conversations."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from dataclasses import replace
from typing import Protocol

from deepr.experts.conversation.branching import ConversationBranchManager, ConversationBranchRecord
from deepr.experts.conversation.compaction import EpisodeCompactionCard, build_episode_compaction_card
from deepr.experts.conversation.models import (
    ConversationContinueRequest,
    ConversationError,
    ConversationExecutionContext,
    ConversationOperationResult,
    ConversationResumeRequest,
    ConversationStartRequest,
    ErrorCode,
    TurnExecutionResult,
    TurnLease,
    TurnState,
    TurnUsage,
)
from deepr.experts.conversation.steering import ConversationSteeringQueue, QueuedConversationMessage
from deepr.experts.conversation.store import ExpertConversationStore
from deepr.experts.conversation.takes import (
    ConversationTakeManager,
    ConversationTakeRecord,
    ResearchProposal,
    ReturnPostRecord,
)
from deepr.experts.conversation.tree import (
    DEFAULT_BRANCH_HANDOFF_BYTES,
    build_branch_handoff_summary,
    build_conversation_tree,
)


class ExpertConversationTurnExecutor(Protocol):
    """One injected bounded turn executor.

    Implementations may call the existing one-shot consult transaction, but the
    Stage 1 core tests use fakes and never construct a model provider.
    """

    async def execute(self, context: ConversationExecutionContext) -> TurnExecutionResult:
        """Execute one already-reserved attempt."""
        ...


class ExpertConversationService:
    """Serialize durable state around an injected executor factory."""

    def __init__(
        self,
        store: ExpertConversationStore,
        executor_factory: Callable[[], ExpertConversationTurnExecutor],
    ) -> None:
        self.store = store
        self._executor_factory = executor_factory
        self._takes_manager: ConversationTakeManager | None = None
        self._branch_manager: ConversationBranchManager | None = None
        self._steering_queue: ConversationSteeringQueue | None = None

    @property
    def _takes(self) -> ConversationTakeManager:
        if self._takes_manager is None:
            self._takes_manager = ConversationTakeManager(self.store)
        return self._takes_manager

    @property
    def _branches(self) -> ConversationBranchManager:
        if self._branch_manager is None:
            self._branch_manager = ConversationBranchManager(self.store)
        return self._branch_manager

    @property
    def _queue(self) -> ConversationSteeringQueue:
        if self._steering_queue is None:
            self._steering_queue = ConversationSteeringQueue(self.store)
        return self._steering_queue

    async def start(self, request: ConversationStartRequest) -> ConversationOperationResult:
        lease = await asyncio.to_thread(self.store.reserve_start, request)
        return await self._dispatch(request.owner_id, lease)

    async def continue_conversation(self, request: ConversationContinueRequest) -> ConversationOperationResult:
        lease = await asyncio.to_thread(self.store.reserve_continue, request)
        return await self._dispatch(request.owner_id, lease)

    async def resume(self, request: ConversationResumeRequest) -> ConversationOperationResult:
        lease = await asyncio.to_thread(self.store.reserve_resume, request)
        return await self._dispatch(request.owner_id, lease)

    async def get(
        self,
        *,
        owner_id: str,
        conversation_id: str,
        turn_id: str | None = None,
    ) -> ConversationOperationResult:
        return await asyncio.to_thread(
            self.store.get,
            owner_id=owner_id,
            conversation_id=conversation_id,
            turn_id=turn_id,
        )

    async def close(
        self,
        *,
        owner_id: str,
        conversation_id: str,
        expected_version: int,
    ) -> ConversationOperationResult:
        return await asyncio.to_thread(
            self.store.close_conversation,
            owner_id=owner_id,
            conversation_id=conversation_id,
            expected_version=expected_version,
        )

    async def delete_content(
        self,
        *,
        owner_id: str,
        conversation_id: str,
        expected_version: int,
    ) -> ConversationOperationResult:
        return await asyncio.to_thread(
            self.store.delete_content,
            owner_id=owner_id,
            conversation_id=conversation_id,
            expected_version=expected_version,
        )

    async def recover(self) -> int:
        return await asyncio.to_thread(self.store.recover_expired_leases)

    async def expire_due(self) -> int:
        return await asyncio.to_thread(self.store.expire_due)

    async def compact_episode(
        self,
        *,
        owner_id: str,
        conversation_id: str,
        max_bytes: int | None = None,
    ) -> EpisodeCompactionCard:
        """Build a read-only 9-section structured episode compaction card."""

        def _build() -> EpisodeCompactionCard:
            inputs = self.store.load_compaction_inputs(owner_id=owner_id, conversation_id=conversation_id)
            takes = self._takes.list_takes(owner_id=owner_id, conversation_id=conversation_id)
            posts = self._takes.list_return_posts(owner_id=owner_id, conversation_id=conversation_id)
            budget = int(max_bytes) if max_bytes is not None else int(inputs["max_context_bytes"])
            return build_episode_compaction_card(
                conversation_id=conversation_id,
                snapshot=inputs["snapshot"],
                decision_brief=inputs["decision_brief"],
                turns=inputs["turns"],
                takes=takes,
                return_posts=posts,
                max_bytes=budget,
            )

        return await asyncio.to_thread(_build)

    async def propose_take(
        self,
        *,
        owner_id: str,
        conversation_id: str,
        source_turn_id: str,
        proposal: ResearchProposal,
    ) -> ConversationTakeRecord:
        """Record a conversation-proposed research take without dispatching any job."""
        return await asyncio.to_thread(
            self._takes.propose_take,
            owner_id=owner_id,
            conversation_id=conversation_id,
            source_turn_id=source_turn_id,
            proposal=proposal,
        )

    async def list_takes(
        self,
        *,
        owner_id: str,
        conversation_id: str,
    ) -> tuple[list[ConversationTakeRecord], list[ReturnPostRecord]]:
        """List durable takes and return posts for an owned conversation."""

        def _list() -> tuple[list[ConversationTakeRecord], list[ReturnPostRecord]]:
            return (
                self._takes.list_takes(owner_id=owner_id, conversation_id=conversation_id),
                self._takes.list_return_posts(owner_id=owner_id, conversation_id=conversation_id),
            )

        return await asyncio.to_thread(_list)

    async def decline_take(
        self,
        *,
        owner_id: str,
        conversation_id: str,
        take_id: str,
        reason: str = "host_declined",
    ) -> ConversationTakeRecord:
        """Decline a proposed take owned by the caller's conversation."""

        def _decline() -> ConversationTakeRecord:
            take = self._takes.get_take(owner_id=owner_id, take_id=take_id)
            if take.conversation_id != conversation_id:
                raise ConversationError(ErrorCode.NOT_FOUND, "Conversation take not found.")
            return self._takes.decline_take(owner_id=owner_id, take_id=take_id, reason=reason)

        return await asyncio.to_thread(_decline)

    async def fork_conversation(
        self,
        *,
        owner_id: str,
        parent_conversation_id: str,
        at_turn_ordinal: int | None = None,
        decision_brief: str | None = None,
        reason: str = "",
        idempotency_key: str | None = None,
    ) -> ConversationBranchRecord:
        """Fork an owned conversation into a new branch preserving immutable lineage ($0)."""
        return await asyncio.to_thread(
            self._branches.fork_conversation,
            owner_id=owner_id,
            parent_conversation_id=parent_conversation_id,
            at_turn_ordinal=at_turn_ordinal,
            decision_brief=decision_brief,
            reason=reason,
            idempotency_key=idempotency_key,
        )

    async def list_branches(
        self,
        *,
        owner_id: str,
        conversation_id: str,
    ) -> dict[str, object]:
        """List immutable parent/child branch lineage for an owned conversation ($0)."""
        return await asyncio.to_thread(
            self._branches.list_branches,
            owner_id=owner_id,
            conversation_id=conversation_id,
        )

    async def get_tree(
        self,
        *,
        owner_id: str,
        conversation_id: str,
    ) -> dict[str, object]:
        """Inspect the owned parent/child branch and turn tree ($0)."""
        return await asyncio.to_thread(
            build_conversation_tree,
            self.store,
            owner_id=owner_id,
            conversation_id=conversation_id,
        )

    async def branch_handoff(
        self,
        *,
        owner_id: str,
        conversation_id: str,
        at_turn_ordinal: int | None = None,
        max_bytes: int = DEFAULT_BRANCH_HANDOFF_BYTES,
    ) -> dict[str, object]:
        """Build a revision-pinned handoff summary for branching ($0)."""
        return await asyncio.to_thread(
            build_branch_handoff_summary,
            self.store,
            owner_id=owner_id,
            conversation_id=conversation_id,
            at_turn_ordinal=at_turn_ordinal,
            max_bytes=max_bytes,
        )

    async def queue_message(
        self,
        *,
        owner_id: str,
        conversation_id: str,
        message: str,
        kind: str = "follow_up",
        idempotency_key: str,
    ) -> QueuedConversationMessage:
        """Persist a steer or follow_up message onto the durable conversation queue ($0)."""
        return await asyncio.to_thread(
            self._queue.enqueue,
            owner_id=owner_id,
            conversation_id=conversation_id,
            message=message,
            kind=kind,
            idempotency_key=idempotency_key,
        )

    async def list_queued_messages(
        self,
        *,
        owner_id: str,
        conversation_id: str,
        include_terminal: bool = False,
    ) -> list[QueuedConversationMessage]:
        """List queued steer and follow_up messages in dispatch order ($0)."""
        return await asyncio.to_thread(
            self._queue.list_queue,
            owner_id=owner_id,
            conversation_id=conversation_id,
            include_terminal=include_terminal,
        )

    async def cancel_queued_message(
        self,
        *,
        owner_id: str,
        conversation_id: str,
        item_id: str,
    ) -> QueuedConversationMessage:
        """Cancel one pending queued message ($0)."""
        return await asyncio.to_thread(
            self._queue.cancel,
            owner_id=owner_id,
            conversation_id=conversation_id,
            item_id=item_id,
        )

    async def continue_next_queued(
        self,
        *,
        owner_id: str,
        conversation_id: str,
        expected_version: int,
        idempotency_key: str,
        input_request_id: str | None = None,
    ) -> tuple[QueuedConversationMessage | None, ConversationOperationResult | None]:
        """Dispatch the highest-priority pending queued message without losing it on failure."""
        claimed = await asyncio.to_thread(
            self._queue.claim_next,
            owner_id=owner_id,
            conversation_id=conversation_id,
        )
        if claimed is None:
            return None, None
        try:
            operation = await self.continue_conversation(
                ConversationContinueRequest(
                    owner_id=owner_id,
                    conversation_id=conversation_id,
                    expected_version=expected_version,
                    idempotency_key=idempotency_key,
                    message=claimed.message,
                    input_request_id=input_request_id,
                )
            )
        except BaseException:
            await asyncio.to_thread(
                self._queue.release_claim,
                owner_id=owner_id,
                conversation_id=conversation_id,
                item_id=claimed.item_id,
            )
            raise
        turn_id = (
            str(operation.turn["turn_id"]) if isinstance(operation.turn, dict) and "turn_id" in operation.turn else None
        )
        completed = await asyncio.to_thread(
            self._queue.mark_completed,
            owner_id=owner_id,
            conversation_id=conversation_id,
            item_id=claimed.item_id,
            dispatched_turn_id=turn_id,
        )
        return completed, operation

    async def _dispatch(self, owner_id: str, lease: TurnLease) -> ConversationOperationResult:
        if not lease.dispatch_required:
            return await asyncio.to_thread(
                self.store.get,
                owner_id=owner_id,
                conversation_id=lease.conversation_id,
                turn_id=lease.turn_id,
                replayed=True,
            )
        context = lease.execution_context
        if context is None:
            raise ConversationError(ErrorCode.STORAGE_FAILED, "Reserved turn is missing its execution context.")

        remaining_ms = max(1, int(context.remaining["elapsed_ms"]))
        started = time.monotonic()
        executor_invoked = False
        try:
            async with asyncio.timeout(remaining_ms / 1000):
                executor = await asyncio.to_thread(self._executor_factory)
                executor_invoked = True
                result = await executor.execute(context)
                if not isinstance(result, TurnExecutionResult):
                    raise TypeError("executor returned an invalid result")
                if result.artifact is not None and not set(result.artifact["experts_consulted"]).issubset(
                    context.expert_names
                ):
                    raise ValueError("executor referenced an unpinned expert")
        except asyncio.CancelledError:
            usage = _failure_usage(started, remaining_ms=remaining_ms, model_call_ambiguous=executor_invoked)
            await _finish_durable_call(self.store.record_executor_failure, lease, cancelled=True, usage=usage)
            raise
        except TimeoutError:
            usage = TurnUsage(model_calls=int(executor_invoked), elapsed_ms=remaining_ms)
            return await asyncio.to_thread(
                self.store.finalize_turn,
                lease,
                TurnExecutionResult(
                    state=TurnState.BUDGET_EXHAUSTED,
                    stop_reason=TurnState.BUDGET_EXHAUSTED.value,
                    retryable=False,
                    usage=usage,
                ),
            )
        except Exception:
            # Raw backend exception text is intentionally not copied into the
            # public error, audit event, or durable turn artifact.
            usage = _failure_usage(started, remaining_ms=remaining_ms, model_call_ambiguous=executor_invoked)
            return await asyncio.to_thread(self.store.record_executor_failure, lease, usage=usage)

        elapsed_ms = max(0, int((time.monotonic() - started) * 1000))
        if elapsed_ms >= remaining_ms:
            result = TurnExecutionResult(
                state=TurnState.BUDGET_EXHAUSTED,
                stop_reason=TurnState.BUDGET_EXHAUSTED.value,
                retryable=False,
                usage=replace(result.usage, elapsed_ms=max(result.usage.elapsed_ms, remaining_ms)),
                consult_trace_id=result.consult_trace_id,
                consult_lifecycle_trace_id=result.consult_lifecycle_trace_id,
            )
        measured_ms = min(remaining_ms, elapsed_ms)
        # A waiting-capacity turn performed no work, and the durable verifier
        # requires exactly zero usage for that state. Stamping scheduling
        # latency here would misclassify it as a verifier failure, which is
        # non-retryable and permanently strands an otherwise resumable
        # conversation.
        if measured_ms > result.usage.elapsed_ms and result.state is not TurnState.WAITING_CAPACITY:
            result = replace(result, usage=replace(result.usage, elapsed_ms=measured_ms))
        return await asyncio.to_thread(self.store.finalize_turn, lease, result)


async def _finish_durable_call(function: Callable[..., object], *args: object, **kwargs: object) -> object:
    """Own a final durable write even when the parent task is cancelled."""
    task = asyncio.create_task(asyncio.to_thread(function, *args, **kwargs))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        await task
        raise


def _failure_usage(started: float, *, remaining_ms: int, model_call_ambiguous: bool) -> TurnUsage:
    measured_ms = min(remaining_ms, max(0, int((time.monotonic() - started) * 1000)))
    return TurnUsage(model_calls=int(model_call_ambiguous), elapsed_ms=measured_ms)
