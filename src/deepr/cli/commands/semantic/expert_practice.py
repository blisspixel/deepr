"""CLI: `deepr expert practice` - what this expert is doing to stay expert.

A specialist does not stay a specialist by having read a lot once. They keep a
practice: questions they are actively chasing, sources they follow because
those sources keep being worth reading, and areas they are deepening as
distinct from areas they merely track. Next month's reading differs from last
month's because of that, and it is what turns elapsed time into expertise.

The work is split deliberately, and the split is the design:

- **Measured, never asked.** Which sources the expert follows comes from the
  evidence graph - the publishers its own positions actually rest on. Letting a
  model rank them would reintroduce exactly the guessing that measuring them
  replaced: an expert would follow what it finds appealing rather than what
  carries its claims.
- **Decided by the expert.** Which questions are now answered, which turned out
  to be the wrong question, what it wants to know next, and where its attention
  should go. Those are judgements, and a deterministic rule pretending to make
  them would be the brittle-regex failure this project keeps correcting.

$0. One model call on local or prepaid plan.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import stat
import sys
from collections import Counter
from collections.abc import Awaitable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import click

from deepr.cli.colors import console, print_header, print_key_value, print_success, print_warning
from deepr.cli.commands.semantic.experts import expert
from deepr.cli.commands.semantic.study_backend import StudyBackendError, build_study_backend
from deepr.cli.validation import ExpertNotFound
from deepr.experts.expert_layout import attend_path, evidence_graph_in, hold_current_path, part_in, self_path
from deepr.experts.paths import canonical_expert_dir
from deepr.experts.research_practice import (
    PracticeHeld,
    ResearchPractice,
    apply_practice_update,
    build_practice_prompt,
    open_pursuits,
    practice_sha,
    render_practice,
    strict_practice_snapshot,
    update_watches,
    validate_practice_reply,
)
from deepr.utils.atomic_io import atomic_write_bytes, atomic_write_text

_MAX_MATERIAL_CHARS = 40_000


def canonical_practice_path(expert_name: str) -> Path:
    """Where the practice lives, and where acquisition should read it."""
    return attend_path(expert_name)


def _load_profile(name: str) -> Any:
    from deepr.experts.profile import ExpertStore

    profile = ExpertStore(create=False).load(name, persist_migration=False)
    if not profile:
        raise ExpertNotFound(name)
    return profile


_MAX_SNAPSHOT_BYTES = 8 << 20
# Bound the support-path expansion independently of input size: a compact
# bipartite graph can otherwise expand into millions of path triples.
_MAX_WATCH_SUPPORT_PATHS = 100_000


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise PracticeHeld("duplicate_snapshot_key")
        result[key] = value
    return result


def _reject_constant(value: str) -> Any:
    raise PracticeHeld("nonfinite_snapshot")


def _snapshot(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    """Bounded exact byte snapshot. Missing is distinct from unreadable/corrupt."""
    try:
        initial = path.lstat()
    except FileNotFoundError:
        return None, None
    except OSError as exc:
        raise PracticeHeld("unreadable_snapshot") from exc
    try:
        if not stat.S_ISREG(initial.st_mode) or initial.st_size > _MAX_SNAPSHOT_BYTES:
            raise PracticeHeld("unsafe_snapshot_file")
        fd = os.open(
            path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
        )
        with os.fdopen(fd, "rb") as stream:
            before = os.fstat(stream.fileno())

            def identity(st: os.stat_result) -> tuple[int, ...]:
                return st.st_dev, st.st_ino, st.st_mode, st.st_size, st.st_mtime_ns, st.st_ctime_ns

            if identity(before) != identity(initial):
                raise PracticeHeld("snapshot_changed")
            raw = stream.read(_MAX_SNAPSHOT_BYTES + 1)
            if (
                len(raw) != before.st_size
                or len(raw) > _MAX_SNAPSHOT_BYTES
                or (
                    identity(os.fstat(stream.fileno())) != identity(before)
                    or identity(path.lstat()) != identity(before)
                )
            ):
                raise PracticeHeld("snapshot_changed")
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs, parse_constant=_reject_constant)
        if type(data) is not dict:
            raise PracticeHeld("snapshot_not_object")
        practice_sha(data)
        return data, hashlib.sha256(raw).hexdigest()
    except (OSError, ValueError, RecursionError) as exc:
        raise PracticeHeld("unreadable_or_changed_snapshot") from exc


def _load_practice(expert_name: str) -> tuple[ResearchPractice, str | None]:
    stored, digest = _snapshot(canonical_practice_path(expert_name))
    if stored is None:
        return ResearchPractice(expert_name=expert_name), digest
    return strict_practice_snapshot(stored, expert_name), digest


def _profile_from_snapshot(data: dict[str, Any]) -> Any:
    from deepr.experts.profile import ExpertProfile
    from deepr.experts.profile_store import migrate_profile_data

    return ExpertProfile.from_dict(migrate_profile_data(dict(data)))


def _captured_brief_material(expert_name: str, data: dict[str, dict[str, Any] | None]) -> tuple[str, dict[str, Any]]:
    from deepr.experts.brief import render_brief
    from deepr.experts.brief_contracts import ExpertBrief

    if data["brief"] is None:
        _refuse_if_practice_blocked(expert_name, None)
        raise PracticeHeld("brief_unavailable")
    if data["profile"] is None or data["profile"].get("name") != expert_name:
        raise PracticeHeld("profile_unavailable_or_identity_mismatch")
    positions = data["brief"].get("positions", [])
    if type(positions) is not list or any(
        type(row) is not dict
        or type(row.get("question")) is not str
        or type(row.get("supported_by")) is not list
        or any(type(ref) is not str or not ref.strip() for ref in row["supported_by"])
        for row in positions
    ):
        raise PracticeHeld("invalid_brief_positions")
    _refuse_if_practice_blocked(expert_name, data["brief"])
    brief = ExpertBrief.from_dict(data["brief"])
    if brief.expert_name != expert_name:
        raise PracticeHeld("brief_identity_mismatch")
    return render_brief(brief)[:_MAX_MATERIAL_CHARS], data["brief"]


def _validate_optional_practice_inputs(expert_name: str, data: dict[str, dict[str, Any] | None]) -> None:
    from deepr.experts.evidence_graph import EVIDENCE_GRAPH_SCHEMA_VERSION
    from deepr.experts.expert_profile_card import PROFILE_SCHEMA_VERSION
    from deepr.experts.viva import VIVA_SCHEMA_VERSION

    # A present artifact must identify this expert and its relevant fields.
    # Earlier schema-less artifacts are recognized only with those same fields.
    for key, identity, schema, required in (
        ("card", "expert_name", PROFILE_SCHEMA_VERSION, ("open_questions",)),
        ("viva", "expert", VIVA_SCHEMA_VERSION, ("reading_queue",)),
        ("graph", "expert", EVIDENCE_GRAPH_SCHEMA_VERSION, ("load_bearing_sources", "nodes", "edges")),
    ):
        blob = data[key]
        if blob is not None and (
            blob.get(identity) != expert_name
            or blob.get("schema_version", schema) != schema
            or any(field not in blob for field in required)
        ):
            raise PracticeHeld("optional_artifact_identity_or_schema")


def _validate_practice_agenda(data: dict[str, dict[str, Any] | None]) -> None:
    card = data["card"] or {}
    viva = data["viva"] or {}
    for value in (viva.get("reading_queue", []), card.get("open_questions", [])):
        if type(value) is not list or any(type(question) is not str for question in value):
            raise PracticeHeld("invalid_agenda_source")
    for key in ("chosen_name", "standpoint"):
        if key in card and type(card[key]) is not str:
            raise PracticeHeld("invalid_identity_card")


def _validate_graph_watch_rows(graph: dict[str, Any]) -> None:
    # Stable delivered material and relevant evidence, not graph timestamps.
    graph_rows = graph.get("load_bearing_sources", [])
    if type(graph_rows) is not list or any(
        type(row) is not dict
        or type(row.get("source")) is not str
        or not row["source"].strip()
        or type(row.get("positions")) is not int
        or row["positions"] <= 0
        for row in graph_rows
    ):
        raise PracticeHeld("invalid_graph_watch_rows")


def _validate_practice_graph(graph: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    nodes = graph.get("nodes", [])
    edges = graph.get("edges", [])
    if (
        type(nodes) is not list
        or type(edges) is not list
        or any(
            type(row) is not dict or any(type(row.get(k)) is not str or not row[k] for k in ("id", "kind", "label"))
            for row in nodes
        )
        or any(
            type(row) is not dict or any(type(row.get(k)) is not str or not row[k] for k in ("from", "to", "kind"))
            for row in edges
        )
    ):
        raise PracticeHeld("invalid_graph_structure")
    node_ids = {row["id"] for row in nodes}
    if len(node_ids) != len(nodes) or any(row["from"] not in node_ids or row["to"] not in node_ids for row in edges):
        raise PracticeHeld("ambiguous_graph_structure")
    return nodes, edges


def _capture_inputs(
    expert_name: str,
) -> tuple[dict[str, dict[str, Any] | None], dict[str, str | None], str, str, str | None]:
    directory = canonical_expert_dir(expert_name)
    paths = {
        "profile": directory / "profile.json",
        "viva": part_in(directory, "met_examination"),
        "card": self_path(expert_name),
        "graph": evidence_graph_in(directory),
        "brief": hold_current_path(expert_name),
    }
    captured = {key: _snapshot(path) for key, path in paths.items()}
    data = {key: value[0] for key, value in captured.items()}
    hashes = {key: value[1] for key, value in captured.items()}
    material, brief_data = _captured_brief_material(expert_name, data)
    material_sha = hashlib.sha256(material.encode("utf-8")).hexdigest()
    _validate_optional_practice_inputs(expert_name, data)
    card = data["card"] or {}
    graph = data["graph"] or {}
    viva = data["viva"] or {}
    _validate_graph_watch_rows(graph)
    _validate_practice_agenda(data)
    nodes, edges = _validate_practice_graph(graph)
    watch_sha, watch_rows = _qualified_watch_projection(graph, brief_data) if data["graph"] is not None else (None, [])
    # The selected derived watch rows are transient, never part of the raw receipt.
    data["watch_projection"] = {"rows": watch_rows} if watch_sha is not None else None
    graph_revision = practice_sha(
        [
            data["graph"] is not None,
            sorted(practice_sha({k: v for k, v in row.items() if k != "first_seen"}) for row in nodes),
            sorted(practice_sha(row) for row in edges),
        ]
    )
    input_sha = practice_sha(
        [
            material_sha,
            graph_revision,
            watch_sha,
            viva.get("reading_queue", []),
            card.get("open_questions", []),
            card.get("chosen_name", ""),
            card.get("standpoint", ""),
            data["viva"] is not None,
            data["card"] is not None,
        ]
    )
    return data, hashes, material, input_sha, watch_sha


def _watch_graph_parts(
    graph: dict[str, Any],
) -> tuple[dict[str, dict[str, Any]], set[str], dict[str, dict[str, Any]], set[tuple[str, str, str]]]:
    def bounded_id(value: Any) -> bool:
        # Canonical thread/position IDs, historical lens-ordinal IDs and
        # corpus SHA-256 all fit; exclude control/Unicode and huge repeats.
        # Printable ASCII has a bounded JSON representation (max 2x).
        return type(value) is str and 0 < len(value) <= 128 and all("!" <= char <= "~" for char in value)

    if any(not bounded_id(row["id"]) for row in graph["nodes"]) or any(
        not bounded_id(row["from"]) or not bounded_id(row["to"]) for row in graph["edges"]
    ):
        raise PracticeHeld("invalid_graph_id")
    by_id = {row["id"]: row for row in graph["nodes"]}
    kinds = {"position", "finding", "source"}
    if any(row["kind"] not in kinds for row in by_id.values()):
        raise PracticeHeld("invalid_graph_node_kind")
    edge_keys = {(row["from"], row["to"], row["kind"]) for row in graph["edges"]}
    if len(edge_keys) != len(graph["edges"]) or any(
        (by_id[src]["kind"], by_id[dst]["kind"], kind)
        not in {("position", "finding", "rests_on"), ("finding", "source", "anchored_in")}
        for src, dst, kind in edge_keys
    ):
        raise PracticeHeld("invalid_graph_edges")
    positions = {key: row for key, row in by_id.items() if row["kind"] == "position"}
    findings = {key for key, row in by_id.items() if row["kind"] == "finding"}
    sources = {key: row for key, row in by_id.items() if row["kind"] == "source"}

    return positions, findings, sources, edge_keys


def _bounded_watch_paths(
    positions: dict[str, dict[str, Any]],
    findings: set[str],
    edge_keys: set[tuple[str, str, str]],
) -> tuple[dict[str, set[str]], Counter[str], list[tuple[str, str, str]]]:
    reaches: dict[str, set[str]] = {key: set() for key in positions}
    anchored: dict[str, set[str]] = {key: set() for key in findings}
    for src, dst, kind in edge_keys:
        (reaches if kind == "rests_on" else anchored)[src].add(dst)
    path_count = 0
    for refs in reaches.values():
        for ref in refs:
            path_count += len(anchored[ref])
            if path_count > _MAX_WATCH_SUPPORT_PATHS:
                raise PracticeHeld("watch_support_path_limit")
    counts: Counter[str] = Counter()
    paths: list[tuple[str, str, str]] = []
    for pos, refs in reaches.items():
        touched: set[str] = set()
        for ref in refs:
            for source in anchored[ref]:
                paths.append((pos, ref, source))
                touched.add(source)
        counts.update(touched)

    return reaches, counts, paths


def _validate_watch_count_cache(
    graph: dict[str, Any], sources: dict[str, dict[str, Any]], counts: Counter[str]
) -> None:
    # Validate membership/counts and the top-five count boundary, not the
    # producer's arbitrary order among equal counts (Counter.most_common).
    cached = Counter((row["source"], row["positions"]) for row in graph["load_bearing_sources"])
    possible = Counter((sources[key]["label"], count) for key, count in counts.items())
    expected_counts = sorted(counts.values(), reverse=True)[:5]
    if (
        cached - possible
        or sorted((row["positions"] for row in graph["load_bearing_sources"]), reverse=True) != expected_counts
    ):
        raise PracticeHeld("graph_counts_do_not_match_evidence")


def _watch_matches_brief(
    brief: dict[str, Any], positions: dict[str, dict[str, Any]], findings: set[str], reaches: dict[str, set[str]]
) -> bool:
    from deepr.experts.record_identity import position_thread_id

    # Canonical build_graph derives position IDs from question and copies
    # stance, likelihood, confidence and support edges. Require that exact
    # projection; missing cited findings or old positions cannot age watches.
    expected_positions = {}
    for pos in brief.get("positions", []):
        question = pos["question"]
        if not question.strip():
            return False
        key = position_thread_id(question)
        if key in expected_positions:
            return False
        expected_positions[key] = pos
    if set(expected_positions) != set(positions):
        return False
    for key, pos in expected_positions.items():
        row = positions[key]
        if row["label"] != pos["question"] or any(
            type(pos.get(field, "")) is not str or row.get(field) != pos.get(field, "")
            for field in ("stance", "likelihood", "confidence")
        ):
            return False
        refs = pos["supported_by"]
        if len(set(refs)) != len(refs) or set(refs) - findings or reaches[key] != set(refs):
            return False

    return True


def _qualified_watch_projection(
    graph: dict[str, Any],
    brief: dict[str, Any],
) -> tuple[str | None, list[tuple[str, int]]]:
    """Measure only current position-to-source paths, not a cached top-five tie order.

    A stale projection or ambiguous source labels defer watch updates while the
    captured brief may still inform a draft practice episode. No additional
    quiet round is credited to a prose-only rewrite, a timestamp or a replay.
    """
    positions, findings, sources, edge_keys = _watch_graph_parts(graph)
    reaches, counts, paths = _bounded_watch_paths(positions, findings, edge_keys)
    _validate_watch_count_cache(graph, sources, counts)
    if not _watch_matches_brief(brief, positions, findings, reaches):
        return None, []

    # The existing Watch.origin stores a display label, not a source ID.
    # Do not merge distinct source identities with the same label or infer
    # which old watch they meant. Defer this graph's watch round explicitly.
    labels = [row["label"] for row in sources.values()]
    if len(set(labels)) != len(labels):
        return None, []
    selected = sorted(counts, key=lambda key: (-counts[key], key))[:5]
    rows = [(sources[key]["label"], counts[key]) for key in selected]
    # Only actual support-path revisions count as a quiet round. Label,
    # stance or graph timestamp rewrites alone do not create a new round.
    revision = practice_sha(["qualified-watch-support-v1", sorted(paths)])
    return revision, rows


def _seed_from_artifacts(
    practice: ResearchPractice, data: dict[str, dict[str, Any] | None], *, at: str, watch_sha: str | None
) -> None:
    viva, card = data["viva"] or {}, data["card"] or {}
    open_pursuits(
        practice,
        viva.get("reading_queue", []),
        origin="viva",
        at=at,
        why="an examiner found this answerable and I could not answer it",
    )
    open_pursuits(
        practice,
        card.get("open_questions", []),
        origin="profile",
        at=at,
        why="I named this as something I am still working on",
    )
    projection = data["watch_projection"]
    if (
        watch_sha is not None
        and projection is not None
        and not any(episode["watch_sha"] == watch_sha for episode in practice.episodes)
    ):
        update_watches(practice, projection["rows"], at=at, material_sha=watch_sha)


def _practice_decisions_sha(practice: ResearchPractice) -> str:
    state = practice.to_dict()
    return practice_sha([state[key] for key in ("pursuits", "watches", "interests", "dropped_watches")])


def _check_markdown_target(path: Path) -> None:
    try:
        if not stat.S_ISREG(path.lstat().st_mode):
            raise PracticeHeld("unsafe_markdown_target")
    except FileNotFoundError:
        pass


async def _await_completion(awaitable: Awaitable[str]) -> str:
    """Bridge the backend's Awaitable contract to asyncio.run's Coroutine."""
    return await awaitable


def _parse_json(text: str) -> dict[str, Any]:
    if not isinstance(text, str):
        return {}
    candidate = text.strip()
    start, end = candidate.find("{"), candidate.rfind("}")
    if start != -1 and end > start:
        candidate = candidate[start : end + 1]
    try:
        if len(candidate.encode("utf-8")) > _MAX_SNAPSHOT_BYTES:
            return {}
        parsed = json.loads(candidate, object_pairs_hook=_unique_pairs, parse_constant=_reject_constant)
    except (ValueError, TypeError, RecursionError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _render(practice: ResearchPractice, changed: dict[str, int], *, path: Path, wrote: bool = True) -> None:
    stats = practice.stats()
    console.print()
    print_key_value(
        "Practice",
        f"{stats['live_pursuits']} live pursuit(s), {stats['watches']} source(s) followed, "
        f"{stats['deepening']} area(s) being deepened",
    )
    if any(changed.values()):
        print_key_value(
            "This round",
            f"{changed.get('proposed_answers', 0)} proposed answers (unreviewed), "
            f"{changed['abandoned']} abandoned, {changed['opened']} opened, "
            f"{changed.get('interests_changed', 0)} interest agenda revision(s)",
        )

    if not practice.is_practising:
        print_warning(
            "No live questions, or nowhere it is following. It is not keeping up with anything - "
            "it is waiting to be re-researched."
        )

    if reading := practice.next_reading():
        console.print("\n[accent]What it would read next[/accent]")
        for item in reading:
            console.print(f"  - {item}")

    console.print()
    if wrote:
        print_success(f"Written to {path}")


def _show_practice(profile: Any, path: Path, *, as_json: bool) -> None:
    try:
        stored, _digest = _snapshot(path)
        if stored is None:
            click.echo(f"{profile.name} has no research practice recorded yet.", err=True)
            sys.exit(2)
        practice = strict_practice_snapshot(stored, profile.name)
    except PracticeHeld:
        click.echo("Error: existing practice is unreadable or invalid; nothing was changed.", err=True)
        sys.exit(2)
    if as_json:
        click.echo(json.dumps(practice.to_dict(), indent=2))
        return
    print_header(f"Practice: {profile.name}")
    _render(practice, {"answered": 0, "abandoned": 0, "opened": 0}, path=path, wrote=False)


def _refuse_if_practice_blocked(expert_name: str, brief: dict[str, Any] | None) -> None:
    from deepr.experts.stage_contract import STAGE_PRACTICE, evaluate_stage, get_stage

    practice_stage = get_stage(STAGE_PRACTICE)
    if practice_stage is None:
        return
    state = evaluate_stage(
        practice_stage,
        {"hold/current.json": brief},
    )
    if not state.blockers:
        return
    reason = state.blockers[0].reason
    fix = state.blockers[0].fix
    click.echo(
        f'Error: {expert_name} cannot keep a practice: {reason}. Next: deepr {fix} "{expert_name}"',
        err=True,
    )
    sys.exit(2)


@dataclass
class _PreparedPracticeTurn:
    profile: Any
    practice: ResearchPractice
    prior_sha: str | None
    data: dict[str, dict[str, Any] | None]
    input_hashes: dict[str, str | None]
    material: str
    input_sha: str
    watch_sha: str | None
    seeded_changed: bool
    at: str
    path: Path
    markdown_path: Path


def _prepare_practice_turn(
    profile: Any, path: Path, *, write_markdown: bool, as_json: bool
) -> _PreparedPracticeTurn | None:
    at = datetime.now(UTC).isoformat()
    try:
        practice, prior_sha = _load_practice(profile.name)
        data, input_hashes, material, input_sha, watch_sha = _capture_inputs(profile.name)
        if any(episode["input_sha"] == input_sha for episode in practice.episodes):
            if as_json:
                click.echo(json.dumps({**practice.to_dict(), "practice_update_status": "no_new_material"}, indent=2))
            else:
                click.echo("No new material for this practice; no model call or write.")
            return None
        if len(practice.episodes) >= 512:
            raise PracticeHeld("practice_episode_history_full")
        profile_data = data["profile"]
        if profile_data is None:
            raise PracticeHeld("profile_unavailable")
        profile = _profile_from_snapshot(profile_data)
        markdown_path = path.with_suffix(".md")
        if write_markdown:
            _check_markdown_target(markdown_path)
        before_state = _practice_decisions_sha(practice)
        _seed_from_artifacts(practice, data, at=at, watch_sha=watch_sha)
        seeded_changed = _practice_decisions_sha(practice) != before_state
    except (PracticeHeld, OSError, ValueError, TypeError, KeyError):
        click.echo(
            "Error: practice inputs or prior state are unreadable, invalid, or full; nothing was changed.", err=True
        )
        sys.exit(2)
    return _PreparedPracticeTurn(
        profile,
        practice,
        prior_sha,
        data,
        input_hashes,
        material,
        input_sha,
        watch_sha,
        seeded_changed,
        at,
        path,
        markdown_path,
    )


def _complete_practice_turn(
    turn: _PreparedPracticeTurn,
    *,
    local: bool,
    plan: str | None,
    plan_model: str | None,
    model: str | None,
    as_json: bool,
) -> tuple[str, str, dict[str, Any]]:
    profile, practice, data, material = turn.profile, turn.practice, turn.data, turn.material
    try:
        backend = build_study_backend(profile=profile, local=local, plan=plan, plan_model=plan_model, model=model)
    except StudyBackendError as exc:
        click.echo(f"Error: {exc}", err=True)
        sys.exit(2)

    if not as_json:
        print_header(f"Practice: {profile.name}")
        print_key_value("Capacity", backend.cost_note)

    card = data["card"] or {}
    prompt = build_practice_prompt(
        expert_name=str(card.get("chosen_name") or profile.name),
        standpoint=str(card.get("standpoint") or ""),
        practice=practice,
        material=material,
    )
    try:
        raw: str = asyncio.run(_await_completion(backend.completion(prompt)))
    except Exception as exc:
        click.echo(f"Error: the model call failed: {type(exc).__name__}", err=True)
        sys.exit(2)

    parsed = _parse_json(raw)
    if not parsed:
        click.echo(
            "Error: the model returned no usable practice update, so nothing was written.",
            err=True,
        )
        sys.exit(2)

    return prompt, raw, parsed


def _record_practice_episode(
    turn: _PreparedPracticeTurn, prompt: str, raw: str, parsed: dict[str, Any]
) -> tuple[dict[str, int], bytes]:
    profile, practice, data, material = turn.profile, turn.practice, turn.data, turn.material
    at, prior_sha, input_hashes = turn.at, turn.prior_sha, turn.input_hashes
    input_sha, watch_sha, seeded_changed = turn.input_sha, turn.watch_sha, turn.seeded_changed
    validate_practice_reply(parsed)
    before_model = _practice_decisions_sha(practice)
    before_interests = practice_sha(practice.to_dict()["interests"])
    material_sha = hashlib.sha256(material.encode("utf-8")).hexdigest()
    changed = apply_practice_update(practice, parsed, at=at, material_sha=material_sha)
    model_changed = _practice_decisions_sha(practice) != before_model
    changed["interests_changed"] = int(practice_sha(practice.to_dict()["interests"]) != before_interests)
    practice.episodes.append(
        {
            "input_sha": input_sha,
            "prior_sha": prior_sha,
            "prompt_sha": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
            "response_sha": hashlib.sha256(raw.encode("utf-8")).hexdigest(),
            "watch_sha": watch_sha,
            "artifact_hashes": input_hashes,
            "watch_status": (
                "qualified" if watch_sha is not None else "absent" if data["graph"] is None else "deferred_unqualified"
            ),
            "material_sha": material_sha,
            "material_chars": len(material),
            "at": at,
            "status": "practice_changed" if seeded_changed or model_changed else "no_change",
            "changes": changed,
            "seeded_changed": seeded_changed,
            "model_changed": model_changed,
        }
    )
    payload = practice.to_dict()
    strict_practice_snapshot(payload, profile.name)
    encoded = json.dumps(payload, indent=2, allow_nan=False).encode("utf-8")
    if len(encoded) > _MAX_SNAPSHOT_BYTES:
        raise PracticeHeld("practice_output_size")
    return changed, encoded


def _commit_practice_turn(
    turn: _PreparedPracticeTurn, prompt: str, raw: str, parsed: dict[str, Any], *, write_markdown: bool
) -> dict[str, int]:
    profile, practice, path, markdown_path = turn.profile, turn.practice, turn.path, turn.markdown_path
    prior_sha, input_hashes = turn.prior_sha, turn.input_hashes
    committed = False
    try:
        changed, encoded = _record_practice_episode(turn, prompt, raw, parsed)
        from deepr.experts.loop_lock import expert_verb_lock

        # Short lock only for cooperating practice writers. No lock/model
        # lease is held across backend dispatch. A stale response is not applied.
        with expert_verb_lock(profile.name, "practice") as acquired:
            if not acquired:
                raise PracticeHeld("practice_writer_busy")
            _current, current_sha = _load_practice(profile.name)
            _latest, latest_hashes, _text, _input, _watch = _capture_inputs(profile.name)
            if current_sha != prior_sha or latest_hashes != input_hashes:
                raise PracticeHeld("practice_or_inputs_changed")
            if write_markdown:
                _check_markdown_target(markdown_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            atomic_write_bytes(path, encoded, fsync=True)
            committed = True
            stored, stored_sha = _snapshot(path)
            if stored_sha != hashlib.sha256(encoded).hexdigest() or stored is None:
                raise PracticeHeld("practice_readback_mismatch")
            strict_practice_snapshot(stored, profile.name)
            if write_markdown:
                atomic_write_text(markdown_path, render_practice(practice), fsync=True)
    except (PracticeHeld, OSError, ValueError, TypeError, KeyError):
        if committed:
            click.echo(
                "Error: practice JSON was committed; readback or Markdown failed. Inspect before retrying.", err=True
            )
        else:
            click.echo(
                "Error: practice update held; no verified new practice result. Inspect state before retrying.", err=True
            )
        sys.exit(2)

    return changed


@expert.command(name="practice")
@click.option("--local", is_flag=True, help="Use local Ollama ($0)")
@click.option("--plan", default=None, help="Prepaid plan backend id (e.g. claude)")
@click.option("--plan-model", default=None, help="Model for the plan backend")
@click.option("--model", default=None, help="Explicit local model")
@click.option("--show", is_flag=True, help="Show the current practice without updating it ($0, no model)")
@click.option("--markdown", "write_markdown", is_flag=True, help="Also write the readable summary")
@click.option("--json", "as_json", is_flag=True, help="Emit the practice JSON")
@click.argument("name")
def expert_practice(
    name: str,
    local: bool,
    plan: str | None,
    plan_model: str | None,
    model: str | None,
    show: bool,
    write_markdown: bool,
    as_json: bool,
) -> None:
    """Update what NAME is chasing, following, and paying attention to ($0).

    Sources it follows are measured from which publishers its positions rest
    on, so they cannot be argued for. Everything else is the expert's own
    call: which questions its recent reading suggests answers for, which turned out to
    be the wrong question, what it wants to know next, and where to go deep.

    The result is what an acquisition pass should read next - a question is a
    better search than a topic string, and this is where the questions live.

    EXAMPLES:

      deepr expert practice "My Expert" --show
      deepr expert practice "My Expert" --plan claude --markdown
    """
    profile = _load_profile(name)
    path = canonical_practice_path(profile.name)

    if show:
        _show_practice(profile, path, as_json=as_json)
        return

    turn = _prepare_practice_turn(profile, path, write_markdown=write_markdown, as_json=as_json)
    if turn is None:
        return
    prompt, raw, parsed = _complete_practice_turn(
        turn,
        local=local,
        plan=plan,
        plan_model=plan_model,
        model=model,
        as_json=as_json,
    )
    changed = _commit_practice_turn(turn, prompt, raw, parsed, write_markdown=write_markdown)
    practice = turn.practice

    if as_json:
        click.echo(json.dumps(practice.to_dict(), indent=2))
    else:
        _render(practice, changed, path=path)
