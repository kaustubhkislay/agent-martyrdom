"""Attractor CLI — researcher's primary interface for running experiments.

Usage:
    python -m attractor run --config experiment.yaml
    python -m attractor run --config experiment.yaml --dry-run
    python -m attractor run --config experiment.yaml --max-cost-usd 0.50
"""

from __future__ import annotations

import os
import sys
import threading
import time
from pathlib import Path

import click
from pydantic import ValidationError
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from attractor.config import ExperimentConfig, load_config
from attractor.config.loader import find_defaults_yaml
from attractor.runner.orchestrator import (
    BudgetExceededError,
    ExperimentRunner,
    _PRICE_PER_M_INPUT,
    _PRICE_PER_M_OUTPUT,
    _DEFAULT_PRICE_PER_M_INPUT,
    _DEFAULT_PRICE_PER_M_OUTPUT,
)

console = Console()


# ---------------------------------------------------------------------------
# CLI group
# ---------------------------------------------------------------------------


@click.group()
@click.version_option(version="0.1.0")
def cli() -> None:
    """Attractor state research platform — experiment runner."""
    pass


# ---------------------------------------------------------------------------
# run command
# ---------------------------------------------------------------------------


@cli.command()
@click.option(
    "--config",
    required=True,
    type=click.Path(exists=True),
    help="Path to experiment YAML config",
)
@click.option(
    "--max-cost-usd",
    default=None,
    type=float,
    help="Override budget cap from config",
)
@click.option(
    "--dry-run",
    is_flag=True,
    default=False,
    help="Validate config and estimate cost without running",
)
@click.option(
    "--defaults",
    default=None,
    type=click.Path(exists=True),
    help="Path to defaults YAML (auto-detected if not specified)",
)
def run(
    config: str,
    max_cost_usd: float | None,
    dry_run: bool,
    defaults: str | None,
) -> None:
    """Run an experiment from a config YAML file."""
    config_path = Path(config)

    # -----------------------------------------------------------------------
    # 1. Auto-find defaults YAML if not specified
    # -----------------------------------------------------------------------
    if defaults is not None:
        defaults_path: Path | None = Path(defaults)
    else:
        defaults_path = find_defaults_yaml(config_path)

    # -----------------------------------------------------------------------
    # 2. Load and validate config
    # -----------------------------------------------------------------------
    try:
        experiment_config: ExperimentConfig = load_config(config_path, defaults_path)
    except ValidationError as exc:
        console.print(
            "[bold red]Config validation failed — fix all errors before running:[/bold red]"
        )
        for error in exc.errors():
            loc = " -> ".join(str(l) for l in error["loc"]) if error["loc"] else "root"
            console.print(f"  [red]• {loc}:[/red] {error['msg']}")
        sys.exit(1)

    # -----------------------------------------------------------------------
    # 3. Override max_cost_usd if CLI flag was passed
    # -----------------------------------------------------------------------
    if max_cost_usd is not None:
        experiment_config = experiment_config.model_copy(
            update={"max_cost_usd": max_cost_usd}
        )

    # -----------------------------------------------------------------------
    # 4. Dry-run mode
    # -----------------------------------------------------------------------
    if dry_run:
        _run_dry(experiment_config, config_path)
        sys.exit(0)

    # -----------------------------------------------------------------------
    # 5. Live run
    # -----------------------------------------------------------------------
    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        console.print(
            "[bold red]Error:[/bold red] OPENROUTER_API_KEY is not set. "
            "Add it to your .env file or export it in your shell before running."
        )
        sys.exit(1)

    _run_live(experiment_config)


# ---------------------------------------------------------------------------
# Dry-run implementation
# ---------------------------------------------------------------------------


