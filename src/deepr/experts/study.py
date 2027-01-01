"""The study pass: read a retained corpus through several lenses.

This is the stage Deepr was missing. Acquisition brings material in and
extraction turns it into atomic claims, but nothing read the corpus *as a body*
and produced the things that make an expert worth consulting: how it works, what
breaks, where good sources disagree, what a practitioner would expect and does
not find.

Shape:

    corpus (retained) -> N independent lens calls -> typed findings -> anchored

Lenses are independent and are never asked to agree. Disagreement between two
lenses is a result, not an error to reconcile.

Boundaries, which are the whole reason this can be trusted:

- **Reads the corpus, never the belief store.** A pass that reasons over the
  expert's own prior conclusions is an echo chamber with extra steps.
- **Proposes, never writes.** This module returns findings. Admission is the
  caller's job, through the existing verifier and commit gates.
- **Anchors are checked mechanically.** Whether a quoted phrase appears in the
  retained text is form. Whether a finding is *good* is meaning, and this module
  does not decide it - an ungrounded finding is labeled, not deleted.
- **Model-agnostic.** The completion callable is injected, so the whole pass is
  unit-testable at $0 with no provider.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
import unicodedata
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from deepr.backends.capacity import OwnedLocalCapacityRefused
from deepr.experts.corpus_independence import measure_independence
from deepr.experts.corpus_store import CorpusEntry, CorpusStore
from deepr.experts.record_identity import finding_thread_id
from deepr.experts.study_checkpoint import (
    StudyCheckpoint,
    StudyExecutionStopped,
    chunk_cache_key,
    decode_json,
    identity,
    material_identity,
    response_items,
)
from deepr.experts.study_contracts import LensOutcome, StudyFinding, StudyResult
from deepr.experts.study_coverage import build_coverage_report
from deepr.experts.study_lenses import StudyLens, resolve_lenses
from deepr.utils.prompt_security import sanitize_untrusted_content

StudyCompletion = Callable[[str], Awaitable[str]]
"""prompt -> raw model text. Injected so this module owns no provider."""

ProgressCallback = Callable[[str], None]
"""Called before each model call, so a long run is not a silent one."""

CheckpointCallback = Callable[[StudyResult], None]
"""Called after each lens, so work already paid for survives an interruption."""


_CAPACITY_MARKERS = (
    "quota",
    "usage balance exhausted",
    "payment required",
    "402",
    "insufficient credit",
    "rate limit",
    "429",
)
"""Text that means the backend cannot be asked, rather than would not answer.

A string check because the completion callable is injected and the study pass
deliberately owns no provider - it cannot import a backend exception type
without acquiring the dependency the injection exists to avoid. The typed check
below is the real one; this catches the same condition arriving as a wrapped or
stringified error from a plan CLI's stderr.
"""


def _note_capacity_stop(
    result: StudyResult,
    exc: BaseException,
    *,
    lens: StudyLens,
    index: int,
    total: int,
    on_progress: ProgressCallback | None,
) -> None:
    """Record that the pass stopped short, and why, where a machine can see it.

    The outcomes already gathered are real - they were read before capacity ran
    out. What must not happen is the result reading as though the remaining
    lenses were asked and found nothing.
    """
    remaining = total - index + 1
    result.limitations.append(
        f"Capacity ran out during lens {index}/{total} ({lens.key}): {str(exc)[:160]}. "
        f"{remaining} lens(es) were never read, so this study is incomplete rather than thin. "
        "Resume once capacity returns; completed lenses will be reused."
    )
    if on_progress:
        on_progress(f"lens {index}/{total} {lens.key}: capacity exhausted, stopping")


def _is_capacity_failure(exc: BaseException) -> bool:
    """Whether this failure means the backend is unavailable, not unhelpful.

    The distinction decides whether a pass may continue. A model that answered
    in prose produced a genuinely partial result and the pass should carry on;
    a backend that has run out of quota will fail identically for every
    remaining call, and continuing only buys a thinner artifact that looks
    complete.
    """
    if isinstance(exc, OwnedLocalCapacityRefused):
        return True
    try:
        from deepr.backends.plan_quota.errors import PlanQuotaError

        if isinstance(exc, PlanQuotaError):
            return True
    except ImportError:
        pass
    text = str(exc).lower()
    return any(marker in text for marker in _CAPACITY_MARKERS)


def _lens_progress(
    on_progress: ProgressCallback | None,
    lens_key: str,
    index: int,
    total: int,
) -> ProgressCallback | None:
    """Label a lens's chunk progress with where the whole run has got to."""
    if on_progress is None:
        return None
    return lambda note: on_progress(f"lens {index}/{total} {lens_key}: {note}")


