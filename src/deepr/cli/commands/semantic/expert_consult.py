"""`deepr expert consult` - consult a team of experts as one knowledge transaction.

Extracted from experts.py (file-size cap). Routes a question to the relevant
experts (or an explicit set), gathers bounded perspectives, and synthesizes one
calibrated answer with agreements/disagreements - the single, bounded "knowledge
transaction" in docs/design/agentic-harness-boundary.md. This is the first-class
verb so any agentic harness can consult Deepr's expert team via one command (and
the matching MCP tool) instead of scripting the council.
"""

from __future__ import annotations

import asyncio
import json as _json
import sys
from dataclasses import replace
from math import isfinite
from pathlib import Path
from typing import Any, NoReturn

import click

from deepr.cli.colors import console, print_error, print_next, print_warning
from deepr.cli.commands.semantic.experts import expert
from deepr.cli.companion import companion_allowed, companion_work, print_companion
from deepr.cli.run_progress import run_progress

# Shared core (also used by the deepr_consult_experts MCP tool). Re-exported so
# existing importers/tests keep working.
from deepr.experts.consult import (
    MAX_CONSULT_EXPERTS,
    ConsultBackendError,
    build_consult_payload,
    build_synthesis_backend,
    run_consult,
)
from deepr.experts.consult_transaction import (
    DEFAULT_CONSULT_MAX_ELAPSED_SECONDS,
    MAX_CONSULT_MAX_ELAPSED_SECONDS,
    ConsultElapsedLimitError,
    ConsultStorageError,
    execute_consult_transaction,
    requested_consult_capacity,
)
from deepr.utils.atomic_io import atomic_write_json

__all__ = ["build_consult_payload", "expert_consult", "run_consult"]


def _refuse(
    message: str,
    *,
    json_output: bool,
    code: str,
    category: str,
    hint: str,
    exit_code: int = 2,
    retryable: bool = False,
) -> NoReturn:
    from deepr.cli.output import OperationResult

    if json_output:
        result = OperationResult(False, 0, 0, error=message, error_code=code, category=category, retryable=retryable)
        click.echo(_json.dumps(result.error_payload(hint=hint)))
    else:
        if companion_allowed(console):
            print_companion("error", message, console=console)
        else:
            print_error(message)
        if hint.startswith("deepr "):
            print_next(hint)
    sys.exit(exit_code)


def _build_cli_synthesis_backend(
    *,
    use_local: bool,
    local_model: str | None,
    plan_backend: str | None,
    plan_model: str | None,
    api_provider: str | None,
    api_model: str | None,
    json_output: bool,
):
    try:
        backend = build_synthesis_backend(
            use_local=use_local,
            local_model=local_model,
            plan_backend=plan_backend,
            plan_model=plan_model,
            api_provider=api_provider,
            api_model=api_model,
        )
    except ConsultBackendError as exc:
        raise click.UsageError(str(exc)) from exc
    if backend.tos_note and not json_output:
        print_warning(backend.tos_note)
    return backend


def _render(payload: dict[str, Any], *, citation_style: str = "footnotes") -> None:
    from deepr.cli.consult_render import render_consult

    render_consult(payload, console, citation_style=citation_style)
    inspection = payload.get("corpus_tools")
    if isinstance(inspection, dict):
        click.echo(
            f"Corpus inspection retrieved {len(inspection.get('retrieved_sha256', []))} sources, "
            f"delivered {len(inspection.get('delivered_sha256', []))} to the helper and "
            f"explicitly selected {len(inspection.get('cited_sha256', []))} "
            f"({inspection.get('selection_status', 'unknown')})."
        )
        click.echo("Search snippets are for discovery only. Selection does not verify a claim.")


def _validate_consult_limits(
    *,
    budget: float,
    max_elapsed_seconds: float,
    json_output: bool = False,
) -> None:
    if not isfinite(budget) or budget < 0:
        _refuse(
            "--budget must be finite and non-negative.",
            json_output=json_output,
            code="CONSULT_INVALID_BUDGET",
            category="validation",
            hint="deepr expert consult --help",
        )
    if (
        not isfinite(max_elapsed_seconds)
        or max_elapsed_seconds <= 0
        or max_elapsed_seconds > MAX_CONSULT_MAX_ELAPSED_SECONDS
    ):
        _refuse(
            "--max-elapsed-seconds must be finite, greater than zero, and no more than 21600.",
            json_output=json_output,
            code="CONSULT_INVALID_DEADLINE",
            category="validation",
            hint="deepr expert consult --help",
        )


