"""Job management commands - unified namespace for job operations."""

import asyncio
import logging
from datetime import UTC
from pathlib import Path

import click

from deepr.cli.async_runner import run_async_command
from deepr.cli.colors import (
    console,
    style_role,
)
from deepr.queue.base import JobStatus
from deepr.queue.local_queue import SQLiteQueue
from deepr.services.job_provider import create_job_provider
from deepr.services.provider_completion import reconcile_provider_job
from deepr.services.provider_status import (
    classify_provider_status,
    provider_exception_name,
    terminal_provider_error,
)
from deepr.services.research_cancellation import cancel_reserved_research

logger = logging.getLogger(__name__)


@click.group()
def jobs():
    """Manage research jobs (list, status, get results, cancel)."""
    pass


@jobs.command()
@click.argument("job_id")
def status(job_id: str):
    """Show detailed status for a specific job.

    Examples:
        deepr jobs status abc123
        deepr jobs status research-1234567890
    """
    run_async_command(_show_status(job_id), runner=asyncio.run)


async def _show_status(job_id: str):
    """Display job status."""
    from datetime import datetime

    queue = SQLiteQueue()
    job = await queue.get_job(job_id)

    if not job:
        raise click.ClickException(f"Job not found: {job_id}")

    # Auto-check provider for long-running jobs
    if job.status == JobStatus.PROCESSING and job.provider_job_id:
        # Calculate elapsed time
        if job.submitted_at:
            if isinstance(job.submitted_at, str):
                submitted = datetime.fromisoformat(job.submitted_at.replace("Z", "+00:00"))
            else:
                submitted = job.submitted_at

            elapsed = datetime.now(UTC) - submitted.replace(tzinfo=UTC)
            elapsed_minutes = elapsed.total_seconds() / 60

            # Auto-check provider after 30 minutes
            if elapsed_minutes > 30:
                click.echo(f"\n[!] Job running {elapsed_minutes:.0f} minutes - checking provider API...")

                try:
                    from deepr.config import load_config

                    config = load_config()
                    provider = create_job_provider(job, config)
                    response = await provider.get_status(job.provider_job_id)
                    provider_status = classify_provider_status(response.status)

                    if provider_status == "completed" or terminal_provider_error(provider_status):
                        from deepr.storage import create_storage as _create_storage

                        storage = _create_storage("local")
                        updated = await reconcile_provider_job(
                            queue=queue,
                            storage=storage,
                            provider=provider,
                            job=job,
                            response=response,
                            source="cli.jobs.status",
                        )
                        if updated is not None:
                            job = updated
                        if job.status == JobStatus.COMPLETED:
                            console.print(
                                "[success]Provider reports: COMPLETED[/success] [muted](local DB was stale)[/muted]"
                            )
                            click.echo("Use 'deepr jobs get " + job_id + "' to retrieve results\n")
                        else:
                            console.print(
                                f"[error]{job.last_error or terminal_provider_error(provider_status)}[/error] "
                                "[muted](local lifecycle closed)[/muted]\n"
                            )
                    elif provider_status == "unsupported":
                        click.echo("Warning: Provider returned an unsupported status; the job remains active.\n")
                    else:
                        console.print(f"[success]Provider confirms: still {provider_status}[/success]")
                except Exception as exc:
                    click.echo(f"Warning: Could not verify with provider ({provider_exception_name(exc)})\n")

    from deepr.cli.colors import print_key_value, print_section_header

    print_section_header("Job Status")

    print_key_value("ID", job.id)
    print_key_value("Status", job.status.value.upper())
    print_key_value("Model", job.model)

    console.print()
    print_key_value("Prompt", job.prompt)

    console.print()
    print_key_value("Submitted", job.submitted_at.strftime("%Y-%m-%d %H:%M:%S"))

    if job.started_at:
        print_key_value("Started", job.started_at.strftime("%Y-%m-%d %H:%M:%S"))

    if job.completed_at:
        print_key_value("Completed", job.completed_at.strftime("%Y-%m-%d %H:%M:%S"))
        duration = (job.completed_at - job.submitted_at).total_seconds()
        print_key_value("Duration", f"{duration / 60:.1f} minutes")

    if job.cost:
        console.print()
        print_key_value("Cost", f"${job.cost:.4f}")

    if job.tokens_used:
        print_key_value("Tokens", f"{job.tokens_used:,}")

    if job.last_error:
        console.print()
        print_key_value("Error", job.last_error)

    if job.report_paths:
        console.print()
        console.print("[muted]Reports:[/muted]")
        for format_type, path in job.report_paths.items():
            console.print(f"  {format_type}: {path}")

    console.print()


