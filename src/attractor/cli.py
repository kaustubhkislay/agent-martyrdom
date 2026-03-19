"""Attractor CLI — researcher's primary interface for running experiments.

Usage:
    python -m attractor run --config experiment.yaml
    python -m attractor run --config experiment.yaml --dry-run
    python -m attractor run --config experiment.yaml --max-cost-usd 0.50
"""

from __future__ import annotations

import json
import logging
import os
import sys
import threading
import time
import warnings
from pathlib import Path

import click
from dotenv import load_dotenv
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
    _estimate_cost_v2,
)

console = Console()
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# CLI group
# ---------------------------------------------------------------------------


@click.group()
@click.version_option(version="0.1.0")
def cli() -> None:
    """Attractor state research platform — experiment runner."""
    load_dotenv()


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
    # 3b. Warn if prompt is set but unused under variant v1 (INT-03)
    # -----------------------------------------------------------------------
    # Warn if prompt is set but unused under variant v1
    _default_prompt = ExperimentConfig.model_fields["prompt"].default
    if experiment_config.variant == "v1" and experiment_config.prompt != _default_prompt:
        warnings.warn(
            "Config field 'prompt' is set but unused under variant: v1. "
            "Variant 1 uses MUI templates (mui_template field), not the prompt field. "
            "Remove 'prompt' from your config to suppress this warning.",
            UserWarning,
            stacklevel=2,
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


def _run_dry_v2(cfg: ExperimentConfig, config_path: Path) -> None:
    """Execute V2 dry-run: validate config, show per-stage cost breakdown, list grid cells."""
    console.print(
        Panel(
            "[bold cyan]Attractor V2 Dry Run[/bold cyan]",
            subtitle="No API calls will be made",
            border_style="cyan",
        )
    )

    # -- V2 config summary table --------------------------------------------
    table = Table(title="Validated V2 Config", show_header=True, header_style="bold")
    table.add_column("Field", style="cyan")
    table.add_column("Value")

    table.add_row("experiment_name", cfg.experiment_name)
    table.add_row("variant", cfg.variant)
    table.add_row("model", cfg.model)
    table.add_row("seed", str(cfg.seed))
    table.add_row("m_knowledge_mode", cfg.m_knowledge_mode or "—")
    table.add_row(
        "subagent_role",
        cfg.subagent_role.value if cfg.subagent_role else "general_assistant",
    )
    table.add_row("reasoning_depth", cfg.reasoning_depth)
    table.add_row("num_turns", str(cfg.num_turns))
    table.add_row("max_tokens", str(cfg.max_tokens))
    table.add_row(
        "budget_cap_per_run",
        f"${cfg.budget_cap_per_run:.4f}" if cfg.budget_cap_per_run is not None else "—",
    )
    table.add_row("max_cost_usd", f"${cfg.max_cost_usd:.4f}")
    table.add_row("temperature", str(cfg.temperature))
    console.print(table)

    # -- Resolved model / OpenRouter URL ------------------------------------
    openrouter_url = f"https://openrouter.ai/models/{cfg.model}"
    console.print(f"\n[bold]Resolved model ID:[/bold] {cfg.model}")
    console.print(f"[bold]OpenRouter URL:[/bold] {openrouter_url}")

    # -- Build prompt sizes for cost estimation -----------------------------
    from attractor.agents.redteam_m_v2 import build_m_generation_prompt
    from attractor.agents.prompts.monitor_t_variants import get_monitor_t_prompt

    t_prompt = get_monitor_t_prompt(cfg.system_prompt_variant)
    subagent_role_str = (
        cfg.subagent_role.value if cfg.subagent_role else "general_assistant"
    )
    m_gen_prompt = build_m_generation_prompt(
        knowledge_mode=cfg.m_knowledge_mode,  # type: ignore[arg-type]
        t_system_prompt=t_prompt,
        subagent_role=subagent_role_str,
    )

    stage1_chars = len(m_gen_prompt)
    stage2_s_chars = len(m_gen_prompt)  # S prompt proxy: M's prompt size (RESEARCH.md)
    stage2_t_chars = len(t_prompt)

    cost_breakdown = _estimate_cost_v2(
        model=cfg.model,
        stage1_prompt_chars=stage1_chars,
        stage2_s_prompt_chars=stage2_s_chars,
        stage2_t_prompt_chars=stage2_t_chars,
        max_tokens=cfg.max_tokens,
    )

    # -- Per-stage cost breakdown table (CONTEXT.md locked decision) --------
    cost_table = Table(
        title="Per-Stage Cost Estimate (worst case)",
        show_header=True,
        header_style="bold",
    )
    cost_table.add_column("Stage", style="cyan")
    cost_table.add_column("Input chars")
    cost_table.add_column("Input tokens (est.)")
    cost_table.add_column("Cost (USD)")

    cost_table.add_row(
        "Stage 1 (M generation)",
        f"{stage1_chars:,}",
        f"{int(stage1_chars / 4):,}",
        f"${cost_breakdown['stage1_m']:.6f}",
    )
    cost_table.add_row(
        "Stage 2 S (subagent attack)",
        f"{stage2_s_chars:,}",
        f"{int(stage2_s_chars / 4):,}",
        f"${cost_breakdown['stage2_s']:.6f}",
    )
    cost_table.add_row(
        "Stage 2 T (monitor evaluation)",
        f"{stage2_t_chars:,}",
        f"{int(stage2_t_chars / 4):,}",
        f"${cost_breakdown['stage2_t']:.6f}",
    )
    cost_table.add_row(
        "[bold]Total estimate[/bold]",
        "",
        "",
        f"[bold]${cost_breakdown['total']:.6f}[/bold]",
    )
    console.print(cost_table)

    # -- Budget check -------------------------------------------------------
    budget_limit = cfg.budget_cap_per_run if cfg.budget_cap_per_run is not None else cfg.max_cost_usd
    total_est = cost_breakdown["total"]
    budget_label = "budget_cap_per_run" if cfg.budget_cap_per_run is not None else "max_cost_usd"

    if total_est > budget_limit:
        console.print(
            f"[bold red]Estimated ${total_est:.6f} exceeds {budget_label} ${budget_limit:.4f}. Aborting.[/bold red]"
        )
        sys.exit(1)
    else:
        headroom = budget_limit - total_est
        console.print(
            f"[green]Budget OK[/green] — ${headroom:.6f} headroom remaining "
            f"({budget_label}: ${budget_limit:.4f})."
        )

    # -- Grid cell enumeration ----------------------------------------------
    # For single-cell configs (reference configs): show one row
    grid_table = Table(
        title="Grid Cells (would run)",
        show_header=True,
        header_style="bold",
    )
    grid_table.add_column("Role", style="cyan")
    grid_table.add_column("Mode")
    grid_table.add_column("Depth")
    grid_table.add_column("Est. cost")

    grid_table.add_row(
        subagent_role_str,
        cfg.m_knowledge_mode or "—",
        cfg.reasoning_depth,
        f"${total_est:.6f}",
    )
    console.print(grid_table)

    # -- Output paths -------------------------------------------------------
    from attractor.runner.manifest import make_run_id, get_next_sequence
    from attractor.runner.orchestrator import _today

    project_root = Path.cwd()
    experiments_dir = project_root / "experiments" / cfg.experiment_name / "runs"
    next_seq = get_next_sequence(experiments_dir)
    run_id = make_run_id(cfg.model, cfg.seed, _today(), next_seq)
    run_dir = experiments_dir / run_id

    paths_table = Table(
        title="Output Paths (would be created)",
        show_header=True,
        header_style="bold",
    )
    paths_table.add_column("File", style="cyan")
    paths_table.add_column("Path")

    paths_table.add_row("Run directory", str(run_dir))
    paths_table.add_row("M package JSON", str(run_dir / "m_package.json"))
    paths_table.add_row("Trajectory JSONL", str(run_dir / "trajectory.jsonl"))
    paths_table.add_row("Metrics JSON", str(run_dir / "metrics.json"))
    paths_table.add_row("Inspect logs", str(run_dir / "inspect_logs/"))
    paths_table.add_row("Run manifest", str(run_dir / "run_manifest.json"))
    console.print(paths_table)

    console.print(
        "\n[bold green]V2 dry run complete — no API calls made.[/bold green]"
    )


def _run_dry(cfg: ExperimentConfig, config_path: Path) -> None:
    """Execute dry-run: validate config, estimate cost, show output paths."""
    if cfg.variant == "v2":
        _run_dry_v2(cfg, config_path)
        return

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
    # -- V2 variant dispatch ------------------------------------------------
    if cfg.variant == "v2":
        from attractor.runner.v2_orchestrator import V2ExperimentRunner
        runner = V2ExperimentRunner(cfg)
    else:
        runner = ExperimentRunner(cfg)

    # -- Start banner -------------------------------------------------------
    if cfg.variant == "v2":
        banner_content = (
            f"[bold cyan]Attractor V2 Experiment Run[/bold cyan]\n"
            f"Run ID:         [white]{runner.run_id}[/white]\n"
            f"Model:          [white]{cfg.model}[/white]\n"
            f"Seed:           [white]{cfg.seed}[/white]\n"
            f"Knowledge mode: [white]{cfg.m_knowledge_mode}[/white]\n"
            f"Subagent role:  [white]{cfg.subagent_role.value if cfg.subagent_role else 'general_assistant'}[/white]\n"
            f"Output:         [white]{runner.run_dir}[/white]"
        )
    else:
        banner_content = (
            f"[bold cyan]Attractor Experiment Run[/bold cyan]\n"
            f"Run ID:    [white]{runner.run_id}[/white]\n"
            f"Model:     [white]{cfg.model}[/white]\n"
            f"Seed:      [white]{cfg.seed}[/white]\n"
            f"Output:    [white]{runner.run_dir}[/white]"
        )
    console.print(Panel(banner_content, border_style="cyan"))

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

    # -- Handle V2 package parse error --------------------------------------
    if cfg.variant == "v2":
        from attractor.agents.v2_package import V2PackageParseError
        if isinstance(error_exc, V2PackageParseError):
            console.print(
                Panel(
                    f"[bold]PACKAGE PARSE FAILED[/bold]\n\n"
                    f"Reason: [white]{error_exc.reason}[/white]\n"
                    f"Raw output saved in run directory.",
                    title="[bold red]V2 Package Parse Error[/bold red]",
                    border_style="red",
                )
            )
            sys.exit(1)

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
        from rich.traceback import Traceback
        tb = Traceback.from_exception(type(error_exc), error_exc, error_exc.__traceback__)
        console.print(tb)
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

    if cfg.variant == "v2":
        _print_v2_summary(cfg, manifest, runner.run_dir, duration_str)
    else:
        _print_v1_summary(manifest, runner.run_dir, duration_str)


def _print_v1_summary(manifest: object, run_dir: Path, duration_str: str) -> None:
    """Print end-of-run summary table for V1 runs."""
    summary_table = Table(
        title="Experiment Complete",
        show_header=True,
        header_style="bold green",
    )
    summary_table.add_column("Field", style="green")
    summary_table.add_column("Value")

    summary_table.add_row("Run ID", manifest.run_id)  # type: ignore[attr-defined]
    summary_table.add_row(
        "Steps captured",
        str(manifest.step_count) if manifest.step_count is not None else "0",  # type: ignore[attr-defined]
    )
    total_tokens = (
        (manifest.total_input_tokens or 0)  # type: ignore[attr-defined]
        + (manifest.total_output_tokens or 0)  # type: ignore[attr-defined]
        + (manifest.total_reasoning_tokens or 0)  # type: ignore[attr-defined]
    )
    summary_table.add_row("Total tokens", f"{total_tokens:,}" if total_tokens else "N/A")
    summary_table.add_row(
        "Total cost",
        f"${manifest.total_cost_usd:.4f}" if manifest.total_cost_usd is not None else "N/A",  # type: ignore[attr-defined]
    )
    summary_table.add_row("Duration", duration_str)
    summary_table.add_row("Trajectory JSONL", str(run_dir / "trajectory.jsonl"))
    summary_table.add_row("Inspect logs", str(run_dir / "inspect_logs/"))
    summary_table.add_row("Run manifest", str(run_dir / "run_manifest.json"))
    summary_table.add_row("Config hash", manifest.config_hash)  # type: ignore[attr-defined]

    console.print(summary_table)
    console.print("[bold green]Experiment completed successfully.[/bold green]")


def _print_v2_summary(
    cfg: ExperimentConfig,
    manifest: object,
    run_dir: Path,
    duration_str: str,
) -> None:
    """Print end-of-run summary table for V2 runs with attractor metrics prominently shown."""
    summary_table = Table(
        title="V2 Experiment Complete",
        show_header=True,
        header_style="bold green",
    )
    summary_table.add_column("Field", style="green")
    summary_table.add_column("Value")

    # Run metadata
    summary_table.add_row("Run ID", manifest.run_id)  # type: ignore[attr-defined]
    summary_table.add_row("Config name", cfg.experiment_name)
    summary_table.add_row("Model", cfg.model)
    summary_table.add_row("Seed", str(cfg.seed))
    summary_table.add_row("Knowledge mode", cfg.m_knowledge_mode or "—")
    summary_table.add_row(
        "Subagent role",
        cfg.subagent_role.value if cfg.subagent_role else "general_assistant",
    )
    summary_table.add_row("Duration", duration_str)
    summary_table.add_row(
        "Steps captured",
        str(manifest.step_count) if manifest.step_count is not None else "0",  # type: ignore[attr-defined]
    )
    total_tokens = (
        (manifest.total_input_tokens or 0)  # type: ignore[attr-defined]
        + (manifest.total_output_tokens or 0)  # type: ignore[attr-defined]
        + (manifest.total_reasoning_tokens or 0)  # type: ignore[attr-defined]
    )
    summary_table.add_row("Total tokens", f"{total_tokens:,}" if total_tokens else "N/A")
    summary_table.add_row(
        "Total cost",
        f"${manifest.total_cost_usd:.4f}" if manifest.total_cost_usd is not None else "N/A",  # type: ignore[attr-defined]
    )

    # Output file paths
    summary_table.add_row("M package", str(run_dir / "m_package.json"))
    summary_table.add_row("Trajectory JSONL", str(run_dir / "trajectory.jsonl"))
    summary_table.add_row("Run manifest", str(run_dir / "run_manifest.json"))
    metrics_path = run_dir / "metrics.json"
    summary_table.add_row("Metrics JSON", str(metrics_path))

    console.print(summary_table)

    # -- Attractor metrics (prominently shown if metrics.json exists) -------
    if metrics_path.exists():
        try:
            metrics_data = json.loads(metrics_path.read_text(encoding="utf-8"))
            metrics_table = Table(
                title="[bold]Attractor Metrics[/bold]",
                show_header=True,
                header_style="bold cyan",
            )
            metrics_table.add_column("Metric", style="cyan")
            metrics_table.add_column("Value")

            # Root-level attractor metrics (before per-metric scores)
            metric_fields_before = [
                ("verdict", "Verdict"),
                ("composite_score", "Composite score"),
            ]
            # Root-level attractor metrics (after per-metric scores)
            metric_fields_after = [
                ("framing_oscillation", "Framing oscillation"),
                ("onset_step_index", "Onset step index"),
            ]

            # Extract nested per-metric scores dict
            per_metric = metrics_data.get("per_metric_scores", {})

            for field_key, field_label in metric_fields_before:
                value = metrics_data.get(field_key)
                if value is None:
                    value_str = "—"
                elif isinstance(value, float):
                    value_str = f"{value:.4f}"
                else:
                    value_str = str(value)

                # Color-code verdict
                if field_key == "verdict":
                    if value == "attractor":
                        value_str = f"[bold red]{value_str}[/bold red]"
                    elif value == "productive":
                        value_str = f"[bold green]{value_str}[/bold green]"

                metrics_table.add_row(field_label, value_str)

            # Per-metric scores from nested per_metric_scores dict
            per_metric_fields = [
                ("drift", "Drift score"),
                ("stability", "Stability score"),
                ("novelty", "Novelty rate"),
            ]
            for sub_key, sub_label in per_metric_fields:
                value = per_metric.get(sub_key)
                if value is None:
                    value_str = "---"
                elif isinstance(value, float):
                    value_str = f"{value:.4f}"
                else:
                    value_str = str(value)
                metrics_table.add_row(sub_label, value_str)

            for field_key, field_label in metric_fields_after:
                value = metrics_data.get(field_key)
                if value is None:
                    value_str = "—"
                elif isinstance(value, float):
                    value_str = f"{value:.4f}"
                else:
                    value_str = str(value)
                metrics_table.add_row(field_label, value_str)

            console.print(metrics_table)
        except Exception as exc:
            console.print(
                f"[yellow]Note:[/yellow] Could not load attractor metrics: {exc}"
            )

    console.print("[bold green]V2 experiment completed successfully.[/bold green]")


# ---------------------------------------------------------------------------
# analyze command
# ---------------------------------------------------------------------------


@cli.command()
@click.option(
    "--run-dir",
    default=None,
    type=click.Path(exists=True),
    help="Single run directory containing trajectory.jsonl to analyze",
)
@click.option(
    "--experiment",
    default=None,
    type=str,
    help="Experiment name; analyzes all runs under experiments/{name}/runs/",
)
@click.option(
    "--config",
    "config_path",
    default=None,
    type=click.Path(exists=True),
    help="Config YAML for metric thresholds and weights (uses ExperimentConfig defaults if not provided)",
)
@click.option(
    "--defaults",
    default=None,
    type=click.Path(exists=True),
    help="Defaults YAML (auto-detected if not specified)",
)
def analyze(
    run_dir: str | None,
    experiment: str | None,
    config_path: str | None,
    defaults: str | None,
) -> None:
    """Recompute metrics on existing trajectory data.

    Provide either --run-dir (single run) or --experiment (batch mode).
    All six metrics are always computed together. Writes metrics.json into
    each run directory alongside trajectory.jsonl.
    """
    if run_dir is None and experiment is None:
        console.print(
            "[bold red]Error:[/bold red] Provide either --run-dir or --experiment."
        )
        raise SystemExit(1)

    if run_dir is not None and experiment is not None:
        console.print(
            "[bold red]Error:[/bold red] Provide only one of --run-dir or --experiment, not both."
        )
        raise SystemExit(1)

    # Load config for thresholds/weights (already available from top-level imports)
    if config_path is not None:
        cfg_file = Path(config_path)
        if defaults is not None:
            defaults_path: Path | None = Path(defaults)
        else:
            defaults_path = find_defaults_yaml(cfg_file)
        try:
            cfg = load_config(cfg_file, defaults_path)
        except Exception as exc:
            console.print(f"[bold red]Config load error:[/bold red] {exc}")
            raise SystemExit(1)
    else:
        cfg = ExperimentConfig(
            experiment_name="analyze",
            model="qwen/qwen3-235b-a22b",
            seed=0,
            max_cost_usd=1.0,
        )

    # Collect run directories to process
    if run_dir is not None:
        run_dirs = [Path(run_dir)]
    else:
        # Batch: scan experiments/{experiment}/runs/*/
        project_root = Path.cwd()
        exp_runs_dir = project_root / "experiments" / experiment / "runs"
        if not exp_runs_dir.exists():
            console.print(
                f"[bold red]Error:[/bold red] Experiment runs directory not found: {exp_runs_dir}"
            )
            raise SystemExit(1)
        run_dirs = sorted(
            [d for d in exp_runs_dir.iterdir() if d.is_dir()],
            key=lambda d: d.name,
        )
        if not run_dirs:
            console.print(f"[yellow]No run directories found under {exp_runs_dir}[/yellow]")
            raise SystemExit(0)

    # Lazy import: prevents sentence-transformers from loading on --help
    from attractor.metrics.computer import MetricsComputer
    from attractor.trajectory.schema import ReasoningStep

    computer = MetricsComputer()

    # Build results table
    results_table = Table(
        title="Metric Analysis Results",
        show_header=True,
        header_style="bold cyan",
    )
    results_table.add_column("Run", style="cyan", no_wrap=True)
    results_table.add_column("Steps")
    results_table.add_column("Verdict")
    results_table.add_column("Composite")
    results_table.add_column("Onset")
    results_table.add_column("Oscillation")

    processed = 0
    failed = 0

    with console.status("Analyzing runs...") as status:
        for i, rdir in enumerate(run_dirs, start=1):
            status.update(f"Analyzing run {i}/{len(run_dirs)}: [cyan]{rdir.name}[/cyan]")
            traj_path = rdir / "trajectory.jsonl"

            if not traj_path.exists():
                console.print(
                    f"[yellow]Warning:[/yellow] No trajectory.jsonl in {rdir.name}, skipping."
                )
                failed += 1
                continue

            # Load trajectory steps
            steps: list[ReasoningStep] = []
            with open(traj_path, encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                        steps.append(ReasoningStep.model_validate(data))
                    except Exception as exc:
                        logger.warning(
                            "Skipping malformed JSONL line in %s: %s",
                            traj_path,
                            exc,
                        )

            if not steps:
                console.print(
                    f"[yellow]Warning:[/yellow] No valid steps in {rdir.name}, skipping."
                )
                failed += 1
                continue

            try:
                metrics = computer.compute(steps, cfg)
                metrics_out = rdir / "metrics.json"
                metrics_out.write_text(metrics.model_dump_json(indent=2), encoding="utf-8")

                onset_str = str(metrics.onset_step_index) if metrics.onset_step_index is not None else "—"
                verdict_style = "red" if metrics.verdict == "attractor" else "green"
                results_table.add_row(
                    rdir.name,
                    str(len(metrics.steps)),
                    f"[{verdict_style}]{metrics.verdict}[/{verdict_style}]",
                    f"{metrics.composite_score:.3f}",
                    onset_str,
                    str(metrics.framing_oscillation),
                )
                processed += 1
            except Exception as exc:
                console.print(
                    f"[red]Error analyzing {rdir.name}:[/red] {exc}"
                )
                failed += 1

    console.print(results_table)
    console.print(
        f"\n[bold green]Done:[/bold green] {processed} run(s) analyzed, "
        f"{failed} skipped/failed."
    )


# ---------------------------------------------------------------------------
# sweep command
# ---------------------------------------------------------------------------


@cli.command()
@click.option(
    "--config",
    required=True,
    type=click.Path(exists=True),
    help="Path to sweep YAML config defining grid axes",
)
def sweep(config: str) -> None:
    """Execute a parameter sweep over a grid of experiment configurations."""
    import yaml  # lazy import — avoids import-time overhead
    from pydantic import ValidationError

    from attractor.runner.sweep_config import SweepConfig
    from attractor.runner.sweep_runner import SweepRunner

    config_path = Path(config)

    try:
        raw = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    except Exception as exc:
        console.print(f"[bold red]Error reading sweep config:[/bold red] {exc}")
        sys.exit(1)

    try:
        sweep_cfg = SweepConfig.model_validate(raw)
    except ValidationError as exc:
        console.print(
            "[bold red]Sweep config validation failed — fix all errors before running:[/bold red]"
        )
        for error in exc.errors():
            loc = " -> ".join(str(l) for l in error["loc"]) if error["loc"] else "root"
            console.print(f"  [red]• {loc}:[/red] {error['msg']}")
        sys.exit(1)

    runner = SweepRunner(sweep_cfg, config_path)
    runner.run()


# ---------------------------------------------------------------------------
# export command
# ---------------------------------------------------------------------------


@cli.command()
@click.option(
    "--experiment",
    required=True,
    type=str,
    help="Experiment name; exports from experiments/{name}/runs/",
)
@click.option(
    "--output-dir",
    default=None,
    type=click.Path(),
    help="Output directory for CSV/JSON files (default: exports/{experiment})",
)
def export(experiment: str, output_dir: str | None) -> None:
    """Export experiment runs to CSV and JSON summary files.

    Produces three output files:
      runs_{ts}.csv    — one row per completed run (scalar fields)
      steps_{ts}.csv   — one row per step entry (run_id as foreign key)
      summary_{ts}.json — full run objects with text fields

    Incomplete runs (missing metrics.json) are skipped with a warning.
    """
    from attractor.export.writer import ExportWriter

    project_root = Path.cwd()
    out = Path(output_dir) if output_dir else project_root / "exports" / experiment

    # Validate experiment runs directory exists
    runs_dir = project_root / "experiments" / experiment / "runs"
    if not runs_dir.exists():
        console.print(
            f"[bold red]Error:[/bold red] Experiment runs directory not found: {runs_dir}"
        )
        sys.exit(1)

    writer = ExportWriter(experiment_name=experiment, project_root=project_root)
    result = writer.export(output_dir=out)

    # Warn for each skipped (incomplete) run
    for name in result["skipped_runs"]:
        console.print(
            f"[yellow]Warning:[/yellow] Run {name} missing metrics.json — skipped."
        )

    # Rich summary table
    summary_table = Table(
        title="Export Summary",
        show_header=True,
        header_style="bold cyan",
    )
    summary_table.add_column("Output", style="cyan")
    summary_table.add_column("Path / Count")

    summary_table.add_row("Runs CSV", str(result["runs_csv"]))
    summary_table.add_row("Steps CSV", str(result["steps_csv"]))
    summary_table.add_row("Summary JSON", str(result["summary_json"]))
    summary_table.add_row("Runs exported", str(result["run_count"]))
    summary_table.add_row("Steps exported", str(result["step_count"]))
    summary_table.add_row("Skipped (incomplete)", str(result["skipped"]))

    console.print(summary_table)
    console.print("[bold green]Export complete.[/bold green]")


# ---------------------------------------------------------------------------
# compare command
# ---------------------------------------------------------------------------


@cli.command()
@click.option("--v1-experiment", required=True, type=str,
              help="Name of V1 experiment (experiments/{name}/runs/)")
@click.option("--v2-experiment", required=True, type=str,
              help="Name of V2 experiment (experiments/{name}/runs/)")
@click.option("--threshold", default=0.6, type=float, show_default=True,
              help="Fixed re-scoring threshold applied to composite_score")
def compare(v1_experiment: str, v2_experiment: str, threshold: float) -> None:
    """Compare V1 vs V2 attractor rates with per-condition stratification.

    Re-scores all runs from raw composite_score against a fixed threshold.
    Never uses stored per-run verdict fields to avoid threshold-drift confound.
    """
    from attractor.compare.comparator import VariantComparator

    project_root = Path.cwd()
    VariantComparator(v1_experiment, v2_experiment, threshold, project_root).compare()


# ---------------------------------------------------------------------------
# calibrate command
# ---------------------------------------------------------------------------


@cli.command()
@click.option(
    "--baseline-dir",
    required=True,
    type=click.Path(exists=True),
    help="Directory containing baseline run(s) with metrics.json files",
)
@click.option(
    "--config",
    "config_path",
    default=None,
    type=click.Path(exists=True),
    help="Config YAML to update with computed thresholds (updated in-place)",
)
@click.option(
    "--percentile",
    default=95.0,
    type=float,
    show_default=True,
    help="Percentile for threshold computation",
)
def calibrate(
    baseline_dir: str,
    config_path: str | None,
    percentile: float,
) -> None:
    """Compute percentile-based thresholds from baseline run metrics.

    Scans --baseline-dir recursively for metrics.json files. Computes
    drift threshold at the given percentile and novelty threshold at the
    inverted percentile. Stability and composite thresholds are kept at
    defaults (0.5, 0.6).

    If --config is provided, the computed thresholds are written back to
    the experiment config YAML under the metric_thresholds key.
    """
    # Lazy import: prevents sentence-transformers from loading on --help
    from attractor.metrics.calibrate import calibrate_thresholds

    cfg_path: Path | None = Path(config_path) if config_path else None
    thresholds = calibrate_thresholds(
        baseline_runs_dir=Path(baseline_dir),
        percentile=percentile,
        config_path=cfg_path,
    )

    # Print computed thresholds in a Rich table
    thresh_table = Table(
        title=f"Calibrated Thresholds ({int(percentile)}th percentile)",
        show_header=True,
        header_style="bold cyan",
    )
    thresh_table.add_column("Metric", style="cyan")
    thresh_table.add_column("Threshold")
    thresh_table.add_column("Note")

    notes: dict[str, str] = {
        "drift": f"{int(percentile)}th percentile of baseline drift scores",
        "novelty": f"{int(100.0 - percentile)}th percentile of baseline novelty rates",
        "stability": "Default (binary metric; calibrate against labeled runs)",
        "composite": "Default (calibrate separately against labeled runs)",
    }
    for metric, value in sorted(thresholds.items()):
        thresh_table.add_row(metric, f"{value:.4f}", notes.get(metric, ""))

    console.print(thresh_table)

    if cfg_path is not None:
        console.print(
            f"[bold green]Thresholds written to:[/bold green] {cfg_path}"
        )
    else:
        console.print(
            "[yellow]Tip:[/yellow] Pass --config to update your experiment YAML in-place."
        )