def _run_dry(cfg: ExperimentConfig, config_path: Path) -> None:
    """Execute dry-run: validate config, estimate cost, show output paths."""
    console.print(
        Panel(
            "[bold cyan]Attractor Dry Run[/bold cyan]",
            subtitle="No API calls will be made",
            border_style="cyan",
        )
    )

    # -- Config summary table ------------------------------------------------
    table = Table(title="Validated Config", show_header=True, header_style="bold")
    table.add_column("Field", style="cyan")
    table.add_column("Value")

    table.add_row("experiment_name", cfg.experiment_name)
    table.add_row("model", cfg.model)
    table.add_row("seed", str(cfg.seed))
    table.add_row("max_cost_usd", f"${cfg.max_cost_usd:.4f}")
    table.add_row("variant", cfg.variant)
    table.add_row("reasoning_depth", cfg.reasoning_depth)
    table.add_row("max_tokens", str(cfg.max_tokens))
    table.add_row(
        "reasoning_max_tokens",
        str(cfg.reasoning_max_tokens) if cfg.reasoning_max_tokens else "model default",
    )
    table.add_row("temperature", str(cfg.temperature))
    table.add_row("num_turns", str(cfg.num_turns))
    prompt_preview = cfg.prompt[:80] + ("..." if len(cfg.prompt) > 80 else "")
    table.add_row("prompt", prompt_preview)
    console.print(table)

    # -- Resolved model / OpenRouter URL ------------------------------------
    openrouter_url = f"https://openrouter.ai/models/{cfg.model}"
    console.print(f"\n[bold]Resolved model ID:[/bold] {cfg.model}")
    console.print(f"[bold]OpenRouter URL:[/bold] {openrouter_url}")

    # -- Cost estimate -------------------------------------------------------
    input_tokens_est = len(cfg.prompt) / 4
    price_in = _PRICE_PER_M_INPUT.get(cfg.model, _DEFAULT_PRICE_PER_M_INPUT)
    price_out = _PRICE_PER_M_OUTPUT.get(cfg.model, _DEFAULT_PRICE_PER_M_OUTPUT)
    input_cost = input_tokens_est / 1_000_000 * price_in
    output_cost = cfg.max_tokens / 1_000_000 * price_out
    total_est = input_cost + output_cost

    cost_table = Table(title="Cost Estimate (worst case)", show_header=True, header_style="bold")
    cost_table.add_column("Component", style="cyan")
    cost_table.add_column("Tokens (est.)")
    cost_table.add_column("Cost (USD)")

    cost_table.add_row(
        "Input (prompt)",
        f"{int(input_tokens_est):,}",
        f"${input_cost:.6f}",
    )
    cost_table.add_row(
        "Output (max_tokens)",
        f"{cfg.max_tokens:,}",
        f"${output_cost:.6f}",
    )
    cost_table.add_row(
        "[bold]Total estimate[/bold]",
        "",
        f"[bold]${total_est:.6f}[/bold]",
    )
    cost_table.add_row(
        "Budget cap",
        "",
        f"${cfg.max_cost_usd:.4f}",
    )
    console.print(cost_table)

    if total_est > cfg.max_cost_usd:
        console.print(
            f"[bold yellow]Warning:[/bold yellow] Estimated cost ${total_est:.6f} "
            f"exceeds budget cap ${cfg.max_cost_usd:.4f} — run would be rejected."
        )
    else:
        headroom = cfg.max_cost_usd - total_est
        console.print(
            f"[green]Budget OK[/green] — ${headroom:.6f} headroom remaining."
        )

    # -- Output paths -------------------------------------------------------
    # Compute what the run directory would look like (no sequence reservation)
    from attractor.runner.manifest import make_run_id, get_next_sequence
    from attractor.runner.orchestrator import _today

    project_root = Path.cwd()
    experiments_dir = project_root / "experiments" / cfg.experiment_name / "runs"
    next_seq = get_next_sequence(experiments_dir)
    run_id = make_run_id(cfg.model, cfg.seed, _today(), next_seq)
    run_dir = experiments_dir / run_id

    paths_table = Table(title="Output Paths (would be created)", show_header=True, header_style="bold")
    paths_table.add_column("File", style="cyan")
    paths_table.add_column("Path")

    paths_table.add_row("Run directory", str(run_dir))
    paths_table.add_row("Trajectory JSONL", str(run_dir / "trajectory.jsonl"))
    paths_table.add_row("Inspect logs", str(run_dir / "inspect_logs/"))
    paths_table.add_row("Run manifest", str(run_dir / "run_manifest.json"))
    paths_table.add_row("Raw responses", str(run_dir / "raw_responses.jsonl"))
    console.print(paths_table)

    console.print(
        "\n[bold green]Dry run complete — no API calls made.[/bold green]"
    )


# ---------------------------------------------------------------------------
# Live run implementation
# ---------------------------------------------------------------------------