def _requested_capacity(
    *,
    use_local: bool,
    local_model: str | None,
    plan_backend: str | None,
    plan_model: str | None,
    api_provider: str | None,
    api_model: str | None,
) -> tuple[str, dict[str, object]]:
    backend_mode = "local" if use_local else "plan" if plan_backend else "api"
    capacity = requested_consult_capacity(
        backend_mode=backend_mode,
        provider=("local" if use_local else f"plan_quota:{plan_backend}" if plan_backend else api_provider or "openai"),
        model=(local_model or "" if use_local else plan_model or "" if plan_backend else api_model or ""),
    )
    return backend_mode, capacity


def _make_backend_factory(
    *,
    experts: tuple[str, ...],
    use_local: bool,
    local_model: str | None,
    plan_backend: str | None,
    plan_model: str | None,
    api_provider: str | None,
    api_model: str | None,
    json_output: bool,
):
    async def build_backend():
        resolved_local_model = local_model
        selection = ""
        if use_local:
            from deepr.experts.consult import resolve_consult_local_model

            resolved_local_model, selection = await resolve_consult_local_model(list(experts), local_model)
        backend = await asyncio.to_thread(
            _build_cli_synthesis_backend,
            use_local=use_local,
            local_model=resolved_local_model,
            plan_backend=plan_backend,
            plan_model=plan_model,
            api_provider=api_provider,
            api_model=api_model,
            json_output=json_output,
        )
        return (
            replace(backend, model_selection=selection, note=f"{backend.note}; model selection: {selection}")
            if use_local
            else backend
        )

    return build_backend


def _make_report_callbacks(json_output: bool):
    def report_started(trace_id: str) -> None:
        if not json_output:
            console.print(f"[muted]Consult trace: {trace_id}[/muted]")

    def report_backend(backend: Any) -> None:
        if backend.note and not json_output:
            console.print(f"[muted]{backend.note}[/muted]")

    return report_started, report_backend


def _cli_corpus_tools(
    allow_corpus_tools: bool,
    prepare_python: Path | None,
    experts: tuple[str, ...],
    backend_mode: str,
    budget: float,
    *,
    json_output: bool,
) -> tuple[tuple[str, ...], bool]:
    """Validate opt-in bounded $0 local corpus inspection mode."""
    if not allow_corpus_tools:
        return experts, False
    if prepare_python is not None or backend_mode != "local" or budget != 0 or len(experts) != 1:
        _refuse(
            "Corpus tools require one explicit -e expert, local synthesis (--local), zero budget, "
            "and cannot be combined with --prepare-python.",
            json_output=json_output,
            code="CONSULT_CORPUS_TOOLS_INVALID",
            category="config",
            hint="deepr expert consult --help",
        )
    try:
        from deepr.experts.profile_store import ExpertStore

        profile = ExpertStore(create=False).load(experts[0], persist_migration=False)
    except Exception:
        profile = None
    if profile is None:
        _refuse(
            f"Expert unavailable for local corpus tools: {experts[0]}",
            json_output=json_output,
            code="CONSULT_CORPUS_TOOLS_INVALID",
            category="config",
            hint="deepr expert list",
        )
    return (profile.name,), True


