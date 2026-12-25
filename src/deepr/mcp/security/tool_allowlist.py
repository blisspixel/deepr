"""Tool allowlist for MCP research modes.

Controls which tools are available in different research modes,
and which require user confirmation before execution.

Usage:
    from deepr.mcp.security.tool_allowlist import ToolAllowlist, ResearchMode

    allowlist = ToolAllowlist()

    # Check if a tool is allowed
    if allowlist.is_allowed("web_search", ResearchMode.STANDARD):
        # Tool can be used
        pass

    # Check if confirmation is required
    if allowlist.require_confirmation("file_write", ResearchMode.STANDARD):
        # Prompt user before executing
        pass
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

REMOTE_METERED_SPEND_METADATA_KEY = "remote_metered_spend"
SEAT_TOOL_NAMES = (
    "deepr_capabilities",
    "deepr_consult_experts",
    "deepr_explain_belief",
    "deepr_expert_handoff",
    "deepr_get_expert_info",
    "deepr_list_experts",
    "deepr_query_expert",
    "deepr_route_explain",
    "deepr_status",
    "deepr_tool_search",
    "deepr_what_changed",
)


class ResearchMode(Enum):
    """Research mode determines tool availability."""

    READ_ONLY = "read_only"  # Only read operations
    STANDARD = "standard"  # Normal research operations
    EXTENDED = "extended"  # Includes write operations with confirmation
    UNRESTRICTED = "unrestricted"  # All tools, no confirmation (use with caution)
    SEAT = "seat"  # Local consult for an external fleet seat or router


class ToolCategory(Enum):
    """Categories of tools by risk level."""

    READ = "read"  # Read-only operations (web search, file read)
    COMPUTE = "compute"  # Computation/analysis (no side effects)
    WRITE = "write"  # Write operations (file write, API calls)
    EXECUTE = "execute"  # Code/command execution
    SENSITIVE = "sensitive"  # Access to sensitive data


@dataclass
class ToolConfig:
    """Configuration for a tool."""

    name: str
    category: ToolCategory
    description: str = ""
    requires_confirmation_in: set[ResearchMode] = field(default_factory=set)
    blocked_in: set[ResearchMode] = field(default_factory=set)
    metadata: dict[str, Any] = field(default_factory=dict)


class ToolAllowlist:
    """Manages tool permissions per research mode.

    Provides centralized control over which tools can be used
    and which require user confirmation.

    Attributes:
        mode: Current research mode
    """

    # Default tool configurations
    DEFAULT_TOOLS: dict[str, ToolConfig] = {
        # Read tools
        "web_search": ToolConfig(
            name="web_search",
            category=ToolCategory.READ,
            description="Search the web for information",
        ),
        "web_fetch": ToolConfig(
            name="web_fetch",
            category=ToolCategory.READ,
            description="Fetch content from a URL",
        ),
        "file_read": ToolConfig(
            name="file_read",
            category=ToolCategory.READ,
            description="Read a file from the filesystem",
        ),
        "arxiv_search": ToolConfig(
            name="arxiv_search",
            category=ToolCategory.READ,
            description="Search arXiv for papers",
        ),
        "semantic_scholar": ToolConfig(
            name="semantic_scholar",
            category=ToolCategory.READ,
            description="Search Semantic Scholar",
        ),
        # Compute tools
        "summarize": ToolConfig(
            name="summarize",
            category=ToolCategory.COMPUTE,
            description="Summarize text content",
        ),
        "analyze": ToolConfig(
            name="analyze",
            category=ToolCategory.COMPUTE,
            description="Analyze data or text",
        ),
        "extract": ToolConfig(
            name="extract",
            category=ToolCategory.COMPUTE,
            description="Extract structured data",
        ),
        # Write tools
        "file_write": ToolConfig(
            name="file_write",
            category=ToolCategory.WRITE,
            description="Write content to a file",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "api_call": ToolConfig(
            name="api_call",
            category=ToolCategory.WRITE,
            description="Make an external API call",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        # Execute tools
        "code_execute": ToolConfig(
            name="code_execute",
            category=ToolCategory.EXECUTE,
            description="Execute code in a sandbox",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "shell_command": ToolConfig(
            name="shell_command",
            category=ToolCategory.EXECUTE,
            description="Execute a shell command",
            requires_confirmation_in={ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY, ResearchMode.STANDARD},
        ),
        # Sensitive tools
        "credential_access": ToolConfig(
            name="credential_access",
            category=ToolCategory.SENSITIVE,
            description="Access stored credentials",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        # ----------------------------------------------------------------
        # Deepr MCP tools - registered so allowlist decisions reflect the
        # actual exposed surface instead of treating every tool as
        # "unknown". Without these entries, deepr_research, the agentic
        # workflow, and expert manifest/gap data inherit the unknown-tool
        # fallback and confirmation requirements are not enforced
        # uniformly.
        # ----------------------------------------------------------------
        # Status / discovery (safe reads)
        "deepr_status": ToolConfig(name="deepr_status", category=ToolCategory.READ, description="Server status"),
        "deepr_capabilities": ToolConfig(
            name="deepr_capabilities", category=ToolCategory.READ, description="Capability map for a consuming agent"
        ),
        "deepr_tool_search": ToolConfig(
            name="deepr_tool_search", category=ToolCategory.READ, description="Search MCP tool registry"
        ),
        "deepr_check_status": ToolConfig(
            name="deepr_check_status", category=ToolCategory.READ, description="Check research job status"
        ),
        "deepr_get_result": ToolConfig(
            name="deepr_get_result", category=ToolCategory.READ, description="Fetch completed research result"
        ),
        "deepr_list_experts": ToolConfig(
            name="deepr_list_experts", category=ToolCategory.READ, description="List configured experts"
        ),
        "deepr_get_expert_info": ToolConfig(
            name="deepr_get_expert_info", category=ToolCategory.READ, description="Public expert summary"
        ),
        # Expert state - SENSITIVE: aggregates beliefs, claims, gaps,
        # decision records, and policy/budget metadata. Requires
        # confirmation outside read-only/unrestricted modes; blocked in
        # read-only mode.
        "deepr_expert_manifest": ToolConfig(
            name="deepr_expert_manifest",
            category=ToolCategory.SENSITIVE,
            description="Full expert state including beliefs, gaps, decisions, policies",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_expert_validate": ToolConfig(
            name="deepr_expert_validate",
            category=ToolCategory.SENSITIVE,
            description="Validate a claim through a production-frozen paid contract",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
            metadata={REMOTE_METERED_SPEND_METADATA_KEY: True},
        ),
        "deepr_rank_gaps": ToolConfig(
            name="deepr_rank_gaps",
            category=ToolCategory.SENSITIVE,
            description="Ranked knowledge gaps for an expert",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        # Read-only gap-to-instrument routing; surfaces gap topics, so SENSITIVE
        # like rank_gaps (not a plain READ).
        "deepr_route_gaps": ToolConfig(
            name="deepr_route_gaps",
            category=ToolCategory.SENSITIVE,
            description="Route an expert's gaps to the best fill instrument (read-only)",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        # Health-check audit - cost-$0 and read-only, but surfaces sample
        # belief/claim/gap content, so it is SENSITIVE like manifest/rank_gaps
        # (not a plain READ summary). Scheduled local self-maintenance via the
        # CLI is unaffected; only remote MCP calls are gated.
        "deepr_expert_health_check": ToolConfig(
            name="deepr_expert_health_check",
            category=ToolCategory.SENSITIVE,
            description="Read-only knowledge-state audit for an expert",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_expert_loop_status": ToolConfig(
            name="deepr_expert_loop_status",
            category=ToolCategory.SENSITIVE,
            description="Durable loop-run status and next actions for an expert",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_semantic_recall": ToolConfig(
            name="deepr_semantic_recall",
            category=ToolCategory.SENSITIVE,
            description="Read-only candidate belief recall for verifier routing",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_expert_handoff": ToolConfig(
            name="deepr_expert_handoff",
            category=ToolCategory.SENSITIVE,
            description="Versioned expert handoff payload for downstream agents",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_route_explain": ToolConfig(
            name="deepr_route_explain",
            category=ToolCategory.READ,
            description="Zero-cost route card for an external harness or classifier",
            blocked_in={ResearchMode.READ_ONLY},
        ),
        # Temporal perspective queries - cost-$0 and read-only, but they
        # surface belief content (claims, evidence, conflicts), so SENSITIVE
        # like health_check rather than plain READ.
        "deepr_what_changed": ToolConfig(
            name="deepr_what_changed",
            category=ToolCategory.SENSITIVE,
            description="Perspective delta since a timestamp (read-only)",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_contested": ToolConfig(
            name="deepr_contested",
            category=ToolCategory.SENSITIVE,
            description="Open contradiction pairs with both sides (read-only)",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_explain_belief": ToolConfig(
            name="deepr_explain_belief",
            category=ToolCategory.SENSITIVE,
            description="Why the expert believes something (read-only)",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_temporal_edges": ToolConfig(
            name="deepr_temporal_edges",
            category=ToolCategory.SENSITIVE,
            description="Temporal edge qualifiers filtered by valid or observed time (read-only)",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_lint_expert": ToolConfig(
            name="deepr_lint_expert",
            category=ToolCategory.SENSITIVE,
            description="Run deterministic $0 structural and provenance lint checks (read-only)",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_search_expert_conversations": ToolConfig(
            name="deepr_search_expert_conversations",
            category=ToolCategory.SENSITIVE,
            description="Find past turns in an expert's saved conversations ($0, read-only)",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_expert_history_pack": ToolConfig(
            name="deepr_expert_history_pack",
            category=ToolCategory.SENSITIVE,
            description="Build strict S2 point-in-time historical evidence packet (read-only)",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_expert_history_diff": ToolConfig(
            name="deepr_expert_history_diff",
            category=ToolCategory.SENSITIVE,
            description="Compare two strict S2 historical cutoffs from retained history (read-only)",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_list_expert_playbooks": ToolConfig(
            name="deepr_list_expert_playbooks",
            category=ToolCategory.SENSITIVE,
            description="List S3 review-gated non-executable procedural playbooks (read-only)",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_propose_expert_playbook": ToolConfig(
            name="deepr_propose_expert_playbook",
            category=ToolCategory.SENSITIVE,
            description="Stage a draft S3 non-executable procedural playbook ($0, operator review required)",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_export_expert_positions": ToolConfig(
            name="deepr_export_expert_positions",
            category=ToolCategory.SENSITIVE,
            description="Build a capped derived current-positions view from an expert's brief ($0, read-only)",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_check_expert_independence": ToolConfig(
            name="deepr_check_expert_independence",
            category=ToolCategory.SENSITIVE,
            description="Analyze cross-expert source origin independence and version skew ($0, read-only)",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_check_retraction_impact": ToolConfig(
            name="deepr_check_retraction_impact",
            category=ToolCategory.SENSITIVE,
            description="Compute ATMS source-retraction blast radius across beliefs and positions ($0, read-only)",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_expert_memory_status": ToolConfig(
            name="deepr_expert_memory_status",
            category=ToolCategory.SENSITIVE,
            description="Inspect draft evidence graph vs canonical temporal belief memory status ($0, read-only)",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_expert_discover": ToolConfig(
            name="deepr_expert_discover",
            category=ToolCategory.SENSITIVE,
            description="Discover existing specialists by declared field, scope, and evidence ($0, read-only)",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        # Reflect runs a small paid evaluation call and surfaces report content;
        # read-only (no mutation) but SENSITIVE like the other expert tools.
        "deepr_reflect": ToolConfig(
            name="deepr_reflect",
            category=ToolCategory.SENSITIVE,
            description="Self-evaluate a research report (quality gate, read-only)",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
            metadata={REMOTE_METERED_SPEND_METADATA_KEY: True},
        ),
        # Absorb MUTATES expert beliefs and runs a paid extraction call, so it
        # is WRITE: confirm in standard/extended, blocked in read-only.
        "deepr_expert_absorb": ToolConfig(
            name="deepr_expert_absorb",
            category=ToolCategory.WRITE,
            description="Promote a research report into expert beliefs (verification-gated, mutating)",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
            metadata={REMOTE_METERED_SPEND_METADATA_KEY: True},
        ),
        # Expert query: may return private knowledge. Sensitive.
        "deepr_query_expert": ToolConfig(
            name="deepr_query_expert",
            category=ToolCategory.SENSITIVE,
            description="Query an expert's private knowledge",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
            metadata={REMOTE_METERED_SPEND_METADATA_KEY: True},
        ),
        "deepr_consult_experts": ToolConfig(
            name="deepr_consult_experts",
            category=ToolCategory.SENSITIVE,
            description="Consult a team of experts and synthesize one calibrated answer",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
            metadata={REMOTE_METERED_SPEND_METADATA_KEY: True},
        ),
        "deepr_start_expert_conversation": ToolConfig(
            name="deepr_start_expert_conversation",
            category=ToolCategory.SENSITIVE,
            description="Start a local-only durable expert conversation",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_continue_expert_conversation": ToolConfig(
            name="deepr_continue_expert_conversation",
            category=ToolCategory.SENSITIVE,
            description="Continue a local-only durable expert conversation",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_get_expert_conversation": ToolConfig(
            name="deepr_get_expert_conversation",
            category=ToolCategory.SENSITIVE,
            description="Inspect an owned durable expert conversation",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_close_expert_conversation": ToolConfig(
            name="deepr_close_expert_conversation",
            category=ToolCategory.SENSITIVE,
            description="Close or purge an owned durable expert conversation",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_compact_expert_conversation": ToolConfig(
            name="deepr_compact_expert_conversation",
            category=ToolCategory.SENSITIVE,
            description="Build a read-only 9-section structured episode compaction card",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_propose_expert_take": ToolConfig(
            name="deepr_propose_expert_take",
            category=ToolCategory.SENSITIVE,
            description="Record a conversation-proposed research take without dispatching any job",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_list_expert_takes": ToolConfig(
            name="deepr_list_expert_takes",
            category=ToolCategory.SENSITIVE,
            description="List durable takes and return posts for an owned conversation (read-only)",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_decline_expert_take": ToolConfig(
            name="deepr_decline_expert_take",
            category=ToolCategory.SENSITIVE,
            description="Decline a proposed research take in an owned conversation",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_fork_expert_conversation": ToolConfig(
            name="deepr_fork_expert_conversation",
            category=ToolCategory.SENSITIVE,
            description="Fork an owned durable conversation at a completed turn prefix ($0)",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_expert_conversation_tree": ToolConfig(
            name="deepr_expert_conversation_tree",
            category=ToolCategory.SENSITIVE,
            description="Inspect parent/child branch and turn tree for an owned conversation ($0)",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_queue_conversation_message": ToolConfig(
            name="deepr_queue_conversation_message",
            category=ToolCategory.SENSITIVE,
            description="Enqueue a steer or follow_up message on an owned conversation ($0)",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_list_conversation_queue": ToolConfig(
            name="deepr_list_conversation_queue",
            category=ToolCategory.SENSITIVE,
            description="List queued steer and follow_up messages for an owned conversation ($0)",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        # Cost-incurring writes: paid provider calls and state changes.
        "deepr_research": ToolConfig(
            name="deepr_research",
            category=ToolCategory.WRITE,
            description="Submit a paid research job to a provider",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
            metadata={REMOTE_METERED_SPEND_METADATA_KEY: True},
        ),
        "deepr_agentic_research": ToolConfig(
            name="deepr_agentic_research",
            category=ToolCategory.WRITE,
            description="Autonomous multi-step research; $1-$5 per call",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
            metadata={REMOTE_METERED_SPEND_METADATA_KEY: True},
        ),
        "deepr_cancel_job": ToolConfig(
            name="deepr_cancel_job",
            category=ToolCategory.WRITE,
            description="Cancel a queued/running research job",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        # Task durability - read-only status surfaces. Listed explicitly
        # so the allowlist treats them as READ instead of unknown-tool;
        # otherwise confirmation enforcement breaks polling.
        "deepr_get_task_progress": ToolConfig(
            name="deepr_get_task_progress",
            category=ToolCategory.READ,
            description="Get progress of a recoverable task",
        ),
        "deepr_list_recoverable_tasks": ToolConfig(
            name="deepr_list_recoverable_tasks",
            category=ToolCategory.READ,
            description="List tasks that can be resumed",
        ),
        "deepr_resume_task": ToolConfig(
            name="deepr_resume_task",
            category=ToolCategory.WRITE,
            description="Resume a paused/interrupted task",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        "deepr_pause_task": ToolConfig(
            name="deepr_pause_task",
            category=ToolCategory.WRITE,
            description="Pause a running task",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
        # Skill management
        "deepr_list_skills": ToolConfig(
            name="deepr_list_skills",
            category=ToolCategory.READ,
            description="List installed skills for an expert",
        ),
        "deepr_install_skill": ToolConfig(
            name="deepr_install_skill",
            category=ToolCategory.WRITE,
            description="Install a skill for an expert (writes to expert state)",
            requires_confirmation_in={ResearchMode.STANDARD, ResearchMode.EXTENDED},
            blocked_in={ResearchMode.READ_ONLY},
        ),
    }

    # Category-level rules per mode
    CATEGORY_RULES: dict[ResearchMode, dict[ToolCategory, str]] = {
        ResearchMode.READ_ONLY: {
            ToolCategory.READ: "allow",
            ToolCategory.COMPUTE: "allow",
            ToolCategory.WRITE: "block",
            ToolCategory.EXECUTE: "block",
            ToolCategory.SENSITIVE: "block",
        },
        ResearchMode.STANDARD: {
            ToolCategory.READ: "allow",
            ToolCategory.COMPUTE: "allow",
            ToolCategory.WRITE: "confirm",
            ToolCategory.EXECUTE: "confirm",
            ToolCategory.SENSITIVE: "confirm",
        },
        ResearchMode.EXTENDED: {
            ToolCategory.READ: "allow",
            ToolCategory.COMPUTE: "allow",
            ToolCategory.WRITE: "confirm",
            ToolCategory.EXECUTE: "confirm",
            ToolCategory.SENSITIVE: "confirm",
        },
        ResearchMode.UNRESTRICTED: {
            ToolCategory.READ: "allow",
            ToolCategory.COMPUTE: "allow",
            ToolCategory.WRITE: "allow",
            ToolCategory.EXECUTE: "allow",
            ToolCategory.SENSITIVE: "allow",
        },
        ResearchMode.SEAT: {
            ToolCategory.READ: "block",
            ToolCategory.COMPUTE: "block",
            ToolCategory.WRITE: "block",
            ToolCategory.EXECUTE: "block",
            ToolCategory.SENSITIVE: "block",
        },
    }

    def __init__(
        self,
        mode: ResearchMode = ResearchMode.STANDARD,
        custom_tools: dict[str, ToolConfig] | None = None,
    ):
        """Initialize the allowlist.

        Args:
            mode: Research mode to use
            custom_tools: Additional tool configurations
        """
        self.mode = mode
        self._tools = dict(self.DEFAULT_TOOLS)

        if custom_tools:
            self._tools.update(custom_tools)

    def is_allowed(
        self,
        tool_name: str,
        mode: ResearchMode | None = None,
    ) -> bool:
        """Check if a tool is allowed in the given mode.

        Args:
            tool_name: Name of the tool
            mode: Research mode (uses instance mode if not provided)

        Returns:
            True if tool is allowed
        """
        mode = mode or self.mode
        if mode == ResearchMode.SEAT:
            return tool_name in SEAT_TOOL_NAMES
        tool_config = self._tools.get(tool_name)

        if not tool_config:
            # Unknown tool - block in read_only, allow in others
            return mode != ResearchMode.READ_ONLY

        # Check explicit block list
        if mode in tool_config.blocked_in:
            return False

        # Check category rules
        category_rules = self.CATEGORY_RULES.get(mode, {})
        rule = category_rules.get(tool_config.category, "allow")

        return rule != "block"

    def require_confirmation(
        self,
        tool_name: str,
        mode: ResearchMode | None = None,
    ) -> bool:
        """Check if a tool requires user confirmation.

        Args:
            tool_name: Name of the tool
            mode: Research mode (uses instance mode if not provided)

        Returns:
            True if confirmation is required
        """
        mode = mode or self.mode
        tool_config = self._tools.get(tool_name)

        # Unrestricted mode never requires confirmation
        if mode == ResearchMode.UNRESTRICTED:
            return False

        if not tool_config:
            # Unknown tool requires confirmation except in unrestricted
            return True

        # Check explicit confirmation list
        if mode in tool_config.requires_confirmation_in:
            return True

        # Check category rules
        category_rules = self.CATEGORY_RULES.get(mode, {})
        rule = category_rules.get(tool_config.category, "allow")

        return rule == "confirm"

    def get_tool_config(self, tool_name: str) -> ToolConfig | None:
        """Get configuration for a tool.

        Args:
            tool_name: Name of the tool

        Returns:
            ToolConfig or None if not found
        """
        return self._tools.get(tool_name)

    def register_tool(
        self,
        name: str,
        category: ToolCategory,
        description: str = "",
        requires_confirmation_in: set[ResearchMode] | None = None,
        blocked_in: set[ResearchMode] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> ToolConfig:
        """Register a new tool.

        Args:
            name: Tool name
            category: Tool category
            description: Tool description
            requires_confirmation_in: Modes requiring confirmation
            blocked_in: Modes where tool is blocked
            metadata: Extra deterministic policy metadata

        Returns:
            Created ToolConfig
        """
        config = ToolConfig(
            name=name,
            category=category,
            description=description,
            requires_confirmation_in=requires_confirmation_in or set(),
            blocked_in=blocked_in or set(),
            metadata=metadata or {},
        )
        self._tools[name] = config
        return config

    def unregister_tool(self, name: str) -> bool:
        """Unregister a tool.

        Args:
            name: Tool name

        Returns:
            True if tool was unregistered
        """
        if name in self._tools:
            del self._tools[name]
            return True
        return False

    def get_allowed_tools(
        self,
        mode: ResearchMode | None = None,
    ) -> list[str]:
        """Get list of allowed tools for a mode.

        Args:
            mode: Research mode (uses instance mode if not provided)

        Returns:
            List of allowed tool names
        """
        mode = mode or self.mode
        return [name for name in self._tools.keys() if self.is_allowed(name, mode)]

    def get_blocked_tools(
        self,
        mode: ResearchMode | None = None,
    ) -> list[str]:
        """Get list of blocked tools for a mode.

        Args:
            mode: Research mode (uses instance mode if not provided)

        Returns:
            List of blocked tool names
        """
        mode = mode or self.mode
        return [name for name in self._tools.keys() if not self.is_allowed(name, mode)]

    def get_tools_requiring_confirmation(
        self,
        mode: ResearchMode | None = None,
    ) -> list[str]:
        """Get list of tools requiring confirmation.

        Args:
            mode: Research mode (uses instance mode if not provided)

        Returns:
            List of tool names requiring confirmation
        """
        mode = mode or self.mode
        return [
            name for name in self._tools.keys() if self.is_allowed(name, mode) and self.require_confirmation(name, mode)
        ]

    def validate_tool_call(
        self,
        tool_name: str,
        mode: ResearchMode | None = None,
    ) -> dict[str, Any]:
        """Validate a tool call and return status.

        Args:
            tool_name: Name of the tool
            mode: Research mode (uses instance mode if not provided)

        Returns:
            Dict with 'allowed', 'requires_confirmation', 'reason' keys
        """
        mode = mode or self.mode
        allowed = self.is_allowed(tool_name, mode)
        requires_confirmation = self.require_confirmation(tool_name, mode) if allowed else False

        if not allowed:
            tool_config = self._tools.get(tool_name)
            if tool_config:
                reason = f"Tool '{tool_name}' (category: {tool_config.category.value}) is blocked in {mode.value} mode"
            else:
                reason = f"Unknown tool '{tool_name}' is blocked in {mode.value} mode"
        elif requires_confirmation:
            reason = f"Tool '{tool_name}' requires user confirmation in {mode.value} mode"
        else:
            reason = "Tool is allowed"

        return {
            "allowed": allowed,
            "requires_confirmation": requires_confirmation,
            "reason": reason,
            "mode": mode.value,
            "tool_name": tool_name,
        }

    def set_mode(self, mode: ResearchMode) -> None:
        """Change the research mode.

        Args:
            mode: New research mode
        """
        self.mode = mode

    def get_mode_info(self, mode: ResearchMode | None = None) -> dict[str, Any]:
        """Get information about a research mode.

        Args:
            mode: Research mode (uses instance mode if not provided)

        Returns:
            Dict with mode information
        """
        mode = mode or self.mode
        rules = self.CATEGORY_RULES.get(mode, {})

        return {
            "mode": mode.value,
            "allowed_tools": len(self.get_allowed_tools(mode)),
            "blocked_tools": len(self.get_blocked_tools(mode)),
            "requiring_confirmation": len(self.get_tools_requiring_confirmation(mode)),
            "category_rules": {cat.value: rule for cat, rule in rules.items()},
        }


# Convenience functions


def is_tool_allowed(tool_name: str, mode: str = "standard") -> bool:
    """Check if a tool is allowed in the given mode.

    Args:
        tool_name: Name of the tool
        mode: Research mode string

    Returns:
        True if tool is allowed
    """
    try:
        research_mode = ResearchMode(mode)
    except ValueError:
        research_mode = ResearchMode.STANDARD

    allowlist = ToolAllowlist(mode=research_mode)
    return allowlist.is_allowed(tool_name)


def get_allowed_tools(mode: str = "standard") -> list[str]:
    """Get list of allowed tools for a mode.

    Args:
        mode: Research mode string

    Returns:
        List of allowed tool names
    """
    try:
        research_mode = ResearchMode(mode)
    except ValueError:
        research_mode = ResearchMode.STANDARD

    allowlist = ToolAllowlist(mode=research_mode)
    return allowlist.get_allowed_tools()
