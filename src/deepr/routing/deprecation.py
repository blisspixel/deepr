"""Model deprecation registry and transparent auto-migration.

Detects deprecated model IDs, warns users, and routes to successors.
Prevents silent breakage when providers remove legacy endpoints.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DeprecationEntry:
    """A deprecated model and its migration target."""

    old_model: str
    new_model: str
    sunset_date: str = ""  # ISO date string, e.g. "2026-03-26"
    warning: str = ""
    auto_migrate: bool = True
    match_prefix: bool = True


# Canonical deprecation registry.
# Add entries here when providers announce model removal.
# OpenAI sunset dates below were checked against
# https://developers.openai.com/api/docs/deprecations on 2026-10-27.
# OpenAI entries describe the direct OpenAI API. Azure Foundry deployments
# follow their own retirement schedule (for example gpt-5 on 2027-02-09 and
# gpt-4o/gpt-4.1 on 2027-04-14); see the Azure model-retirement page and
# docs/design/model-lifecycle-2026-10-27.md. OpenAI entries keep
# auto_migrate=False so an explicit choice is never silently replaced by a
# differently priced model; automatic routing excludes them as candidates.
DEPRECATION_REGISTRY: dict[str, DeprecationEntry] = {
    "gpt-5": DeprecationEntry(
        old_model="gpt-5",
        new_model="gpt-6.2-sol",
        sunset_date="2026-12-11",
        warning=(
            "gpt-5 uses snapshot gpt-5-2025-08-07, which shuts down on 2026-12-11. "
            "Recommended successor: gpt-6.2-sol. Explicit selection is unchanged."
        ),
        auto_migrate=False,
        match_prefix=False,
    ),
    "gpt-5-mini": DeprecationEntry(
        old_model="gpt-5-mini",
        new_model="gpt-6.1-terra",
        sunset_date="2026-12-11",
        warning=(
            "gpt-5-mini uses snapshot gpt-5-mini-2025-08-07, which shuts down on 2026-12-11. "
            "Recommended successor: gpt-6.1-terra. Explicit selection is unchanged."
        ),
        auto_migrate=False,
        match_prefix=False,
    ),
    "gpt-5-nano": DeprecationEntry(
        old_model="gpt-5-nano",
        new_model="gpt-6-luna",
        sunset_date="2026-12-11",
        warning=(
            "gpt-5-nano uses snapshot gpt-5-nano-2025-08-07, which shuts down on 2026-12-11. "
            "Recommended successor: gpt-6-luna. Explicit selection is unchanged."
        ),
        auto_migrate=False,
        match_prefix=False,
    ),
    # OpenAI shut these down on 2026-07-23. The deprecations page names
    # gpt-5.6-sol as the substitute for both aliases and dated snapshots.
    # Dated ids match by prefix (o3-deep-research-2025-06-26, and the
    # o4-mini-deep-research snapshot, which is registered before o4-mini).
    "o3-deep-research": DeprecationEntry(
        old_model="o3-deep-research",
        new_model="gpt-6.2-sol",
        sunset_date="2026-07-23",
        warning=("o3-deep-research and o3-deep-research-2025-06-26 shut down on 2026-07-23. Successor: gpt-6.2-sol."),
    ),
    "o4-mini-deep-research": DeprecationEntry(
        old_model="o4-mini-deep-research",
        new_model="gpt-6.2-sol",
        sunset_date="2026-07-23",
        warning=(
            "o4-mini-deep-research and o4-mini-deep-research-2025-06-26 shut down on 2026-07-23. "
            "Successor: gpt-6.2-sol."
        ),
    ),
    # Shut down on 2026-10-23. Substitute named on the deprecations page:
    # gpt-5.6-terra. Prefix matching covers o4-mini-2025-04-16.
    "o4-mini": DeprecationEntry(
        old_model="o4-mini",
        new_model="gpt-6.1-terra",
        sunset_date="2026-10-23",
        warning="o4-mini and o4-mini-2025-04-16 shut down on 2026-10-23. Successor: gpt-6.1-terra.",
        auto_migrate=False,
    ),
    "gpt-4.1-nano": DeprecationEntry(
        old_model="gpt-4.1-nano",
        new_model="gpt-6-luna",
        sunset_date="2026-10-23",
        warning="gpt-4.1-nano shut down on 2026-10-23. Successor: gpt-6-luna.",
        auto_migrate=False,
    ),
    "o3": DeprecationEntry(
        old_model="o3",
        new_model="gpt-6.2-sol",
        sunset_date="2026-12-11",
        warning=(
            "o3 and o3-2025-04-16 shut down on 2026-12-11. Recommended successor: gpt-6.2-sol. "
            "Explicit selection is unchanged."
        ),
        auto_migrate=False,
        # Exact ids only, so o3-mini (shut down earlier) and any other o3-*
        # family member never inherit this date.
        match_prefix=False,
    ),
    "o3-mini": DeprecationEntry(
        old_model="o3-mini",
        new_model="gpt-6.1-terra",
        sunset_date="2026-10-23",
        warning="o3-mini shut down on 2026-10-23. Deepr successor: gpt-6.1-terra.",
        auto_migrate=False,
    ),
    # OpenAI announced on 2026-10-14 that the GPT-4o and GPT-4.1 families shut
    # down on 2027-01-14 and recommends gpt-6-luna. Deepr's live successor is
    # the current GPT-6 role id. Explicit selection is not rewritten.
    "gpt-4.1": DeprecationEntry(
        old_model="gpt-4.1",
        new_model="gpt-6.1-terra",
        sunset_date="2027-01-14",
        warning=("gpt-4.1 shuts down on 2027-01-14. Deepr successor: gpt-6.1-terra. Explicit selection is unchanged."),
        auto_migrate=False,
    ),
    "gpt-4.1-mini": DeprecationEntry(
        old_model="gpt-4.1-mini",
        new_model="gpt-6-luna",
        sunset_date="2027-01-14",
        warning=(
            "gpt-4.1-mini shuts down on 2027-01-14. Deepr successor: gpt-6-luna. Explicit selection is unchanged."
        ),
        auto_migrate=False,
    ),
    # Grok retirement wave (May 15, 2026)
    "grok-4-1-fast-reasoning": DeprecationEntry(
        old_model="grok-4-1-fast-reasoning",
        new_model="xai/grok-4-3",
        sunset_date="2026-05-15",
        warning="Grok 4.1 Fast Reasoning retires May 15, 2026. Successor: Grok 4.3.",
        auto_migrate=True,
    ),
    "grok-4-1-fast-non-reasoning": DeprecationEntry(
        old_model="grok-4-1-fast-non-reasoning",
        new_model="xai/grok-4-3",
        sunset_date="2026-05-15",
        warning="Grok 4.1 Fast Non-Reasoning retires May 15, 2026. Successor: Grok 4.3 with none reasoning effort.",
        auto_migrate=True,
    ),
    "grok-4-fast-reasoning": DeprecationEntry(
        old_model="grok-4-fast-reasoning",
        new_model="xai/grok-4-3",
        sunset_date="2026-05-15",
        warning="Grok 4 Fast Reasoning retires May 15, 2026. Successor: Grok 4.3.",
        auto_migrate=True,
    ),
    "grok-4-fast-non-reasoning": DeprecationEntry(
        old_model="grok-4-fast-non-reasoning",
        new_model="xai/grok-4-3",
        sunset_date="2026-05-15",
        warning="Grok 4 Fast Non-Reasoning retires May 15, 2026. Successor: Grok 4.3 with none reasoning effort.",
        auto_migrate=True,
    ),
    "grok-4-0709": DeprecationEntry(
        old_model="grok-4-0709",
        new_model="xai/grok-4-3",
        sunset_date="2026-05-15",
        warning="Grok 4 (0709) retires May 15, 2026. Successor: Grok 4.3.",
        auto_migrate=True,
    ),
    # https://docs.grok.com/developers/release-notes (2026-11-19).
    "grok-build-0.1": DeprecationEntry(
        old_model="grok-build-0.1",
        new_model="",
        sunset_date="2026-11-19",
        warning="Grok Build 0.1 retired on 2026-11-19. xAI names no replacement.",
        auto_migrate=False,
        match_prefix=False,
    ),
    "grok-code-fast-1": DeprecationEntry(
        old_model="grok-code-fast-1",
        new_model="",
        sunset_date="2026-05-15",
        warning="The former Grok Code Fast 1 redirect to Grok Build 0.1 retired on 2026-11-19.",
        auto_migrate=False,
        match_prefix=False,
    ),
    "grok-3": DeprecationEntry(
        old_model="grok-3",
        new_model="xai/grok-4-3",
        sunset_date="2026-05-15",
        warning="Grok 3 retires May 15, 2026. Successor: Grok 4.3.",
        auto_migrate=True,
    ),
    "grok-imagine-image-pro": DeprecationEntry(
        old_model="grok-imagine-image-pro",
        new_model="xai/grok-imagine-image-2.0",
        sunset_date="2026-05-15",
        warning=(
            "Grok Imagine Image Pro retires May 15, 2026. "
            "On 2026-11-02 the redirect target is grok-imagine-image-2.0 at low quality."
        ),
        auto_migrate=True,
    ),
    # Legacy Grok models (older deprecations)
    "grok-3-mini": DeprecationEntry(
        old_model="grok-3-mini",
        new_model="xai/grok-4-3",
        sunset_date="2026-05-15",
        warning="Grok 3 Mini retires May 15, 2026. Successor: Grok 4.3.",
    ),
    # Legacy Gemini. Successors are the current lineup, not the previous preview.
    # gemini-3.1-pro-preview is still served, so it is not a shutdown entry.
    # Deepr simply does not select it. Dated shutdowns fail closed at dispatch.
    "gemini-3-pro": DeprecationEntry(
        old_model="gemini-3-pro",
        new_model="gemini-4-carbon",
        sunset_date="",
        warning="Gemini 3 Pro is superseded by Gemini 4 Carbon.",
    ),
    "gemini-3-pro-preview": DeprecationEntry(
        old_model="gemini-3-pro-preview",
        new_model="gemini-4-carbon",
        sunset_date="2026-03-09",
        warning="gemini-3-pro-preview shut down on 2026-03-09. Use gemini-4-carbon.",
        auto_migrate=True,
    ),
    "gemini-3.1-flash-lite-preview": DeprecationEntry(
        old_model="gemini-3.1-flash-lite-preview",
        new_model="gemini-3.5-flash-lite",
        sunset_date="",
        warning=(
            "Gemini 3.1 Flash-Lite Preview is listed in Google's shut-down previous-model set. "
            "Use gemini-3.5-flash-lite."
        ),
        auto_migrate=True,
    ),
    "deep-research-pro-preview-12-2025": DeprecationEntry(
        old_model="deep-research-pro-preview-12-2025",
        new_model="deep-research-max-preview-04-2026",
        sunset_date="2026-10-23",
        warning=("deep-research-pro-preview-12-2025 shuts down on 2026-10-23. Use deep-research-max-preview-04-2026."),
        auto_migrate=True,
    ),
    # GPT-4o family: see the 2027-01-14 note above.
    "gpt-4o": DeprecationEntry(
        old_model="gpt-4o",
        new_model="gpt-6.1-terra",
        sunset_date="2027-01-14",
        warning=("gpt-4o shuts down on 2027-01-14. Deepr successor: gpt-6.1-terra. Explicit selection is unchanged."),
        auto_migrate=False,
    ),
    # The original snapshot shut down earlier; prefix matching on gpt-4o
    # would otherwise report the 2027 date.
    "gpt-4o-2024-05-13": DeprecationEntry(
        old_model="gpt-4o-2024-05-13",
        new_model="gpt-6.1-terra",
        sunset_date="2026-10-23",
        warning="gpt-4o-2024-05-13 shut down on 2026-10-23. Deepr successor: gpt-6.1-terra.",
        auto_migrate=False,
        match_prefix=False,
    ),
    "gpt-4o-mini": DeprecationEntry(
        old_model="gpt-4o-mini",
        new_model="gpt-6-luna",
        sunset_date="2027-01-14",
        warning=("gpt-4o-mini shuts down on 2027-01-14. Deepr successor: gpt-6-luna. Explicit selection is unchanged."),
        auto_migrate=False,
    ),
    # Anthropic deprecations page, checked 2026-11-03:
    # https://docs.anthropic.com/en/docs/about-claude/model-deprecations
    # claude-sonnet-4-5-20250929 retires 2026-11-30. Successor is
    # claude-sonnet-5-5. Prefix matching covers the dated snapshot.
    # claude-sonnet-4-6 stays on its own row. Haiku 4.5 is active, with a
    # "not sooner than" floor, so it has no entry. Opus 4.5 is recorded below.
    # auto_migrate stays false: Sonnet 5.5 is $2/$10 and Sonnet 4.5 is $3/$15.
    "claude-sonnet-4-5": DeprecationEntry(
        old_model="claude-sonnet-4-5",
        new_model="anthropic/claude-sonnet-5-5",
        sunset_date="2026-11-30",
        warning=(
            "claude-sonnet-4-5 and claude-sonnet-4-5-20250929 retire on 2026-11-30. "
            "Successor: anthropic/claude-sonnet-5-5. Explicit selection is unchanged."
        ),
        auto_migrate=False,
    ),
    # Same page, checked 2026-11-30. claude-opus-4-5-20251101 was deprecated
    # on 2026-11-23 and retires 2027-01-22, including the undated alias
    # claude-opus-4-5. Anthropic's replacement is claude-opus-5-5.
    # Prefix matching covers the dated snapshot. Opus 4.6, 4.7, and 4.8 stay
    # active. auto_migrate stays false: Opus 5.5 is $4/$20 and Opus 4.5 is $5/$25.
    "claude-opus-4-5": DeprecationEntry(
        old_model="claude-opus-4-5",
        new_model="anthropic/claude-opus-5-5",
        sunset_date="2027-01-22",
        warning=(
            "claude-opus-4-5 and claude-opus-4-5-20251101 retire on 2027-01-22. "
            "Successor: anthropic/claude-opus-5-5. Explicit selection is unchanged."
        ),
        auto_migrate=False,
    ),
    # Gemini deprecations page, checked 2026-11-16:
    # https://ai.google.dev/gemini-api/docs/deprecations
    # Both ids shut down 2026-12-01. Google routes pro requests to
    # gemini-3.8-flash and flash requests to gemini-3.5-flash-lite.
    # gemini-2.5-flash-lite has no shutdown date, so it has no entry.
    # Exact ids only: the flash key must not capture flash-lite.
    # auto_migrate stays false so Deepr does not send Google's substitute.
    "gemini-2.5-pro": DeprecationEntry(
        old_model="gemini-2.5-pro",
        new_model="gemini-3.8-flash",
        sunset_date="2026-12-01",
        warning=(
            "gemini-2.5-pro shuts down on 2026-12-01. Google routes API requests to "
            "gemini-3.8-flash on that date. Recommended upgrade: gemini-4-carbon. "
            "Explicit selection is unchanged until the shutdown date."
        ),
        auto_migrate=False,
        match_prefix=False,
    ),
    "gemini-2.5-flash": DeprecationEntry(
        old_model="gemini-2.5-flash",
        new_model="gemini-3.5-flash-lite",
        sunset_date="2026-12-01",
        warning=(
            "gemini-2.5-flash shuts down on 2026-12-01. Google routes API requests to "
            "gemini-3.5-flash-lite on that date. Recommended upgrade: gemini-3.8-flash. "
            "Explicit selection is unchanged until the shutdown date."
        ),
        auto_migrate=False,
        match_prefix=False,
    ),
    # Gemini 4 Argon deprecation, checked 2026-12-07:
    # https://ai.google.dev/gemini-api/docs/deprecations
    # Effective 2026-12-15, gemini-4-argon is no longer selectable in Google AI
    # Studio and API requests automatically route to gemini-4-carbon.
    # auto_migrate stays false so explicit requests are never silently rewritten.
    "gemini-4-argon": DeprecationEntry(
        old_model="gemini-4-argon",
        new_model="gemini-4-carbon",
        sunset_date="2026-12-15",
        warning=(
            "gemini-4-argon is deprecated and removed from Google AI Studio on 2026-12-15. "
            "API requests automatically route to gemini-4-carbon at Carbon rates. "
            "Recommended successor: gemini-4-carbon. Explicit selection is unchanged until that date."
        ),
        auto_migrate=False,
        match_prefix=False,
    ),
}


DEPRECATION_REGISTRY.update(
    {f"{model}-2025-08-07": DEPRECATION_REGISTRY[model] for model in ("gpt-5", "gpt-5-mini", "gpt-5-nano")}
)
for alias in ("grok-build", "grok-build-0-1"):
    DEPRECATION_REGISTRY[alias] = DEPRECATION_REGISTRY["grok-build-0.1"]
for alias in ("grok-code-fast", "grok-code-fast-1-0825"):
    DEPRECATION_REGISTRY[alias] = DEPRECATION_REGISTRY["grok-code-fast-1"]
DEPRECATION_REGISTRY["o3-2025-04-16"] = DEPRECATION_REGISTRY["o3"]


def _azure_entry(model: str, new_model: str, sunset: str, *, match_prefix: bool = True) -> DeprecationEntry:
    return DeprecationEntry(
        old_model=model,
        new_model=new_model,
        sunset_date=sunset,
        warning=f"Azure Foundry retires {model} on {sunset} (Azure schedule). Deepr successor: {new_model}.",
        auto_migrate=False,
        match_prefix=match_prefix,
    )


# Azure Foundry follows its own retirement schedule, rechecked 2026-12-14 at
# https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/model-retirement-schedule
# (gpt-4o 2024-05-13 retires 2027-01-14). Lookups for the azure and azure-foundry
# providers use only this table, never the direct OpenAI API dates above.
AZURE_DEPRECATION_REGISTRY: dict[str, DeprecationEntry] = {
    "o1": _azure_entry("o1", "gpt-6.2-sol", "2026-11-19"),
    "o3": _azure_entry("o3", "gpt-6.2-sol", "2026-11-19", match_prefix=False),
    "o3-deep-research": _azure_entry("o3-deep-research", "gpt-6.2-sol", "2026-11-19"),
    "o3-mini": _azure_entry("o3-mini", "gpt-6.1-terra", "2026-11-19"),
    "o4-mini": _azure_entry("o4-mini", "gpt-6.1-terra", "2026-11-19"),
    "gpt-4o-2024-05-13": _azure_entry("gpt-4o-2024-05-13", "gpt-6.1-terra", "2027-01-14", match_prefix=False),
    "gpt-5": _azure_entry("gpt-5", "gpt-6.2-sol", "2027-02-09", match_prefix=False),
    "gpt-5-mini": _azure_entry("gpt-5-mini", "gpt-6.1-terra", "2027-02-09", match_prefix=False),
    "gpt-5-nano": _azure_entry("gpt-5-nano", "gpt-6-luna", "2027-02-09", match_prefix=False),
    "gpt-4o": _azure_entry("gpt-4o", "gpt-6.1-terra", "2027-04-14"),
    "gpt-4o-mini": _azure_entry("gpt-4o-mini", "gpt-6-luna", "2027-04-14"),
    "gpt-4.1": _azure_entry("gpt-4.1", "gpt-6.1-terra", "2027-04-14"),
    "gpt-4.1-mini": _azure_entry("gpt-4.1-mini", "gpt-6-luna", "2027-04-14"),
    "gpt-4.1-nano": _azure_entry("gpt-4.1-nano", "gpt-6-luna", "2027-04-14"),
}

AZURE_DEPRECATION_REGISTRY.update(
    {f"{model}-2025-08-07": AZURE_DEPRECATION_REGISTRY[model] for model in ("gpt-5", "gpt-5-mini", "gpt-5-nano")}
)
AZURE_DEPRECATION_REGISTRY["o3-2025-04-16"] = AZURE_DEPRECATION_REGISTRY["o3"]

AZURE_PROVIDERS = frozenset({"azure", "azure-foundry"})
_KNOWN_PROVIDER_PREFIXES = frozenset(
    {"openai", "xai", "grok", "gemini", "google", "anthropic", "claude", "azure", "azure-foundry", "azure_foundry"}
)


def _normalize_provider(provider: str | None) -> str | None:
    if provider is None:
        return None
    normalized = provider.strip().casefold().replace("_", "-")
    collapsed = normalized.replace("-", "").replace(" ", "")
    if collapsed in {"azure", "azureopenai"}:
        return "azure"
    if collapsed == "azurefoundry":
        return "azure-foundry"
    return normalized


def _lookup(registry: dict[str, DeprecationEntry], model: str) -> DeprecationEntry | None:
    candidates = [model]
    hyphenated = model.replace(".", "-")
    if hyphenated != model:
        candidates.append(hyphenated)
    dotted = model.replace("-", ".")
    if dotted != model:
        candidates.append(dotted)

    for candidate in candidates:
        if candidate in registry:
            return registry[candidate]

    # Prefix match for versioned variants (e.g. "gpt-4o-2024-08-06")
    # Sort by key length descending so "gpt-4o-mini" matches before "gpt-4o"
    for key in sorted(registry, key=len, reverse=True):
        if not registry[key].match_prefix:
            continue
        for candidate in candidates:
            if candidate.startswith(key + "-") or candidate.startswith(key + "/"):
                return registry[key]

    return None


def check_deprecation(model: str, provider: str | None = None) -> DeprecationEntry | None:
    """Check if a model is deprecated for ``provider``.

    Returns the DeprecationEntry if found, None otherwise. Performs exact match
    then falls back to prefix matching. Azure providers use the Azure schedule;
    every other provider (or None) uses the direct provider-API table.
    """
    normalized_provider = _normalize_provider(provider)
    normalized_model = model.strip().lower()
    if "/" in normalized_model:
        prefix, remainder = normalized_model.split("/", 1)
        if prefix in _KNOWN_PROVIDER_PREFIXES:
            if normalized_provider is None:
                normalized_provider = _normalize_provider(prefix)
            normalized_model = remainder
    registry = AZURE_DEPRECATION_REGISTRY if normalized_provider in AZURE_PROVIDERS else DEPRECATION_REGISTRY
    return _lookup(registry, normalized_model)


def is_shutdown(model: str, *, provider: str | None = None, today: date | None = None) -> bool:
    """Compare a provider's recorded deadline, never infer it from a model name."""
    entry = check_deprecation(model, provider)
    return bool(
        entry and entry.sunset_date and date.fromisoformat(entry.sunset_date) <= (today or datetime.now(UTC).date())
    )


