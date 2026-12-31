"""Evidence-isolated research lane packets and durable handle synthesis (#394).

Provides compact, verifiable evidence packets for comparing a focused single
researcher against a two-lane evidence-isolated team (confirming lane +
contrary/exception lane) on top of Deepr's existing conversation takes (#386)
and MCP Tasks (#367) handles.

Integration boundary:
- Deepr owns experts, evidence packets, canonical-origin deduplication, source
  re-read verification, and reviewed learning.
- The calling harness owns scheduling; this module adds no second team
  coordinator, runtime, provider, or automatic expert memory writer.
- ``expert_updated`` and ``writes_canonical_state`` are always ``False``:
  worker notes never mutate canonical expert memory.
- Missing or interrupted lanes are never treated as negative evidence.
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any, Literal, get_args

from deepr.experts.corpus_store import CorpusEntry, CorpusStore, content_hash
from deepr.experts.edge_temporal import parse_iso_temporal

LANE_PACKET_SCHEMA_VERSION = "deepr-research-lane-packet-v1"
TEAM_RESULT_SCHEMA_VERSION = "deepr-research-team-result-v1"
DEFAULT_RESEARCH_MODE = "focused"

LaneRole = Literal["focused", "confirming", "contrary"]
LaneStatus = Literal["in_progress", "completed", "interrupted", "failed"]
TeamResultState = Literal["in_progress", "partial", "final", "failed"]


def _sha256_json(payload: Any) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class LaneEvidenceClaim:
    """One compact, locator-bound claim emitted by a research lane."""

    claim: str
    supporting_passage: str
    locator: str
    source_sha256: str
    source_url: str
    source_origin: str
    observed_at: str
    limits: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "claim": self.claim,
            "supporting_passage": self.supporting_passage,
            "locator": self.locator,
            "source_sha256": self.source_sha256,
            "source_url": self.source_url,
            "source_origin": self.source_origin,
            "observed_at": self.observed_at,
            "limits": self.limits,
        }


@dataclass(frozen=True)
class ResearchLaneInput:
    """Isolated worker input containing ONLY question, date/scope, role, and corpus manifest."""

    handle_id: str
    lane_id: str
    role: LaneRole
    question: str
    as_of: str
    scope: str
    source_manifest: tuple[dict[str, str], ...]
    isolated_from_peer_lanes: bool = True
    includes_chat_history: bool = False
    input_sha256: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "handle_id": self.handle_id,
            "lane_id": self.lane_id,
            "role": self.role,
            "question": self.question,
            "as_of": self.as_of,
            "scope": self.scope,
            "source_manifest": list(self.source_manifest),
            "isolated_from_peer_lanes": self.isolated_from_peer_lanes,
            "includes_chat_history": self.includes_chat_history,
            "input_sha256": self.input_sha256,
        }


def build_isolated_lane_input(
    *,
    handle_id: str,
    lane_id: str,
    role: LaneRole,
    question: str,
    as_of: str,
    scope: str,
    entries: Sequence[CorpusEntry],
) -> ResearchLaneInput:
    """Build an isolated worker brief excluding peer summaries and chat transcripts."""
    cutoff = parse_iso_temporal(as_of)
    if cutoff is None:
        raise ValueError("A valid observation cutoff is required")
    manifest = tuple(
        {
            "sha256": entry.sha256,
            "title": entry.title or entry.origin_key,
            "origin_key": entry.origin_key,
            "url": entry.url,
            "trust_class": entry.trust_class,
            "fetched_at": entry.fetched_at,
        }
        for entry in sorted(entries, key=lambda e: (e.fetched_at or "", e.sha256))
        if entry.sha256 and (observed := parse_iso_temporal(entry.fetched_at)) is not None and observed <= cutoff
    )
    digest = _sha256_json(
        {
            "handle_id": handle_id,
            "lane_id": lane_id,
            "role": role,
            "question": question,
            "as_of": as_of,
            "scope": scope,
            "source_manifest": list(manifest),
        }
    )
    return ResearchLaneInput(
        handle_id=handle_id,
        lane_id=lane_id,
        role=role,
        question=question,
        as_of=as_of,
        scope=scope,
        source_manifest=manifest,
        isolated_from_peer_lanes=True,
        includes_chat_history=False,
        input_sha256=digest,
    )


@dataclass(frozen=True)
class ResearchLanePacket:
    """Compact output packet returned by one worker lane."""

    lane_id: str
    role: LaneRole
    status: LaneStatus
    claims: tuple[LaneEvidenceClaim, ...] = ()
    conflicting_evidence: tuple[str, ...] = ()
    unchecked: tuple[str, ...] = ()
    unresolved_question: str = ""
    source_reads: tuple[str, ...] = ()
    model_calls: int = 0
    elapsed_ms: int = 0
    cost_usd: float = 0.0
    schema_version: str = LANE_PACKET_SCHEMA_VERSION
    input_sha256: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "lane_id": self.lane_id,
            "role": self.role,
            "status": self.status,
            **({"input_sha256": self.input_sha256} if self.input_sha256 else {}),
            "claims": [c.to_dict() for c in self.claims],
            "conflicting_evidence": list(self.conflicting_evidence),
            "unchecked": list(self.unchecked),
            "unresolved_question": self.unresolved_question,
            "source_reads": list(self.source_reads),
            "model_calls": self.model_calls,
            "elapsed_ms": self.elapsed_ms,
            "cost_usd": self.cost_usd,
        }


@dataclass(frozen=True)
class VerifiedEvidenceClaim:
    """One lane claim re-read and verified verbatim against retained source bytes."""

    lane_id: str
    role: LaneRole
    claim: str
    supporting_passage: str
    locator: str
    source_sha256: str
    canonical_content_hash: str
    source_url: str
    source_origin: str
    observed_at: str
    limits: str
    verified_by_reread: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "lane_id": self.lane_id,
            "role": self.role,
            "claim": self.claim,
            "supporting_passage": self.supporting_passage,
            "locator": self.locator,
            "source_sha256": self.source_sha256,
            "canonical_content_hash": self.canonical_content_hash,
            "source_url": self.source_url,
            "source_origin": self.source_origin,
            "observed_at": self.observed_at,
            "limits": self.limits,
            "verified_by_reread": self.verified_by_reread,
        }


def _timing_projection(mode: str, packets: Sequence[ResearchLanePacket], elapsed_ms: int) -> dict[str, Any]:
    """Keep packet time distinct from end-to-end host observation (#510)."""
    if type(elapsed_ms) is not int or elapsed_ms < 0:
        raise ValueError("Invalid projected lane duration")
    return {
        "elapsed_ms": elapsed_ms,  # Compatibility with v1 readers.
        "projected_elapsed_ms": elapsed_ms,
        "projection_basis": "sum_of_batch_maxima" if mode == "isolated_team" else "sum_of_lanes",
        "summed_lane_ms": sum(packet.elapsed_ms for packet in packets) if packets else None,
        "observed_wall_ms": None,
    }


@dataclass(frozen=True)
class ResearchTeamResult:
    """Structured result for one durable take/task handle (no transcript scraping)."""

    handle_id: str
    mode: str
    state: TeamResultState
    mcp_task_status: str
    take_state: str
    question: str
    completed_lanes: tuple[str, ...]
    incomplete_lanes: tuple[str, ...]
    unresolved_questions: tuple[str, ...]
    verified_claims: tuple[VerifiedEvidenceClaim, ...]
    rejected_unverified_claims: tuple[dict[str, Any], ...]
    conflicting_evidence: tuple[str, ...]
    unchecked: tuple[str, ...]
    independent_origin_hashes: tuple[str, ...]
    collapsed_syndicated_urls: dict[str, tuple[str, ...]]
    metrics: dict[str, Any]
    lane_packets: tuple[ResearchLanePacket, ...] = ()
    corpus_binding: str = ""
    lane_inputs: tuple[ResearchLaneInput, ...] = field(default=(), repr=False)
    resumed_from_partial: bool = False
    missing_lane_is_not_negative_evidence: bool = True
    expert_updated: bool = False
    writes_canonical_state: bool = False
    schema_version: str = TEAM_RESULT_SCHEMA_VERSION
    contract: dict[str, Any] = field(
        default_factory=lambda: {
            "default_mode": DEFAULT_RESEARCH_MODE,
            "expert_updated": False,
            "writes_canonical_state": False,
            "missing_lane_is_not_negative_evidence": True,
            "rereads_source_on_synthesis": True,
        }
    )

    @property
    def timing(self) -> dict[str, Any]:
        """Label even a legacy projection without inferring host concurrency."""
        return _timing_projection(self.mode, self.lane_packets, self.metrics["elapsed_ms"])

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "handle_id": self.handle_id,
            "mode": self.mode,
            "state": self.state,
            "mcp_task_status": self.mcp_task_status,
            "take_state": self.take_state,
            "question": self.question,
            "completed_lanes": list(self.completed_lanes),
            "incomplete_lanes": list(self.incomplete_lanes),
            "unresolved_questions": list(self.unresolved_questions),
            "verified_claims": [c.to_dict() for c in self.verified_claims],
            "rejected_unverified_claims": list(self.rejected_unverified_claims),
            "conflicting_evidence": list(self.conflicting_evidence),
            "unchecked": list(self.unchecked),
            "independent_origin_hashes": list(self.independent_origin_hashes),
            "independent_origin_count": len(self.independent_origin_hashes),
            "collapsed_syndicated_urls": {k: list(v) for k, v in sorted(self.collapsed_syndicated_urls.items())},
            "metrics": {**self.metrics, **self.timing},
            "resumed_from_partial": self.resumed_from_partial,
            "missing_lane_is_not_negative_evidence": self.missing_lane_is_not_negative_evidence,
            "expert_updated": self.expert_updated,
            "writes_canonical_state": self.writes_canonical_state,
            "contract": dict(self.contract),
        }


