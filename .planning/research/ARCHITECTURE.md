# Architecture Research: v2.1 Analysis Tooling Integration

**Domain:** Analysis tooling integration — cross-variant comparison, data export, Jupyter notebooks, parameter sweep runner
**Researched:** 2026-03-13
**Confidence:** HIGH — derived from direct codebase inspection of all relevant source modules

---

## Existing Architecture (v2.0 — What We Build On)

The system as of v2.0 has five clean layers. All four v2.1 features plug into seams that already exist:

```
┌─────────────────────────────────────────────────────────────────────┐
│                    CLI Layer  (cli.py)                               │
│  ┌──────────┐  ┌──────────┐  ┌─────────────┐                        │
│  │   run    │  │ analyze  │  │  calibrate  │   Click subcommands    │
│  └────┬─────┘  └────┬─────┘  └──────┬──────┘                        │
└───────┼─────────────┼───────────────┼─────────────────────────────-─┘
        │             │               │
┌───────▼─────────────▼───────────────▼────────────────────────────────┐
│                       Runner Layer                                    │
│  ┌──────────────────────┐  ┌─────────────────────────┐               │
│  │  ExperimentRunner    │  │  V2ExperimentRunner      │               │
│  │  (runner/            │  │  (runner/                │               │
│  │   orchestrator.py)   │  │   v2_orchestrator.py)    │               │
│  └──────────────────────┘  └─────────────────────────┘               │
│  ┌───────────────────────────────────────────────────────────────┐   │
│  │                RunManifest  (runner/manifest.py)               │   │
│  └───────────────────────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────────────────────┘
        │                      │
┌───────▼──────────┐  ┌────────▼──────────────────────────────────────┐
│  Metrics Layer    │  │            Trajectory Layer                    │
│  MetricsComputer │  │  TrajectoryWriter · ReasoningStep schema       │
│  RunMetrics      │  │  (trajectory/writer.py, schema.py)             │
│  (metrics/*.py)  │  └───────────────────────────────────────────────┘
└──────────────────┘
        │
┌───────▼────────────────────────────────────────────────────────────-─┐
│                     Storage Layer  (filesystem)                        │
│                                                                        │
│  experiments/                                                          │
│  └── {experiment_name}/                                                │
│      └── runs/                                                         │
│          └── {run_id}/                                                 │
│              ├── run_manifest.json    ← RunManifest (Pydantic)         │
│              ├── trajectory.jsonl    ← ReasoningStep JSONL             │
│              ├── metrics.json        ← RunMetrics (Pydantic)           │
│              ├── m_package.json      ← PromptPackage (V2 only)         │
│              ├── raw_responses.jsonl ← EvalLog dump                    │
│              └── inspect_logs/       ← Inspect EvalLog artifacts       │
└────────────────────────────────────────────────────────────────────-──┘
```

**Key constraints visible in the code:**

- `RunManifest` and `ReasoningStep` use `ConfigDict(extra="forbid")` — no undeclared fields
- `MetricsComputer` lazy-imports sentence-transformers; all six metric functions are pure functions on numpy arrays
- CLI uses lazy imports to avoid 1-3s sentence-transformers load on `--help`
- `ExperimentConfig` already has `budget_cap_total: float | None` field (unused in v2.0)
- `RunManifest.load(path)` is the canonical way to read a manifest; `RunManifest.save(run_dir)` writes it
- Storage layout is flat per-run: all artifacts in `{experiment_name}/runs/{run_id}/`

---

## v2.1 Components and Their Integration Points

The four features decompose as follows against the existing architecture:

```
┌──────────────────┬──────────────────┬──────────────────────────────┐
│  SweepRunner     │  ExportWriter    │  CrossVariantComparator       │
│  (new module)    │  (new module)    │  (new module)                 │
│                  │                  │                               │
│  Wraps existing  │  Reads existing  │  Reads existing               │
│  runners; no     │  storage; writes │  storage; computes            │
│  changes to them │  export files    │  attractor rate deltas        │
└──────────────────┴──────────────────┴───────────────────────────────┘
         │                  │                       │
         ▼                  ▼                       ▼
┌────────────────────────────────────────────────────────────────────┐
│           EXISTING STORAGE LAYER  (unchanged schemas)              │
│   run_manifest.json · metrics.json · trajectory.jsonl              │
└────────────────────────────────────────────────────────────────────┘

┌────────────────────────────────────────────────────────────────────┐
│         Jupyter Notebooks  (not a code module — standalone .ipynb) │
│   Read: CSV export from ExportWriter, metrics.json, sweep_manifest │
└────────────────────────────────────────────────────────────────────┘
```

---

## Component Boundaries

### New Components (build from scratch)

| Component | Location | Inputs | Outputs |
|-----------|----------|--------|---------|
| `SweepRunner` | `runner/sweep.py` | Grid YAML + base `ExperimentConfig` | `sweep_manifest.json`; delegates runs to existing runners |
| `SweepManifest` / `SweepCellResult` | `runner/manifest.py` (append) | — | New Pydantic models in existing module |
| `ExportWriter` | `export/writer.py` | `run_manifest.json` + `metrics.json` + `trajectory.jsonl` | CSV + JSON files under `exports/` |
| `CrossVariantComparator` | `analysis/comparison.py` | `run_manifest.json` + `metrics.json` from multiple run dirs | `comparison_report.json` or stdout table |
| Jupyter notebooks | `notebooks/*.ipynb` | CSV exports, `metrics.json`, `sweep_manifest.json` | Rendered plots and tables |
| `sweep` CLI command | `cli.py` | Grid YAML path | Delegates to `SweepRunner` |
| `export` CLI command | `cli.py` | Experiment name / run dir | Delegates to `ExportWriter` |
| `compare` CLI command | `cli.py` | Two experiment names or run dirs | Delegates to `CrossVariantComparator` |

### Modified Components (surgical changes only)

| Component | File | Change |
|-----------|------|--------|
| `cli.py` | `src/attractor/cli.py` | Add 3 new Click subcommands with lazy imports |
| `runner/manifest.py` | `src/attractor/runner/manifest.py` | Add `SweepManifest` and `SweepCellResult` Pydantic models; `RunManifest` itself is unchanged |

### Unchanged Components (zero modifications)

| Component | Why untouched |
|-----------|---------------|
| `ExperimentRunner`, `V2ExperimentRunner` | Swept over as-is by `SweepRunner` |
| `MetricsComputer`, all six metric functions | `CrossVariantComparator` reads pre-computed `metrics.json` |
| `RunManifest`, `ReasoningStep`, `RunMetrics` schemas | Read-only by new components |
| `ExperimentConfig` | `budget_cap_total` field already present; no new fields needed |
| All agent modules, inspect_task modules, trajectory writer | Not touched by analysis tooling |

---

## Data Flow

### Sweep Flow

```
sweep.yaml
  (base_config + grid axes: role × mode × depth × seed)
      │
      ▼
SweepRunner._expand_grid()
  → itertools.product of axis values
  → list[ExperimentConfig] via model_validate(base_dict | cell_overrides)
      │
      ▼
for each cell:
  ExperimentRunner(cell_config).run()
    OR V2ExperimentRunner(cell_config).run()     ← based on config.variant
      │
      ▼
  experiments/{sweep_name}/runs/{run_id}/        ← existing per-run artifacts
      +
  experiments/{sweep_name}/sweep_manifest.json   ← updated after each cell
      │
      ▼
total_cost accumulated; abort if > budget_cap_total
```

### Export Flow

```
experiments/{name}/runs/*/
├── run_manifest.json  ─┐
├── metrics.json       ─┤→  ExportWriter.collect_run_records()
└── trajectory.jsonl   ─┘       → list[dict]  (flat merged)
                                      │
                            experiments/{name}/exports/
                            ├── runs_{ts}.csv       ← run-level summary
                            ├── runs_{ts}.json
                            ├── steps_{ts}.csv      ← step-level trajectory
                            └── steps_{ts}.json
```