def model_submission_error(
    model: object,
    allowed: Sequence[str],
    *,
    provider: str | None = None,
    today: date | None = None,
) -> dict[str, str] | None:
    """Refuse a shut-down id before the allowlist, using the API error code.

    A recorded sunset wins over allowlist membership so a stale copied list
    cannot accept a model whose provider deadline has passed. Unknown ids keep
    the allowlist error and do not invent a shutdown date.
    """
    if isinstance(model, str) and is_shutdown(model, provider=provider, today=today):
        return {
            "error": f"Model {model} is shut down by its provider",
            "error_code": "model_shut_down",
        }
    if not isinstance(model, str) or model not in allowed:
        return {"error": f"Invalid model. Valid options: {', '.join(allowed)}"}
    return None


def migrate_model(model: str, confidence: float = 1.0, provider: str | None = None) -> tuple[str, float, str | None]:
    """Resolve a model, auto-migrating if deprecated.

    Returns:
        (resolved_model, confidence, warning_or_none)
        If model is not deprecated, returns (model, confidence, None).
        If deprecated and auto_migrate is True, returns (new_model, confidence, warning).
        If deprecated but auto_migrate is False, returns (model, confidence, warning).
        Confidence is preserved through migration (passed through unchanged).
    """
    entry = check_deprecation(model, provider)
    if entry is None:
        return model, confidence, None

    # Handle edge case: deprecated model with no successor
    if not entry.new_model:
        logger.error("Model %s is retired with no migration path", model)
        return model, confidence, f"Model {model} is retired with no migration path."

    logger.warning(
        "Model deprecation: %s -> %s (confidence=%.4f) (%s)",
        model,
        entry.new_model,
        confidence,
        entry.warning,
    )

    # Strip any provider prefix ("openai/", "xai/", "anthropic/", …)
    # from the successor before returning. Callers like auto_mode pass
    # plain model strings to provider clients which don't understand the
    # prefix form; without this, post-migration calls fail with "model
    # not found" against the new model.
    successor = entry.new_model
    if successor and "/" in successor:
        successor = successor.split("/", 1)[1]

    if entry.auto_migrate:
        return successor, confidence, entry.warning

    return model, confidence, entry.warning