def _classify_team_state(packets: Sequence[ResearchLanePacket]) -> tuple[TeamResultState, str, str]:
    completed = [p for p in packets if p.status == "completed"]
    in_progress = [p for p in packets if p.status == "in_progress"]
    interrupted = [p for p in packets if p.status == "interrupted"]
    failed = [p for p in packets if p.status == "failed"]

    if packets and len(completed) == len(packets):
        return "final", "completed", "ready_for_review"
    if completed and (in_progress or interrupted or failed):
        return "partial", "working" if in_progress else "input_required", "running"
    if in_progress:
        return "in_progress", "working", "running"
    if interrupted:
        return "partial", "input_required", "running"
    return "failed", "failed", "failed"


def _reread_verify_claims(
    packets: Sequence[ResearchLanePacket],
    corpus: CorpusStore,
) -> tuple[list[VerifiedEvidenceClaim], list[dict[str, Any]], dict[str, set[str]], int]:
    verified: list[VerifiedEvidenceClaim] = []
    rejected: list[dict[str, Any]] = []
    urls_by_content_hash: dict[str, set[str]] = {}
    reread_count = 0

    for packet in packets:
        if packet.status != "completed":
            continue
        for claim in packet.claims:
            sha = claim.source_sha256
            raw_text = corpus.read(sha) if sha in corpus.entries else None
            reread_count += 1
            if raw_text is None:
                rejected.append({**claim.to_dict(), "lane_id": packet.lane_id, "reason": "source_bytes_missing"})
                continue
            canon_hash = content_hash(raw_text)
            if canon_hash != sha:
                rejected.append({**claim.to_dict(), "lane_id": packet.lane_id, "reason": "source_digest_mismatch"})
                continue
            passage = claim.supporting_passage.strip()
            if not passage or passage not in raw_text:
                rejected.append({**claim.to_dict(), "lane_id": packet.lane_id, "reason": "passage_not_found_on_reread"})
                continue
            urls_by_content_hash.setdefault(canon_hash, set()).add(
                claim.source_url or claim.source_origin or claim.source_sha256
            )
            entry = corpus.entries[sha]
            if (entry.sha256, entry.url, entry.origin_key, entry.fetched_at) != (
                sha,
                claim.source_url,
                claim.source_origin,
                claim.observed_at,
            ):
                rejected.append({**claim.to_dict(), "lane_id": packet.lane_id, "reason": "source_metadata_mismatch"})
                continue
            verified.append(
                VerifiedEvidenceClaim(
                    lane_id=packet.lane_id,
                    role=packet.role,
                    claim=claim.claim,
                    supporting_passage=passage,
                    locator=claim.locator,
                    source_sha256=claim.source_sha256,
                    canonical_content_hash=canon_hash,
                    source_url=claim.source_url,
                    source_origin=claim.source_origin,
                    observed_at=claim.observed_at,
                    limits=claim.limits,
                    verified_by_reread=True,
                )
            )
    # Mirror URLs are reported aliases, never separate evidence. A rejected
    # alias alone must not create an independent origin.
    bound_hashes = {claim.canonical_content_hash for claim in verified}
    aliases = {key: value for key, value in urls_by_content_hash.items() if key in bound_hashes}
    return verified, rejected, aliases, reread_count


