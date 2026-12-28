"""CLI subcommands for local readiness and bounded $0 smoke receipts (#482)."""

from __future__ import annotations

import asyncio
import json as _json
import sys
from pathlib import Path

import click

from deepr.backends.local_readiness import (
    collect_local_readiness,
    preview_local_smoke,
    run_image_smoke,
    run_text_smoke,
)


def _exec_readiness(skip_connectivity: bool, model: str | None, context_tokens: int | None, json_output: bool) -> None:
    payload = collect_local_readiness(
        skip_connectivity=skip_connectivity,
        model=model,
        context_tokens=context_tokens,
    )
    if json_output:
        click.echo(_json.dumps(payload, indent=2))
        return
    click.echo(f"Text generation:  {payload['text']['state']} (backend={payload['text']['primary_backend']})")
    click.echo(f"Text-to-image:    {payload['image']['state']} (backend={payload['image']['backend']})")
    if payload["image"].get("actionable_refusal"):
        click.echo(f"  Image note: {payload['image']['actionable_refusal']}")
    click.echo("Note: text readiness never implies image generation capability.")


def _exec_smoke_text(
    backend: str,
    model: str | None,
    context_tokens: int | None,
    allow_busy_gpu: bool,
    confirm: bool,
    json_output: bool,
) -> None:
    if not confirm:
        preview = preview_local_smoke(modality="text", backend=backend, model=model, context_tokens=context_tokens)
        if json_output:
            click.echo(_json.dumps(preview, indent=2))
        else:
            click.echo(
                f"Preview smoke-text: backend={preview['backend']} model={preview['model']} "
                f"ctx={preview['context_tokens']} max_calls=1 cost=$0.00. Pass --confirm to run."
            )
        return
    try:
        receipt = run_text_smoke(
            backend=backend,
            model=model,
            context_tokens=context_tokens,
            allow_busy_gpu=allow_busy_gpu,
        )
    except (KeyboardInterrupt, asyncio.CancelledError):
        if not json_output:
            raise click.Abort() from None
        # This command has no proof of dispatch or server slot release.
        # Keep the interruption separate from persisted capability receipts.
        click.echo(
            _json.dumps(
                {
                    "schema_version": "deepr-local-smoke-interruption-v1",
                    "modality": "text",
                    "backend": backend,
                    "outcome": "canceled",
                    "cancellation_settled": None,
                }
            )
        )
        sys.exit(1)
    if json_output:
        click.echo(_json.dumps(receipt, indent=2))
    else:
        click.echo(f"Smoke-text {receipt['outcome']}: backend={backend} model={receipt.get('model')} ($0.00)")
    if receipt["outcome"] != "passed":
        sys.exit(1)


def _exec_smoke_image(backend: str, allow_busy_gpu: bool, confirm: bool, json_output: bool) -> None:
    if not confirm:
        preview = preview_local_smoke(modality="image", backend=backend)
        if json_output:
            click.echo(_json.dumps(preview, indent=2))
        else:
            click.echo(
                f"Preview smoke-image: backend={preview['backend']} max_calls=1 cost=$0.00. Pass --confirm to run."
            )
        return
    receipt = run_image_smoke(backend=backend, allow_busy_gpu=allow_busy_gpu)
    if json_output:
        click.echo(_json.dumps(receipt, indent=2))
    else:
        click.echo(f"Smoke-image {receipt['outcome']}: backend={backend} ($0.00)")
    if receipt["outcome"] != "passed":
        sys.exit(1)


def _exec_pin_llama_cpp(
    *,
    base_url: str,
    pid: int,
    executable: Path,
    model_path: Path,
    model_id: str,
    context_tokens: int,
    quantization: str,
    output: Path,
    skip_verify: bool,
    json_output: bool,
) -> None:
    from deepr.backends.llama_cpp_admission import (
        LlamaCppAdmissionError,
        build_pinned_launch_receipt,
        save_launch_receipt,
        verify_llama_cpp_admission_sync,
    )
    from deepr.backends.local_backend_resolver import LLAMA_CPP_LAUNCH_RECEIPT_ENV

    try:
        receipt = build_pinned_launch_receipt(
            base_url=base_url,
            pid=pid,
            executable_path=executable,
            model_path=model_path,
            model_id=model_id,
            context_tokens=context_tokens,
            quantization=quantization,
        )
        if not skip_verify:
            verify_llama_cpp_admission_sync(receipt)
        save_launch_receipt(receipt, output)
    except (LlamaCppAdmissionError, OSError, ValueError) as exc:
        reason = exc.reason if isinstance(exc, LlamaCppAdmissionError) else "pin_failed"
        if json_output:
            click.echo(_json.dumps({"ok": False, "reason": reason, "error": str(exc)}, indent=2))
        else:
            click.echo(f"Refused pin-llama-cpp ({reason}): {exc}", err=True)
        sys.exit(1)

    payload = {
        "ok": True,
        "receipt_path": str(output.resolve()),
        "env_var": LLAMA_CPP_LAUNCH_RECEIPT_ENV,
        "verified": not skip_verify,
        "receipt": receipt.to_dict(),
    }
    if json_output:
        click.echo(_json.dumps(payload, indent=2))
    else:
        click.echo(
            f"Pinned {receipt.model_id} (ctx={receipt.context_tokens}, pid={receipt.pid}, "
            f"verified={not skip_verify}) -> {payload['receipt_path']}"
        )
        click.echo(f"Set {LLAMA_CPP_LAUNCH_RECEIPT_ENV}={payload['receipt_path']} to use it.")