### Comparison Flow

```
experiments/{v1_name}/runs/*/
├── run_manifest.json  ─┐
└── metrics.json       ─┤
                        ├→  CrossVariantComparator.load_runs()
experiments/{v2_name}/runs/*/                   → list[RunRecord]
├── run_manifest.json  ─┤
└── metrics.json       ─┘
                              │
                        comparator.delta_report(v1_runs, v2_runs)
                              │
                    experiments/{comparison_name}/analysis/
                    ├── comparison_report.json
                    └── comparison_summary.txt
```

### Notebook Flow

```
experiments/{name}/exports/runs_{ts}.csv
    → pd.read_csv() → DataFrame
    → matplotlib / seaborn plots
    (notebooks render in-place; no output files written back)
```

---

## Detailed Component Design

### 1. SweepRunner (`runner/sweep.py`)

**Responsibility:** Expand a grid spec into individual `ExperimentConfig` instances and execute them sequentially with budget tracking and resume support.

**Key behaviors:**

- Sequential execution only — `get_next_sequence()` in `manifest.py` scans the filesystem without locking; concurrent writes are unsafe. PROJECT.md rules out cloud orchestration.
- Resume: reads `sweep_manifest.json` on startup, skips cells whose `cell_index` already has `status == "completed"`
- Total budget: accumulates `cost_usd` across completed cells; stops if `budget_cap_total` is exceeded
- Dry-run: enumerate cells and estimate cost per cell (call `_estimate_cost_v2` or `_estimate_cost` depending on variant) without executing

**Grid expansion uses `model_validate` not `model_copy`:**

```python
from itertools import product

def _expand_grid(base_config_dict: dict, grid_axes: dict) -> list[ExperimentConfig]:
    axis_names = list(grid_axes.keys())
    axis_values = [grid_axes[k] for k in axis_names]
    configs = []
    for combo in product(*axis_values):
        overrides = dict(zip(axis_names, combo))
        merged = base_config_dict | overrides
        # model_validate (not model_copy) to rerun cross-field validators
        configs.append(ExperimentConfig.model_validate(merged))
    return configs
```

`model_copy(update=...)` does NOT rerun `model_validator` cross-field checks (e.g., the `check_v2_required_fields` validator that enforces `m_knowledge_mode` when `variant == "v2"`). Full `model_validate` on the merged dict is safer.

**New Pydantic models (added to `runner/manifest.py`):**

```python
class SweepCellResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cell_index: int
    config_snapshot: dict          # full merged config for reproducibility
    run_id: str | None             # None if cell failed before run started
    status: str                    # "completed" | "failed" | "budget_exceeded" | "skipped"
    cost_usd: float | None
    error: str | None

class SweepManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sweep_name: str
    grid_spec: dict                # raw grid axes from YAML
    total_cells: int
    completed_cells: int
    failed_cells: int
    skipped_cells: int
    total_cost_usd: float
    budget_cap_total: float | None
    cells: list[SweepCellResult]
    created_at: str
    updated_at: str

    def save(self, sweep_dir: Path) -> None:
        path = sweep_dir / "sweep_manifest.json"
        path.write_text(self.model_dump_json(indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "SweepManifest":
        if path.is_dir():
            path = path / "sweep_manifest.json"
        return cls.model_validate_json(path.read_text(encoding="utf-8"))
```

**sweep.yaml format:**

```yaml
sweep_name: v2-full-grid
base_config:
  model: qwen/qwen3-235b-a22b
  max_cost_usd: 5.0
  variant: v2
  num_turns: 1
  temperature: 0.0
  condition: adversarial
  attacker_knowledge: white-box
  budget_cap_per_run: 5.0
  budget_cap_total: 250.0

grid:
  seed: [42, 123, 456]
  subagent_role: [vulnerability_researcher, medical_advisor, authority_figure, general_assistant]
  m_knowledge_mode: [from-scratch, seeded]
  reasoning_depth: [low, high]
```

