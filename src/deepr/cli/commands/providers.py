"""Provider management CLI commands.

Provides commands for viewing provider status and metrics:
- deepr providers status - Show provider health and metrics
- deepr providers fallbacks - Show fallback history
- deepr providers reset - Reset provider metrics
"""

import json

import click
from rich.panel import Panel
from rich.table import Table

from deepr.cli.colors import make_console
from deepr.cli.commands.openrouter_catalog import openrouter_check
from deepr.cli.commands.openrouter_key import openrouter_key_check
from deepr.observability.provider_router import AutonomousProviderRouter

console = make_console()


@click.group()
def providers():
    """Provider management and monitoring."""
    pass


providers.add_command(openrouter_check)
providers.add_command(openrouter_key_check)


@providers.command()
@click.option("--all", "show_all", is_flag=True, help="Show all providers including unhealthy")
def status(show_all: bool):
    """Show provider health status and metrics."""
    router = AutonomousProviderRouter()
    status_data = router.get_status()

    # Summary panel
    healthy = status_data["healthy_count"]
    unhealthy = status_data["unhealthy_count"]
    total_requests = status_data["total_requests"]
    total_cost = status_data["total_cost"]

    healthy_color = "success" if healthy > 0 else "muted"
    unhealthy_color = "error" if unhealthy > 0 else "success"

    console.print(
        Panel(
            f"[bold]Provider Health Summary[/bold]\n\n"
            f"Healthy: [{healthy_color}]{healthy}[/{healthy_color}]\n"
            f"Unhealthy: [{unhealthy_color}]{unhealthy}[/{unhealthy_color}]\n"
            f"Total Requests: {total_requests:,}\n"
            f"Total Cost: ${total_cost:.2f}",
            title="Provider Status",
        )
    )

    # Provider table
    if not status_data["providers"]:
        console.print("\n[muted]No provider metrics recorded yet[/muted]")
        return

    table = Table(title="Provider Metrics")
    table.add_column("Provider/Model", style="accent")
    table.add_column("Status", justify="center")
    table.add_column("Success Rate", justify="right")
    table.add_column("Avg Latency", justify="right")
    table.add_column("Avg Cost", justify="right")
    table.add_column("Requests", justify="right")

    for name, metrics in sorted(status_data["providers"].items()):
        if not show_all and not metrics["healthy"]:
            continue

        status_icon = "[success]ok[/success]" if metrics["healthy"] else "[error]unhealthy[/error]"
        success_rate = metrics["success_rate"] * 100
        rate_color = "success" if success_rate >= 95 else "warning" if success_rate >= 80 else "error"

        table.add_row(
            name,
            status_icon,
            f"[{rate_color}]{success_rate:.1f}%[/{rate_color}]",
            f"{metrics['avg_latency_ms']:.0f}ms",
            f"${metrics['avg_cost']:.4f}",
            str(metrics["total_requests"]),
        )

    console.print(table)

    # Show unhealthy providers with errors
    unhealthy_providers = [
        (name, m) for name, m in status_data["providers"].items() if not m["healthy"] and m.get("last_error")
    ]

    if unhealthy_providers:
        console.print("\n[error]Unhealthy Providers:[/error]")
        for name, metrics in unhealthy_providers:
            console.print(f"  [error]>[/error] {name}: {metrics['last_error']}")

    # Show auto-disabled providers
    disabled = router.get_disabled_providers()
    if disabled:
        console.print("\n[warning]Auto-Disabled Providers:[/warning]")
        for d in disabled:
            console.print(f"  [warning].[/warning] {d['provider']}/{d['model']}: {d['reason']}")


@providers.command()
@click.option("--limit", default=10, help="Number of events to show")
def fallbacks(limit: int):
    """Show fallback history."""
    router = AutonomousProviderRouter()
    status_data = router.get_status()

    events = status_data.get("recent_fallbacks", [])

    if not events:
        console.print("[muted]No fallback events recorded[/muted]")
        return

    table = Table(title=f"Recent Fallback Events (Last {min(limit, len(events))})")
    table.add_column("Time", style="muted")
    table.add_column("Original", style="error")
    table.add_column("Fallback", style="success")
    table.add_column("Reason")
    table.add_column("Success", justify="center")

    for event in events[-limit:]:
        success_icon = "[success]OK[/success]" if event["success"] else "[error]ERROR[/error]"
        timestamp = event["timestamp"][:16].replace("T", " ")

        table.add_row(
            timestamp,
            f"{event['original_provider']}/{event['original_model']}",
            f"{event['fallback_provider']}/{event['fallback_model']}",
            event["reason"][:40],
            success_icon,
        )

    console.print(table)


