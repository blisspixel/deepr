"""Capacity selection for ``deepr expert study`` ($0 local or prepaid plan).

A study pass is several model calls over a whole corpus, so it is exactly the
work that must not land on a metered API by accident. This module resolves one
completion callable and states plainly what it costs:

- **local**: Ollama, $0, the default and the recommended path.
- **plan**: a prepaid plan CLI, $0 at the margin, only where the adapter is not
  metered at the margin.
- **metered**: refused. There is no ``--api`` flag here. Study is the highest
  call-count surface in the expert loop, and paid dispatch is frozen.

Mirrors the backend selection in ``expert_absorb_support`` rather than inventing
a second capacity story, so the same adapters, the same block reasons, and the
same terms-of-service notes apply.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from deepr.experts.study import StudyCompletion

logger = logging.getLogger(__name__)


class StudyBackendError(ValueError):
    """Setup failure that must exit non-zero before any model call."""


class StudyOutputBoundError(StudyBackendError):
    """A response stopped at its context or output bound.

    The message is composed only from Deepr's own text and token counts, so
    it is safe to record where the failure is reported to the operator.
    """

    operator_detail = True


BRIEF_OUTPUT_RESERVE_TOKENS = 6000
"""Context a local brief keeps free for its answer.

Measured on qwen3.6:27b at a 16,384-token context: a 56,497-character brief
prompt took 14,202 tokens, and the answer stopped at the context edge after
2,182 tokens, so no brief was produced.
"""
_BRIEF_CHARS_PER_TOKEN = 3.5
"""Below the 3.98 characters per token measured on that prompt, for margin."""


def brief_prompt_allowance(context_tokens: int) -> int:
    """Brief prompt characters that fit this context with the output reserve kept free."""
    from deepr.experts.brief_selection import MAX_BRIEF_PROMPT_CHARS

    usable = max(0, context_tokens - BRIEF_OUTPUT_RESERVE_TOKENS)
    return max(1, min(MAX_BRIEF_PROMPT_CHARS, int(usable * _BRIEF_CHARS_PER_TOKEN)))


_LOCAL_CHUNK_CHARS = 14_000
"""Corpus chars per call on a local model.

Conservative, and pending a re-measurement: the run that motivated this number
used a 16,384-token ``num_ctx`` against a ~41,000-token prompt, and Ollama
truncates over-length input silently from the front, which would have removed
the output contract sitting at the top of the prompt. The model may have
returned prose because it never saw the instruction, not because it could not
follow it.
"""

_PLAN_CHUNK_CHARS = 200_000
"""Corpus chars per call on a prepaid plan model.

