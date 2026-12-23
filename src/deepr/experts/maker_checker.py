"""Cross-vendor maker-checker for belief verification.

The absorb gate already routes the contradiction/dedup decision into a model
verdict - the *maker*. The 2026 evidence (docs/design/multi-backend-patterns.md)
is sharp: model errors are correlated across vendors, so averaging or voting adds
cost, not truth - but a *different*-vendor checker, in fresh context, prompted to
disconfirm, catches the independent error slice self-checking misses. This module
is that checker.

The split follows AGENTIC_BALANCE exactly:

- **Deterministic (form):** which vendor checks (vendor diversity is a routing
  requirement, not a preference), the prompt shape, and parsing the verdict.
- **Model judgment (meaning):** whether the evidence actually entails the claim.

The checker sees only ``{claim, evidence}`` - never the maker's reasoning - and is
asked to find what is *unsupported*, not to score quality (the dominant failure
mode is true-but-unsupported claims, so the test is entailment). When only one
vendor is available it degrades to a fresh-context same-model check (weaker, and
recorded as lower assurance) rather than silently skipping verification. A model
or parse failure yields "could not verify", never a false verdict.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any

from deepr.experts.semantic_model_gate import require_zero_dollar_client

logger = logging.getLogger(__name__)


class CheckAssurance(str, Enum):
    """How hard a claim was checked - surfaced so consumers can weight it."""

    CROSS_VENDOR = "cross_vendor"  # checker is a different vendor than the maker
    SAME_VENDOR_FRESH_CONTEXT = "same_vendor_fresh_context"  # one vendor; fresh context still helps
    UNVERIFIED = "unverified"  # no checker available


# The stored assurance strings, strongest-first. Single source of truth: other
# modules (handoff summaries, council packets) derive their constants from these
# rather than re-listing the raw strings, so a new level is added in one place.
ASSURANCE_LEVELS: tuple[str, ...] = tuple(level.value for level in CheckAssurance)

# The levels that mean a checker actually corroborated the claim, as opposed to
# UNVERIFIED (no checker ran). Surfaced so a synthesis step can weigh how well a
# claim is corroborated. This is disclosure, not a gate: the model still owns how
# much to weight a verified belief, and an unverified belief is never dropped or
# penalized for lacking the stamp.
VERIFIED_ASSURANCES: frozenset[str] = frozenset(
    level.value for level in (CheckAssurance.CROSS_VENDOR, CheckAssurance.SAME_VENDOR_FRESH_CONTEXT)
)


def is_verified_assurance(value: str | None) -> bool:
    """Whether a stored ``grounding_assurance`` string reflects a real check.

    True for cross-vendor and same-vendor-fresh-context assurance; False for
    ``unverified``, an empty value, or any unrecognized string. It answers "did a
    checker corroborate this claim", never "is this claim true".
    """
    return value in VERIFIED_ASSURANCES


def strongest_grounding_event(
    existing: tuple[str, datetime | None],
    candidate: tuple[str, datetime | None],
) -> tuple[str, datetime | None]:
    """Keep the strongest complete checker event for identical claim text."""
    rank = {
        CheckAssurance.CROSS_VENDOR.value: 2,
        CheckAssurance.SAME_VENDOR_FRESH_CONTEXT.value: 1,
    }
    existing_assurance, existing_at = existing
    candidate_assurance, candidate_at = candidate
    existing_rank = rank.get(existing_assurance, 0) if existing_at is not None else 0
    candidate_rank = rank.get(candidate_assurance, 0) if candidate_at is not None else 0
    if candidate_rank > existing_rank:
        return candidate
    if (
        candidate_rank > 0
        and candidate_rank == existing_rank
        and candidate_at is not None
        and (existing_at is None or candidate_at > existing_at)
    ):
        return candidate
    return existing


def assurance_short_label(value: str | None) -> str:
    """A compact human label for a grounding assurance, ``""`` when unverified.

    Also ``""`` for an empty, ``None``, or unrecognized value: only the two real
    verified levels get a label. Used where a corroborated belief is annotated
    for a reader or a synthesis model (for example the council packet).
    Cross-vendor is the stronger signal (two independent vendors agreed), so the
    label keeps that distinction visible rather than flattening both verified
    levels into one word.
    """
    if value == CheckAssurance.CROSS_VENDOR.value:
        return "cross-vendor verified"
    if value == CheckAssurance.SAME_VENDOR_FRESH_CONTEXT.value:
        return "same-vendor verified"
    return ""


@dataclass(frozen=True)
class CheckerChoice:
    """The deterministic vendor-diversity decision."""

    vendor: str | None
    assurance: CheckAssurance


def choose_checker_vendor(maker_vendor: str, available_vendors: list[str]) -> CheckerChoice:
    """Pick the checker vendor: a different one if possible (cross-vendor), else
    the maker's own (same-vendor fresh-context), else none (unverified).

    Deterministic - vendor diversity is a routing requirement, not a preference,
    so it belongs in code while the verdict stays model judgment. Order of
    ``available_vendors`` is the tie-break, so callers control preference.
    """
    for vendor in available_vendors:
        if vendor and vendor != maker_vendor:
            return CheckerChoice(vendor, CheckAssurance.CROSS_VENDOR)
    if maker_vendor and maker_vendor in available_vendors:
        return CheckerChoice(maker_vendor, CheckAssurance.SAME_VENDOR_FRESH_CONTEXT)
    return CheckerChoice(None, CheckAssurance.UNVERIFIED)


@dataclass(frozen=True)
class CheckVerdict:
    """The checker's verdict on one claim.

    ``supported`` is True (evidence entails the claim), False (unsupported by the
    evidence), or None (could not verify - a model/parse failure or no checker).
    None is never treated as a real "unsupported": the caller stays conservative.
    """

    supported: bool | None
    assurance: CheckAssurance
    checker_vendor: str | None
    reason: str = ""

    @property
    def refuted(self) -> bool:
        """True only on a positive UNSUPPORTED verdict (not on could-not-verify)."""
        return self.supported is False

    def to_dict(self) -> dict[str, Any]:
        return {
            "supported": self.supported,
            "assurance": self.assurance.value,
            "checker_vendor": self.checker_vendor,
            "reason": self.reason,
        }


GroundingChecker = Callable[[str, str], Awaitable[CheckVerdict]]


_SYSTEM_PROMPT = (
    "You are a skeptical fact-checker. You are given a CLAIM and the EVIDENCE that is "
    "supposed to support it, and nothing else. Decide only whether the evidence ENTAILS "
    "the claim - whether the claim follows from the evidence as written. A claim that is "
    "plausibly true but is not actually stated or entailed by the evidence is UNSUPPORTED. "
    "Judge only against the given evidence; do not rely on outside knowledge. Answer with "
    "one word on the first line - SUPPORTED, UNSUPPORTED, or UNVERIFIABLE - then one short "
    "sentence giving the reason."
)


_GRANITE_GUARDIAN_TEMPLATES = ("granite3-guardian", "granite-guardian")


def is_granite_guardian_model(model: str) -> bool:
    """True when ``model`` selects a Granite Guardian groundedness classifier."""
    normalized = str(model or "").strip().lower()
    return any(token in normalized for token in _GRANITE_GUARDIAN_TEMPLATES)


def build_granite_guardian_messages(claim: str, evidence: str) -> list[dict[str, str]]:
    """Format claim/evidence for Granite Guardian's built-in groundedness template."""
    return [
        {"role": "system", "content": "groundedness"},
        {"role": "user", "content": evidence.strip() or "(no evidence provided)"},
        {"role": "assistant", "content": claim.strip()},
    ]


