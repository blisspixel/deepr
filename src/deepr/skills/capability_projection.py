"""Deterministic capability-accuracy projection and drift auditor for Deepr skill packages."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from deepr import __version__ as DEEPR_VERSION
from deepr.backends.plan_quota.adapters import auto_routable_adapters
from deepr.mcp.host_profile import V1_READ_ONLY_TOOLS
from deepr.skills.contract import validate_agent_skill

PROJECTION_SCHEMA_VERSION = "deepr-skill-capability-projection-v1"
ALLOWED_SKILL_PROFILES = ("manual", "read_only")

_PLAN_DRIFT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r'backend\s*=\s*"plan"', re.IGNORECASE),
    re.compile(r'synthesis_backend\s*=\s*"plan"', re.IGNORECASE),
    re.compile(r"explicit\s+(?:eligible|non-metered)\s+plan\s+cli", re.IGNORECASE),
    re.compile(r"\blocal\s+or\s+(?:non-metered\s+|eligible\s+)?plan\b", re.IGNORECASE),
    re.compile(r"explicit\s+non-metered\s+plan-quota\s+variants\s+work", re.IGNORECASE),
    re.compile(r"prefer\s+`?synthesis_backend=\"local\"`?\s+or\s+`?\"plan\"`?", re.IGNORECASE),
)

_MCP_RESEARCH_DRIFT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bcall\s+`?deepr_research`?\s+once\b", re.IGNORECASE),
    re.compile(r"^#\s*/research\s+command\b.*\n+submit\s+one\s+bounded\s+research\s+job", re.IGNORECASE | re.DOTALL),
)

_COUNCIL_DRIFT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"api\s+council\s+synthesis\s+is\s+a\s+separate\s+bounded\s+surface", re.IGNORECASE),
)

_STALE_TOOL_COUNT_RE = re.compile(r"\bexposes\s+37\s+tools\b", re.IGNORECASE)

_READ_ONLY_MUTATION_DRIFT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"deepr\s+expert\s+(?:make|sync|absorb)\b", re.IGNORECASE),
    re.compile(r"deepr\s+budget\s+authorize\b", re.IGNORECASE),
    re.compile(r"deepr\s+research\s+.*--provider\s+openrouter", re.IGNORECASE),
)


@dataclass(frozen=True)
class SkillCapabilityProjection:
    """Read-only ($0) snapshot derived directly from Deepr's owning registries."""

    schema_version: str
    version: str
    read_only_tools: tuple[str, ...]
    eligible_plan_adapters: tuple[str, ...]
    local_backends: tuple[str, ...]
    mcp_metered_research_blocked: bool
    metered_council_blocked: bool
    attended_openrouter_cli_only: bool
    authority_tiers: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["read_only_tools"] = list(self.read_only_tools)
        payload["eligible_plan_adapters"] = list(self.eligible_plan_adapters)
        payload["local_backends"] = list(self.local_backends)
        payload["authority_tiers"] = list(self.authority_tiers)
        return payload


@dataclass(frozen=True)
class SkillCapabilityViolation:
    """One capability-drift or boundary violation inside a skill package."""

    code: str
    file: str
    detail: str


@dataclass(frozen=True)
class SkillCapabilityAuditResult:
    """Deterministic audit result against the live capability projection."""

    skill_root: Path
    profile: str
    projection: SkillCapabilityProjection
    violations: tuple[SkillCapabilityViolation, ...]

    @property
    def valid(self) -> bool:
        return not self.violations


def build_capability_projection() -> SkillCapabilityProjection:
    """Build the authoritative capability projection from code registries ($0)."""
    adapters = auto_routable_adapters()
    eligible_plans = tuple(sorted(adapter.backend_id for adapter in adapters))
    return SkillCapabilityProjection(
        schema_version=PROJECTION_SCHEMA_VERSION,
        version=DEEPR_VERSION,
        read_only_tools=tuple(sorted(V1_READ_ONLY_TOOLS)),
        eligible_plan_adapters=eligible_plans,
        local_backends=("ollama", "llama_cpp"),
        mcp_metered_research_blocked=True,
        metered_council_blocked=True,
        attended_openrouter_cli_only=True,
        authority_tiers=("install_use", "workspace_reads", "local_mutation", "budget_authorization"),
    )


def _strip_blocked_sections(markdown: str) -> str:
    """Exclude explicit execution-blocked bullet sections when checking positive claims."""
    lines: list[str] = []
    in_blocked = False
    for line in markdown.splitlines():
        lowered = line.strip().lower()
        if lowered.startswith(
            ("treat these as execution-blocked", "## gated surfaces", "do not advertise or retry", "## gated adapters")
        ):
            in_blocked = True
        elif line.startswith("#") or lowered.startswith(("## ", "do not work around")):
            in_blocked = False
        if not in_blocked:
            lines.append(line)
    return "\n".join(lines)


def _first_pattern_violation(
    patterns: tuple[re.Pattern[str], ...],
    text: str,
    *,
    code: str,
    rel_path: str,
    detail: str,
) -> list[SkillCapabilityViolation]:
    for pattern in patterns:
        if pattern.search(text):
            return [SkillCapabilityViolation(code=code, file=rel_path, detail=detail)]
    return []