def _make_corpus_tools_runner(captured: dict[str, Any]):
    async def run_with_corpus_tools(
        consult_question: str,
        requested_experts: list[str],
        consult_max_experts: int,
        consult_budget: float,
        *,
        synthesis_client: Any = None,
        synthesis_model: str | None = None,
        synthesis_provider: str = "openai",
        allow_live_fallback: bool = False,
        progress_callback: Any = None,
        prepared: Any = None,
        preparation_delivery_callback: Any = None,
    ) -> dict[str, Any]:
        from deepr.experts.local_corpus_tools import run_local_corpus_tool_loop

        loop_result = await run_local_corpus_tool_loop(
            synthesis_client,
            model=str(synthesis_model or ""),
            question=consult_question,
            expert_name=requested_experts[0],
        )
        captured["value"] = loop_result.to_dict()
        effective_question = consult_question
        if supplement := loop_result.supplemental_context:
            effective_question = f"{consult_question}\n\n{supplement}"
        return await run_consult(
            effective_question,
            requested_experts,
            consult_max_experts,
            consult_budget,
            synthesis_client=synthesis_client,
            synthesis_model=synthesis_model,
            synthesis_provider=synthesis_provider,
            allow_live_fallback=allow_live_fallback,
            progress_callback=progress_callback,
            prepared=prepared,
            preparation_delivery_callback=preparation_delivery_callback,
        )

    return run_with_corpus_tools


def _execute_cli_consult(
    *,
    question: str,
    experts: tuple[str, ...],
    max_experts: int,
    budget: float,
    backend_mode: str,
    backend_factory: Any,
    capacity_request: dict[str, object],
    max_elapsed_seconds: float,
    report_started: Any,
    report_backend: Any,
    json_output: bool = False,
    preparation: Any = None,
    allow_corpus_tools: bool = False,
    per_position_freshness: bool = False,
    cite_sentences: bool = False,
) -> dict[str, Any]:
    captured_corpus_tools: dict[str, Any] = {}
    selected_runner = _make_corpus_tools_runner(captured_corpus_tools) if allow_corpus_tools else run_consult
    try:
        from deepr.experts.briefed_perspective import per_position_freshness_scope
        from deepr.experts.consult_citations import citation_aliases_scope

        with (
            per_position_freshness_scope(per_position_freshness),
            citation_aliases_scope(cite_sentences),
            run_progress("Consult", phase="preparing experts and capacity") as progress,
            companion_work("Consult synthesis", console=console, enabled=not json_output, report_error=False),
        ):

            def started(trace_id: str) -> Any:
                progress.set_trace(trace_id)
                return report_started(trace_id)

            def backend_ready(backend: Any) -> Any:
                progress.set_phase("waiting for model generation")
                return report_backend(backend)

            payload = asyncio.run(
                execute_consult_transaction(
                    question=question,
                    requested_experts=list(experts),
                    max_experts=max_experts,
                    budget=budget,
                    backend_mode=backend_mode,
                    backend_factory=backend_factory,
                    requested_capacity=capacity_request,
                    max_elapsed_seconds=max_elapsed_seconds,
                    run_consult_fn=selected_runner,
                    on_started=started,
                    on_backend_ready=backend_ready,
                    **({"preparation": preparation} if preparation is not None else {}),
                )
            )
            if "value" in captured_corpus_tools:
                payload["corpus_tools"] = captured_corpus_tools["value"]
            return payload
    except (click.UsageError, ConsultBackendError) as exc:
        _refuse(
            "Prepared consultation capacity is unavailable; inspect the protected operation receipt."
            if preparation is not None
            else str(exc),
            json_output=json_output,
            code="CONSULT_CAPACITY_UNAVAILABLE",
            category="config",
            hint="deepr capacity --probe" if backend_mode == "local" else "deepr capacity",
        )
    except ConsultElapsedLimitError as exc:
        guidance = "retry safely" if exc.retryable else "do not retry the full consultation"
        _refuse(
            f"{exc} {guidance}.",
            json_output=json_output,
            code="CONSULT_DEADLINE_EXCEEDED",
            category="timeout",
            hint=guidance,
            exit_code=1,
            retryable=exc.retryable,
        )
    except ConsultStorageError as exc:
        guidance = "retry safely" if exc.retryable else "do not retry the full consultation"
        _refuse(
            f"Consultation storage failed; {guidance}: {exc}",
            json_output=json_output,
            code="CONSULT_STORAGE_FAILED",
            category="storage",
            hint=guidance,
            exit_code=1,
            retryable=exc.retryable,
        )
    except Exception as exc:
        _refuse(
            "Prepared consultation failed; inspect its protected receipt before retrying."
            if preparation is not None
            else f"Consultation failed: {exc}",
            json_output=json_output,
            code="CONSULT_PREPARATION_FAILED"
            if preparation is not None
            else getattr(exc, "error_code", "CONSULT_FAILED"),
            category="internal" if preparation is not None else getattr(exc, "category", "internal"),
            hint="Inspect the retained consultation trace before retrying.",
            exit_code=1,
            retryable=False if preparation is not None else bool(getattr(exc, "retryable", False)),
        )


