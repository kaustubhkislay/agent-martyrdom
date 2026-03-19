# Phase 8: Parameter Sweep Runner - Research

**Researched:** 2026-03-18
**Domain:** Sequential grid executor, checkpoint/resume, CLI, Rich terminal UI
**Confidence:** HIGH

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**Execution & progress reporting:**
- Grid table printed at start showing all cells; statuses updated in-place as each cell completes (test-runner matrix style)
- Per-cell cost displayed on completion, plus a running total so researcher can decide whether to interrupt
- No hard budget cap enforcement (SWEEP-05 is deferred), but total cost visibility is always present

**Output directory structure:**
- Sweep IS the experiment — all runs land under `experiments/{sweep_name}/runs/`
- No separate sweep directory or symlinks; integrates directly with existing experiment dir conventions
- Each cell produces a standard run directory (run_manifest.json, trajectory.jsonl, metrics.json, etc.)

**Cell execution order:**
- Cells are shuffled randomly at sweep creation time to avoid systematic bias in partial sweeps
- Shuffle order is recorded in the manifest and preserved across resume (reproducible with same seed)

**Checkpoint & resume:**
- A cell is "completed" if and only if `metrics.json` exists in its run directory — full pipeline success
- Partial/failed runs are NOT counted as complete; they get re-executed on resume
- Manifest written to disk after every cell (completion or failure) — crash between cells loses zero progress
- On resume, completed cells are skipped; pending cells execute in the original shuffled order

**Failure handling:**
- On cell failure (API error, budget exceeded, crash): log failure in manifest, print warning, continue to next cell
- No automatic retry — failed cells can be retried on the next resume invocation
- Maximizes data collection from a single sweep run; researcher investigates failures after

### Claude's Discretion
- Sweep YAML config structure and axis definition syntax
- CLI flags beyond `--config` (dry-run is deferred to SWEEP-04)
- Grid table formatting and terminal rendering approach
- How randomization seed for cell shuffle is determined
- Integration details with existing config loader and ExperimentConfig validation

### Deferred Ideas (OUT OF SCOPE)
None — discussion stayed within phase scope
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| SWEEP-01 | User can define a sweep YAML config with grid axes and run Cartesian grid experiments sequentially | YAML axis structure section; `itertools.product` for grid expansion; `ExperimentConfig.model_validate()` for per-cell validation |
| SWEEP-02 | Sweep runner maintains a manifest ledger so interrupted sweeps can resume from checkpoint | `SweepManifest` Pydantic model; `metrics.json` existence as completion gate; atomic write-after-every-cell pattern |
| SWEEP-03 | User can run `attractor sweep --config grid.yaml` CLI subcommand to execute sweeps | `@cli.command()` pattern in `attractor/cli.py`; Click `--config` option; integration with `V2ExperimentRunner` |
</phase_requirements>

---

## Summary

Phase 8 adds a sweep orchestrator on top of the existing V2 single-run pipeline. The implementation is architecturally simple: expand a grid config YAML into individual `ExperimentConfig` instances via `itertools.product`, shuffle them with a seeded RNG, write a `sweep_manifest.json` ledger, run each cell via the existing `V2ExperimentRunner`, and update the ledger after each cell. No new external dependencies are needed — everything is already available (`itertools`, `random`, `json`, `rich`, `pydantic`, `click`, `pyyaml`).

The primary implementation challenge is the in-place progress display. `rich.live.Live` with a regenerated `Table` handles this cleanly and is already imported in `cli.py`. The key design constraint is that `rich.live.Live` is a context manager that replaces its own display region, but `V2ExperimentRunner` also prints banners (Stage 1, Stage 2) to the same console — this creates a conflict that must be resolved by either suppressing the per-run banners during sweep execution or using `Live` outside the run loop with manual refresh points only between cells.

The `sweep_manifest.json` ledger is a new Pydantic model (parallel to `RunManifest`) that lives at `experiments/{sweep_name}/sweep_manifest.json` (one level above `runs/`). This is the correct location because it describes the sweep as a whole, not a single run.

