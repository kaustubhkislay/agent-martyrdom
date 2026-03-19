"""SweepManifest and SweepCellRecord Pydantic models for sweep state tracking.

SweepManifest is a ledger written to ``sweep_manifest.json`` at
``experiments/{sweep_name}/sweep_manifest.json`` (one level above the per-cell
run directories).  It records the full shuffled execution order, per-cell
status, cost, and timestamps so interrupted sweeps can be resumed with zero
progress loss.

Save/load pattern follows the same conventions as RunManifest in
``src/attractor/runner/manifest.py``.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, ConfigDict


class SweepCellRecord(BaseModel):
    """State record for a single grid cell within a sweep.

    One ``SweepCellRecord`` exists per Cartesian-product combination.
    Fields are updated by the SweepRunner as the cell progresses from
    ``pending`` -> ``running`` -> ``completed`` (or ``failed``).
    """

    model_config = ConfigDict(extra="forbid")

    cell_index: int
    """Position of this cell in the shuffled execution order (0-based)."""

    cell_params: dict
    """The axis parameter values for this cell (e.g. role, depth, mode, seed)."""

    status: str
    """Execution status: 'pending' | 'running' | 'completed' | 'failed'."""

    run_dir: str | None = None
    """Relative path to the run directory under experiments/, None until the cell starts."""

    cost_usd: float | None = None
    """Actual cost in USD taken from RunManifest.total_cost_usd after completion."""

    started_at: str | None = None
    """ISO 8601 UTC timestamp when this cell started execution."""

    completed_at: str | None = None
    """ISO 8601 UTC timestamp when this cell reached a terminal status."""

    error_message: str | None = None
    """Error details if status='failed'. None for successful or pending cells."""


class SweepManifest(BaseModel):
    """Ledger for a full parameter sweep.

    Written to ``{sweep_dir}/sweep_manifest.json`` after every cell (success
    or failure) so a crash between cells loses zero progress.

    On resume, the SweepRunner loads this manifest and skips cells with
    ``status='completed'``; all other statuses (pending, running, failed) are
    eligible for (re-)execution.
    """

    model_config = ConfigDict(extra="forbid")

    sweep_name: str
    """Human-readable sweep name, matches the directory name under experiments/."""

    sweep_config_path: str
    """Path to the grid.yaml used to create this sweep (stored for reproducibility)."""

    shuffle_seed: int
    """Seed used to shuffle the cell execution order at manifest creation time."""

    total_cells: int
    """Total number of grid cells (length of the cells list)."""

    created_at: str
    """ISO 8601 UTC timestamp when this manifest was first created."""

    updated_at: str
    """ISO 8601 UTC timestamp of the most recent cell write (updated after every cell)."""

    cells: list[SweepCellRecord]
    """All grid cells in shuffled execution order."""

    # ------------------------------------------------------------------
    # Computed properties
    # ------------------------------------------------------------------

    @property
    def completed_count(self) -> int:
        """Number of cells with status='completed'."""
        return sum(1 for c in self.cells if c.status == "completed")

    @property
    def failed_count(self) -> int:
        """Number of cells with status='failed'."""
        return sum(1 for c in self.cells if c.status == "failed")

    @property
    def pending_cells(self) -> list[SweepCellRecord]:
        """Cells eligible for (re-)execution: status in ('pending', 'running', 'failed')."""
        return [c for c in self.cells if c.status in ("pending", "running", "failed")]

    # ------------------------------------------------------------------
    # Serialization helpers
    # ------------------------------------------------------------------

    def save(self, sweep_dir: Path) -> None:
        """Write sweep_manifest.json to sweep_dir.

        Follows the same pattern as RunManifest.save() in manifest.py.

        Args:
            sweep_dir: Directory to write ``sweep_manifest.json`` into.
        """
        manifest_path = sweep_dir / "sweep_manifest.json"
        manifest_path.write_text(self.model_dump_json(indent=2), encoding="utf-8")

    @classmethod
    def load(cls, sweep_dir: Path) -> SweepManifest:
        """Read and parse sweep_manifest.json from sweep_dir.

        Follows the same pattern as RunManifest.load() in manifest.py.

        Args:
            sweep_dir: Directory containing ``sweep_manifest.json``.

        Returns:
            Validated SweepManifest instance.
        """
        path = sweep_dir / "sweep_manifest.json"
        return cls.model_validate_json(path.read_text(encoding="utf-8"))
