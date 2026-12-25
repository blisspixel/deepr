"""Human consultation view of the same retained payload emitted as JSON."""

from __future__ import annotations

from typing import Any

from rich.console import Console
from rich.markdown import Markdown
from rich.text import Text

from deepr.cli.colors import ROLE_STYLES
from deepr.cli.companion import CompanionState, companion_allowed, render_companion
from deepr.experts.consult_support import recorded_statement
from deepr.experts.corpus_store import observation_text


def _text(console: Console, value: object) -> None:
    console.print(Text(str(value)))


def _section(console: Console, title: str) -> None:
    console.print()
    console.print(Text(title, style=ROLE_STYLES["accent"]))


def _grounds(
    console: Console,
    perspectives: list[dict[str, Any]],
    *,
    answer_citations: dict[str, Any] | None = None,
    citation_checks: dict[str, Any] | None = None,
) -> None:
    _section(console, "Grounds")
    if not perspectives:
        _text(console, "None recorded.")
        return
    for perspective in perspectives:
        _text(console, perspective.get("expert") or "Unnamed expert")
        context = perspective.get("context") or {}
        passages = context.get("passages") or []
        if passages:
            _text(console, f"{len(passages)} retained passages from {len({p['sha256'] for p in passages})} sources.")
            for passage in passages:
                console.print(
                    Text("\n".join("│ " + line for line in passage["text"].splitlines()), style=ROLE_STYLES["quote"])
                )
                observed = ""
                if "fetched_at" in passage:
                    observed = "; " + observation_text(passage.get("publisher", ""), passage.get("fetched_at", ""))
                _text(console, f"Source: {passage['origin']}{observed} ({passage['sha256']})")
        if context.get("orientation"):
            _text(console, context["orientation"])
        if not passages and not context.get("orientation"):
            console.print(Markdown(perspective.get("response") or "None recorded."))
    if isinstance(citation_checks, dict):
        _text(
            console,
            f"Advisory sentence check ({citation_checks.get('checker', 'local')}): "
            f"{citation_checks.get('supported_count', 0)} of {citation_checks.get('checked_pairs', 0)} "
            "cited pair(s) marked supported by delivered passage; not a truth guarantee.",
        )
    elif isinstance(answer_citations, dict):
        _text(
            console,
            f"Answer-level citation form check: {answer_citations.get('cited_sentence_count', 0)} of "
            f"{answer_citations.get('sentence_count', 0)} sentence(s) cited, "
            f"{answer_citations.get('unknown_alias_count', 0)} unknown key(s); semantic entailment unassessed.",
        )
    else:
        _text(console, "These are selected stored grounds; answer-level citation review is unassessed.")


def _evidence_audit_section(console: Console, audit: dict[str, Any] | None) -> None:
    if not isinstance(audit, dict):
        return
    counts = audit.get("counts") if isinstance(audit.get("counts"), dict) else {}
    gaps = list(audit.get("highest_risk_gaps") or [])
    if not counts and not gaps:
        return
    _section(console, "Citation & Evidence Audit")
    _text(
        console,
        f"Claim units: {counts.get('eligible_factual_claims', 0)} factual, "
        f"{counts.get('actually_assessed', 0)} assessed ({counts.get('supported', 0)} supported, "
        f"{counts.get('unsupported', 0)} unsupported, {counts.get('unassessed', 0)} unassessed); "
        f"{counts.get('non_claim_structure_excluded', 0)} heading/metadata line(s) excluded; "
        f"{counts.get('abstention_statements', 0)} abstention(s) preserved.",
    )
    for gap in gaps[:4]:
        _text(
            console, f"Risk gap ({gap.get('kind', 'unknown')} x{gap.get('count', 1)}): {gap.get('review_action', '')}"
        )


def _support(console: Console, perspectives: list[dict[str, Any]]) -> None:
    _section(console, "Support")
    if not perspectives:
        _text(console, "None recorded.")
    for perspective in perspectives:
        context = perspective.get("context") or {}
        _text(console, perspective.get("expert") or "Unnamed expert")
        positions = context.get("positions") or []
        if not positions:
            _text(console, "Position support label: none recorded.")
        for position in positions:
            label = recorded_statement(position.get("confidence")) or "none recorded"
            _text(console, f"{position['question']}: {label} (recorded label, not a probability).")
            if position.get("confidence_basis"):
                _text(console, f"Basis: {position['confidence_basis']}")
        if "findings_anchored" in context:
            _text(
                console,
                f"Findings anchored {context['findings_anchored']} of {context.get('findings_included', 0)} (recorded matches).",
            )
        else:
            _text(console, "Anchored finding counts: none recorded.")
        _text(console, f"Citation coverage: {context.get('coverage') or 'none recorded'}; not an advice-quality score.")
        for support in context.get("support") or []:
            if not support.get("resolved"):
                _text(
                    console,
                    f"Unresolved support for {support.get('question', 'position')}: study binding {support.get('study_binding', 'unknown')}.",
                )


def _currency(console: Console, payload: dict[str, Any]) -> None:
    _section(console, "Currency")
    freshness = (payload.get("context_delivery") or {}).get("freshness")
    if freshness == "stored_context_only":
        _text(console, "Stored context only; nothing checked live for this answer.")
    else:
        _text(console, f"Freshness: {freshness or 'none recorded'}; no live check established.")
    for perspective in payload.get("perspectives") or []:
        date = (perspective.get("context") or {}).get("studied_at") or "none recorded"
        _text(console, f"{perspective.get('expert')}: studied {date}.")
    _text(console, "Study time is an observation date, not proof that advice is current.")