def _independent_origin_count(verified: Sequence[VerifiedEvidenceClaim]) -> int:
    """Count origins behind the verified claims, not copies of them.

    Identical bytes under two addresses are one source. Two retained
    revisions of one origin are also one source: the same publisher saying
    a thing twice does not corroborate it.
    """
    parent: dict[tuple[str, str], tuple[str, str]] = {}

    def find(node: tuple[str, str]) -> tuple[str, str]:
        parent.setdefault(node, node)
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    for claim in verified:
        content = ("content", claim.canonical_content_hash)
        origin = ("origin", claim.source_origin or claim.source_url or claim.source_sha256)
        parent[find(content)] = find(origin)
    return len({find(("content", claim.canonical_content_hash)) for claim in verified})


def _collect_unresolved(packets: Sequence[ResearchLanePacket], question: str) -> tuple[list[str], list[str], list[str]]:
    completed_ids: list[str] = []
    incomplete_ids: list[str] = []
    unresolved_questions: list[str] = []
    for packet in packets:
        if packet.status == "completed":
            completed_ids.append(packet.lane_id)
        else:
            incomplete_ids.append(packet.lane_id)
            q = (
                packet.unresolved_question.strip()
                or f"Unresolved {packet.role} lane ({packet.lane_id}) for: {question}"
            )
            if q not in unresolved_questions:
                unresolved_questions.append(q)
    return completed_ids, incomplete_ids, unresolved_questions