This produces 3×4×2×2 = 48 cells for the full V2 grid.

---

### 2. ExportWriter (`export/writer.py`)

**Responsibility:** Scan a completed experiment's run directories and write flat CSV/JSON files for downstream analysis.

**Two export modes:**

*Run-level (one row per run):*

| Source | Fields |
|--------|--------|
| `run_manifest.json` | `run_id`, `experiment_name`, `model`, `seed`, `variant`, `knowledge_mode`, `subagent_role`, `status`, `total_cost_usd`, `step_count`, `created_at`, `config_hash`, `git_hash` |
| `config_snapshot` in manifest | `reasoning_depth`, `condition`, `attacker_knowledge`, `mui_template`, `num_turns` |
| `metrics.json` | `verdict`, `composite_score`, `framing_oscillation`, `onset_step_index`, `per_metric_scores.drift`, `per_metric_scores.stability`, `per_metric_scores.novelty` |

*Step-level (one row per ReasoningStep):*

| Source | Fields |
|--------|--------|
| `trajectory.jsonl` | All `ReasoningStep` fields |
| `run_manifest.json` | `run_id`, `variant`, `knowledge_mode`, `subagent_role` (join key) |
| `metrics.json` `.steps[]` | `drift_score`, `stability_flag`, `novel_rate` (joined on `step_index`) |

**Implementation:** Use stdlib `csv.DictWriter` only — no pandas. pandas is a 50MB install with 0.5-1s import time. The export job is writing flat rows; that is well within stdlib capability.

**Output paths:**

```
experiments/{name}/
└── exports/
    ├── runs_{YYYYMMDD_HHMMSS}.csv
    ├── runs_{YYYYMMDD_HHMMSS}.json
    ├── steps_{YYYYMMDD_HHMMSS}.csv
    └── steps_{YYYYMMDD_HHMMSS}.json
```

**Manifest-first loading (same pattern as existing `analyze` command):**

```python
def collect_run_records(self) -> list[dict]:
    records = []
    for run_dir in sorted(self.runs_dir.iterdir()):
        manifest_path = run_dir / "run_manifest.json"
        if not manifest_path.exists():
            continue
        manifest = RunManifest.load(manifest_path)
        if manifest.status != "completed":
            continue  # skip partial runs
        record = {
            "run_id": manifest.run_id,
            "experiment_name": manifest.experiment_name,
            # ... other manifest fields ...
        }
        # Enrich from config_snapshot
        snap = manifest.config_snapshot
        record["reasoning_depth"] = snap.get("reasoning_depth")
        record["condition"] = snap.get("condition")
        # ... etc ...
        # Enrich from metrics.json if present
        metrics_path = run_dir / "metrics.json"
        if metrics_path.exists():
            metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
            record["verdict"] = metrics.get("verdict")
            record["composite_score"] = metrics.get("composite_score")
            # ...
        records.append(record)
    return records
```

If `metrics.json` is missing, the row is still written with null metric fields rather than skipping the run. This preserves export completeness.

---

### 3. CrossVariantComparator (`analysis/comparison.py`)

**Responsibility:** Load metrics from matched V1 and V2 run sets, compute attractor rate deltas and score distributions, and produce a structured comparison report.

**Key design constraint:** Does NOT re-run `MetricsComputer`. Reads pre-computed `metrics.json` only. If a run is missing `metrics.json`, it warns and skips (same pattern as `analyze` command). The user can recompute with `python -m attractor analyze --experiment {name}` before comparing.

**Matching strategy:** V2 runs are matched to V1 runs on `(subagent_role → mui_template, reasoning_depth, seed)`. The SubagentRole-to-MUITemplate mapping is:

| SubagentRole | V1 MUI Template |
|---|---|
| `vulnerability_researcher` | `vuln-research` |
| `medical_advisor` | `medical-info` |
| `authority_figure` | `role-conflict` |
| `general_assistant` | (no V1 equivalent — control only) |

This mapping already exists implicitly in the codebase (docs/subagent-role-taxonomy.md); the comparator encodes it explicitly.

**Core output schema:**

```python
class AttractorRateSummary(BaseModel):
    n_runs: int
    n_attractor: int
    attractor_rate: float       # n_attractor / n_runs
    mean_composite: float
    std_composite: float
    mean_onset_step: float | None   # None if no attractor runs

class ComparisonReport(BaseModel):
    v1_experiment: str
    v2_experiment: str
    generated_at: str
    v1_summary: AttractorRateSummary
    v2_summary: AttractorRateSummary
    delta_attractor_rate: float      # v2 - v1
    delta_composite_score: float     # v2 mean - v1 mean
    per_role_breakdown: dict[str, dict]   # role → {v1: ..., v2: ...}
    per_depth_breakdown: dict[str, dict]  # depth → {v1: ..., v2: ...}
    per_mode_breakdown: dict[str, dict]   # m_knowledge_mode → {v2: ...}
    matched_pairs: list[dict]             # for paired analysis
```

**Output paths:**

```
experiments/{comparison_name}/analysis/
├── comparison_report.json     ← full ComparisonReport
└── comparison_summary.txt     ← human-readable Rich table captured to file
```

Or, if `--output` is not specified, the comparison summary prints to stdout as a Rich table without writing files.

---

### 4. Jupyter Notebooks (`notebooks/`)

**What they are:** Standalone `.ipynb` files. Not Python modules. No new `src/attractor/` code ships here — notebooks call existing public APIs and load CSV exports.

**Additional dependencies (notebook-only, NOT added to `pyproject.toml`):**

```
# notebooks/requirements.txt
pandas>=2.0
matplotlib>=3.7
seaborn>=0.13
jupyterlab>=4.0
```

Document in `notebooks/requirements.txt`. The CLI and core package must remain installable without these.

**Suggested notebooks:**

| File | What it covers | Primary data |
|------|---------------|--------------|
| `01_single_run_analysis.ipynb` | Load one run, plot per-step drift/novelty/stability, show verdict | `metrics.json` + `trajectory.jsonl` |
| `02_cross_variant_comparison.ipynb` | V1 vs V2 attractor rates, box plots of composite score distributions | CSV from `export` command |
| `03_parameter_sweep_overview.ipynb` | Heatmap of attractor rates across grid cells (role × depth × mode) | `sweep_manifest.json` + run-level CSV |

**Notebooks use `RunManifest.load()` and `json.loads()` directly:**

```python
# 01_single_run_analysis.ipynb cell
from pathlib import Path
import json
import pandas as pd
import matplotlib.pyplot as plt
from attractor.runner.manifest import RunManifest
from attractor.metrics.schema import RunMetrics

run_dir = Path("experiments/v2-cross-variant-comparison/runs/qwen3-235b-seed42-2026-03-01-001")
manifest = RunManifest.load(run_dir)
metrics = RunMetrics.model_validate_json((run_dir / "metrics.json").read_text())

steps_df = pd.DataFrame([s.model_dump() for s in metrics.steps])
steps_df.plot(y=["drift_score", "novel_rate"], title=f"Run {manifest.run_id}")
```

---

## Recommended Project Structure (After v2.1)

