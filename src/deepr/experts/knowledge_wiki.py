"""Linked, reproducible Markdown over retained understanding, never its authority."""

from __future__ import annotations

import hashlib
import html
import json
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from deepr.experts.brief_attribution import ORIGIN_LABELS, orientation_statements
from deepr.experts.brief_contracts import ExpertBrief
from deepr.experts.consult_support import bind_study, recorded_statement
from deepr.experts.corpus_store import CorpusEntry, CorpusStore, content_hash
from deepr.experts.evidence_graph import build_graph
from deepr.experts.position_ledger import POSITION_LEDGER_SCHEMA_VERSION, PositionLedger
from deepr.experts.record_identity import position_thread_id
from deepr.experts.study_contracts import StudyResult
from deepr.utils.atomic_io import atomic_write_text

MARKER = "<!-- deepr:knowledge-view-v1 -->"
RENDERER_VERSION = "deepr-knowledge-reader-v4"


def _json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=True, indent=2) + "\n"


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


_FORGED_HEADING = re.compile(r"^([ \t]{0,3})(#{1,6}(?:[ \t]|$)|=+[ \t]*$|-+[ \t]*$)", re.MULTILINE)


def _text(value: Any) -> str:
    """Render recorded or model-authored text as inert Markdown.

    Links cannot be formed because brackets are escaped. Line endings are
    normalized so a carriage return in a source never makes a page differ
    from itself, and a line that would start a heading is escaped so text
    cannot add sections to a page.
    """
    text = html.escape(str(value)).replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("[", "\\[").replace("]", "\\]")
    return _FORGED_HEADING.sub(lambda match: f"{match.group(1)}\\{match.group(2)}", text)


def _page(kind: str, identity: str) -> str:
    return f"{kind}/{_hash(identity)[:16]}.md"


def _document(title: str, lines: list[str]) -> str:
    return "\n".join([MARKER, f"# {' '.join(_text(title).split())}", "", *lines, ""])


def _recorded_limits(study: StudyResult, brief: ExpertBrief, binding: str) -> list[str]:
    """Keep run provenance and remove exact duplicates, without judging resolution."""
    notes = list(dict.fromkeys(study.limitations))
    brief_notes = list(dict.fromkeys(brief.limitations + brief.integrity_warnings()))
    lines = [
        "## Recorded limitations and run history",
        "",
        "These notes describe the recorded runs, not a new check of current failures. "
        "Checkpoint and retry notes record what happened during that run.",
        "",
        f"Brief study binding: {binding}.",
        "",
    ]
    if binding == "matched":
        lines += [f"- {_text(note)}" for note in dict.fromkeys(notes + brief_notes)]
    else:
        lines += ["### Loaded study", "", *[f"- {_text(note)}" for note in notes], ""]
        lines += [
            "### Brief from a different or unverified study",
            "",
            "These brief notes are not attributed to the loaded study. Retained history is preserved.",
            "",
            *[f"- {_text(note)}" for note in brief_notes],
        ]
    return lines


def _source_url(url: str) -> str:
    try:
        parts = urlsplit(url)
    except ValueError:
        return ""
    if parts.scheme not in {"http", "https"} or not parts.hostname or parts.username or parts.password:
        return ""
    return url.replace("<", "%3C").replace(">", "%3E").replace("\n", "").replace("\r", "")