def _checked_packets(packets: Sequence[ResearchLanePacket], coordinator_calls: int) -> None:
    if type(coordinator_calls) is not int or coordinator_calls < 0:
        raise ValueError("Invalid coordinator call count")
    seen: set[str] = set()
    for packet in packets:
        if packet.role not in get_args(LaneRole) or packet.status not in get_args(LaneStatus):
            raise ValueError("Invalid lane role or status")
        if not isinstance(packet.lane_id, str) or not packet.lane_id.strip() or packet.lane_id in seen:
            raise ValueError("Each lane must have a distinct nonempty ID")
        seen.add(packet.lane_id)
        if any(type(n) is not int or n < 0 for n in (packet.model_calls, packet.elapsed_ms)):
            raise ValueError("Invalid lane usage")
        if type(packet.cost_usd) not in (int, float) or not 0 <= packet.cost_usd <= sys.float_info.max:
            raise ValueError("Invalid lane cost")


def _corpus_binding(corpus: CorpusStore) -> str:
    return _sha256_json([corpus.expert_name, str(corpus.root.resolve())])


def _validate_assignment(
    packet: ResearchLanePacket, task: ResearchLaneInput, corpus: CorpusStore, handle_id: str, question: str
) -> None:
    """Recompute the host assignment from retained metadata before accepting worker output."""
    if (task.handle_id, task.question, task.role) != (handle_id, question, packet.role):
        raise ValueError("Wrong research assignment")
    if not task.isolated_from_peer_lanes or task.includes_chat_history or task.input_sha256 != packet.input_sha256:
        raise ValueError("Stale or unbound research assignment")
    allowed = {row["sha256"] for row in task.source_manifest}
    if not allowed.issubset(corpus.entries):
        raise ValueError("Assigned source missing from the expert")
    expected = build_isolated_lane_input(
        handle_id=handle_id,
        lane_id=packet.lane_id,
        role=packet.role,
        question=question,
        as_of=task.as_of,
        scope=task.scope,
        entries=[corpus.entries[sha] for sha in sorted(allowed)],
    )
    if expected != task:
        raise ValueError("Research assignment changed since dispatch")
    if not set(packet.source_reads).issubset(allowed) or any(
        claim.source_sha256 not in allowed for claim in packet.claims
    ):
        raise ValueError("Research lane used an unassigned source")