def parse_granite_guardian_verdict(text: str) -> tuple[bool | None, str]:
    """Map Granite Guardian groundedness risk output (Yes=risk/No=safe) to supported verdict."""
    lines = [line for line in text.strip().splitlines() if line.strip()]
    if not lines:
        return None, ""
    first = lines[0].strip().lower()
    if first.startswith("no"):
        return True, "granite_guardian groundedness risk=No"
    if first.startswith("yes"):
        return False, "granite_guardian groundedness risk=Yes"
    return None, " ".join(lines)[:200]


def _resolve_template(checker_template: str, model: str) -> str:
    if checker_template == "granite-guardian":
        return "granite-guardian"
    if checker_template == "disconfirm":
        return "disconfirm"
    return "granite-guardian" if is_granite_guardian_model(model) else "disconfirm"


def build_disconfirm_messages(claim: str, evidence: str) -> list[dict[str, str]]:
    """Fresh-context, disconfirm-focused prompt: claim + evidence only."""
    user = (
        f"CLAIM:\n{claim.strip()}\n\n"
        f"EVIDENCE:\n{evidence.strip() or '(no evidence provided)'}\n\n"
        "Does the evidence entail the claim?"
    )
    return [{"role": "system", "content": _SYSTEM_PROMPT}, {"role": "user", "content": user}]


