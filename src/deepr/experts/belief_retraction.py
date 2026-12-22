"""Deterministic ATMS-style source-retraction blast-radius analyzer ($0)."""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from deepr.experts.belief_support import trust_ceiling
from deepr.experts.beliefs import Belief, BeliefStore
from deepr.experts.consult_context import load_brief, load_study
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.epistemic_independence import canonicalize_source_ref
from deepr.experts.expert_layout import part_in
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.profile_store import ExpertStore

RETRACTION_IMPACT_SCHEMA_VERSION = "deepr-belief-retraction-impact-v1"
RETRACTION_IMPACT_KIND = "deepr.expert.retraction_impact"
MAX_RETRACTED_SOURCES = 32
_JUSTIFICATION_EDGE_TYPES = frozenset({"supports", "enables", "derived_from"})


def _load_corpus(exp_dir: Path, canonical_name: str) -> CorpusStore | None:
    corpus_dir = exp_dir / "corpus"
    if not (corpus_dir / "index.jsonl").is_file():
        return None
    return CorpusStore(canonical_name, storage_dir=corpus_dir, use_index_lock=False)


def _load_belief_store(exp_dir: Path, canonical_name: str) -> BeliefStore | None:
    beliefs_dir = exp_dir / "beliefs"
    if not ((beliefs_dir / "beliefs.json").is_file() or beliefs_dir.is_dir()):
        return None
    return BeliefStore(canonical_name, storage_dir=beliefs_dir, read_only=True)


def _entry_origins(sha: str, entry: Any, corpus: CorpusStore) -> set[str]:
    origins: set[str] = set()
    parsed_entry = canonicalize_source_ref(sha, corpus)
    if parsed_entry is not None:
        origins.add(str(parsed_entry["origin"]))
    for candidate in (entry.url, entry.origin_key):
        parsed_cand = canonicalize_source_ref(candidate, None)
        if parsed_cand is not None:
            origins.add(str(parsed_cand["origin"]))
    return origins


def _expand_corpus_targets(
    corpus: CorpusStore,
    target_origins: set[str],
    target_shas: set[str],
) -> None:
    """Fixed-point sweep over corpus entries for symmetric replacement-chain resolution."""
    changed = True
    while changed:
        changed = False
        for sha, entry in corpus.entries.items():
            entry_origins = _entry_origins(sha, entry, corpus)
            superseded = str(getattr(entry, "superseded_by", "") or "")
            matched = bool(
                (entry_origins & target_origins) or (sha in target_shas) or (superseded and superseded in target_shas)
            )
            if not matched:
                continue
            new_origins = entry_origins - target_origins
            if new_origins:
                target_origins.update(new_origins)
                changed = True
            if sha not in target_shas:
                target_shas.add(sha)
                changed = True
            if superseded and superseded not in target_shas:
                target_shas.add(superseded)
                changed = True


def _resolve_target_sources(
    retracted_sources: Sequence[str],
    corpus: CorpusStore | None,
) -> tuple[list[dict[str, Any]], set[str], set[str]]:
    cleaned = [str(item or "").strip() for item in retracted_sources if str(item or "").strip()]
    if not cleaned:
        raise ValueError("At least one retracted source identifier or URL is required.")
    if len(cleaned) > MAX_RETRACTED_SOURCES:
        raise ValueError(f"Cannot analyze more than {MAX_RETRACTED_SOURCES} retracted sources at once.")

    targets: list[dict[str, Any]] = []
    target_origins: set[str] = set()
    target_shas: set[str] = set()
    for raw in cleaned:
        parsed = canonicalize_source_ref(raw, corpus)
        if parsed is None:
            raise ValueError(f"Invalid source reference: {raw!r}")
        targets.append(parsed)
        target_origins.add(str(parsed["origin"]))
        for key in ("cited_sha", "active_sha"):
            sha = parsed.get(key)
            if isinstance(sha, str) and sha:
                target_shas.add(sha)

    if corpus is not None:
        _expand_corpus_targets(corpus, target_origins, target_shas)

    return targets, target_origins, target_shas


def _matches_retracted(
    parsed: Mapping[str, Any],
    target_origins: set[str],
    target_shas: set[str],
) -> bool:
    if str(parsed["origin"]) in target_origins:
        return True
    cited = parsed.get("cited_sha")
    active = parsed.get("active_sha")
    return (isinstance(cited, str) and cited in target_shas) or (isinstance(active, str) and active in target_shas)


def _partition_refs(
    refs: Sequence[str],
    corpus: CorpusStore | None,
    target_origins: set[str],
    target_shas: set[str],
) -> tuple[list[str], list[str]]:
    retracted_origins: list[str] = []
    surviving_origins: list[str] = []
    seen_retracted: set[str] = set()
    seen_surviving: set[str] = set()
    for raw in refs:
        parsed = canonicalize_source_ref(str(raw), corpus)
        if parsed is None:
            continue
        origin = str(parsed["origin"])
        if _matches_retracted(parsed, target_origins, target_shas):
            if origin not in seen_retracted:
                seen_retracted.add(origin)
                retracted_origins.append(origin)
        elif origin not in seen_surviving:
            seen_surviving.add(origin)
            surviving_origins.append(origin)
    return retracted_origins, surviving_origins


