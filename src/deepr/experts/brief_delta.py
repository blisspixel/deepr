"""Delta re-brief reconciliation: revise or retire only what changed (#454)."""

from __future__ import annotations

from collections.abc import Sequence
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from deepr.experts.brief import (
    CONFIDENCE_LEVELS,
    LIKELIHOOD_BANDS,
    RESOLUTIONS,
    BriefCompletion,
    _as_list,
    _from_vocabulary,
    _iso_date,
    _text,
    _utc_today,
    build_credibility,
    provenance_for,
    recorded_publisher_sources,
)
from deepr.experts.brief_contracts import ExpertBrief, Position
from deepr.experts.brief_freshness import build_freshness_receipt
from deepr.experts.consult_support import study_fingerprint
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.record_identity import position_thread_id
from deepr.experts.study import extract_json_object
from deepr.experts.study_contracts import StudyFinding, StudyResult

DELTA_REBRIEF_SCHEMA_VERSION = "deepr-brief-delta-v1"
_VALID_ACTIONS = frozenset({"keep", "revise", "retire", "add"})


class DeltaRebriefError(ValueError):
    """Raised when delta reconciliation fails contract checks after one retry."""

    def __init__(self, message: str, *, validation_errors: list[str] | None = None) -> None:
        super().__init__(message)
        self.validation_errors = list(validation_errors or [])


@dataclass
class DeltaOperation:
    """One reconciled operation against prior brief positions."""

    action: str
    alias: str = ""
    supported_by: list[str] = field(default_factory=list)
    changed_fields: list[str] = field(default_factory=list)
    reason: str = ""
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass
class DeltaRebriefResult:
    """Outcome of delta reconciliation against prior positions and fresh study."""

    brief: ExpertBrief
    reasoning: str = ""
    kept_threads: list[str] = field(default_factory=list)
    revised_threads: dict[str, str] = field(default_factory=dict)
    retired_threads: dict[str, str] = field(default_factory=dict)
    added_threads: list[str] = field(default_factory=list)
    operations: list[DeltaOperation] = field(default_factory=list)
    attempts: int = 1
    validation_errors: list[str] = field(default_factory=list)


def _alias_tables(
    prior_positions: Sequence[Position],
    findings: Sequence[StudyFinding],
) -> tuple[dict[str, Position], dict[str, str], dict[str, StudyFinding]]:
    prior_by_alias = {f"P{idx}": pos for idx, pos in enumerate(prior_positions, 1)}
    f_alias_to_id: dict[str, str] = {}
    findings_by_id: dict[str, StudyFinding] = {}
    for idx, finding in enumerate(findings, 1):
        if finding.finding_id:
            f_alias_to_id[f"F{idx}"] = finding.finding_id
            findings_by_id[finding.finding_id] = finding
    return prior_by_alias, f_alias_to_id, findings_by_id


def _resolve_finding_refs(
    raw_refs: Any,
    *,
    f_alias_to_id: dict[str, str],
    findings_by_id: dict[str, StudyFinding],
) -> tuple[list[str], list[str]]:
    resolved: list[str] = []
    invalid: list[str] = []
    for token in _as_list(raw_refs):
        mapped = f_alias_to_id.get(token, token)
        finding = findings_by_id.get(mapped)
        if finding is None or not finding.is_grounded:
            invalid.append(token)
        elif mapped not in resolved:
            resolved.append(mapped)
    return resolved, invalid


def _format_finding_summary(finding: StudyFinding, *, max_chars: int = 320) -> str:
    """Render concise substance from finding.payload and anchors for reconciliation."""
    parts: list[str] = []
    if isinstance(finding.payload, dict):
        for key, value in finding.payload.items():
            if value in ("", None, [], {}):
                continue
            rendered = ", ".join(str(v) for v in value) if isinstance(value, (list, tuple)) else str(value)
            parts.append(f"{key}={rendered}")
    summary = "; ".join(parts).strip()
    if len(summary) < max_chars - 30 and finding.anchors:
        anchor = " ".join(str(finding.anchors[0]).split())
        if anchor and anchor not in summary:
            summary = f"{summary}; anchor={anchor}" if summary else f"anchor={anchor}"
    if len(summary) > max_chars:
        return summary[: max_chars - 3].rstrip() + "..."
    return summary