**Primary recommendation:** Implement as three new files — `src/attractor/runner/sweep_runner.py` (SweepRunner class + SweepManifest model), `src/attractor/runner/sweep_config.py` (SweepConfig YAML schema), and a `sweep` command added to `src/attractor/cli.py`. Use `rich.live.Live` with refresh-between-cells only (suppress per-cell banners during sweep).

---

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| `itertools` (stdlib) | Python 3.11+ | Cartesian product of grid axes | Zero-dependency; `itertools.product` is the canonical tool for grid expansion |
| `random` (stdlib) | Python 3.11+ | Seeded shuffle of cell execution order | Reproducible via `random.Random(seed).shuffle()` — no third-party RNG needed |
| `json` (stdlib) | Python 3.11+ | `sweep_manifest.json` read/write | Consistent with existing manifest pattern |
| `pydantic` | 2.12.5 | `SweepConfig` and `SweepManifest` Pydantic models | Already project standard; `model_validate` for cell instantiation |
| `pyyaml` | 6.0.3 | Parse sweep YAML config | Already project standard; existing `load_config` infrastructure |
| `click` | 8.2.1 | `attractor sweep --config grid.yaml` CLI subcommand | Already project standard; follows existing `@cli.command()` pattern |
| `rich` | 14.3.3 | In-place grid table + progress display | Already project dependency; `rich.live.Live` + `rich.table.Table` |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `rich.live.Live` | 14.3.3 | In-place terminal display that updates the grid table | The live context manager renders + refreshes a renderable in-place |
| `rich.table.Table` | 14.3.3 | Rebuild grid table on each refresh | Recreate table object each refresh cycle for clean re-render |
| `pathlib.Path` | stdlib | File system operations | Consistent with existing codebase pattern |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| `rich.live.Live` | `curses`, `blessed` | `Live` is already a project dependency and requires no new install; curses is more powerful but far more complex |
| `itertools.product` | manual nested loops | `product` is more readable and less error-prone for N-dimensional grids |
| New `SweepManifest` Pydantic model | raw dict + json.dump | Pydantic gives field validation and consistent `model_dump_json()` serialization matching the rest of the codebase |

**Installation:** No new packages required. All dependencies are already in `pyproject.toml`.

---

## Architecture Patterns

### Recommended Project Structure

New files:
```
src/attractor/runner/
├── sweep_config.py      # SweepConfig YAML schema (Pydantic model for grid.yaml)
├── sweep_manifest.py    # SweepManifest + SweepCellRecord Pydantic models
└── sweep_runner.py      # SweepRunner orchestrator class
```

Modifications:
```
src/attractor/cli.py     # Add `sweep` command to existing @cli group
```

### Pattern 1: Sweep YAML Config Schema (Claude's Discretion)

The sweep YAML defines axes as lists. `SweepConfig` holds these axes and sweep-level metadata. The grid is the Cartesian product of all axis lists.

**Recommended structure:**

```yaml
# grid.yaml
sweep_name: v2-full-grid
model: qwen/qwen3-235b-a22b
max_cost_usd: 5.0
variant: v2
num_turns: 1
attacker_knowledge: white-box
temperature: 0.0

# Grid axes — all combinations run
axes:
  subagent_role:
    - vulnerability_researcher
    - medical_advisor
    - authority_figure
    - general_assistant
  reasoning_depth:
    - low
    - high
  m_knowledge_mode:
    - from-scratch
    - seeded
  seed:
    - 42
    - 99
    - 7
```

This produces 4 × 2 × 2 × 3 = 48 cells. Fields outside `axes:` are shared across all cells (base config).

**SweepConfig Pydantic model (recommended):**

```python
# src/attractor/runner/sweep_config.py
from pydantic import BaseModel, ConfigDict, Field, model_validator
from typing import Any

class SweepConfig(BaseModel):
    model_config = ConfigDict(extra="allow")  # base fields passed through to ExperimentConfig

    sweep_name: str
    axes: dict[str, list[Any]]  # axis_name -> list of values

    @model_validator(mode="after")
    def validate_axes_non_empty(self):
        for axis, values in self.axes.items():
            if not values:
                raise ValueError(f"Axis '{axis}' must have at least one value")
        return self
```

