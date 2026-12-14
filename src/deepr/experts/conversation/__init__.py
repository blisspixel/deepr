"""Protocol-neutral durable expert conversations.

Package map:

- ``models``: validated requests, results, ids, hashes, and typed errors.
- ``context``: deterministic bounded context assembly.
- ``database`` and ``schema``: SQLite connection, transaction, and migration lifecycle.
- ``reservations``: append-before-dispatch admission, replay, and resume.
- ``store`` and ``transitions``: event, projection, content, idempotency,
  recovery, and post-execution lease state.
- ``service``: injected-executor orchestration with no protocol assumptions.
- ``snapshots``: bounded immutable packets compiled from canonical expert state.
- ``local_executor``: verified local Ollama turns with no tools or fallback.
- ``takes``: durable proposed-then-admitted research takes with idempotent return
  posts and explicit snapshot-fork lineage (#386).
- ``compaction``: deterministic 9-section structured episode compaction card.
"""

from deepr.experts.conversation.compaction import EpisodeCompactionCard, build_episode_compaction_card
from deepr.experts.conversation.local_executor import LocalOllamaConversationExecutor
from deepr.experts.conversation.models import (
    BackendSelection,
    ConversationBounds,
    ConversationContinueRequest,
    ConversationOperationResult,
    ConversationResumeRequest,
    ConversationStartRequest,
    ConversationState,
    ExpertSnapshotInput,
    TurnExecutionResult,
    TurnState,
    TurnUsage,
)
from deepr.experts.conversation.service import ExpertConversationService, ExpertConversationTurnExecutor
from deepr.experts.conversation.store import ExpertConversationStore
from deepr.experts.conversation.takes import (
    ConversationTakeManager,
    ConversationTakeRecord,
    ResearchProposal,
    ReturnPostRecord,
    SnapshotForkRecord,
    TakeJobReceipt,
    TakeReturnSummary,
    TakeState,
)

__all__ = [
    "BackendSelection",
    "ConversationBounds",
    "ConversationContinueRequest",
    "ConversationOperationResult",
    "ConversationResumeRequest",
    "ConversationStartRequest",
    "ConversationState",
    "ConversationTakeManager",
    "ConversationTakeRecord",
    "EpisodeCompactionCard",
    "ExpertConversationService",
    "ExpertConversationStore",
    "ExpertConversationTurnExecutor",
    "ExpertSnapshotInput",
    "LocalOllamaConversationExecutor",
    "ResearchProposal",
    "ReturnPostRecord",
    "SnapshotForkRecord",
    "TakeJobReceipt",
    "TakeReturnSummary",
    "TakeState",
    "TurnExecutionResult",
    "TurnState",
    "TurnUsage",
    "build_episode_compaction_card",
]