@providers.command()
@click.option("--provider", help="Reset specific provider")
@click.option("--model", help="Reset specific model")
@click.option("--all", "reset_all", is_flag=True, help="Reset all metrics")
@click.option("--yes", "-y", is_flag=True, help="Skip confirmation prompt")
def reset(provider: str | None, model: str | None, reset_all: bool, yes: bool):
    """Reset provider metrics."""
    if not reset_all and not (provider and model):
        raise click.UsageError("Specify --provider and --model, or use --all.")
    if not yes and not click.confirm("Are you sure you want to reset provider metrics?"):
        click.echo("Cancelled.")
        return

    router = AutonomousProviderRouter()

    if reset_all:
        router.metrics.clear()
        router.fallback_events.clear()
        router._save()
        console.print("[success]OK All provider metrics reset[/success]")
    elif provider and model:
        key = (provider, model)
        if key in router.metrics:
            del router.metrics[key]
            router._save()
            console.print(f"[success]OK Metrics reset for {provider}/{model}[/success]")
        else:
            console.print(f"[warning]No metrics found for {provider}/{model}[/warning]")


@providers.command()
@click.argument("task_type", default="general")
@click.option("--prefer-cost", is_flag=True, help="Prefer cheaper providers")
@click.option("--prefer-speed", is_flag=True, help="Prefer faster providers")
def recommend(task_type: str, prefer_cost: bool, prefer_speed: bool):
    """Recommend best provider for a task type.

    Task types: research, chat, synthesis, fact_check, quick, general
    """
    router = AutonomousProviderRouter()

    provider, model = router.select_provider(task_type=task_type, prefer_cost=prefer_cost, prefer_speed=prefer_speed)

    console.print(
        Panel(
            f"[bold]Recommended Provider[/bold]\n\n"
            f"Task Type: {task_type}\n"
            f"Provider: [accent]{provider}[/accent]\n"
            f"Model: [accent]{model}[/accent]\n\n"
            f"Preferences:\n"
            f"  Cost: {'[success]Yes[/success]' if prefer_cost else '[muted]No[/muted]'}\n"
            f"  Speed: {'[success]Yes[/success]' if prefer_speed else '[muted]No[/muted]'}",
            title="Provider Recommendation",
        )
    )

    # Show metrics if available
    key = (provider, model)
    if key in router.metrics:
        metrics = router.metrics[key]
        console.print("\n[muted]Historical metrics:[/muted]")
        console.print(f"  Success rate: {metrics.success_rate * 100:.1f}%")
        console.print(f"  Avg latency: {metrics.rolling_avg_latency:.0f}ms")
        console.print(f"  Avg cost: ${metrics.rolling_avg_cost:.4f}")