def build_delta_prompt(
    *,
    expert_name: str,
    domain: str,
    prior_positions: Sequence[Position],
    result: StudyResult,
    max_findings: int = 80,
) -> tuple[str, dict[str, Position], dict[str, str], dict[str, StudyFinding]]:
    """Build the short-alias reconciliation prompt showing current stances and findings."""
    grounded = [f for f in result.findings if f.is_grounded][:max_findings]
    prior_by_alias, f_alias_to_id, findings_by_id = _alias_tables(prior_positions, grounded)
    id_to_alias = {fid: alias for alias, fid in f_alias_to_id.items()}
    prior_cited = {fid for pos in prior_positions for fid in pos.supported_by}

    pos_lines: list[str] = []
    for alias, pos in prior_by_alias.items():
        refs = [id_to_alias.get(fid, fid) for fid in pos.supported_by]
        dissent = pos.unresolved_dissent or "none"
        pos_lines.append(
            f"{alias}: question={pos.question!r} | stance={pos.stance!r} | reasoning={pos.reasoning!r} | "
            f"likelihood={pos.likelihood or 'unspecified'} | confidence={pos.confidence or 'unspecified'} | "
            f"would_change_my_mind={pos.would_change_my_mind!r} | unresolved_dissent={dissent!r} | "
            f"supported_by={refs}"
        )

    finding_lines: list[str] = []
    for idx, finding in enumerate(grounded, 1):
        alias = f"F{idx}"
        shas = ",".join(s[:10] for s in finding.corpus_shas[:3])
        status_tag = "CITED" if finding.finding_id in prior_cited else "NEW/UPDATED"
        detail = _format_finding_summary(finding)
        suffix = f" | details: {detail}" if detail else ""
        finding_lines.append(
            f"{alias} ({finding.finding_id}) [{status_tag}; {finding.lens}; sources={shas}]: {finding.title}{suffix}"
        )

    subject = f"{expert_name} ({domain})" if domain else expert_name
    prompt = (
        f"Reconcile existing positions for {subject} against current study findings.\n"
        "Respond with JSON ONLY matching this shape:\n"
        '{"reasoning": "<compare EVERY current finding details/thresholds/runs against EVERY P* stance before deciding>", '
        '"ops": ['
        '{"action": "keep", "alias": "P1", "supported_by": ["F1"], "reason": "consistent with F1"}, '
        '{"action": "revise", "alias": "P2", "reason": "what changed", "changed_fields": ["stance"], '
        '"stance": "...", "reasoning": "...", "would_change_my_mind": "...", '
        '"confidence": "high|moderate|low", "likelihood": "...", "unresolved_dissent": "...", '
        '"supported_by": ["F2"]}, '
        '{"action": "retire", "alias": "P3", "reason": "why retired"}, '
        '{"action": "add", "reason": "new evidence", "question": "...", "stance": "...", '
        '"reasoning": "...", "would_change_my_mind": "...", "supported_by": ["F4"]}'
        "]}\n"
        "Contract rules:\n"
        "- Emit non-empty 'reasoning' BEFORE 'ops'. Carefully verify numbers, thresholds, experiment outcomes, and [NEW/UPDATED] findings against every prior P* stance.\n"
        "- Decide EVERY prior alias P1..P{n} exactly once via keep, revise, or retire.\n"
        "- keep: use whenever the prior stance, quantitative values, conditions, and conclusion still match current findings and supported_by resolves to current grounded F* aliases. When nothing changed, keep every valid position and keep 'reason' very brief (3-6 words, e.g. 'unchanged').\n"
        "- revise: REQUIRED whenever any current finding (especially [NEW/UPDATED] findings) contradicts the prior stance, updates thresholds/timelines/configs, or reports an executed test/experiment replacing an earlier claim that something is untested, unverified, or not yet run (even if overall risk direction stays the same).\n"
        "- retire: use ONLY when a prior position's topic or backing source was withdrawn/obsoleted and no stance on it should remain. NEVER retire positions whose supporting findings are still present and consistent.\n"
        "- Only cite current F* finding aliases present below.\n\n"
        f"===== PRIOR POSITIONS ({len(prior_by_alias)}) =====\n"
        + "\n".join(pos_lines)
        + "\n\n===== CURRENT GROUNDED FINDINGS =====\n"
        + "\n".join(finding_lines)
        + "\n"
    ).replace("P{n}", f"P{len(prior_by_alias)}")
    return prompt, prior_by_alias, f_alias_to_id, findings_by_id