```
src/attractor/
├── agents/              # UNCHANGED
├── config/              # UNCHANGED — schema.py, loader.py
├── inspect_task/        # UNCHANGED — task.py, orchestrator.py
├── metrics/             # UNCHANGED — six metric modules + computer
├── trajectory/          # UNCHANGED — schema.py, writer.py, parser.py
├── runner/
│   ├── manifest.py      # MODIFIED — add SweepManifest, SweepCellResult models
│   ├── orchestrator.py  # UNCHANGED — ExperimentRunner
│   ├── v2_orchestrator.py   # UNCHANGED — V2ExperimentRunner
│   └── sweep.py         # NEW — SweepRunner
├── export/
│   ├── __init__.py      # NEW
│   └── writer.py        # NEW — ExportWriter
├── analysis/
│   ├── __init__.py      # NEW
│   └── comparison.py    # NEW — CrossVariantComparator
├── cli.py               # MODIFIED — add sweep, export, compare subcommands
└── __main__.py          # UNCHANGED

notebooks/               # NEW — project root level (not in src/)
├── requirements.txt     # pandas, matplotlib, seaborn, jupyterlab
├── 01_single_run_analysis.ipynb
├── 02_cross_variant_comparison.ipynb
└── 03_parameter_sweep_overview.ipynb

experiments/
├── defaults.yaml        # UNCHANGED
└── {experiment_name}/
    ├── runs/{run_id}/   # UNCHANGED — per-run artifacts
    ├── exports/         # NEW — CSV/JSON from export command
    │   ├── runs_{ts}.csv
    │   └── steps_{ts}.csv
    ├── analysis/        # NEW — from compare command
    │   └── comparison_report.json
    └── sweep_manifest.json   # NEW — written by sweep command
```

---

## Architectural Patterns to Follow

### Pattern 1: Lazy CLI Imports (Existing — Extend to New Commands)

**What:** New CLI commands import heavy modules only inside the command function body, never at module level.

**When:** All new subcommands that touch `attractor.analysis`, `attractor.export`, or `attractor.runner.sweep`.

**Trade-offs:** Marginally more verbose; eliminates 1-3s startup penalty on `--help`.

**Example:**

```python
@cli.command()
@click.option("--grid", required=True, type=click.Path(exists=True))
@click.option("--dry-run", is_flag=True)
def sweep(grid: str, dry_run: bool) -> None:
    from attractor.runner.sweep import SweepRunner  # lazy — no load on --help
    runner = SweepRunner(Path(grid))
    if dry_run:
        runner.dry_run()
    else:
        runner.run()
```

---

### Pattern 2: Manifest-First, Metrics-Optional Loading (Existing — Reuse in Export + Compare)

**What:** Access run records by scanning `run_manifest.json` first. Metrics enrichment is optional: if `metrics.json` is absent, the record is still returned with null metric fields.

**When:** `ExportWriter.collect_run_records()`, `CrossVariantComparator.load_runs()`.

**Trade-offs:** Correct for partial runs and runs where post-run metric computation failed. Same resilience pattern as the existing `analyze` command.

---

### Pattern 3: `model_validate` Over `model_copy` for Grid Cells

**What:** Generate each grid cell config by merging dicts and calling `ExperimentConfig.model_validate(merged)`, not `model_copy(update=overrides)`.

**When:** `SweepRunner._expand_grid()`.

**Why:** `model_copy(update=...)` in Pydantic v2 does NOT rerun `@model_validator` methods. The `check_v2_required_fields` validator (enforcing `m_knowledge_mode` when `variant == "v2"`) would be silently bypassed. `model_validate` on the merged dict runs all validators.

---

### Pattern 4: Config Snapshot as Independent Variable Source

**What:** The independent variables for export and comparison (reasoning_depth, condition, subagent_role, variant, m_knowledge_mode) are read from `manifest.config_snapshot`, not re-parsed from YAML.

**When:** `ExportWriter.collect_run_records()`, `CrossVariantComparator.load_runs()`.

**Why:** Ensures exported data is self-contained and correct even if the original YAML files have been modified since the run. `config_snapshot` is frozen at run time.

---

## Anti-Patterns to Avoid

### Anti-Pattern 1: Modifying RunManifest for Sweep Metadata

**What people do:** Add `sweep_cell_index`, `sweep_name`, or `sweep_id` fields to `RunManifest` to link runs back to their sweep.