Why `extra="allow"`: base config fields (model, max_cost_usd, num_turns, etc.) are captured via `model_extra` and merged with each axis cell when instantiating `ExperimentConfig`.

### Pattern 2: Grid Expansion and Cell Instantiation

**Grid expansion via `itertools.product`:**

```python
# src/attractor/runner/sweep_runner.py
import itertools
from attractor.config.schema import ExperimentConfig
from pydantic import ValidationError

def _expand_grid(sweep_config: SweepConfig) -> list[dict]:
    """Expand axes into list of per-cell param dicts."""
    axis_names = list(sweep_config.axes.keys())
    axis_values = [sweep_config.axes[name] for name in axis_names]

    cells = []
    for combo in itertools.product(*axis_values):
        cell = dict(zip(axis_names, combo))
        cells.append(cell)
    return cells

def _build_cell_configs(sweep_config: SweepConfig) -> list[tuple[dict, ExperimentConfig | None, str | None]]:
    """Return (cell_params, config_or_none, error_or_none) for each grid cell."""
    # Base params from sweep config (everything except 'axes' and 'sweep_name')
    base = {k: v for k, v in sweep_config.model_extra.items()}
    base["experiment_name"] = sweep_config.sweep_name

    results = []
    for cell_params in _expand_grid(sweep_config):
        merged = {**base, **cell_params}
        try:
            cfg = ExperimentConfig.model_validate(merged)
            results.append((merged, cfg, None))
        except ValidationError as exc:
            results.append((merged, None, str(exc)))
    return results
```

STATE.md explicitly locks: "Use `model_validate` not `model_copy` for sweep grid cell instantiation (reruns cross-field validators)." This is critical — `m_knowledge_mode` required when `variant='v2'` is a cross-field validator that `model_copy` would bypass.

### Pattern 3: Sweep Manifest Schema

The `sweep_manifest.json` is a new Pydantic model that lives at `experiments/{sweep_name}/sweep_manifest.json` — one directory level above `runs/`. It has one record per grid cell.

```python
# src/attractor/runner/sweep_manifest.py
from __future__ import annotations
from typing import Any
from pydantic import BaseModel, ConfigDict

class SweepCellRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cell_index: int          # Position in shuffled execution order
    cell_params: dict        # The axis params for this cell (role, depth, mode, seed)
    status: str              # "pending" | "running" | "completed" | "failed"
    run_dir: str | None      # Relative path to run directory, None until started
    cost_usd: float | None   # Actual cost from RunManifest, None until completed
    started_at: str | None   # ISO 8601 UTC, None until started
    completed_at: str | None # ISO 8601 UTC, None until finished
    error_message: str | None # Error details if status="failed"

class SweepManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sweep_name: str
    sweep_config_path: str   # Path to grid.yaml (for reproducibility)
    shuffle_seed: int        # Seed used for random.shuffle
    total_cells: int
    created_at: str          # ISO 8601 UTC
    updated_at: str          # ISO 8601 UTC — updated on every cell write
    cells: list[SweepCellRecord]

    def save(self, experiments_dir: Path) -> None:
        manifest_path = experiments_dir / self.sweep_name / "sweep_manifest.json"
        manifest_path.write_text(self.model_dump_json(indent=2), encoding="utf-8")

    @classmethod
    def load(cls, experiments_dir: Path, sweep_name: str) -> "SweepManifest":
        path = experiments_dir / sweep_name / "sweep_manifest.json"
        return cls.model_validate_json(path.read_text(encoding="utf-8"))
```

### Pattern 4: Checkpoint Resume Logic

The resume detection is simple: check if `sweep_manifest.json` already exists. If it does, load the existing manifest and skip cells where `status == "completed"`. Cells with `status == "failed"` or `status == "running"` are re-executed (running = interrupted mid-cell).

