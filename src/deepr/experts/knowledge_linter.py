"""Read-only $0 diff-oriented linter over retained expert knowledge stores.

Inspects an expert's canonical stores (BeliefStore, CorpusStore, StudyResult,
ExpertBrief, PositionLedger) and reports structural, temporal, and provenance
defects alongside a reviewable proposed diff pack. Makes no model calls and
writes no canonical state.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from deepr.experts.belief_replacement_guard import resolve_corpus_entry, resolve_current_successor
from deepr.experts.beliefs import BeliefStore
from deepr.experts.brief_attribution import orientation_statements
from deepr.experts.brief_contracts import ExpertBrief
from deepr.experts.brief_freshness import evaluate_brief_freshness
from deepr.experts.consult_context import load_brief, load_study
from deepr.experts.consult_support import bind_study
from deepr.experts.corpus_store import CorpusEntry, CorpusStore
from deepr.experts.expert_layout import part_in
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.playbooks import (
    STATUS_DEPRECATED,
    STATUS_REVIEWED,
    PlaybookUnreadableError,
    ProceduralPlaybook,
    load_playbooks,
)
from deepr.experts.study_contracts import StudyResult

KNOWLEDGE_LINT_SCHEMA_VERSION = "deepr-knowledge-lint-v1"
KNOWLEDGE_LINT_KIND = "deepr.expert.knowledge_lint"


@dataclass(frozen=True)
class LintFinding:
    """One structural or provenance defect found during knowledge linting."""

    code: str
    severity: str
    target_kind: str
    target_id: str
    message: str
    proposed_action: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "severity": self.severity,
            "target_kind": self.target_kind,
            "target_id": self.target_id,
            "message": self.message,
            "proposed_action": self.proposed_action,
            "details": dict(self.details),
        }


@dataclass(frozen=True)
class KnowledgeLintReport:
    """Deterministic, read-only lint report and reviewable diff pack."""

    expert_name: str
    findings: tuple[LintFinding, ...]
    summary: dict[str, Any]

    @property
    def ok(self) -> bool:
        return not any(item.severity == "error" for item in self.findings)

    def to_dict(self) -> dict[str, Any]:
        counts_by_code: dict[str, int] = {}
        counts_by_severity: dict[str, int] = {"error": 0, "warning": 0, "info": 0}
        for item in self.findings:
            counts_by_code[item.code] = counts_by_code.get(item.code, 0) + 1
            counts_by_severity[item.severity] = counts_by_severity.get(item.severity, 0) + 1
        return {
            "schema_version": KNOWLEDGE_LINT_SCHEMA_VERSION,
            "kind": KNOWLEDGE_LINT_KIND,
            "expert_name": self.expert_name,
            "ok": self.ok,
            "cost_usd": 0.0,
            "writes_canonical_state": False,
            "summary": dict(self.summary),
            "counts_by_code": dict(sorted(counts_by_code.items())),
            "counts_by_severity": counts_by_severity,
            "findings": [item.to_dict() for item in self.findings],
            "proposed_diff_pack": [
                {
                    "code": item.code,
                    "target_kind": item.target_kind,
                    "target_id": item.target_id,
                    "proposed_action": item.proposed_action,
                    "requires_review": True,
                }
                for item in self.findings
            ],
        }


def _lint_belief_edges(store: BeliefStore, live_ids: set[str]) -> list[LintFinding]:
    findings: list[LintFinding] = []
    for edge in sorted(store.edges.values(), key=lambda item: (item.edge_type, item.src_id, item.dst_id)):
        missing = [bid for bid in (edge.src_id, edge.dst_id) if bid not in live_ids]
        if missing:
            findings.append(
                LintFinding(
                    code="dangling_edge",
                    severity="error",
                    target_kind="edge",
                    target_id=f"{edge.edge_type}:{edge.src_id}->{edge.dst_id}",
                    message=f"Edge references missing or archived belief endpoint(s): {', '.join(missing)}.",
                    proposed_action="Re-link or retire the edge during reviewed graph maintenance.",
                    details={"missing_belief_ids": missing},
                )
            )
        if edge.temporal_contexts and any(not ctx.get("observed_at") for ctx in edge.temporal_contexts):
            findings.append(
                LintFinding(
                    code="missing_observation_timestamp",
                    severity="warning",
                    target_kind="edge",
                    target_id=f"{edge.edge_type}:{edge.src_id}->{edge.dst_id}",
                    message="Temporal edge context is missing observed_at timestamp.",
                    proposed_action="Backfill observed_at from retained revision provenance or mark unknown.",
                )
            )
    return findings


def _superseded_action(
    old_sha: str, entry: CorpusEntry, entries_by_sha: dict[str, CorpusEntry]
) -> tuple[str, dict[str, Any]]:
    successor = resolve_current_successor(old_sha, entries_by_sha)
    if successor:
        action = f"Re-verify belief against replacement source {successor[:12]}."
    else:
        action = f"Inspect replacement chain from {entry.superseded_by[:12]}; no active current source is recorded."
    details = {"old_sha256": old_sha, "superseded_by": entry.superseded_by, "current_successor": successor}
    return action, details


def _lint_belief_store(store: BeliefStore | None, entries_by_sha: dict[str, CorpusEntry]) -> list[LintFinding]:
    if store is None:
        return []
    findings: list[LintFinding] = []
    live_ids = set(store.beliefs)

    for belief in sorted(store.beliefs.values(), key=lambda item: item.id):
        if not belief.supporting_refs:
            findings.append(
                LintFinding(
                    code="orphan_belief",
                    severity="warning",
                    target_kind="belief",
                    target_id=belief.id,
                    message="Active belief has no recorded evidence references.",
                    proposed_action="Attach retained source/report evidence or archive the belief after review.",
                )
            )
        if belief.contradictions_with:
            findings.append(
                LintFinding(
                    code="unresolved_contradiction",
                    severity="warning",
                    target_kind="belief",
                    target_id=belief.id,
                    message=f"Active belief contradicts {len(belief.contradictions_with)} belief(s).",
                    proposed_action="Review both claims and either resolve, qualify scope, or record explicit dissent.",
                    details={"contradicts": list(belief.contradictions_with)},
                )
            )
        for ref in belief.supporting_refs:
            entry = resolve_corpus_entry(str(ref), entries_by_sha)
            if entry is not None and entry.superseded_by:
                action, details = _superseded_action(entry.sha256, entry, entries_by_sha)
                findings.append(
                    LintFinding(
                        code="superseded_source_citation",
                        severity="warning",
                        target_kind="belief",
                        target_id=belief.id,
                        message=f"Belief cites superseded corpus source {entry.sha256[:12]}.",
                        proposed_action=action,
                        details=details,
                    )
                )

    findings.extend(_lint_belief_edges(store, live_ids))
    return findings


def _lint_corpus(entries: dict[str, CorpusEntry], corpus_dir: Path | None) -> list[LintFinding]:
    findings: list[LintFinding] = []
    for sha, entry in sorted(entries.items()):
        if entry.is_active and not entry.fetched_at:
            findings.append(
                LintFinding(
                    code="missing_source_observation_time",
                    severity="info",
                    target_kind="corpus_entry",
                    target_id=sha,
                    message=f"Retained source {sha[:12]} has no fetched_at observation timestamp.",
                    proposed_action="Record observation timestamp when re-retaining or auditing the source.",
                )
            )
        if corpus_dir is not None and entry.is_active:
            body_path = corpus_dir / "sources" / sha[:2] / f"{sha}.md"
            if not body_path.is_file():
                findings.append(
                    LintFinding(
                        code="missing_retained_bytes",
                        severity="error",
                        target_kind="corpus_entry",
                        target_id=sha,
                        message=f"Corpus index references {sha[:12]} whose retained text file is missing.",
                        proposed_action="Re-retain the original source bytes or supersede the broken index entry.",
                    )
                )
    return findings


def _lint_study(study: StudyResult | None, entries_by_sha: dict[str, CorpusEntry]) -> list[LintFinding]:
    if study is None:
        return []
    findings: list[LintFinding] = []
    for finding in sorted(study.findings, key=lambda item: item.finding_id):
        if finding.ungrounded_anchor_count > 0:
            findings.append(
                LintFinding(
                    code="unmatched_finding_anchor",
                    severity="warning",
                    target_kind="finding",
                    target_id=finding.finding_id,
                    message=f"Finding has {finding.ungrounded_anchor_count} unmatched anchor excerpt(s).",
                    proposed_action="Re-read retained source passage and correct or drop unmatched quotes.",
                )
            )
        for sha in finding.corpus_shas:
            entry = entries_by_sha.get(sha)
            if entry is None:
                findings.append(
                    LintFinding(
                        code="missing_finding_source",
                        severity="error",
                        target_kind="finding",
                        target_id=finding.finding_id,
                        message=f"Finding references missing corpus source {sha[:12]}.",
                        proposed_action="Retain missing source or rebuild study against active corpus.",
                        details={"missing_sha256": sha},
                    )
                )
            elif entry.superseded_by:
                successor = resolve_current_successor(sha, entries_by_sha)
                action = (
                    f"Re-study against replacement source {successor[:12]}."
                    if successor
                    else f"Inspect replacement chain from {entry.superseded_by[:12]}; no active current source is recorded."
                )
                findings.append(
                    LintFinding(
                        code="superseded_source_citation",
                        severity="warning",
                        target_kind="finding",
                        target_id=finding.finding_id,
                        message=f"Finding cites superseded corpus source {sha[:12]}.",
                        proposed_action=action,
                        details={
                            "old_sha256": sha,
                            "superseded_by": entry.superseded_by,
                            "current_successor": successor,
                        },
                    )
                )
    return findings


def _lint_brief(
    brief: ExpertBrief | None,
    study: StudyResult | None,
    entries_by_sha: dict[str, CorpusEntry] | None = None,
    belief_store: BeliefStore | None = None,
) -> list[LintFinding]:
    if brief is None:
        return []
    findings: list[LintFinding] = []
    findings_by_id = {f.finding_id: f for f in study.findings if f.finding_id} if study is not None else {}
    binding = bind_study(brief, study) if study is not None else "missing_study"
    if binding != "matched":
        findings.append(
            LintFinding(
                code="brief_study_binding_mismatch",
                severity="warning",
                target_kind="brief",
                target_id=brief.expert_name,
                message=f"Brief study binding is {binding!r} instead of 'matched'.",
                proposed_action="Rebuild brief from the active study after review.",
                details={"binding": binding},
            )
        )
    for position in brief.positions:
        missing_ids = [fid for fid in position.supported_by if fid not in findings_by_id]
        if missing_ids:
            findings.append(
                LintFinding(
                    code="unresolved_position_citation",
                    severity="error",
                    target_kind="position",
                    target_id=position.question,
                    message=f"Position cites {len(missing_ids)} finding(s) absent from the loaded study.",
                    proposed_action="Rebuild brief or repair finding references before relying on this position.",
                    details={"missing_finding_ids": missing_ids},
                )
            )
    for stmt in orientation_statements(brief.orientation, brief.orientation_statements):
        missing_ids = [fid for fid in stmt.supported_by if fid not in findings_by_id]
        if missing_ids:
            findings.append(
                LintFinding(
                    code="unresolved_orientation_citation",
                    severity="warning",
                    target_kind="orientation",
                    target_id=stmt.text[:80],
                    message=f"Orientation statement cites {len(missing_ids)} missing finding(s).",
                    proposed_action="Re-derive orientation statements from current study findings.",
                    details={"missing_finding_ids": missing_ids},
                )
            )
    if brief.freshness_receipt:
        verdict = evaluate_brief_freshness(
            brief,
            study=study,
            entries=list((entries_by_sha or {}).values()),
            belief_store=belief_store,
        )
        if not verdict.usable_for_current:
            findings.append(
                LintFinding(
                    code="stale_brief_evidence",
                    severity="warning",
                    target_kind="brief",
                    target_id=brief.study_fingerprint or brief.expert_name,
                    message=f"Brief freshness guard reports {verdict.status}: {'; '.join(verdict.reasons)}",
                    proposed_action="Fall back to retained sources for current advice or re-study and re-brief.",
                    details={
                        "status": verdict.status,
                        "withdrawn_sources": list(verdict.withdrawn_sources),
                        "superseded_sources": list(verdict.superseded_sources),
                        "added_in_scope_sources": list(verdict.added_in_scope_sources),
                        "revised_beliefs": list(verdict.revised_beliefs),
                    },
                )
            )
    return findings


def _is_sha256_ref(value: str) -> bool:
    return len(value) == 64 and all(ch in "0123456789abcdef" for ch in value)


def _lint_one_playbook(pb: ProceduralPlaybook, entries_by_sha: dict[str, CorpusEntry]) -> list[LintFinding]:
    if pb.status == STATUS_DEPRECATED:
        return []
    findings: list[LintFinding] = []
    for ref in pb.source_refs:
        if not _is_sha256_ref(ref):
            continue
        entry = entries_by_sha.get(ref)
        if entry is None:
            findings.append(
                LintFinding(
                    code="playbook_missing_corpus_source",
                    severity="error",
                    target_kind="playbook",
                    target_id=pb.playbook_id,
                    message=f"Playbook '{pb.title}' cites missing corpus source {ref[:12]}.",
                    proposed_action="Retain missing source or revise/deprecate the playbook after review.",
                    details={"missing_sha256": ref},
                )
            )
        elif entry.superseded_by:
            successor = resolve_current_successor(ref, entries_by_sha)
            action = (
                f"Re-verify procedure against replacement source {successor[:12]}."
                if successor
                else f"Inspect replacement chain from {entry.superseded_by[:12]}; no active current source is recorded."
            )
            findings.append(
                LintFinding(
                    code="playbook_superseded_source",
                    severity="warning",
                    target_kind="playbook",
                    target_id=pb.playbook_id,
                    message=f"Playbook '{pb.title}' cites superseded corpus source {ref[:12]}.",
                    proposed_action=action,
                    details={"old_sha256": ref, "superseded_by": entry.superseded_by, "current_successor": successor},
                )
            )
    if pb.status == STATUS_REVIEWED and not pb.counterexamples:
        findings.append(
            LintFinding(
                code="reviewed_playbook_missing_counterexamples",
                severity="info",
                target_kind="playbook",
                target_id=pb.playbook_id,
                message=f"Reviewed playbook '{pb.title}' records no counterexamples or scope limits.",
                proposed_action="Document boundary cases where this procedure does not apply.",
            )
        )
    return findings


def _lint_playbooks(
    playbooks: Sequence[ProceduralPlaybook] | None,
    entries_by_sha: dict[str, CorpusEntry],
    playbook_error: str | None = None,
) -> list[LintFinding]:
    if playbook_error:
        return [
            LintFinding(
                code="playbook_store_unreadable",
                severity="error",
                target_kind="playbooks",
                target_id="playbooks.json",
                message=playbook_error,
                proposed_action="Repair or restore playbooks.json from canonical backup before relying on playbooks.",
            )
        ]
    findings: list[LintFinding] = []
    for pb in sorted(playbooks or (), key=lambda item: item.playbook_id):
        findings.extend(_lint_one_playbook(pb, entries_by_sha))
    return findings


def lint_expert_state(
    *,
    expert_name: str,
    belief_store: BeliefStore | None = None,
    corpus_entries: dict[str, CorpusEntry] | None = None,
    corpus_dir: Path | None = None,
    study: StudyResult | None = None,
    brief: ExpertBrief | None = None,
    playbooks: Sequence[ProceduralPlaybook] | None = None,
    playbook_error: str | None = None,
) -> KnowledgeLintReport:
    """Run deterministic $0 structural and provenance lint checks over expert state."""
    entries = dict(corpus_entries or {})
    playbook_items = list(playbooks or ())
    findings = [
        *_lint_belief_store(belief_store, entries),
        *_lint_corpus(entries, corpus_dir),
        *_lint_study(study, entries),
        *_lint_brief(brief, study, entries_by_sha=entries, belief_store=belief_store),
        *_lint_playbooks(playbook_items, entries, playbook_error=playbook_error),
    ]
    summary = {
        "belief_count": len(belief_store.beliefs) if belief_store is not None else 0,
        "edge_count": len(belief_store.edges) if belief_store is not None else 0,
        "corpus_entries": len(entries),
        "study_findings": len(study.findings) if study is not None else 0,
        "brief_positions": len(brief.positions) if brief is not None else 0,
        "playbooks": len(playbook_items),
        "total_lint_findings": len(findings),
    }
    return KnowledgeLintReport(expert_name=expert_name, findings=tuple(findings), summary=summary)


def lint_expert_directory(expert_name: str, *, directory: Path | None = None) -> KnowledgeLintReport:
    """Load an expert's on-disk stores read-only and run ``lint_expert_state``."""
    root = Path(directory) if directory is not None else canonical_expert_dir(expert_name)
    beliefs_dir = root / "beliefs"
    belief_store = BeliefStore(expert_name, storage_dir=beliefs_dir, read_only=True) if beliefs_dir.is_dir() else None
    corpus_dir = root / "corpus"
    corpus_entries = CorpusStore(expert_name, storage_dir=corpus_dir).entries if corpus_dir.is_dir() else {}
    study = load_study(part_in(root, "noticed"))
    brief = load_brief(part_in(root, "hold_current"))
    playbooks: list[ProceduralPlaybook] = []
    playbook_error: str | None = None
    try:
        playbooks = load_playbooks(expert_name, directory=root)
    except PlaybookUnreadableError as exc:
        playbook_error = str(exc)
    return lint_expert_state(
        expert_name=expert_name,
        belief_store=belief_store,
        corpus_entries=corpus_entries,
        corpus_dir=corpus_dir if corpus_dir.is_dir() else None,
        study=study,
        brief=brief,
        playbooks=playbooks,
        playbook_error=playbook_error,
    )


__all__ = [
    "KNOWLEDGE_LINT_KIND",
    "KNOWLEDGE_LINT_SCHEMA_VERSION",
    "KnowledgeLintReport",
    "LintFinding",
    "lint_expert_directory",
    "lint_expert_state",
]