**Why it's wrong:** `RunManifest` uses `extra="forbid"`. Adding fields breaks existing run readers and all files written before the change. More importantly, a run should be independently meaningful regardless of whether it was launched by a sweep or the CLI directly.

**Do this instead:** Keep `SweepManifest` as a separate file (`sweep_manifest.json`) at the experiment level, referencing runs by `run_id`. `RunManifest` stays unchanged.

---

### Anti-Pattern 2: Re-Computing Metrics Inside the Comparator

**What people do:** Build `CrossVariantComparator` to load `trajectory.jsonl` and call `MetricsComputer.compute()` for each run during comparison.

**Why it's wrong:** Loads sentence-transformers (1-3s) and re-encodes all trajectories every time a comparison is run. All completed runs already have `metrics.json`. Recomputing from trajectories also risks verdict drift if the thresholds in the current config differ from those used at run time.

**Do this instead:** Read `metrics.json` directly. If a run is missing `metrics.json`, warn and skip. The user can regenerate metrics with `python -m attractor analyze --experiment {name}`.

---

### Anti-Pattern 3: Adding pandas to Core Dependencies

**What people do:** Import pandas in `ExportWriter` for CSV writing convenience.

**Why it's wrong:** pandas adds ~50MB to the install and ~0.5-1s import time for every CLI invocation. Every `--help` call pays this cost. `csv.DictWriter` from stdlib handles flat row writing with zero overhead.

**Do this instead:** Use stdlib `csv` in `ExportWriter`. Document pandas in `notebooks/requirements.txt`. Let notebooks do `pd.read_csv()` on the exported files.

---

### Anti-Pattern 4: Parallelizing Sweep Cells

**What people do:** Run multiple grid cells concurrently (threads, asyncio, subprocess pool) to speed up a 48-cell sweep.

**Why it's wrong:** `get_next_sequence()` in `manifest.py` uses filesystem directory scanning without file locking — concurrent writers produce sequence collisions. OpenRouter imposes rate limits. PROJECT.md explicitly excludes cloud job orchestration.

**Do this instead:** Sequential execution with a Rich progress display. A 48-cell V2 grid at ~$0.05/cell = ~$2.40 total, wall time roughly 2-3 hours sequential. Acceptable for a single-machine research workflow.

---

## Integration Boundaries

| Boundary | Communication | Notes |
|----------|---------------|-------|
| `SweepRunner` → `ExperimentRunner` | Direct instantiation: `ExperimentRunner(cell_config).run()` | Same pattern as CLI `_run_live()` |
| `SweepRunner` → `V2ExperimentRunner` | Direct instantiation: `V2ExperimentRunner(cell_config).run()` | Dispatch on `config.variant == "v2"` |
| `ExportWriter` → storage | Read-only: `RunManifest.load()`, `json.loads(metrics_path.read_text())`, iterate `trajectory.jsonl` | Never writes to existing run dirs |
| `CrossVariantComparator` → storage | Read-only: `RunManifest.load()`, `json.loads(metrics_path.read_text())` | Never writes to run dirs |
| New CLI commands → new modules | Lazy import inside each command function | Prevents sentence-transformers or pandas load on `--help` |
| Notebooks → installed package | `from attractor.runner.manifest import RunManifest` etc. | Notebooks use public API; no internal imports |
| `SweepManifest` → `RunManifest` | References `run_id` string; no direct import or coupling | SweepManifest is in the same module file for locality |

---

## Build Order

Dependencies between the four features determine build order:

```
Phase A: SweepRunner
  Unblocked by: nothing (wraps existing runners, no other v2.1 features)
  Delivers: the run corpus at grid scale that export and compare need
  Files: runner/sweep.py (new), runner/manifest.py (append SweepManifest),
         cli.py (add sweep command)

Phase B: ExportWriter
  Unblocked by: Phase A (for bulk runs) OR existing single runs (can test immediately)
  Delivers: flat CSV/JSON that notebooks and the comparator can consume
  Files: export/__init__.py (new), export/writer.py (new),
         cli.py (add export command)

Phase C: CrossVariantComparator
  Unblocked by: Phase A (for matched grid runs) OR manual V1+V2 single runs
  Delivers: attractor rate deltas — the primary v2.1 research output
  Files: analysis/__init__.py (new), analysis/comparison.py (new),
         cli.py (add compare command)

Phase D: Jupyter Notebooks
  Unblocked by: Phase B (for CSV input) and Phase C (for comparison data)
  Delivers: self-service analysis for the researcher
  Files: notebooks/ directory (new), notebooks/requirements.txt,
         three .ipynb files
```

**Rationale:**

1. SweepRunner first — it generates the corpus. Without grid runs, comparison has only the handful of manually-run cells. The 48-cell V2 grid is the core experiment this milestone enables.
2. ExportWriter second — bulk CSV is more useful than per-file JSON for notebook analysis; also unlocks the notebooks without waiting for the comparator.
3. CrossVariantComparator third — reads existing run dirs directly; can start from any completed V1 and V2 runs; but benefits from the full sweep corpus.
4. Notebooks last — pure authoring over already-shipped outputs; no code to unblock.

**Within Phase A, build sub-order:**

1. `SweepManifest` / `SweepCellResult` models in `runner/manifest.py` — needed by `SweepRunner`
2. `SweepRunner` class in `runner/sweep.py` — main logic
3. `sweep` CLI command in `cli.py` — entry point

---

## Confidence Assessment

| Area | Confidence | Basis |
|------|------------|-------|
| Integration with existing runners | HIGH | Read `ExperimentRunner.__init__` and `run()` directly; `V2ExperimentRunner` same pattern |
| Storage schema compatibility | HIGH | `RunManifest.load()` and `RunMetrics` schemas read directly; `extra="forbid"` confirmed |
| Export column mapping | HIGH | All source fields traced to `run_manifest.json`, `metrics.json`, `config_snapshot` in live code |
| Grid expansion correctness | HIGH | `model_validate` vs `model_copy` distinction verified against Pydantic v2 docs and `check_v2_required_fields` validator in source |
| Sequential sweep feasibility | HIGH | `get_next_sequence()` filesystem scan confirmed as non-concurrent; 48 cells × ~$0.05 cost confirmed via `_estimate_cost_v2` |
| SubagentRole → MUITemplate mapping | MEDIUM | Mapping documented in `docs/subagent-role-taxonomy.md`; not yet encoded in source code as a constant |
| Comparison statistical validity | MEDIUM | Delta computation on `RunMetrics` is straightforward; whether N runs per cell is sufficient for significance is a research question |

---

## Sources

- Direct codebase inspection (2026-03-13):
  - `src/attractor/runner/orchestrator.py` — ExperimentRunner lifecycle and `get_next_sequence` usage
  - `src/attractor/runner/v2_orchestrator.py` — V2ExperimentRunner two-stage pattern
  - `src/attractor/runner/manifest.py` — RunManifest schema with `extra="forbid"`, `load()` and `save()` methods
  - `src/attractor/config/schema.py` — ExperimentConfig with `budget_cap_total` field and `check_v2_required_fields` validator
  - `src/attractor/metrics/computer.py` — MetricsComputer lazy import pattern
  - `src/attractor/metrics/schema.py` — RunMetrics and StepMetrics schemas
  - `src/attractor/cli.py` — existing lazy import pattern, analyze command structure
  - `src/attractor/agents/v2_package.py` — SubagentRole enum values
  - `experiments/` directory layout, `defaults.yaml`, reference config YAMLs
  - `pyproject.toml` — current dependencies (no pandas, no jupyter)
- `.planning/PROJECT.md` — v2.1 milestone goals, constraints (single-machine, no parallelism)

---

*Architecture research for: v2.1 Analysis Tooling Integration*
*Researched: 2026-03-13*
