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
@click.option("--json", "as_json", is_flag=True, help="Emit deepr-nemalo-handoff-v1 JSON receipt.")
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
    profile = ExpertStore().load(name)
    if profile is None:
        raise ExpertNotFound(name)

    try:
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
    except (OSError, ValueError, NemaloHandoffError) as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(_json.dumps(receipt, indent=2))
        return
    click.echo(
        f"Retained Nemalo excerpt for {profile.name}: sha256={receipt['corpus_sha256'][:12]} "
        f"(unit={receipt['locator']['unit']}, mode={receipt['provenance_mode']}, "
        f"work={receipt['same_work_dedup_key']}, byte_status={receipt['byte_status']})"
    )