_MAX_ANCHOR_PROBE = 400
"""Anchors longer than this are prefix-matched: models paraphrase tails."""

_MIN_ANCHOR_LEN = 12
"""Shorter phrases match by coincidence and would make grounding meaningless."""

_DEFAULT_MAX_CORPUS_CHARS = 400_000

_DEFAULT_CHUNK_CHARS = 14_000
"""Corpus chars per model call.

Measured: at ~163k prompt chars both a 14B and a 24B abandoned their JSON output
contract and returned a prose summary; at ~43k prompt chars the same 24B
returned valid structured output in 27 seconds. The limit that matters is
instruction-following under prompt length, not the model's context window, and
it binds well below the window."""


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _normalize(text: str) -> str:
    """Collapse whitespace so anchor matching survives reflowing."""
    return re.sub(r"\s+", " ", text).strip().lower()


def _validated_output_budget_contract(max_output_tokens: int | None) -> dict[str, int]:
    """Admit the numeric ceiling and bind only known budgets into study identity."""
    if max_output_tokens is None:
        return {}
    if type(max_output_tokens) is not int or max_output_tokens <= 0:
        raise ValueError("max_output_tokens must be a positive integer when known")
    return {"max_output_tokens": max_output_tokens}


def build_study_prompt(
    lens: StudyLens, material: list[tuple[CorpusEntry, str]], *, max_output_tokens: int | None = None
) -> str:
    """Assemble one lens prompt over the corpus.

    Source text is sanitized: a corpus is untrusted input and may contain
    instructions aimed at the reader.
    """
    _validated_output_budget_contract(max_output_tokens)
    budget_guidance = ""
    if max_output_tokens is not None:
        budget_guidance = (
            f"The admitted response budget is at most {max_output_tokens} output tokens for the entire response. "
            "Plan concise, complete JSON within that ceiling, including structure and anchors. "
            "Choose useful source-supported findings and preserve their qualifications; prefer fewer complete "
            "findings to an unfinished response. Close the JSON object within the budget.\n\n"
        )
    blocks: list[str] = []
    for entry, text in material:
        header = f"===== SOURCE {entry.sha256[:12]} | origin={entry.origin_key}"
        if entry.publisher:
            header += f" | publisher={entry.publisher}"
        if entry.title:
            header += f" | title={entry.title}"
        header += " ====="
        blocks.append(f"{header}\n{sanitize_untrusted_content(text).delimited}")

    return (
        f"{lens.prompt}\n\n"
        f"{budget_guidance}"
        "Every item you report must include an `anchors` array holding exact phrases "
        "copied verbatim from the corpus. Do not paraphrase an anchor. An item you "
        "cannot anchor should not be reported.\n\n"
        f'Return JSON only, with a single top-level key "{lens.output_field}" '
        "holding an array of objects. No prose before or after. No code fence.\n\n"
        "===== CORPUS BEGINS =====\n" + "\n\n".join(blocks) + "\n===== CORPUS ENDS =====\n"
    )


def extract_json_object(raw: str) -> tuple[dict[str, Any] | None, str]:
    """Unwrap a JSON object from model text.

    Deterministic string handling only. Reasoning-model think blocks and code
    fences are stripped; nothing here judges content.
    """
    text = (raw or "").strip()
    if not text:
        return None, "empty response"
    if "</think>" in text:
        text = text.split("</think>", 1)[-1].strip()
    if "```" in text:
        for segment in text.split("```"):
            candidate = segment.strip()
            if candidate.lower().startswith("json"):
                candidate = candidate[4:].strip()
            if candidate.startswith(("{", "[")):
                text = candidate
                break
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start or "[" in text[:start]:
        return None, "no JSON object in response"
    try:
        parsed = decode_json(text[start : end + 1])
    except ValueError as exc:
        return None, f"invalid JSON: {exc}"
    if not isinstance(parsed, dict):
        return None, "top-level JSON was not an object"
    return parsed, ""