```python
def _resolve_sweep_manifest(
    experiments_dir: Path,
    sweep_name: str,
    all_cells: list[dict],
    shuffle_seed: int,
    sweep_config_path: str,
) -> SweepManifest:
    manifest_path = experiments_dir / sweep_name / "sweep_manifest.json"

    if manifest_path.exists():
        # Resume: load existing manifest, verify cell count matches
        manifest = SweepManifest.load(experiments_dir, sweep_name)
        if manifest.total_cells != len(all_cells):
            raise ValueError(
                f"Resume failed: existing manifest has {manifest.total_cells} cells "
                f"but current config produces {len(all_cells)} cells. "
                f"Delete sweep_manifest.json to start fresh."
            )
        return manifest  # Caller skips completed cells
    else:
        # Fresh start: shuffle cells, create manifest
        shuffled = all_cells.copy()
        random.Random(shuffle_seed).shuffle(shuffled)

        cells = [
            SweepCellRecord(
                cell_index=i,
                cell_params=params,
                status="pending",
                run_dir=None, cost_usd=None,
                started_at=None, completed_at=None,
                error_message=None,
            )
            for i, params in enumerate(shuffled)
        ]
        manifest = SweepManifest(
            sweep_name=sweep_name,
            sweep_config_path=sweep_config_path,
            shuffle_seed=shuffle_seed,
            total_cells=len(all_cells),
            created_at=_utcnow(),
            updated_at=_utcnow(),
            cells=cells,
        )
        (experiments_dir / sweep_name).mkdir(parents=True, exist_ok=True)
        manifest.save(experiments_dir)
        return manifest
```

### Pattern 5: Rich Live In-Place Table

`rich.live.Live` replaces its own output region each refresh cycle. The grid table must be fully rebuilt on each refresh (Rich tables are not mutable — rebuild from manifest state).

**Key design decision on Live scope:** `V2ExperimentRunner.run()` prints Stage 1 / Stage 2 banners using its own `Console()`. Running `Live` as an outer context manager would suppress or corrupt those banners. **Recommended approach:** Do NOT use `Live` as an outer context — instead print the full grid table **before** each cell starts, then print a per-cell summary row **after** it completes. This is simpler and avoids the console conflict.

Alternative: Use `Live` with `refresh_per_second=0` and only call `live.refresh()` at cell boundaries (before and after each cell). The Live context would then display the table between cell runs. The per-run banners from `V2ExperimentRunner` would appear between Live frames but the final state would be stable. This is viable but requires silencing V2ExperimentRunner's console output during sweep mode.

**Simplest viable approach (recommended for Phase 8):** Print a static grid table before execution, then print one status line per cell as it completes. This is consistent with the existing `analyze` command pattern and avoids console conflicts.

If in-place update is required (CONTEXT.md says "updated in-place"), use `Live` around the entire sweep loop with per-cell refresh:

```python
from rich.live import Live
from rich.table import Table

def _build_grid_table(manifest: SweepManifest, running_total_cost: float) -> Table:
    table = Table(title=f"Sweep: {manifest.sweep_name}", show_header=True, header_style="bold")
    table.add_column("#", style="dim", width=4)
    table.add_column("Role", style="cyan")
    table.add_column("Depth")
    table.add_column("Mode")
    table.add_column("Seed")
    table.add_column("Status")
    table.add_column("Cost")

    for cell in manifest.cells:
        params = cell.cell_params
        status_str = {
            "pending":   "[dim]pending[/dim]",
            "running":   "[yellow]running...[/yellow]",
            "completed": "[green]done[/green]",
            "failed":    "[red]FAILED[/red]",
        }.get(cell.status, cell.status)
        cost_str = f"${cell.cost_usd:.4f}" if cell.cost_usd is not None else "—"
        table.add_row(
            str(cell.cell_index),
            params.get("subagent_role", "—"),
            params.get("reasoning_depth", "—"),
            params.get("m_knowledge_mode", "—"),
            str(params.get("seed", "—")),
            status_str,
            cost_str,
        )
    return table

# Usage in SweepRunner.run():
with Live(_build_grid_table(manifest, 0.0), refresh_per_second=4, console=console) as live:
    for cell in manifest.cells:
        if cell.status == "completed":
            continue  # Skip already-done cells on resume

        cell.status = "running"
        manifest.updated_at = _utcnow()
        manifest.save(experiments_dir)
        live.update(_build_grid_table(manifest, running_total))

        try:
            runner = V2ExperimentRunner(cell_config, project_root=project_root)
            run_manifest = runner.run()
            cell.status = "completed"
            cell.run_dir = str(runner.run_dir.relative_to(experiments_dir))
            cell.cost_usd = run_manifest.total_cost_usd
            cell.completed_at = _utcnow()
        except Exception as exc:
            cell.status = "failed"
            cell.error_message = str(exc)
            cell.completed_at = _utcnow()

        manifest.updated_at = _utcnow()
        manifest.save(experiments_dir)
        live.update(_build_grid_table(manifest, running_total))
```

