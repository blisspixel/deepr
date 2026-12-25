"""Read-only $0 separation report for draft evidence graph vs canonical TKG (#481)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from deepr.experts.consult_support import bind_study
from deepr.experts.corpus_store import CorpusStore
from deepr.experts.expert_layout import canonical_expert_dir, evidence_graph_in, part_in
from deepr.security.output_safety import sanitize_host_facing_payload

MEMORY_LIFECYCLE_SCHEMA_VERSION = "deepr-memory-lifecycle-v1"


def _read_json(path: Path, root: Path) -> tuple[Any, str]:
    if not path.exists():
        return None, "missing"
    if path.is_symlink():
        return None, "corrupt"
    try:
        resolved = path.resolve()
        root_resolved = root.resolve()
        if resolved != root_resolved and root_resolved not in resolved.parents:
            return None, "corrupt"
        return json.loads(path.read_text(encoding="utf-8")), "present"
    except (OSError, ValueError, TypeError):
        return None, "corrupt"


def _inspect_corpus(root: Path, expert_name: str) -> dict[str, Any]:
    corpus_root = root / "corpus"
    index_path = corpus_root / "index.jsonl"
    if not index_path.exists():
        return {
            "status": "missing",
            "source_count": 0,
            "verified_bytes": 0,
            "missing_hashes": [],
            "duplicate_origins": 0,
        }
    try:
        store = CorpusStore(expert_name, storage_dir=corpus_root)
        entries = list(store.entries.values())
    except Exception:
        return {
            "status": "corrupt",
            "source_count": 0,
            "verified_bytes": 0,
            "missing_hashes": [],
            "duplicate_origins": 0,
        }
    verified_bytes = 0
    missing_hashes: list[str] = []
    origin_counts: dict[str, int] = {}
    for entry in entries:
        origin_counts[entry.origin_key] = origin_counts.get(entry.origin_key, 0) + 1
        text = store.read_verified(entry.sha256)
        if text is None:
            missing_hashes.append(entry.sha256[:12])
        else:
            verified_bytes += len(text.encode("utf-8"))
    dup_origins = sum(max(0, count - 1) for count in origin_counts.values())
    status = "corrupt" if missing_hashes else ("present" if entries else "empty")
    return {
        "status": status,
        "source_count": len(entries),
        "verified_bytes": verified_bytes,
        "missing_hashes": missing_hashes,
        "duplicate_origins": dup_origins,
    }


def _inspect_canonical_tkg(root: Path) -> dict[str, Any]:
    beliefs_dir = root / "beliefs"
    beliefs_path = beliefs_dir / "beliefs.json"
    edges_path = beliefs_dir / "edges.json"
    events_path = beliefs_dir / "events.jsonl"
    audit_path = beliefs_dir / "mutation_audit.jsonl"

    if not beliefs_path.exists() and not events_path.exists():
        return {
            "is_canonical_tkg": True,
            "status": "empty",
            "populated": False,
            "active_beliefs": 0,
            "archived_beliefs": 0,
            "typed_edges": 0,
            "event_count": 0,
            "mutation_audit_count": 0,
            "disclosure": "Canonical temporal belief store is unpopulated; formation graphs do not populate beliefs.",
        }

    data, state = _read_json(beliefs_path, root)
    if beliefs_path.exists() and (state != "present" or not isinstance(data, dict)):
        return {
            "is_canonical_tkg": True,
            "status": "corrupt",
            "populated": False,
            "active_beliefs": 0,
            "archived_beliefs": 0,
            "typed_edges": 0,
            "event_count": 0,
            "mutation_audit_count": 0,
            "disclosure": "Canonical belief snapshot is unreadable or corrupt.",
        }

    beliefs = data.get("beliefs", {}) if isinstance(data, dict) else {}
    records = (
        list(beliefs.values()) if isinstance(beliefs, dict) else (list(beliefs) if isinstance(beliefs, list) else [])
    )
    archived = sum(1 for item in records if isinstance(item, dict) and item.get("archived"))
    active = len(records) - archived

    edges_raw, edges_state = _read_json(edges_path, root)
    edge_count = 0
    if edges_state == "present":
        if isinstance(edges_raw, dict) and isinstance(edges_raw.get("edges"), list):
            edge_count = len(edges_raw["edges"])
        elif isinstance(edges_raw, list):
            edge_count = len(edges_raw)

    event_count = 0
    if events_path.is_file() and not events_path.is_symlink():
        event_count = sum(1 for line in events_path.read_text(encoding="utf-8").splitlines() if line.strip())
    audit_count = 0
    if audit_path.is_file() and not audit_path.is_symlink():
        audit_count = sum(1 for line in audit_path.read_text(encoding="utf-8").splitlines() if line.strip())

    populated = bool(len(records) > 0 or event_count > 0)
    return {
        "is_canonical_tkg": True,
        "status": "populated" if populated else "empty",
        "populated": populated,
        "active_beliefs": active,
        "archived_beliefs": archived,
        "typed_edges": edge_count,
        "event_count": event_count,
        "mutation_audit_count": audit_count,
        "disclosure": (
            f"Canonical TKG holds {active} active and {archived} archived belief(s) across {event_count} event(s)."
            if populated
            else "Canonical temporal belief store is unpopulated; formation graphs do not populate beliefs."
        ),
    }


def _inspect_wiki(root: Path, *, brief_present: bool) -> dict[str, Any]:
    index_path = root / "knowledge" / "INDEX.md"
    authored_path = root / "knowledge" / "authored_notes.md"
    authored_preserved = authored_path.is_file() and not authored_path.is_symlink()
    authored_sha = ""
    if authored_preserved:
        import hashlib

        authored_sha = hashlib.sha256(authored_path.read_bytes()).hexdigest()[:12]
    if not index_path.exists():
        return {
            "is_canonical_authority": False,
            "status": "missing",
            "index_path": "",
            "authored_notes_preserved": authored_preserved,
            "authored_notes_sha256": authored_sha,
        }
    if index_path.is_symlink():
        return {
            "is_canonical_authority": False,
            "status": "corrupt",
            "index_path": "",
            "authored_notes_preserved": authored_preserved,
            "authored_notes_sha256": authored_sha,
        }
    text = index_path.read_text(encoding="utf-8", errors="replace")
    marker_ok = text.startswith("<!-- deepr:knowledge-view-v1 -->")
    return {
        "is_canonical_authority": False,
        "status": "present" if marker_ok and brief_present else ("stale" if marker_ok else "corrupt"),
        "index_path": "knowledge/INDEX.md",
        "authored_notes_preserved": authored_preserved,
        "authored_notes_sha256": authored_sha,
    }


def inspect_memory_lifecycle(
    expert_name: str,
    *,
    directory: Path | None = None,
    include_private_paths: bool = False,
) -> dict[str, Any]:
    """Return read-only $0 lifecycle breakdown separating draft evidence graph from canonical TKG."""
    root = directory if directory is not None else canonical_expert_dir(expert_name)
    corpus = _inspect_corpus(root, expert_name)
    noticed, noticed_state = _read_json(part_in(root, "noticed"), root)
    brief, brief_state = _read_json(part_in(root, "hold_current"), root)
    history, history_state = _read_json(part_in(root, "hold_history"), root)
    evidence_graph, eg_state = _read_json(evidence_graph_in(root), root)
    tkg = _inspect_canonical_tkg(root)
    gaps_raw, gaps_state = _read_json(root / "gaps.json", root)

    noticed_dict = noticed if isinstance(noticed, dict) else {}
    totals = noticed_dict.get("totals") if isinstance(noticed_dict.get("totals"), dict) else {}
    brief_dict = brief if isinstance(brief, dict) else {}
    positions = list(brief_dict.get("positions") or []) if isinstance(brief_dict.get("positions"), list) else []

    study_binding = "unbound"
    if noticed_state == "present" and brief_state == "present":
        try:
            from deepr.experts.consult_context import load_brief, load_study

            loaded_study = load_study(part_in(root, "noticed"))
            loaded_brief = load_brief(part_in(root, "hold_current"))
            if loaded_study is not None and loaded_brief is not None:
                study_binding = bind_study(loaded_study, loaded_brief)
        except Exception:
            study_binding = "unknown"

    dissent_count = sum(
        1 for pos in positions if isinstance(pos, dict) and str(pos.get("unresolved_dissent") or "").strip()
    )
    gap_count = (
        len(gaps_raw.get("gaps", []))
        if gaps_state == "present" and isinstance(gaps_raw, dict) and isinstance(gaps_raw.get("gaps"), list)
        else (len(gaps_raw) if gaps_state == "present" and isinstance(gaps_raw, list) else 0)
    )
    history_versions = (
        list((history or {}).get("versions") or []) if history_state == "present" and isinstance(history, dict) else []
    )
    eg_dict = evidence_graph if isinstance(evidence_graph, dict) else {}
    eg_nodes = len(eg_dict.get("nodes") or []) if isinstance(eg_dict.get("nodes"), list) else 0
    eg_edges = len(eg_dict.get("edges") or []) if isinstance(eg_dict.get("edges"), list) else 0

    payload: dict[str, Any] = {
        "schema_version": MEMORY_LIFECYCLE_SCHEMA_VERSION,
        "kind": "deepr.expert.memory_lifecycle",
        "expert_name": expert_name,
        "read_only": True,
        "cost_usd": 0.0,
        "writes_canonical_state": False,
        "retained_corpus": corpus,
        "study_coverage": {
            "status": noticed_state
            if noticed_state != "present"
            else ("present" if int(totals.get("findings", 0) or 0) > 0 else "empty"),
            "finding_count": int(totals.get("findings", 0) or 0),
            "grounded_finding_count": int(totals.get("grounded_findings", 0) or 0),
            "study_started_at": str(noticed_dict.get("started_at") or ""),
        },
        "draft_brief": {
            "status": brief_state
            if brief_state != "present"
            else ("stale" if study_binding != "matched" else "present"),
            "position_count": len(positions),
            "study_binding": study_binding,
        },
        "evidence_graph": {
            "is_canonical_tkg": False,
            "status": eg_state if eg_state != "present" else ("present" if eg_nodes > 0 else "empty"),
            "node_count": eg_nodes,
            "edge_count": eg_edges,
            "note": "Draft study/brief evidence graph; node count is not a count of verified canonical beliefs.",
        },
        "position_history": {
            "status": history_state if history_state != "present" else ("present" if history_versions else "empty"),
            "version_count": len(history_versions),
        },
        "canonical_tkg": tkg,
        "unresolved_gaps_and_dissent": {
            "open_gap_count": gap_count,
            "dissenting_position_count": dissent_count,
        },
        "derived_wiki": _inspect_wiki(root, brief_present=(brief_state == "present" and len(positions) > 0)),
    }
    return payload if include_private_paths else sanitize_host_facing_payload(payload)