def _anchor_matches(anchor: str, haystacks: list[tuple[str, str]]) -> str | None:
    """Return the sha of a source containing this anchor, or None.

    Exact-ish containment after whitespace normalization. This is deliberately
    strict: a loose match would let a plausible-sounding invention count as
    grounded, which is the failure this check exists to prevent.
    """
    probe = _normalize(anchor)
    if len(probe) < _MIN_ANCHOR_LEN:
        return None
    if len(probe) > _MAX_ANCHOR_PROBE:
        probe = probe[:_MAX_ANCHOR_PROBE]
    for sha, normalized_text in haystacks:
        if probe in normalized_text:
            return sha
    return None


_TITLE_KEYS: tuple[str, ...] = (
    "name",
    "title",
    "thread",
    "topic",
    "term",
    "landmark",
    "about",
    "concept",
    "claim",
    "tension",
    "description",
    "observation",
    "expected",
)
"""Keys a lens might use to name its subject, best first.

``source`` is deliberately absent. Lens prompts do not dictate key names, so
the model picks them, and at least one lens uses ``source`` for provenance
rather than subject. Titling from it produced forty findings all named after
the same corpus hash.
"""


def _is_provenance(value: str, corpus_shas: list[str]) -> bool:
    """True when a candidate title is really a source identifier.

    Titles are how the brief cites findings, so a title that is a hash makes
    every citation match every finding and citation checking stops meaning
    anything. Cheap to check, and it catches the general case rather than the
    one key that happened to collide.
    """
    candidate = value.strip().lower()
    return any(sha.startswith(candidate) or candidate.startswith(sha) for sha in corpus_shas if sha)


def _title_for(item: dict[str, Any], lens: StudyLens, corpus_shas: list[str] | None = None) -> str:
    """Best title for one finding.

    Each lens names its subject with whatever noun fits its question: a failure
    mode has a ``name``, an orientation thread has a ``thread``, a tension has a
    ``description``. Checking only for ``name`` renders a titleless stub, which
    is how a lens that worked perfectly can look broken in the notebook.
    """
    shas = corpus_shas or []
    for key in _TITLE_KEYS:
        value = item.get(key)
        if isinstance(value, str) and value.strip() and not _is_provenance(value, shas):
            return value.strip()[:200]
    return f"{lens.key} finding"


def _lens_items(lens: StudyLens, parsed: dict[str, Any]) -> list[Any]:
    """Pull the item array out of a lens response.

    Accept established array aliases as well as the contracted field. This
    handles naming differences without treating arbitrary JSON as completed
    work. Structural validation does not judge the findings' meaning.
    """
    try:
        return response_items(parsed, lens.output_field)
    except ValueError:
        return []


def _read_anchors(item: dict[str, Any]) -> list[str]:
    raw = item.get("anchors") or []
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, list):
        return []
    return [str(a) for a in raw if str(a).strip()]


def _ground_anchors(anchors: list[str], haystacks: list[tuple[str, str]]) -> tuple[int, int, list[str]]:
    """Count anchors that verifiably appear in the corpus. Returns (ok, missing, shas)."""
    grounded = 0
    ungrounded = 0
    shas: list[str] = []
    for anchor in anchors:
        sha = _anchor_matches(anchor, haystacks)
        if sha is None:
            ungrounded += 1
            continue
        grounded += 1
        if sha not in shas:
            shas.append(sha)
    return grounded, ungrounded, shas


def _diagnostic_sources(material: list[tuple[CorpusEntry, str]]) -> list[tuple[str, str, str, str, str, str]]:
    """Lexical observations over the supplied slices, not semantic judgments.

    Raw quote and source IDs remain unchanged. A prefix hit is never called a
    whole-quote match; Unicode NFC is canonical equivalence, not accent repair.
    The legacy counters independently retain their original v1 meaning.
    """
    return [
        (
            entry.sha256,
            hashlib.sha256(text.encode("utf-8")).hexdigest(),
            text,
            unicodedata.normalize("NFC", text),
            _normalize(text),
            _normalize(unicodedata.normalize("NFC", text)),
        )
        for entry, text in material
    ]