def _validate_targeted_op(
    op: dict[str, Any],
    *,
    action: str,
    prior_by_alias: dict[str, Position],
    seen_aliases: set[str],
    f_alias_to_id: dict[str, str],
    findings_by_id: dict[str, StudyFinding],
    errors: list[str],
) -> DeltaOperation | None:
    alias = str(op.get("alias") or "").strip()
    if alias not in prior_by_alias:
        errors.append(f"unknown alias {alias!r}")
        return None
    if alias in seen_aliases:
        errors.append(f"duplicate op for alias {alias!r}")
        return None
    seen_aliases.add(alias)
    reason = _text(op.get("reason"))
    if action in {"revise", "retire"} and not reason:
        errors.append(f"{action} {alias} requires a non-empty reason")
    if action == "retire":
        return DeltaOperation(action=action, alias=alias, reason=reason, payload=dict(op))
    raw_refs = op.get("supported_by")
    resolved, invalid = _resolve_finding_refs(
        raw_refs if raw_refs is not None else [],
        f_alias_to_id=f_alias_to_id,
        findings_by_id=findings_by_id,
    )
    if invalid:
        errors.append(f"{action} {alias} cites unknown or ungrounded finding(s): {invalid}")
    if not resolved:
        errors.append(f"{action} {alias} must cite at least one grounded current finding")
    changed_fields = _as_list(op.get("changed_fields"))
    if action == "revise" and not changed_fields:
        errors.append(f"revise {alias} must name changed_fields")
    return DeltaOperation(
        action=action,
        alias=alias,
        supported_by=resolved,
        changed_fields=changed_fields,
        reason=reason,
        payload=dict(op),
    )


def _validate_add_op(
    op: dict[str, Any],
    *,
    f_alias_to_id: dict[str, str],
    findings_by_id: dict[str, StudyFinding],
    errors: list[str],
) -> DeltaOperation | None:
    question = _text(op.get("question"))
    stance = _text(op.get("stance"))
    falsifier = _text(op.get("would_change_my_mind"))
    if not question or not stance or not falsifier:
        errors.append("add op requires non-empty question, stance, and would_change_my_mind")
    resolved, invalid = _resolve_finding_refs(
        op.get("supported_by") or [],
        f_alias_to_id=f_alias_to_id,
        findings_by_id=findings_by_id,
    )
    if invalid:
        errors.append(f"add op cites unknown or ungrounded finding(s): {invalid}")
    if not resolved:
        errors.append("add op must cite at least one grounded current finding")
    return DeltaOperation(
        action="add",
        supported_by=resolved,
        reason=_text(op.get("reason")),
        payload=dict(op),
    )


def validate_delta_response(
    parsed: dict[str, Any] | None,
    *,
    prior_by_alias: dict[str, Position],
    f_alias_to_id: dict[str, str],
    findings_by_id: dict[str, StudyFinding],
) -> tuple[str, list[DeltaOperation], list[str]]:
    """Validate model JSON response structure, aliases, and resolved citations."""
    errors: list[str] = []
    if not isinstance(parsed, dict):
        return "", [], ["reply must be a JSON object"]
    reasoning = str(parsed.get("reasoning") or "").strip()
    if not reasoning:
        errors.append("missing non-empty reasoning field")
    raw_ops = parsed.get("ops")
    if not isinstance(raw_ops, list):
        return reasoning, [], [*errors, "missing ops list"]

    seen_aliases: set[str] = set()
    ops: list[DeltaOperation] = []
    for item in raw_ops:
        if not isinstance(item, dict):
            errors.append("each entry in ops must be a JSON object")
            continue
        action = str(item.get("action") or "").strip().lower()
        if action not in _VALID_ACTIONS:
            errors.append(f"invalid action {action!r}")
            continue
        if action == "add":
            op = _validate_add_op(
                item,
                f_alias_to_id=f_alias_to_id,
                findings_by_id=findings_by_id,
                errors=errors,
            )
        else:
            op = _validate_targeted_op(
                item,
                action=action,
                prior_by_alias=prior_by_alias,
                seen_aliases=seen_aliases,
                f_alias_to_id=f_alias_to_id,
                findings_by_id=findings_by_id,
                errors=errors,
            )
        if op is not None:
            ops.append(op)

    missing = sorted(set(prior_by_alias) - seen_aliases)
    if missing:
        errors.append(f"missing decision for prior position(s): {missing}")
    return reasoning, ops, errors