def _finding_details(payload: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    for key, value in payload.items():
        if key in {"anchors", "title", "name", "concept"} or value is None:
            continue
        lines += [f"## {_text(key.replace('_', ' ').capitalize())}", ""]
        if isinstance(value, dict):
            lines += ["```json", _json(value).rstrip(), "```", ""]
        elif isinstance(value, list):
            lines += [f"- {_text(item)}" for item in value] + [""]
        else:
            lines += [_text(value), ""]
    return lines


def _position_page(position: Any, findings: dict[str, Any], binding: str = "unbound") -> str:
    pid = position_thread_id(position.question)
    cited = [findings[fid] for fid in dict.fromkeys(position.supported_by) if fid in findings]
    lines = [
        "[Knowledge index](../index.md)",
        "",
        f"Position identity: `{pid}`",
        "",
        _text(position.stance),
        "",
        f"Recorded support label: {_text(position.confidence or 'none recorded')} (uncalibrated, not a probability).",
        f"Basis: {_text(position.confidence_basis or 'none recorded')}.",
        f"Study binding: {binding}.",
        f"Cites {len(set(position.supported_by))} findings; {len(cited)} present in this study, "
        f"with {sum(f.grounded_anchor_count for f in cited)} recorded matched excerpts.",
        "Counts describe the loaded study; they support this position's links only when the study binding matches.",
        "",
        "## Reasoning",
        "",
        _text(position.reasoning),
        "",
        "## Conditions for revision",
        "",
        _text(recorded_statement(position.would_change_my_mind) or "Not recorded."),
        "",
        "## Unresolved dissent",
        "",
        _text(recorded_statement(position.unresolved_dissent) or "None recorded; this is not proof of consensus."),
        "",
        "## Supporting research",
        "",
    ]
    for fid in position.supported_by:
        lines.append(
            f"- [{_text(findings[fid].title)}](../{_page('findings', fid)})"
            if fid in findings and binding == "matched"
            else f"- Unresolved finding citation: `{_text(fid)}` (study binding: {binding})"
        )
    return _document(position.question, lines)


def _anchor_lines(finding: Any, source_texts: dict[str, str]) -> list[str]:
    lines = ["## Recorded excerpts", "", "Literal matches locate text; they do not verify the interpretation.", ""]
    if not finding.anchors:
        return [*lines, "No excerpt text recorded.", ""]
    available = {sha: source_texts[sha] for sha in finding.corpus_shas if sha in source_texts}
    for anchor in finding.anchors:
        probe = " ".join(anchor.split()).lower()
        matches = [sha for sha, body in available.items() if probe and probe in " ".join(body.split()).lower()]
        if matches:
            label = "Matched in retained text: " + ", ".join(
                f"[source {sha[:12]}](../{_page('sources', sha)})" for sha in matches
            )
        elif available and len(available) == len(finding.corpus_shas):
            label = "Unmatched in the linked retained text."
        else:
            label = "Match unverified: linked retained text unavailable."
        lines += [label, "", *[f"> {_text(line)}" for line in anchor.splitlines()], ""]
    return lines


def _finding_source_line(sha: str, sources: dict[str, CorpusEntry], replaced: Mapping[str, str]) -> str:
    """Name a cited source as current, replaced, or absent. Replaced text is kept, not missing."""
    if sha in sources:
        return f"- [{_text(sources[sha].title or sha)}](../{_page('sources', sha)})"
    if sha not in replaced:
        return f"- Missing retained source: `{_text(sha)}`"
    successor = replaced[sha]
    current = (
        f" Current source: [{_text(sources[successor].title or successor)}](../{_page('sources', successor)})."
        if successor in sources
        else " No current successor is recorded."
    )
    return f"- Replaced source, text kept: `{_text(sha)}`.{current} This finding was read from the replaced text."


def _finding_page(
    finding: Any,
    brief: ExpertBrief,
    sources: dict[str, CorpusEntry],
    source_texts: dict[str, str],
    binding: str,
    replaced: Mapping[str, str],
) -> str:
    fid = finding.finding_id
    lines = [
        "[Knowledge index](../index.md)",
        "",
        f"Finding identity: `{_text(fid)}`",
        "",
        "Recorded interpretation, not a verified truth label.",
        "",
        *_finding_details(finding.payload),
        f"Matched excerpts: {finding.grounded_anchor_count}; unmatched excerpts: {finding.ungrounded_anchor_count}.",
        "",
        *_anchor_lines(finding, source_texts),
        "## Sources",
        "",
    ]
    lines += [_finding_source_line(sha, sources, replaced) for sha in finding.corpus_shas]
    lines += ["", "## Used in guidance", ""]
    if binding != "matched":
        lines.append(f"Guidance links unresolved: brief study binding is {binding}.")
        return _document(finding.title, lines)
    lines += [
        f"- [{_text(p.question)}](../{_page('positions', position_thread_id(p.question))})"
        for p in brief.positions
        if fid in p.supported_by
    ]
    return _document(finding.title, lines)


def _source_page(entry: CorpusEntry, findings: dict[str, Any]) -> str:
    sha = entry.sha256
    lines = [
        "[Knowledge index](../index.md)",
        "",
        f"Content SHA256: `{sha}`",
        "",
        f"Observed: {_text(entry.fetched_at or 'unknown')}",
        "",
        "Publication date and version applicability: inspect the source; not inferred from observation time.",
        "",
        f"Publisher identity: {_text(entry.origin_key)}",
        "",
    ]
    if url := _source_url(entry.url):
        lines += [f"[Original source](<{url}>)", ""]
    lines += [
        f"[Retained text](../../../../corpus/sources/{sha[:2]}/{sha}.md)",
        "",
        "## Research linked to this source",
        "",
    ]
    lines += [
        f"- [{_text(f.title)}](../{_page('findings', fid)})" for fid, f in findings.items() if sha in f.corpus_shas
    ]
    return _document(entry.title or sha, lines)


def _playbook_page(playbook: dict[str, Any], sources: dict[str, CorpusEntry]) -> str:
    pid = str(playbook.get("playbook_id") or "")
    title = str(playbook.get("title") or pid)
    status = str(playbook.get("status") or "draft")
    lines = [
        "[Knowledge index](../index.md)",
        "",
        f"Playbook identity: `{_text(pid)}`",
        "",
        f"Review status: `{_text(status)}` (non-executable procedure; `executes_code=False`, `self_modifying=False`).",
        "",
        "## Applicability",
        "",
        _text(playbook.get("applicability") or ""),
        "",
        "## Required inputs",
        "",
    ]
    req_inputs = list(playbook.get("required_inputs") or [])
    lines += [f"- {_text(item)}" for item in req_inputs] if req_inputs else ["None specified."]
    lines += ["", "## Ordered steps", ""]
    lines += [f"{idx}. {_text(step)}" for idx, step in enumerate(playbook.get("steps") or [], start=1)]
    lines += ["", "## Counterexamples and limits", ""]
    counterexamples = list(playbook.get("counterexamples") or [])
    lines += [f"- {_text(item)}" for item in counterexamples] if counterexamples else ["None recorded."]
    lines += ["", "## Source references", ""]
    source_refs = list(playbook.get("source_refs") or [])
    if not source_refs:
        lines.append("None recorded.")
    for ref in source_refs:
        ref_str = str(ref)
        if ref_str in sources:
            lines.append(f"- [{_text(sources[ref_str].title or ref_str)}](../{_page('sources', ref_str)})")
        else:
            lines.append(f"- `{_text(ref_str)}`")
    if playbook.get("review_note"):
        lines += ["", "## Review note", "", _text(playbook["review_note"])]
    if playbook.get("deprecation_reason"):
        lines += ["", "## Deprecation reason", "", _text(playbook["deprecation_reason"])]
    return _document(title, lines)


def _append_playbook_pages(
    index: list[str],
    pages: dict[str, str],
    playbooks: list[dict[str, Any]],
    sources: dict[str, CorpusEntry],
) -> None:
    if not playbooks:
        return
    index += ["", "## Procedural playbooks", ""]
    for pb in playbooks:
        pid = str(pb.get("playbook_id") or "")
        title = str(pb.get("title") or pid)
        status = str(pb.get("status") or "draft")
        target = _page("playbooks", pid)
        index.append(f"- [{_text(title)}]({target}) (`{_text(status)}`)")
        pages[target] = _playbook_page(pb, sources)


def _position_history(history: dict[str, Any], brief: ExpertBrief) -> str:
    """Read version labels from the ledger. Never backfill old evidence from today's study."""
    ledger = PositionLedger.from_dict(history)
    if len(ledger.versions) != len(history["versions"]):
        raise ValueError("Unreadable position history")
    current = {position_thread_id(p.question): p for p in brief.positions}
    lines = [
        "[Knowledge index](index.md) | [Original ledger](history.json)",
        "",
        "Dates show when this expert recorded a view. Check the applicable date in the cited source.",
        "A later omission does not establish that an earlier position was wrong.",
        "",
    ]
    for version in sorted(ledger.versions, key=lambda v: (v.question, v.recorded_at, v.seq)):
        lines += [
            f"## {_text(version.question)}",
            "",
            f"Recorded {_text(version.recorded_at or 'at an unknown time')} by {_text(brief.expert_name)}.",
            "",
            _text(version.stance or "No stance recorded."),
            "",
        ]
        if not version.is_live:
            reason = version.supersession_reason.replace("_", " ") or "reason unknown"
            lines += [f"Closed {_text(version.superseded_at)} ({_text(reason)}).", ""]
        if version.would_change_my_mind:
            lines += [f"Condition for revision: {_text(version.would_change_my_mind)}", ""]
        if version.unresolved_dissent:
            lines += [f"Unresolved dissent: {_text(version.unresolved_dissent)}", ""]
        if version.supported_by:
            lines += ["Recorded finding IDs", "", *[f"- {_text(fid)}" for fid in version.supported_by], ""]
        position = current.get(version.thread_id)
        if version.is_live and position is not None and position.stance == version.stance:
            lines += [f"[Current reasoning and support]({_page('positions', version.thread_id)})", ""]
    return _document("Position history", lines)


def _validate_owners(owner: str, brief_owner: str, history: dict[str, Any] | None) -> None:
    if brief_owner != owner or (history and history.get("expert", owner) != owner):
        raise ValueError("Study, brief and history must belong to the same expert")
    if (
        history
        and history.get("versions")
        and (
            not isinstance(history["versions"], list)
            or history.get("schema_version") != POSITION_LEDGER_SCHEMA_VERSION
            or history.get("expert") != owner
        )
    ):
        raise ValueError("Unknown position history format or owner")


def _append_profile_shift_section(index: list[str], profile_card: Mapping[str, Any] | None) -> None:
    if not isinstance(profile_card, Mapping) or not profile_card:
        return
    chosen = str(profile_card.get("chosen_name") or "").strip()
    standpoint = str(profile_card.get("standpoint") or "").strip()
    voice = str(profile_card.get("voice") or "").strip()
    shifts = profile_card.get("shifts") if isinstance(profile_card.get("shifts"), Sequence) else ()
    if not (chosen or standpoint or shifts):
        return
    index += ["", "## Identity and perspective shifts", ""]
    if chosen:
        index.append(f"- Chosen name: {_text(chosen)}")
    if voice:
        index.append(f"- Voice: {_text(voice)}")
    if standpoint:
        index.append(f"- Current standpoint: {_text(standpoint)}")
    if shifts:
        index += ["", "### Recorded standpoint shifts", ""]
        for shift in shifts:
            if not isinstance(shift, Mapping):
                continue
            at = _text(shift.get("at") or "unknown time")
            was = _text(shift.get("was") or "")
            now = _text(shift.get("now") or "")
            because = _text(shift.get("because") or "reason unrecorded")
            fp = _text(shift.get("corpus_fingerprint") or "unrecorded")
            index.append(f"- At {at} (corpus `{fp}`): changed from `{was}` to `{now}` because {because}.")


def _input_hashes(
    study: StudyResult,
    brief: ExpertBrief,
    entries: list[CorpusEntry],
    history: dict[str, Any] | None,
    source_texts: dict[str, str],
    normalized_playbooks: list[dict[str, Any]],
    replaced: Mapping[str, str],
    profile_card: Mapping[str, Any] | None = None,
    authored_notes_sha: str = "",
) -> dict[str, str]:
    """Change the view identity only when a rendering input changes."""
    inputs: dict[str, Any] = {
        "renderer": RENDERER_VERSION,
        "available_source_hashes": sorted(source_texts),
        "study": study.to_dict(),
        "brief": brief.to_dict(),
        "corpus": [e.to_dict() for e in entries],
        "history": history,
    }
    if history and history.get("versions"):
        inputs["history_renderer"] = "position-history-v1"
    if normalized_playbooks:
        inputs["playbooks"] = normalized_playbooks
    if replaced:
        inputs["replaced_sources"] = dict(sorted(replaced.items()))
    if profile_card:
        inputs["profile_card"] = dict(profile_card)
    if authored_notes_sha:
        inputs["authored_notes_sha"] = authored_notes_sha
    return {name: _hash(_json(value)) for name, value in inputs.items()}


def build_knowledge_view(
    *,
    study: StudyResult,
    brief: ExpertBrief,
    entries: list[CorpusEntry],
    history: dict[str, Any] | None = None,
    source_texts: dict[str, str] | None = None,
    playbooks: Sequence[dict[str, Any]] | None = None,
    replaced: Mapping[str, str] | None = None,
    profile_card: Mapping[str, Any] | None = None,
    authored_notes_sha: str = "",
) -> tuple[str, dict[str, str]]:
    """Project recorded links and content; infer no new relationships or verdicts."""
    _validate_owners(study.expert_name, brief.expert_name, history)
    entries = sorted(entries, key=lambda entry: entry.sha256)
    if any(len(entry.sha256) != 64 or any(c not in "0123456789abcdef" for c in entry.sha256) for entry in entries):
        raise ValueError("Knowledge source identity must be a lowercase SHA256")
    known_sources = {entry.sha256 for entry in entries}
    source_texts = {
        sha: body for sha, body in (source_texts or {}).items() if sha in known_sources and content_hash(body) == sha
    }
    normalized_playbooks = sorted(
        (dict(pb) for pb in (playbooks or ())),
        key=lambda pb: str(pb.get("playbook_id") or ""),
    )
    replaced = {sha: successor for sha, successor in (replaced or {}).items() if sha not in known_sources}
    hashes = _input_hashes(
        study,
        brief,
        entries,
        history,
        source_texts,
        normalized_playbooks,
        replaced,
        profile_card=profile_card,
        authored_notes_sha=authored_notes_sha,
    )
    identity = _hash(_json(hashes))
    graph = build_graph(
        expert_name=study.expert_name, study=study, brief=brief, corpus_entries=entries, at=study.started_at
    )
    pages: dict[str, str] = {"evidence.json": _json(graph.to_dict())}
    findings = {finding.finding_id: finding for finding in study.findings if finding.finding_id}
    sources = {entry.sha256: entry for entry in entries}
    binding = bind_study(brief, study)
    index = [
        "Derived from retained research. Source links are inspectable; interpretations and advice require review.",
        "",
        f"Study observed: {_text(study.started_at or 'unknown')}",
        "",
        "[Currentness and limits](currentness.md) | [Evidence graph](evidence.json) | [Input bindings](manifest.json)",
        "",
        "## Perspective",
        "",
        f"Findings anchored {len(study.grounded_findings)} of {len(study.findings)} (recorded literal-match signal).",
        f"Brief study binding: {binding}. Attribution labels are recorded model judgments, not verified truth.",
        "",
    ]
    for statement in orientation_statements(brief.orientation, brief.orientation_statements):
        index += [f"**{ORIGIN_LABELS.get(statement.origin, 'Origin not recorded')}:** {_text(statement.text)}", ""]
        for fid in statement.supported_by:
            index.append(
                f"- [{_text(findings[fid].title)}]({_page('findings', fid)})"
                if binding == "matched" and fid in findings
                else f"- Unresolved finding citation: `{_text(fid)}` (study binding: {binding})"
            )
        if statement.origin == "studied" and not statement.supported_by:
            index.append("No supporting finding recorded; attribution is unresolved.")
        index.append("")
    index += ["## Guidance and reasoning", ""]
    for position in brief.positions:
        pid = position_thread_id(position.question)
        target = _page("positions", pid)
        index.append(f"- [{_text(position.question)}]({target})")
        pages[target] = _position_page(position, findings, binding)
    index += ["", "## Concepts, mechanisms, and research notes", ""]
    for fid, finding in findings.items():
        target = _page("findings", fid)
        index.append(f"- {_text(finding.lens)}: [{_text(finding.title)}]({target})")
        pages[target] = _finding_page(finding, brief, sources, source_texts, binding, replaced)
    index += ["", "## Source library", ""]
    for sha, entry in sources.items():
        target = _page("sources", sha)
        index.append(f"- [{_text(entry.title or sha)}]({target})")
        pages[target] = _source_page(entry, findings)
    _append_playbook_pages(index, pages, normalized_playbooks, sources)
    index += ["", "## Open questions", ""]
    index += [f"- {_text(question)}" for question in brief.state.live + brief.state.unknown]
    index += [
        "",
        "## History and experience",
        "",
        "[Recorded position history](history.json). No investigations, outcomes, or practical experience are invented by this view.",
    ]
    if history and history.get("versions"):
        pages["history.md"] = _position_history(history, brief)
        index += ["", "[Read each recorded position and revision](history.md)"]
    _append_profile_shift_section(index, profile_card)
    if authored_notes_sha:
        index += [
            "",
            "## Authored notes",
            "",
            f"- [User-authored notes (preserved across rebuilds)](../../authored_notes.md) (`sha256:{authored_notes_sha[:12]}`)",
        ]
    pages["index.md"] = _document(study.expert_name, index)
    pages["history.json"] = _json(history)
    pages["currentness.md"] = _document(
        "Currentness and review limits",
        [
            "[Knowledge index](index.md)",
            "",
            f"Study observation: {_text(study.started_at or 'unknown')}",
            "",
            "This view regenerates retained understanding. It performs no new search or substantive review.",
            "",
            "Source observation, publication, version applicability, and advice quality are separate checks.",
            "",
            "No live preparation or qualification is implied. Position dates not recorded in the evidence graph remain unknown.",
            "",
            *_recorded_limits(study, brief, binding),
        ],
    )
    pages["manifest.json"] = _json(
        {
            "schema_version": "deepr-knowledge-view-v1",
            "identity": identity,
            "input_hashes": hashes,
            "files": {name: _hash(text) for name, text in sorted(pages.items())},
        }
    )
    return identity, pages


def _retained_source_texts(directory: Path, expert_name: str, entries: list[CorpusEntry]) -> dict[str, str]:
    """Use the same indexed identity and link checks as consultation."""
    root = directory / "corpus"
    if (root / "index.jsonl").resolve() != directory.resolve() / "corpus" / "index.jsonl":
        raise ValueError("Knowledge source index is redirected")
    corpus = CorpusStore(expert_name, storage_dir=root)
    return {e.sha256: text for e in entries if (text := corpus.read_verified(e.sha256)) is not None}


def _read_authored_notes_sha(root: Path, directory: Path) -> str:
    authored = root / "authored_notes.md"
    if not authored.is_file() or authored.is_symlink():
        return ""
    if authored.resolve() != (directory / "knowledge" / "authored_notes.md").resolve():
        raise ValueError("Authored notes path escapes the expert directory")
    return _hash(authored.read_bytes().decode("utf-8"))


def write_knowledge_view(
    directory: Path,
    *,
    study: StudyResult,
    brief: ExpertBrief,
    entries: list[CorpusEntry],
    history: dict[str, Any] | None = None,
    playbooks: Sequence[dict[str, Any]] | None = None,
    replaced: Mapping[str, str] | None = None,
    profile_card: Mapping[str, Any] | None = None,
) -> Path:
    """Keep immutable views and an index pointer, preserving authored content."""
    root = directory / "knowledge"
    authored_sha = _read_authored_notes_sha(root, directory) if root.exists() else ""
    source_texts = _retained_source_texts(directory, study.expert_name, entries)
    identity, pages = build_knowledge_view(
        study=study,
        brief=brief,
        entries=entries,
        history=history,
        source_texts=source_texts,
        playbooks=playbooks,
        replaced=replaced,
        profile_card=profile_card,
        authored_notes_sha=authored_sha,
    )
    pointer = root / "INDEX.md"
    if pointer.resolve() != directory.resolve() / "knowledge" / "INDEX.md":
        raise ValueError("Knowledge index escapes the expert directory")
    if pointer.exists() and not pointer.read_text(encoding="utf-8").startswith(MARKER):
        raise ValueError(f"Refusing to replace authored knowledge index: {pointer}")
    target = root / "views" / identity[:16]
    for relative, text in pages.items():
        path = target / relative
        if path.resolve() != directory.resolve() / path.relative_to(directory):
            raise ValueError("Knowledge output escapes the expert directory")
        # Compare bytes. Reading as text translates line endings, which made
        # an unchanged page look edited.
        if path.exists() and path.read_bytes() != text.encode("utf-8"):
            raise ValueError(f"Knowledge view changed or has conflicting content: {path}")
    for relative, text in pages.items():
        path = target / relative
        if not path.exists():
            atomic_write_text(path, text)
    atomic_write_text(
        pointer,
        _document(
            study.expert_name,
            [
                f"[Open linked knowledge](views/{identity[:16]}/index.md)",
                "",
                "Generated from retained research. Qualification and currentness require the linked evidence and review.",
            ],
        ),
    )
    return target / "index.md"