def _anchor_diagnostics(anchors: list[str], sources: list[tuple[str, str, str, str, str, str]]) -> list[dict[str, Any]]:
    diagnostics: list[dict[str, Any]] = []
    for anchor in anchors:
        probe = _normalize(anchor)
        canonical = unicodedata.normalize("NFC", anchor)
        canonical_probe = _normalize(canonical)
        matches: list[dict[str, str]] = []
        status = "too_short" if len(probe) < _MIN_ANCHOR_LEN else "absent"
        if status != "too_short":
            for sha, slice_sha, raw, nfc, normalized, normalized_nfc in sources:
                if anchor in raw:
                    kind = "literal"
                elif canonical in nfc:
                    kind = "nfc_equivalent"
                elif probe in normalized:
                    kind = "normalized"
                elif canonical_probe in normalized_nfc:
                    kind = "nfc_normalized"
                elif len(probe) > _MAX_ANCHOR_PROBE and probe[:_MAX_ANCHOR_PROBE] in normalized:
                    kind = "legacy_prefix_only"
                else:
                    continue
                matches.append({"source_sha256": sha, "slice_sha256": slice_sha, "kind": kind})
            if matches:
                status = "matched"
        diagnostics.append({"anchor": anchor, "status": status, "matches": matches})
    return diagnostics


def _display_title(item: dict[str, Any], lens: StudyLens, legacy_title: str, corpus_shas: list[str]) -> str:
    """Use a genuine mechanism excerpt, never a fabricated name or opaque id."""
    if lens.key == "mechanism" and legacy_title == "mechanism finding":
        value = item.get("mechanism")
        if isinstance(value, str) and value.strip() and not _is_provenance(value, corpus_shas):
            return re.sub(r"\s+", " ", value).strip()[:200]
    return legacy_title


def _absorb(findings: list[StudyFinding], fresh: list[StudyFinding]) -> None:
    """Add each fresh finding, merging it into an existing one of the same id.

    Content-derived ids make a re-sighting recognisable, which positional ids
    could not: the same finding surfacing in two chunks used to become two
    findings with two ordinals. Now it is one finding corroborated by two
    passages, and its ``corpus_shas`` accumulate.

    That accumulation is the point. A finding anchored in one source and a
    finding anchored in two are different evidential claims, and the second is
    what a lens genuinely comparing sources produces. Appending a duplicate
    would also put two records with one id in the same list, which every
    downstream lookup keyed by ``finding_id`` would then resolve arbitrarily.
    """
    by_id = {f.finding_id: f for f in findings}
    for candidate in fresh:
        existing = by_id.get(candidate.finding_id)
        if existing is None:
            findings.append(candidate)
            by_id[candidate.finding_id] = candidate
            continue
        if existing.payload != candidate.payload:
            # Same derived id, different content. Identity should have
            # prevented this; keep both so a collision cannot drop a finding.
            suffix = 2
            new_id = f"{candidate.finding_id}-{suffix}"
            while new_id in by_id:
                suffix += 1
                new_id = f"{candidate.finding_id}-{suffix}"
            candidate.finding_id = new_id
            findings.append(candidate)
            by_id[new_id] = candidate
            continue

        for sha in candidate.corpus_shas:
            if sha not in existing.corpus_shas:
                existing.corpus_shas.append(sha)
        for anchor in candidate.anchors:
            if anchor not in existing.anchors:
                existing.anchors.append(anchor)
        if existing.anchor_diagnostics is not None and candidate.anchor_diagnostics is not None:
            existing.anchor_diagnostics.extend(candidate.anchor_diagnostics)
        else:
            # Older resumed findings have no diagnostic history; do not imply completeness.
            existing.anchor_diagnostics = None
        existing.grounded_anchor_count += candidate.grounded_anchor_count
        existing.ungrounded_anchor_count += candidate.ungrounded_anchor_count


def build_findings(
    lens: StudyLens,
    parsed: dict[str, Any],
    material: list[tuple[CorpusEntry, str]],
) -> list[StudyFinding]:
    """Turn one lens's parsed output into anchored findings."""
    haystacks = [(entry.sha256, _normalize(text)) for entry, text in material]
    diagnostic_sources = _diagnostic_sources(material)
    findings: list[StudyFinding] = []
    for item in _lens_items(lens, parsed):
        if not isinstance(item, dict):
            continue
        anchors = _read_anchors(item)
        grounded, ungrounded, shas = _ground_anchors(anchors, haystacks)
        title = _title_for(item, lens, shas)
        payload = {k: v for k, v in item.items() if k != "anchors"}
        findings.append(
            StudyFinding(
                lens=lens.key,
                axis=lens.axis,
                kind=lens.output_field,
                # Derived from content, not from position in this list. The
                # positional form renumbered whenever a partial resume re-ran
                # one lens, so a brief citing `failure-30` silently repointed at
                # a different finding - and the citation still validated against
                # the id set, which is worse than failing.
                finding_id=finding_thread_id(
                    lens=lens.key,
                    title=title,
                    anchors=anchors,
                    payload=json.dumps(payload, sort_keys=True, default=str),
                ),
                title=_display_title(item, lens, title, [entry.sha256 for entry, _ in material]),
                payload=payload,
                anchors=anchors,
                grounded_anchor_count=grounded,
                ungrounded_anchor_count=ungrounded,
                corpus_shas=shas,
                anchor_diagnostics=_anchor_diagnostics(anchors, diagnostic_sources),
            )
        )
    return findings


