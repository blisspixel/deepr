"""Explicit bounded read-only Nemalo evidence handoff CLI command (#478)."""

from __future__ import annotations

import json as _json
from pathlib import Path

import click

from deepr.cli.commands.semantic.experts import expert
from deepr.cli.validation import ExpertNotFound
from deepr.experts.nemalo_handoff import (
    NemaloHandoffError,
    retain_nemalo_evidence,
    run_nemalo_content_read,
)
from deepr.experts.profile import ExpertStore

_LIVE_HANDOFF_REASONS = frozenset(
    {
        "ambiguous_selection",
        "delivered_sha256_mismatch",
        "invalid_asset_id",
        "invalid_cursor",
        "invalid_library",
        "invalid_reference",
        "legacy_reference_refused",
        "malformed_output",
        "nemalo_exec_failed",
        "nemalo_timeout",
        "nemalo_unavailable",
        "quotation_mismatch",
        "response_asset_mismatch",
        "response_bounds_mismatch",
        "response_offset_mismatch",
        "response_reference_mismatch",
        "response_representation_mismatch",
        "response_unit_mismatch",
        "stale_reference",
    }
)


def _load_cli_nemalo_payload_and_mode(
    *,
    from_json: Path | None,
    library_dir: Path | None,
    asset_id: str | None,
    unit: int | None,
    text_offset: int | None,
    max_bytes: int,
    representation: str | None,
    evidence_reference: str | None,
) -> tuple[dict[str, object], str, bool]:
    if from_json is not None:
        if any(
            item is not None for item in (library_dir, asset_id, evidence_reference, representation, unit, text_offset)
        ):
            raise NemaloHandoffError(
                "Use either --from-json OR live library selection flags (--library/--asset/--unit), not both"
            )
        return _json.loads(from_json.read_text(encoding="utf-8")), "from_json", False

    if library_dir is None or not asset_id:
        raise NemaloHandoffError("Specify either --from-json OR both --library and --asset")
    if unit is None:
        raise NemaloHandoffError(
            "Explicit --unit is required for live Nemalo read or replay; refusing ambiguous default selection",
            reason="ambiguous_selection",
        )
    payload = run_nemalo_content_read(
        library_dir=library_dir,
        asset_id=asset_id,
        unit=unit,
        text_offset=text_offset,
        max_bytes=max_bytes,
        representation=representation,
        evidence_reference=evidence_reference,
    )
    mode = "live_replay" if evidence_reference else "live_read"
    return payload, mode, True


def _retention_failure_reason(exc: Exception, *, from_file: bool) -> str:
    # Native diagnostics and file-supplied status strings may include private source material.
    if isinstance(exc, ExpertNotFound):
        return "expert_not_found"
    if isinstance(exc, (UnicodeDecodeError, _json.JSONDecodeError)):
        return "invalid_json"
    if isinstance(exc, OSError):
        return "io_error"
    if not from_file and isinstance(exc, NemaloHandoffError) and exc.reason in _LIVE_HANDOFF_REASONS:
        return exc.reason
    return "invalid_nemalo_evidence"


@expert.command(name="retain-nemalo")
@click.argument("name")
@click.option(
    "--from-json",
    "from_json",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    default=None,
    help="Retain from a captured `nemalo content read --evidence --json` JSON file ($0, offline).",
)
@click.option(
    "--library",
    "library_dir",
    type=click.Path(exists=True, file_okay=False, path_type=Path),
    default=None,
    help="Initialized local Nemalo library directory (with --asset).",
)
@click.option("--asset", "asset_id", default=None, help="Exact asset ID (sha256:<64 hex>).")
@click.option(
    "--unit",
    type=click.IntRange(0, 9999),
    default=None,
    help="Explicit zero-based unit/page index (required for live --library/--asset reads and replays).",
)
@click.option(
    "--text-offset",
    "text_offset",
    type=click.IntRange(0, 100_000_000),
    default=None,
    help="Explicit UTF-8 byte offset within the selected unit.",
)
@click.option(
    "--max-bytes", type=click.IntRange(4, 65536), default=4096, show_default=True, help="Bounded excerpt bytes."
)
@click.option(
    "--representation", default=None, help="Explicit Nemalo representation ID (e.g. pdf-text/1, pdf-layout/1)."
)
@click.option("--evidence-reference", default=None, help="Explicit nemaloevidence2: reference to replay.")
@click.option(
    "--trust",
    type=click.Choice(["primary", "secondary", "tertiary"]),
    default="secondary",
    show_default=True,
    help="Corpus trust class for this explicitly approved excerpt.",
)
@click.option("--json", "as_json", is_flag=True, help="Emit a JSON receipt or a structured handoff error.")
def expert_retain_nemalo(
    name: str,
    from_json: Path | None,
    library_dir: Path | None,
    asset_id: str | None,
    unit: int | None,
    text_offset: int | None,
    max_bytes: int,
    representation: str | None,
    evidence_reference: str | None,
    trust: str,
    as_json: bool,
) -> None:
    """Retain one bounded Nemalo evidence excerpt into an expert's corpus ($0)."""
    try:
        # A rejected read must not create a store or rewrite a legacy profile.
        profile = ExpertStore(create=False).load(name, persist_migration=False)
        if profile is None:
            raise ExpertNotFound(name)
        payload, mode, byte_revalidated = _load_cli_nemalo_payload_and_mode(
            from_json=from_json,
            library_dir=library_dir,
            asset_id=asset_id,
            unit=unit,
            text_offset=text_offset,
            max_bytes=max_bytes,
            representation=representation,
            evidence_reference=evidence_reference,
        )
        receipt = retain_nemalo_evidence(
            profile.name,
            payload,
            trust_class=trust,
            provenance_mode=mode,
            byte_revalidated=byte_revalidated,
        )
    except (ExpertNotFound, OSError, ValueError) as exc:
        if as_json:
            error = {
                "schema_version": "deepr-nemalo-handoff-error-v1",
                "status": "error",
                "reason": _retention_failure_reason(exc, from_file=from_json is not None),
            }
            click.echo(_json.dumps(error))
            raise click.exceptions.Exit(exc.exit_code if isinstance(exc, ExpertNotFound) else 1) from exc
        if isinstance(exc, ExpertNotFound):
            raise
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(_json.dumps(receipt, indent=2))
        return
    click.echo(
        f"Retained Nemalo excerpt for {profile.name}: sha256={receipt['corpus_sha256'][:12]} "
        f"(unit={receipt['locator']['unit']}, mode={receipt['provenance_mode']}, "
        f"work={receipt['same_work_dedup_key']}, byte_status={receipt['byte_status']})"
    )


