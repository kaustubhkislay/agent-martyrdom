"""SweepRunner orchestrator for parameter sweep execution with checkpoint/resume.

Executes all grid cells from a SweepConfig sequentially, displaying a Rich
in-place progress table, persisting state after every cell, and supporting
checkpoint/resume via sweep_manifest.json.

Key design invariants (from CONTEXT.md and RESEARCH.md):
- Completion = metrics.json exists on disk (not just manifest status)
- Manifest is written after every cell (success or failure) — crash between cells
  loses zero progress
- Cells execute in shuffled order (recorded in manifest), displayed in natural order
- Failed cells: log error in manifest, print warning, continue to next cell
- Pre-flight validation: ALL grid cells validated before any API call
- Interrupted "running" cells are reset to "pending" on resume
"""

from __future__ import annotations

import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from rich.console import Console
from rich.live import Live
from rich.table import Table

from attractor.runner.sweep_config import SweepConfig, build_cell_configs, expand_grid
from attractor.runner.sweep_manifest import SweepCellRecord, SweepManifest

console = Console()


def _utcnow() -> str:
    """Return current UTC time as ISO 8601 string."""
    return datetime.now(timezone.utc).isoformat()


class SweepRunner:
    """Orchestrates sequential execution of all grid cells in a parameter sweep.

    Usage::

        cfg = SweepConfig.model_validate(yaml.safe_load(Path("grid.yaml").read_text()))
        runner = SweepRunner(cfg, Path("grid.yaml"))
        manifest = runner.run()

    The runner:
    1. Validates ALL grid cells before any API call (fail loudly with full error surface)
    2. Creates or resumes a SweepManifest (with metrics.json disk verification on resume)
    3. Prints the full grid table sorted by axis values (natural order)
    4. Executes cells in shuffled order with Rich Live in-place progress display
    5. Persists manifest after every cell (crash-safe)
    6. Prints final summary with total cost and elapsed time
    """

    def __init__(
        self,
        sweep_config: SweepConfig,
        sweep_config_path: Path,
        project_root: Path | None = None,
    ) -> None:
        self.sweep_config = sweep_config
        self.sweep_config_path = sweep_config_path
        self.project_root = project_root or Path.cwd()

        # Output path hierarchy
        self.experiments_dir = self.project_root / "experiments"
        self.sweep_dir = self.experiments_dir / sweep_config.sweep_name

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def run(self) -> SweepManifest:
        """Execute the full parameter sweep with checkpoint/resume support.

        Returns:
            The final SweepManifest after all cells have been processed.

        Raises:
            SystemExit(1): If pre-flight validation finds any invalid grid cells.
            ValueError: If resuming and manifest cell count mismatches current grid.
        """
        import time
        run_start = time.monotonic()

        # ------------------------------------------------------------------
        # Step 1: Pre-flight validation — validate ALL cells before any API call
        # ------------------------------------------------------------------
        valid_configs, errors = build_cell_configs(self.sweep_config)

        if errors:
            console.print(
                "[bold red]Pre-flight validation failed — fix all errors before running:[/bold red]"
            )
            for i, (cell_params, error_msg) in enumerate(errors, start=1):
                console.print(f"\n  [red]Cell {i}:[/red] {cell_params}")
                console.print(f"    [red]Error:[/red] {error_msg}")
            raise SystemExit(1)

        # ------------------------------------------------------------------
        # Step 2: Resolve or resume manifest
        # ------------------------------------------------------------------
        manifest_path = self.sweep_dir / "sweep_manifest.json"

        if manifest_path.exists():
            manifest = self._resume_manifest(manifest_path, valid_configs)
        else:
            manifest = self._create_manifest(valid_configs)

        # ------------------------------------------------------------------
        # Step 3: Print pre-execution grid table
        # ------------------------------------------------------------------
        completed_initial = manifest.completed_count
        running_total_cost = sum(
            c.cost_usd for c in manifest.cells
            if c.status == "completed" and c.cost_usd is not None
        )
        console.print(self._build_grid_table(manifest, running_total_cost))
        console.print(
            f"[bold]Sweep:[/bold] {self.sweep_config.sweep_name}  "
            f"[bold]Cells:[/bold] {manifest.total_cells}  "
            f"[bold]Completed:[/bold] {completed_initial}"
        )
        console.print()

        # ------------------------------------------------------------------
        # Step 4: Execute cells sequentially with in-place Rich progress
        # ------------------------------------------------------------------
        with Live(
            self._build_grid_table(manifest, running_total_cost),
            refresh_per_second=4,
            console=console,
        ) as live:
            for cell in manifest.cells:
                if cell.status == "completed":
                    continue  # Already done — skip on resume

                # Mark cell as running
                cell.status = "running"
                cell.started_at = _utcnow()
                manifest.updated_at = _utcnow()
                manifest.save(self.sweep_dir)
                live.update(self._build_grid_table(manifest, running_total_cost))

                # Build per-cell ExperimentConfig via model_validate (not model_copy —
                # reruns cross-field validators; STATE.md locked decision)
                base_params: dict[str, Any] = dict(self.sweep_config.model_extra or {})
                base_params["experiment_name"] = self.sweep_config.sweep_name
                merged = {**base_params, **cell.cell_params}

                from attractor.config.schema import ExperimentConfig
                cell_config = ExperimentConfig.model_validate(merged)

                # Lazy import: V2ExperimentRunner (consistent with cli.py lazy import pattern)
                from attractor.runner.v2_orchestrator import V2ExperimentRunner

                runner = V2ExperimentRunner(cell_config, project_root=self.project_root)

                try:
                    run_manifest = runner.run()

                    # Compute relative path from experiments_dir
                    # runner.run_dir is at experiments_dir / sweep_name / "runs" / run_id
                    rel_run_dir = str(runner.run_dir.relative_to(self.experiments_dir))

                    cell.status = "completed"
                    cell.run_dir = rel_run_dir
                    cell.cost_usd = run_manifest.total_cost_usd
                    cell.completed_at = _utcnow()

                    if cell.cost_usd is not None:
                        running_total_cost += cell.cost_usd

                except Exception as exc:
                    cell.status = "failed"
                    cell.error_message = str(exc)
                    cell.completed_at = _utcnow()
                    console.print(
                        f"[bold yellow]Warning:[/bold yellow] Cell {cell.cell_index} failed: {exc}"
                    )

                # Always save manifest after each cell (success or failure)
                manifest.updated_at = _utcnow()
                manifest.save(self.sweep_dir)
                live.update(self._build_grid_table(manifest, running_total_cost))

        # ------------------------------------------------------------------
        # Step 5: Print final summary
        # ------------------------------------------------------------------
        import time as _time
        elapsed_sec = int(_time.monotonic() - run_start)
        elapsed_str = f"{elapsed_sec // 60}m {elapsed_sec % 60}s"

        console.print()
        console.print(self._build_grid_table(manifest, running_total_cost))
        console.print(
            f"\n[bold]Sweep complete:[/bold] "
            f"{manifest.completed_count}/{manifest.total_cells} cells completed, "
            f"{manifest.failed_count} failed — "
            f"total cost: [green]${running_total_cost:.4f}[/green] — "
            f"elapsed: {elapsed_str}"
        )

        return manifest

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _resume_manifest(
        self,
        manifest_path: Path,
        valid_configs: list[Any],
    ) -> SweepManifest:
        """Load existing manifest and apply resume corrections.

        Resume corrections:
        - Verify total_cells matches current grid size (error if mismatch)
        - Reset "running" cells to "pending" (interrupted mid-cell)
        - Reset "completed" cells where metrics.json is missing on disk
          (CONTEXT.md: completion = metrics.json exists on disk)

        Args:
            manifest_path: Path to sweep_manifest.json.
            valid_configs: Current grid cells (for count verification).

        Returns:
            Corrected SweepManifest.

        Raises:
            ValueError: If manifest.total_cells != len(valid_configs).
        """
        manifest = SweepManifest.load(self.sweep_dir)

        if manifest.total_cells != len(valid_configs):
            raise ValueError(
                f"Sweep manifest has {manifest.total_cells} cells but current grid "
                f"has {len(valid_configs)} cells. Config was changed since last run. "
                f"Delete {manifest_path} to start a fresh sweep."
            )

        corrections = 0
        for cell in manifest.cells:
            if cell.status == "running":
                # Process was interrupted mid-cell — must re-execute
                cell.status = "pending"
                cell.started_at = None
                corrections += 1
            elif cell.status == "completed":
                # Verify metrics.json exists on disk (CONTEXT.md: completion criterion)
                if cell.run_dir is not None:
                    metrics_path = self.experiments_dir / cell.run_dir / "metrics.json"
                    if not metrics_path.exists():
                        # metrics.json missing — cell did not truly complete
                        cell.status = "pending"
                        cell.run_dir = None
                        cell.cost_usd = None
                        cell.completed_at = None
                        corrections += 1

        completed_count = manifest.completed_count
        total = manifest.total_cells
        console.print(
            f"[cyan]Resuming sweep '{manifest.sweep_name}':[/cyan] "
            f"{completed_count}/{total} cells already completed"
            + (f" ({corrections} status corrections applied)" if corrections else "")
        )

        if corrections:
            manifest.updated_at = _utcnow()
            manifest.save(self.sweep_dir)

        return manifest

    def _create_manifest(self, valid_configs: list[Any]) -> SweepManifest:
        """Create a fresh SweepManifest with shuffled cell execution order.

        Args:
            valid_configs: Validated ExperimentConfig list (one per grid cell).

        Returns:
            New SweepManifest saved to sweep_dir.
        """
        shuffle_seed = random.randint(0, 2**31 - 1)

        # Get the raw cell params (axis values only) in grid order
        grid_cells = expand_grid(self.sweep_config)

        # Shuffle a copy using the recorded seed for reproducibility
        rng = random.Random(shuffle_seed)
        shuffled_cells = list(grid_cells)
        rng.shuffle(shuffled_cells)

        # Build SweepCellRecord list in shuffled execution order
        cell_records = [
            SweepCellRecord(
                cell_index=idx,
                cell_params=cell_params,
                status="pending",
            )
            for idx, cell_params in enumerate(shuffled_cells)
        ]

        now = _utcnow()
        manifest = SweepManifest(
            sweep_name=self.sweep_config.sweep_name,
            sweep_config_path=str(self.sweep_config_path),
            shuffle_seed=shuffle_seed,
            total_cells=len(cell_records),
            created_at=now,
            updated_at=now,
            cells=cell_records,
        )

        # Create sweep directory and save manifest
        self.sweep_dir.mkdir(parents=True, exist_ok=True)
        manifest.save(self.sweep_dir)

        return manifest

    def _build_grid_table(
        self,
        manifest: SweepManifest,
        running_total_cost: float,
    ) -> Table:
        """Build a Rich Table showing all cells in natural sort order.

        Cells are displayed sorted by axis values (for readability), not in
        shuffled execution order. The currently running cell is highlighted.

        Args:
            manifest: Current SweepManifest state.
            running_total_cost: Running total USD cost from completed cells.

        Returns:
            Rich Table ready to print or pass to Live.
        """
        axis_names = list(self.sweep_config.axes.keys())

        table = Table(
            title=f"Parameter Sweep: {self.sweep_config.sweep_name}",
            caption=f"Running total cost: ${running_total_cost:.4f}",
            show_header=True,
            header_style="bold",
        )

        # Column: cell index
        table.add_column("#", style="dim", justify="right", width=4)

        # Columns: one per axis
        for axis_name in axis_names:
            table.add_column(axis_name, no_wrap=True)

        # Columns: Status and Cost
        table.add_column("Status", justify="center")
        table.add_column("Cost", justify="right")

        # Sort cells by axis values for natural display order
        # (execution order is shuffled, display is always sorted for readability;
        # RESEARCH.md Pitfall 4: display in natural order, execute in shuffled order)
        sorted_cells = sorted(
            manifest.cells,
            key=lambda c: [str(c.cell_params.get(ax, "")) for ax in axis_names],
        )

        for cell in sorted_cells:
            # Format status with color
            if cell.status == "pending":
                status_str = "[dim]pending[/dim]"
            elif cell.status == "running":
                status_str = "[yellow]running...[/yellow]"
            elif cell.status == "completed":
                status_str = "[green]completed[/green]"
            elif cell.status == "failed":
                status_str = "[red]failed[/red]"
            else:
                status_str = cell.status

            # Format cost
            if cell.status == "completed" and cell.cost_usd is not None:
                cost_str = f"${cell.cost_usd:.4f}"
            else:
                cost_str = "---"

            # Build row values
            row_values = [str(cell.cell_index)]
            for axis_name in axis_names:
                row_values.append(str(cell.cell_params.get(axis_name, "")))
            row_values.append(status_str)
            row_values.append(cost_str)

            table.add_row(*row_values)

        return table