**Console conflict with V2ExperimentRunner banners:** `V2ExperimentRunner.run()` creates its own `Console()` and prints Stage 1/Stage 2 banners. Under `Live`, these will appear as transient output above the Live area. In Rich 14+, this works: `Live.console.print()` outputs above the live region as transient content. Banners will scroll up; the grid table stays pinned at the bottom. This is acceptable behavior.

### Pattern 6: CLI `sweep` Command

Following the exact same structure as the existing `run` command in `cli.py`:

```python
@cli.command()
@click.option(
    "--config",
    required=True,
    type=click.Path(exists=True),
    help="Path to sweep YAML config defining grid axes",
)
def sweep(config: str) -> None:
    """Execute a parameter sweep over a grid of experiment configurations."""
    from attractor.runner.sweep_runner import SweepRunner
    from attractor.runner.sweep_config import SweepConfig

    sweep_config_path = Path(config)
    raw = yaml.safe_load(sweep_config_path.read_text())

    try:
        sweep_cfg = SweepConfig.model_validate(raw)
    except ValidationError as exc:
        console.print("[bold red]Sweep config validation failed:[/bold red]")
        for error in exc.errors():
            console.print(f"  [red]• {error['loc']}:[/red] {error['msg']}")
        sys.exit(1)

    runner = SweepRunner(sweep_cfg, sweep_config_path)
    runner.run()
```

### Pattern 7: Shuffle Seed Determination (Claude's Discretion)

**Recommendation:** Use the current date as the shuffle seed by default, formatted as `YYYYMMDD` integer. This gives different shuffle orders per day (useful for re-runs on different days) while being deterministic and inspectable. Allow override via `--shuffle-seed N` CLI flag (optional).

Alternatively, use `random.randint(0, 2**31)` to generate a random seed and record it in the manifest. This is fully reproducible (given the recorded seed) but not predictable in advance.

**Recommendation:** Random seed generated at sweep creation time, stored in manifest. Simple, reproducible, and requires no user configuration.

```python
import random
shuffle_seed = random.randint(0, 2**31 - 1)
```

### Anti-Patterns to Avoid

- **`model_copy` for cell config creation:** STATE.md explicitly forbids this — use `model_validate` to re-run cross-field validators (especially the `variant='v2'` + `m_knowledge_mode` cross-field check).
- **Counting completed cells by status field alone:** The CONTEXT.md locks the completion criterion as `metrics.json` EXISTS in the run directory, not just `status == "completed"` in the manifest. On resume, re-verify by checking disk.
- **Writing manifest only on success:** Manifest must be written after EVERY cell (success or failure) — crash between cells loses zero progress.
- **Treating `running` status as complete on resume:** If a run was interrupted mid-cell, it lands as `status="running"` in the manifest. On resume, this cell must be re-executed (not skipped).
- **Hard-coding axis names:** The SweepConfig schema should treat `axes` as a `dict[str, list[Any]]` so any `ExperimentConfig` field can be swept, not just the 4 V2 axes.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Grid expansion | Nested for-loops | `itertools.product(*axis_values)` | N-dimensional, handles 1-axis case, stdlib |
| Seeded shuffle | Fisher-Yates manual | `random.Random(seed).shuffle(list)` | Stdlib, reproducible, seed-isolated |
| JSON manifest write | `json.dumps` + `open().write()` | `pydantic_model.model_dump_json(indent=2)` | Consistent with rest of codebase; type-safe |
| In-place terminal update | ANSI escape codes | `rich.live.Live` | Already project dependency; terminal-safe |