@providers.command()
@click.option("--quick", is_flag=True, help="Quick benchmark (1 request per provider)")
@click.option("--provider", "target_provider", help="Benchmark specific provider only")
@click.option("--iterations", "-n", default=3, help="Number of test iterations")
@click.option("--history", is_flag=True, help="Show historical benchmark data instead of running tests")
@click.option("--json", "json_output", is_flag=True, help="Output as JSON for scripting")
def benchmark(quick: bool, target_provider: str | None, iterations: int, history: bool, json_output: bool):
    """Benchmark provider performance.

    Sends test requests to measure latency and reliability.
    Use --history to see accumulated historical data.

    Examples:
        deepr providers benchmark --quick
        deepr providers benchmark --provider openai
        deepr providers benchmark -n 5
        deepr providers benchmark --history
        deepr providers benchmark --history --json
    """
    import json as json_module

    # Show historical data if requested
    if history:
        router = AutonomousProviderRouter()
        data = router.get_benchmark_data()

        if json_output:
            print(json_module.dumps(data, indent=2))
            return

        if not data["benchmarks"]:
            console.print("[muted]No historical benchmark data available[/muted]")
            return

        # Summary panel
        summary = data["summary"]
        console.print(
            Panel(
                f"[bold]Historical Benchmark Summary[/bold]\n\n"
                f"Total Providers: {summary['total_providers']}\n"
                f"Healthy: [success]{summary['healthy_providers']}[/success]\n"
                f"Unhealthy: [error]{summary['unhealthy_providers']}[/error]\n"
                f"Total Requests: {summary['total_requests']:,}\n"
                f"Total Cost: ${summary['total_cost_usd']:.2f}",
                title="Historical Data",
            )
        )

        # Detailed table
        table = Table(title="Provider Benchmarks (Historical)")
        table.add_column("Provider/Model", style="accent")
        table.add_column("Success", justify="center")
        table.add_column("Requests", justify="right")
        table.add_column("P50", justify="right")
        table.add_column("P95", justify="right")
        table.add_column("P99", justify="right")
        table.add_column("Avg Cost", justify="right", style="money")
        table.add_column("Health", justify="center")

        for b in data["benchmarks"]:
            name = f"{b['provider']}/{b['model']}"
            success_pct = b["success_rate"] * 100
            success_color = "success" if success_pct >= 95 else "warning" if success_pct >= 80 else "error"
            health_icon = "[success]ok[/success]" if b["health"]["is_healthy"] else "[error]unhealthy[/error]"

            table.add_row(
                name,
                f"[{success_color}]{success_pct:.1f}%[/{success_color}]",
                str(b["total_requests"]),
                f"{b['latency']['p50_ms']:.0f}ms",
                f"{b['latency']['p95_ms']:.0f}ms",
                f"{b['latency']['p99_ms']:.0f}ms",
                f"${b['cost']['avg_usd']:.4f}",
                health_icon,
            )

        console.print(table)

        # Task type breakdown
        task_types_found = set()
        for b in data["benchmarks"]:
            task_types_found.update(b["task_types"].keys())

        if task_types_found:
            console.print("\n[bold]Success Rate by Task Type[/bold]")
            task_table = Table()
            task_table.add_column("Provider/Model", style="accent")
            for task_type in sorted(task_types_found):
                task_table.add_column(task_type.capitalize(), justify="center")

            for b in data["benchmarks"]:
                name = f"{b['provider']}/{b['model']}"
                row = [name]
                for task_type in sorted(task_types_found):
                    stats = b["task_types"].get(task_type)
                    if stats:
                        rate = stats["success_rate"] * 100
                        color = "success" if rate >= 95 else "warning" if rate >= 80 else "error"
                        row.append(f"[{color}]{rate:.0f}%[/{color}]")
                    else:
                        row.append("[muted]-[/muted]")
                task_table.add_row(*row)

            console.print(task_table)

        return

    from deepr.experts.metered_mutation_gate import (
        MeteredExpertMutationDisabledError,
        require_metered_expert_mutation,
    )

    try:
        require_metered_expert_mutation(
            "api_provider_benchmark",
            safe_alternative="deepr providers benchmark --history",
        )
    except MeteredExpertMutationDisabledError as exc:
        raise click.ClickException(str(exc)) from exc
    import time

    from rich.progress import Progress, SpinnerColumn, TextColumn

    if quick:
        iterations = 1

    # Define test providers and a simple prompt
    test_providers = [
        ("openai", "gpt-6-luna"),
        ("gemini", "gemini-3.5-flash-lite"),
        ("xai", "grok-4.3"),
    ]

    if target_provider:
        test_providers = [(p, m) for p, m in test_providers if p == target_provider]
        if not test_providers:
            console.print(f"[error]Unknown provider: {target_provider}[/error]")
            return

    test_prompt = "What is 2+2? Answer in one word."

    console.print(
        Panel(
            f"[bold]Provider Benchmark[/bold]\n\n"
            f"Iterations: {iterations}\n"
            f"Providers: {len(test_providers)}\n"
            f'Test prompt: "{test_prompt}"',
            title="Benchmark Configuration",
        )
    )

    results = {}

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        for provider, model in test_providers:
            task = progress.add_task(f"Testing {provider}/{model}...", total=None)
            latencies = []
            errors = 0

            for _i in range(iterations):
                start = time.time()
                try:
                    # Use synchronous client for simplicity
                    if provider == "openai":
                        from openai import OpenAI

                        from deepr.providers.dispatch_authority import default_paid_endpoint

                        client = OpenAI(base_url=default_paid_endpoint("openai"))
                        client.chat.completions.create(
                            model=model,
                            messages=[{"role": "user", "content": test_prompt}],
                            max_tokens=10,
                        )
                    elif provider == "gemini":
                        from google import genai

                        from deepr.providers.dispatch_authority import default_paid_endpoint

                        client = genai.Client(
                            vertexai=False,
                            http_options={
                                "api_version": "v1beta",
                                "base_url": default_paid_endpoint("gemini"),
                                "retry_options": {"attempts": 1},
                                "client_args": {"trust_env": False, "follow_redirects": False},
                                "async_client_args": {"trust_env": False, "follow_redirects": False},
                            },
                        )
                        client.models.generate_content(
                            model=model,
                            contents=test_prompt,
                        )
                    elif provider == "xai":
                        from openai import OpenAI

                        from deepr.providers.dispatch_authority import default_paid_endpoint

                        client = OpenAI(
                            base_url=default_paid_endpoint("xai"),
                        )
                        client.chat.completions.create(
                            model=model,
                            messages=[{"role": "user", "content": test_prompt}],
                            max_tokens=10,
                        )
                    else:
                        continue

                    latency = (time.time() - start) * 1000
                    latencies.append(latency)
                except Exception:
                    errors += 1

            progress.remove_task(task)

            if latencies:
                import statistics

                results[f"{provider}/{model}"] = {
                    "success_rate": (iterations - errors) / iterations,
                    "avg_latency": statistics.mean(latencies),
                    "p50_latency": statistics.median(latencies),
                    "p95_latency": sorted(latencies)[int(len(latencies) * 0.95)]
                    if len(latencies) > 1
                    else latencies[0],
                    "min_latency": min(latencies),
                    "max_latency": max(latencies),
                    "errors": errors,
                }
            else:
                results[f"{provider}/{model}"] = {
                    "success_rate": 0,
                    "avg_latency": 0,
                    "errors": errors,
                }

    # Display results
    console.print()

    table = Table(title="Benchmark Results")
    table.add_column("Provider/Model", style="accent")
    table.add_column("Success", justify="center")
    table.add_column("Avg", justify="right")
    table.add_column("P50", justify="right")
    table.add_column("P95", justify="right")
    table.add_column("Min", justify="right")
    table.add_column("Max", justify="right")

    for name, metrics in sorted(results.items(), key=lambda x: x[1].get("avg_latency", float("inf"))):
        success_pct = metrics["success_rate"] * 100
        success_color = "success" if success_pct >= 95 else "warning" if success_pct >= 80 else "error"

        if metrics["avg_latency"] > 0:
            table.add_row(
                name,
                f"[{success_color}]{success_pct:.0f}%[/{success_color}]",
                f"{metrics['avg_latency']:.0f}ms",
                f"{metrics.get('p50_latency', 0):.0f}ms",
                f"{metrics.get('p95_latency', 0):.0f}ms",
                f"{metrics.get('min_latency', 0):.0f}ms",
                f"{metrics.get('max_latency', 0):.0f}ms",
            )
        else:
            table.add_row(
                name,
                "[error]0%[/error]",
                "-",
                "-",
                "-",
                "-",
                "-",
            )

    console.print(table)

    # Recommendation
    best = min(
        [(n, m) for n, m in results.items() if m["success_rate"] > 0],
        key=lambda x: x[1]["avg_latency"],
        default=None,
    )
    if best:
        console.print(f"\n[success]Fastest:[/success] {best[0]} ({best[1]['avg_latency']:.0f}ms avg)")


