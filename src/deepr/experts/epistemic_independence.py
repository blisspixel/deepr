"""Cross-expert epistemic independence and staleness-divergence analyzer ($0)."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from deepr.experts.belief_replacement_guard import resolve_corpus_entry, resolve_current_successor
from deepr.experts.belief_support import canonical_url_source_key
from deepr.experts.beliefs import BeliefStore
from deepr.experts.consult_context import load_brief, load_study
from deepr.experts.corpus_store import CorpusEntry, CorpusStore
from deepr.experts.expert_layout import part_in
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.profile_store import ExpertStore

EPISTEMIC_INDEPENDENCE_SCHEMA_VERSION = "deepr-epistemic-independence-v1"
EPISTEMIC_INDEPENDENCE_KIND = "deepr.expert.epistemic_independence"
MAX_EXPERTS_INDEPENDENCE = 16

_URL_SCHEME_RE = re.compile(r"^[a-z][a-z0-9+.\-]*://", re.IGNORECASE)
_SHA256_RE = re.compile(r"^[a-f0-9]{64}$")


def _extract_origin_from_entry(entry: CorpusEntry, active_sha: str) -> str:
    for candidate in (entry.url, entry.origin_key):
        text = str(candidate or "").strip()
        if text and _URL_SCHEME_RE.match(text):
            url_key = canonical_url_source_key(text)
            if url_key:
                return url_key
    return f"sha256:{active_sha}"


def canonicalize_source_ref(raw_ref: str, corpus: CorpusStore | None) -> dict[str, Any] | None:
    """Resolve one source reference or corpus hash into canonical origin metadata ($0)."""
    token = str(raw_ref or "").strip()
    if not token or any(ch.isspace() for ch in token):
        return None
    if token.lower().startswith(("conflicting:", "attribution:")):
        return None

    if corpus is not None:
        entry = resolve_corpus_entry(token, corpus.entries)
        if entry is not None:
            is_replaced = not entry.is_active
            succ = resolve_current_successor(entry.sha256, corpus.entries) if is_replaced else entry.sha256
            active_sha = succ or entry.sha256
            active_entry = corpus.entries.get(active_sha, entry)
            return {
                "raw_ref": token,
                "origin": _extract_origin_from_entry(active_entry, active_sha),
                "cited_sha": entry.sha256,
                "active_sha": active_sha,
                "is_replaced": is_replaced,
            }

    if _URL_SCHEME_RE.match(token):
        url_key = canonical_url_source_key(token)
        if url_key is None:
            return None
        return {
            "raw_ref": token,
            "origin": url_key,
            "cited_sha": None,
            "active_sha": None,
            "is_replaced": False,
        }

    norm = token.lower()
    if norm.startswith("corpus:") or norm.startswith("sha256:"):
        bare = norm.split(":", 1)[1].strip()
        if _SHA256_RE.fullmatch(bare):
            return {
                "raw_ref": token,
                "origin": f"sha256:{bare}",
                "cited_sha": bare,
                "active_sha": bare,
                "is_replaced": False,
            }
    if _SHA256_RE.fullmatch(norm):
        return {
            "raw_ref": token,
            "origin": f"sha256:{norm}",
            "cited_sha": norm,
            "active_sha": norm,
            "is_replaced": False,
        }
    return {
        "raw_ref": token,
        "origin": norm,
        "cited_sha": None,
        "active_sha": None,
        "is_replaced": False,
    }


def _collect_brief_and_belief_refs(exp_dir: Path, canonical_name: str) -> list[str]:
    raw_refs: list[str] = []
    beliefs_dir = exp_dir / "beliefs"
    if (beliefs_dir / "beliefs.json").is_file() or beliefs_dir.is_dir():
        store = BeliefStore(canonical_name, storage_dir=beliefs_dir, read_only=True)
        for belief in store.beliefs.values():
            raw_refs.extend(str(ref) for ref in (belief.supporting_refs or ()))

    brief = load_brief(part_in(exp_dir, "hold_current"))
    study = load_study(part_in(exp_dir, "noticed"))
    if brief is not None:
        findings_by_id = {f.finding_id: f for f in (study.findings if study is not None else ()) if f.finding_id}
        for pos in brief.positions:
            raw_refs.extend(str(ref) for ref in (getattr(pos, "evidence_refs", ()) or ()))
            for fid in getattr(pos, "supported_by", ()) or ():
                finding = findings_by_id.get(fid)
                if finding is not None:
                    raw_refs.extend(f"sha256:{sha}" for sha in (finding.corpus_shas or ()) if sha)
    elif study is not None:
        for finding in study.findings:
            raw_refs.extend(f"sha256:{sha}" for sha in (finding.corpus_shas or ()) if sha)
    return raw_refs


def _collect_perspective_refs(canonical_name: str, perspectives: Sequence[Mapping[str, Any]] | None) -> list[str]:
    if not perspectives:
        return []
    refs: list[str] = []
    target = canonical_name.casefold()
    for item in perspectives:
        name = str(item.get("expert_name") or item.get("name") or "").strip().casefold()
        if name != target:
            continue
        for key in ("evidence_refs", "sources", "cited_shas"):
            values = item.get(key)
            if isinstance(values, list):
                refs.extend(str(v) for v in values if v)
    return refs


def _load_expert_citations(
    expert_name: str,
    *,
    base_path: Path | None,
    perspectives: Sequence[Mapping[str, Any]] | None,
) -> tuple[str, list[dict[str, Any]]]:
    store = ExpertStore(str(base_path) if base_path is not None else None, create=False)
    profile = store.load(expert_name, persist_migration=False)
    canonical_name = profile.name if profile is not None else expert_name.strip()
    exp_dir = canonical_expert_dir(canonical_name, base_path)
    corpus_dir = exp_dir / "corpus"
    corpus = (
        CorpusStore(canonical_name, storage_dir=corpus_dir, use_index_lock=False)
        if (corpus_dir / "index.jsonl").is_file()
        else None
    )

    raw_refs = _collect_brief_and_belief_refs(exp_dir, canonical_name)
    raw_refs.extend(_collect_perspective_refs(canonical_name, perspectives))

    seen: set[tuple[str, str | None, bool]] = set()
    citations: list[dict[str, Any]] = []
    for raw in raw_refs:
        parsed = canonicalize_source_ref(raw, corpus)
        if parsed is None:
            continue
        dedup_key = (str(parsed["origin"]), parsed["cited_sha"], bool(parsed["is_replaced"]))
        if dedup_key in seen:
            continue
        seen.add(dedup_key)
        citations.append(parsed)
    return canonical_name, citations


def _pairwise_jaccard(origins_by_expert: Mapping[str, set[str]]) -> list[dict[str, Any]]:
    names = sorted(origins_by_expert)
    pairs: list[dict[str, Any]] = []
    for i, left in enumerate(names):
        for right in names[i + 1 :]:
            s_left = origins_by_expert[left]
            s_right = origins_by_expert[right]
            shared = sorted(s_left & s_right)
            union = s_left | s_right
            jaccard = round(len(shared) / len(union), 6) if union else 0.0
            pairs.append(
                {
                    "experts": [left, right],
                    "shared_origin_count": len(shared),
                    "union_origin_count": len(union),
                    "jaccard": jaccard,
                    "shared_origins": shared,
                }
            )
    return pairs


def _detect_staleness_divergence(citations_by_expert: Mapping[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    names = sorted(citations_by_expert)
    divergences: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str, str]] = set()
    for left in names:
        stale_left = [c for c in citations_by_expert[left] if c["is_replaced"] and c["active_sha"]]
        if not stale_left:
            continue
        for right in names:
            if left == right:
                continue
            active_right = {
                str(c["active_sha"]) for c in citations_by_expert[right] if not c["is_replaced"] and c["active_sha"]
            }
            for item in stale_left:
                active_sha = str(item["active_sha"])
                if active_sha in active_right:
                    key = (left, right, str(item["cited_sha"]), active_sha)
                    if key in seen:
                        continue
                    seen.add(key)
                    divergences.append(
                        {
                            "stale_expert": left,
                            "current_expert": right,
                            "stale_sha": str(item["cited_sha"]),
                            "active_sha": active_sha,
                            "origin": str(item["origin"]),
                        }
                    )
    return divergences


def analyze_expert_independence(
    expert_names: Sequence[str],
    *,
    base_path: Path | None = None,
    perspectives: Sequence[Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Measure cross-expert evidence independence, echo corroboration, and version skew ($0)."""
    requested = [str(name or "").strip() for name in expert_names if str(name or "").strip()]
    if not requested:
        raise ValueError("At least one expert name is required.")
    if len(requested) > MAX_EXPERTS_INDEPENDENCE:
        raise ValueError(f"Cannot analyze more than {MAX_EXPERTS_INDEPENDENCE} experts at once.")

    citations_by_expert: dict[str, list[dict[str, Any]]] = {}
    for name in requested:
        canonical, cites = _load_expert_citations(name, base_path=base_path, perspectives=perspectives)
        if canonical not in citations_by_expert:
            citations_by_expert[canonical] = cites

    origins_by_expert: dict[str, set[str]] = {}
    origin_holders: dict[str, list[str]] = {}
    raw_citation_count = 0
    for expert in sorted(citations_by_expert):
        origins = {str(item["origin"]) for item in citations_by_expert[expert]}
        origins_by_expert[expert] = origins
        raw_citation_count += len(origins)
        for origin in origins:
            origin_holders.setdefault(origin, []).append(expert)

    effective_origins = len(origin_holders)
    independence_ratio = round(effective_origins / raw_citation_count, 6) if raw_citation_count > 0 else 1.0
    echo_origins = [
        {"origin": origin, "experts": holders, "count": len(holders)}
        for origin, holders in sorted(origin_holders.items())
        if len(holders) >= 2
    ]

    return {
        "schema_version": EPISTEMIC_INDEPENDENCE_SCHEMA_VERSION,
        "kind": EPISTEMIC_INDEPENDENCE_KIND,
        "writes_canonical_state": False,
        "cost_usd": 0.0,
        "semantic_verdict": False,
        "experts_analyzed": sorted(citations_by_expert),
        "raw_citation_count": raw_citation_count,
        "effective_independent_origins": effective_origins,
        "independence_ratio": independence_ratio,
        "echo_corroboration_origins": echo_origins,
        "pairwise_origin_jaccard": _pairwise_jaccard(origins_by_expert),
        "staleness_divergence_pairs": _detect_staleness_divergence(citations_by_expert),
        "per_expert_origin_counts": {name: len(origins) for name, origins in sorted(origins_by_expert.items())},
    }


_canonicalize_ref = canonicalize_source_ref

__all__ = [
    "EPISTEMIC_INDEPENDENCE_KIND",
    "EPISTEMIC_INDEPENDENCE_SCHEMA_VERSION",
    "MAX_EXPERTS_INDEPENDENCE",
    "analyze_expert_independence",
    "canonicalize_source_ref",
]