def _check_assignments(
    packets: Sequence[ResearchLanePacket],
    inputs: Sequence[ResearchLaneInput],
    corpus: CorpusStore,
    handle_id: str,
    question: str,
) -> None:
    if not inputs and not any(packet.input_sha256 for packet in packets):
        return  # Legacy diagnostic callers supplied no host assignment.
    by_lane = {task.lane_id: task for task in inputs}
    if len(by_lane) != len(inputs) or set(by_lane) != {packet.lane_id for packet in packets}:
        raise ValueError("Missing or duplicate research assignment")
    for packet in packets:
        _validate_assignment(packet, by_lane[packet.lane_id], corpus, handle_id, question)


def synthesize_research_handle(
    *,
    handle_id: str,
    mode: str,
    question: str,
    packets: Sequence[ResearchLanePacket],
    corpus: CorpusStore,
    lane_inputs: Sequence[ResearchLaneInput] = (),
    coordinator_calls: int = 0,
    resumed_from_partial: bool = False,
) -> ResearchTeamResult:
    """Synthesize compact lane packets on one durable handle with source re-read and origin dedup."""
    _checked_packets(packets, coordinator_calls)
    _check_assignments(packets, lane_inputs, corpus, handle_id, question)
    ordered = tuple(sorted(packets, key=lambda p: p.lane_id))
    state, mcp_status, take_state = _classify_team_state(ordered)
    verified, rejected, urls_by_hash, reread_count = _reread_verify_claims(ordered, corpus)
    completed_ids, incomplete_ids, unresolved = _collect_unresolved(ordered, question)

    all_reads = [sha for packet in ordered for sha in packet.source_reads]
    unique_reads = set(all_reads)
    duplicated_reads = len(all_reads) - len(unique_reads)
    total_model_calls = sum(p.model_calls for p in ordered) + coordinator_calls
    elapsed_ms = (
        max((p.elapsed_ms for p in ordered), default=0)
        if mode == "isolated_team"
        else sum(p.elapsed_ms for p in ordered)
    )
    try:
        total_cost = round(sum(p.cost_usd for p in ordered), 6)
        if not math.isfinite(total_cost):
            raise ValueError("Invalid total lane cost")
    except OverflowError as exc:
        raise ValueError("Invalid total lane cost") from exc

    conflicts: list[str] = []
    unchecked: list[str] = []
    for packet in ordered:
        for item in packet.conflicting_evidence:
            if item not in conflicts:
                conflicts.append(item)
        for item in packet.unchecked:
            if item not in unchecked:
                unchecked.append(item)
    if state == "partial":
        unchecked.append(f"Incomplete lane(s) {', '.join(incomplete_ids)}: missing lane is not negative evidence.")

    collapsed = {h: tuple(sorted(urls)) for h, urls in urls_by_hash.items() if len(urls) > 1}
    metrics = {
        "assignments_checked": bool(lane_inputs),
        "coordinator_effort_calls": coordinator_calls,
        "worker_model_calls": sum(p.model_calls for p in ordered),
        "total_model_calls": total_model_calls,
        "total_source_reads": len(all_reads),
        "unique_source_reads": len(unique_reads),
        "duplicated_reads": duplicated_reads,
        "synthesis_rereads": reread_count,
        **_timing_projection(mode, ordered, elapsed_ms),
        "total_cost_usd": total_cost,
        "verified_claim_count": len(verified),
        "rejected_claim_count": len(rejected),
        "independent_origin_count": (origin_count := _independent_origin_count(verified)),
        "same_origin_revisions": len(urls_by_hash) - origin_count,
        "collapsed_syndicated_copies": sum(len(v) - 1 for v in collapsed.values()),
    }

    return ResearchTeamResult(
        handle_id=handle_id,
        mode=mode,
        state=state,
        mcp_task_status=mcp_status,
        take_state=take_state,
        question=question,
        completed_lanes=tuple(completed_ids),
        incomplete_lanes=tuple(incomplete_ids),
        unresolved_questions=tuple(unresolved),
        verified_claims=tuple(verified),
        rejected_unverified_claims=tuple(rejected),
        conflicting_evidence=tuple(conflicts),
        unchecked=tuple(unchecked),
        independent_origin_hashes=tuple(sorted(urls_by_hash)),
        collapsed_syndicated_urls=collapsed,
        metrics=metrics,
        lane_packets=ordered,
        lane_inputs=tuple(lane_inputs),
        corpus_binding=_corpus_binding(corpus),
        resumed_from_partial=resumed_from_partial,
    )