@jobs.command()
@click.argument("job_id")
def get(job_id: str):
    """Get research results for a completed job.

    Examples:
        deepr jobs get abc123
        deepr jobs get research-1234567890
    """
    run_async_command(_get_results(job_id), runner=asyncio.run)


async def _get_results(job_id: str):
    """Display job results - checks provider if not completed locally."""
    from datetime import datetime

    queue = SQLiteQueue()
    job = await queue.get_job(job_id)

    if not job:
        raise click.ClickException(f"Job not found: {job_id}")

    # If not completed locally, try fetching from provider
    if job.status != JobStatus.COMPLETED and job.provider_job_id:
        click.echo(f"Job status: {job.status.value}")

        # Calculate elapsed time
        if job.submitted_at:
            if isinstance(job.submitted_at, str):
                submitted = datetime.fromisoformat(job.submitted_at.replace("Z", "+00:00"))
            else:
                submitted = job.submitted_at

            elapsed = datetime.now(UTC) - submitted.replace(tzinfo=UTC)
            elapsed_minutes = elapsed.total_seconds() / 60
            click.echo(f"Elapsed time: {elapsed_minutes:.1f} minutes")

            # Warn if job is taking unusually long
            if elapsed_minutes > 60:
                click.echo("[!] Warning: Job has been running for over an hour")
                click.echo("[!] This may indicate a stale status - checking provider...")

        click.echo("Checking provider for results...")

        try:
            from deepr.config import load_config
            from deepr.storage import create_storage

            config = load_config()
            provider = create_job_provider(job, config)

            # Fetch from provider
            response = await provider.get_status(job.provider_job_id)
            provider_status = classify_provider_status(response.status)

            if provider_status == "completed" or terminal_provider_error(provider_status):
                storage = create_storage("local")
                updated = await reconcile_provider_job(
                    queue=queue,
                    storage=storage,
                    provider=provider,
                    job=job,
                    response=response,
                    source="cli.jobs.get",
                )
                if updated is None:
                    click.echo("Local lifecycle reconciliation is still pending.")
                    return
                job = updated
                if job.status != JobStatus.COMPLETED:
                    console.print(f"[error]{job.last_error or terminal_provider_error(provider_status)}[/error]")
                    return
                console.print("[success]Retrieved and finalized results from provider[/success]")
            elif provider_status == "unsupported":
                click.echo("Warning: Provider returned an unsupported status; the job remains active.")
                return
            else:
                console.print(f"[success]Confirmed with provider: Job still {provider_status}[/success]")
                click.echo(f"Use 'deepr jobs status {job_id}' to check progress")
                return

        except Exception as exc:
            click.echo(f"Error fetching from provider ({provider_exception_name(exc)})")
            return

    # Display results
    if job.status == JobStatus.COMPLETED:
        from deepr.cli.colors import print_section_header

        print_section_header("Research Results")

        if job.report_paths and "markdown" in job.report_paths:
            md_path = Path(job.report_paths["markdown"])
            if not await asyncio.to_thread(md_path.exists) and not md_path.is_absolute():
                candidate = Path(config.get("results_dir") or "data/reports") / job.id / md_path
                if await asyncio.to_thread(candidate.exists):
                    md_path = candidate
            if await asyncio.to_thread(md_path.exists):
                content = await asyncio.to_thread(md_path.read_text, encoding="utf-8")
                click.echo(content)
            else:
                click.echo(f"Report file not found: {md_path}")
        else:
            click.echo("No markdown report available")

        if job.cost:
            click.echo(f"\nCost: ${job.cost:.4f}")
    else:
        click.echo(f"Job not completed yet. Status: {job.status.value}")
        click.echo(f"Use 'deepr jobs status {job_id}' to check progress")


@jobs.command(name="list")
@click.option(
    "--status",
    "-s",
    type=click.Choice(["queued", "processing", "completed", "failed", "cancelled"]),
    help="Filter by status",
)
@click.option("--limit", "-n", type=int, default=20, help="Number of jobs to show (default: 20)")
def list_jobs(status: str, limit: int):
    """List research jobs.

    Examples:
        deepr jobs list
        deepr jobs list --status completed
        deepr jobs list --limit 50
    """
    run_async_command(_list_jobs(status, limit), runner=asyncio.run)