def parse_verdict(text: str) -> tuple[bool | None, str]:
    """Parse the checker's reply into ``(supported, reason)``.

    Deterministic form parsing: the first word decides; anything that is not a
    clear SUPPORTED/UNSUPPORTED (including UNVERIFIABLE or an off-format reply)
    is ``None`` - could not verify - so an unclear answer never becomes a verdict.
    """
    lines = [line for line in text.strip().splitlines() if line.strip()]
    if not lines:
        return None, ""
    first = lines[0].strip().lower()
    reason = " ".join(lines[1:]).strip()[:200]
    if first.startswith("unsupported"):
        return False, reason
    if first.startswith("supported"):
        return True, reason
    return None, reason


async def check_claim(
    claim: str,
    evidence: str,
    *,
    client: Any,
    checker_vendor: str | None,
    assurance: CheckAssurance,
    model: str,
    checker_template: str = "auto",
) -> CheckVerdict:
    """Run a fresh-context, disconfirm-prompted entailment check on one claim.

    ``client`` is an OpenAI-shaped chat client for the chosen checker vendor (the
    caller selects it via :func:`choose_checker_vendor` and builds the matching
    client). A missing client or an UNVERIFIED assurance returns "could not
    verify"; so does any model/parse failure - the check never invents a verdict.
    """
    if client is None or assurance is CheckAssurance.UNVERIFIED:
        return CheckVerdict(None, CheckAssurance.UNVERIFIED, None)
    require_zero_dollar_client(client)
    resolved = _resolve_template(checker_template, model)
    messages = (
        build_granite_guardian_messages(claim, evidence)
        if resolved == "granite-guardian"
        else build_disconfirm_messages(claim, evidence)
    )
    try:
        response = await client.chat.completions.create(model=model, messages=messages)
        text = response.choices[0].message.content or ""
    except Exception as exc:  # a verdict failure must never become a false refutation
        logger.warning("Cross-vendor check failed (vendor=%s): %s", checker_vendor, exc)
        return CheckVerdict(None, assurance, checker_vendor, "check failed")
    supported, reason = parse_granite_guardian_verdict(text) if resolved == "granite-guardian" else parse_verdict(text)
    return CheckVerdict(supported, assurance, checker_vendor, reason)


def make_grounding_checker(
    *,
    client: Any,
    checker_vendor: str | None,
    assurance: CheckAssurance,
    model: str,
    checker_template: str = "auto",
) -> GroundingChecker:
    """Adapt an OpenAI-shaped client into ReportAbsorber's checker seam."""
    require_zero_dollar_client(client)

    async def _grounding_checker(claim: str, evidence: str) -> CheckVerdict:
        return await check_claim(
            claim,
            evidence,
            client=client,
            checker_vendor=checker_vendor,
            assurance=assurance,
            model=model,
            checker_template=checker_template,
        )

    return _grounding_checker