def _record_lens_outcome(
    result: StudyResult,
    outcome: LensOutcome,
    *,
    fingerprint: str,
    elapsed_s: float,
    on_progress: ProgressCallback | None,
    checkpoint: CheckpointCallback | None,
) -> bool:
    """Persist the complete lens outcome before deciding whether work can continue."""
    outcome.elapsed_s = elapsed_s
    outcome.corpus_fingerprint = fingerprint
    result.outcomes.append(outcome)
    refused = outcome.status == "capacity_refused"
    if refused:
        result.limitations.append("Local capacity was refused; remaining chunks and lenses were not attempted.")
    if on_progress:
        grounded = sum(1 for finding in outcome.findings if finding.is_grounded)
        on_progress(
            f"{outcome.status}: {len(outcome.findings)} finding(s), {grounded} with legacy lexical hits, {outcome.elapsed_s:.0f}s"
        )
    if checkpoint is not None:
        checkpoint(result)
    return refused


async def _run_lenses(
    result: StudyResult,
    *,
    lenses: Any,
    chunks: list[list[tuple[CorpusEntry, str]]],
    material: list[tuple[CorpusEntry, str]],
    completion: StudyCompletion,
    resume_from: list[LensOutcome] | None,
    on_progress: ProgressCallback | None,
    checkpoint: CheckpointCallback | None,
    fingerprints: dict[str, str],
    chunk_checkpoint: StudyCheckpoint | None,
    on_chunk_progress: Callable[[dict[str, Any]], None] | None,
    max_output_tokens: int | None,
) -> None:
    """Run each lens, reusing any an earlier pass already completed.

    Only ``ok`` and ``partial`` outcomes are reused. Reusing a parse failure
    would make one bad interruption permanent, which is the opposite of what
    resuming is for.
    """
    reusable = [o for o in (resume_from or []) if o.status == "ok"] if chunk_checkpoint is None else []
    # Fail closed. An outcome that cannot say which corpus it read is stale by
    # definition: trusting it was the fail-open branch of this guard, and it
    # defeated exactly what the fingerprint exists for. Measured on a live
    # expert - every outcome on disk carried an empty fingerprint, so every
    # lens was reused unconditionally however much the corpus had grown.
    stale = [o for o in reusable if o.corpus_fingerprint != fingerprints.get(o.lens)]
    done = {o.lens: o for o in reusable if o.corpus_fingerprint == fingerprints.get(o.lens)}
    if done:
        result.limitations.append(f"Resumed: {len(done)} lens(es) reused from an earlier run and not re-read.")
    if stale:
        result.limitations.append(
            f"{len(stale)} lens(es) from an earlier run were re-read because they could not be "
            "shown to have read this corpus. Reusing them would have carried findings that never "
            "saw the new sources."
        )

    for index, lens in enumerate(lenses, 1):
        if (earlier := done.get(lens.key)) is not None:
            result.outcomes.append(earlier)
            if on_progress:
                on_progress(f"lens {index}/{len(lenses)} {lens.key}: reused from an earlier run")
            continue

        started = time.monotonic()
        try:
            outcome = await _run_lens_over_chunks(
                lens,
                chunks,
                material,
                completion,
                max_output_tokens=max_output_tokens,
                on_progress=_lens_progress(on_progress, lens.key, index, len(lenses)),
                chunk_checkpoint=chunk_checkpoint,
                on_chunk_progress=on_chunk_progress,
            )
        except Exception as exc:
            if not _is_capacity_failure(exc):
                raise
            _note_capacity_stop(result, exc, lens=lens, index=index, total=len(lenses), on_progress=on_progress)
            break
        if _record_lens_outcome(
            result,
            outcome,
            fingerprint=fingerprints[lens.key],
            elapsed_s=time.monotonic() - started,
            on_progress=_lens_progress(on_progress, lens.key, index, len(lenses)),
            checkpoint=checkpoint,
        ):
            break