def resume_research_handle(
    prior: ResearchTeamResult,
    resumed_packets: Sequence[ResearchLanePacket],
    *,
    corpus: CorpusStore,
    additional_coordinator_calls: int = 0,
) -> ResearchTeamResult:
    """Apply incremental work to incomplete lanes only, preserving prior usage."""
    if prior.state not in ("partial", "in_progress") or not resumed_packets:
        raise ValueError("Resume requires new work on an unfinished handle")
    if prior.corpus_binding != _corpus_binding(corpus):
        raise ValueError("Cannot resume using a different expert corpus")
    _checked_packets(resumed_packets, additional_coordinator_calls)
    by_lane = {p.lane_id: p for p in prior.lane_packets}
    for packet in resumed_packets:
        old = by_lane.get(packet.lane_id)
        if old is None or old.role != packet.role or old.status == "completed":
            raise ValueError("Resume requires an existing unfinished lane with the same role")
        by_lane[packet.lane_id] = replace(
            packet,
            model_calls=old.model_calls + packet.model_calls,
            elapsed_ms=old.elapsed_ms + packet.elapsed_ms,
            cost_usd=old.cost_usd + packet.cost_usd,
            source_reads=old.source_reads + packet.source_reads,
        )
    prior_coord = int(prior.metrics.get("coordinator_effort_calls", 0) or 0)
    result = synthesize_research_handle(
        handle_id=prior.handle_id,
        mode=prior.mode,
        question=prior.question,
        packets=list(by_lane.values()),
        lane_inputs=prior.lane_inputs,
        corpus=corpus,
        coordinator_calls=prior_coord + additional_coordinator_calls,
        resumed_from_partial=True,
    )
    # Separate batches run in sequence, even when each batch has parallel lanes.
    elapsed = [packet.elapsed_ms for packet in resumed_packets]
    elapsed_ms = max(elapsed) if prior.mode == "isolated_team" else sum(elapsed)
    return replace(
        result,
        metrics={
            **result.metrics,
            **_timing_projection(prior.mode, result.lane_packets, prior.timing["projected_elapsed_ms"] + elapsed_ms),
            "synthesis_rereads": prior.metrics["synthesis_rereads"] + result.metrics["synthesis_rereads"],
        },
    )


HandoffDisposition = Literal["admissible_packet", "declined", "limited_coverage"]


@dataclass(frozen=True)
class PeerHandoffQuestion:
    """One bounded peer referral question about an apparent contradiction (#418)."""

    handoff_id: str
    from_expert: str
    to_expert: str
    question: str
    as_of: str
    parent_budget_usd: float = 0.0
    scope: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "handoff_id": self.handoff_id,
            "from_expert": self.from_expert,
            "to_expert": self.to_expert,
            "question": self.question,
            "as_of": self.as_of,
            "parent_budget_usd": self.parent_budget_usd,
            "scope": self.scope,
        }


@dataclass(frozen=True)
class PeerHandoffReply:
    """Bounded peer reply without shared writable state or extra spend."""

    handoff_id: str
    responder_expert: str
    disposition: HandoffDisposition
    claims: tuple[LaneEvidenceClaim, ...] = ()
    coverage_note: str = ""
    model_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "handoff_id": self.handoff_id,
            "responder_expert": self.responder_expert,
            "disposition": self.disposition,
            "claims": [c.to_dict() for c in self.claims],
            "coverage_note": self.coverage_note,
            "model_calls": self.model_calls,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "cost_usd": self.cost_usd,
        }