def _cli_preparation(
    path: Path | None, experts: tuple[str, ...], backend_mode: str, budget: float, *, json_output: bool
):
    """Read one bounded explicit request; caller identity and root stay internal."""
    if path is None:
        return experts, None
    if backend_mode != "local" or budget != 0 or len(experts) != 1:
        _refuse(
            "Preparation requires one explicit expert, local synthesis and zero budget.",
            json_output=json_output,
            code="CONSULT_PREPARATION_INVALID",
            category="config",
            hint="deepr expert consult --help",
        )
    try:
        from deepr.config import runtime_data_path
        from deepr.experts.preparation_contracts import PreparationRequest
        from deepr.experts.preparation_privacy import preparation_cli_scope
        from deepr.experts.preparation_service import PreparationAdmission
        from deepr.experts.profile_store import ExpertStore

        with path.open("rb") as handle:
            request = PreparationRequest.from_json(handle.read(16_385))
        profile = ExpertStore(create=False).load(experts[0], persist_migration=False)
        if profile is None:
            raise ValueError("Prepared expert unavailable")
        canonical = (profile.name,)
        return canonical, PreparationAdmission(
            request, preparation_cli_scope(), runtime_data_path("preparation").absolute()
        )
    except Exception:
        _refuse(
            "Preparation request or local ownership is unavailable; expected an enabled v1 Python request of at most 16 KiB.",
            json_output=json_output,
            code="CONSULT_PREPARATION_INVALID",
            category="config",
            hint="deepr expert consult --help",
        )


def _choose_advisory_checker_model(local_model: str | None) -> str | None:
    """Pick an installed $0 local checker model, preferring a dedicated guardian classifier."""
    from deepr.backends.local import available_local_models, default_local_model
    from deepr.backends.local_fit import model_task_hygiene_class

    try:
        installed = available_local_models()
    except Exception:
        installed = []
    for candidate in installed:
        if model_task_hygiene_class(candidate) == "guardian":
            return candidate
    if local_model:
        return local_model
    return default_local_model(task_class="entailment")


def _attach_advisory_citation_checks(payload: dict[str, Any], *, local_model: str | None) -> None:
    """Run an advisory local $0 sentence-against-delivered-passage check when requested."""
    delivery = payload.get("context_delivery") if isinstance(payload, dict) else None
    if not isinstance(delivery, dict):
        return
    manifest = delivery.get("delivery_manifest")
    user_prompt = str(delivery.get("user_prompt") or "")
    answer = str(payload.get("answer") or "")
    if not isinstance(manifest, dict) or not answer or not user_prompt:
        return

    from deepr.backends.local import ollama_chat_client
    from deepr.cli.commands.semantic.grounding_support import build_grounding_checker
    from deepr.experts.consult_citations import check_cited_sentences

    checker_model = _choose_advisory_checker_model(local_model)
    if not checker_model:
        payload["answer_citation_checks"] = {
            "schema_version": "deepr-answer-citation-checks-v1",
            "advisory": True,
            "checker": "unavailable",
            "checked_pairs": 0,
            "supported_count": 0,
            "unsupported_count": 0,
            "unverified_count": 0,
            "results": [],
        }
        return
    checker = build_grounding_checker(
        enabled=True,
        checker_plan=None,
        checker_plan_model=None,
        maker_vendor="ollama",
        default_client=ollama_chat_client(),
        default_vendor="ollama",
        default_model=checker_model,
        checker_template="auto",
    )
    if checker is None:
        return
    payload["answer_citation_checks"] = asyncio.run(
        check_cited_sentences(
            answer,
            manifest,
            user_prompt=user_prompt,
            checker=checker,
            checker_label=f"local:{checker_model}",
        )
    )
    from deepr.experts.citation_evidence_audit import audit_substantive_citations

    payload["citation_evidence_audit"] = audit_substantive_citations(
        answer,
        manifest,
        user_prompt=user_prompt,
        advisory_checks=payload["answer_citation_checks"],
    )