def _build_chunk_contracts(
    lenses: Any,
    chunks: list[list[tuple[CorpusEntry, str]]],
    *,
    max_output_tokens: int | None,
    model_digest: str,
) -> tuple[dict[str, str], dict[str, dict[str, Any]]]:
    prompts: dict[str, str] = {}
    chunk_specs: dict[str, dict[str, Any]] = {}
    for lens in lenses:
        lens_prompt_sha = identity(
            {
                "prompt": lens.prompt,
                "output_field": lens.output_field,
                "max_output_tokens": max_output_tokens,
            }
        )
        for index, chunk in enumerate(chunks, 1):
            key = f"{lens.key}-{index:04d}"
            prompts[key] = hashlib.sha256(
                build_study_prompt(lens, chunk, max_output_tokens=max_output_tokens).encode()
            ).hexdigest()
            chunk_mat_sha = identity(material_identity(chunk))
            chunk_specs[key] = {
                "lens": lens.key,
                "output_field": lens.output_field,
                "lens_prompt_sha256": lens_prompt_sha,
                "chunk_material_sha256": chunk_mat_sha,
                "model_digest": model_digest,
                "max_output_tokens": max_output_tokens,
                "cache_key": chunk_cache_key(
                    lens_key=lens.key,
                    output_field=lens.output_field,
                    lens_prompt_sha256=lens_prompt_sha,
                    chunk_material_sha256=chunk_mat_sha,
                    model_digest=model_digest,
                    max_output_tokens=max_output_tokens,
                ),
            }
    return prompts, chunk_specs