def _scan_markdown_file(
    rel_path: str,
    text: str,
    *,
    profile: str,
    projection: SkillCapabilityProjection,
) -> list[SkillCapabilityViolation]:
    violations: list[SkillCapabilityViolation] = []
    active_text = _strip_blocked_sections(text)

    if not projection.eligible_plan_adapters:
        violations.extend(
            _first_pattern_violation(
                _PLAN_DRIFT_PATTERNS,
                active_text,
                code="plan_drift",
                rel_path=rel_path,
                detail="Advertises blocked plan capacity while eligible_plan_adapters is empty.",
            )
        )
    if projection.mcp_metered_research_blocked:
        violations.extend(
            _first_pattern_violation(
                _MCP_RESEARCH_DRIFT_PATTERNS,
                active_text,
                code="mcp_research_drift",
                rel_path=rel_path,
                detail="Presents blocked MCP deepr_research dispatch as an active execution workflow.",
            )
        )
    if projection.metered_council_blocked:
        violations.extend(
            _first_pattern_violation(
                _COUNCIL_DRIFT_PATTERNS,
                active_text,
                code="council_drift",
                rel_path=rel_path,
                detail="Describes metered API council synthesis as an active bounded surface.",
            )
        )
    if _STALE_TOOL_COUNT_RE.search(text):
        violations.append(
            SkillCapabilityViolation(
                code="stale_tool_count",
                file=rel_path,
                detail="Hardcodes stale 37-tool MCP count instead of registry-derived discovery.",
            )
        )
    if profile == "read_only":
        violations.extend(
            _first_pattern_violation(
                _READ_ONLY_MUTATION_DRIFT_PATTERNS,
                active_text,
                code="read_only_scope_drift",
                rel_path=rel_path,
                detail="Read-only bridge references write or budget authorization commands.",
            )
        )
    return violations


def _check_manual_tiers(skill_text: str) -> list[SkillCapabilityViolation]:
    lowered = " ".join(skill_text.split()).lower()
    checks = (
        ("missing_install_tier", "deepr doctor", "Manual skill must include install/diagnostic checks (deepr doctor)."),
        (
            "missing_workspace_reads_tier",
            "deepr_list_experts",
            "Manual skill must document selected workspace read tools cleanly.",
        ),
        (
            "missing_local_mutation_tier",
            "--local",
            "Manual skill must clearly isolate $0 local expert mutation (--local).",
        ),
        (
            "missing_budget_authorization_tier",
            "budget authorize openrouter",
            "Manual skill must document explicit openrouter budget authorization separately.",
        ),
        (
            "missing_non_enforcement_notice",
            "not runtime enforcement",
            "Manual skill must state that frontmatter/scope declarations aid review and are not runtime enforcement.",
        ),
    )
    return [
        SkillCapabilityViolation(code=code, file="SKILL.md", detail=detail)
        for code, needle, detail in checks
        if needle not in lowered
    ]


def validate_skill_capability_accuracy(
    skill_root: Path,
    *,
    profile: str,
    projection: SkillCapabilityProjection | None = None,
) -> SkillCapabilityAuditResult:
    """Validate one skill package directory against live capability truth ($0)."""
    if profile not in ALLOWED_SKILL_PROFILES:
        raise ValueError(f"Unsupported skill profile {profile!r}; expected one of {ALLOWED_SKILL_PROFILES}")
    resolved_proj = projection or build_capability_projection()
    violations: list[SkillCapabilityViolation] = []

    skill_md = skill_root / "SKILL.md"
    contract_result = validate_agent_skill(skill_md)
    for item in contract_result.violations:
        violations.append(SkillCapabilityViolation(code=item.code, file="SKILL.md", detail=item.detail))

    raw_metadata = contract_result.fields.get("metadata")
    metadata: dict[str, Any] = raw_metadata if isinstance(raw_metadata, dict) else {}
    if str(metadata.get("deepr-version") or "") != resolved_proj.version:
        violations.append(
            SkillCapabilityViolation(
                code="version_mismatch",
                file="SKILL.md",
                detail=f"Expected deepr-version={resolved_proj.version!r}, got {metadata.get('deepr-version')!r}.",
            )
        )

    if profile == "read_only":
        if str(metadata.get("deepr-capability-profile") or "") != "read-only":
            violations.append(
                SkillCapabilityViolation(
                    code="missing_read_only_profile",
                    file="SKILL.md",
                    detail="Read-only skill must declare metadata.deepr-capability-profile='read-only'.",
                )
            )
    else:
        if skill_md.is_file():
            violations.extend(_check_manual_tiers(skill_md.read_text(encoding="utf-8")))

    if skill_root.is_dir():
        for path in sorted(skill_root.rglob("*.md")):
            if path.is_symlink() or not path.is_file():
                continue
            rel = path.relative_to(skill_root).as_posix()
            text = path.read_text(encoding="utf-8")
            violations.extend(_scan_markdown_file(rel, text, profile=profile, projection=resolved_proj))

    return SkillCapabilityAuditResult(
        skill_root=skill_root,
        profile=profile,
        projection=resolved_proj,
        violations=tuple(violations),
    )


__all__ = [
    "ALLOWED_SKILL_PROFILES",
    "PROJECTION_SCHEMA_VERSION",
    "SkillCapabilityAuditResult",
    "SkillCapabilityProjection",
    "SkillCapabilityViolation",
    "build_capability_projection",
    "validate_skill_capability_accuracy",
]
