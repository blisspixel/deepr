"""Sentence-level consult citation aliases, form audits, rendering, and advisory checks (#456).

Deterministic code here owns alias assignment, form resolution, word-cap alias
exclusion, and human footnote rendering. Model checkers own semantic entailment
judgments via injected ``GroundingChecker`` callables.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

from deepr.experts.consult_response import admit_response_form
from deepr.experts.maker_checker import GroundingChecker

ANSWER_CITATIONS_SCHEMA_VERSION = "deepr-answer-citations-v1"
ANSWER_CITATIONS_KIND = "deepr.answer_citations"
CITATION_STYLES = ("footnotes", "hidden", "inline")

CITATION_PROMPT_INSTRUCTION = (
    "Citation keys: cite the short bracketed key(s) printed on delivered blocks (such as [S1], [F1], or [P1]) "
    "at the end of each claim sentence. Use ONLY keys present in this prompt; do not invent keys.\n\n"
)

_CITATION_ALIASES: ContextVar[bool] = ContextVar("deepr_consult_citation_aliases", default=False)
_ALIAS_BRACKET_RE = re.compile(r"\[([PFS]\d+(?:\s*,\s*[PFS]\d+)*)\]")
_SINGLE_ALIAS_RE = re.compile(r"\b([PFS]\d+)\b")
_CODE_BLOCK_RE = re.compile(r"```.*?```", re.DOTALL)
_MULTI_SPACE_RE = re.compile(r"[ \t]{2,}")
_SPACE_BEFORE_PUNCT_RE = re.compile(r"\s+([.,;:!?])")


@contextmanager
def citation_aliases_scope(enabled: bool = True) -> Iterator[None]:
    """Enable per-block short citation aliases within active consult synthesis."""
    token = _CITATION_ALIASES.set(bool(enabled))
    try:
        yield
    finally:
        _CITATION_ALIASES.reset(token)


def citation_aliases_enabled(explicit: bool | None = None) -> bool:
    """Resolve explicit parameter over active context scope (default False)."""
    if explicit is not None:
        return bool(explicit)
    return _CITATION_ALIASES.get()


def alias_prefix_for_key(key: str) -> str | None:
    """Map a packet block key to its short alias prefix (P, F, S) or None."""
    if key.startswith("position:"):
        return "P"
    if key.startswith("finding:"):
        return "F"
    if key.startswith(("window:", "reference:")):
        return "S"
    return None


def allocate_block_alias(key: str, counters: dict[str, int]) -> str | None:
    """Allocate the next unique short alias for a deliverable evidence/position block."""
    prefix = alias_prefix_for_key(key)
    if prefix is None:
        return None
    next_num = counters.get(prefix, 0) + 1
    counters[prefix] = next_num
    return f"{prefix}{next_num}"


def _merge_alias_mapping(mapping: Any, merged: dict[str, dict[str, Any]]) -> None:
    if not isinstance(mapping, Mapping):
        return
    for alias, entry in mapping.items():
        if isinstance(alias, str) and isinstance(entry, Mapping):
            merged[alias] = dict(entry)


def collect_manifest_aliases(delivery_manifest: Mapping[str, Any] | None) -> dict[str, dict[str, Any]]:
    """Collect the merged alias -> metadata mapping from a delivery manifest."""
    if not isinstance(delivery_manifest, Mapping):
        return {}
    merged: dict[str, dict[str, Any]] = {}
    experts = delivery_manifest.get("experts")
    if isinstance(experts, list):
        for expert in experts:
            if isinstance(expert, Mapping):
                _merge_alias_mapping(expert.get("block_aliases"), merged)
    top_aliases = delivery_manifest.get("block_aliases")
    if isinstance(top_aliases, Mapping):
        for alias, entry in top_aliases.items():
            if isinstance(alias, str) and isinstance(entry, Mapping):
                merged.setdefault(alias, dict(entry))
    return merged


def _extract_bracket_tokens(raw_inside: str) -> list[str]:
    return [tok.strip() for tok in raw_inside.split(",") if tok.strip()]


def strip_valid_citation_aliases(text: str, valid_aliases: Collection[str] | None = None) -> str:
    """Remove delivered bracketed aliases cleanly for visible word counting or hidden display."""
    if not text:
        return ""
    valid_set = set(valid_aliases) if valid_aliases is not None else None

    def _replace(match: re.Match[str]) -> str:
        tokens = _extract_bracket_tokens(match.group(1))
        if not tokens:
            return match.group(0)
        if valid_set is None:
            return ""
        remaining = [tok for tok in tokens if tok not in valid_set]
        if not remaining:
            return ""
        return "[" + ", ".join(remaining) + "]"

    stripped = _ALIAS_BRACKET_RE.sub(_replace, text)
    lines: list[str] = []
    for line in stripped.splitlines():
        cleaned = _SPACE_BEFORE_PUNCT_RE.sub(r"\1", line)
        cleaned = _MULTI_SPACE_RE.sub(" ", cleaned).rstrip()
        lines.append(cleaned)
    return "\n".join(lines).strip()


def split_claim_sentences(answer: str) -> list[str]:
    """Split markdown consult prose into candidate claim sentences cleanly."""
    cleaned = _CODE_BLOCK_RE.sub("", answer or "")
    sentences: list[str] = []
    for raw_line in cleaned.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or (line.startswith("**") and line.endswith("**")):
            continue
        clean_line = re.sub(r"^(?:[-*]|\d+\.)\s+", "", line).strip()
        for piece in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\[(])", clean_line):
            candidate = piece.strip()
            if len(candidate) >= 12:
                sentences.append(candidate)
    return sentences


def audit_answer_citations(answer: str, delivery_manifest: Mapping[str, Any] | None) -> dict[str, Any]:
    """Check citation form in ``answer`` against delivered aliases (form only, never entailment)."""
    aliases = collect_manifest_aliases(delivery_manifest)
    valid_set = set(aliases)
    sentences = split_claim_sentences(answer)
    resolved_order: list[str] = []
    resolved_seen: set[str] = set()
    unknown_aliases: list[str] = []
    total_citations = 0

    for match in _ALIAS_BRACKET_RE.finditer(answer or ""):
        for token in _extract_bracket_tokens(match.group(1)):
            total_citations += 1
            if token in valid_set:
                if token not in resolved_seen:
                    resolved_seen.add(token)
                    resolved_order.append(token)
            else:
                unknown_aliases.append(token)

    cited_sentences = 0
    uncited_sentences: list[str] = []
    for sentence in sentences:
        found = [tok for m in _ALIAS_BRACKET_RE.finditer(sentence) for tok in _extract_bracket_tokens(m.group(1))]
        if any(tok in valid_set for tok in found):
            cited_sentences += 1
        else:
            uncited_sentences.append(sentence[:200])

    unknown_rate = round(len(unknown_aliases) / total_citations, 4) if total_citations else 0.0
    return {
        "schema_version": ANSWER_CITATIONS_SCHEMA_VERSION,
        "kind": ANSWER_CITATIONS_KIND,
        "available_aliases": sorted(valid_set),
        "sentence_count": len(sentences),
        "cited_sentence_count": cited_sentences,
        "uncited_claim_sentences": uncited_sentences,
        "total_citations": total_citations,
        "resolved_aliases": resolved_order,
        "unknown_aliases": unknown_aliases,
        "unknown_alias_count": len(unknown_aliases),
        "unknown_alias_rate": unknown_rate,
        "label": "form_check_only_not_entailment",
    }


def _footnote_label(alias: str, entry: Mapping[str, Any]) -> str:
    key = str(entry.get("key") or alias)
    label = str(entry.get("label") or "").strip()
    expert = str(entry.get("expert") or "").strip()
    detail = f"{key}"
    if label and label != key:
        detail = f"{key} ({label})"
    if expert:
        return f"[{alias}] {expert}: {detail}"
    return f"[{alias}] {detail}"


def render_answer_citations(
    answer: str,
    delivery_manifest: Mapping[str, Any] | None,
    *,
    style: str = "footnotes",
) -> tuple[str, list[str]]:
    """Project inline short citation aliases for human reading without mutating JSON payloads."""
    if style not in CITATION_STYLES:
        raise ValueError(f"Unsupported citation style {style!r}; expected one of {CITATION_STYLES}")
    aliases = collect_manifest_aliases(delivery_manifest)
    if not answer or not aliases or style == "inline":
        return answer, []
    if style == "hidden":
        return strip_valid_citation_aliases(answer, aliases.keys()), []

    ordered: list[str] = []

    def _replace_footnote(match: re.Match[str]) -> str:
        tokens = _extract_bracket_tokens(match.group(1))
        rendered_parts: list[str] = []
        for token in tokens:
            if token in aliases:
                if token not in ordered:
                    ordered.append(token)
                rendered_parts.append(str(ordered.index(token) + 1))
            else:
                rendered_parts.append(token)
        if all(part.isdigit() for part in rendered_parts):
            return "[" + ", ".join(rendered_parts) + "]"
        return "[" + ", ".join(rendered_parts) + "]"

    rendered_body = _ALIAS_BRACKET_RE.sub(_replace_footnote, answer)
    footnotes = [f"[{idx}] {_footnote_label(alias, aliases[alias])}" for idx, alias in enumerate(ordered, 1)]
    return rendered_body, footnotes


def extract_delivered_block_texts(user_prompt: str, valid_aliases: Collection[str]) -> dict[str, str]:
    """Recover exact delivered block text per alias from the bounded synthesis prompt."""
    if not user_prompt or not valid_aliases:
        return {}
    valid_set = set(valid_aliases)
    blocks: dict[str, list[str]] = {}
    current_alias: str | None = None
    for line in user_prompt.splitlines():
        prefix_match = re.match(r"^\[([PFS]\d+)\]\s*(.*)$", line)
        if prefix_match:
            if prefix_match.group(1) in valid_set:
                current_alias = prefix_match.group(1)
                blocks[current_alias] = [prefix_match.group(2)] if prefix_match.group(2) else []
            else:
                current_alias = None
            continue
        if current_alias is not None:
            if (
                line.startswith(("Expert:", "Question:", "Restatement of question:", "Delivered support:"))
                or "context block(s) omitted by the prompt limit" in line
            ):
                current_alias = None
                continue
            blocks[current_alias].append(line)
    return {alias: "\n".join(lines).strip() for alias, lines in blocks.items() if "\n".join(lines).strip()}


async def check_cited_sentences(
    answer: str,
    delivery_manifest: Mapping[str, Any] | None,
    *,
    user_prompt: str,
    checker: GroundingChecker,
    checker_label: str,
    max_pairs: int = 24,
) -> dict[str, Any]:
    """Run an advisory sentence-against-delivered-block entailment check.

    Outputs never alter confidence or emit a blanket 'verified' label; each row
    explicitly records support relative to the delivered passage and checker.
    """
    aliases = collect_manifest_aliases(delivery_manifest)
    block_texts = extract_delivered_block_texts(user_prompt, aliases.keys())
    sentences = split_claim_sentences(answer)
    checks: list[dict[str, Any]] = []
    for sentence in sentences:
        if len(checks) >= max_pairs:
            break
        found = _SINGLE_ALIAS_RE.findall(sentence)
        claim_text = strip_valid_citation_aliases(sentence, aliases.keys())
        for alias in dict.fromkeys(found):
            if alias not in aliases or alias not in block_texts or len(checks) >= max_pairs:
                continue
            verdict = await checker(claim_text, block_texts[alias])
            if verdict.supported is True:
                label = f"supported by the delivered passage according to {checker_label}"
            elif verdict.supported is False:
                label = f"unsupported by the delivered passage according to {checker_label}"
            else:
                label = f"unverified against the delivered passage by {checker_label}"
            checks.append(
                {
                    "alias": alias,
                    "block_key": str(aliases[alias].get("key") or alias),
                    "sentence": claim_text[:240],
                    "supported": verdict.supported,
                    "label": label,
                    "reason": str(getattr(verdict, "reason", "") or ""),
                }
            )
    supported_count = sum(1 for item in checks if item["supported"] is True)
    unsupported_count = sum(1 for item in checks if item["supported"] is False)
    unverified_count = sum(1 for item in checks if item["supported"] is None)
    return {
        "schema_version": "deepr-answer-citation-checks-v1",
        "advisory": True,
        "checker": checker_label,
        "checked_pairs": len(checks),
        "supported_count": supported_count,
        "unsupported_count": unsupported_count,
        "unverified_count": unverified_count,
        "results": checks,
    }


def finalize_synthesis_response(
    query: str,
    shaped: dict[str, Any],
    *,
    system_prompt: str,
    user_prompt: str,
    delivery_manifest: dict[str, Any],
    context_delivery_builder: Any,
) -> dict[str, Any]:
    """Assemble response_form, context_delivery, and additive citation audit in one seam."""
    aliases = collect_manifest_aliases(delivery_manifest)
    valid_aliases = set(aliases) if aliases else None
    admitted = admit_response_form(query, shaped, valid_aliases=valid_aliases)
    payload: dict[str, Any] = {
        **admitted,
        "context_delivery": context_delivery_builder(system_prompt, user_prompt, delivery_manifest),
    }
    if aliases:
        from deepr.experts.citation_evidence_audit import audit_substantive_citations

        answer_text = str(admitted.get("text", ""))
        payload["answer_citations"] = audit_answer_citations(answer_text, delivery_manifest)
        payload["citation_evidence_audit"] = audit_substantive_citations(
            answer_text,
            delivery_manifest,
            user_prompt=user_prompt,
        )
    return payload