def register_capacity_smoke_commands(capacity_group: click.Group) -> None:
    """Attach readiness, smoke-text, smoke-image, and pin-llama-cpp commands to ``deepr capacity``."""

    @capacity_group.command(name="readiness")
    @click.option("--skip-connectivity", is_flag=True, help="Skip loopback HTTP probes.")
    @click.option("--model", default=None, help="Explicit model tag to evaluate for text fit.")
    @click.option("--context-tokens", type=int, default=None, help="Requested context window for fit checks.")
    @click.option("--json", "json_output", is_flag=True, help="Emit deepr-local-readiness-v1 JSON.")
    def capacity_readiness(
        skip_connectivity: bool, model: str | None, context_tokens: int | None, json_output: bool
    ) -> None:
        """Show separate $0 text and text-to-image local readiness without generation."""
        _exec_readiness(skip_connectivity, model, context_tokens, json_output)

    @capacity_group.command(name="smoke-text")
    @click.option("--backend", type=click.Choice(["ollama", "llama_cpp"]), default="ollama", show_default=True)
    @click.option("--model", default=None, help="Exact model tag for the smoke probe.")
    @click.option("--context-tokens", type=int, default=None, help="Context tokens bound for the smoke probe.")
    @click.option("--allow-busy-gpu", is_flag=True, help="Run even when GPU occupancy looks busy.")
    @click.option(
        "--confirm", is_flag=True, help="Execute the single bounded $0 smoke test (without this, previews only)."
    )
    @click.option("--json", "json_output", is_flag=True, help="Emit a JSON preview, receipt or interruption.")
    def capacity_smoke_text(
        backend: str,
        model: str | None,
        context_tokens: int | None,
        allow_busy_gpu: bool,
        confirm: bool,
        json_output: bool,
    ) -> None:
        """Preview or execute one bounded $0 local text capability smoke probe."""
        _exec_smoke_text(backend, model, context_tokens, allow_busy_gpu, confirm, json_output)

    @capacity_group.command(name="smoke-image")
    @click.option("--backend", type=click.Choice(["local_cli", "lemonade"]), default="local_cli", show_default=True)
    @click.option("--allow-busy-gpu", is_flag=True, help="Run even when GPU occupancy looks busy.")
    @click.option(
        "--confirm", is_flag=True, help="Execute one disposable $0 image render check (without this, previews only)."
    )
    @click.option("--json", "json_output", is_flag=True, help="Emit JSON preview or receipt.")
    def capacity_smoke_image(backend: str, allow_busy_gpu: bool, confirm: bool, json_output: bool) -> None:
        """Preview or execute one bounded $0 disposable local image smoke probe."""
        _exec_smoke_image(backend, allow_busy_gpu, confirm, json_output)

    @capacity_group.command(name="pin-llama-cpp")
    @click.option("--base-url", default="http://127.0.0.1:8080", show_default=True, help="Loopback server URL.")
    @click.option("--pid", required=True, type=int, help="Local llama-server process ID.")
    @click.option(
        "--executable",
        required=True,
        type=click.Path(exists=False, dir_okay=False, path_type=Path),
        help="Path to the llama-server executable.",
    )
    @click.option(
        "--model-path",
        required=True,
        type=click.Path(exists=False, dir_okay=False, path_type=Path),
        help="Path to the primary GGUF file or split shard.",
    )
    @click.option("--model-id", required=True, help="Single model identifier exposed by llama-server.")
    @click.option("--context-tokens", default=32768, show_default=True, type=int, help="Configured context window.")
    @click.option("--quantization", default="unknown", show_default=True, help="Quantization label for the receipt.")
    @click.option(
        "--output",
        required=True,
        type=click.Path(exists=False, dir_okay=False, path_type=Path),
        help="Where to write the signed/hashed launch receipt JSON.",
    )
    @click.option("--skip-verify", is_flag=True, help="Skip live HTTP admission check (keeps SHA-256 hashing).")
    @click.option("--json", "json_output", is_flag=True, help="Emit machine-readable JSON output.")
    def capacity_pin_llama_cpp(
        base_url: str,
        pid: int,
        executable: Path,
        model_path: Path,
        model_id: str,
        context_tokens: int,
        quantization: str,
        output: Path,
        skip_verify: bool,
        json_output: bool,
    ) -> None:
        """Hash, verify, and save a fail-closed deepr-llama-cpp-launch-v1 receipt."""
        _exec_pin_llama_cpp(
            base_url=base_url,
            pid=pid,
            executable=executable,
            model_path=model_path,
            model_id=model_id,
            context_tokens=context_tokens,
            quantization=quantization,
            output=output,
            skip_verify=skip_verify,
            json_output=json_output,
        )