def _emit_consult_result(
    payload: dict[str, Any],
    *,
    json_output: bool,
    output: Path | None,
    citation_style: str = "footnotes",
) -> None:
    if output is not None:
        try:
            atomic_write_json(output, payload, indent=2, fsync=True)
        except OSError as exc:
            _refuse(
                f"Could not write consult artifact: {exc}",
                json_output=json_output,
                code="CONSULT_OUTPUT_FAILED",
                category="storage",
                exit_code=1,
                hint="Inspect the retained consultation trace; retry saving rather than consulting.",
            )
    if json_output:
        click.echo(_json.dumps(payload, indent=2))
    else:
        _render(payload, citation_style=citation_style)
        if output is not None:
            click.echo(f"Wrote consult artifact: {output}")

    if not payload["experts_consulted"]:
        if not json_output:
            print_warning("No experts were consulted - create experts first or name them with -e.")
        sys.exit(2)
    if payload["synthesis_status"] == "skipped_no_valid_perspectives":
        if not json_output:
            print_warning("No usable perspective; the expert may be unformed.")
            print_next('deepr expert build "NAME"')
        sys.exit(2)
    if payload["synthesis_status"] not in {"completed", "skipped_no_valid_perspectives"}:
        sys.exit(1)


@expert.command(name="consult")
@click.argument("question")
@click.option(
    "--expert",
    "-e",
    "experts",
    multiple=True,
    help="Expert to include (repeatable). Omit to auto-select relevant experts.",
)
@click.option(
    "--max-experts",
    type=click.IntRange(1, MAX_CONSULT_EXPERTS),
    default=3,
    show_default=True,
    help="Max experts when auto-selecting (capped at 10).",
)
@click.option(
    "--budget",
    "-b",
    default=0.0,
    show_default=True,
    help="Hard transaction ceiling. Local and plan synthesis cost $0 in Deepr; metered API synthesis is disabled.",
)
@click.option(
    "--provider",
    "api_provider",
    type=click.Choice(["openai", "anthropic"], case_sensitive=False),
    default=None,
    help="Compatibility input only. Metered API synthesis is disabled.",
)
@click.option("--model", "api_model", default=None, help="Compatibility input only. Metered API synthesis is disabled.")
@click.option("--local", "use_local", is_flag=True, help="Use local Ollama synthesis at $0. This is the default.")
@click.option(
    "--local-model",
    default=None,
    help="Local model: explicit override, then one named local profile, then environment/inventory.",
)
@click.option("--plan", "plan_backend", default=None, help="Use an explicit plan-quota CLI for synthesis.")
@click.option("--plan-model", default=None, help="Model hint for the plan-quota CLI.")
@click.option(
    "--prepare-python",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    default=None,
    help="Opt in to bounded PyPI metadata checks using a v1 Python preparation JSON request. Requires one -e expert and local synthesis.",
)
@click.option(
    "--allow-corpus-tools",
    is_flag=True,
    default=False,
    help="Opt in to bounded $0 local corpus lookup tools before synthesis. Requires one -e expert and local synthesis.",
)
@click.option(
    "--max-elapsed-seconds",
    default=DEFAULT_CONSULT_MAX_ELAPSED_SECONDS,
    show_default=True,
    help=(
        "Cumulative ceiling for cancellable consult work and lifecycle checkpoints. "
        "Durable writes are awaited off the event loop and lock waits are bounded separately; "
        "no backend fallback occurs."
    ),
)
@click.option("--json", "json_output", is_flag=True, help="Emit the versioned consult artifact (deepr-consult-v1).")
@click.option(
    "--output",
    type=click.Path(dir_okay=False, path_type=Path),
    help="Explicit path for the full consult artifact. No file is written here by default.",
)
@click.option("-y", "--yes", is_flag=True, help="Run without an interactive confirmation.")
@click.option(
    "--confirm-metered-cost",
    is_flag=True,
    help="Legacy compatibility flag. It cannot enable metered API synthesis.",
)
@click.option(
    "--per-position-freshness",
    is_flag=True,
    help="Scope brief freshness demotion to affected positions rather than the entire brief.",
)
@click.option(
    "--cite-sentences",
    is_flag=True,
    help="Include compact block aliases ([P1], [F1], [S1]) and audit sentence-level citations in the response.",
)
@click.option(
    "--citation-style",
    type=click.Choice(["footnotes", "hidden", "inline"], case_sensitive=False),
    default="footnotes",
    show_default=True,
    metavar="STYLE",
    help="How terminal output renders sentence citation aliases: footnotes, hidden, or inline.",
)
@click.option(
    "--check-citations",
    is_flag=True,
    help="Run an advisory local $0 check over each cited sentence and delivered passage (implies --cite-sentences).",
)
def expert_consult(
    question,
    experts,
    max_experts,
    budget,
    api_provider,
    api_model,
    use_local,
    local_model,
    plan_backend,
    plan_model,
    max_elapsed_seconds,
    json_output,
    output,
    yes,
    confirm_metered_cost,
    per_position_freshness=False,
    cite_sentences=False,
    citation_style="footnotes",
    check_citations=False,
    prepare_python=None,
    allow_corpus_tools=False,
):
    """Consult a team of experts and synthesize one calibrated answer.

    One bounded knowledge transaction: route to the relevant experts (or the ones
    you name with -e), read a stored perspective from each, and synthesize an
    answer with agreements and dissent. Experts do not exchange model-generated
    turns, and the consultation never writes beliefs or graph state.

    \b
    EXAMPLES:
      deepr expert consult "How should we harden absorption provenance?"
      deepr expert consult "Cost vs quality tradeoff?" -e "AI Cost Optimization" -e "LLM Evaluation and Calibration"
      deepr expert consult "What changed in MCP?" --json
      deepr expert consult "What should change next?" --plan claude --json
    """
    if api_provider or api_model or confirm_metered_cost:
        _refuse(
            "Metered API synthesis is disabled for expert consults. Use the default local Ollama backend "
            "or select an explicit safety-eligible plan with --plan.",
            json_output=json_output,
            code="CONSULT_METERED_DISABLED",
            category="config",
            hint="deepr capacity",
        )
    if not plan_backend:
        use_local = True
    local_model = (local_model or "").strip() or None
    _validate_consult_limits(
        budget=budget,
        max_elapsed_seconds=max_elapsed_seconds,
        json_output=json_output,
    )
    backend_mode, capacity_request = _requested_capacity(
        use_local=use_local,
        local_model=local_model,
        plan_backend=plan_backend,
        plan_model=plan_model,
        api_provider=api_provider,
        api_model=api_model,
    )
    experts, preparation = _cli_preparation(prepare_python, experts, backend_mode, budget, json_output=json_output)
    experts, corpus_tools_enabled = _cli_corpus_tools(
        allow_corpus_tools, prepare_python, experts, backend_mode, budget, json_output=json_output
    )

    backend_factory = _make_backend_factory(
        experts=experts,
        use_local=use_local,
        local_model=local_model,
        plan_backend=plan_backend,
        plan_model=plan_model,
        api_provider=api_provider,
        api_model=api_model,
        json_output=json_output,
    )
    report_started, report_backend = _make_report_callbacks(json_output)
    payload = _execute_cli_consult(
        question=question,
        experts=experts,
        max_experts=max_experts,
        budget=budget,
        backend_mode=backend_mode,
        backend_factory=backend_factory,
        capacity_request=capacity_request,
        max_elapsed_seconds=max_elapsed_seconds,
        report_started=report_started,
        report_backend=report_backend,
        json_output=json_output,
        allow_corpus_tools=corpus_tools_enabled,
        per_position_freshness=per_position_freshness,
        cite_sentences=cite_sentences or check_citations,
        **({"preparation": preparation} if preparation is not None else {}),
    )
    if check_citations:
        _attach_advisory_citation_checks(payload, local_model=local_model)
    _emit_consult_result(payload, json_output=json_output, output=output, citation_style=citation_style.lower())