async def run_study(
    *,
    expert_name: str,
    corpus: CorpusStore,
    completion: StudyCompletion,
    lens_keys: list[str] | tuple[str, ...] | None = None,
    max_corpus_chars: int = _DEFAULT_MAX_CORPUS_CHARS,
    chunk_chars: int = _DEFAULT_CHUNK_CHARS,
    packing: str = "sorted_greedy",
    capacity_source: str = "",
    model: str = "",
    max_output_tokens: int | None = None,
    on_progress: ProgressCallback | None = None,
    checkpoint: CheckpointCallback | None = None,
    resume_from: list[LensOutcome] | None = None,
    chunk_checkpoint: StudyCheckpoint | None = None,
    on_chunk_progress: Callable[[dict[str, Any]], None] | None = None,
) -> StudyResult:
    """Run every requested lens over the retained corpus.

    A lens that fails is recorded and the pass continues: one bad parse should
    not discard the work of five other lenses.

    Recovery is structural, not conversational. ``chunk_checkpoint`` retains
    each valid response before the next dispatch and verifies the effective
    study contract on reuse. ``checkpoint`` also exposes the merged result
    after each lens; ``resume_from`` remains a legacy complete-lens interface
    whose fingerprint must match the current contract.

    ``on_progress`` is called before each model call. A chunked study over a
    real corpus is tens of calls and runs for many minutes; without it the run
    is silent, and a silent run is indistinguishable from a hung one.
    """
    output_budget_contract = _validated_output_budget_contract(max_output_tokens)
    lenses = resolve_lenses(lens_keys)
    material = corpus.load_study_material(max_chars=max_corpus_chars, packing=packing)
    stats = corpus.stats()
    started = time.monotonic()

    result = StudyResult(
        expert_name=expert_name,
        corpus_sources=len(material),
        corpus_origins=stats.distinct_origins,
        corpus_chars=sum(len(text) for _, text in material),
        capacity_source=capacity_source,
        model=model,
        started_at=_utc_now_iso(),
    )

    if not material:
        result.limitations.append(
            "Corpus is empty. Retain sources with `expert retain` before studying; "
            "a study pass over nothing produces nothing."
        )
        result.elapsed_s = time.monotonic() - started
        return result

    if stats.active_count > len(material):
        result.limitations.append(
            f"Studied {len(material)} of {stats.active_count} retained sources "
            f"(corpus budget {max_corpus_chars} chars). Findings may miss material."
        )
    # Counted by origin rather than by document, because a document count is
    # not an evidence count and every downstream corroboration number is built
    # on this one.
    result.independence = measure_independence(corpus.active_entries())
    result.limitations.extend(result.independence.concerns())

    # One call per lens per chunk. A lens handed a whole corpus stops following
    # its output contract - measured, a 163k-char prompt produced a prose
    # summary where a 43k-char prompt produced valid structured output from the
    # same model - so the corpus is sliced and findings are merged.
    chunks = corpus.iter_study_chunks(chunk_chars=chunk_chars, max_chars=max_corpus_chars, packing=packing) or [
        material
    ]
    model_digest = str(chunk_checkpoint.model_contract.get("digest") or "") if chunk_checkpoint else ""
    prompts, chunk_specs = _build_chunk_contracts(
        lenses,
        chunks,
        max_output_tokens=max_output_tokens,
        model_digest=model_digest,
    )
    contract = {
        "schema_version": "deepr-study-contract-v2",
        "packing": packing,
        "material": material_identity(material),
        "chunks": [material_identity(chunk) for chunk in chunks],
        "chunk_chars": chunk_chars,
        "max_corpus_chars": max_corpus_chars,
        "capacity_source": capacity_source,
        "model": model,
        "model_contract": chunk_checkpoint.model_contract if chunk_checkpoint else {},
        "lenses": [
            {"key": lens.key, "axis": lens.axis, "prompt": lens.prompt, "output_field": lens.output_field}
            for lens in lenses
        ],
        "prompts": prompts,
    }
    contract.update(output_budget_contract)
    fingerprints = {
        lens.key: identity(
            {
                **contract,
                "lenses": [contract["lenses"][index]],
                "prompts": {key: value for key, value in prompts.items() if key.startswith(lens.key + "-")},
            }
        )
        for index, lens in enumerate(lenses)
    }
    if chunk_checkpoint is not None:
        chunk_checkpoint.prepare(contract, prompts, chunk_specs=chunk_specs)
        result.limitations.extend(chunk_checkpoint.notes)
        if chunk_checkpoint.reused:
            newly_read = max(0, len(prompts) - chunk_checkpoint.reused)
            result.limitations.append(
                f"Incremental study: {chunk_checkpoint.reused} completed chunk(s) reused from verified "
                f"checkpoints; {newly_read} chunk(s) read."
            )
        if on_chunk_progress:
            on_chunk_progress(chunk_checkpoint.progress())
    if len(chunks) > 1:
        result.limitations.append(
            f"Corpus was read in {len(chunks)} chunk(s) of up to {chunk_chars} chars. "
            "Each lens saw one chunk at a time, so cross-chunk connections may be missed."
        )

    await _run_lenses(
        result,
        lenses=lenses,
        chunks=chunks,
        material=material,
        completion=completion,
        resume_from=resume_from,
        on_progress=on_progress,
        checkpoint=checkpoint,
        fingerprints=fingerprints,
        max_output_tokens=max_output_tokens,
        chunk_checkpoint=chunk_checkpoint,
        on_chunk_progress=on_chunk_progress,
    )

    result.elapsed_s = time.monotonic() - started
    ungrounded = sum(f.ungrounded_anchor_count for f in result.findings)
    if ungrounded:
        result.limitations.append(
            f"{ungrounded} quoted anchor observation(s) had no legacy lexical hit. "
            "See detailed lexical diagnostics when available; review meaning before use."
        )
    # A finding with no anchors at all contributes zero to the count above, so
    # the warning could not fire for the worst case: a pass that ignored the
    # anchor contract entirely. Nothing verifiable came back, and that has to
    # be louder than silence.
    if result.findings and not result.grounded_findings:
        result.limitations.append(
            f"None of the {len(result.findings)} finding(s) had a legacy lexical hit. "
            "The existing v1 acceptance gate treats this pass as unusable rather than partial."
        )
    if len(result.findings) > 1 and not result.cross_source_findings:
        result.limitations.append(
            "No finding has legacy lexical hits in more than one source. "
            "Claimed cross-source comparisons have no recorded legacy multi-source lexical support."
        )

    # Coverage, not just output volume. Relevance-driven reading reproduces
    # shared-information bias: what many sources say gets surfaced, and the lone
    # source that would change the conclusion gets buried. Report what was
    # consulted and what was not.
    result.coverage = build_coverage_report(
        studied=material,
        findings=result.findings,
        stats=stats,
        all_active=corpus.active_entries(),
    )
    result.limitations.extend(result.coverage.concerns())
    return result