@expert.command(name="sync-nemalo")
@click.argument("name")
@click.option(
    "--library",
    "library_dir",
    required=True,
    type=click.Path(exists=True, file_okay=False, path_type=Path),
    help="Initialized local Nemalo library directory.",
)
@click.option("--query", default=None, help="Optional literal metadata query filter.")
@click.option("--representation", default=None, help="Explicit Nemalo representation ID override.")
@click.option("--unit", type=click.IntRange(0, 9999), default=0, show_default=True, help="Zero-based unit/page index.")
@click.option(
    "--max-holdings", type=click.IntRange(1, 20), default=5, show_default=True, help="Maximum new holdings per run."
)
@click.option(
    "--max-bytes",
    type=click.IntRange(4, 65536),
    default=4096,
    show_default=True,
    help="Bounded excerpt bytes per holding.",
)
@click.option(
    "--trust",
    type=click.Choice(["primary", "secondary", "tertiary"]),
    default="secondary",
    show_default=True,
    help="Corpus trust class for retained excerpts.",
)
@click.option("--apply", is_flag=True, help="Retain newly selected holdings (preview-only without this).")
@click.option("--json", "as_json", is_flag=True, help="Emit deepr-nemalo-watch-v1 JSON.")
def expert_sync_nemalo(
    name: str,
    library_dir: Path,
    query: str | None,
    representation: str | None,
    unit: int,
    max_holdings: int,
    max_bytes: int,
    trust: str,
    apply: bool,
    as_json: bool,
) -> None:
    """Watch one local Nemalo library by operations_sequence and sync new bounded excerpts ($0)."""
    from deepr.experts.nemalo_watch import sync_nemalo_library

    profile = ExpertStore().load(name)
    if profile is None:
        raise ExpertNotFound(name)

    try:
        receipt = sync_nemalo_library(
            profile.name,
            library_dir=library_dir,
            query=query,
            representation=representation,
            unit=unit,
            max_holdings=max_holdings,
            max_bytes=max_bytes,
            trust_class=trust,
            apply=apply,
        )
    except (OSError, ValueError, NemaloHandoffError) as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(_json.dumps(receipt, indent=2))
        return
    click.echo(
        f"Nemalo watch for {profile.name}: status={receipt['status']}, "
        f"op_seq={receipt['operations_sequence']}, "
        f"pending={len(receipt.get('pending_holdings') or [])}, "
        f"retained={len(receipt.get('retained_receipts') or [])}, "
        f"stale={len(receipt.get('stale_references') or [])}"
    )


@expert.command(name="discover-nemalo")
@click.argument("name")
@click.argument("query")
@click.option(
    "--source",
    type=click.Choice(["openalex", "europepmc", "archive", "openlibrary"]),
    default="openalex",
    show_default=True,
    help="Read-only public catalog source queried via nemalo search.",
)
@click.option("--limit", type=click.IntRange(1, 20), default=5, show_default=True, help="Maximum search hits.")
@click.option("--json", "as_json", is_flag=True, help="Emit deepr-nemalo-discovery-v1 JSON.")
def expert_discover_nemalo(name: str, query: str, source: str, limit: int, as_json: bool) -> None:
    """Discover new public sources via ``nemalo search`` without downloading files ($0)."""
    from deepr.experts.nemalo_watch import discover_nemalo_sources

    profile = ExpertStore().load(name)
    if profile is None:
        raise ExpertNotFound(name)

    try:
        result = discover_nemalo_sources(profile.name, query=query, source=source, limit=limit)
    except (OSError, ValueError, NemaloHandoffError) as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(_json.dumps(result, indent=2))
        return
    click.echo(
        f"Nemalo discovery ({result['source']}) for {profile.name}: "
        f"{len(result['candidates'])} candidate(s), downloads_performed=False"
    )