def _apply_revision(
    prior: Position,
    op: DeltaOperation,
    *,
    result: StudyResult,
    corpus: CorpusStore,
    as_of_date: date,
) -> Position:
    payload = op.payload
    cited = list(op.supported_by)
    docs, roots = provenance_for(cited, result, corpus)
    return Position(
        question=prior.question,
        stance=_text(payload.get("stance")) or prior.stance,
        reasoning=_text(payload.get("reasoning")) or prior.reasoning,
        would_change_my_mind=_text(payload.get("would_change_my_mind")) or prior.would_change_my_mind,
        supported_by=cited,
        unresolved_dissent=_text(payload.get("unresolved_dissent"))
        if "unresolved_dissent" in payload
        else prior.unresolved_dissent,
        confidence_basis=_text(payload.get("confidence_basis")) or prior.confidence_basis,
        likelihood=_from_vocabulary(payload.get("likelihood"), LIKELIHOOD_BANDS) or prior.likelihood,
        confidence=_from_vocabulary(payload.get("confidence"), CONFIDENCE_LEVELS) or prior.confidence,
        resolution=_from_vocabulary(payload.get("resolution"), RESOLUTIONS) or prior.resolution,
        supporting_documents=docs,
        distinct_roots=roots,
        publisher_recorded_sources=recorded_publisher_sources(cited, result, corpus),
        falsifier_resolution_criterion=(
            _text(payload.get("falsifier_resolution_criterion")) or prior.falsifier_resolution_criterion
        ),
        falsifier_resolution_date=(
            _iso_date(payload.get("falsifier_resolution_date"), not_before=as_of_date)
            or prior.falsifier_resolution_date
        ),
    )


def _apply_add(
    op: DeltaOperation,
    *,
    result: StudyResult,
    corpus: CorpusStore,
    as_of_date: date,
) -> Position:
    payload = op.payload
    cited = list(op.supported_by)
    docs, roots = provenance_for(cited, result, corpus)
    return Position(
        question=_text(payload.get("question")),
        stance=_text(payload.get("stance")),
        reasoning=_text(payload.get("reasoning")),
        would_change_my_mind=_text(payload.get("would_change_my_mind")),
        supported_by=cited,
        unresolved_dissent=_text(payload.get("unresolved_dissent")),
        confidence_basis=_text(payload.get("confidence_basis")),
        likelihood=_from_vocabulary(payload.get("likelihood"), LIKELIHOOD_BANDS),
        confidence=_from_vocabulary(payload.get("confidence"), CONFIDENCE_LEVELS),
        resolution=_from_vocabulary(payload.get("resolution"), RESOLUTIONS) or "single",
        supporting_documents=docs,
        distinct_roots=roots,
        publisher_recorded_sources=recorded_publisher_sources(cited, result, corpus),
        falsifier_resolution_criterion=_text(payload.get("falsifier_resolution_criterion")),
        falsifier_resolution_date=_iso_date(payload.get("falsifier_resolution_date"), not_before=as_of_date),
    )


def _materialize_delta_positions(
    ops: Sequence[DeltaOperation],
    *,
    prior_by_alias: dict[str, Position],
    findings_by_id: dict[str, StudyFinding],
    result: StudyResult,
    corpus: CorpusStore,
    effective_date: date,
) -> tuple[list[Position], list[str], dict[str, str], dict[str, str], list[str]]:
    final_positions: list[Position] = []
    kept_threads: list[str] = []
    revised_threads: dict[str, str] = {}
    retired_threads: dict[str, str] = {}
    added_threads: list[str] = []

    for op in ops:
        if op.action == "keep":
            copied = deepcopy(prior_by_alias[op.alias])
            if not copied.supported_by or any(fid not in findings_by_id for fid in copied.supported_by):
                copied.supported_by = list(op.supported_by)
                copied.supporting_documents, copied.distinct_roots = provenance_for(copied.supported_by, result, corpus)
            final_positions.append(copied)
            kept_threads.append(position_thread_id(copied.question))
        elif op.action == "revise":
            updated = _apply_revision(
                prior_by_alias[op.alias],
                op,
                result=result,
                corpus=corpus,
                as_of_date=effective_date,
            )
            tid = position_thread_id(updated.question)
            final_positions.append(updated)
            revised_threads[tid] = f"{op.reason} [fields: {', '.join(op.changed_fields)}]"
        elif op.action == "retire":
            tid = position_thread_id(prior_by_alias[op.alias].question)
            retired_threads[tid] = op.reason
        elif op.action == "add":
            added = _apply_add(op, result=result, corpus=corpus, as_of_date=effective_date)
            final_positions.append(added)
            added_threads.append(position_thread_id(added.question))
    return final_positions, kept_threads, revised_threads, retired_threads, added_threads