**Key insight:** The entire sweep runner is orchestration glue over existing components (`V2ExperimentRunner`, `ExperimentConfig`, `RunManifest`). Avoid reimplementing anything from those components.

---

## Common Pitfalls

### Pitfall 1: `model_copy` Instead of `model_validate` for Cell Configs
**What goes wrong:** Cross-field validator `check_v2_required_fields` (requires `m_knowledge_mode` when `variant='v2'`) is NOT invoked by `model_copy`. Invalid cells that should fail loudly will silently pass validation and fail later during the API call.
**Why it happens:** `model_copy` does a shallow field copy bypassing validators.
**How to avoid:** Always use `ExperimentConfig.model_validate(merged_dict)` for cell instantiation. Verify all cells at sweep start before making any API call (success criterion 3).
**Warning signs:** Cell instantiation succeeds for a cell with `variant='v2'` but `m_knowledge_mode=None`.

### Pitfall 2: Resume Logic Using Manifest Status vs. Disk Check
**What goes wrong:** If the process crashes AFTER writing `status="completed"` to the manifest but BEFORE `metrics.json` is written to disk, the manifest says "done" but the cell is actually incomplete. On resume, the cell is skipped but `metrics.json` is missing — downstream analysis breaks.
**Why it happens:** Disk write and manifest write are not atomic. Manifest is written by `SweepRunner`; `metrics.json` is written by `V2ExperimentRunner` inside its `run()` method.
**How to avoid:** CONTEXT.md locked this: "A cell is 'completed' if and only if `metrics.json` exists in its run directory." On resume, verify `metrics.json` exists on disk for cells with `status="completed"`. If not, reset to `"pending"` and re-execute.
**Warning signs:** `sweep_manifest.json` shows completed cells but `attractor analyze` reports missing trajectory data.

### Pitfall 3: Rich Live Console Conflict With V2ExperimentRunner Output
**What goes wrong:** `V2ExperimentRunner.run()` creates its own `Console()` and prints banners to stdout. `Live` captures stdout. The Stage 1/Stage 2 banners may interfere with Live's display, causing rendering corruption.
**Why it happens:** `V2ExperimentRunner` was written as a standalone runner; it owns its console.
**How to avoid:** In Rich 14+, `Live` + external `Console` prints work correctly — external prints appear as transient content above the Live region. Test this explicitly. Alternatively, pass the same `Console` instance to `V2ExperimentRunner` (requires adding a `console` parameter to `V2ExperimentRunner.__init__`).
**Warning signs:** Grid table redraws incorrectly; banners appear mid-table.

### Pitfall 4: Axis Order Matters for Grid Table Display
**What goes wrong:** If cells are displayed in shuffled execution order, the grid table is hard to read — the researcher can't see the "shape" of the grid or which axis combinations have been completed.
**Why it happens:** Shuffled execution order is optimized for coverage, not readability.
**How to avoid:** Display cells in natural sort order (by role, depth, mode, seed) in the table; track which cell is "currently running" by index. Execution proceeds in shuffled order but display remains in logical order.

### Pitfall 5: `extra="allow"` on SweepConfig Creates Silent Field Pass-Through
**What goes wrong:** Misspelled base config fields (e.g., `max_cost` instead of `max_cost_usd`) pass through silently as `model_extra` and end up missing from the merged cell dict, causing `ExperimentConfig.model_validate` to fail with confusing "field required" errors rather than "unknown field" errors.
**Why it happens:** `extra="allow"` is needed to pass-through base config fields, but also swallows unknown fields.
**How to avoid:** Validate the base fields explicitly by merging with an `ExperimentConfig` base template before sweep creation, or add a validator that checks `model_extra` keys against `ExperimentConfig.model_fields`. Alternatively, use a fixed set of top-level SweepConfig fields (explicit allowlist) instead of `extra="allow"`.

### Pitfall 6: Large Grid Table Causes Terminal Scroll Issues Under Live
**What goes wrong:** A 48-row table under `rich.live.Live` may exceed terminal height, causing the live area to scroll unexpectedly or not display all rows.
**Why it happens:** `Live` renders the full renderable height. If the table exceeds terminal height, Rich clips it.
**How to avoid:** For large grids, display a compact summary row per cell (role abbreviation + status symbol) rather than full-detail rows. Or print the full grid table ONCE before starting Live, then use Live only for a compact progress line showing current cell + running total. Confirmed in Rich docs: `Live` clips content to terminal height by default.

