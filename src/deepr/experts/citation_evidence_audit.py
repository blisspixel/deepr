"""Substantive citation, denominator, and evidence-checklist validation (#476).

Keeps provenance stages distinct:
  source_present -> selected -> delivered -> anchor_resolved -> syntactic_citation
  -> advisory_semantic_support -> independent_review

Never treats syntactic citation volume or heading/metadata checks as proof of
substantive support, never penalizes explicit abstention/uncertainty, never
rewrites the saved answer, and never invents a composite pass score.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

from deepr.experts.consult_citations import (
    _ALIAS_BRACKET_RE,
    _extract_bracket_tokens,
    collect_manifest_aliases,
    extract_delivered_block_texts,
    split_claim_sentences,
    strip_valid_citation_aliases,
)
from deepr.experts.scholarly_identifiers import extract_scholarly_identifiers

CITATION_EVIDENCE_AUDIT_SCHEMA_VERSION = "deepr-citation-evidence-audit-v1"

_HEADING_OR_META_RE = re.compile(
    r"^(?:#{1,6}\s+|\*\*[^*]+\*\*$|citations?:|references?:|sources?:|inventory:|bibliography:|\[[PFS]\d+\]\s)",
    re.IGNORECASE,
)
_ABSTENTION_RE = re.compile(
    r"\b(?:cannot (?:verify|determine|conclude|establish)|not (?:established|verified|covered|known)|"
    r"insufficient evidence|uncertain|remains unclear|abstain|missing from (?:the )?(?:retained|delivered))\b",
    re.IGNORECASE,
)
_YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2})\b")
_PRESENT_CATEGORICAL_RE = re.compile(
    r"\b(?:currently|always|universally|is now|remains true|never fails)\b", re.IGNORECASE
)
_CORRELATION_RE = re.compile(
    r"\b(?:correlat\w*|associat\w* with|linked to|observational|co-occur\w*|does not establish causation)\b",
    re.IGNORECASE,
)
_CAUSAL_CLAIM_RE = re.compile(
    r"\b(?:causes?|caused|proves? that|determines?|drives?|directly leads? to)\b",
    re.IGNORECASE,
)
_CONTRARY_RE = re.compile(
    r"\b(?:retracted|superseded|contrary|contradict\w*|failed to replicate|later edition|refuted|disputed)\b",
    re.IGNORECASE,
)


def _classify_line(raw_line: str) -> str:
    stripped = raw_line.strip()
    if not stripped:
        return "empty"
    if _HEADING_OR_META_RE.match(stripped):
        return "non_claim_structure"
    clean_no_bullets = re.sub(r"^(?:[-*]|\d+\.)\s+", "", stripped).strip()
    # A bibliography/title-only bullet such as "- Smith (2023) Journal of Testing [S1]"
    if (
        re.match(r"^(?:[A-Z][a-z]+ et al\.|[A-Z][^\n]{3,60}\(\d{4}\)|https?://)", clean_no_bullets)
        and len(clean_no_bullets.split()) <= 14
    ):
        return "non_claim_structure"
    return "candidate_prose"


def classify_answer_units(answer: str) -> dict[str, list[str]]:
    """Separate substantive factual claim units from headings, bibliography, and abstentions."""
    non_claim_structure: list[str] = []
    prose_lines: list[str] = []

    for raw_line in (answer or "").splitlines():
        kind = _classify_line(raw_line)
        if kind == "non_claim_structure":
            non_claim_structure.append(raw_line.strip()[:200])
        elif kind == "candidate_prose":
            prose_lines.append(raw_line)

    sentences = split_claim_sentences("\n".join(prose_lines))
    eligible_factual: list[str] = []
    abstention_units: list[str] = []
    uncertain_classification: list[str] = []

    for sentence in sentences:
        plain = strip_valid_citation_aliases(sentence)
        if _ABSTENTION_RE.search(plain):
            abstention_units.append(sentence)
        elif len(plain.split()) < 5 or plain.endswith("?"):
            uncertain_classification.append(sentence)
        else:
            eligible_factual.append(sentence)

    return {
        "eligible_factual_claims": eligible_factual,
        "non_claim_structure": non_claim_structure,
        "abstention_statements": abstention_units,
        "uncertain_classification": uncertain_classification,
    }


def _block_metadata(alias: str, entry: Mapping[str, Any], block_text: str) -> dict[str, Any]:
    dates = _YEAR_RE.findall(f"{entry.get('label', '')} {entry.get('observed_at', '')} {block_text}")
    ids = extract_scholarly_identifiers(f"{entry.get('key', '')} {entry.get('label', '')} {block_text}")
    return {
        "alias": alias,
        "block_key": str(entry.get("key") or alias),
        "expert": str(entry.get("expert") or ""),
        "source_sha256": str(entry.get("source_sha256") or entry.get("sha256") or ""),
        "edition": str(entry.get("edition") or ""),
        "observation_date": str(entry.get("observed_at") or entry.get("fetched_at") or ""),
        "valid_until": str(entry.get("valid_until") or ""),
        "origin_key": str(entry.get("origin_key") or entry.get("origin") or ""),
        "years_mentioned": sorted(set(dates)),
        "work_roots": [item.work_key for item in ids],
        "delivered": bool(block_text),
        "anchor_resolved": bool(block_text) and str(entry.get("anchor_resolved", True)).lower() != "false",
        "delivered_excerpt_preview": block_text[:240],
        "locator": str(entry.get("locator") or entry.get("key") or alias),
    }


def _sentence_risk_flags(
    claim_plain: str,
    cited_aliases: list[str],
    meta_by_alias: Mapping[str, Mapping[str, Any]],
    block_texts: Mapping[str, str],
) -> list[str]:
    flags: list[str] = []
    if not cited_aliases:
        flags.append("uncited_factual_claim")
        return flags

    missing_delivery = [
        a for a in cited_aliases if a not in block_texts or not meta_by_alias.get(a, {}).get("anchor_resolved")
    ]
    if missing_delivery:
        flags.append("missing_delivered_anchor")

    combined_evidence = " ".join(block_texts.get(a, "") for a in cited_aliases)
    evidence_years = sorted({y for a in cited_aliases for y in meta_by_alias.get(a, {}).get("years_mentioned", ())})
    claim_years = set(_YEAR_RE.findall(claim_plain))
    if (
        evidence_years
        and max(evidence_years) <= "2024"
        and not claim_years
        and _PRESENT_CATEGORICAL_RE.search(claim_plain)
    ):
        flags.append("dated_assessment_scope_risk")

    if (
        _CORRELATION_RE.search(combined_evidence)
        and _CAUSAL_CLAIM_RE.search(claim_plain)
        and not _CORRELATION_RE.search(claim_plain)
    ):
        flags.append("causal_extrapolation_risk")

    if _CONTRARY_RE.search(combined_evidence) and not _CONTRARY_RE.search(claim_plain):
        flags.append("conflict_or_later_edition_present")

    roots = [r for a in cited_aliases for r in meta_by_alias.get(a, {}).get("work_roots", ())]
    if len(cited_aliases) >= 2 and len(roots) >= 2 and len(set(roots)) == 1:
        flags.append("same_work_alias_echo")

    return flags


def _advisory_support_for_claim(matched_checks: list[dict[str, Any]]) -> str:
    if not matched_checks:
        return "unassessed"
    if any(c.get("supported") is False for c in matched_checks):
        return "unsupported"
    if all(c.get("supported") is True for c in matched_checks):
        return "supported"
    return "unverified"


def _evaluate_claim_row(
    raw_sentence: str,
    *,
    aliases: Mapping[str, Any],
    meta_by_alias: Mapping[str, Mapping[str, Any]],
    block_texts: Mapping[str, str],
    checker_by_sentence: Mapping[str, list[dict[str, Any]]],
    gap_counts: dict[str, int],
) -> tuple[dict[str, Any], str]:
    found = [tok for m in _ALIAS_BRACKET_RE.finditer(raw_sentence) for tok in _extract_bracket_tokens(m.group(1))]
    valid_cited = [tok for tok in dict.fromkeys(found) if tok in aliases]
    unknown_cited = [tok for tok in dict.fromkeys(found) if tok not in aliases]
    plain = strip_valid_citation_aliases(raw_sentence, aliases.keys())
    advisory_status = _advisory_support_for_claim(checker_by_sentence.get(plain[:240], []))

    risk_flags = _sentence_risk_flags(plain, valid_cited, meta_by_alias, block_texts)
    if unknown_cited:
        risk_flags.append("unknown_citation_alias")
    for flag in risk_flags:
        gap_counts[flag] = gap_counts.get(flag, 0) + 1

    row = {
        "claim": plain[:280],
        "cited_aliases": valid_cited,
        "unknown_aliases": unknown_cited,
        "provenance_stages": {
            "source_present": bool(valid_cited),
            "selected": bool(valid_cited),
            "delivered": all(a in block_texts for a in valid_cited) if valid_cited else False,
            "anchor_resolved": (
                all(meta_by_alias[a]["anchor_resolved"] for a in valid_cited) if valid_cited else False
            ),
            "syntactic_citation": bool(valid_cited) and not unknown_cited,
            "advisory_semantic_support": advisory_status,
            "independent_review": "not_performed",
        },
        "evidence_locators": [meta_by_alias[a] for a in valid_cited if a in meta_by_alias],
        "risk_flags": risk_flags,
    }
    return row, advisory_status


def audit_substantive_citations(
    answer: str,
    delivery_manifest: Mapping[str, Any] | None,
    *,
    user_prompt: str = "",
    advisory_checks: Mapping[str, Any] | None = None,
    omitted_positions: Sequence[Mapping[str, Any]] = (),
    corpus_origin_count: int | None = None,
) -> dict[str, Any]:
    """Audit substantive claims separately from headings, citations, and advisory checks."""
    aliases = collect_manifest_aliases(delivery_manifest)
    block_texts = extract_delivered_block_texts(user_prompt, aliases.keys())
    meta_by_alias = {
        alias: _block_metadata(alias, entry, block_texts.get(alias, "")) for alias, entry in aliases.items()
    }

    units = classify_answer_units(answer)
    checker_by_sentence: dict[str, list[dict[str, Any]]] = {}
    for row in list((advisory_checks or {}).get("results") or []):
        if isinstance(row, dict):
            checker_by_sentence.setdefault(str(row.get("sentence") or "")[:240], []).append(row)

    claim_rows: list[dict[str, Any]] = []
    supported_claims = unsupported_claims = assessed_claims = 0
    gap_counts: dict[str, int] = {}

    for raw_sentence in units["eligible_factual_claims"]:
        claim_row, advisory_status = _evaluate_claim_row(
            raw_sentence,
            aliases=aliases,
            meta_by_alias=meta_by_alias,
            block_texts=block_texts,
            checker_by_sentence=checker_by_sentence,
            gap_counts=gap_counts,
        )
        claim_rows.append(claim_row)
        if advisory_status != "unassessed":
            assessed_claims += 1
        if advisory_status == "supported":
            supported_claims += 1
        elif advisory_status == "unsupported":
            unsupported_claims += 1

    # Detect heading/metadata-only citation pattern: citations present on headings/bibliography while claims uncited
    heading_aliases_found = any(_ALIAS_BRACKET_RE.search(line) for line in units["non_claim_structure"])
    if heading_aliases_found and any(not row["cited_aliases"] for row in claim_rows):
        gap_counts["metadata_or_heading_only_support"] = gap_counts.get("metadata_or_heading_only_support", 0) + 1

    delivered_origins = {meta["origin_key"] for meta in meta_by_alias.values() if meta["origin_key"]}
    if corpus_origin_count and corpus_origin_count > 1 and len(delivered_origins) <= 1:
        gap_counts["single_perspective_subset"] = gap_counts.get("single_perspective_subset", 0) + 1

    if omitted_positions:
        gap_counts["omitted_position_present"] = len(omitted_positions)

    highest_risk_gaps = [
        {"kind": kind, "count": count, "review_action": _review_action_for(kind)}
        for kind, count in sorted(gap_counts.items(), key=lambda item: (-item[1], item[0]))
    ]

    return {
        "schema_version": CITATION_EVIDENCE_AUDIT_SCHEMA_VERSION,
        "advisory_only": True,
        "independent_review_status": "not_performed",
        "counts": {
            "eligible_factual_claims": len(units["eligible_factual_claims"]),
            "actually_assessed": assessed_claims,
            "supported": supported_claims,
            "unsupported": unsupported_claims,
            "unassessed": len(units["eligible_factual_claims"]) - assessed_claims,
            "non_claim_structure_excluded": len(units["non_claim_structure"]),
            "uncertain_classification": len(units["uncertain_classification"]),
            "abstention_statements": len(units["abstention_statements"]),
        },
        "non_claim_structure": units["non_claim_structure"][:20],
        "abstention_statements": units["abstention_statements"][:10],
        "uncertain_classification": units["uncertain_classification"][:10],
        "claim_units": claim_rows,
        "omitted_positions": [dict(pos) for pos in omitted_positions],
        "highest_risk_gaps": highest_risk_gaps,
        "next_review_actions": [item["review_action"] for item in highest_risk_gaps[:5]],
        "original_answer_retained": True,
    }


def _review_action_for(kind: str) -> str:
    actions = {
        "uncited_factual_claim": "Trace uncited factual claims back to a retained passage or mark as unverified.",
        "missing_delivered_anchor": "Inspect the underlying source SHA-256 and passage; anchor text was not delivered.",
        "dated_assessment_scope_risk": "Qualify claims with the source observation/publication date; avoid categorical present framing.",
        "causal_extrapolation_risk": "Verify whether the source established causation or only correlation/association.",
        "conflict_or_later_edition_present": "Compare the earlier source against later editions or contrary evidence in the corpus.",
        "same_work_alias_echo": "Treat repeated editions/preprints of one work root as a single origin, not corroboration.",
        "metadata_or_heading_only_support": "Citations on headings or bibliography lists do not substantiate factual body claims.",
        "single_perspective_subset": "Inspect omitted comparator origins before treating the selected subset as balanced.",
        "unknown_citation_alias": "Remove or verify citation keys that were not present in the delivered packet.",
        "omitted_position_present": "Open omitted positions in the expert brief before acting on this synthesis.",
    }
    return actions.get(kind, f"Inspect evidence for {kind}.")


def compare_checker_vs_checklist(
    audit: Mapping[str, Any],
    *,
    gold_labels: Mapping[int, bool],
) -> dict[str, Any]:
    """Compare advisory checker vs deterministic checklist flags against reference labels (eval helper)."""
    claims = list(audit.get("claim_units") or [])
    checker_fp = checker_fn = checklist_flagged_unsupported = 0
    for idx, expected_supported in gold_labels.items():
        if idx >= len(claims):
            continue
        row = claims[idx]
        advisory = (row.get("provenance_stages") or {}).get("advisory_semantic_support")
        has_risk = bool(row.get("risk_flags"))
        if advisory == "supported" and not expected_supported:
            checker_fp += 1
        if advisory == "unsupported" and expected_supported:
            checker_fn += 1
        if has_risk and not expected_supported:
            checklist_flagged_unsupported += 1
    return {
        "total_labeled": len(gold_labels),
        "checker_false_positives": checker_fp,
        "checker_false_negatives": checker_fn,
        "checklist_flagged_unsupported": checklist_flagged_unsupported,
        "note": "Advisory checker and structural checklist are non-authoritative review aids, not truth scores.",
    }