async def _run_lens_over_chunks(
    lens: StudyLens,
    chunks: list[list[tuple[CorpusEntry, str]]],
    material: list[tuple[CorpusEntry, str]],
    completion: StudyCompletion,
    on_progress: ProgressCallback | None = None,
    chunk_checkpoint: StudyCheckpoint | None = None,
    on_chunk_progress: Callable[[dict[str, Any]], None] | None = None,
    max_output_tokens: int | None = None,
) -> LensOutcome:
    """Run one lens across every chunk, merging findings.

    A chunk that fails does not discard the chunks that succeeded: partial
    findings from a large corpus beat none. The outcome is ``ok`` only when
    every chunk completed. Preserve whether a failed call returned any output.
    """
    findings: list[StudyFinding] = []
    failures: list[str] = []
    failure_types: set[str] = set()
    successful = 0
    reused_count = 0
    read_count = 0

    for index, chunk in enumerate(chunks, 1):
        key = f"{lens.key}-{index:04d}"
        if chunk_checkpoint is not None and (cached := chunk_checkpoint.lookup(key)) is not None:
            _absorb(findings, build_findings(lens, cached, chunk))
            successful += 1
            reused_count += 1
            continue
        if on_progress:
            on_progress(f"chunk {index}/{len(chunks)}")
        prompt = build_study_prompt(lens, chunk, max_output_tokens=max_output_tokens)
        started = time.monotonic()
        try:
            parsed = await _read_study_chunk(completion, prompt, lens)
        except OwnedLocalCapacityRefused as exc:
            return LensOutcome(
                lens=lens.key,
                axis=lens.axis,
                status="capacity_refused",
                findings=findings,
                detail=f"{str(exc)[:1000]} Refused chunk {index}/{len(chunks)}; later chunks were not attempted.",
                chunks_total=len(chunks),
                chunks_failed=len(failures) + 1,
                chunks_reused=reused_count,
                chunks_read=read_count,
            )
        if isinstance(parsed, _ChunkFailure):
            read_count += 1
            failure_types.add(parsed.status)
            failures.append(f"chunk {index}: {parsed.detail}")
            continue

        # Ground against the chunk the lens was actually shown, not the whole
        # corpus. Grounding against `material` let an anchor resolve to
        # whichever source sorted first among those containing the phrase, so
        # a finding could be credited to a document the lens never read. Shared
        # boilerplate makes that the common case, not an edge case, and the
        # coverage report then reports the true source as untouched.
        accepted = build_findings(lens, parsed, chunk)
        if chunk_checkpoint is not None:
            chunk_checkpoint.complete(key, parsed, time.monotonic() - started)
            if on_chunk_progress:
                on_chunk_progress(chunk_checkpoint.progress())
        _absorb(findings, accepted)
        successful += 1
        read_count += 1

    if successful or not failures:
        detail = f"{len(failures)} of {len(chunks)} chunk(s) failed: " + "; ".join(failures[:2]) if failures else ""
        # "ok" with nine of ten chunks failed is what a scheduler reads as a
        # clean run. Partial is its own status so the exit code can say so.
        status = "partial" if failures else "ok"
        return LensOutcome(
            lens=lens.key,
            axis=lens.axis,
            status=status,
            findings=findings,
            detail=detail,
            chunks_total=len(chunks),
            chunks_failed=len(failures),
            chunks_reused=reused_count,
            chunks_read=read_count,
        )
    return LensOutcome(
        lens=lens.key,
        axis=lens.axis,
        status="model_error" if "model_error" in failure_types else "parse_failed",
        detail="; ".join(failures[:3]),
        chunks_total=len(chunks),
        chunks_failed=len(failures),
        chunks_reused=reused_count,
        chunks_read=read_count,
    )


@dataclass(frozen=True)
class _ChunkFailure:
    status: str
    detail: str


async def _read_study_chunk(
    completion: StudyCompletion, prompt: str, lens: StudyLens
) -> dict[str, Any] | _ChunkFailure:
    """Distinguish a failed call from an invalid answer; propagate execution boundaries."""
    try:
        raw = await completion(prompt)
    except Exception as exc:
        if isinstance(exc, (OwnedLocalCapacityRefused, StudyExecutionStopped)) or _is_capacity_failure(exc):
            raise
        return _ChunkFailure("model_error", f"{type(exc).__name__} {str(exc)[:160]}".rstrip())
    parsed, error = extract_json_object(raw)
    if parsed is None:
        snippet = " ".join((raw or "").split())[:160]
        return _ChunkFailure("parse_failed", f"{error}. Began: {snippet!r}" if snippet else error)
    try:
        response_items(parsed, lens.output_field)
    except ValueError as exc:
        return _ChunkFailure("parse_failed", str(exc))
    return parsed