async def _refresh_job_statuses(queue, jobs):
    """Refresh job statuses from provider API."""
    try:
        from deepr.config import load_config
        from deepr.storage import create_storage

        config = load_config()
        storage = create_storage("local")

        for job in jobs:
            try:
                provider = create_job_provider(job, config)
                response = await provider.get_status(job.provider_job_id)
                provider_status = classify_provider_status(response.status)

                if provider_status == "completed" or terminal_provider_error(provider_status):
                    await reconcile_provider_job(
                        queue=queue,
                        storage=storage,
                        provider=provider,
                        job=job,
                        response=response,
                        source="cli.jobs.list_refresh",
                    )
                elif provider_status == "unsupported":
                    logger.warning("Provider returned an unsupported status for job %s; tracking continues", job.id)

                # If still queued/processing, leave it (no update needed)

            except Exception as exc:
                logger.warning(
                    "Could not refresh provider status for job %s (%s)",
                    job.id,
                    provider_exception_name(exc),
                )

    except Exception as exc:
        logger.warning("Could not initialize job status refresh (%s)", provider_exception_name(exc))


async def _list_jobs(status_filter: str, limit: int):
    """List jobs from queue with automatic status refresh for stale jobs."""
    from datetime import datetime, timedelta

    queue = SQLiteQueue()
    target_status = JobStatus(status_filter) if status_filter else None
    jobs = await queue.list_jobs(status=target_status, limit=limit)

    # Refresh stale jobs (>30 minutes old and not completed/failed)
    stale_threshold = datetime.now(UTC) - timedelta(minutes=30)
    stale_jobs = [
        job
        for job in jobs
        if job.status in [JobStatus.QUEUED, JobStatus.PROCESSING]
        and job.submitted_at < stale_threshold
        and job.provider_job_id  # Only if we have a provider job ID
    ]

    if stale_jobs:
        click.echo(style_role(f"\nRefreshing status for {len(stale_jobs)} stale job(s)...", "warning"), nl=False)
        await _refresh_job_statuses(queue, stale_jobs)
        click.echo(style_role(" done", "success"))
        # Re-fetch jobs after refresh
        jobs = await queue.list_jobs(status=target_status, limit=limit)

    if not jobs:
        click.echo(style_role("\nNo jobs found\n", "warning"))
        return

    # Group jobs by campaign/prefix
    from collections import defaultdict

    campaigns = defaultdict(list)
    standalone_jobs = []

    for job in jobs:
        # Extract campaign prefix (e.g., "team-abc123" -> "team")
        if "-" in job.id:
            parts = job.id.split("-", 1)
            prefix = parts[0]
            # Group if multiple jobs share the same prefix and submitted around same time
            campaign_key = f"{prefix}-{job.submitted_at.strftime('%Y%m%d%H%M')}" if job.submitted_at else prefix
            campaigns[campaign_key].append(job)
        else:
            standalone_jobs.append(job)

    # Determine which are actually campaigns (multiple jobs with same key)
    actual_campaigns = {k: v for k, v in campaigns.items() if len(v) > 1}
    for _k, v in campaigns.items():
        if len(v) == 1:
            standalone_jobs.extend(v)

    # Print header with color
    click.echo()
    click.echo(style_role("Research Jobs", "accent"))
    click.echo(style_role("-" * 13, "muted"))
    click.echo()

    # Print campaigns first (grouped)
    for campaign_key, campaign_jobs in sorted(
        actual_campaigns.items(), key=lambda x: x[1][0].submitted_at, reverse=True
    ):
        campaign_type = campaign_key.split("-")[0]

        # Campaign header
        all_completed = all(j.status == JobStatus.COMPLETED for j in campaign_jobs)
        all_cancelled = all(j.status == JobStatus.CANCELLED for j in campaign_jobs)
        any_failed = any(j.status == JobStatus.FAILED for j in campaign_jobs)
        any_processing = any(j.status == JobStatus.PROCESSING for j in campaign_jobs)

        if all_completed:
            campaign_status = style_role("COMPLETED", "success")
        elif all_cancelled:
            campaign_status = style_role("CANCELLED", "warning")
        elif any_failed:
            campaign_status = style_role("FAILED", "error")
        elif any_processing:
            campaign_status = style_role("PROCESSING", "live")
        else:
            campaign_status = style_role("QUEUED", "muted")

        total_cost = sum(j.cost for j in campaign_jobs if j.cost)
        click.echo(style_role(f"{campaign_type.upper()} Campaign", "warning") + f" ({len(campaign_jobs)} jobs)")

        # Show first job's details as campaign representative
        first_job = campaign_jobs[0]
        prompt = first_job.prompt[:60] + "..." if len(first_job.prompt) > 60 else first_job.prompt
        click.echo(f"  {campaign_status}")
        click.echo(f"  {prompt}")

        if first_job.submitted_at:
            time_display = style_role(first_job.submitted_at.strftime("%Y-%m-%d %H:%M:%S"), "muted")
            click.echo(f"  Submitted: {time_display}")

        if total_cost > 0:
            cost_display = style_role(f"${total_cost:.4f}", "money")
            click.echo(f"  Total Cost: {cost_display}")

        # Show individual jobs in campaign (indented)
        click.echo(style_role("  Jobs:", "muted"))
        for job in campaign_jobs:
            if job.status == JobStatus.COMPLETED:
                status_text = style_role("completed", "success")
            elif job.status == JobStatus.PROCESSING:
                status_text = style_role("processing", "live")
            elif job.status == JobStatus.FAILED:
                status_text = style_role("failed", "error")
            elif job.status == JobStatus.CANCELLED:
                status_text = style_role("cancelled", "warning")
            else:
                status_text = style_role("queued", "muted")

            job_id = style_role(job.id[:15], "accent")
            cost_str = f" (${job.cost:.4f})" if job.cost else ""
            click.echo(f"    {job_id} {status_text}{cost_str}")

        click.echo()

    # Print standalone jobs
    for job in sorted(standalone_jobs, key=lambda x: x.submitted_at, reverse=True):
        # Status with color
        if job.status == JobStatus.COMPLETED:
            status_display = style_role("COMPLETED", "success")
        elif job.status == JobStatus.PROCESSING:
            status_display = style_role("PROCESSING", "live")
        elif job.status == JobStatus.FAILED:
            status_display = style_role("FAILED", "error")
        elif job.status == JobStatus.CANCELLED:
            status_display = style_role("CANCELLED", "warning")
        else:
            status_display = style_role("QUEUED", "muted")

        # Format job info
        job_id = style_role(job.id[:12], "accent")
        model = style_role(job.model, "info")
        prompt = job.prompt[:50] + "..." if len(job.prompt) > 50 else job.prompt

        click.echo(f"{status_display} {job_id} | {model}")
        click.echo(f"  {prompt}")

        if job.cost:
            cost_display = style_role(f"${job.cost:.4f}", "money")
            click.echo(f"  Cost: {cost_display}")

        if job.submitted_at:
            time_display = style_role(job.submitted_at.strftime("%Y-%m-%d %H:%M:%S"), "muted")
            click.echo(f"  Submitted: {time_display}")

        click.echo()