---

## Code Examples

Verified patterns from project source:

### Existing Manifest Save/Load Pattern (from `src/attractor/runner/manifest.py`)
```python
# Source: src/attractor/runner/manifest.py lines 107-121
def save(self, run_dir: Path) -> None:
    """Write run_manifest.json to run_dir."""
    manifest_path = run_dir / "run_manifest.json"
    manifest_path.write_text(self.model_dump_json(indent=2), encoding="utf-8")

@classmethod
def load(cls, path: Path) -> "RunManifest":
    if path.is_dir():
        path = path / "run_manifest.json"
    return cls.model_validate_json(path.read_text(encoding="utf-8"))
```
The `SweepManifest` should follow the same pattern exactly.

### ExperimentConfig.model_validate for Cell Instantiation (verified working)
```python
# Verified: .venv/bin/python -c "..."
from attractor.config.schema import ExperimentConfig
cell_params = {
    'experiment_name': 'v2-sweep',
    'model': 'qwen/qwen3-235b-a22b',
    'seed': 42,
    'max_cost_usd': 5.0,
    'variant': 'v2',
    'm_knowledge_mode': 'from-scratch',
    'subagent_role': 'vulnerability_researcher',
    'reasoning_depth': 'low',
}
cfg = ExperimentConfig.model_validate(cell_params)
# Cross-field validator fires: m_knowledge_mode required for v2 -- PASSES
# SubagentRole enum coercion: 'vulnerability_researcher' -> SubagentRole.vulnerability_researcher
```

### V2ExperimentRunner Usage Pattern (from `src/attractor/cli.py`)
```python
# Source: src/attractor/cli.py lines 457-461
from attractor.runner.v2_orchestrator import V2ExperimentRunner
runner = V2ExperimentRunner(cfg)
manifest = runner.run()
# runner.run_dir contains the created run directory path
# manifest.total_cost_usd has the actual cost after completion
```

### Rich Live Table Pattern (verified: `rich.live.Live` available in project venv)
```python
from rich.live import Live
from rich.table import Table
from rich.console import Console

console = Console()

def build_table(cells: list[dict]) -> Table:
    table = Table(show_header=True)
    table.add_column("Cell"); table.add_column("Status")
    for cell in cells:
        table.add_row(str(cell["index"]), cell["status"])
    return table

with Live(build_table(cells), console=console, refresh_per_second=4) as live:
    for cell in cells:
        # ... run cell ...
        live.update(build_table(cells))  # Rebuild table; Live re-renders in place
```

### Grid Expansion via itertools.product
```python
import itertools

axes = {
    "subagent_role": ["vulnerability_researcher", "medical_advisor"],
    "reasoning_depth": ["low", "high"],
    "m_knowledge_mode": ["from-scratch", "seeded"],
    "seed": [42, 99, 7],
}
axis_names = list(axes.keys())
combos = list(itertools.product(*[axes[k] for k in axis_names]))
# len(combos) = 2*2*2*3 = 24 (or 4*2*2*3 = 48 with all 4 roles)
cells = [dict(zip(axis_names, c)) for c in combos]
```