def pushback_rows(payload: dict[str, Any]) -> list[str]:
    """One projection shared by the displayed Pushback section and its pose."""
    rows = []
    for item in payload.get("disagreements") or []:
        rows.append(f"Disagreements: {item}")
    for perspective in payload.get("perspectives") or []:
        context = perspective.get("context") or {}
        name = perspective.get("expert") or "Unnamed expert"
        rows.extend(f"{name}, recorded dissent: {item}" for item in context.get("recorded_dissent") or [])
        rows.extend(f"{name}, unknown: {item}" for item in context.get("unknown") or [])
        rows.extend(f"{name}, open question: {item}" for item in context.get("live") or [])
        for position in context.get("positions") or []:
            if revision := recorded_statement(position.get("would_change_my_mind")):
                rows.append(f"{name}, revision condition: {revision}")
    return list(dict.fromkeys(rows))


def _pushback(console: Console, payload: dict[str, Any]) -> None:
    _section(console, "Pushback")
    rows = pushback_rows(payload)
    for row in rows:
        _text(console, row)
    if not rows:
        _text(console, "None recorded; this is not proof of consensus. Premise challenge is not separately assessed.")
    for item in payload.get("agreements") or []:
        _text(console, f"Agreements: {item}")


def _delivery(console: Console, manifest: object) -> None:
    """Name each position whose cited evidence did not all reach the model."""
    experts = manifest.get("experts") if isinstance(manifest, dict) else None
    for expert in experts if isinstance(experts, list) else []:
        for position in expert.get("positions") or [] if isinstance(expert, dict) else []:
            status = position.get("status") if isinstance(position, dict) else None
            if status not in {"partial", "absent", "omitted"}:
                continue
            missing = [*position.get("omitted_by_limit", []), *position.get("unavailable", [])]
            unresolved = [item for item in position.get("unresolved_support", []) if item not in missing]
            detail = f"; not delivered: {', '.join(str(item) for item in missing)}" if missing else ""
            if unresolved:
                detail += f"; delivered but unresolved: {', '.join(str(item) for item in unresolved)}"
            _text(console, f"Delivered support for {position.get('question') or 'position'}: {status}{detail}.")


def _render_answer(console: Console, payload: dict[str, Any], *, citation_style: str) -> None:
    answer = payload.get("answer") or "None recorded."
    citations = payload.get("answer_citations")
    delivery = payload.get("context_delivery") or {}
    manifest = delivery.get("delivery_manifest")
    if isinstance(citations, dict) and isinstance(manifest, dict) and payload.get("answer"):
        from deepr.experts.consult_citations import render_answer_citations

        body, footnotes = render_answer_citations(str(answer), manifest, style=citation_style)
        console.print(Markdown(body or "None recorded."))
        for note in footnotes:
            _text(console, note)
    else:
        console.print(Markdown(answer))


def render_consult(payload: dict[str, Any], console: Console, *, citation_style: str = "footnotes") -> None:
    """Never slice the answer or modify the machine-readable artifact."""
    console.print(Text("Position / Synthesis", style="bold"))
    _render_answer(console, payload, citation_style=citation_style)
    status = payload.get("synthesis_status") or "unknown"
    if status != "completed":
        reason = payload.get("synthesis_error_type") if status == "failed" else payload.get("synthesis_stop_reason")
        reason = (
            reason or payload.get("synthesis_error_type") or payload.get("synthesis_stop_reason") or "none recorded"
        )
        _text(console, f"Synthesis is incomplete: {status} ({reason}).")
        form = payload.get("response_form") or {}
        if reason == "ResponseWordLimit" and isinstance(form, dict):
            _text(console, f"Response form: {form.get('actual_words')} words; maximum {form.get('max_words')}.")
    perspectives = payload.get("perspectives") or []
    _grounds(
        console,
        perspectives,
        answer_citations=payload.get("answer_citations"),
        citation_checks=payload.get("answer_citation_checks"),
    )
    _evidence_audit_section(console, payload.get("citation_evidence_audit"))
    _support(console, perspectives)
    _currency(console, payload)
    _pushback(console, payload)
    delivery = payload.get("context_delivery") or {}
    for line in str(delivery.get("user_prompt") or "").splitlines():
        if line.startswith("[") and "context block(s) omitted by the prompt limit:" in line:
            _text(console, line)
    _delivery(console, delivery.get("delivery_manifest"))
    _text(console, "Mode: one-shot stored-context council; experts do not exchange turns")
    capacity = payload.get("capacity") or {}
    route = " ".join(str(capacity[key]) for key in ("synthesis_backend", "model") if capacity.get(key))
    footer = Text(
        f"${payload.get('cost_usd', 0):.4f} {route} | Knowledge writes: none; review-only output.",
        style=ROLE_STYLES["muted"],
    )
    if companion_allowed(console):
        pose: CompanionState = "error"
        if status == "completed" and payload.get("experts_consulted"):
            pose = "skeptical" if pushback_rows(payload) else "success"
        console.print(render_companion(pose, footer, console=console))
    else:
        console.print(footer)