async def delta_rebrief(
    *,
    expert_name: str,
    prior_brief: ExpertBrief,
    prior_positions: Sequence[Position],
    result: StudyResult,
    corpus: CorpusStore,
    completion: BriefCompletion,
    domain: str = "",
    as_of_date: date | None = None,
) -> DeltaRebriefResult:
    """Reconcile prior positions against fresh study via delta ops with one retry."""
    effective_date = as_of_date or _utc_today()
    prompt, prior_by_alias, f_alias_to_id, findings_by_id = build_delta_prompt(
        expert_name=expert_name,
        domain=domain,
        prior_positions=prior_positions,
        result=result,
    )

    last_errors: list[str] = []
    reasoning = ""
    ops: list[DeltaOperation] = []
    attempts = 0
    for attempt in (1, 2):
        attempts = attempt
        active_prompt = (
            prompt
            if attempt == 1
            else (
                prompt
                + "\nYour previous response failed validation with these errors:\n"
                + "\n".join(f"- {err}" for err in last_errors)
                + "\nFix every listed error and return valid JSON ONLY."
            )
        )
        raw = await completion(active_prompt)
        parsed, parse_err = extract_json_object(raw)
        if parsed is None:
            last_errors = [f"invalid JSON ({parse_err})"]
            continue
        reasoning, ops, errors = validate_delta_response(
            parsed,
            prior_by_alias=prior_by_alias,
            f_alias_to_id=f_alias_to_id,
            findings_by_id=findings_by_id,
        )
        if not errors:
            last_errors = []
            break
        last_errors = errors

    if last_errors:
        raise DeltaRebriefError(
            f"Delta re-brief failed validation after {attempts} attempt(s): {'; '.join(last_errors)}",
            validation_errors=last_errors,
        )

    final_positions, kept_threads, revised_threads, retired_threads, added_threads = _materialize_delta_positions(
        ops,
        prior_by_alias=prior_by_alias,
        findings_by_id=findings_by_id,
        result=result,
        corpus=corpus,
        effective_date=effective_date,
    )

    fresh_brief = ExpertBrief(
        expert_name=expert_name,
        orientation=prior_brief.orientation,
        orientation_statements=deepcopy(prior_brief.orientation_statements),
        positions=final_positions,
        state=deepcopy(prior_brief.state),
        key_quantities=list(prior_brief.key_quantities),
        anticipated_questions=deepcopy(prior_brief.anticipated_questions),
        common_failures=list(prior_brief.common_failures),
        credibility=build_credibility(corpus),
        finding_titles={f.finding_id: f.title for f in result.findings if f.finding_id},
        generated_from_findings=len(result.findings),
        study_fingerprint=study_fingerprint(result),
        limitations=list(result.limitations),
    )
    if corpus.entries:
        fresh_brief.freshness_receipt = build_freshness_receipt(
            fresh_brief,
            study=result,
            entries=list(corpus.entries.values()),
        ).to_dict()

    return DeltaRebriefResult(
        brief=fresh_brief,
        reasoning=reasoning,
        kept_threads=kept_threads,
        revised_threads=revised_threads,
        retired_threads=retired_threads,
        added_threads=added_threads,
        operations=ops,
        attempts=attempts,
    )


__all__ = [
    "DELTA_REBRIEF_SCHEMA_VERSION",
    "DeltaOperation",
    "DeltaRebriefError",
    "DeltaRebriefResult",
    "build_delta_prompt",
    "delta_rebrief",
    "validate_delta_response",
]