def _build_justification_graph(
    belief_store: BeliefStore,
) -> tuple[dict[str, set[str]], list[dict[str, Any]]]:
    active_ids = set(belief_store.beliefs)
    children: dict[str, set[str]] = {bid: set() for bid in active_ids}
    contradict_edges: list[dict[str, Any]] = []
    seen_edges: set[tuple[str, str, str]] = set()

    for bid in sorted(active_ids):
        for edge in belief_store.edges_for(bid):
            ekey = edge.key()
            if ekey in seen_edges:
                continue
            seen_edges.add(ekey)
            if edge.src_id not in active_ids or edge.dst_id not in active_ids:
                continue
            if edge.edge_type == "contradicts":
                contradict_edges.append(
                    {
                        "src_id": edge.src_id,
                        "dst_id": edge.dst_id,
                        "provenance": list(edge.provenance),
                    }
                )
            elif edge.edge_type == "derived_from":
                # derived_from points child -> parent (src derived from dst).
                children[edge.dst_id].add(edge.src_id)
            elif edge.edge_type in _JUSTIFICATION_EDGE_TYPES:
                # supports / enables point parent -> child (src justifies dst).
                children[edge.src_id].add(edge.dst_id)

    return children, contradict_edges


def _bfs_dependency_paths(
    seeds: Iterable[str],
    children: Mapping[str, set[str]],
) -> dict[str, list[str]]:
    paths: dict[str, list[str]] = {}
    queue: deque[str] = deque()
    for seed in sorted(seeds):
        paths[seed] = [seed]
        queue.append(seed)
    while queue:
        curr = queue.popleft()
        curr_path = paths[curr]
        for nxt in sorted(children.get(curr, ())):
            if nxt not in paths:
                paths[nxt] = [*curr_path, nxt]
                queue.append(nxt)
    return paths


def _surviving_origin_closures(
    direct_surviving: Mapping[str, list[str]],
    children: Mapping[str, set[str]],
) -> dict[str, set[str]]:
    """Propagate each non-retracted ground origin along active justification edges."""
    closures: dict[str, set[str]] = {bid: set() for bid in children}
    origin_seeds: dict[str, list[str]] = {}
    for bid, origins in direct_surviving.items():
        for origin in origins:
            origin_seeds.setdefault(origin, []).append(bid)

    for origin, seeds in sorted(origin_seeds.items()):
        visited: set[str] = set()
        queue: deque[str] = deque()
        for seed in sorted(seeds):
            visited.add(seed)
            closures.setdefault(seed, set()).add(origin)
            queue.append(seed)
        while queue:
            curr = queue.popleft()
            for nxt in sorted(children.get(curr, ())):
                if nxt not in visited:
                    visited.add(nxt)
                    closures.setdefault(nxt, set()).add(origin)
                    queue.append(nxt)
    return closures


def _belief_record(
    belief: Belief,
    *,
    path: list[str],
    direct_retracted: list[str],
    direct_surviving: list[str],
    transitive_surviving: set[str],
) -> dict[str, Any]:
    total_direct = len(set(direct_retracted) | set(direct_surviving))
    surviving_direct_count = len(direct_surviving)
    before_ceil = trust_ceiling(belief.trust_class, total_direct)
    after_ceil = trust_ceiling(belief.trust_class, surviving_direct_count)
    return {
        "belief_id": belief.id,
        "claim": belief.claim,
        "trust_class": belief.trust_class,
        "direct_retracted_origins": list(direct_retracted),
        "direct_surviving_origins": list(direct_surviving),
        "surviving_closure_origins": sorted(transitive_surviving),
        "dependency_path": path,
        "trust_ceiling_before": before_ceil,
        "trust_ceiling_after": after_ceil,
        "trust_ceiling_dropped": after_ceil < before_ceil,
    }