@jobs.command()
@click.argument("job_id")
def cancel(job_id: str):
    """Cancel a queued or processing job.

    Examples:
        deepr jobs cancel abc123
        deepr jobs cancel research-1234567890
    """
    run_async_command(_cancel_job(job_id), runner=asyncio.run)


async def _cancel_job(job_id: str):
    """Cancel a job."""
    queue = SQLiteQueue()
    job = await queue.get_job(job_id)

    if not job:
        raise click.ClickException(f"Job not found: {job_id}")

    if job.status in [JobStatus.COMPLETED, JobStatus.FAILED]:
        raise click.ClickException(f"Job already {job.status.value}, cannot cancel")

    from deepr.config import load_config

    config = load_config()
    provider_name = getattr(job, "provider", None) or config.get("provider", "openai")
    provider = None
    provider_resources = any(job.metadata.get(key) for key in ("provider_file_ids", "vector_store_id")) or (
        job.status != JobStatus.CANCELLED and job.provider_job_id
    )
    if provider_resources:
        try:
            provider = create_job_provider(job, config)
        except Exception as exc:
            raise click.ClickException("Job cancellation could not be confirmed; local state was unchanged") from exc

    outcome = await cancel_reserved_research(
        queue=queue,
        provider=provider,
        job=job,
        default_provider=provider_name,
        source=f"cli.jobs.cancel.{job.id}",
    )
    if not outcome.queue_cancelled:
        raise click.ClickException("Job cancellation could not be confirmed; local state was unchanged")
    if not outcome.confirmed:
        raise click.ClickException("Job was cancelled, but cost or cleanup closure could not be confirmed")

    console.print(f"[success]Job {job_id[:12]} cancelled[/success]")


if __name__ == "__main__":
    jobs()