Measured on plan:claude: 200,000 corpus chars became a 567,000-char prompt and
the output contract held. Applying the local limit here was costing far more
than call count. A lens that only ever sees one source cannot compare sources,
so chunking small made cross-source contention impossible rather than rare.
"""


@dataclass(frozen=True)
class StudyBackend:
    """A resolved completion callable plus what it costs and where it runs."""

    completion: StudyCompletion
    capacity_source: str
    cost_note: str
    chunk_chars: int = _LOCAL_CHUNK_CHARS
    """How much corpus this tier can hold in one call and still stay structured."""
    model: str = ""
    """What ran inside the dispatch, where Deepr chose it.

    Empty for a plan CLI invoked without an explicit model, because the CLI
    picks for itself and Deepr sees the process rather than that decision.
    Recorded so an artifact can say which model read the corpus - the single
    largest determinant of what a study pass finds, and previously discarded."""
    preflight: Callable[[], Awaitable[None]] | None = None
    model_contract: Callable[[], dict[str, Any]] | None = None
    max_output_tokens: int | None = None
    """The dispatched output ceiling, or unknown for a legacy/custom callable."""
    brief_prompt_chars: int | None = None
    """Brief prompt allowance that leaves room for the answer, or None for the default."""


def _completion_from_chat_client(client: Any, model: str, *, max_tokens: int) -> StudyCompletion:
    """Adapt an OpenAI-style plan client to the study pass callable."""
    extra_body: dict[str, Any] = {"keep_alive": "10m"}

    async def _completion(prompt: str) -> str:
        response = await client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=max_tokens,
            extra_body=extra_body,
        )
        choices = getattr(response, "choices", None) or []
        if not choices:
            return ""
        text = getattr(choices[0].message, "content", "") or ""
        if getattr(choices[0], "finish_reason", "") == "length":
            # A lens that produced 90% of its JSON and hit the ceiling is a
            # truncation, not a model that cannot follow the format. Saying
            # "no JSON object in response" sends the reader after the wrong
            # problem; the actual fix is a larger budget or fewer sources.
            raise StudyOutputBoundError(
                f"response hit the {max_tokens}-token output limit and was cut off "
                "mid-structure. Lower --max-corpus-chars so each call has less to "
                "report on, or run fewer lenses per pass."
            )
        return text

    return _completion


def _completion_from_native_ollama(
    backend: Any,
    model: str,
    *,
    max_tokens: int,
    context_tokens: int,
) -> StudyCompletion:
    """Adapt the native local backend while binding the real context window.

    Ollama's OpenAI-compatible endpoint does not accept ``num_ctx``. Passing
    the field through ``extra_body`` is silently ignored and can materialize a
    model's full advertised context, pushing an otherwise fitting model onto
    CPU. The native endpoint accepts ``options.num_ctx`` and the backend also
    proves cloud execution is disabled and the exact model exists locally.
    """
    from deepr.experts.chat_backends import ExpertChatRequest

    async def _completion(prompt: str) -> str:
        result = await backend.complete(
            ExpertChatRequest(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                extra={
                    "max_tokens": max_tokens,
                    "num_ctx": context_tokens,
                    "response_format": {"type": "json_object"},
                    "temperature": 0.2,
                    # Omitting think leaves a reasoning model on its own default,
                    # which for qwen3.6 is to think. Measured on a 7,886-token brief
                    # prompt: thinking spent 8,498 tokens and never answered; with
                    # think off the same prompt answered in 2,902 tokens and 70 s.
                    "think": False,
                },
            )
        )
        if result.stop_reason == "length":
            raise StudyOutputBoundError(
                f"response reached its context or output bound ({context_tokens}-token context, "
                f"{max_tokens}-token output ceiling; observed "
                f"{getattr(result.usage, 'prompt_tokens', 'unknown')} input and "
                f"{getattr(result.usage, 'completion_tokens', 'unknown')} generated tokens). "
                "No complete result was accepted. Reduce the material per call; reasoning "
                "and the final answer share the available generation budget."
            )
        return result.text

    return _completion


def build_study_backend(
    *,
    profile: Any,
    local: bool = False,
    plan: str | None = None,
    plan_model: str | None = None,
    model: str | None = None,
    max_tokens: int = 16000,
    native_timeout_seconds: int | None = None,
    native_max_output_tokens: int | None = None,
    native_reasoning_budget_tokens: int | None = None,
) -> StudyBackend:
    """Resolve the completion callable for one study pass.

    Local is the default when nothing is specified: a study pass is many calls,
    and the safe default for many calls is the one that cannot bill.
    """
    named = [p.strip() for p in str(plan or "").split(",") if p.strip()]
    if any(
        value is not None
        for value in (native_timeout_seconds, native_max_output_tokens, native_reasoning_budget_tokens)
    ):
        return _build_explicit_native_study_backend(
            local=local,
            named=named,
            model=model,
            max_tokens=max_tokens,
            native_timeout_seconds=native_timeout_seconds,
            native_max_output_tokens=native_max_output_tokens,
            native_reasoning_budget_tokens=native_reasoning_budget_tokens,
        )
    if len(named) > 1:
        return _build_pooled_backend(profile=profile, plans=named, max_tokens=max_tokens)
    if named:
        return _build_plan_backend(plan=named[0], plan_model=plan_model, max_tokens=max_tokens)
    if local:
        return _build_local_backend(profile=profile, model=model, max_tokens=max_tokens)

    # Neither was asked for: prefer prepaid plan quota, then local.
    #
    # Both are $0 at the margin, so the tie-breakers are quality and machine
    # cost. A plan CLI runs a frontier-class model and leaves the GPU alone; the
    # local path runs whatever fits in free VRAM and holds the card for the
    # duration. Preferring plan is therefore better work at no extra money, and
    # local remains the guaranteed floor when no plan capacity is usable.
    #
    # Pooled when more than one is auto-routable, so a mid-run exhaustion moves
    # to the next plan rather than ending the run with idle capacity sitting
    # beside it. Only auto-routable adapters are eligible here: the others are
    # explicit-only for tool-confinement reasons, which is a consent gate and
    # not something a default may quietly cross.
    preferred = _preferred_plan_backends()
    if len(preferred) > 1:
        try:
            return _build_pooled_backend(profile=profile, plans=preferred, max_tokens=max_tokens)
        except StudyBackendError:
            pass
    for backend in preferred:
        try:
            return _build_plan_backend(plan=backend, plan_model=plan_model, max_tokens=max_tokens)
        except StudyBackendError:
            continue
    return _build_local_backend(profile=profile, model=model, max_tokens=max_tokens)


def _build_explicit_native_study_backend(
    *,
    local: bool,
    named: list[str],
    model: str | None,
    max_tokens: int,
    native_timeout_seconds: int | None,
    native_max_output_tokens: int | None,
    native_reasoning_budget_tokens: int | None,
) -> StudyBackend:
    """Resolve explicit native bounds without allowing a fallback route."""
    if not local or named:
        raise StudyBackendError("Native study bounds require explicit --local and no --plan")
    if native_max_output_tokens is not None and (
        type(native_max_output_tokens) is not int or not 256 <= native_max_output_tokens <= 16000
    ):
        raise StudyBackendError("Native output limit must be 256–16000 tokens")
    reasoning: dict[str, int] = {}
    if native_reasoning_budget_tokens is not None:
        from deepr.backends.llama_cpp import validate_native_reasoning_budget
        from deepr.backends.llama_cpp_admission import LlamaCppAdmissionError

        if native_max_output_tokens is None:
            raise StudyBackendError("Native reasoning budget requires explicit --native-max-output-tokens")
        try:
            reasoning["reasoning_budget_tokens"] = validate_native_reasoning_budget(
                native_reasoning_budget_tokens, native_max_output_tokens
            )
        except LlamaCppAdmissionError as exc:
            raise StudyBackendError(str(exc)) from exc
    pinned = _build_pinned_llama_cpp_study_backend(
        model=model,
        max_tokens=native_max_output_tokens if native_max_output_tokens is not None else max_tokens,
        timeout_seconds=native_timeout_seconds,
        explicit_bounds=True,
        **reasoning,
    )
    if pinned is None:
        raise StudyBackendError("Native study bounds require a pinned llama.cpp launch receipt; no fallback")
    return pinned


def _build_pooled_backend(*, profile: Any, plans: list[str], max_tokens: int) -> StudyBackend:
    """Spread one run across several prepaid plans, moving on as each runs out.

    The failure this fixes was watched repeatedly rather than imagined: a study
    or brief died on one plan's weekly cap while three other plans sat idle,
    and the operator re-ran it by hand against a different `--plan`. The pool
    does that, and it retires a plan the moment it reports exhaustion so the
    round-robin stops handing work to a backend that will fail identically for
    every remaining call.

    ``chunk_chars`` is the smallest across the pool, because a chunk sized for
    the most capacious member would break on the tightest one and the run
    cannot know in advance which member serves any given call.
    """
    from deepr.experts.backend_pool import build_pool

    pool = build_pool(profile, plans, max_tokens=max_tokens)
    if not pool.backends:
        detail = "; ".join(pool.unavailable + pool.skipped) or "none resolved"
        raise StudyBackendError(f"no plan-quota backend available from {', '.join(plans)}: {detail}")

    note = f"$0 at the margin (prepaid plans: {', '.join(pool.names)})"
    if pool.skipped:
        note += f"; skipped at cap: {len(pool.skipped)}"
    return StudyBackend(
        completion=pool.complete,
        capacity_source=f"plan:{'+'.join(pool.names)}",
        model="",
        cost_note=note,
        chunk_chars=pool.chunk_chars or _PLAN_CHUNK_CHARS,
        max_output_tokens=pool.max_output_tokens,
    )


def _preferred_plan_backends() -> list[str]:
    """Plan backends Deepr may auto-route to, best first.

    Only adapters that are genuinely $0 at the margin with verified plan auth
    and no execution block. Several installed CLIs (Codex, Grok, Antigravity,
    Kiro) are excluded here not because their quota is spent but because their
    native tool permissions cannot be confined before dispatch, which is a
    separate gate from cost.
    """
    try:
        from deepr.backends.plan_quota import auto_routable_adapters

        return [adapter.backend_id for adapter in auto_routable_adapters()]
    except Exception:
        return []


def _build_pinned_llama_cpp_study_backend(
    *,
    model: str | None,
    max_tokens: int,
    timeout_seconds: int | None = None,
    explicit_bounds: bool = False,
    reasoning_budget_tokens: int | None = None,
) -> StudyBackend | None:
    from deepr.backends.llama_cpp_admission import LlamaCppAdmissionError, verify_llama_cpp_admission_async
    from deepr.backends.local_backend_resolver import (
        make_llama_cpp_study_completion,
        resolve_llama_cpp_runtime,
    )

    try:
        pinned = (
            resolve_llama_cpp_runtime()
            if timeout_seconds is None
            else resolve_llama_cpp_runtime(timeout_seconds=timeout_seconds)
        )
    except LlamaCppAdmissionError as exc:
        raise StudyBackendError(f"Pinned llama.cpp admission refused ({exc.reason}): {exc}") from exc
    if pinned is None:
        return None
    if model and model.strip() and model.strip() != pinned.receipt.model_id:
        raise StudyBackendError(
            f"Requested local model {model.strip()!r} does not match pinned llama.cpp launch receipt "
            f"model {pinned.receipt.model_id!r}."
        )
    effective_ctx = pinned.receipt.context_tokens
    if explicit_bounds and max_tokens > effective_ctx - 256:
        raise StudyBackendError("Native output ceiling leaves insufficient context for input")

    async def preflight_llama() -> None:
        await verify_llama_cpp_admission_async(pinned.receipt)

    def llama_model_contract() -> dict[str, Any]:
        return {
            "protocol": "llama-cpp-native-study-v1",
            "model": pinned.receipt.model_id,
            "quantization": pinned.receipt.quantization,
            "executable_sha256": pinned.receipt.executable_sha256,
            "shard_sha256s": [shard.sha256 for shard in pinned.receipt.shards],
            "options": {
                "n_ctx": effective_ctx,
                "max_tokens": max_tokens,
                "temperature": 0.2,
                "cache_prompt": True,
                **({"timeout_seconds": timeout_seconds} if timeout_seconds is not None else {}),
                **({"reasoning_budget_tokens": reasoning_budget_tokens} if reasoning_budget_tokens is not None else {}),
            },
        }

    return StudyBackend(
        completion=make_llama_cpp_study_completion(
            pinned,
            max_tokens=max_tokens,
            **({"reasoning_budget_tokens": reasoning_budget_tokens} if reasoning_budget_tokens is not None else {}),
        ),
        capacity_source=f"local:llama_cpp:{pinned.receipt.model_id}",
        model=pinned.receipt.model_id,
        preflight=preflight_llama,
        model_contract=llama_model_contract,
        cost_note=f"$0 (native llama.cpp {pinned.receipt.model_id} @ {effective_ctx} ctx)",
        max_output_tokens=max_tokens,
        brief_prompt_chars=brief_prompt_allowance(effective_ctx),
    )


def _build_local_backend(
    *, profile: Any, model: str | None, max_tokens: int, context_tokens: int = 16384
) -> StudyBackend:
    pinned_backend = _build_pinned_llama_cpp_study_backend(model=model, max_tokens=max_tokens)
    if pinned_backend is not None:
        return pinned_backend

    from deepr.backends.local import resolve_local_maintenance_model
    from deepr.experts.investigation.ollama_backend import NativeOllamaInvestigationBackend

    local_model = resolve_local_maintenance_model(profile, explicit_model=model)
    fit_note = ""
    if not model:
        # Prefer a model that runs entirely on GPU. The largest available model
        # is usually the wrong pick: a spill to CPU is silent and turns a
        # minutes-long study pass into an hours-long one.
        fitted, fit_note = _select_fitting_model(local_model, context_tokens)
        if fitted:
            local_model = fitted
    if not local_model:
        raise StudyBackendError("No local model available. Is Ollama running? Next: deepr capacity --probe")
    backend = NativeOllamaInvestigationBackend(model=local_model, keep_alive="10m")

    async def preflight() -> None:
        await backend.preflight()
        backend.pinned_digest = backend.last_attested_digest

    def model_contract() -> dict[str, Any]:
        return {
            "protocol": "ollama-native-study-v1",
            "model": local_model,
            "digest": backend.pinned_digest,
            "options": {
                "num_ctx": context_tokens,
                "num_predict": max_tokens,
                "temperature": 0.2,
                "format": "json",
                "think": False,
            },
        }

    return StudyBackend(
        completion=_completion_from_native_ollama(
            backend,
            local_model,
            max_tokens=max_tokens,
            context_tokens=context_tokens,
        ),
        capacity_source=f"local:{local_model}",
        model=local_model,
        preflight=preflight,
        model_contract=model_contract,
        cost_note=f"$0 (local model {local_model} @ {context_tokens} ctx){fit_note}",
        max_output_tokens=max_tokens,
        brief_prompt_chars=brief_prompt_allowance(context_tokens),
    )


def _kv_per_token_by_model(client: Any, base: str, tags: dict[str, Any]) -> dict[str, int]:
    """Metadata-derived KV bytes per token for each installed model, where reported."""
    from deepr.backends.local_fit import kv_bytes_per_token

    derived: dict[str, int] = {}
    for entry in tags.get("models") or []:
        name = str(entry.get("name") or "")
        if not name:
            continue
        try:
            shown = client.post(f"{base}/api/show", json={"model": name})
            shown.raise_for_status()
            value = kv_bytes_per_token((shown.json() or {}).get("model_info") or {})
        except Exception as exc:
            # The per-parameter estimate still applies to this model.
            logger.debug("No attention metadata for %s: %s", name, type(exc).__name__)
            continue
        if value:
            derived[name] = value
    return derived


def _select_fitting_model(current: str | None, context_tokens: int) -> tuple[str | None, str]:
    """Choose a locally-installed model that fits in free VRAM. Best effort.

    Returns (model or None, note). Any failure leaves the caller's existing
    choice alone: declining to switch is always safe, and guessing is not.
    """
    try:
        import httpx

        from deepr.backends.local import _base_url
        from deepr.backends.local_fit import choose_fitting_model, detect_vram_bytes

        base = _base_url(None)
        with httpx.Client(timeout=5.0, trust_env=False, follow_redirects=False) as client:
            response = client.get(f"{base}/api/tags")
            response.raise_for_status()
            # VRAM held by an already-resident model is reclaimable: Ollama
            # evicts it to load ours. Counting it as taken makes everything look
            # too big and falls back to the largest model.
            resident = client.get(f"{base}/api/ps")
            reclaimable = sum(int(entry.get("size_vram") or 0) for entry in (resident.json() or {}).get("models") or [])
            kv_per_token = _kv_per_token_by_model(client, base, response.json() or {})
        candidates = [
            (
                str(entry.get("name") or ""),
                int(entry.get("size") or 0),
                str((entry.get("details") or {}).get("parameter_size") or ""),
            )
            for entry in (response.json() or {}).get("models") or []
            if entry.get("name")
        ]
        chosen, _ = choose_fitting_model(
            candidates,
            context_tokens=context_tokens,
            vram_bytes=detect_vram_bytes(reclaimable_bytes=reclaimable),
            kv_per_token=kv_per_token,
        )
    except Exception:
        return None, ""

    if not chosen or chosen == current:
        return None, ""
    return chosen, f"; chose {chosen} over {current} to stay on GPU at {context_tokens} ctx"


def _build_plan_backend(*, plan: str, plan_model: str | None, max_tokens: int) -> StudyBackend:
    from deepr.backends.plan_quota import (
        PlanQuotaChatClient,
        get_adapter,
        metered_plan_execution_block_reason,
    )

    adapter = get_adapter(plan or "")
    if adapter is None:
        raise StudyBackendError(f"unknown plan-quota backend {plan!r}")
    if adapter.metered_at_margin:
        # A study pass is many calls. An adapter that bills per call is a
        # metered API wearing a plan label, and is refused here for the same
        # reason the metered path is.
        raise StudyBackendError(metered_plan_execution_block_reason(adapter))

    resolved_model = plan_model or adapter.backend_id
    client = PlanQuotaChatClient(adapter, model=plan_model)
    return StudyBackend(
        completion=_completion_from_chat_client(client, resolved_model, max_tokens=max_tokens),
        capacity_source=f"plan:{adapter.backend_id}",
        model=plan_model or "",
        cost_note="$0 at the margin (prepaid plan)",
        chunk_chars=_PLAN_CHUNK_CHARS,
        # The plan facade accepts max_tokens but its CLI invocation does not
        # enforce it. A requested value is not a proven transport ceiling.
        max_output_tokens=None,
    )


__all__ = ["StudyBackend", "StudyBackendError", "build_study_backend"]