def _classify_positions(
    exp_dir: Path,
    corpus: CorpusStore | None,
    target_origins: set[str],
    target_shas: set[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int]:
    brief = load_brief(part_in(exp_dir, "hold_current"))
    if brief is None:
        return [], [], 0
    study = load_study(part_in(exp_dir, "noticed"))
    findings_by_id = {f.finding_id: f for f in (study.findings if study is not None else ()) if f.finding_id}

    ungrounded: list[dict[str, Any]] = []
    degraded: list[dict[str, Any]] = []
    unaffected_count = 0
    for pos in brief.positions:
        refs: list[str] = [str(ref) for ref in (getattr(pos, "evidence_refs", ()) or ())]
        for fid in getattr(pos, "supported_by", ()) or ():
            finding = findings_by_id.get(fid)
            if finding is not None:
                refs.extend(f"sha256:{sha}" for sha in (finding.corpus_shas or ()) if sha)
        retracted, surviving = _partition_refs(refs, corpus, target_origins, target_shas)
        if not retracted:
            unaffected_count += 1
            continue
        item = {
            "question": getattr(pos, "question", ""),
            "topic": getattr(pos, "topic", "") or getattr(pos, "id", ""),
            "stance": getattr(pos, "stance", ""),
            "retracted_origins": retracted,
            "surviving_origins": surviving,
        }
        if surviving:
            degraded.append(item)
        else:
            ungrounded.append(item)
    return ungrounded, degraded, unaffected_count


def analyze_retraction_impact(
    expert_name: str,
    retracted_sources: Sequence[str],
    *,
    base_path: Path | None = None,
) -> dict[str, Any]:
    """Compute dependency-directed blast radius of retracting sources at $0 (read-only)."""
    store = ExpertStore(str(base_path) if base_path is not None else None, create=False)
    profile = store.load(expert_name, persist_migration=False)
    if profile is None:
        raise FileNotFoundError(f"Expert '{expert_name}' not found")
    canonical_name = profile.name
    exp_dir = canonical_expert_dir(canonical_name, base_path)

    corpus = _load_corpus(exp_dir, canonical_name)
    targets, target_origins, target_shas = _resolve_target_sources(retracted_sources, corpus)
    belief_store = _load_belief_store(exp_dir, canonical_name)

    retracted_beliefs: list[dict[str, Any]] = []
    degraded_beliefs: list[dict[str, Any]] = []
    ungrounded_ids: set[str] = set()
    total_beliefs = 0
    unaffected_belief_count = 0
    affected_contradictions: list[dict[str, Any]] = []

    if belief_store is not None:
        total_beliefs = len(belief_store.beliefs)
        children, contradict_edges = _build_justification_graph(belief_store)
        direct_retracted: dict[str, list[str]] = {}
        direct_surviving: dict[str, list[str]] = {}
        for bid, belief in belief_store.beliefs.items():
            ret, surv = _partition_refs(belief.supporting_refs or [], corpus, target_origins, target_shas)
            direct_retracted[bid] = ret
            direct_surviving[bid] = surv

        retracted_paths = _bfs_dependency_paths((bid for bid, r in direct_retracted.items() if r), children)
        surviving_closures = _surviving_origin_closures(direct_surviving, children)

        for bid in sorted(belief_store.beliefs):
            path = retracted_paths.get(bid)
            if path is None:
                unaffected_belief_count += 1
                continue
            closure = surviving_closures.get(bid, set())
            record = _belief_record(
                belief_store.beliefs[bid],
                path=path,
                direct_retracted=direct_retracted[bid],
                direct_surviving=direct_surviving[bid],
                transitive_surviving=closure,
            )
            if closure:
                degraded_beliefs.append(record)
            else:
                ungrounded_ids.add(bid)
                retracted_beliefs.append(record)

        for c_edge in contradict_edges:
            hit = [eid for eid in (c_edge["src_id"], c_edge["dst_id"]) if eid in ungrounded_ids]
            if hit:
                affected_contradictions.append({**c_edge, "ungrounded_endpoints": hit})

    ungrounded_pos, degraded_pos, unaffected_pos = _classify_positions(exp_dir, corpus, target_origins, target_shas)

    return {
        "schema_version": RETRACTION_IMPACT_SCHEMA_VERSION,
        "kind": RETRACTION_IMPACT_KIND,
        "contract": {
            "read_only": True,
            "writes_canonical_state": False,
            "semantic_verdict": False,
            "cost_usd": 0.0,
        },
        "expert_name": canonical_name,
        "retracted_sources": targets,
        "resolved_retracted_corpus_shas": sorted(target_shas),
        "summary": {
            "total_beliefs": total_beliefs,
            "retracted_ungrounded_count": len(retracted_beliefs),
            "degraded_partial_support_count": len(degraded_beliefs),
            "unaffected_belief_count": unaffected_belief_count,
            "retracted_ungrounded_position_count": len(ungrounded_pos),
            "degraded_position_count": len(degraded_pos),
            "unaffected_position_count": unaffected_pos,
            "affected_contradiction_count": len(affected_contradictions),
        },
        "retracted_ungrounded_beliefs": retracted_beliefs,
        "degraded_beliefs": degraded_beliefs,
        "retracted_ungrounded_positions": ungrounded_pos,
        "degraded_positions": degraded_pos,
        "affected_contradictions": affected_contradictions,
    }


__all__ = [
    "MAX_RETRACTED_SOURCES",
    "RETRACTION_IMPACT_KIND",
    "RETRACTION_IMPACT_SCHEMA_VERSION",
    "analyze_retraction_impact",
]