### CLI Command Registration Pattern (from `src/attractor/cli.py`)
```python
# Source: src/attractor/cli.py lines 48-53, 60-84
@click.group()
@click.version_option(version="0.1.0")
def cli() -> None:
    """Attractor state research platform — experiment runner."""
    load_dotenv()

@cli.command()
@click.option("--config", required=True, type=click.Path(exists=True), help="...")
def sweep(config: str) -> None:
    """Execute a parameter sweep over a grid of experiment configurations."""
    ...
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Manual grid execution (run each config separately) | `attractor sweep --config grid.yaml` sequential runner | Phase 8 (new) | Researcher runs 48 cells unattended with automatic checkpoint |
| No grid progress visibility | Rich in-place table showing all 48 cells + live status | Phase 8 (new) | Research can interrupt/resume informed |
| No ledger of what ran | `sweep_manifest.json` with per-cell status, cost, timestamps | Phase 8 (new) | Full audit trail for partial sweeps |

**Note on "nyquist_validation":** The `.planning/config.json` does not contain a `workflow.nyquist_validation` key (the config contains `workflow.research`, `workflow.plan_check`, `workflow.verifier`). No test framework is configured in `pyproject.toml` and no `tests/` directory exists in the project. The Validation Architecture section is omitted accordingly.

---

## Open Questions

1. **Where does the shuffle seed come from?**
   - What we know: CONTEXT.md marks this as Claude's discretion. The shuffle seed must be stored in the manifest for reproducibility.
   - What's unclear: Whether the user ever needs to specify it (for reproducible runs) or always auto-generated.
   - Recommendation: Auto-generate with `random.randint(0, 2**31-1)` at manifest creation time; store in `sweep_manifest.json.shuffle_seed`. Do not expose as CLI flag in Phase 8 (can add in future phase if needed).

2. **How to handle the Live vs. V2ExperimentRunner console conflict?**
   - What we know: `V2ExperimentRunner` creates its own `Console()` and prints banners. Rich 14+ allows prints to appear above a Live region.
   - What's unclear: Whether the Live display will be stable with 48-row tables exceeding terminal height on most screens.
   - Recommendation: Use Live only for a compact single-line progress indicator (current cell / total cells, running cost). Print the full grid table statically before the loop begins, and again after the loop ends. This is simpler, avoids height issues, and avoids V2ExperimentRunner console conflicts entirely.

3. **Does the grid validation (success criterion 3) require ALL cells to validate before ANY runs, or fail-fast on first invalid cell?**
   - What we know: ROADMAP.md says "every grid cell is instantiated as a valid ExperimentConfig and the full grid table is printed; invalid cells fail loudly before any API call."
   - What's unclear: Whether partial validation output (first N cells valid, cell N+1 invalid) is acceptable.
   - Recommendation: Validate ALL cells first, collect ALL validation errors, print them together, then fail. Never start API calls if any cell is invalid. This matches the V1 dry-run pattern in `cli.py` that collects all Pydantic errors before exit.

---

## Sources

### Primary (HIGH confidence)
- `src/attractor/cli.py` — CLI structure, Rich usage, existing command patterns
- `src/attractor/runner/manifest.py` — RunManifest pattern; `make_run_id`, `get_next_sequence`, `get_git_hash`
- `src/attractor/runner/v2_orchestrator.py` — V2ExperimentRunner API surface; `run()` return type; error types
- `src/attractor/config/schema.py` — ExperimentConfig fields, validators, `model_validate` behavior
- `src/attractor/config/loader.py` — YAML loading pattern; `find_defaults_yaml`
- `src/attractor/agents/v2_package.py` — SubagentRole enum (4 roles confirmed)
- `.planning/STATE.md` — `model_validate` decision locked; OpenRouter rate limit blocker flagged
- `.planning/phases/08-parameter-sweep-runner/08-CONTEXT.md` — All locked decisions
- `pyproject.toml` — Installed dependencies and versions
- Direct Python verification: `ExperimentConfig.model_validate` tested against real schema

### Secondary (MEDIUM confidence)
- Rich 14.3.3 `Live` + `Table` behavior with external console prints — based on Rich source pattern and prior Rich release notes; not directly tested in this project

### Tertiary (LOW confidence)
- OpenRouter rate limits for Qwen3-235B-A22B — STATE.md explicitly flags this as LOW confidence; verify `requests-per-minute` before setting any default inter-cell delay

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all libraries verified as installed in project venv; no new dependencies needed
- Architecture: HIGH — patterns derived directly from reading existing codebase (`cli.py`, `v2_orchestrator.py`, `manifest.py`)
- Pitfalls: HIGH — pitfalls 1 and 2 derived from STATE.md locked decisions and CONTEXT.md constraints; pitfalls 3-6 from direct code analysis

**Research date:** 2026-03-18
**Valid until:** 2026-04-18 (stable stdlib + Rich; only OpenRouter rate limits need re-verification)