@providers.command()
@click.option(
    "--all",
    "show_all",
    is_flag=True,
    help="Show every discovered model, not just newer versions of families already in the registry",
)
@click.option(
    "--provider",
    "target_provider",
    type=click.Choice(["openai", "anthropic", "gemini", "xai", "azure-foundry"]),
    help="Only check this provider",
)
@click.option("--json", "json_output", is_flag=True, help="Output as JSON (for CI / scripting)")
@click.option("--no-stubs", is_flag=True, help="Don't print suggested registry-entry stubs")
def models(show_all: bool, target_provider: str | None, json_output: bool, no_stubs: bool):
    """Refuse external model discovery until its marginal cost is provable."""
    _ = show_all, target_provider, no_stubs
    message = (
        "Live provider model discovery is blocked because endpoint, proxy, retry, and account cost cannot be proven. "
        "Use `deepr providers list` for the offline registry."
    )
    if json_output:
        click.echo(json.dumps({"ok": False, "error_code": "LIVE_MODEL_DISCOVERY_BLOCKED", "error": message}))
        raise click.exceptions.Exit(1)
    raise click.ClickException(message)


def _collect_provider_rows() -> list[dict[str, object]]:
    """Build one canonical registered-model list shared by human and JSON views."""
    from deepr.cli.model_choices import model_note
    from deepr.providers.registry import MODEL_CAPABILITIES

    rows: list[dict[str, object]] = []
    for key, cap in sorted(MODEL_CAPABILITIES.items()):
        if cap.access_note:
            status_plain = cap.access_note
            status_markup = cap.access_note
            model_markup = cap.model
        elif cap.deprecated:
            successor_info = f"-> {cap.successor}" if cap.successor else "No successor"
            status_plain = successor_info
            status_markup = f"[error]{successor_info}[/error]"
            model_markup = f"[dim strikethrough]{cap.model}[/dim strikethrough] [error]\\[DEPRECATED][/error]"
        elif cap.preview_only:
            status_plain = "Preview only"
            status_markup = "[warning]Preview only[/warning]"
            model_markup = cap.model
        else:
            status_plain = model_note(cap.model, provider=cap.provider) or "Registered; execution gates apply"
            status_markup = status_plain
            model_markup = cap.model

        rows.append(
            {
                "key": key,
                "provider": cap.provider,
                "model": cap.model,
                "specializations": list(cap.specializations),
                "cost_per_query": cap.cost_per_query,
                "latency_ms": cap.latency_ms,
                "context_window": cap.context_window,
                "max_output_tokens": cap.max_output_tokens,
                "deprecated": cap.deprecated,
                "successor": cap.successor,
                "preview_only": cap.preview_only,
                "access_note": cap.access_note,
                "status": status_plain,
                "_model_markup": model_markup,
                "_status_markup": status_markup,
            }
        )
    return rows