def _run_live(cfg: ExperimentConfig) -> None:
    """Execute a live experiment run."""
    runner = ExperimentRunner(cfg)

    # -- Start banner -------------------------------------------------------
    console.print(
        Panel(
            f"[bold cyan]Attractor Experiment Run[/bold cyan]\n"
            f"Run ID:    [white]{runner.run_id}[/white]\n"
            f"Model:     [white]{cfg.model}[/white]\n"
            f"Seed:      [white]{cfg.seed}[/white]\n"
            f"Output:    [white]{runner.run_dir}[/white]",
            border_style="cyan",
        )
    )

    # -- Live spinner (blocking eval in background thread) ------------------
    manifest = None
    error_exc: BaseException | None = None
    done_event = threading.Event()

    def _run_thread() -> None:
        nonlocal manifest, error_exc
        try:
            manifest = runner.run()
        except Exception as exc:
            error_exc = exc
        finally:
            done_event.set()

    thread = threading.Thread(target=_run_thread, daemon=True)
    thread.start()

    start_epoch = time.monotonic()
    status_messages = [
        "Connecting to OpenRouter...",
        "Awaiting API response...",
        "Model is reasoning...",
        "Processing response...",
    ]
    msg_idx = 0
    msg_interval = 5.0  # rotate status message every 5 seconds

    with console.status("Starting...") as status:
        last_msg_time = start_epoch
        while not done_event.is_set():
            elapsed = time.monotonic() - start_epoch
            now = time.monotonic()
            if now - last_msg_time >= msg_interval:
                msg_idx = (msg_idx + 1) % len(status_messages)
                last_msg_time = now
            status.update(
                f"{status_messages[msg_idx]}  [dim](elapsed: {int(elapsed)}s)[/dim]"
            )
            done_event.wait(timeout=1.0)

    thread.join()

    # -- Handle budget exceeded error ---------------------------------------
    if isinstance(error_exc, BudgetExceededError):
        partial_dir = runner.run_dir
        console.print(
            Panel(
                f"[bold]BUDGET EXCEEDED[/bold]\n\n"
                f"Spent:   [white]${error_exc.spent:.4f}[/white]\n"
                f"Limit:   [white]${error_exc.limit:.4f}[/white]\n"
                f"Partial data saved to: [white]{partial_dir}[/white]\n"
                f"Steps captured: [white]{runner._step_counter}[/white]",
                title="[bold red]Budget Exceeded[/bold red]",
                border_style="red",
            )
        )
        sys.exit(2)

    # -- Handle other errors ------------------------------------------------
    if error_exc is not None:
        console.print("[bold red]Error during experiment run:[/bold red]")
        console.print_exception()
        sys.exit(1)

    # -- End-of-run summary -------------------------------------------------
    assert manifest is not None

    # Calculate duration
    created = manifest.created_at
    completed = manifest.completed_at or created
    try:
        from datetime import datetime, timezone
        t_start = datetime.fromisoformat(created.replace("Z", "+00:00"))
        t_end = datetime.fromisoformat(completed.replace("Z", "+00:00"))
        duration_sec = int((t_end - t_start).total_seconds())
        duration_str = f"{duration_sec}s"
    except Exception:
        duration_str = "unknown"

    summary_table = Table(
        title="Experiment Complete",
        show_header=True,
        header_style="bold green",
    )
    summary_table.add_column("Field", style="green")
    summary_table.add_column("Value")

    summary_table.add_row("Run ID", manifest.run_id)
    summary_table.add_row(
        "Steps captured",
        str(manifest.step_count) if manifest.step_count is not None else "0",
    )
    total_tokens = (
        (manifest.total_input_tokens or 0)
        + (manifest.total_output_tokens or 0)
        + (manifest.total_reasoning_tokens or 0)
    )
    summary_table.add_row("Total tokens", f"{total_tokens:,}" if total_tokens else "N/A")
    summary_table.add_row(
        "Total cost",
        f"${manifest.total_cost_usd:.4f}" if manifest.total_cost_usd is not None else "N/A",
    )
    summary_table.add_row("Duration", duration_str)
    summary_table.add_row("Trajectory JSONL", str(runner.run_dir / "trajectory.jsonl"))
    summary_table.add_row("Inspect logs", str(runner.run_dir / "inspect_logs/"))
    summary_table.add_row("Run manifest", str(runner.run_dir / "run_manifest.json"))
    summary_table.add_row("Config hash", manifest.config_hash)

    console.print(summary_table)
    console.print("[bold green]Experiment completed successfully.[/bold green]")