def _verify_handoff_claim(
    claim: LaneEvidenceClaim,
    *,
    cutoff: datetime,
    to_corpus: CorpusStore,
    markers: Sequence[str],
    seen_hashes: set[str],
) -> tuple[bool, dict[str, Any], bool]:
    combined = f"{claim.claim}\n{claim.supporting_passage}\n{claim.source_origin}"
    if any(marker in combined for marker in markers):
        return False, {**claim.to_dict(), "reason": "private_marker_blocked"}, False
    obs = parse_iso_temporal(claim.observed_at)
    if obs is None or obs > cutoff:
        return False, {**claim.to_dict(), "reason": "post_cutoff_or_undated"}, False
    sha = claim.source_sha256.strip().lower()
    raw = to_corpus.read_verified(sha) if sha in to_corpus.entries else None
    if raw is None or claim.supporting_passage.strip() not in raw:
        return False, {**claim.to_dict(), "reason": "reread_verification_failed"}, False
    canon = content_hash(raw)
    is_dup = canon in seen_hashes
    seen_hashes.add(canon)
    return True, {**claim.to_dict(), "canonical_content_hash": canon, "duplicate_of_prior_origin": is_dup}, not is_dup


def validate_peer_handoff(
    request: PeerHandoffQuestion,
    reply: PeerHandoffReply,
    *,
    to_corpus: CorpusStore,
    private_markers: Sequence[str] = (),
    shared_origin_hashes: set[str] | None = None,
) -> dict[str, Any]:
    """Validate one peer referral packet against cutoff, private boundaries, and origin dedup."""
    if not request.from_expert.strip() or not request.to_expert.strip() or request.from_expert == request.to_expert:
        raise ValueError("Peer handoff requires distinct source and target experts")
    if reply.handoff_id != request.handoff_id or reply.responder_expert != request.to_expert:
        raise ValueError("Peer handoff reply does not match request owner")
    if reply.disposition not in get_args(HandoffDisposition) or reply.cost_usd < 0:
        raise ValueError("Invalid handoff disposition or negative cost")
    if reply.cost_usd > request.parent_budget_usd + 1e-9:
        raise ValueError("Peer handoff exceeded parent allowance")
    cutoff = parse_iso_temporal(request.as_of)
    if cutoff is None:
        raise ValueError("Peer handoff requires a valid ISO as_of cutoff")

    markers = [m for m in private_markers if m]
    verified: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    seen_hashes = set(shared_origin_hashes or set())
    new_independent_origins = 0

    for claim in reply.claims:
        ok, item, is_new = _verify_handoff_claim(
            claim, cutoff=cutoff, to_corpus=to_corpus, markers=markers, seen_hashes=seen_hashes
        )
        if ok:
            verified.append(item)
            new_independent_origins += int(is_new)
        else:
            rejected.append(item)

    return {
        "handoff_id": request.handoff_id,
        "from_expert": request.from_expert,
        "to_expert": request.to_expert,
        "disposition": reply.disposition,
        "coverage_note": reply.coverage_note,
        "verified_claims": verified,
        "rejected_claims": rejected,
        "reread_count": len(reply.claims),
        "new_independent_origins": new_independent_origins,
        "default_research_mode": DEFAULT_RESEARCH_MODE,
        "writes_canonical_state": False,
        "metrics": {
            "model_calls": reply.model_calls,
            "input_tokens": reply.input_tokens,
            "output_tokens": reply.output_tokens,
            "cost_usd": reply.cost_usd,
        },
    }


__all__ = [
    "DEFAULT_RESEARCH_MODE",
    "LANE_PACKET_SCHEMA_VERSION",
    "TEAM_RESULT_SCHEMA_VERSION",
    "HandoffDisposition",
    "LaneEvidenceClaim",
    "LaneRole",
    "LaneStatus",
    "PeerHandoffQuestion",
    "PeerHandoffReply",
    "ResearchLaneInput",
    "ResearchLanePacket",
    "ResearchTeamResult",
    "TeamResultState",
    "VerifiedEvidenceClaim",
    "build_isolated_lane_input",
    "resume_research_handle",
    "synthesize_research_handle",
    "validate_peer_handoff",
]