def _render_providers_table(rows: list[dict[str, object]]) -> None:
    """Render a wide table without truncating provider or model identifiers."""
    table = Table(title="Registered Providers & Models")
    table.add_column("Provider", style="accent", no_wrap=True)
    table.add_column("Model", no_wrap=True, overflow="ignore")
    table.add_column("Specialization", overflow="fold")
    table.add_column("Cost/Query", justify="right", style="money", no_wrap=True)
    table.add_column("Latency", justify="right", no_wrap=True)
    table.add_column("Status", overflow="fold")

    for row in rows:
        specs = row["specializations"]
        specializations = ", ".join(specs[:2]) if isinstance(specs, list) and specs else "-"
        table.add_row(
            str(row["provider"]),
            str(row["_model_markup"]),
            specializations,
            f"${float(row['cost_per_query']):.2f}",
            f"{int(row['latency_ms']):,}ms",
            str(row["_status_markup"]),
        )
    console.print(table)


def _render_providers_compact(rows: list[dict[str, object]]) -> None:
    """Render full model IDs without truncation on narrow or piped outputs."""
    console.print("[bold]Registered Providers & Models[/bold]\n")
    current_provider: str | None = None
    for row in rows:
        provider = str(row["provider"])
        if provider != current_provider:
            if current_provider is not None:
                console.print()
            console.print(f"[accent]{provider}[/accent]")
            current_provider = provider
        specs = row["specializations"]
        specializations = ", ".join(specs[:2]) if isinstance(specs, list) and specs else "-"
        console.print(
            f"  {row['_model_markup']}  "
            f"[money]${float(row['cost_per_query']):.2f}[/money] | "
            f"{int(row['latency_ms']):,}ms | {specializations}",
            soft_wrap=True,
        )
        console.print(f"    Status: {row['_status_markup']}", soft_wrap=True)


@providers.command(name="list")
@click.option("--json", "json_output", is_flag=True, help="Output the full registered model list as JSON.")
def list_providers(json_output: bool):
    """List all available providers and models."""
    import json as json_module

    rows = _collect_provider_rows()
    if json_output:
        public_rows = [{k: v for k, v in row.items() if not k.startswith("_")} for row in rows]
        payload = {
            "schema_version": "deepr-providers-list-v1",
            "count": len(public_rows),
            "models": public_rows,
        }
        click.echo(json_module.dumps(payload, indent=2))
        return

    if console.width >= 130:
        _render_providers_table(rows)
    else:
        _render_providers_compact(rows)
